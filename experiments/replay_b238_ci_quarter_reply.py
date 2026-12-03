"""Verify the CI quarter-reply qualification receipt and recompute its endpoints."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "benchmarks/batch-238-ci-quarter-reply-raw.json"
RESULT = ROOT / "benchmarks/batch-238-ci-quarter-reply-replay.json"
Q = [288230376150876161, 8273921, 33538049]
PROFILE = "ci-n4096-two-drops"
GO_INPUTS = ("two_stage_ci_quarter_reply_test.go", "two_stage_packed_reply_test.go",
             "two_stage_columns_test.go", "two_stage_transport_test.go", "two_stage_half_ring_test.go",
             "two_stage_digits_test.go", "go.mod", "go.sum")
COHORTS = ("extrema", "pilot", "confirmation0", "confirmation1")
SCALE = "1.578210862499394321055530621120945184716e+12"
ZERO = "0.000000000000000000000000000000000000000e+00"


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def nonnegative(value):
    return type(value) in (float, int) and isfinite(value) and value >= 0


def hash_string(value, size=64):
    return isinstance(value, str) and len(value) == size and all(c in "0123456789abcdef" for c in value)


def reject_nonfinite(word):
    raise ValueError(f"nonfinite JSON: {word}")


def score_gate(row):
    error = row["max_absolute_error"]
    incorrect = row["wrong_rounded_scores"]
    check(nonnegative(error) and type(incorrect) is int and 0 <= incorrect <= 5120 and
          type(row["finite"]) is bool and row["max_paired_complex_error"] == 0,
          "malformed sampled score evidence")
    passed = row["finite"] and incorrect == 0 and error <= 0.25
    check(row["passed"] is passed, "score-gate interpretation differs")
    return passed


def summarize(path, binary=None):
    raw = path.read_bytes()
    d = json.loads(raw, parse_constant=reject_nonfinite)
    check(d["schema"] == "mollu/batch-238/ci-quarter-reply/v1" and d["status"] == "complete",
          "incomplete or incompatible receipt")
    check(d["profile"] == PROFILE and
          (d["ciphertext_ring_degree"], d["projection_ring_degree"], d["queries_per_cohort"],
           d["source_reply_columns"], d["candidate_objects"], d["residues"]) == (4096, 512, 512, 10, 3, [0, 1, 2, 3]),
          "reply layout or workload mismatch")
    check(d["timing_class"] == "accuracy_only" and d["gomaxprocs"] == 1 and d["gogc_environment"] == "100" and
          d["transparent_coefficient_checks"] == sum(5 * n // 2 for n in (64, 4096)), "probe mismatches")
    check(hash_string(d["source_revision"], 40) and hash_string(d["binary_sha256"]), "missing executable binding")
    if binary is not None:
        check(d["binary_sha256"] == sha256(binary.read_bytes()).hexdigest(), "executable SHA-256 mismatch")
    for filename in GO_INPUTS:
        actual = sha256((ROOT / "experiments/quantized" / filename).read_bytes()).hexdigest()
        check(d["source_sha256"][filename] == actual, f"stale source binding for {filename}")
    for field, filename in (("model_sha256", "batch-046-learned-two-stage-model.json"),
                            ("fixture_sha256", "batch-047-columns-fixture.json")):
        check(d[field] == sha256((ROOT / "benchmarks" / filename).read_bytes()).hexdigest(), "fixture hash mismatch")
    check([row["key_block"] for row in d["rows"]] == [0, 1], "expected exactly two fresh blocks")
    widths = [(q - 1).bit_length() for q in Q]
    request = 32 + 64 * 2 * 4096 * sum(widths) // 8
    original = 32 + 10 * 5 * 4096 * widths[0] // 8
    candidate = 32 + 3 * 5 * 4096 * widths[0] // 8
    frame_headers, request_hashes = set(), set()
    results = []
    for block in d["rows"]:
        check(block["q"] == Q and block["p"] == [] and block["evaluation_bank_bytes"] == 0 and
              block["output_degree"] == 4 and block["output_level"] == 0, "key or modulus inventory mismatch")
        check(block["secret"] == {"Type": "Ternary", "P": 2/3} and
              block["error"] == {"Type": "DiscreteGaussian", "Sigma": 3.2, "Bound": 19.2}, "sampler mismatch")
        check(block["output_scale"] == {"Value": SCALE, "Mod": ZERO} and block["output_metadata"] == {
            "CiphertextMetaData": {"IsNTT": "0x01", "IsMontgomery": "0x00"},
            "PlaintextMetaData": {"IsBatched": "0x01", "IsBitReversed": "0x00",
                                  "LogDimensions": ["0x00", "0x09"], "Scale": block["output_scale"]},
        }, "terminal metadata mismatch")
        check(hash_string(block["candidate_frame_header"]), "missing frame fingerprint")
        frame_headers.add(block["candidate_frame_header"])
        check(tuple(o["batch"] for o in block["observations"]) == COHORTS, "cohort order mismatch")
        for row in block["observations"]:
            check(row["scores"] == 5120, "missing score observations")
            check((row["request_bytes"], row["original_reply_bytes"], row["candidate_reply_bytes"]) ==
                  (request, original, candidate), "incorrect wire accounting")
            check(type(row["packed_phase_mismatches"]) is int and
                  0 <= row["packed_phase_mismatches"] <= row["packed_phase_coordinates"] == 3 * 4096,
                  "incomplete exact phase differential")
            check(nonnegative(row["paired_max_absolute_difference"]) and
                  type(row["max_abs_selected_coefficient_delta"]) is int and
                  0 <= row["max_abs_selected_coefficient_delta"] <= Q[0] // 2 and type(row["paired_finite"]) is bool,
                  "invalid paired diagnostics")
            check(all(hash_string(row[f]) for f in ("request_sha256", "original_reply_sha256", "candidate_reply_sha256"))
                  and row["original_reply_sha256"] != row["candidate_reply_sha256"], "missing paired payload identity")
            request_hashes.add(row["request_sha256"])
            check(nonnegative(row["hidden_max_error"]) and type(row["hidden_passed"]) is bool and
                  (not row["hidden_passed"] or row["hidden_max_error"] <= 0.25), "invalid hidden-state gate")
            before, after = score_gate(row["original"]), score_gate(row["candidate"])
            passed = (before and after and row["hidden_passed"] and row["paired_finite"] and
                      row["packed_phase_mismatches"] == 0)
            check(row["passed"] is passed, "inconsistent cohort decision")
            results.append(row)
    check(len(frame_headers) == 1 and len(request_hashes) == 8, "unexpected request reuse or frame changes")
    admitted = all(row["passed"] for row in results)
    check(d["admitted"] is admitted, "inconsistent packed reply admission")
    return {"schema": "mollu/batch-238/ci-quarter-reply-replay/v1", "raw_sha256": sha256(raw).hexdigest(),
            "admitted": admitted, "paired_cohorts": len(results), "independent_key_blocks": len(d["rows"]),
            "scores_per_arm": sum(row["scores"] for row in results),
            "peak_absolute_complex_score_error": {
                name: max(row[name]["max_absolute_error"] for row in results) for name in ("original", "candidate")},
            "wrong_rounded_scores": {
                name: sum(row[name]["wrong_rounded_scores"] for row in results) for name in ("original", "candidate")},
            "max_paired_complex_difference": max(row["paired_max_absolute_difference"] for row in results),
            "max_selected_coeff_delta": max(row["max_abs_selected_coefficient_delta"] for row in results),
            "peak_hidden_error": max(row["hidden_max_error"] for row in results),
            "packed_phase_coordinates": sum(row["packed_phase_coordinates"] for row in results),
            "packed_phase_mismatches": sum(row["packed_phase_mismatches"] for row in results),
            "wire": {"request_bytes": request, "original_reply_bytes": original, "candidate_reply_bytes": candidate,
                     "total_bytes": {"original": request + original, "candidate": request + candidate},
                     "reply_relative_saving": str(Fraction(original - candidate, original)),
                     "complete_relative_saving": str(Fraction(original - candidate, request + original))}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=RAW)
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    text = json.dumps(summarize(args.raw, args.binary), indent=2, sort_keys=True) + "\n"
    if args.verify:
        if RESULT.read_text() != text:
            raise SystemExit(f"Exact receipt summary differs from {RESULT}")
        print(f"Exact receipt summary matches {RESULT}")
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
