"""Recompute B234 chart, carry and paired full-vector integer evidence."""

import argparse
from hashlib import sha256
import json
import math
import struct

from experiments.b233_donor_overlay import DONOR_SHA
from experiments.b234_weighted_overlay import CARRY_SHA, carry_payload, donor_payload
from experiments.execution_provenance import is_digest, require, strict_json
from experiments.periodic_state_screen import VALUE_FIXTURE
from experiments.protected_carrier_fixture import fixture
from experiments.replay_b227_direct_carry import one_tap_at
from experiments.replay_b228_fused_projection import product
from experiments.replay_b233_block_rotor import N, P, Q, R, RANK, ROOT, T, center, exact_arm


BENCH = ROOT / "benchmarks/batch-234-weighted-block-donor"
SRC = "f986787374a7a29b403e93c1e82a5e5283729610"
BINARY = "3a19465f54e08465d5ec452364784057d2804c677a834bae9b09cb800ebdbe03"
WIDTH = 64


def wire(record, name, size):
    require(record["name"] == name and record["bytes"] == size and is_digest(record["sha256"]), f"{name} wire identity")


def phase(record, expected, actual):
    require(len(expected) == len(actual) == N and record["expected_constant"] == expected[0]
            and record["unwrapped_constant"] == actual[0] and record["decoded_constant"] == expected[0] % T
            and record["constant_q_wrap"] == record["wrapped_coordinates"] == record["field_mismatches"] == 0
            and record["maximum_abs_unwrapped_argument"] == max(map(abs, actual))
            and all(center(a, Q) == a and (a-b) % T == 0 for a, b in zip(actual, expected, strict=True)), "native full coefficient phase")


def weighted_phase(record, name, expected, model, degree):
    require(len(model) == N and list(map(int, record["unwrapped_arguments"])) == model
            and record["decoded_residues"] == [center(x, Q) % T for x in model] == [x % T for x in expected]
            and all(center(x, Q) == x for x in model)
            and record["sixty_four_feature_mismatches"] == record["padding_mismatches"] == record["centered_q_wraps"] == 0
            and int(record["max_abs_unwrapped_argument"]) == max(map(abs, model)), "weighted full-vector zero-wrap contract")
    wire(record["ciphertext"], name, 8510 if degree == 1 else 12622)


def weighted(record, name, expected, value, chart):
    gain = record["gain_unwrapped_arguments"]
    phase(record["gain"], [chart]+[0]*(N-1), gain)
    before = product(gain, value)
    after = [x+T*e for x, e in zip(before, record["native_relin_phase_deltas"], strict=True)]
    weighted_phase(record["before_relin"], name+"_before", expected, before, 2)
    weighted_phase(record["after_relin"], name+"_after", expected, after, 1)
    require(record["name"] == name, "weighted path identity")
    return {"after_relin_maximum": max(map(abs, after)), "before_relin_maximum": max(map(abs, before)),
            "after_relin_first_residue": record["after_relin"]["decoded_residues"][0],
            "active_and_padded_zero_wrap_each_stage": [WIDTH, N-WIDTH]}


def protected(arm, chart_receipt, expected, value, value_wire, chart):
    name = arm["name"]
    require(arm["first_incomplete_stage"] == "none" and arm["passed"] is True
            and arm["used_protected_chart"]["sha256"] == chart_receipt["chart_ciphertext"]["sha256"]
            and arm["used_shared_q_value"] == value_wire, f"{name} own chart and shared value")
    carry = arm["own_centered_carry"]
    raw = carry["independent_B223_sample"]
    z, v, k, eta = (raw[key] for key in ("lifted_integer_phase", "rounded_integer_phase", "center_carry", "raw_chart_phase_error"))
    require(z == P*k+eta and eta == int(chart_receipt["selected_raw_chart_error"]) and 6*abs(eta) <= P
            and raw["guarded_raw_eta"] and raw["rounding_defect_pv_minus_64z"] == P*v-64*z
            and 2*abs(P*v-64*z) <= 33*P and abs(v-64*k) <= 27
            and carry["true_guarded_carry"] == k and carry["full_signed_address_mod_4096"] == v%4096
            and carry["last_stage"] == "exact_unprojected_direct_table" and carry["signed_external_products"] == 4096
            and is_digest(carry["signed_torus_public_words_sha256"]), f"{name} guarded signed carry lineage")
    carries = arm["checked_signed_carry_strand_arguments"]
    for i, (diag, actual) in enumerate(zip(carry["four_rotated_strands"], carries, strict=True)):
        want = [one_tap_at(v+i+4*j) for j in range(N)]
        phase(diag, want, actual)
        wire(diag["ciphertext"], f"rotated_strand_{i}", 8510)
    require(len(carries) == 4 and one_tap_at(v) == k, f"{name} complete unprojected carry")
    q, qw = arm["own_native_quotient"], arm["quotient_integer_arguments"]
    require(len(qw) == N and q["rns_limb_quotients_checked"] == 2*N and q["degree_one_phase_quotients_checked"] == N
            and q["quotient_at_zero"] == qw[0] == chart-k, f"{name} original centered quotient")
    trace, output = arm["fused_constant_projection"], arm["weighted_output"]
    constant = qw[0]+carries[0][0]
    gain = output["gain_unwrapped_arguments"]
    trace_residual = [g-(constant if i == 0 else 0) for i, g in enumerate(gain)]
    require(output["effective_galois_actions"] == 9 and trace["input_constant_argument"] == constant
            and trace["ciphertext"]["sha256"] == output["gain"]["ciphertext"]["sha256"]
            and all(x % T == 0 for x in trace_residual)
            and max(abs(x)//T for x in trace_residual) == trace["max_abs_native_trace_phase_error"],
            f"{name} one Trace of actual quotient and carry")
    return {"raw_chart_error": eta, "full_v": v, "true_carry": k, "retained_carry_argument_at_zero": carries[0][0],
            "selected_quotient": qw[0], "projected_gain_argument_at_zero": gain[0],
            **weighted(output, name, expected, value, chart)}


def replay():
    raw = BENCH.with_name(BENCH.name+"-raw.json").read_bytes()
    obs = strict_json(raw)
    require(obs["schema"] == "mollu/batch-234/weighted-block-donor/v1" and obs["source_revision"] == SRC and obs["binary_sha256"] == BINARY
            and obs["go"] == "go1.25.2" and obs["goarch"] == "arm64" and obs["goos"] == "darwin" and obs["lattigo"] == "v6.2.0"
            and (obs["n"], obs["rank"], obs["t"], obs["q"], obs["p"], obs["r"], obs["width"]) == (N, RANK, T, Q, P, R, WIDTH)
            and obs["target_weight"] == 32 and obs["key_draws"] == 1
            and obs["sample_error"] == {"Type": "DiscreteGaussian", "Sigma": 3.2, "Bound": 19.2}
            and (obs["gomaxprocs"], obs["gogc"], obs["gomemlimit"]) == (2, "100", "2500MiB"), "frozen actual profile")
    driver = ROOT / "experiments/quantized/stories_b234_weighted_block_donor_test.go"
    require(obs["driver_sha256"] == sha256(driver.read_bytes()).hexdigest()
            and obs["original_donor_sha256"] == DONOR_SHA and obs["overlaid_donor_sha256"] == sha256(donor_payload()).hexdigest()
            and obs["original_carry_sha256"] == CARRY_SHA and obs["overlaid_carry_sha256"] == sha256(carry_payload()).hexdigest(),
            "immutable original and generated overlay source identity")
    log = BENCH.with_suffix(".log").read_text()
    require(obs["execution_ok"] is True and obs["first_incomplete_stage"] == "none" and obs["timing_class"] == "diagnostic_correctness"
            and log.endswith("\nPASS\n") and all(f"--- PASS: TestBatch234WeightedBlockDonor/{s}" in log
                                                 for s in ("sequential", "fused", "prepared_reference")), "native matched completion")
    b220 = fixture()
    d, pair, work = obs["donor"], obs["pair"], obs["weight"]
    lane, address = b220["lanes"][0], d["actual_rounded_address"]
    entry, = [c for c in lane["chart"] if c["address"] == address]
    coordinate = d["projected_phase_in_address_cells"]
    require(d["b220_fixture_sha256"] == sha256((json.dumps(b220, separators=(",", ":"))+"\n").encode()).hexdigest()
            and d["qk_fixture_sha256"] == b220["qk_sha256"] and d["value_fixture_sha256"] == b220["value_sha256"]
            and d["tokens"] == b220["tokens"] and len({x["sha256"] for x in d["independently_encrypted_qk"] if is_digest(x["sha256"])}) == 9
            and lane["head"] == 0 and d["exact_gap_f40"] == lane["gap_f40"] and d["in_original_address_guard"] is True
            and entry["in_archived_guard"] and entry["codes"][0] == d["canonical_chart_code"]
            and math.isfinite(coordinate) and abs(coordinate-lane["gap_f40"]/2**31) < 1,
            "actual encrypted F40 request, address and chart")
    require(d["binary_projected_dimension"] == 687 and 0 <= d["binary_projected_support"] <= 229
            and pair["checked_one_hot_blocks"] == 229 and is_digest(pair["shared_public_round_words_sha256"])
            and is_digest(d["protected_f40_gap"]["sha256"]), "actual one-hot donor and public rounding")
    names = ("sequential", "fused")
    rounds, blocks = pair["public_nonzero_mask_words"], pair["public_nonempty_blocks"]
    require(0 < blocks <= 229 and blocks <= rounds <= 3*blocks and d["donor_carrier_external_products"] == rounds*RANK,
            "actual public skip accounting")
    observed = [exact_arm(arm, name, lane, rounds, blocks) for arm, name in zip(pair["arms"], names, strict=True)]
    a, b = (arm[0] for arm in observed)
    deltas = [abs(center(y-x, Q*P)) for x, y in zip(a, b, strict=True)]
    require(pair["paired_maximum_abs_error_difference"] == str(max(deltas))
            and pair["nonzero_paired_error_differences"] == sum(x != 0 for x in deltas)
            and not work["legacy_donor_carrier_miss"] and pair["arms"][0]["chart_ciphertext"]["sha256"] == d["actual_chart_ciphertext"]["sha256"],
            "same actual donor pairing")

    values = work["one_shared_value"]
    fixture_data = (ROOT / VALUE_FIXTURE).read_bytes()
    row = strict_json(fixture_data)["pairs"][0]
    plain = [u-v for u, v in zip(row["u"][0], row["v"][0], strict=True)] + [0]*(N-WIDTH)
    difference = values["actual_value_arguments"]
    e = [v-u for u, v in zip(plain, difference, strict=True)]
    chart = center(entry["codes"][0], T)
    expected = [chart*x for x in plain]
    require(len(plain) == N and row["tokens"] == b220["tokens"] and plain[0] == d["value_difference_f13"]
            and values["B132_values_sha256"] == sha256(fixture_data).hexdigest() == b220["value_sha256"]
            and values["padded_signed_difference_sha256"] == sha256(b"".join(struct.pack("<q", x) for x in plain)).hexdigest()
            and values["padded_clear_numerators"] == expected and values["value_prefix_phase_checks"] == N
            and all(x % T == 0 for x in e) and max(abs(x)//T for x in e) == values["max_abs_native_value_phase_error"] <= 19,
            "one issued value and actual prefix residual")
    wire(values["issued_qp_vector"], "native_64_F13_values_at_qp", 16718)
    wire(values["same_q_limb_vector"], "q_limb_of_native_F13_vector", 8510)
    arms = work["protected_arms"]
    require([arm["name"] for arm in arms] == list(names) and work["prepared_passed"] is True
            and work["prepared_same_value_control"]["effective_galois_actions"] == 0, "three executed expected arms")
    outputs = {arm["name"]: protected(arm, carry, expected, difference, values["same_q_limb_vector"], chart)
               for arm, carry in zip(arms, pair["arms"], strict=True)}
    outputs["prepared_reference"] = weighted(work["prepared_same_value_control"], "prepared_reference", expected, difference, chart)

    donor_keys = d["issued_b220_keys"]
    initial, relin = (next(k for k in donor_keys if k["name"] == label) for label in ("qPR_binary_switch_rows", "receiver_relin"))
    trace, signed = work["checked_final_trace_keys"], work["checked_final_signed_bank"]
    require(initial["sha256"] == pair["shared_unchanged_selector_sha256"] and work["signed_carry_and_trace_issuances"] == work["exact_carry_and_trace_reuses"] == 1
            and len(trace) == 9 and relin == work["checked_final_common_relin"]
            and all(arm["own_centered_carry"]["native_signed_selector_bank"] == signed
                    and arm["own_centered_carry"]["constant_trace_keys"] == trace for arm in arms), "exact realized key reuse")
    keys = donor_keys+trace+[signed]
    require(len({key["sha256"] for key in keys if is_digest(key["sha256"])}) == len(keys) == 32, "complete actual key union")
    return {"schema": "mollu/batch-234/weighted-block-donor-replay/v1", "raw_sha256": sha256(raw).hexdigest(),
            "source_revision": SRC, "binary_sha256": BINARY, "address": address, "same_value_output_equality": True,
            "ordered_donors": {name: item[1] for name, item in zip(names, observed, strict=True)},
            "ordered_arms": outputs, "paired_carrier_error_difference_peak": max(deltas),
            "complete_eval_key_wire_bytes": sum(key["bytes"] for key in keys), "timing_eligible": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = json.dumps(replay(), indent=2, allow_nan=False)+"\n"
    if args.verify:
        require(result == BENCH.with_name(BENCH.name+"-replay.json").read_text(), "B234 exact replay changed")
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
