"""Score fixed-denominator Chebyshev powers on the selected B291 phase."""

import argparse
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json

from experiments import stories_b286_cosine_rounding as phase
from experiments.stories_b290_factor_attribution import down, ratio
from stories_b291_compact_factor import (
    B286_SHA, FACTORS_SHA, FIT_HASH, INPUT, LEFT, ideal_suffix, real_branches,
    replay_factor, report_error,
)
from stories_b293_error_feedback import B291_SHA, GATE


SPEC = phase.ROOT / "research/batches/294-fixed-denominator-spec.md"
RECEIPT = phase.BENCH / "batch-294-fixed-denominator.json"
DEGREES = (2, 4, 8)
CHART = F(41, 64)


def powers(q, start, scales):
    original = {
        0: phase.pconstant(1),
        1: phase.padd(start, phase.pconstant(phase.nearest(-F(INPUT, 72)))),
    }
    retained = {}
    headroom = {}
    d = q[13]
    for degree, level in zip(DEGREES, (13, 12, 11), strict=True):
        predecessor = degree // 2
        v = original[predecessor]
        raw = phase.padd(phase.pscale(phase.pmul(v, v), 2),
                         phase.pconstant(phase.nearest(-scales[predecessor]**2)))
        original[degree], _ = down(q, raw, level, headroom, f"base_{degree}")
        if degree == 2:
            headroom["retained_2"] = ratio(q, raw, level - 1)
            retained[2] = raw
            continue

        residual = phase.padd(retained[predecessor], phase.pscale(v, -d))
        wide = phase.padd(phase.pscale(raw, d), phase.pscale(phase.pmul(v, residual), 4))
        # The only missing term from the exact square of C/d, in the wide
        # output units, is 2 B²/d.
        exact_wide = phase.padd(
            phase.pscale(phase.pmul(retained[predecessor], retained[predecessor]), F(2, d)),
            phase.pconstant(d * phase.nearest(-scales[predecessor]**2)),
        )
        assert exact_wide == phase.padd(wide, phase.pscale(phase.pmul(residual, residual), F(2, d)))
        retained[degree], _ = down(q, wide, level, headroom, f"retained_{degree}")
    return original, retained, headroom


def real_readout(words, bounds, cos, count):
    width = len(words)
    assert words[width // 2] == 0 and all(words[i] == -words[-i] for i in range(1, width // 2))
    return [real for real, _ in phase.decoded(words, bounds, cos, count)]


def omitted_coefficients(q, factors, roots, scales):
    s4, s8 = scales[4], scales[8]
    geometry = (F(q[10]*q[11]*q[12])/(s8*s4), F(q[10]*q[11])/s8,
                F(q[10]*q[11])/s4, F(q[10]))
    result = []
    for coeffs, root in zip(factors, roots, strict=True):
        upper, lower = phase.split_cheb(coeffs, 8)
        babies = (*phase.split_cheb(upper, 4), *phase.split_cheb(lower, 4))
        words = phase.quantize_babies(babies, scales, geometry, root)
        result.append([
            [index, j]
            for index, row in enumerate(words) for j, term in row.items()
            if term["nonzero_coefficient"] and not term["integer"]
        ])
    return result


def rounding_score(q, factors, roots, values, value_scales, inverse, targets, cos, suffix):
    headroom = {}
    left, right = [
        replay_factor(q, poly, root, values, value_scales, headroom, label)
        for poly, root, label in zip(factors, roots, ("left", "right"), strict=True)
    ]
    sine, _ = down(q, phase.pmul(left, right), 9, headroom, "cosine")
    scale = suffix
    for level in (8, 7, 6):
        squared = tuple(x*x for x in scale)
        correction = phase.enclosed_round(*sorted(-x for x in squared))[0]
        raw = phase.padd(phase.pscale(phase.pmul(sine, sine), 2), phase.pconstant(correction))
        sine, _ = down(q, raw, level, headroom, f"angle_q{level}")
        scale = tuple(x/q[level] for x in squared)
    assert scale[0] <= INPUT <= scale[1]
    readout = real_readout(sine, (F(INPUT), F(INPUT)), cos, len(targets))
    chart_lower = F(max(max(0, lo, -hi) for lo, hi in readout), phase.iv.FIXED_UNIT)
    chart_upper = max(map(phase.iv.magnitude, readout))
    poly = phase.pscale(sine, F(1, INPUT))
    output = phase.pconstant(inverse[-1])
    for c in reversed(inverse[:-1]):
        output = phase.padd(phase.pmul(output, poly), phase.pconstant(c))
    error = report_error(phase.decoded(output, (F(1), F(1)), cos, len(targets)), targets)
    status = "inconclusive"
    if chart_lower > CHART:
        status = "outside_chart"
    elif chart_upper > CHART:
        status = "chart_inconclusive"
    elif F(error["squared_upper"]) <= GATE**2:
        status = "passes"
    elif F(error["squared_lower"]) > GATE**2:
        status = "rejected"
    return {"error": error, "status": status, "chart_lower": str(chart_lower), "chart_upper": str(chart_upper),
            "headroom_ratio": str(max(headroom.values()))}


def replay():
    archive = phase.pinned(phase.BENCH / "batch-291-compact-factor.json", B291_SHA)
    start = phase.pinned(phase.BENCH / "batch-286-cosine-rounding.json", B286_SHA)
    fixture = phase.pinned(phase.BENCH / "batch-282-fresh-scalar-raw.json", phase.INPUT_SHA)
    manifest = phase.pinned(phase.BENCH / "batch-289-factor-candidate.json", FACTORS_SHA)
    fitted = phase.pinned(phase.BENCH / "batch-272-fused-inverse.json", FIT_HASH)
    f40 = next(x for x in fitted["fits"] if x["degree"] == 15)["quantized_monomial_numerators_in_2^-40"]
    inverse = [F(int(n), 2**40) for n in f40]
    factors = []
    for row in manifest["factor_chebyshev_numerators_on_T2"]:
        polynomial = [F(0)] * 15
        polynomial[::2] = [F(n, 2**60) for n in row]
        factors.append(polynomial)
    points = fixture["points"]
    assert len(points) == 20
    targets = [(phase.iv.interval(F(p["target"])), phase.iv.interval(0)) for p in points]

    q = archive["seed"]["q"]
    scales, _, suffix = phase.scales(q, INPUT)
    roots = ((F(LEFT), F(LEFT)), tuple(x*q[9]/LEFT for x in suffix))
    original, retained, headroom = powers(q, start["transparent_subring"]["initial_centered_coefficients"], scales)
    cos = phase.cosine_table()
    modes = []
    for select in product((False, True), repeat=3):
        values = dict(original)
        value_scales = dict(scales)
        for degree, use_retained in zip(DEGREES, select, strict=True):
            if use_retained:
                values[degree] = retained[degree]
                value_scales[degree] *= q[13]
        reads = {}
        for degree in (0, *DEGREES):
            bounds = (value_scales[degree],) * 2
            reads[degree] = real_readout(values[degree], bounds, cos, len(targets))
        curves = []
        for i in range(len(targets)):
            row = {degree: readout[i] for degree, readout in reads.items()}
            curves.append(phase.iv.mul(*real_branches(factors, row)))
        modes.append({
            "retained": [degree for degree, pick in zip(DEGREES, select, strict=True) if pick],
            "ideal_factors": ideal_suffix(curves, inverse, targets, 3),
            "omitted_nonzero_terms": omitted_coefficients(q, factors, roots, value_scales),
            "rounded_factors": rounding_score(q, factors, roots, values, value_scales,
                                              inverse, targets, cos, suffix),
        })
    assert modes[0]["rounded_factors"]["error"] == archive["transparent"]["final_error"]
    assert modes[0]["ideal_factors"] == archive["transparent"]["fixed_phase_diagnostics"][
        "reconstructed_powers_ideal_factors"]
    return {"schema": "mollu/b294-fixed-denominator/v1", "b291_sha256": B291_SHA,
            "spec_sha256": sha256(SPEC.read_bytes()).hexdigest(), "denominator": q[13],
            "power_headroom": {name: str(value) for name, value in headroom.items()},
            "error_gate": str(GATE), "modes": modes}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = replay()
    if args.verify:
        assert phase.matches_receipt(result, json.loads(RECEIPT.read_text())), "B294 receipt changed"
    else:
        print(json.dumps(result, indent=2, allow_nan=False))
