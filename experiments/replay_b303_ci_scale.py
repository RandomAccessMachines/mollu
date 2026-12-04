"""Replay the B303 public CI scale screen and archived encrypted correctness."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path

from experiments.replay_b242_fresh_client import check, digest as file_digest, load, valid_hash
from experiments.replay_b254_native_four_key_fold import parse_hex
from experiments.replay_b302_dense_native import error_rows, packet_sizes
from experiments.stories_b301_full_occupancy_bgv import (
    ARCHIVE, BENCH, CKKS_Q, COHORTS, JOINT, MODEL, N, ROOT, cohort_inputs, digest, pinned, point_layer,
)


STEM = "batch-303-ci-scale"
SOURCE = "deea1a4295b1c7a0cf5db3b710e525898fe67ebd"
CALIBRATION_DOMAIN = "mollu/b303/public-calibration/v1"
DRIVER = ROOT / "experiments/quantized/two_stage_b303_ci_scale_test.go"
SPEC = ROOT / "research/batches/303-ci-scale-spec.md"
RAW = BENCH / (STEM + "-raw.json")
LOG = BENCH / (STEM + ".log")
SUMMARY = BENCH / (STEM + "-replay.json")
MULTIPLIERS = (96, 112, 128, 144, 160, 166)


def scale_round(value):
    exponent = value.numerator.bit_length() - value.denominator.bit_length()
    power = Fraction(2) ** exponent
    if value < power:
        power /= 2
    ulp = power / 2**127
    return round(value / ulp) * ulp


def calibration(model):
    features, score_sums = [], [0] * 10
    first, second = model["model"]["first"], model["model"]["second"]
    for slot in range(N):
        word = sha256(CALIBRATION_DOMAIN.encode() + slot.to_bytes(8, "little")).digest()[:16]
        values = [(byte >> shift) & 3 for byte in word for shift in (0, 2, 4, 6)]
        features.append(values)
        hidden = point_layer(values, first, "edge", first["centers"], True)
        centered_scores = point_layer(hidden, second, "square", model["output_envelope"]["centers"], False)
        score_sums = [a + b for a, b in zip(score_sums, centered_scores, strict=True)]
    return digest(features), score_sums


def phase_range(note):
    minimum, maximum = note["minimum"], note["maximum"]
    check(type(minimum) is type(maximum) is int and minimum <= maximum and note["coordinates"] == 10 * N,
          "malformed coefficient extrema or coverage")
    for column, index in (note["min_column_coefficient"], note["max_column_coefficient"]):
        check(0 <= column < 10 and 0 <= index < N, "phase witness out of range")
    return minimum, maximum


def replay(binary=None):
    record, raw_digest = load(RAW)
    check((record["schema"], record["status"], record["source_revision"]) ==
          ("mollu/b303-ci-scale/v1", "complete", SOURCE), "execution incomplete or source changed")
    check(record["spec_sha256"] == file_digest(SPEC) and record["b301_sha256"] == file_digest(ARCHIVE),
          "B303 spec or dense input source changed")
    check(valid_hash(record["binary_sha256"]) and
          (binary is None or record["binary_sha256"] == file_digest(binary)), "unbound binary")
    check((record["gomaxprocs"], record["gogc"], record["gomemlimit"]) == (1, 100, "2200MiB"),
          "frozen worker environment changed")
    check((tuple(record["q"]), record["p"], record["slots"], record["ring"]) ==
          (CKKS_Q, [], N, "ConjugateInvariant"), "realized CI basis changed")
    check(record["secret"] == {"Type": "Ternary", "P": 2 / 3} and
          record["error"] == {"Type": "DiscreteGaussian", "Sigma": 3.2, "Bound": 19.2}, "samplers changed")
    model = pinned(MODEL)
    calibration_hash, score_sums = calibration(model)
    check((record["calibration_domain"], record["calibration_rows"], record["calibration_sha256"], record["model_sha256"]) ==
          (CALIBRATION_DOMAIN, N, calibration_hash, MODEL[1]), "public calibration or model changed")

    q0, q1, q2 = CKKS_Q
    screen = record["public_screen"]
    check(tuple(row["multiplier"] for row in screen) == MULTIPLIERS, "public multiplier roster changed")
    admitted, peaks = [], []
    for row in screen:
        initial = Fraction(row["multiplier"] * 2**22)
        hidden = scale_round(scale_round(initial**2) / q2)
        final = scale_round(scale_round(hidden**2) / q1)
        check([parse_hex(row[field]) for field in ("input_scale_hex", "hidden_scale_hex", "final_scale_hex")] ==
              [initial, hidden, final], "native scale arithmetic disagrees with exact 128-bit rounding")
        clear = row["public_clear_phase"]
        minimum, maximum = phase_range(clear)
        # The observed extrema are the DC coefficients. Recompute those witnesses
        # from the exact score sums and the native encoder's binary64 scale.
        for bound, witness, choose in ((minimum, "min_column_coefficient", min), (maximum, "max_column_coefficient", max)):
            word = choose(score_sums)
            check(clear[witness] == [score_sums.index(word), 0] and bound == round((word / N) * float(final)),
                  "public DC witness disagrees with the model scores")
        peak = max(-minimum, maximum)
        decision = 8 * peak <= 3 * q0
        check(row["admitted"] is decision, "public headroom rule changed")
        if decision:
            admitted.append(row["multiplier"])
        peaks.append(peak)
    selected = max(admitted, default=0)
    check(selected == record["selected_multiplier"], "selected CI scale was not the largest admitted")

    inputs, refs, real_count = cohort_inputs(model["model"], pinned(JOINT))
    holdout_digest = digest(inputs)
    check((record["fixture_sha256"], record["holdout_quantized_sha256"], record["holdout_group_lengths"], record["complex_gate"]) ==
          (COHORTS[1], holdout_digest, [1024, 512, N - real_count], 0.25) and holdout_digest != calibration_hash,
          "incorrect encrypted qualification population or gate")
    draws = record["draws"]
    check([row["draw"] for row in draws] == [0, 1], "missing encrypted draw")
    request, reply = packet_sizes(CKKS_Q)
    requests, replies, results = set(), set(), []
    for row in draws:
        check((row["request_bytes"], row["reply_bytes"], row["request_ciphertexts"], row["reply_ciphertexts"],
               row["evaluation_bank_bytes"]) == (request, reply, 64, 10, 0), "wrong physical packets or key bank")
        check(all(valid_hash(row[key]) for key in ("request_sha256", "reply_sha256")), "missing frame digest")
        requests.add(row["request_sha256"])
        replies.add(row["reply_sha256"])
        hidden = error_rows(row["hidden_by_group"], refs, 0, record["complex_gate"])
        final = error_rows(row["release_by_group"], refs, 2, record["complex_gate"])
        check((row["hidden_pass"], row["release_pass"], row["qualified"]) == (hidden, final, hidden and final),
              "encrypted decision disagrees with score gate")
        low, high = phase_range(row["reply_phase"])
        check((row["negative_headroom"], row["positive_headroom"]) == (q0 // 2 + low, q0 // 2 - high) and
              min(row["negative_headroom"], row["positive_headroom"]) >= 0, "reply phase headroom changed")
        results.append({"draw": row["draw"], "qualified": row["qualified"],
                        "maximum_hidden_error": max(g["max_complex_error"] for g in row["hidden_by_group"]),
                        "maximum_score_error": max(g["max_complex_error"] for g in row["release_by_group"]),
                        "headroom": [row["negative_headroom"], row["positive_headroom"]]})
    check(len(requests) == len(replies) == 2, "request or reply replayed across draws")
    check(record["accepted"] is all(row["qualified"] for row in results), "aggregate acceptance changed")
    return {"source_revision": SOURCE, "raw_sha256": raw_digest, "log_sha256": file_digest(LOG),
            "driver_sha256": file_digest(DRIVER), "selected_multiplier": selected, "public_peak_coefficients": peaks,
            "request_bytes": request, "reply_bytes": reply, "accepted": record["accepted"], "draws": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = replay(args.binary)
    if args.verify:
        archived, _ = load(SUMMARY)
        check(result == archived, "B303 replay differs from archived summary")
        print("B303 public screen, exact scale arithmetic and encrypted receipt reproduced")
    else:
        print(json.dumps(result, allow_nan=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
