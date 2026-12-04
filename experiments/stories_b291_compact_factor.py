"""Reproduce the compact high-P prime scout and its transparent phase gate."""

import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from math import ceil, prod, sqrt
from random import Random
import struct

from experiments import stories_b286_cosine_rounding as phase
from experiments.stories_b290_factor_attribution import down, ratio, squared_error
from projected_trace_storage_screen import prime64
from stories_b278_short_scale import FIT_HASH, STOCK_HASH, log2_floor, plan
from stories_b284_prime_scout import choose_size, monomial_rows, prime_at_or_above


BENCH = phase.BENCH
SPEC = phase.ROOT/"research/batches/291-compact-factor-spec.md"
RECEIPT = BENCH/"batch-291-compact-factor.json"
B286_SHA = "6901d3f85aaf5d62c4493d68b1265724b1c60515e4c64e5b3be2d81bacbadd3e"
FACTORS_SHA = "b23bd0cd7d20cc3b9a6822dfaed97df6c0c9d4b1dc42aa907e3c0ec081392a62"
FROZEN_SEED_SHA = "b4af45b4bd07361f844e71ca901303a1de5a15f9dc20fdb28b76e95d7738fd16"
STRIDE, INPUT, OUTPUT, LEFT = 32768, 2**24, 2**33, 2**20
DRAWS, SEED = 1500, 20261204
CENTRES = (23.13, 21.566, 21.566, 26.433)


def cosine_scale8(q):
    return F(INPUT*q[6]*q[7]**2*q[8]**4)


def factor_scales8(q):
    return F(LEFT**8), cosine_scale8(q)*F(q[9], LEFT)**8


def objective(q):
    s2 = F(INPUT**2, q[13])
    s4 = s2**2/q[12]
    s8 = s4**2/q[11]
    lead, upper = F(q[10]*q[11])/(s8*s4), F(q[10])/s8
    out = {"T2": s2**8, "T4": s4**8, "T8": s8**8}
    for label, scale in zip(("left", "right"), factor_scales8(q), strict=True):
        out[label+"_leading"] = scale*lead**8
        out[label+"_upper"] = scale*upper**8
    return out


def check_guards(q, factors, inverse):
    targets = [*factor_scales8(q), F(OUTPUT**8)]
    configurations = [(13, factors[0], True), (13, factors[1], True), (5, inverse, False)]
    checks = []
    for (level, coefficients, is_cheb), target in zip(configurations, targets, strict=True):
        guards = []
        result = plan(q, level, INPUT, coefficients, is_cheb, target, strict_guard_ratios=guards)
        checks.append({"strict": all(x < 1 for x in guards), "max_scale_ratio_eighth_power": str(max(guards)),
                       "requested_scale_satisfied": result["requested_scale_satisfied"],
                       "output_q": result["modeled_output_q"], "guards": len(guards)})
    return checks


def select_seed(baseline, initial_cosine, factors, inverse):
    base, p0 = baseline["selected_q"], baseline["p"][0]
    upper = p0//16
    start = upper-(upper-1)%STRIDE
    p = next(x for x in range(start, 1, -STRIDE) if x not in base and prime64(x))
    q = [base[0], base[1], 163841, 1146881, 1179649, 1,
         65537, 557057, 786433, 1376257, 1, 1, 1, 1, base[-1]]
    rows = monomial_rows(initial_cosine, inverse)
    _, q[5] = choose_size([*q, INPUT, OUTPUT], rows, 5, {*q,p})
    rng = Random(SEED)
    digest = sha256()
    best = None
    within_budget, exact_guard_replays = 0, 0
    for index in range(DRAWS):
        for j, centre in enumerate(CENTRES, 10):
            threshold = ceil(2**(centre+rng.uniform(-.32,.19)))
            q[j] = prime_at_or_above(threshold, {*q[:j],q[-1],p})
        digest.update(struct.pack("<4Q", *q[10:14]))
        width = prod(q)*p
        if width > 2**430:
            continue
        within_budget += 1
        metric = min(objective(q).values())
        if metric < 2**160 or (best is not None and metric <= best[0]):
            continue
        exact_guard_replays += 1
        checks = check_guards(q, factors, inverse)
        if all(r["strict"] and r["requested_scale_satisfied"] for r in checks):
            assert [r["output_q"] for r in checks] == [9,9,1]
            best = metric, list(q), width, index+1, checks
    assert best is not None
    metric, q, width, draw, guards = best
    assert len(set([*q,p])) == 16 and all(x%STRIDE == 1 and prime64(x) for x in [*q,p])
    assert p == 562949952798721 and q[-1] == base[-1] and width < 2**430
    log_floor = log2_floor(metric**128)
    frozen = {"q": q, "p": [p], "left_scale": LEFT, "input_scale": INPUT, "output_scale": OUTPUT,
              "prod_qp": str(width), "min_scale_eighth_power": str(metric)}
    assert sha256((json.dumps(frozen, indent=2)+"\n").encode()).hexdigest() == FROZEN_SEED_SHA
    stage_scores = objective(q)
    return {**frozen, "frozen_seed_sha256": FROZEN_SEED_SHA,
            "min_scale_log2_bracket_in_1_1024_bits": [log_floor, log_floor+1],
            "min_scale_term": min(stage_scores, key=stage_scores.get),
            "roster_sha256": digest.hexdigest(), "selected_draw_one_based": draw,
            "roster_count": DRAWS, "within_width_count": within_budget,
            "record_candidate_guard_replays": exact_guard_replays, "guards": guards}


def replay_factor(q, cs, scale, powers, power_scales, headroom, name):
    hi, lo = phase.split_cheb(cs, 8)
    babies = (*phase.split_cheb(hi, 4), *phase.split_cheb(lo, 4))
    s4, s8 = power_scales[4], power_scales[8]
    geometry = (F(q[10]*q[11]*q[12])/(s8*s4), F(q[10]*q[11])/s8, F(q[10]*q[11])/s4, F(q[10]))
    integers = phase.quantize_babies(babies, power_scales, geometry, scale)
    encoded = [phase.pconstant(0) for _ in integers]
    for i, (row, cap) in enumerate(zip(integers, (12,11,11,10), strict=True)):
        for j, term in row.items():
            encoded[i] = phase.padd(encoded[i], phase.pscale(powers[j], term["integer"]))
        headroom[f"{name}_baby{i}"] = ratio(q, encoded[i], cap)

    def lower(words, cap, label):
        return down(q, words, cap, headroom, f"{name}_{label}")[0]

    b0, b1, b2, b3 = encoded
    hi = lower(phase.padd(phase.pmul(lower(b0, 12, "leading"), powers[4]), b1), 11, "upper")
    lo = phase.padd(phase.pmul(lower(b2, 11, "lower"), powers[4]), b3)
    return lower(phase.padd(phase.pmul(hi, powers[8]), lo), 10, "final")


def real_branches(factors, values):
    result = []
    for coefficients in factors:
        hi, lo = phase.split_cheb(coefficients, 8)
        babies = (*phase.split_cheb(hi, 4), *phase.split_cheb(lo, 4))
        accumulators = []
        for row in babies:
            total = phase.iv.interval(0)
            for j in range(0, len(row), 2):
                total = phase.iv.add(total, phase.qmul(values[j], row[j]))
            accumulators.append(total)
        a,b,c,d = accumulators
        first = phase.iv.mul(phase.iv.add(phase.iv.mul(a,values[4]),b),values[8])
        result.append(phase.iv.add(first,phase.iv.add(phase.iv.mul(c,values[4]),d)))
    return result


def ideal_suffix(rows, inverse, targets, angles):
    outputs = []
    for z in rows:
        for _ in range(angles):
            z = double_angle(z)
        result = phase.iv.interval(inverse[-1])
        for c in reversed(inverse[:-1]):
            result = phase.iv.add(phase.iv.mul(result,z),phase.iv.interval(c))
        outputs.append((result,phase.iv.interval(0)))
    return report_error(outputs, targets)


def double_angle(z):
    return phase.iv.sub(phase.qmul(phase.iv.mul(z,z),2),phase.iv.interval(1))


def report_error(values, targets):
    result = squared_error(values, targets)
    return {**result, "maximum_upper_summary": sqrt(F(result["squared_upper"]))}


def transparency(seed, archived_input, factors, inverse, points):
    q = seed["q"]
    s, _, root = phase.scales(q, INPUT)
    cos = phase.cosine_table()
    start = archived_input["transparent_subring"]["initial_centered_coefficients"]
    assert len(start) == 64 and all(type(x) is int for x in start)
    shifted = phase.padd(start, phase.pconstant(phase.nearest(-F(INPUT, 72))))
    assert s[1] == INPUT
    powers = {0:phase.pconstant(1),1:shifted}
    headroom = {"input": ratio(q, start, 13), "shifted": ratio(q, shifted, 13)}
    for j, level in ((2,13),(4,12),(8,11)):
        x = powers[j//2]
        raw = phase.padd(phase.pscale(phase.pmul(x,x),2), phase.pconstant(phase.nearest(-s[j//2]**2)))
        powers[j],_ = down(q,raw,level,headroom,f"T{j}")
    shares = ((F(LEFT),F(LEFT)),tuple(x*q[9]/LEFT for x in root))
    factor_words = [replay_factor(q,cs,scale,powers,s,headroom,label)
                    for cs,scale,label in zip(factors,shares,("left","right"),strict=True)]
    cosine,_ = down(q,phase.pmul(*factor_words),9,headroom,"cosine")
    sine, scale = cosine, root
    for level in (8,7,6):
        squared = tuple(x*x for x in scale)
        correction = phase.enclosed_round(*sorted(-x for x in squared))[0]
        sine,_ = down(q,phase.padd(phase.pscale(phase.pmul(sine,sine),2),phase.pconstant(correction)),
                      level,headroom,f"angle{9-level}")
        scale = tuple(x/q[level] for x in squared)
    assert scale[0] <= INPUT <= scale[1]

    def read_real(words, bounds):
        size = len(words)
        assert words[size//2] == 0 and all(words[j] == -words[size-j] for j in range(1,size//2))
        return [r for r,_ in phase.decoded(words,bounds,cos,len(points))]

    input_values = read_real(shifted,(F(INPUT),F(INPUT)))
    observed = {j: read_real(powers[j],(s[j],s[j])) for j in (0,2,4,8)}
    ideal_curves, fixed_curves = [], []
    for i,x in enumerate(input_values):
        t2 = double_angle(x)
        t4 = double_angle(t2)
        ideal = {0:phase.iv.interval(1),2:t2,4:t4,8:double_angle(t4)}
        fixed = {j:stage[i] for j,stage in observed.items()}
        ideal_curves.append(phase.iv.mul(*real_branches(factors,ideal)))
        fixed_curves.append(phase.iv.mul(*real_branches(factors,fixed)))
    factors_read = [read_real(w,s) for w,s in zip(factor_words,shares,strict=True)]
    sine_read = read_real(sine,(F(INPUT),F(INPUT)))
    targets = [(phase.iv.interval(F(p["target"])), phase.iv.interval(0)) for p in points]
    # Preserve the original phase receipt's ideal inverse of the reconstructed sine.
    poly = phase.pscale(sine,F(1,INPUT))
    value = phase.pconstant(inverse[-1])
    for c in reversed(inverse[:-1]):
        value = phase.padd(phase.pmul(value,poly),phase.pconstant(c))
    final = report_error(phase.decoded(value,(F(1),F(1)),cos,len(points)), targets)
    lo, hi = F(final["squared_lower"]), F(final["squared_upper"])
    assert lo > F(1,2000)**2
    sine_upper = max(map(phase.iv.magnitude,sine_read))
    assert sine_upper < F(41,64)
    diagnostic = {"ideal_all_from_shifted_input": ideal_suffix(ideal_curves,inverse,targets,3),
                  "reconstructed_powers_ideal_factors": ideal_suffix(fixed_curves,inverse,targets,3),
                  "reconstructed_factors_ideal_cosine_and_angles": ideal_suffix(
                      [phase.iv.mul(x,y) for x,y in zip(*factors_read,strict=True)],inverse,targets,3),
                  "reconstructed_cosine_ideal_angles": ideal_suffix(read_real(cosine,root),inverse,targets,3)}
    assert F(diagnostic["ideal_all_from_shifted_input"]["squared_upper"]) < F(1,2000)**2
    assert F(diagnostic["reconstructed_powers_ideal_factors"]["squared_lower"]) > F(1,2000)**2
    observed[1] = input_values
    local = {}
    for j in (2,4,8):
        before = [(double_angle(x),phase.iv.interval(0)) for x in observed[j//2]]
        after = [(x,phase.iv.interval(0)) for x in observed[j]]
        local[f"T{j}"] = report_error(after,before)
    return {"gate": "rejected", "final_error": final, "sine_max_upper": str(sine_upper),
            "sine_guard": "41/64", "sine_words": sine, "maximum_centered_ratio": str(max(headroom.values())),
            "fixed_phase_diagnostics": diagnostic, "power_local_errors": local}


def run():
    baseline = phase.pinned(BENCH/"batch-284-prime-scout.json",phase.PROFILE_SHA)
    archive = phase.pinned(BENCH/"batch-286-cosine-rounding.json",B286_SHA)
    measured = phase.pinned(BENCH/"batch-282-fresh-scalar-raw.json",phase.INPUT_SHA)
    stock = phase.pinned(BENCH/"batch-268-stock-refresh-screen-raw.json",STOCK_HASH)
    fit = phase.pinned(BENCH/"batch-272-fused-inverse.json",FIT_HASH)
    manifest = phase.pinned(BENCH/"batch-289-factor-candidate.json",FACTORS_SHA)
    assert manifest["b284_sha256"] == archive["b284_sha256"] == phase.PROFILE_SHA
    assert manifest["denominator_bits"] == 60 and len(measured["points"]) == 20
    initial_cosine = tuple(map(F,stock["profiles"][47]["cos_exact_dyadic"][:29]))
    inverse = tuple(F(int(n),2**40) for n in next(x for x in fit["fits"] if x["degree"] == 15)["quantized_monomial_numerators_in_2^-40"])
    factors = []
    for nums in manifest["factor_chebyshev_numerators_on_T2"]:
        assert len(nums) == 8 and nums[-1] != 0
        cs = [F(0)]*15
        cs[::2] = [F(n,2**60) for n in nums]
        factors.append(cs)
    assert len(factors) == 2
    seed = select_seed(baseline,initial_cosine,factors,inverse)
    return {"schema":"mollu/b291-compact-factor/v1", "spec_sha256":sha256(SPEC.read_bytes()).hexdigest(),
            "b289_factors_sha256":FACTORS_SHA, "b284_sha256":phase.PROFILE_SHA,
            "b286_sha256":B286_SHA, "b282_sha256":phase.INPUT_SHA, "b272_sha256":FIT_HASH,
            "seed":seed, "transparent":transparency(seed,archive,factors,inverse,measured["points"])}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    result = run()
    if args.verify:
        assert phase.matches_receipt(result,json.loads(RECEIPT.read_text())), "B291 prime and phase receipt changed"
    else:
        print(json.dumps(result,indent=2,allow_nan=False))
