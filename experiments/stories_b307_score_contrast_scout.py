"""B307 planning probe for the first two raw classifier score columns."""

from fractions import Fraction as F
import json
from math import isqrt, prod, sqrt

from experiments.replay_b254_native_four_key_fold import parse_hex
from experiments.replay_b303_ci_scale import scale_round
from experiments.two_stage_digits import quadratic_interval
from experiments.stories_b301_full_occupancy_bgv import (
    CKKS_Q, COHORTS, JOINT, MODEL, N, Q, T, FieldSlots, centered, cohort_inputs,
    digest, drop, physical_layer, pinned, product_exact,
)


SOURCE = "7f4a112a81ea4d47614d545a3b01362f1fd08504"
B301_SHA = "cc72887faabccc9669791e8cd7f153f2f0103ee94b2e03ea02242bf3e091eb44"
B305_SHA = "c3a3cbdb13e40f4665b15340ac189459c9d08d3badf2b02f7eff370dc1f13494"


def range_check(values):
    d = [x[0]-x[1] for x in values]
    return d, [min(d), max(d)]


def reconstruct_squares(d):
    assert all(T % q for q in range(2,isqrt(T)+1))
    assert 2*max(map(abs,d)) < T
    # Independent finite construction of the canonical square-root magnitude map.
    # Prime T implies two roots at most; the half interval contributes one each.
    roots = {x*x%T:x for x in range((T+1)//2)}
    assert len(roots) == (T+1)//2
    residues = {x*x%T for x in d}
    for x in d:
        assert roots[x*x%T] == abs(x) and roots[x*x%T]**2 == x*x
    signed = set(d)
    collisions = sorted(x for x in signed if x > 0 and -x in signed)
    return {"canonical_magnitude_domain":[0,T//2],"root_table_size":len(roots),
            "unique_signed_margins":len(signed),"unique_square_residues":len(residues),
            "harmful_collisions":len(set(x*x for x in d))-len(residues),
            "sign_collision_magnitudes":len(collisions),
            "first_sign_collision":None if not collisions else [-collisions[0],collisions[0]],
            "outside_domain_collision":[1,T-1],
            "ordinary_positive_residue_mismatches":sum(x*x>=T for x in d),
            "ordinary_centered_residue_mismatches":sum(2*x*x>=T for x in d)}


def ideal_bound(label, q, physical_scale, declared_scale, mean_square, variance):
    # In the ordinary centered-CI chart the mean of decoded slots equals the
    # physical coefficient zero divided by the output scale.
    cap = F(q//2)/declared_scale
    physical_ratio = physical_scale*mean_square/q
    # Half-unit rounding contract suffices to exclude exact raw integer release.
    assert mean_square > cap+F(1,2)
    # Adding any fixed public offset only changes the DC term. Parseval gives
    # max |non-DC ideal coefficient| >= sqrt(variance / (2*(N-1))).
    non_dc_squared_lower = variance/(2*(N-1))
    assert non_dc_squared_lower > (cap+F(1,2))**2
    return {"path":label,"active_modulus":str(q),"ideal_phase_scale":str(physical_scale),
            "declared_output_scale":str(declared_scale),"centered_mean_capacity":str(cap),
            "centered_mean_capacity_summary":float(cap),"ideal_dc_over_active_modulus":str(physical_ratio),
            "ideal_dc_over_active_modulus_summary":float(physical_ratio),
            "max_slot_error_lower_from_dc_summary":float(mean_square-cap),
            "max_slot_error_lower_after_any_constant_output_offset_summary":sqrt(non_dc_squared_lower)-float(cap)}


def zero_mask_bgv(inputs, first, joint, diffs):
    slots = FieldSlots(N,T)
    columns = [slots.encode(column) for column in zip(*inputs,strict=True)]
    high, _ = physical_layer(columns,1,first,"edge",first["centers"],True)
    hidden, _ = drop(high,Q)
    hidden_tag = pow(Q[2],-1,T)
    centers = joint["envelope"]["centers"]
    head = joint["head"]
    first_two = {k:head[k][:2] for k in ("bias","linear","square")}
    before, _ = physical_layer(hidden,hidden_tag,first_two,"square",centers[:2],False)
    final, _ = drop(before,Q[:2])
    before_tag = hidden_tag**2%T
    final_tag = before_tag*pow(Q[1],-1,T)%T
    result = []
    expected = [centered(y*y,T) for y in diffs]
    for level, source, tag in ((0,final,final_tag),(1,before,before_tag)):
        active = prod(Q[:level+1])
        difference = [u-v for u,v in zip(*source,strict=True)]
        difference[0] += centered((centers[0]-centers[1])*tag,T)
        words = [centered(x,active) for x in difference]
        assert slots.decode(words,tag) == diffs
        product = product_exact(words,words,[0]*N)
        centered_product = [centered(x,active) for x in product]
        square_tag = tag**2%T
        assert slots.decode(product,square_tag) == expected
        decoded = slots.decode(centered_product,square_tag)
        bad_slots = [j for j,(x,y) in enumerate(zip(decoded,expected,strict=True)) if x != y]
        wraps = [(a-b)//active for a,b in zip(product,centered_product,strict=True)]
        first_bad = bad_slots[0] if bad_slots else None
        assertion = {"q_level":level,"input_tag":tag,"squared_tag":square_tag,
                     "max_abs_input_t_scaled_phase":max(map(abs,words)),
                     "max_abs_unreduced_squared_t_scaled_phase":max(map(abs,product)),
                     "square_wraps":sum(x!=0 for x in wraps),
                     "square_wraps_off_coset_mod_t":sum(x%T!=0 for x in wraps),
                     "exact_square_slots":N-len(bad_slots),
                     "first_bad_square_slot":None if first_bad is None else {
                         "index":first_bad,"margin":diffs[first_bad],"observed":decoded[first_bad],"expected":expected[first_bad]},
                     "standalone_degree8_extra_frame_bytes":32+9*N*sum(q.bit_length() for q in Q[:level+1])//8}
        if level == 1:
            after, audit = drop([centered_product],Q[:2])
            after_tag = square_tag*pow(Q[1],-1,T)%T
            decoded_after = slots.decode(after[0],after_tag)
            assertion["drop_after_square"] = {
                "result_tag":after_tag,"exact_square_slots":sum(x==y for x,y in zip(decoded_after,expected,strict=True)),**audit}
        result.append(assertion)
    return result


def replay():
    model = pinned(MODEL)
    base = pinned(("batch-301-full-occupancy-bgv.json",B301_SHA))
    chosen = pinned(("batch-305-ci-recenter-raw.json",B305_SHA))
    assert chosen["status"] == "complete" and all(x["qualified"] for x in chosen["profiles"]["recentered"]["draws"])
    assert base["source_files"][COHORTS[0]] == COHORTS[1]
    inputs,actual,real_count = cohort_inputs(model["model"],pinned(JOINT))
    assert digest(inputs) == base["quantized_inputs_sha256"] == chosen["b301_mixed_sha256"]
    assert real_count == 1536 and len(actual) == N
    joint,original = [a[1] for a in actual],[a[2] for a in actual]
    d,extent = range_check(original)
    joint_model = pinned(JOINT)
    jc = joint_model["envelope"]["centers"]
    assert all(c[0]-c[1]+jc[0]-jc[1] == x for c,x in zip(joint,d,strict=True))
    squares = [x*x for x in d]
    dc = F(sum(squares),N)
    variance = F(sum(x*x for x in squares),N)-dc**2
    aperture = model["output_envelope"]["intervals"]
    component_box = [aperture[0][0]-aperture[1][1],aperture[0][1]-aperture[1][0]]
    first, second = model["model"]["first"], model["model"]["second"]
    independent_hidden_extrema = []
    for j,(low,high) in enumerate(first["intervals"]):
        center = first["centers"][j]
        dl = second["linear"][0][j]-second["linear"][1][j]
        dq = second["square"][0][j]-second["square"][1][j]
        independent_hidden_extrema.append(quadratic_interval(dl,dq,low-center,high-center))
    bias = second["bias"][0]-second["bias"][1]
    contrast_envelope = [bias+sum(x[j] for x in independent_hidden_extrema) for j in (0,1)]
    box_collision = (-90000,T-90000)
    assert all(contrast_envelope[0] <= x <= contrast_envelope[1] for x in box_collision)
    a,b = box_collision
    assert a*a != b*b and (a*a-b*b)%T == 0

    active = chosen["profiles"]["recentered"]
    m = active["selected_multiplier"]
    public = next(x["training"] for x in active["public_screen"] if x["training"]["multiplier"] == m)
    s0,s1,s2 = [parse_hex(public[f"{stage}_scale_hex"]) for stage in ("input","hidden","final")]
    q0,q1,q2 = CKKS_Q
    before_last = scale_round(s1*s1)
    assert m == 166 and s0 == 166*2**22 and s1 == scale_round(scale_round(s0*s0)/q2)
    assert tuple(chosen["q"]) == CKKS_Q and s2 == scale_round(before_last/q1)
    square_l0 = scale_round(s2*s2)
    square_l1 = scale_round(before_last*before_last)
    cases = [
        ideal_bound("stock_q0_square",q0,s2*s2,square_l0,dc,variance),
        ideal_bound("defer_second_drop_through_square",q0*q1,before_last**2,square_l1,dc,variance),
        ideal_bound("defer_then_drop_after_square",q0,before_last**2/q1,scale_round(square_l1/q1),dc,variance),
        ideal_bound("hypothetical_q1_at_postdrop_scale_already",q0*q1,s2*s2,square_l0,dc,variance),
    ]
    return {"source_revision":SOURCE,"source_b301":B301_SHA,"source_b305":B305_SHA,"input_digest":digest(inputs),"raw_contrast_columns":[0,1],
            "margin_by_group":{label:range_check(original[a:b])[1] for label,a,b in (
                ("confirmation",0,1024),("archived_pilot",1024,1536),("synthetic",1536,N))},"margin":extent,
            "box_bound_from_existing_score_envelopes":component_box,
            "contrast_bound_assuming_original_hidden_envelope":contrast_envelope,
            "hidden_envelope_suffices_for_canonical_root":2*max(map(abs,contrast_envelope)) < T,
            "collision_in_relaxed_contrast_box_not_reachable_witness":box_collision,"raw_square_interval":[min(squares),max(squares)],
            "square_sum":sum(squares),"square_mean":str(dc),"square_mean_summary":float(dc),
            "square_variance":str(variance),"nonconstant_ci_coefficient_lower_summary":sqrt(variance/(2*(N-1))),
            "necessary_pre_square_scale_upper_at_q0_summary":sqrt(F(q0//2)/dc),
            "bgv":{"q":list(Q),"t":T,"joint_center_difference":jc[0]-jc[1],
                   "square_coefficients_active_limb":9*N,"added_tight_coefficient_bytes_at_q0":9*N*(Q[0]-1).bit_length()//8,
                   "zero_mask_phase":zero_mask_bgv(inputs,first,joint_model,d),
                   **reconstruct_squares(d)},
            "ci":{"q":list(CKKS_Q),"score_center_difference":active["centers"][0]-active["centers"][1],
                  "score_scale_hex":public["final_scale_hex"],"score_scale_summary":float(s2),
                  "score_scale_if_deferred_summary":float(before_last),"ci_square_cases":cases}}


if __name__ == "__main__":
    print(json.dumps(replay(),indent=2,allow_nan=False))
