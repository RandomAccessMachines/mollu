"""Recompute the guarded native B233 pair from its full carrier vectors."""

import argparse
from hashlib import sha256
import json
import math
from pathlib import Path

from experiments.b233_donor_overlay import DONOR_SHA, payload
from experiments.execution_provenance import is_digest, require, strict_json
from experiments.protected_carrier_fixture import fixture


ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks/batch-233-native-block-rotor"
SRC = "64c4ce0482f2ef8857e9d9bd83246fb8532ee880"
BINARY = "e21fdc2381ed4b68db90518e374439c41e36a9ebb718e1af77ad53d9ea079884"
N, RANK, T = 512, 32, 193
Q, P, R = 87961108481, 4503599627763713, 2305843009211662337


def center(x, m):
    return (x+m//2) % m-m//2


def chart_residual(chart, error):
    terms = []
    length = N*RANK
    for entry in chart:
        address = entry["address"]
        i = -address % length
        sign = (-1)**(((i+address)//length) % 2)
        terms.append(sign*center(entry["codes"][0], T)*error[i])
    return center(sum(terms), Q*P)


def exact_arm(arm, name, lane, rounds, blocks):
    errors = list(map(int, arm["centered_carrier_residuals"]))
    require(arm["name"] == name and len(errors) == N*RANK and len(arm["carrier_strands"]) == RANK, "carrier geometry")
    for j, strand in enumerate(arm["carrier_strands"]):
        require(strand["name"] == f"strand_{j}" and strand["bytes"] == 16718 and is_digest(strand["sha256"]), "native strand wire")
    peak = max(map(abs, errors))
    chart = chart_residual(lane["chart"], errors)
    require(peak == int(arm["carrier_maximum_abs_error"]) and arm["carrier_guard"] is True and peak < P//2,
            f"{name} exact carrier guard")
    require(chart == int(arm["selected_raw_chart_error"]) and arm["selected_chart_guard"] is True and 6*abs(chart) <= P,
            f"{name} exact selected chart guard")
    require(arm["gadget_contractions"] == rounds*RANK
            and arm["modeled_limb_transform_calls"] == 12*RANK*(rounds if name == "sequential" else blocks)
            and arm["allocated_bytes_during_rotor"] > 0, "rotor operation/allocator receipt")
    require(arm["chart_ciphertext"]["name"] == f"chart_{name}" and arm["chart_ciphertext"]["bytes"] == 16718
            and is_digest(arm["chart_ciphertext"]["sha256"]), "native chart wire")
    return errors, {"peak_carrier_error": peak, "selected_chart_error": chart, "guarded": True,
                    "modeled_limb_transforms": arm["modeled_limb_transform_calls"],
                    "gadget_contractions": arm["gadget_contractions"], "diagnostic_allocated_bytes": arm["allocated_bytes_during_rotor"]}


def replay():
    raw = BENCH.with_name(BENCH.name+"-raw.json").read_bytes()
    obs = strict_json(raw)
    require(obs["schema"] == "mollu/batch-233/native-block-rotor/v1" and obs["source_revision"] == SRC
            and obs["go"] == "go1.25.2" and obs["goarch"] == "arm64" and obs["goos"] == "darwin" and obs["lattigo"] == "v6.2.0"
            and (obs["n"], obs["rank"], obs["t"], obs["q"], obs["p"], obs["r"]) == (N, RANK, T, Q, P, R)
            and obs["target_weight"] == 32 and obs["key_draws"] == 1
            and obs["sample_error"] == {"Type": "DiscreteGaussian", "Sigma": 3.2, "Bound": 19.2}
            and (obs["gomaxprocs"], obs["gogc"], obs["gomemlimit"]) == (2, "100", "2500MiB"), "frozen actual profile")
    driver = ROOT / "experiments/quantized/stories_b233_block_rotor_test.go"
    require(obs["binary_sha256"] == BINARY and obs["driver_sha256"] == sha256(driver.read_bytes()).hexdigest()
            and obs["original_donor_sha256"] == DONOR_SHA and obs["overlaid_donor_sha256"] == sha256(payload()).hexdigest(),
            "source and single-call overlay pins")
    require(obs["execution_ok"] is True and obs["first_incomplete_stage"] == "none" and obs["timing_class"] == "diagnostic_correctness"
            and BENCH.with_suffix(".log").read_text().endswith("\nPASS\n"), "observed native completion")
    public = fixture()
    lane = public["lanes"][0]
    data, pair = obs["donor"], obs["pair"]
    expected_sha = sha256((json.dumps(public, separators=(",", ":"))+"\n").encode()).hexdigest()
    address = data["actual_rounded_address"]
    chart, = (c for c in lane["chart"] if c["address"] == address)
    coordinate = data["projected_phase_in_address_cells"]
    require(data["b220_fixture_sha256"] == expected_sha and data["qk_fixture_sha256"] == public["qk_sha256"]
            and data["value_fixture_sha256"] == public["value_sha256"] and data["tokens"] == public["tokens"]
            and lane["head"] == 0 and data["exact_gap_f40"] == lane["gap_f40"] and chart["in_archived_guard"]
            and data["in_original_address_guard"] is True and data["canonical_chart_code"] == chart["codes"][0]
            and math.isfinite(coordinate) and abs(coordinate-lane["gap_f40"]/2**31) < 1,
            "actual protected F40 fixture, address and chart")
    require(len({x["sha256"] for x in data["independently_encrypted_qk"] if is_digest(x["sha256"])}) == 9
            and is_digest(data["protected_f40_gap"]["sha256"]) and is_digest(pair["shared_public_round_words_sha256"])
            and data["binary_projected_dimension"] == 687 and 0 <= data["binary_projected_support"] <= 229,
            "native encrypted input and public-round identity")
    key, = (k for k in data["issued_b220_keys"] if k["name"] == "qPR_binary_switch_rows")
    require(key["sha256"] == pair["shared_unchanged_selector_sha256"] and is_digest(key["sha256"]) and key["bytes"] == 33888336
            and pair["checked_one_hot_blocks"] == 229, "same issuing material and exact sampler block support")
    rounds, blocks = pair["public_nonzero_mask_words"], pair["public_nonempty_blocks"]
    require(blocks <= rounds <= 3*blocks and 0 < blocks <= 229 and data["donor_carrier_external_products"] == rounds*RANK,
            "realized public mask skips")
    arm_pair = [exact_arm(arm, name, lane, rounds, blocks)
                for arm, name in zip(pair["arms"], ("sequential", "fused"), strict=True)]
    a, b = (item[0] for item in arm_pair)
    delta = [center(y-x, Q*P) for x, y in zip(a, b, strict=True)]
    different, peak = sum(w != 0 for w in delta), max(map(abs, delta))
    require(different == pair["nonzero_paired_error_differences"] and peak == int(pair["paired_maximum_abs_error_difference"])
            and pair["arms"][0]["chart_ciphertext"]["sha256"] == data["actual_chart_ciphertext"]["sha256"]
            and pair["arms"][0]["carrier_maximum_abs_error"] == data["carrier_peak_abs_error"], "paired carrier and donor join")
    require(pair["fused_raw_residue_storage_bytes"] == RANK*2*3*N*8
            and pair["full_monomial_payload_bytes"] == [2*N*N*i*8 for i in (2, 3)], "explicit live polynomial geometry")
    return {"schema": "mollu/batch-233/native-block-rotor-replay/v1", "raw_sha256": sha256(raw).hexdigest(),
            "source_revision": SRC, "binary_sha256": BINARY, "address": address,
            "observed_carrier_and_chart_pass": True, "weighted_pipeline_executed": False, "timing_eligible": False,
            "ordered_arms": {name: item[1] for name, item in zip(("sequential", "fused"), arm_pair, strict=True)},
            "paired_nonzero_error_differences": different, "paired_max_abs_error_difference": peak,
            "actual_serialized_selector_bank_bytes": key["bytes"], "actual_serialized_donor_bank_bytes": sum(k["bytes"] for k in data["issued_b220_keys"]),
            "raw_qpr_sum_bytes": pair["fused_raw_residue_storage_bytes"], "full_monomial_payload_bytes": pair["full_monomial_payload_bytes"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = json.dumps(replay(), indent=2, allow_nan=False)+"\n"
    if args.verify:
        require(result == BENCH.with_name(BENCH.name+"-replay.json").read_text(), "B233 exact replay changed")
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
