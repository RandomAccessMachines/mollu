"""Replay integer scalar encoding and centered rescaling in the B289 factors."""

import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from math import isqrt, prod, sqrt

from experiments import certified_precision as iv
from experiments.stories_b286_cosine_rounding import (
    BENCH, ROOT, TRANSPARENT_GATE, cosine_table, decoded, eighth_root,
    matches_receipt, midpoint, nearest, norm_lower2, norm_upper2, padd,
    parse_hex_scale, pconstant, pinned, pmul, pscale, quantize_babies,
    scales, split_cheb,
)


SPEC = ROOT/"research/batches/290-factor-attribution-spec.md"
RECEIPT = BENCH/"batch-290-factor-attribution.json"
NATIVE_SHA = "da70c392ca17cbca114a7fd863d60f68c4805dedcc29e39372cec0365c5b95dc"
FACTORS_SHA = "b23bd0cd7d20cc3b9a6822dfaed97df6c0c9d4b1dc42aa907e3c0ec081392a62"
B286_SHA = "6901d3f85aaf5d62c4493d68b1265724b1c60515e4c64e5b3be2d81bacbadd3e"
B284_SHA = "949d2f556be1d4b586478b54c9d76afc438f3bd19d36108b4cc42f9ac3519248"


def ratio(q, words, level):
    used = 2*max(map(abs, words))
    active = prod(q[:level+1])
    assert used < active
    return F(used, active)


def down(q, words, level, headroom, name):
    headroom[name] = ratio(q, words, level)
    result = [(word+q[level]//2)//q[level] for word in words]
    headroom[name+"_out"] = ratio(q, result, level-1)
    return result, padd(result, pscale(words, -F(1, q[level])))


def squared_error(got, want):
    differences = [tuple(iv.sub(a,b) for a,b in zip(x,y,strict=True))
                   for x,y in zip(got,want,strict=True)]
    lo = [norm_lower2(x) for x in differences]
    return {"squared_lower": str(max(lo)), "squared_upper": str(max(map(norm_upper2,differences))),
            "lower_witness_slot": lo.index(max(lo))}


def archive_errors(words, scale, stage, level, cos):
    assert stage["q_level"] == level and len(stage["values"]) == 20
    scale_archive = parse_hex_scale(stage["scale_hex"])
    assert abs(scale_archive-midpoint(scale)) < scale_archive*F(1,2**110)
    exact_archive = [tuple(iv.interval(F(v)) for v in point) for point in stage["values"]]
    return squared_error(decoded(words,scale,cos,20), exact_archive)


def norm_summary(error):
    return sqrt(F(error["squared_upper"]))


def factor(q, coefficients, root, power, scales_p, archive, cos):
    hi, lo = split_cheb(coefficients, 8)
    babies = (*split_cheb(hi,4), *split_cheb(lo,4))
    s4, s8 = scales_p[4], scales_p[8]
    geometry = (F(q[10]*q[11]*q[12])/(s8*s4), F(q[10]*q[11])/s8,
                F(q[10]*q[11])/s4, F(q[10]))
    integers = quantize_babies(babies, scales_p, geometry, root)
    headroom = {}
    encoded = []
    for i, (row, cap) in enumerate(zip(integers,(12,11,11,10),strict=True)):
        b = pconstant(0)
        for degree, item in row.items():
            b = padd(b,pscale(power[degree],item["integer"]))
        headroom[f"baby_{i}"] = ratio(q,b,cap)
        encoded.append(b)

    b0,b1,b2,b3 = encoded
    t4,t8 = power[4],power[8]
    r0,e0 = down(q,b0,12,headroom,"leading_q12")
    g0,e1 = down(q,padd(pmul(r0,t4),b1),11,headroom,"upper_giant_q11")
    r2,e2 = down(q,b2,11,headroom,"lower_q11")
    g1 = padd(pmul(r2,t4),b3)
    headroom["lower_giant"] = ratio(q,g1,10)
    out,e3 = down(q,padd(pmul(g0,t8),g1),10,headroom,"final_q10")
    effects = {
        "leading_q12": pscale(pmul(pmul(e0,t4),t8),F(1,q[11]*q[10])),
        "upper_giant_q11": pscale(pmul(e1,t8),F(1,q[10])),
        "lower_q11": pscale(pmul(e2,t4),F(1,q[10])),
        "final_q10": e3,
    }
    exact_divisions = pscale(
        padd(pmul(pscale(padd(pmul(pscale(b0,F(1,q[12])),t4),b1),
                         F(1,q[11])),t8),
             padd(pmul(pscale(b2,F(1,q[11])),t4),b3)),
        F(1,q[10]),
    )
    normalized4 = pscale(t4,1/s4)
    normalized8 = pscale(t8,1/s8)
    weights = (pmul(normalized4,normalized8), normalized8, normalized4, pconstant(1))
    fixed_ideal, scalar_only = pconstant(0),pconstant(0)
    for coefficients, b, acc, weight in zip(babies,encoded,geometry,weights,strict=True):
        v = pconstant(0)
        for degree in range(0,len(coefficients),2):
            v = padd(v,pscale(power[degree],coefficients[degree]/scales_p[degree]))
        fixed_ideal = padd(fixed_ideal,pmul(v,weight))
        scalar_only = padd(scalar_only,pmul(pscale(b,1/acc),weight))
    assert scalar_only == exact_divisions
    assert [sum(values) for values in zip(scalar_only,*effects.values(),strict=True)] == out

    replay_error = archive_errors(out,root,archive,9,cos)
    without_drops = archive_errors(scalar_only,root,archive,9,cos)
    assert F(replay_error["squared_upper"]) <= TRANSPARENT_GATE**2
    assert F(without_drops["squared_lower"]) > TRANSPARENT_GATE**2

    zero = [iv.interval(0),iv.interval(0)]
    zeros = [zero]*20
    reference = decoded(fixed_ideal,(F(1),F(1)),cos,20)
    norms = {name:squared_error(decoded(v,root,cos,20),zeros) for name,v in effects.items()}
    coeff = squared_error(decoded(scalar_only,root,cos,20),reference)
    total = squared_error(decoded(out,root,cos,20),reference)
    return {
        "baby_levels": [12,11,11,10],
        "integer_babies": [{str(d): item for d,item in row.items()} for row in integers],
        "full_factor_vs_archive": replay_error,
        "division_without_rounding_vs_archive": without_drops,
        "full_factor_error_upper_summary": norm_summary(replay_error),
        "coefficient_only_error_upper_summary": norm_summary(coeff),
        "joint_error_upper_summary": norm_summary(total),
        "rescale_effects": norms,
        "rescale_effect_upper_summaries": {name:norm_summary(v) for name,v in norms.items()},
        "coeff_rounding_error_on_fixed_powers": coeff,
        "total_rounding_error_on_fixed_powers": total,
        "post_leading_drop_scale_summary": float(midpoint(root)*geometry[0]/q[12]),
        "post_upper_giant_drop_scale_summary": float(midpoint(root)*geometry[1]/q[11]),
        "max_centered_headroom_ratio": str(max(headroom.values())),
        "centered_headroom_checks": sorted(headroom),
    }


def application_witness(points, terminal):
    reference = []
    for point in points:
        target2 = F(64)/(9+7*F(point["energy"]))
        scaled = target2*iv.FIXED_UNIT**2
        root = isqrt(scaled.numerator//scaled.denominator)
        reference.append(((root,root+1),iv.interval(0)))
    result = squared_error([tuple(iv.interval(F(x)) for x in y) for y in terminal],reference)
    assert F(result["squared_lower"]) > F(1,2000)**2
    return result


def replay():
    native = pinned(BENCH/"batch-289-factor-product-raw.json",NATIVE_SHA)
    manifest = pinned(BENCH/"batch-289-factor-candidate.json",FACTORS_SHA)
    prior = pinned(BENCH/"batch-286-cosine-rounding.json",B286_SHA)
    geometry = pinned(BENCH/"batch-284-prime-scout.json",B284_SHA)
    assert native["source_revision"] == "fd0b331100820bf8698eb4c7dde3a7a609a6e1a4"
    assert native["candidate_sha256"] == FACTORS_SHA and native["b284_sha256"] == prior["b284_sha256"] == B284_SHA
    assert "fresh" not in native
    path = native["transparent"]["factored"]
    assert (path["transparent"],path["status"],path["shared_power_degrees"]) == (True,"numerical_failure",[1,2,4,8])
    q,f = native["q"],native["input_scale"]
    assert (q,native["p"],f) == (geometry["selected_q"],geometry["p"],geometry["f"])
    power_scales,_,_ = scales(q,f)
    start = prior["transparent_subring"]["initial_centered_coefficients"]
    assert len(start) == 64 and all(isinstance(v,int) for v in start)
    powers = {0:pconstant(1), 1:padd(start,pconstant(nearest(-F(f,72))))}
    cos = cosine_table()
    stages = path["stages"]
    headroom = {"input":ratio(q,start,13),"shift":ratio(q,powers[1],13)}
    common = {
        "input": archive_errors(start,(F(f),F(f)),stages["input"],13,cos),
        "shift": archive_errors(powers[1],(F(f),F(f)),stages["shift"],13,cos),
    }
    for degree, level in ((2,13),(4,12),(8,11)):
        x = powers[degree//2]
        raw = padd(pscale(pmul(x,x),2),pconstant(nearest(-power_scales[degree//2]**2)))
        name = f"T{degree}"
        powers[degree],_ = down(q,raw,level,headroom,name)
        s = power_scales[degree]
        common[name] = archive_errors(powers[degree],(s,s),stages[name],level-1,cos)
    assert all(F(e["squared_upper"]) <= TRANSPARENT_GATE**2 for e in common.values())
    assert manifest["left_log_scale"] == 19 and manifest["denominator_bits"] == 60
    t = eighth_root(f*q[6]*q[7]**2*q[8]**4)
    left = F(2**19)
    right = tuple(x*q[9]/left for x in t)
    rows = {}
    for name, coefficients, root in zip(("factor_left","factor_right"),
                                         manifest["factor_chebyshev_numerators_on_T2"],
                                         ((left,left),right),strict=True):
        polynomial = [F(0)]*15
        polynomial[::2] = [F(v,2**60) for v in coefficients]
        rows[name] = factor(q,polynomial,root,powers,power_scales,stages[name],cos)
    return {"schema":"mollu/b290-factor-attribution/v1", "b289_native_sha256":NATIVE_SHA,
            "b289_factors_sha256":FACTORS_SHA,"b286_sha256":B286_SHA,"b284_sha256":B284_SHA,
            "spec_sha256":sha256(SPEC.read_bytes()).hexdigest(),
            "common_power_checkpoints":common,"common_max_centered_headroom_ratio":str(max(headroom.values())),
            "factors":rows, "application_rejection":application_witness(native["points"],stages["inverse"]["values"]),
            "new_native_circuits_executed":0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    result = replay()
    if args.verify:
        assert matches_receipt(result,json.loads(RECEIPT.read_text())), "B290 replay receipt changed"
    else:
        print(json.dumps(result,indent=2,allow_nan=False))
