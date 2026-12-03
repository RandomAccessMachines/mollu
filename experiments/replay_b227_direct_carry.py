"""Recheck the archived B227 native scalar result and key union."""

import argparse
import json
from hashlib import sha256
from math import isfinite

from experiments.periodic_state_screen import center, digest, read
from experiments.protected_carrier_fixture import fixture


RAW = "benchmarks/batch-227-native-direct-carry-raw.json"
SOURCE = "experiments/quantized/stories_b227_direct_carry_test.go"
B208 = "benchmarks/batch-208-canonical-odd-rgsw.json"
Q, P, T, N = 87961108481, 4503599627763713, 193, 512


def one_tap_at(address):
    for v in (address % 4096, address % 4096-4096):
        k = (v+32)//64
        if -16 <= k <= 16 and abs(v-64*k)<=27:
            return k
        for other in (v-2048, v+2048):
            k = (other+32)//64
            if -16 <= k <= 16 and abs(other-64*k)<=27:
                return -k
    return 0


def check_linear(note, expected, require_all=True):
    argument = note["unwrapped_constant"]
    assert note["expected_constant"] == expected
    assert note["constant_q_wrap"] == 0 and center(argument,Q) == argument
    assert note["decoded_constant"] == argument%T == expected%T
    assert note["maximum_abs_unwrapped_argument"] >= abs(argument)
    if require_all:
        assert note["wrapped_coordinates"] == note["field_mismatches"] == 0


def check_weighted(note, expected):
    arg = int(note["unwrapped_argument"])
    assert note["centered_argument"] == center(arg,Q) == arg
    assert note["q_wrap_quotient"] == "0" and note["observed_field_residue"] == arg%T == expected
    return arg


def summarize(raw):
    assert raw["execution_ok"] and raw["first_incomplete_stage"] == "none"
    assert (raw["physical_degree"], raw["logical_degree"],raw["q"],raw["p"],raw["t"]) == (N,4*N,Q,P,T)
    assert raw["schema"] == "mollu/batch-227/native-direct-carry/v1"
    assert raw["timing_class"] == "diagnostic_correctness" and raw["key_draws"] == 1 and raw["target_weight"] == 32
    assert raw["new_test_sha256"] == digest(SOURCE)
    for key in ("binary_sha256","new_test_sha256"):
        assert len(bytes.fromhex(raw[key])) == 32
    public = fixture()
    donor, rotor, weight = (raw[k] for k in ("donor","carry","weighted"))
    expected_fixture = sha256((json.dumps(public,separators=(",",":"))+"\n").encode()).hexdigest()
    assert donor["b220_fixture_sha256"] == expected_fixture and donor["qk_fixture_sha256"] == public["qk_sha256"]
    assert donor["value_fixture_sha256"] == public["value_sha256"] and donor["tokens"] == public["tokens"]
    lane = public["lanes"][0]
    address = donor["actual_rounded_address"]
    entry, = [row for row in lane["chart"] if row["address"] == address]
    assert entry["in_archived_guard"] and donor["in_original_address_guard"]
    phase_address = donor["projected_phase_in_address_cells"]
    assert isfinite(phase_address) and abs(phase_address-lane["gap_f40"]/2**31)<1
    j = center(entry["codes"][0],T)
    d = lane["difference_f13"]
    assert (entry["codes"][0],lane["gap_f40"],d) == (donor["canonical_chart_code"],donor["exact_gap_f40"],donor["value_difference_f13"])
    assert 0 < donor["donor_carrier_external_products"] <= 687*32

    sample = rotor["independent_B223_sample"]
    z,v,k,eta = (sample[key] for key in ("lifted_integer_phase","rounded_integer_phase","center_carry","raw_chart_phase_error"))
    assert sample["guarded_raw_eta"] and z == P*k+eta and 6*abs(eta) <= P
    assert sample["rounding_defect_pv_minus_64z"] == P*v-64*z and 2*abs(P*v-64*z) <= 33*P
    assert abs(v-64*k) <= 27 and -16 <= k <= 16 and k == rotor["true_guarded_carry"]
    assert rotor["full_signed_address_mod_4096"] == v%4096 and rotor["signed_external_products"] == 4096
    assert len(rotor["four_rotated_strands"]) == 4 and rotor["constant_trace_galois_actions"] == 9
    for lane, note in enumerate(rotor["four_rotated_strands"]):
        check_linear(note, one_tap_at(v+lane))
    carry = rotor["direct_projected_carry"]
    check_linear(carry, k)
    assert weight["quotient_at_zero"] == j-k and weight["rns_limb_quotients_checked"] == 2*N
    assert weight["degree_one_phase_quotients_checked"] == weight["value_prefix_phase_checks"] == N
    corrected = weight["q_gain_after_adding_direct_carry"]
    check_linear(corrected,j,False)
    assert corrected["unwrapped_constant"] == j-k+carry["unwrapped_constant"]
    check_linear(weight["prepared_same_value_gain"],j)
    expected = (j*d)%T
    assert expected == weight["expected_field_residue"]
    before = check_weighted(weight["selected_before_relin"],expected)
    after = check_weighted(weight["selected_after_relin"],expected)
    check_weighted(weight["prepared_before_relin"],expected)
    check_weighted(weight["prepared_after_relin"],expected)
    off = int(weight["weighted_off_constant_term"])
    assert off%T == 0 and before == int(weight["weighted_constant_term"])+off
    assert after == before + T*weight["weighted_relin_phase_error"]

    keys = donor["issued_b220_keys"] + rotor["constant_trace_keys"] + [rotor["native_signed_selector_bank"]]
    assert len({key["sha256"] for key in keys}) == len(keys) == 32
    key_bytes = sum(key["bytes"] for key in keys)
    budget = read(B208)["cost"]["B168_complete_serialized_key_bytes"]
    return {"source_revision":raw["source_revision"],"actual_carry":k,"actual_v":v,
            "carry_native_phase_error":(carry["unwrapped_constant"]-k)//T,"selected_weighted_residue":expected,
            "off_constant_gain_mismatches":corrected["field_mismatches"],"selected_weighted_argument":after,
            "uncorrected_shift_if_no_q_wrap":eta*d*pow(P,-1,T)%T,"actual_eval_key_wire_bytes":key_bytes,
            "excess_over_B168_eval_key_bytes":key_bytes-budget,"receipt_sha256":digest(RAW)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = summarize(read(RAW))
    if args.verify:
        print(f"Exact archived scalar checks passed for {RAW}")
    else:
        print(json.dumps(result,indent=2,sort_keys=True))


if __name__ == "__main__":
    main()
