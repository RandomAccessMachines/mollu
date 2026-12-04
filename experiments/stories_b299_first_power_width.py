"""Check first-power width transfers on the pinned B291 transparent phases."""

import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from math import prod, sqrt

from experiments import stories_b286_cosine_rounding as phase
from experiments.stories_b290_factor_attribution import down, ratio
from projected_trace_storage_screen import prime64
from stories_b278_short_scale import plan
from stories_b291_compact_factor import (
    B286_SHA, FACTORS_SHA, FIT_HASH, INPUT, LEFT, OUTPUT, STRIDE,
    double_angle, factor_scales8, ideal_suffix, real_branches, report_error,
)
from stories_b294_fixed_denominator import CHART, omitted_coefficients, real_readout, rounding_score
from stories_b295_power_collision import B282_SHA, B291_SHA, GATE, TARGET_UNITS, target_enclosure


SPEC = phase.ROOT / "research/batches/299-first-power-width-spec.md"
RECEIPT = phase.BENCH / "batch-299-first-power-width.json"
COLLISION_SHA = "cb3d018ca83d65f71d0479cc4f6d8485fb9b667eea1da618a501c5b550e1f533"
DEGREES = (2, 4, 8)


def next_smaller_prime(cap, excluded):
    start = cap-(cap-1)%STRIDE
    return next(prime for prime in range(start, 1, -STRIDE) if prime not in excluded and prime64(prime))


def moved_width(base, p, m):
    q = list(base)
    rest = {*q[:12], q[14], p}
    q[13] = next_smaller_prime(q[13]//m, rest)
    width_limit = 2**430//(prod(base[:12])*q[13]*base[14]*p)
    q[12] = next_smaller_prime(min(m*q[12], width_limit), rest | {q[13]})
    return q


def first_word_check(q, multiplier, amplitude, original_witness):
    shift = phase.nearest(F(-INPUT, 72))
    h = INPUT*amplitude/18
    d = q[13]
    roster = [F(-1)+F(j, 8192) for j in range(33)]
    hulls, max_width_squared, witness = [], F(0), None
    unique, ambiguous_roster_points = 0, 0
    for carry in range(-16, 17):
        c = F(INPUT*carry, 18)

        def t1(energy):
            return phase.nearest(c+h*energy)

        def t2(word):
            raw = multiplier*(2*(word+shift)**2-INPUT**2)
            assert 2*abs(raw) < prod(q[:14])
            result = phase.nearest(F(raw, d))
            assert 2*abs(result) < prod(q[:13])
            return result

        first, last = t1(F(-1)), t1(F(1))
        assert (first+shift)*(last+shift) > 0
        hulls.append(sorted((t2(first), t2(last))))
        s_min = min(abs(first+shift), abs(last+shift))
        max_word_distance = d//(4*multiplier*s_min)
        max_energy_distance = (max_word_distance+1)/h
        for band in range(64):
            left = F(-1)+F(band, 32)
            right = min(F(1), left+F(1, 32)+max_energy_distance)
            local_min = min(abs(t1(left)+shift), abs(t1(right)+shift))
            local_width = (d//(4*multiplier*local_min)+1)/h
            squared = 784*local_width**2/(9+7*left)**3
            max_width_squared = max(max_width_squared, squared)

        buckets = {}
        for energy in roster:
            word = t1(energy)
            buckets.setdefault(t2(word), []).append((energy, word))
        unique += len(buckets)
        for output_word, members in buckets.items():
            (lo, lo_word), (hi, hi_word) = members[0], members[-1]
            if lo_word == hi_word:
                continue
            ambiguous_roster_points += len(members)
            gap = F(target_enclosure(lo)[0]-target_enclosure(hi)[1], TARGET_UNITS)
            if gap > 2*GATE and (witness is None or gap > F(witness["target_gap_lower"])):
                witness = {"sector": carry, "energies": [str(lo), str(hi)],
                           "t1_words": [lo_word, hi_word], "common_t2_word": output_word,
                           "target_gap_lower": str(gap)}
    original_pair = [phase.nearest(F(multiplier*row["t2_numerator"], d))
                     for row in (original_witness["left"], original_witness["right"])]
    sorted_hulls = sorted(hulls)
    minimum_gap = min(b[0]-a[1] for a, b in zip(sorted_hulls, sorted_hulls[1:]))
    if witness is not None:
        assert max_width_squared > (2*GATE)**2
    return {"hulls_by_sector": hulls, "minimum_between_sector_word_gap": minimum_gap,
            "b295_witness_result_words": original_pair,
            "roster_points": 33**2, "roster_unique_tuples": unique,
            "roster_points_in_nontrivial_equal_tuple": ambiguous_roster_points,
            "roster_harmful_witness": witness,
            "continuous_squared_ambiguity_upper": str(max_width_squared),
            "continuous_ambiguity_upper_summary": sqrt(max_width_squared),
            "continuous_no_harmful_collision_certified": minimum_gap > 0 and max_width_squared <= (2*GATE)**2}


def power_replay(q, multiplier, start):
    values = {0: phase.pconstant(1), 1: phase.padd(start, phase.pconstant(phase.nearest(F(-INPUT, 72))))}
    scales = {0: F(1), 1: F(INPUT)}
    headroom = {"input": ratio(q, start, 13), "shifted_input": ratio(q, values[1], 13)}
    for degree, cap in zip(DEGREES, (13, 12, 11), strict=True):
        prev = degree//2
        raw = phase.padd(phase.pscale(phase.pmul(values[prev], values[prev]), 2),
                         phase.pconstant(phase.nearest(-scales[prev]**2)))
        headroom[f"T{degree}_raw"] = ratio(q, raw, cap)
        m = multiplier if degree == 2 else 1
        values[degree], _ = down(q, phase.pscale(raw, m), cap, headroom, f"T{degree}")
        scales[degree] = m*scales[prev]**2/q[cap]
    return values, scales, headroom


def factor_guards(q, factors, scales):
    s4, s8 = scales[4], scales[8]
    geometry = (F(q[10]*q[11]*q[12])/(s8*s4), F(q[10]*q[11])/s8,
                F(q[10]*q[11])/s4, F(q[10]))
    roots8 = factor_scales8(q)
    assert roots8[0]*roots8[1] == F(INPUT*q[6]*q[7]**2*q[8]**4*q[9]**8)
    result = []
    for label, coefficients, root8 in zip(("left", "right"), factors, roots8, strict=True):
        high, low = phase.split_cheb(coefficients, 8)
        babies = (*phase.split_cheb(high, 4), *phase.split_cheb(low, 4))
        for index, (baby, geometry_scale) in enumerate(zip(babies, geometry, strict=True)):
            assert all(c == 0 for c in baby[1::2]) and len(baby) <= 4
            if len(baby) <= 2:
                continue
            # The pinned guard can execute zero positive-power coefficients too.
            relative8 = (scales[2]/geometry_scale)**8/root8
            result.append({"factor": label, "baby": index, "strict": relative8 < 1,
                           "first_power_over_baby_scale_eighth_power": str(relative8)})
    return result


def evaluate(q, multiplier, start, amplitude, factors, inverse, targets, cos, original_witness):
    values, scales, headroom = power_replay(q, multiplier, start)
    _, _, suffix = phase.scales(q, INPUT)
    roots = ((F(LEFT), F(LEFT)), tuple(x*q[9]/LEFT for x in suffix))
    count = len(targets)
    read = {j: real_readout(values[j], (scales[j], scales[j]), cos, count) for j in values}
    ideal_power_errors = []
    for degree in DEGREES:
        want = read[1]
        for _ in range(degree.bit_length()-1):
            want = [double_angle(r) for r in want]
        ideal_power_errors.append(report_error([(r, phase.iv.interval(0)) for r in read[degree]],
                                               [(r, phase.iv.interval(0)) for r in want]))
    fixed = [phase.iv.mul(*real_branches(factors, {j: r[i] for j, r in read.items()})) for i in range(count)]
    ideal_sine = fixed
    for _ in range(3):
        ideal_sine = [double_angle(r) for r in ideal_sine]
    ideal_inside = max(map(phase.iv.magnitude, ideal_sine)) <= CHART
    ideal = ideal_suffix(fixed, inverse, targets, 3)
    rounded = rounding_score(q, factors, roots, values, scales, inverse, targets, cos, suffix)
    guards = factor_guards(q, factors, scales)
    first = first_word_check(q, multiplier, amplitude, original_witness)
    strict = all(g["strict"] for g in guards)
    advances = (strict and first["continuous_no_harmful_collision_certified"]
                and ideal_inside and F(ideal["squared_upper"]) <= GATE**2 and rounded["status"] == "passes")
    return {"advance": advances, "strict_baby_guards": strict, "guards": guards,
            "power_scales": {str(j): str(scales[j]) for j in DEGREES},
            "power_peak_headroom_ratio": str(max(headroom.values())),
            "first_stored_tuple": first,
            "power_errors_against_same_encoded_input": dict(zip(map(str, DEGREES), ideal_power_errors, strict=True)),
            "represented_powers_ideal_later": ideal, "represented_powers_ideal_chart_valid": ideal_inside,
            "omitted_nonzero_baby_terms": omitted_coefficients(q, factors, roots, scales),
            "rounded_factors_and_angles_ideal_inverse": rounded}


def replay():
    baseline = phase.pinned(phase.BENCH / "batch-291-compact-factor.json", B291_SHA)
    collision = phase.pinned(phase.BENCH / "batch-295-power-collision.json", COLLISION_SHA)
    fixture = phase.pinned(phase.BENCH / "batch-282-fresh-scalar-raw.json", B282_SHA)
    source = phase.pinned(phase.BENCH / "batch-286-cosine-rounding.json", B286_SHA)
    factor_data = phase.pinned(phase.BENCH / "batch-289-factor-candidate.json", FACTORS_SHA)
    fit = phase.pinned(phase.BENCH / "batch-272-fused-inverse.json", FIT_HASH)
    q0, p = baseline["seed"]["q"], baseline["seed"]["p"][0]
    start = source["transparent_subring"]["initial_centered_coefficients"]
    assert len(start) == 64 and all(type(x) is int for x in start)
    amplitude = F(fixture["chart_amplitude"])
    assert amplitude == F(collision["amplitude"]) and fixture["slots"] == 32
    assert amplitude == F(2**51*741451, 1099511922689)**2*F(14*2**19, q0[0]*q0[1])
    inverse = [F(int(x), 2**40) for fit_row in fit["fits"] if fit_row["degree"] == 15
               for x in fit_row["quantized_monomial_numerators_in_2^-40"]]
    factors = []
    for row in factor_data["factor_chebyshev_numerators_on_T2"]:
        coeffs = [F(0)]*15
        coeffs[::2] = [F(x, 2**60) for x in row]
        factors.append(coeffs)
    targets = [(phase.iv.interval(F(x["target"])), phase.iv.interval(0)) for x in fixture["points"]]
    assert len(targets) == 20
    cos = phase.cosine_table()
    inverse_guards = []
    ending = plan(q0, 5, INPUT, inverse, False, F(OUTPUT**8), strict_guard_ratios=inverse_guards)
    assert max(inverse_guards) < 1 and ending["modeled_output_q"] == 1 and ending["requested_scale_satisfied"]
    arms = []
    for nominal_bits in range(5):
        m = 2**nominal_bits
        choices = [("control" if m == 1 else "public_scale_up", q0, m)]
        if m != 1:
            choices.append(("move_width_q13_to_q12", moved_width(q0, p, m), 1))
        for label, q, multiplier in choices:
            full = [*q, p]
            assert len(set(full)) == len(full) and all(x < 2**61 and x%STRIDE == 1 and prime64(x) for x in full)
            assert prod(full) <= 2**430 and q[:12] == q0[:12] and q[14] == q0[14]
            result = evaluate(q, multiplier, start, amplitude, factors, inverse, targets, cos,
                              collision["witness"])
            arms.append({"mode": label, "nominal_bits": nominal_bits, "q12": q[12], "q13": q[13],
                         "exact_qp": str(prod(full)), "first_scale_gain": str(F(multiplier*q0[13], q[13])),
                         "extra_public_degree_one_multiplications": int(multiplier > 1), **result})
    assert len(arms) == 9
    control = arms[0]
    assert control["first_stored_tuple"]["roster_harmful_witness"] is not None
    assert control["strict_baby_guards"]
    leading_ratio0 = max(F(g["first_power_over_baby_scale_eighth_power"])
                         for g in control["guards"] if g["baby"] == 0)
    # First-drop multiplier m increases the leading operand/accumulator ratio by m^7.
    assert leading_ratio0*8**56 < 1 < leading_ratio0*9**56
    for row in arms:
        if row["mode"] != "public_scale_up":
            continue
        for original, candidate in zip(control["guards"], row["guards"], strict=True):
            exponent = (7, 5, 3, 1)[original["baby"]]
            base = F(original["first_power_over_baby_scale_eighth_power"])
            assert F(candidate["first_power_over_baby_scale_eighth_power"]) == base*2**(8*exponent*row["nominal_bits"])
    fixed = baseline["transparent"]["fixed_phase_diagnostics"]
    assert phase.matches_receipt(control["represented_powers_ideal_later"], fixed["reconstructed_powers_ideal_factors"])
    assert phase.matches_receipt(control["rounded_factors_and_angles_ideal_inverse"]["error"],
                                 baseline["transparent"]["final_error"])
    ideal_control = fixed["ideal_all_from_shifted_input"]
    assert F(ideal_control["squared_upper"]) <= GATE**2
    return {"schema": "mollu/b299-first-power-width/v1", "spec_sha256": sha256(SPEC.read_bytes()).hexdigest(),
            "baseline_sha256": B291_SHA, "b295_sha256": COLLISION_SHA, "encoded_source_sha256": B286_SHA,
            "factor_sha256": FACTORS_SHA, "inverse_sha256": FIT_HASH, "targets_sha256": B282_SHA,
            "base_q": q0, "p": p, "input_scale": INPUT, "inverse_output_scale": OUTPUT,
            "gate": str(GATE), "chart": str(CHART), "inverse_strict_and_output_q1": True,
            "archived_ideal_control_on_same_encoded_input": ideal_control,
            "max_strict_integer_public_multiplier_at_fixed_geometry": 8,
            "ciphertext_products_before_angles": 10, "rescales_before_angles": 12,
            "arms": arms}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    actual = replay()
    if args.verify:
        assert phase.matches_receipt(actual, json.loads(RECEIPT.read_text()))
    else:
        print(json.dumps(actual, indent=2, allow_nan=False))
