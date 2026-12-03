"""Replay B225 selected phases, data binding and prepared word comparisons."""

import argparse
import hashlib
import json
from pathlib import Path

from experiments.periodic_state_screen import center
from experiments.protected_carrier_fixture import fixture

Q, P = 87_961_108_481, 4_503_599_627_763_713
ARCHIVE = Path("benchmarks/batch-225-early-carry-native.json")
CALIBRATION = Path("benchmarks/batch-220-protected-carrier-native.json")
PREPARED = ("prepared_carry_early", "fused_remainder_early", "fresh_canonical_q")
ALL = PREPARED + ("uncorrected_early", "ordinary_late_qp")


def replay(record):
    assert record["schema"] == "mollu/batch-225/prepared-early-carry/v1"
    assert record["source_revision"] == "0af976f42335af50a42d0d234c5e9badafd7bb0e"
    assert len(bytes.fromhex(record["binary_sha256"])) == 32
    assert record["relinearization"]["bytes"] == 16_480
    blob = CALIBRATION.read_bytes()
    assert hashlib.sha256(blob).hexdigest() == record["calibration_sha256"]
    data = fixture()
    compact = json.dumps(data, separators=(",", ":")).encode() + b"\n"
    assert hashlib.sha256(compact).hexdigest() == record["fixture_sha256"]
    calibration = json.loads(blob)["results"]

    maxima = {mode: 0 for mode in ALL}
    successes = dict.fromkeys(ALL, 0)
    count = 0
    for h, source in enumerate(calibration):
        lane = data["lanes"][h]
        for raw in source["outputs"]:
            row = record["cases"][count]
            count += 1
            t, channel = raw["field"], raw["channel"]
            assert (row["head"], row["address"], row["channel"], row["field"]) == (h, source["switched_address"], channel, t)
            chart = next(entry for entry in lane["chart"] if entry["address"] == row["address"])
            j, d = center(chart["codes"][channel], t), lane["difference_f13"]
            assert (row["gain_at_zero"], row["constant_value_f13"]) == (j, d)
            eta, k = row["unaligned_error_at_zero"], row["carry_at_zero"]
            assert row["carry_kind"] == "fresh_prepared_carry_and_remainder"
            assert abs(eta-int(raw["raw_chart_error_at_constant"])) <= 19*t
            z, v = row["centered_limb_phase_at_zero"], row["rounded_grid_phase_at_zero"]
            assert abs(z) <= 33*(P-1)//2 and z == eta+P*k
            assert 2*abs(P*v-64*z) <= 33*P and abs(eta) <= P//6
            assert row["p_over_six_guard"]
            assert row["protected_remainder_reference"] == (v+32) % 64
            assert v+32-row["protected_remainder_reference"] == 64*k
            assert row["ambient_eta_outside_p_half"] > 0
            assert len(bytes.fromhex(row["same_realized_q_value_sha256"])) == 32

            expected = j*d % t
            for mode in ALL:
                run = row[mode]
                after = run["argument_with_relin"]
                before = after - t*run["relin_residual"]
                assert run["both_arguments_in_q_half"] == (max(abs(before), abs(after)) <= Q//2)
                assert run["both_arguments_in_q_half"] and run["expected"] == expected
                assert run["before_relin_decoded"] == center(before, Q) % t
                assert run["decoded"] == center(after, Q) % t
                if mode in PREPARED:
                    assert run["decoded"] == expected
                elif mode == "uncorrected_early":
                    assert run["decoded"] == (j-k)*d % t
                else:
                    assert run["decoded"] == (expected+eta*d*pow(P, -1, t)) % t
                assert run["product_and_relin_process_cpu_ns"] >= 0
                maxima[mode] = max(maxima[mode], abs(after))
                successes[mode] += run["decoded"] == expected
    assert count == len(record["cases"]) == 16
    return {"computed_native_rows": count, "selected_successes": successes, "maximum_decoder_argument": maxima}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=ARCHIVE)
    args = parser.parse_args()
    print(json.dumps(replay(json.loads(args.archive.read_bytes())), sort_keys=True))


if __name__ == "__main__":
    main()
