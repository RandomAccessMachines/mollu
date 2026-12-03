"""Recompute all B228 native field products from the archived integer arguments."""

import argparse
import json
import struct
from hashlib import sha256

from experiments.periodic_state_screen import VALUE_FIXTURE, center, digest, read
from experiments.protected_carrier_fixture import fixture
from experiments.replay_b227_direct_carry import P, Q, T, N


RAW = "benchmarks/batch-228-fused-constant-projection-raw.json"
SOURCE = "experiments/quantized/stories_b228_fused_projection_test.go"
WIDTH = 64


def product(gain, value):
    # Direct output-coordinate formulation keeps signed wrap and all
    # dense value-error terms. Python integers avoid floating-point casts.
    return [sum(a * value[(k-i) % N] * (1 if i<=k else -1) for i, a in enumerate(gain))
            for k in range(N)]


def check_stage(stage, expected, model):
    assert list(map(int, stage["unwrapped_arguments"])) == model
    residues = [center(x,Q)%T for x in model]
    assert residues == stage["decoded_residues"]
    wraps = sum(center(x,Q) != x for x in model)
    errors = [i for i, (a,b) in enumerate(zip(residues,expected,strict=True)) if a!=b%T]
    assert wraps == stage["centered_q_wraps"]
    assert sum(i<WIDTH for i in errors) == stage["sixty_four_feature_mismatches"]
    assert sum(i>=WIDTH for i in errors) == stage["padding_mismatches"]
    assert max(map(abs,model)) == int(stage["max_abs_unwrapped_argument"])
    return wraps,errors


def fixed_gain_bound(gain, plain):
    # Assume the ordinary q/P relin row phase and centered component
    # lowering, with signed H32 target and one unsigned digit below q.
    relin = (N*(Q-1)*19 + 33*((P-1)//2))//P
    assert relin == 16
    noise = T*(19*sum(map(abs,gain))+relin)
    ideal_bound = max(map(abs,product(gain,plain)))
    window = max(sum(abs(gain[(k-i)%N]) for i in range(WIDTH)) for k in range(N))
    pinned, bounded = ideal_bound+noise,2175*window+noise
    assert pinned < Q//2 and bounded < Q//2
    return {"bounded_value_width":WIDTH,"bounded_abs_value_word":2175,
            "conditional_per_coefficient_value_error":19,"conditional_relin_phase_error":relin,
            "absolute_gain_window":window,"pinned_D_decoder_ceiling":pinned,"bounded_D_decoder_ceiling":bounded}


def summarize(raw):
    assert raw["schema"] == "mollu/batch-228/fused-constant-projection/v1"
    assert raw["execution_ok"] and raw["first_incomplete_stage"] == "none"
    assert (raw["n"],raw["q"],raw["p"],raw["field"],raw["input_width"],raw["key_draws"]) == (N,Q,P,T,WIDTH,1)
    assert raw["new_test_sha256"] == digest(SOURCE)
    assert len(bytes.fromhex(raw["binary_sha256"])) == 32 and raw["timing_class"] == "diagnostic_correctness"
    donor,rotor,work = (raw[name] for name in ("donor","rotor","receiver"))
    public = fixture()
    assert donor["b220_fixture_sha256"] == sha256((json.dumps(public,separators=(",",":"))+"\n").encode()).hexdigest()
    assert donor["qk_fixture_sha256"] == public["qk_sha256"]
    assert donor["value_fixture_sha256"] == public["value_sha256"] == work["B132_values_sha256"] == digest(VALUE_FIXTURE)
    lane = public["lanes"][0]
    chart, = [c for c in lane["chart"] if c["address"] == donor["actual_rounded_address"]]
    j = center(chart["codes"][0],T)
    assert chart["codes"][0] == donor["canonical_chart_code"] and chart["in_archived_guard"] and donor["in_original_address_guard"]
    row = read(VALUE_FIXTURE)["pairs"][0]
    assert row["tokens"] == public["tokens"] == donor["tokens"]
    plain = [a-b for a,b in zip(row["u"][0],row["v"][0],strict=True)] + [0]*(N-WIDTH)
    packed = b"".join(struct.pack("<q",x) for x in plain)
    assert len(plain) == N and sha256(packed).hexdigest() == work["padded_signed_difference_sha256"]
    assert work["value_prefix_phase_checks"] == N and work["padded_clear_numerators"] == [j*x for x in plain]
    value = work["actual_value_arguments"]
    noise = [(v-d)//T for v,d in zip(value,plain,strict=True)]
    assert all(v==d+T*e for v,d,e in zip(value,plain,noise,strict=True))
    assert max(map(abs,noise)) == work["max_abs_native_value_phase_error"]

    sample = rotor["independent_B223_sample"]
    z,v,k,eta = (sample[key] for key in ("lifted_integer_phase","rounded_integer_phase","center_carry","raw_chart_phase_error"))
    assert z == P*k+eta and 6*abs(eta)<=P and abs(v-64*k)<=27
    assert rotor["signed_external_products"] == 4096 and rotor["full_signed_address_mod_4096"] == v%4096
    assert rotor["true_guarded_carry"] == k and len(rotor["constant_trace_keys"]) == 9
    assert len(rotor["four_rotated_strands"]) == 4 and all(
        s["field_mismatches"]==s["wrapped_coordinates"]==0 for s in rotor["four_rotated_strands"])
    qphase = work["degree_one_quotient"]
    assert qphase["rns_limb_quotients_checked"]==2*N and qphase["degree_one_phase_quotients_checked"]==N
    assert qphase["quotient_at_zero"] == j-k
    projections = work["shared_and_fused_projections"]
    assert [p["ciphertext"]["name"] for p in projections] == ["project_only_K","project_only_A","project_A_plus_K"]
    phase_k,phase_a,phase_sum = (p["input_constant_argument"] for p in projections)
    assert phase_k%T==k%T and phase_a==j-k and phase_sum==phase_k+phase_a

    arms = work["arms"]
    assert [(r["name"],r["effective_galois_actions"]) for r in arms] == [
        ("scalar_order",9),("separate_traces",18),("fused_trace",9),("prepared_reference",0)]
    summary = []
    fixed = {}
    desired = [j,*([0]*(N-1))]
    for arm in arms:
        gain = arm["gain_unwrapped_arguments"]
        assert len(gain)==N and gain[0]%T == j%T
        gain_errors = sum(center(a,Q)%T!=b%T for a,b in zip(gain,desired,strict=True))
        assert gain_errors == arm["gain"]["field_mismatches"]
        before = product(gain,value)
        after = [a+T*e for a,e in zip(before,arm["native_relin_phase_deltas"],strict=True)]
        expected = work["padded_clear_numerators"]
        w0,e0 = check_stage(arm["before_relin"],expected,before)
        w1,e1 = check_stage(arm["after_relin"],expected,after)
        if arm["name"] != "scalar_order":
            assert gain_errors==w0==w1==0 and not e0 and not e1
        if arm["name"] in ("fused_trace","separate_traces"):
            fixed[arm["name"]] = fixed_gain_bound(gain,plain)
        summary.append({"arm":arm["name"],"trace_actions":arm["effective_galois_actions"],
                        "gain_mismatches":gain_errors,"output_mismatches":len(e1),"wrapped_after_relin":w1,
                        "maximum_abs_after_relin":max(map(abs,after))})
    keys = donor["issued_b220_keys"]+rotor["constant_trace_keys"]+[rotor["native_signed_selector_bank"]]
    assert len({key["sha256"] for key in keys})==len(keys)==32
    return {"source_revision":raw["source_revision"],"phase_carry":k,"arms":summary,"fixed_gain_error_box":fixed,
            "key_union_bytes":sum(key["bytes"] for key in keys),"receipt_sha256":digest(RAW)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    result = summarize(read(RAW))
    if args.verify:
        print(f"Exact archived whole-vector checks passed for {RAW}")
    else:
        print(json.dumps(result,indent=2,sort_keys=True))


if __name__ == "__main__":
    main()
