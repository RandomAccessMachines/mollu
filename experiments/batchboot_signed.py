"""Exact layout check and native ARM64 BatchBoot signed-graph experiment."""

import argparse
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import platform
import shutil
from statistics import median
import subprocess
from zipfile import ZipFile

from experiments.batchboot_mask import ARCHIVE_SHA256, FLAGS, replace_once
from experiments.signed_activation import affine, threshold


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "benchmarks/batch-036-signed-activation-exact.json"
RUNNER = ROOT / "experiments/batchboot_signed_main.c"
N, WIDTH, BLOCK = 2048, 8, 22
FIRST_VALID = 15
PROFILE = {
    "torus_bits": 64,
    "modulus": 32,
    "ring_degree": N,
    "mask": "full width",
    "source_weight": 42,
    "source_gap_bound": 15,
    "target_weight": 512,
    "log2_source_sigma": -17,
    "log2_target_sigma": -53,
    "gadget_bits": 23,
    "digit_count": 89,
    "provisioned_automorphisms": 11,
    "independent_spectra_per_digit": 7,
}


def packed_graph(inputs, config, degree, block=BLOCK):
    packed = [0] * degree
    for query, vector in enumerate(inputs):
        start = query * block
        packed[start:start+block] = [vector[j % WIDTH] for j in range(block)]
    first = filter_layer(packed, config["first"], len(inputs), block, FIRST_VALID)
    activation = [threshold(word) for word in first]
    final = filter_layer(activation, config["second"], len(inputs), block, WIDTH)
    return packed, first, activation, final


def filter_layer(data, layer, queries, block, retained):
    degree = len(data)
    result = []
    for index in range(degree):
        coefficient = 0
        for tap, weight in enumerate(layer["kernel"]):
            operand = index + tap
            coefficient += weight * (data[operand] if operand < degree else -data[operand-degree])
        query, lane = divmod(index, block)
        if query < queries and lane < retained:
            coefficient += layer["bias"][lane % WIDTH]
        result.append(coefficient)
    return result


def exact(config):
    checked = 0
    for vector in product((-1, 0, 1), repeat=WIDTH):
        _, scores, refreshed, final = packed_graph([vector], config, 32)
        actual = tuple(refreshed[:WIDTH])
        old_scores = affine(config["first"], vector)
        assert tuple(scores[:WIDTH]) == old_scores
        assert actual == tuple(threshold(word) for word in old_scores)
        assert tuple(final[:WIDTH]) == affine(config["second"], actual)
        checked += 1
    inputs = [(0,) * WIDTH, (-1, *((0,) * (WIDTH - 1)))]
    _, _, _, short_final = packed_graph(inputs, config, 64, block=21)
    _, _, _, final = packed_graph(inputs, config, 64)
    assert (short_final[7], final[7]) == (-1, 0)
    return {
        "single_query_clear_inputs_checked": checked,
        "first_retained_coefficients_per_query": FIRST_VALID,
        "final_retained_coefficients_per_query": WIDTH,
        "block_length": BLOCK,
        "capacity_at_degree_2048": N // BLOCK,
        "degree_2048_tail": N % BLOCK,
        "block_21_boundary_witness": {"inputs": inputs, "bad_final_lane_7": -1, "expected": 0},
    }


def write_request(path, config, widths, warmups, trials):
    with path.open("w") as request:
        for layer in ("first", "second"):
            for kind in ("kernel", "bias"):
                print(*config[layer][kind], file=request)
        print(*config["folded_table"], file=request)
        print(len(widths), warmups, trials, file=request)
        cases = config["cases"]
        for width in widths:
            inputs = [cases[query % len(cases)]["input"] for query in range(width)]
            stages = packed_graph(inputs, config, N)
            assert max(map(abs, stages[1])) <= 9 and max(map(abs, stages[3])) <= 9
            for query in range(width):
                case = cases[query % len(cases)]
                start = query * BLOCK
                assert stages[1][start:start+WIDTH] == case["first"]
                assert stages[3][start:start+WIDTH] == case["output"]
            print(width, file=request)
            for stage in stages:
                print(*stage, file=request)


def patch_archive(archive_path, directory):
    if sha256(archive_path.read_bytes()).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("unexpected BatchBoot archive")
    directory.mkdir(parents=True, exist_ok=False)
    with ZipFile(archive_path) as archive:
        archive.extractall(directory)

    patches = {
        "src/batchBoot_fullCase.c": [
            ("    torus_polynomial_mul_by_xai(testPxbi, testP, bi);",
             "    if ((bi & (2 * N - 1)) == 0) polynomial_copy_torus_polynomial(testPxbi, testP);\n"
             "    else torus_polynomial_mul_by_xai(testPxbi, testP, bi);"),
        ],
        "src/function.c": [
            ("  TorusPolynomial zero = polynomial_new_torus_polynomial(N);",
             "  TorusPolynomial zero = polynomial_new_torus_polynomial(N);\n"
             "  memset(zero->coeffs, 0, N * sizeof(Torus));"),
        ],
        "third-party/MOSFHET/src/misc.c": [
            ("  FILE *fp;\n  fp = fopen(\"/dev/urandom\", \"r\");\n  fread(p, 1, 32, fp);\n  fclose(fp);",
             "  arc4random_buf(p, 32);"),
            ("  generate_random_bytes(16, (uint8_t *) rnd);",
             "  do generate_random_bytes(16, (uint8_t *) rnd); while (rnd[1] == 0);"),
        ],
    }
    fingerprints = {}
    for name, substitutions in patches.items():
        file = directory / name
        source = file.read_text()
        for old, new in substitutions:
            source = replace_once(source, old, new)
        file.write_text(source)
        fingerprints[name] = sha256(file.read_bytes()).hexdigest()
    shutil.copyfile(RUNNER, directory / "test/batchBoot_main.c")
    return fingerprints


def collect(args, config):
    patches = patch_archive(args.archive, args.build_dir)
    build = ["make", "-B", "PORTABLE_BUILD=1", "FFT_LIB=ffnt", "ENABLE_VAES=false",
             "A_PRNG=shake", "CC=clang", f"CFLAGS={FLAGS}"]
    with (args.build_dir / "build.log").open("w") as log:
        subprocess.run(build, cwd=args.build_dir, stdout=log, stderr=subprocess.STDOUT, check=True)
    blocks = []
    for index in range(args.key_sets):
        widths = args.widths if index % 2 == 0 else list(reversed(args.widths))
        request = args.build_dir / f"request-{index}.txt"
        write_request(request, config, widths, args.warmups, args.trials)
        with request.open() as data, (args.build_dir / f"block-{index}.jsonl").open("w+") as log:
            subprocess.run(["./batchBoot_main"], stdin=data, stdout=log, stderr=subprocess.STDOUT,
                           cwd=args.build_dir, check=True, timeout=900)
            log.seek(0)
            registration, *samples, resources = map(json.loads, log)
        expected = [(width, time < args.warmups)
                    for width in widths for time in range(args.warmups + args.trials)]
        if [(row["queries"], row["warmup"]) for row in samples] != expected:
            raise ValueError("wrong measurement order or sample count")
        if any(row["checked_coefficients_per_stage"] != N for row in samples):
            raise ValueError("incomplete coefficient checks")
        size = 2 * N * 8
        if (registration["blind_payload_bytes"] != 89 * 7 * 2 * size or
                registration["automorphism_payload_bytes"] != 11 * size):
            raise ValueError("unexpected evaluation-bank payload")
        blocks.append({"setup": registration, "samples": samples, "resources": resources})
    return {
        "profile": PROFILE,
        "platform": f"{platform.system()} {platform.machine()}",
        "os_version": platform.mac_ver()[0],
        "python": platform.python_version(),
        "clang": subprocess.check_output(["clang", "--version"], text=True).splitlines()[0],
        "archive_sha256": ARCHIVE_SHA256,
        "patched_source_sha256": patches,
        "runner_sha256": sha256(RUNNER.read_bytes()).hexdigest(),
        "fixture_sha256": sha256(FIXTURE.read_bytes()).hexdigest(),
        "build": build,
        "widths": args.widths,
        "warmups": args.warmups,
        "trials": args.trials,
        "key_sets": args.key_sets,
        "blocks": blocks,
    }


def compare(native, ckks):
    if native["fixture_sha256"] != ckks["fixture_sha256"] or not ckks["completed"]:
        raise ValueError("expected two completed profiles on the same fixture")
    if ckks["input_log2_scale"] != 34:
        raise ValueError("comparison requires the independently passing CKKS profile")

    native_keys = [row["setup"]["blind_payload_bytes"] + row["setup"]["automorphism_payload_bytes"]
                   for row in native["blocks"]]
    if len(set(native_keys)) != 1:
        raise ValueError("unstable native evaluation-bank size")
    ckks_keys = [row["key_bytes"] for row in ckks["blocks"]]
    if len(set(ckks_keys)) != 1:
        raise ValueError("unstable CKKS evaluation-bank size")
    widths = {}
    for width in (16, 64):
        c_samples = [sample for block in native["blocks"] for sample in block["samples"]
                     if sample["queries"] == width and not sample["warmup"]]
        g_samples = [sample for block in ckks["blocks"] for sample in block["samples"]
                     if block["queries"] == width]
        if not c_samples or not g_samples or max(s["max_complex_error"] for s in g_samples) > 0.25:
            raise ValueError("missing or failing same-width samples")
        c_online = [s["online_ns"] for s in c_samples]
        g_online = [s["online_ns"] for s in g_samples]
        c_cpu = median(s["process_cpu_online_ns"] for s in c_samples)
        g_cpu = median(s["online_user_cpu_ns"] + s["online_system_cpu_ns"] for s in g_samples)
        widths[str(width)] = {
            "native_online_ns": {"samples": len(c_online), "min": min(c_online),
                                 "median": median(c_online), "max": max(c_online)},
            "ckks_online_ns": {"samples": len(g_online), "min": min(g_online),
                               "median": median(g_online), "max": max(g_online)},
            "native_to_ckks_wall_ratio": round(median(c_online) / median(g_online), 6),
            "native_to_ckks_process_cpu_ratio": round(c_cpu / g_cpu, 6),
            "native_input_output_payload_bytes": c_samples[0]["input_bytes"] + c_samples[0]["output_bytes"],
            "ckks_input_output_serialized_bytes": g_samples[0]["input_bytes"] + g_samples[0]["output_bytes"],
            "native_max_final_phase_error_words": max(s["raw_final_phase_error_words"] for s in c_samples),
            "ckks_max_final_complex_error": max(s["max_complex_error"] for s in g_samples),
        }
    return {
        "classification": "unreserved engineering comparison, security profiles unmatched",
        "native_raw_coefficient_key_bytes": native_keys[0],
        "ckks_serialized_key_bytes": ckks_keys[0],
        "native_process_peak_rss_bytes": max(row["resources"]["process_peak_rss_bytes"] for row in native["blocks"]),
        "ckks_process_peak_rss_bytes": ckks["process_peak_rss_bytes"],
        "widths": widths,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, nargs="?")
    parser.add_argument("build_dir", type=Path, nargs="?")
    parser.add_argument("--widths", type=int, nargs="+", choices=(16, 64), default=[16, 64])
    parser.add_argument("--key-sets", type=int, choices=(1, 2), default=2)
    parser.add_argument("--warmups", type=int, choices=(0, 1), default=1)
    parser.add_argument("--trials", type=int, choices=(1, 2), default=2)
    parser.add_argument("--exact", action="store_true")
    parser.add_argument("--compare", type=Path, metavar=("NATIVE_JSON", "CKKS_JSON"), nargs=2)
    args = parser.parse_args()
    if args.compare:
        print(json.dumps(compare(*(json.loads(path.read_bytes()) for path in args.compare)), indent=2, sort_keys=True))
        return
    config = json.loads(FIXTURE.read_bytes())
    if args.exact:
        print(json.dumps(exact(config), indent=2, sort_keys=True))
        return
    if args.archive is None or args.build_dir is None:
        parser.error("archive and fresh build directory required")
    if (platform.system(), platform.machine()) != ("Darwin", "arm64"):
        parser.error("native C experiment uses macOS ARM64 APIs and resource units")
    if len(args.widths) != len(set(args.widths)):
        parser.error("duplicate query widths")
    print(json.dumps(collect(args, config), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
