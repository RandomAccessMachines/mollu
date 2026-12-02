"""Build an isolated, pinned BatchBoot correctness diagnostic on macOS ARM64."""

import argparse
import hashlib
import json
from pathlib import Path
import platform
import re
import subprocess
import sys
from zipfile import ZipFile


ARCHIVE_SHA256 = "fef65fa61b9181b80bb3b9b01177b07e435badfcf2c6e3e6efd4e4fe41b29558"
FLAGS = ("-O3 -std=gnu11 -DUSE_SHAKE -DUSE_COMPRESSED_TRLWE -DPORTABLE_BUILD "
         "-Iinclude -Ithird-party/MOSFHET/include -lm")
ARMS = ("stock", "full_torus", "rotation_grid")
BOUNDARY_ARMS = ("original", "original_zero_copy", "centered", "centered_zero_copy")

# Reuse the upstream key and message setup and evaluator. Only change input issuance.
PAIRED_DIAGNOSTIC = r"""
  const int rotation_bits = (int)log2(2 * N);
  const int discarded_bits = 8 * sizeof(Torus) - rotation_bits;
  const char *names[] = {"stock", "full_torus", "rotation_grid"};
  for (int arm = 0; arm < 3; arm++) {
    TRLWE rlwe = arm == 0 ? trlwe_new_sample_(m, rlwe_key_n) : trlwe_new_sample(m, rlwe_key_n);
    if (arm == 2) {
      generate_torus_normal_random_array(rlwe->b->coeffs, rlwe_key_n->sigma, n);
      for (size_t j = 0; j < n; j++) {
        rlwe->a[0]->coeffs[j] = (rlwe->a[0]->coeffs[j] >> discarded_bits) << discarded_bits;
        rlwe->b->coeffs[j] += m->coeffs[j];
      }
      polynomial_mul_addto_torus(rlwe->b, rlwe->a[0], rlwe_key_n->s[0]);
    }
    TorusPolynomial before = polynomial_new_torus_polynomial(n);
    trlwe_phase(before, rlwe, rlwe_key_n);
    uint32_t mask_nonzero = 0, input_errors = 0, output_errors = 0;
    for (size_t j = 0; j < n; j++) {
      mask_nonzero += torus2int(rlwe->a[0]->coeffs[j], rotation_bits) != 0;
      input_errors += torus2int(before->coeffs[j], pre) != torus2int(m->coeffs[j], pre);
    }
    free_polynomial(before);
    TRLWE out = batch_bootstrap(testP, rlwe, all_list, auk, N, n, k, l_bsk, B_bsk, pre, diffnum, all_lv);
    TorusPolynomial after = polynomial_new_torus_polynomial(N);
    trlwe_phase(after, out, rlwe_key_N);
    for (size_t j = 0; j < n; j++) {
      output_errors += torus2int(after->coeffs[j * (N/n)], pre) != torus2int(m->coeffs[j], pre);
    }
    printf("%s %u %u %u %u\n", names[arm], n, mask_nonzero, input_errors, output_errors);
    free_polynomial(after);
    free_trlwe(out);
    free_trlwe(rlwe);
  }
"""

BOUNDARY_DIAGNOSTIC = r"""
  const int rotation_bits = (int)log2(2 * N), modulus = 2 * (int)N;
  const int offset = N / (1 << pre);
  TRLWE rlwe = trlwe_new_sample(m, rlwe_key_n);
  TorusPolynomial before = polynomial_new_torus_polynomial(n);
  trlwe_phase(before, rlwe, rlwe_key_n);
  uint32_t undecodable = 0, initial_zeros = 0;
  int *indices = calloc(n, sizeof(*indices));
  int min_residual = 0, max_residual = 0;
  for (size_t j = 0; j < n; j++) {
    undecodable += torus2int(before->coeffs[j], pre) != torus2int(m->coeffs[j], pre);
    int body = torus2int(rlwe->b->coeffs[j], rotation_bits);
    initial_zeros += ((body + offset) & (modulus - 1)) == 0;
    int phase = body;
    for (size_t i = 0; i < n; i++) {
      if (rlwe_key_n->s[0]->coeffs[i] != 1) continue;
      int a = torus2int(rlwe->a[0]->coeffs[(n + j - i) % n], rotation_bits);
      phase += i <= j ? -a : a;
    }
    int target = torus2int(m->coeffs[j], rotation_bits);
    int residual = ((phase - target + (int)N) & (modulus - 1)) - (int)N;
    if (j == 0 || residual < min_residual) min_residual = residual;
    if (j == 0 || residual > max_residual) max_residual = residual;
    indices[j] = (phase + offset) & (modulus - 1);
  }
  free_polynomial(before);
  TorusPolynomial centered = polynomial_new_torus_polynomial(N);
  for (size_t j = 0; j < N; j++) {
    uint64_t word = (j * (1 << pre)) / (2 * N);
    centered->coeffs[N - 1 - j] = -int2torus(word, pre);
  }
  const char *names[] = {"original", "original_zero_copy", "centered", "centered_zero_copy"};
  for (int arm = 0; arm < 4; arm++) {
    copy_zero_rotation = arm % 2;
    TorusPolynomial table = arm >= 2 ? centered : testP;
    TRLWE out = batch_bootstrap(table, rlwe, all_list, auk, N, n, k, l_bsk, B_bsk, pre, diffnum, all_lv);
    TorusPolynomial after = polynomial_new_torus_polynomial(N);
    trlwe_phase(after, out, rlwe_key_N);
    uint32_t oracle_errors = 0, backend_errors = 0, backend_oracle_disagreements = 0;
    for (size_t j = 0; j < n; j++) {
      unsigned index = indices[j];
      Torus rotated_constant = index == 0 ? table->coeffs[0] : index <= N ? -table->coeffs[N - index]
                                                                           : table->coeffs[2 * N - index];
      uint64_t oracle = torus2int(rotated_constant, pre);
      uint64_t actual = torus2int(after->coeffs[j], pre);
      uint64_t expected = torus2int(m->coeffs[j], pre);
      oracle_errors += oracle != expected;
      backend_errors += actual != expected;
      backend_oracle_disagreements += actual != oracle;
    }
    printf("%s %u %u %u %d %d %u %u %u\n", names[arm], n, undecodable, initial_zeros, min_residual,
           max_residual, oracle_errors, backend_errors, backend_oracle_disagreements);
    free_polynomial(after);
    free_trlwe(out);
  }
  free_trlwe(rlwe);
  free_polynomial(centered);
  free(indices);
"""


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"upstream source anchor changed: {old.strip()}")
    return source.replace(old, new)


def constant_after_rotation(table, exponent):
    degree = len(table)
    index = exponent % (2 * degree)
    if index == 0:
        return table[0]
    if index <= degree:
        return -table[degree-index]
    return table[2*degree-index]


def exact_windows():
    degree = 2048
    records = []
    for p in (8, 32):
        step = 2 * degree // p
        for centered in (False, True):
            numerator_offset = 0 if centered else degree
            table = tuple(-((p*(degree-1-i) + numerator_offset)//(2*degree)) for i in range(degree))
            passing = [r for r in range(-degree, degree)
                       if all(constant_after_rotation(table, word*step+step//2+r)%p == word
                              for word in range(p//2))]
            expected = (1-step//2, step//2 if centered else 0)
            assert passing == list(range(expected[0], expected[1]+1))
            records.append({"p": p, "step": step, "centered": centered, "window": expected})
    folded_table = (0, 0, *([1]*13), 0)
    step = (2*degree)//32
    table = tuple(-folded_table[(degree-1-i)//step] for i in range(degree))
    for word in range(-9, 10):
        want = -1 if word <= -2 else 1 if word >= 2 else 0
        for residual in range(1-step//2, step//2+1):
            assert constant_after_rotation(table, word*step+step//2+residual) == want
    return {"ring_degree": degree, "identity_windows": records, "folded_5bit_window": [1-step//2, step//2],
            "folded_word_residual_pairs_checked": 19*step, "stock_mask_max": (1 << 31) - 1,
            "first_nonzero_rounded_mask": (1 << 51)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", nargs="?", type=Path)
    parser.add_argument("build_dir", nargs="?", type=Path)
    parser.add_argument("--key-sets", type=int, choices=(1, 2), default=2)
    parser.add_argument("--boundary", action="store_true", help="hold masks fixed and compare two lookup conventions")
    parser.add_argument("--exact", action="store_true", help="replay only the integer lookup windows")
    args = parser.parse_args()
    if args.exact:
        print(json.dumps(exact_windows(), indent=2, sort_keys=True))
        return
    if args.archive is None or args.build_dir is None:
        parser.error("archive and a new build directory are required for the C diagnostic")
    if (platform.system(), platform.machine()) != ("Darwin", "arm64"):
        parser.error("the portable diagnostic is currently validated on macOS ARM64")
    actual_hash = hashlib.sha256(args.archive.read_bytes()).hexdigest()
    if actual_hash != ARCHIVE_SHA256:
        parser.error("unexpected upstream archive")
    args.build_dir.mkdir(parents=True, exist_ok=False)
    with ZipFile(args.archive) as archive:
        archive.extractall(args.build_dir)
    upstream = args.build_dir / "src/batchBoot_fullCase.c"
    source = upstream.read_text()
    source = replace_once(source, "  TRLWE rlwe = trlwe_new_sample_(m, rlwe_key_n);\n", "")
    source = replace_once(source, "  free_trlwe(rlwe);\n", "")
    begin = source.index("  clock_t start, end;\n")
    end = source.index("  delete_bsk_head_list(all_list);\n", begin)
    diagnostic = BOUNDARY_DIAGNOSTIC if args.boundary else PAIRED_DIAGNOSTIC
    source = source[:begin] + diagnostic + source[end:]
    if args.boundary:
        source = replace_once(source, '  torus_polynomial_mul_by_xai(testPxbi, testP, bi);',
                              '  if (copy_zero_rotation && (bi & (2 * N - 1)) == 0)\n'
                              '      memcpy(testPxbi->coeffs, testP->coeffs, N * sizeof(Torus));\n'
                              '    else torus_polynomial_mul_by_xai(testPxbi, testP, bi);')
        source = replace_once(source, "#include <time.h>\n", "#include <time.h>\n\nstatic int copy_zero_rotation;\n")
    upstream.write_text(source)

    build = ["make", "-B", "PORTABLE_BUILD=1", "FFT_LIB=ffnt", "ENABLE_VAES=false", "A_PRNG=shake",
             "CC=clang", f"CFLAGS={FLAGS}"]
    with (args.build_dir / "portable-build.log").open("w") as log:
        subprocess.run(build, cwd=args.build_dir, stdout=log, stderr=subprocess.STDOUT, check=True)

    observations = []
    for block in range(args.key_sets):
        result = subprocess.run(["./batchBoot_main"], cwd=args.build_dir, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, timeout=120, check=False)
        (args.build_dir / f"diagnostic-{block}.log").write_text(result.stdout)
        runs = []
        arms = BOUNDARY_ARMS if args.boundary else ARMS
        fields = ("coordinates", "input_errors", "initial_zero_exponents", "min_residual", "max_residual",
                  "oracle_errors", "output_errors", "backend_oracle_disagreements") if args.boundary else (
                      "coordinates", "mask_nonzero", "input_errors", "output_errors")
        pattern = re.compile("(" + "|".join(arms) + ")" + r" (-?\d+)" * len(fields))
        for line in result.stdout.splitlines():
            match = pattern.fullmatch(line)
            if match is None:
                continue
            values = (match[1], *map(int, match.groups()[1:]))
            runs.append(dict(zip(("arm", *fields), values, strict=True)))
        if (result.returncode or tuple(row["arm"] for row in runs) != arms or
                any(row["coordinates"] != 2048 or row["input_errors"] for row in runs)):
            raise RuntimeError(f"incomplete diagnostic {block}; see diagnostic-{block}.log")
        if not args.boundary and (runs[0]["mask_nonzero"] != 0 or runs[0]["output_errors"] != 0 or
                                  any(row["mask_nonzero"] <= 0 for row in runs[1:])):
            raise RuntimeError(f"failed mask controls in block {block}; see diagnostic-{block}.log")
        observations.append(runs)

    print(json.dumps({
        "archive_sha256": actual_hash, "patched_source_sha256": hashlib.sha256(upstream.read_bytes()).hexdigest(),
        "platform": f"{platform.system()} {platform.machine()}", "os_version": platform.mac_ver()[0],
        "python": platform.python_version(), "clang": subprocess.check_output(["clang", "--version"], text=True).splitlines()[0],
        "build": build, "n": 2048, "plaintext_bits": 3, "experiment": "boundary" if args.boundary else "mask",
        "source_target_keys_and_clear_messages_shared_within_block": True,
        "mask_draws": "same realized input" if args.boundary else "separate",
        "all_tested_arms_correct": all(not row["output_errors"] for runs in observations for row in runs),
        "observations": observations,
    }, indent=2, sort_keys=True))
    if args.boundary and any(runs[-1]["output_errors"] or runs[-1]["backend_oracle_disagreements"]
                             for runs in observations):
        return 1


if __name__ == "__main__":
    sys.exit(main())
