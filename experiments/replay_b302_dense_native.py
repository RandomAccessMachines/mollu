"""Replay the B302 dense native classifier receipt without a native rerun."""

import argparse
import json
from math import hypot, isfinite, prod, ulp

from experiments.replay_b242_fresh_client import check, digest as file_digest, load
from experiments.replay_b242_fresh_client import valid_hash
from experiments.stories_b301_full_occupancy_bgv import (
    ARCHIVE, BENCH, CKKS_Q, COHORTS, JOINT, MODEL, N, Q, ROOT, T,
    cohort_inputs, digest, pinned,
)

STEM = "batch-302-dense-native"
SOURCE_REVISION = "69aa207747afd53668de9fb31afd5af1eb318146"
DRIVER = ROOT / "experiments/quantized/two_stage_b302_dense_native_test.go"
DRIVER_AT_EXECUTION = "8c2804b27ac28596f2fe56ad5999948c2116efe19cdd84ed984779082fc29c58"
DRIVER_WITH_B303_INSPECTION = "72dd80cbb3162725b32ed64c63ea4f82608a2e39ff475772adc8561265008c02"
SPEC = ROOT / "research/batches/302-dense-native-spec.md"
RAW = BENCH / (STEM + "-raw.json")
LOG = BENCH / (STEM + ".log")
SUMMARY = BENCH / (STEM + "-replay.json")
GROUPS = ("confirmation", "archived_pilot", "synthetic")
BOUNDS = (0, 1024, 1536, N)
BGV, CI = "bgv-100-early-packed", "ci-n4096-two-drops"


def packet_sizes(q):
    # The tight format has one 32-byte header per direction, and only active Q limbs.
    widths = [(prime - 1).bit_length() for prime in q]
    return 32 + 64 * 2 * N * sum(widths) // 8, 32 + 10 * 5 * N * widths[0] // 8


def phase_drop(note, level, degree, scale):
    q_in, q_out = prod(Q[:level + 1]), prod(Q[:level])
    prime = Q[level]
    scale_out = scale * pow(prime, -1, T) % T
    check((note["pre_level"], note["post_level"], note["degree"]) == (level, level - 1, degree),
          "BGV drop shape changed")
    check((int(note["input_modulus"]), int(note["output_modulus"]), note["dropped_prime"]) ==
          (q_in, q_out, prime), "BGV drop product changed")
    check((note["pre_scale_mod_t"], note["post_scale_mod_t"]) == (scale, scale_out),
          "BGV drop scale disagrees with the field inverse")
    check((note["component_quotient_checks"], note["phase_coordinate_checks"]) ==
          (10 * (degree + 1) * level * N, 10 * N), "BGV drop did not check all coordinates")
    check(note["wraps"] == note["wrap_residues"] == 0, "native centered BGV quotient wrap")
    before = int(note["max_abs_predrop_t_phase"])
    after = int(note["max_abs_postdrop_t_phase"])
    check(0 < 2 * before < q_in and 0 < 2 * after < q_out, "BGV phase peak is not centered")
    return scale_out


def error_rows(rows, refs, field, limit):
    check(len(rows) == len(GROUPS), "missing cohort gate")
    passed = True
    for i, row in enumerate(rows):
        lower, upper = BOUNDS[i:i+2]
        counters = [row[field] for field in ("nonfinite", "outside_gate", "wrong_rounded")]
        check(all(type(n) is int and 0 <= n <= 10 * (upper - lower) for n in counters),
              "invalid error counts")
        peak = row["max_complex_error"]
        observed = row["worst_observed_complex"]
        check(isfinite(peak) and peak >= 0 and len(observed) == 2 and all(map(isfinite, observed)),
              "nonfinite or malformed peak witness")
        check((peak > limit) == bool(row["outside_gate"]), "count disagrees with the recorded peak")
        if peak:
            slot, col = row["worst_slot"], row["worst_column"]
            check(lower <= slot < upper and 0 <= col < 10, "peak witness outside its cohort")
            expected = refs[slot][field][col]
            check(row["worst_expected"] == expected, "peak witness disagrees with the original model")
            magnitude = hypot(observed[0] - expected, observed[1])
            # Python hypot and Go cmplx.Abs can round differently on the same two binary64 words.
            check(abs(magnitude - peak) <= 2 * ulp(peak), "complex witness magnitude changed")
        passed = passed and not any(counters)
    return passed


def replay(raw, log):
    data, raw_sha = load(raw)
    # B303 added an optional reply inspector that the B302 test leaves disabled.
    check(file_digest(DRIVER) in (DRIVER_AT_EXECUTION, DRIVER_WITH_B303_INSPECTION),
          "unrecognized B302 driver revision")
    check((data["source_revision"], data["status"], data["schema"]) ==
          (SOURCE_REVISION, "complete", "mollu/b302-dense-classifier/v1"), "compiled source or completion changed")
    check(valid_hash(data["binary_sha256"]), "missing binary digest")
    check(data["spec_sha256"] == file_digest(SPEC) and data["b301_sha256"] == file_digest(ARCHIVE),
          "frozen spec or B301 model changed")
    check(data["model_sha256"] == MODEL[1] and data["fixture_sha256"] == COHORTS[1], "bad model or fixtures")
    inputs, refs, archive_count = cohort_inputs(pinned(MODEL)["model"], pinned(JOINT))
    check(archive_count == BOUNDS[2] and digest(inputs) == data["quantized_digest"], "full-width inputs changed")
    check(tuple(data["group_labels"]) == GROUPS and
          data["group_lengths"] == [b - a for a, b in zip(BOUNDS[:-1], BOUNDS[1:], strict=True)],
          "incorrect cohort boundaries")
    check(set(data["modes"]) == {BGV, CI}, "missing dense profile")
    requests, replies, result = set(), set(), {}
    for profile, ring, q, scale, limit in (
        (BGV, "Standard", Q, 1, 0),
        (CI, "ConjugateInvariant", CKKS_Q, 83 * 2**22, 0.25),
    ):
        mode = data["modes"][profile]
        check((mode["ring"], tuple(mode["q"]), mode["p"], mode["width"], float.fromhex(mode["input_scale"])) ==
              (ring, q, [], N, scale), "realized profile differs from B302")
        check(mode["secret"] == {"Type": "Ternary", "P": 2 / 3} and
              mode["error"] == {"Type": "DiscreteGaussian", "Sigma": 3.2, "Bound": 19.2},
              "realized secret or error law differs from B302")
        request, reply = packet_sizes(q)
        check([row["draw"] for row in mode["draws"]] == [0, 1], "missing key draw")
        decisions = []
        for row in mode["draws"]:
            actual = row["request_bytes"], row["reply_bytes"], row["request_ciphertexts"], row["reply_ciphertexts"]
            check(actual == (request, reply, 64, 10) and row["evaluation_bank_bytes"] == 0,
                  "unexpected frame sizes or evaluation keys")
            check(valid_hash(row["request_sha256"]) and valid_hash(row["reply_sha256"]), "missing packet identity")
            requests.add(row["request_sha256"])
            replies.add(row["reply_sha256"])
            hidden_pass = error_rows(row["hidden_by_group"], refs, 0, limit)
            release_pass = error_rows(row["release_by_group"], refs, 2, limit)
            check((row["hidden_pass"], row["release_pass"], row["qualified"]) ==
                  (hidden_pass, release_pass, hidden_pass and release_pass), "decision disagrees with errors")
            failure = ("hidden" if not hidden_pass else "release") if not row["qualified"] else None
            check(row.get("first_failure") == failure, "first failed endpoint changed")
            compact = {"draw": row["draw"], "qualified": row["qualified"], "first_failure": failure}
            for metric in ("hidden", "release"):
                compact[metric + "_by_group"] = {
                    group: {k: observed[k] for k in ("max_complex_error", "outside_gate", "wrong_rounded", "nonfinite")}
                    for group, observed in zip(GROUPS, row[metric + "_by_group"], strict=True)
                }
            if profile == BGV:
                hidden_scale = phase_drop(row["first_drop"], 2, 2, 1)
                phase_drop(row["final_drop"], 1, 4, hidden_scale**2 % T)
                compact["first_drop"] = row["first_drop"]
                compact["final_drop"] = row["final_drop"]
            decisions.append(compact)
        result[profile] = {"request_bytes": request, "reply_bytes": reply,
                           "total_bytes": request + reply, "observed_draws": decisions}
    check(len(requests) == len(replies) == 4, "duplicate request or reply digest")
    both = all(d["qualified"] for arm in result.values() for d in arm["observed_draws"])
    check(data["accepted"] is both, "overall acceptance changed")
    return {"schema": "mollu/b302-dense-native-replay/v1", "source_revision": SOURCE_REVISION,
            "raw_sha256": raw_sha, "log_sha256": file_digest(log), "driver_sha256": DRIVER_AT_EXECUTION,
            "all_draws_qualified": both, "profiles": result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = replay(RAW, LOG)
    if args.verify:
        archived, _ = load(SUMMARY)
        check(result == archived, "B302 replay differs from the archived summary")
        print("B302 receipt reproduced, including the CI release rejection")
    else:
        print(json.dumps(result, allow_nan=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
