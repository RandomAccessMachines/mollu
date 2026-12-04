"""Exact CI H47/H48 capacity screen and B310 inherited-error replay."""

import argparse
from gzip import decompress
from fractions import Fraction as F
from hashlib import sha256
import json
from math import isqrt, prod, sqrt
from pathlib import Path

from experiments.projected_trace_storage_screen import prime64
from experiments.replay_b254_native_four_key_fold import parse_hex
from experiments.replay_b303_ci_scale import scale_round
from experiments.stories_b301_full_occupancy_bgv import BENCH, JOINT, MODEL, N, ROOT, cohort_inputs, digest, pinned
from experiments.two_stage_digits import first_values, second_values


SPEC = ROOT/"research/batches/312-ci-precision-headroom-spec.md"
RECEIPT = BENCH/"batch-312-ci-precision-headroom-scout.json"
B310_SHA = "fc251b94f0749779b4cb2dde6d384df9323dec82605c7cf72e37ed03b47e1489"
Q0, DROP1, DROP2 = 288230376150876161, 17592185438209, 17592186028033
STRIDE = 16384
CENTERS = (518,312,259,203,1209,201,322,410,352,589)
WARMUP = "mollu/b303/public-calibration/v1"
CI_H = (47,48)


def synthetic(domain, model):
    features = []
    out = []
    for i in range(N):
        bits = sha256(domain.encode()+i.to_bytes(8,"little")).digest()[:16]
        x = [(b>>k)&3 for b in bits for k in (0,2,4,6)]
        hidden = first_values(model["first"],x)
        scores = second_values(model["second"],hidden)
        features.append(x)
        out.append((hidden,None,scores))
    return features,out


def moments(columns):
    output = []
    for x in columns:
        m = F(sum(x),N)
        output.append((m,F(sum(y*y for y in x),N)-m*m))
    return output


def panel(features, records, model):
    hidden, scores = [r[0] for r in records],[r[2] for r in records]
    margin = [p[0]-p[1] for p in scores]
    second = model["second"]
    linear = [a-b for a,b in zip(*second["linear"][:2],strict=True)]
    quadratic = [a-b for a,b in zip(*second["square"][:2],strict=True)]
    gradient = [sum(abs(a+2*b*h) for a,b,h in zip(linear,quadratic,row,strict=True)) for row in hidden]
    return {"inputs":moments(zip(*features,strict=True)),"hidden":moments(zip(*hidden,strict=True)),
            "scores":moments(zip(*scores,strict=True)),"margin":moments((margin,)),
            "square":moments(([x*x for x in margin],)),"max_abs_margin":max(map(abs,margin)),
            "max_hidden_to_margin_gradient_l1":max(gradient),"score_difference_quadratic_l1":sum(map(abs,quadratic))}


def upper2(moment, centers):
    return max(max((m-c)**2,v/2) for (m,v),c in zip(moment,centers,strict=True))


def lower_non_dc2(moment):
    return max(v/(2*(N-1)) for _,v in moment)


def ceil_div(a,b):
    return (a+b-1)//b


def ceil_sqrt(x):
    n = isqrt(x.numerator//x.denominator)
    return n+int(n*n*x.denominator < x.numerator)


def bound_modulus(coefficient2, scale):
    return ceil_sqrt(coefficient2*(F(8,3)*scale)**2)


def next_prime(value, excluded):
    p = value+(1-value)%STRIDE
    while p < 2**61:
        if p not in excluded and prime64(p):
            return p
        p += STRIDE
    return None


def largest_prime(excluded):
    p = 2**61-1
    p -= (p-1)%STRIDE
    while p > 0:
        if p not in excluded and prime64(p):
            return p
        p -= STRIDE
    raise ValueError("no NTT prime found")


def scale_schedule(h):
    entry = F(2**h)
    hidden_raw = scale_round(entry**2)
    hidden = scale_round(hidden_raw/DROP2)
    score_raw = scale_round(hidden**2)
    score = scale_round(score_raw/DROP1)
    square = scale_round(score**2)
    return entry,hidden_raw,hidden,score_raw,score,square


def decode_capacity(modulus, scale):
    return F(modulus//2)/scale


def check_public_bounds(x, scales, q, square_center):
    e,hr,h,sr,s,sq = scales
    retain = prod(q[:3])
    placement = {
        "input":(x["inputs"],(0,)*64,e,prod(q)),
        "hidden_before_drop":(x["hidden"],(0,)*10,max(e**2,hr),prod(q)),
        "hidden_after_drop":(x["hidden"],(0,)*10,h,prod(q[:4])),
        "scores_before_drop":(x["scores"],CENTERS,max(h**2,sr),prod(q[:4])),
        "scores_projected_reply":(x["scores"],CENTERS,s,prod(q[:2])),
        "restored_margin":(x["margin"],(0,),s,retain),
        "unrescaled_centered_square":(x["square"],(square_center,),max(s**2,sq),retain),
    }
    result = {}
    for name,(coeffs,center,scale,modulus) in placement.items():
        peak_ratio_squared = upper2(coeffs,center)*scale**2/modulus**2
        result[name] = {"bound_over_active_modulus_squared":str(peak_ratio_squared),
                        "bound_over_active_modulus_summary":sqrt(peak_ratio_squared),
                        "at_most_3_8":peak_ratio_squared<=F(9,64),"within_centered_radius":peak_ratio_squared<F(1,4)}
    return result


def price(q):
    widths = [x.bit_length() for x in q]
    request = 32+64*2*N*sum(widths)//8
    orig = 32+10*5*N*sum(widths[:2])//8
    square = 32+9*N*sum(widths[:3])//8
    return {"exact_qp":str(prod(q)),"wire_bits_per_input_polynomial_coefficient":sum(widths),
            "wire_prime_widths":widths,"request_bytes":request,"original_scores_bytes":orig,"square_bytes":square,
            "complete_frame_bytes":request+orig+square,"symmetric_tensor_limb_products":[24*3*5,10*6*4,15*3],
            "square_component_coefficients":9*3*N,"evaluation_bank_bytes":0}


def prospective(h, panels, center):
    scales = scale_schedule(h)
    score,square = scales[4:]
    physical_sq = max(score**2,square)
    public = [p for k,p in panels.items() if k.startswith("public_")]
    score_min = max(bound_modulus(upper2(p["scores"],CENTERS),score) for p in public)
    square_min = max(bound_modulus(upper2(p["square"],(center,)),physical_sq) for p in public)
    excluded = {Q0,DROP1,DROP2}
    biggest = largest_prime(excluded)
    first_min = max(ceil_div(score_min,Q0),ceil_div(square_min,Q0*biggest))
    r_score = next_prime(first_min,excluded)
    r_square = next_prime(ceil_div(square_min,Q0*r_score),excluded|{r_score})
    assert r_score is not None and r_square is not None
    q = (Q0,r_score,r_square,DROP1,DROP2)
    assert all(p%STRIDE==1 and prime64(p) for p in q)

    lower_score = max(lower_non_dc2(p["scores"]) for p in public)
    lower_square = max(lower_non_dc2(p["square"]) for p in public)
    orig_q0_cap = decode_capacity(Q0,score)
    two_limb_cap = decode_capacity(Q0*biggest,square)
    two_limb_rescaled_cap = decode_capacity(Q0,scale_round(square/biggest))
    all_bounds = {name:check_public_bounds(panel,scales,q,center) for name,panel in panels.items()}
    assert all(k["scores_projected_reply"]["at_most_3_8"] and k["unrescaled_centered_square"]["at_most_3_8"]
               for name,k in all_bounds.items() if name.startswith("public_"))
    return {"input_scale_log":h,"q":q,"ordered_scale_tags":list(map(str,scales)),
            "physical_unrescaled_square_scale":str(score**2),
            "public_minimum_modulus_guard_3_8":{"score":str(score_min),"square":str(square_min)},
            "public_nonconstant_square_lower2":str(lower_square),"public_nonconstant_score_lower2":str(lower_score),
            "q0_score_decode_coefficient_capacity":str(orig_q0_cap),
            "two_limb_squared_coefficient_capacity":str(two_limb_cap),
            "two_limb_then_rescale_squared_coefficient_capacity":str(two_limb_rescaled_cap),
            "q0_score_rounding_excluded_even_with_constant_offset":lower_score>(orig_q0_cap+F(1,2))**2,
            "two_limb_square_rounding_excluded_even_with_constant_offset":lower_square>(max(two_limb_cap,two_limb_rescaled_cap)+F(1,2))**2,
            "panel_bounds":all_bounds,"cost":price(q)}


def keyful_reference_prices(panels, center):
    # Geometry only. Switch the actual degree-two outputs to degree one before
    # each source of high-degree rounding, rather than repairing the noisy score afterward.
    scales = scale_schedule(44)
    score,square = scales[4:]
    public = [p for k,p in panels.items() if k.startswith("public_")]
    cap = max(bound_modulus(upper2(p["square"],(center,)),max(score**2,square)) for p in public)
    assert all(bound_modulus(upper2(p["scores"],CENTERS),score) <= Q0 for p in public)
    extra = next_prime(ceil_div(cap,Q0),{Q0,DROP1,DROP2})
    q = (Q0,extra,DROP1,DROP2)
    special = largest_prime(set(q))
    widths = [x.bit_length() for x in q]
    request = 32+64*2*N*sum(widths)//8
    original = 32+10*3*N*widths[0]//8
    terminal = 32+3*N*sum(widths[:2])//8
    gadget_rows = len(q)
    one_body_coefficients = gadget_rows*N*(len(q)+1)
    return {"illustration_q":q,"illustration_special_prime":special,"exact_q_times_p":str(prod(q)*special),
            "request_ciphertext_bytes":request,"q0_degree2_scores_bytes":original,"q1_degree2_square_bytes":terminal,
            "frame_bytes_before_key":request+original+terminal,"fresh_s2_relinearization_rows":gadget_rows,
            "fresh_s2_expanded_coefficient_bytes":2*8*one_body_coefficients,
            "fresh_s2_seeded_body_bytes_excluding_seed_and_headers":8*one_body_coefficients,
            "degree_reductions_before_rounding":11,"symmetric_tensor_limb_products_excluding_relin":[288,90,6]}


def old_witnesses(old):
    result = []
    for draw in old["draws"]:
        point = draw["contrast"]
        truth = point["worst_expected"]
        x,y = map(F,point["worst_observed_complex"])
        xerr,yerr = x*x-y*y-truth*truth,2*x*y
        err2 = xerr**2+yerr**2
        result.append({"fixture":draw["fixture"],"draw":draw["draw"],"slot":point["worst_slot"],"true_contrast":truth,
                       "exact_square_error_norm_squared":str(err2),"exact_square_error_norm_summary":sqrt(err2),
                       "would_fail_half_unit_even_with_exact_square":4*err2>=1})
    return result


def replay(path):
    raw = path.read_bytes()
    if path.suffix == ".gz":
        raw = decompress(raw)
    assert sha256(raw).hexdigest() == B310_SHA
    old = json.loads(raw)
    assert old["source_revision"] == "d3711011a0758406fa2f4b9889a54781d312a0a7"
    model = pinned(MODEL)["model"]
    assert old["model_sha256"] == MODEL[1] and tuple(old["centers"]) == CENTERS
    panels = {}
    for i,domain in enumerate(old["public_domains"]):
        feats,refs = synthetic(domain,model)
        assert digest(feats) == old["public_hashes"][i]
        panels[f"public_{i}"] = panel(feats,refs,model)
    center = old["square_center"]
    assert center == int((sum(p["square"][0][0] for p in panels.values())/2)+F(1,2))
    word_a,ref_a,actual_count = cohort_inputs(model,pinned(JOINT))
    word_b,ref_b = synthetic(WARMUP,model)
    assert actual_count == 1536 and digest(word_a) == old["mixed_sha256"] and digest(word_b) == old["warmup_sha256"]
    panels["b301_mixed"] = panel(word_a,ref_a,model)
    panels["b303_warmup"] = panel(word_b,ref_b,model)
    st = scale_schedule(44)
    assert list(map(parse_hex,old["frame_binding"]["scales_hex"][:3])) == [st[0],st[2],st[4]]
    outcomes = [prospective(h,panels,center) for h in CI_H]
    pre_square_cap = decode_capacity(prod(old["frame_binding"]["q"][:2]),st[4]**2)
    dc_old = {name:p["square"][0][0]-center for name,p in panels.items()}
    prior_dc = {"preterminal_square_capacity":str(pre_square_cap),
                "preterminal_square_capacity_summary":float(pre_square_cap),
                "panel_square_dc":{name:str(x) for name,x in dc_old.items()},
                "panels_exceeding_half_unit_dc_capacity":[k for k,v in dc_old.items() if abs(v)>pre_square_cap+F(1,2)]}
    assert prior_dc["panels_exceeding_half_unit_dc_capacity"] == ["b301_mixed"]
    biggest_d = max(p["max_abs_margin"] for p in panels.values())
    emax = max(F(d["contrast"]["max_complex_error"]) for d in old["draws"])
    for outcome in outcomes:
        s2 = F(outcome["ordered_scale_tags"][4])
        snapshot_scaled = emax*st[4]/s2
        outcome["same_absolute_contrast_phase_error_hypothetical"] = float(snapshot_scaled)
        outcome["same_absolute_contrast_phase_error_hypothetical_square_bound"] = float(2*biggest_d*snapshot_scaled+snapshot_scaled**2)
    summary = {n:{k:v for k,v in p.items() if k.endswith("l1") or k.endswith("abs_margin")} for n,p in panels.items()}
    return {"schema":"mollu/b312-ci-precision-headroom-scout/v1","spec_sha256":sha256(SPEC.read_bytes()).hexdigest(),
            "b310_raw_sha256":B310_SHA,"score_centers":CENTERS,"square_center":center,
            "panel_magnitude_and_hidden_gain":summary,"contrast_error_sufficient_with_quarter_unit_left":str(F(1,8*biggest_d+4)),
            "b310_same_basis_dc_obstruction":prior_dc,
            "b310_witnesses_recomputed_with_exact_square":old_witnesses(old),"profiles":outcomes,
            "keyful_h44_geometry_cost_only":keyful_reference_prices(panels,center)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--b310",type=Path,default=BENCH/"batch-310-retuned-ci-square-raw.json.gz")
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    result = json.dumps(replay(args.b310),indent=2,allow_nan=False)+"\n"
    if args.verify:
        assert json.loads(result) == json.loads(RECEIPT.read_text()), "B312 scout receipt changed"
    else:
        print(result,end="")
