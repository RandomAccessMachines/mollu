"""Replay the native CI square rescale and exact mean obstruction."""

import argparse
from fractions import Fraction
from gzip import decompress
from hashlib import sha256
import json
from math import isfinite, ulp
from pathlib import Path

from experiments.execution_provenance import strict_json
from experiments.replay_b242_fresh_client import check, digest as file_digest, valid_hash
from experiments.replay_b254_native_four_key_fold import parse_hex
from experiments.replay_b303_ci_scale import scale_round
from experiments.replay_b304_dense_fresh_client import fixtures
from experiments.replay_b310_retuned_ci import LAST, Q0, ROSTER, predecessor, square_results
from experiments.stories_b301_full_occupancy_bgv import ARCHIVE, BENCH, COHORTS, MODEL, N, ROOT, digest

STEM = "batch-311-ci-square-rescale"
SPEC = ROOT / "research/batches/311-ci-square-rescale-spec.md"
RAW = BENCH / f"{STEM}-raw.json.gz"
SUMMARY = BENCH / f"{STEM}-replay.json"
SOURCE = "ae2f4ca4ef6da9adeeae8a01ef11a547024bdef3"
FIXTURES = ("transparent_mixed", "synthetic", "mixed_0", "mixed_1")
PHASES = ("before_q0", "before_last", "lifted_remainder_phase_q0", "native_after_q0", "rounded_phase_first_q0")


def centered(x, q):
    return (x + q // 2) % q - q // 2


def exact_phase(row, q, last):
    fields = [row[k] for k in PHASES]
    check(all(len(words) == N and all(type(v) is int and 0 <= v < modulus for v in words)
              for words, modulus in zip(fields, (q, last, q, q, q), strict=True)), "invalid native phase array")
    reduction = []
    for before, top, rho, actual, trusted in zip(*fields, strict=True):
        check((last * actual - before + rho) % q == 0 and
              (last * trusted - before + centered(top, last)) % q == 0,
              "componentwise or phase-first lowering equation changes")
        reduction.append(centered(actual - trusted, q))
    changed = sum(v != 0 for v in reduction)
    peak = max(map(abs, reduction))
    check((row["component_checks"], row["different_low_coefficients"], row["max_centered_difference_q0"])
          == (9*N, changed, peak), "phase reduction counts disagree")
    return changed, peak


def decoded(row, refs):
    hidden, scores = zip(*refs, strict=True)
    margins = [(s[0]-s[1],) for s in scores]
    targets = [m[0]**2 for m in margins]
    check(all(predecessor(row[k], want) for k, want in (("hidden", hidden), ("scores", scores), ("contrast", margins))),
          "a predecessor gate failed")
    results = {k: square_results({"square_observations": row[f"observed_{k}"], "square": row[k]}, targets)
               for k in ("no_drop", "rounded_drop", "phase_first")}
    high, low, ideal, contrast = ([complex(*z) for z in row["observed_" + k]]
                                  for k in ("no_drop", "rounded_drop", "phase_first", "contrast"))
    for key, computed in (
        ("max_delta_from_decoded_contrast_squared", max(abs(y-x*x) for x, y in zip(contrast, high, strict=True))),
        ("max_slot_delta_native_vs_phase_first", max(abs(x-y) for x, y in zip(low, ideal, strict=True))),
    ):
        observed = row[key]
        check(isfinite(observed) and abs(observed-computed) <= 4*ulp(computed), "decoded magnitude replay differs")
    return {k: {f: item[f] for f in ("outside_gate", "wrong_rounded", "max_complex_error", "exact_max_magnitude_squared")}
            for k, item in results.items()}


def replay(path, binary=None):
    stored = path.read_bytes()
    content = decompress(stored) if path.suffix == ".gz" else stored
    data = strict_json(content)
    check((data["schema"], data["status"], data["source_revision"], data["spec_sha256"], data["b301_sha256"])
          == ("mollu/b311-ci-square-rescale/v1", "complete", SOURCE, file_digest(SPEC), file_digest(ARCHIVE)),
          "unbound source, specification or packed input")
    check(valid_hash(data["binary_sha256"]) and (binary is None or file_digest(binary) == data["binary_sha256"]),
          "binary identity differs")
    check((data["gomaxprocs"], data["gogc"], data["gomemlimit"], data["strict_square_gate"], data["evaluation_key_bytes"])
          == (1, 100, "2200MiB", 0.5, 0), "numeric or runtime contract changes")

    profiles = fixtures()
    check((data["fixture_sha256"], data["mixed_sha256"], data["synthetic_sha256"])
          == (COHORTS[1], profiles["holdout"][0], profiles["calibration"][0]), "input fixtures differ")
    binding = data["binding"]
    q, last = Q0, ROSTER[0]
    basis = (q, last, *LAST)
    check(tuple(binding["q"]) == basis and binding["model_sha256"] == MODEL[1]
          and binding["square_center"] == 5069736 and binding["centers"][0]-binding["centers"][1] == 206 and
          data["frame_binding_sha256"] == digest(dict(sorted(binding.items()))), "public frame binding changes")
    scales = [Fraction(2**44)]
    for prime in reversed(basis[1:]):
        scales.append(scale_round(scale_round(scales[-1]**2)/prime))
    high_scale = scale_round(scales[-2]**2)
    check(list(map(parse_hex, binding["scales_hex"])) == scales and parse_hex(data["no_drop_square_scale_hex"]) == high_scale,
          "incorrect 128-bit native scale arithmetic")
    high_capacity = Fraction(q*last, 2)/high_scale
    targets = {
        k: (profiles["calibration" if k == "synthetic" else "holdout"][1]) for k in FIXTURES
    }
    means = {k: Fraction(sum((x[0]-x[1])**2-binding["square_center"] for _, x in targets[k]), N)
             for k in ("transparent_mixed", "synthetic")}
    check(means["transparent_mixed"] == Fraction(-4753390049, N) and
          high_scale == Fraction(170141195820005206756547533889279705815, 549755813888) and
          abs(means["transparent_mixed"]) - Fraction(1, 2) > high_capacity > abs(means["synthetic"]),
          "mixed-only mean obstruction or Lean example no longer applies")

    widths = [(prime-1).bit_length() for prime in basis]
    lengths = {"request": 32+64*2*N*sum(widths)//8, "original_reply": 32+10*5*N*widths[0]//8,
               "no_drop_reply": 32+9*N*sum(widths[:2])//8, "rounded_drop_reply": 32+9*N*widths[0]//8}
    draws = data["draws"]
    check(tuple(row["fixture"] for row in draws) == FIXTURES, "incomplete scheduled draws")
    result = []
    for i, row in enumerate(draws):
        label = row["fixture"]
        check(row["query_count"] == N and row["distinct_secret"] is True and row["transparent"] is (i == 0),
              "wrong input width, masks or secret draws")
        check(all(row[k]["bytes"] == v and valid_hash(row[k]["sha256"]) for k, v in lengths.items()),
              "recorded transport contradicts physical dimensions")
        n = row["numerics"]
        errors = decoded(n, targets[label])
        changed, peak = exact_phase(row["phases"], q, last)
        check((changed == 0) is row["transparent"], "zero-mask cancellation or distinct masked phases changes")
        result.append({"fixture": label, "changed_low_coefficients": changed, "max_centered_difference_q0": peak,
                       "gates": errors, "max_delta_from_decoded_contrast_squared": n["max_delta_from_decoded_contrast_squared"],
                       "max_slot_delta_native_vs_phase_first": n["max_slot_delta_native_vs_phase_first"]})
    return {"schema": "mollu/b311-ci-square-rescale-replay/v1", "native_sha256": sha256(content).hexdigest(),
            "binary_sha256": data["binary_sha256"], "source_revision": data["source_revision"],
            "centered_mixed_target_mean": str(means["transparent_mixed"]), "centered_synthetic_target_mean": str(means["synthetic"]),
            "high_coefficient_mean_radius": str(high_capacity),
            "ideal_mixed_minimum_max_real_error": str(abs(means["transparent_mixed"])-high_capacity),
            "physical_frame_bytes": lengths, "draws": result}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=RAW)
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = json.dumps(replay(args.raw, args.binary), indent=2, allow_nan=False) + "\n"
    if args.verify:
        check(result == SUMMARY.read_text(), "B311 replay differs")
    else:
        print(result, end="")
