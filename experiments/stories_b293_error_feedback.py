"""Evaluate first-order feedback on the fixed public B291 power residuals."""

import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from math import sqrt

from experiments import stories_b286_cosine_rounding as phase
from experiments.stories_b290_factor_attribution import down
from stories_b291_compact_factor import (
    B286_SHA, FACTORS_SHA, FIT_HASH, INPUT, ideal_suffix, real_branches,
)


BENCH = phase.BENCH
B291_SHA = "cd47ba8e67eca7969b9c1df2d26517e6fef802043a3c357c2dfc9fb186edaff1"
SPEC = phase.ROOT / "research/batches/293-error-feedback-spec.md"
RECEIPT = BENCH / "batch-293-error-feedback-pilot.json"
GATE = F(1, 2000)


def square_step(x):
    return phase.padd(phase.pscale(phase.pmul(x, x), 2), phase.pconstant(-1))


def replay():
    b291 = phase.pinned(BENCH/"batch-291-compact-factor.json", B291_SHA)
    source = phase.pinned(BENCH/"batch-286-cosine-rounding.json", B286_SHA)
    fixture = phase.pinned(BENCH/"batch-282-fresh-scalar-raw.json", phase.INPUT_SHA)
    manifest = phase.pinned(BENCH/"batch-289-factor-candidate.json", FACTORS_SHA)
    fitted = phase.pinned(BENCH/"batch-272-fused-inverse.json", FIT_HASH)
    inverse = next(x for x in fitted["fits"] if x["degree"] == 15)
    inverse = [F(int(n), 2**40) for n in inverse["quantized_monomial_numerators_in_2^-40"]]
    points = fixture["points"]
    factors = []
    for nums in manifest["factor_chebyshev_numerators_on_T2"]:
        poly = [F(0)]*15
        poly[::2] = [F(n, 2**60) for n in nums]
        factors.append(poly)
    q = b291["seed"]["q"]
    scales, _, _ = phase.scales(q, INPUT)
    start = source["transparent_subring"]["initial_centered_coefficients"]
    words = {1: phase.padd(start, phase.pconstant(phase.nearest(-F(INPUT, 72))))}
    for j, level in ((2, 13), (4, 12), (8, 11)):
        prev = words[j//2]
        raw = phase.padd(phase.pscale(phase.pmul(prev, prev), 2),
                         phase.pconstant(phase.nearest(-scales[j//2]**2)))
        words[j], _ = down(q, raw, level, {}, f"T{j}")
    stored = {j: phase.pscale(v, 1/scales[j]) for j, v in words.items()}
    ideal = {1: stored[1]}
    corrected = {1: stored[1]}
    feedback = phase.pconstant(0)
    cosines = phase.cosine_table()
    discrepancies = {}
    for j in (2, 4, 8):
        prev = stored[j//2]
        ideal[j] = square_step(ideal[j//2])
        local = phase.padd(stored[j], phase.pscale(square_step(prev), -1))
        feedback = phase.padd(phase.pscale(phase.pmul(prev, feedback), 4), local)
        corrected[j] = phase.padd(stored[j], phase.pscale(feedback, -1))
        diff = phase.padd(corrected[j], phase.pscale(ideal[j], -1))
        rows = phase.decoded(diff, (F(1), F(1)), cosines, len(points))
        discrepancies[str(j)] = str(max(map(phase.norm_upper2, rows)))

    targets = [(phase.iv.interval(F(p["target"])), phase.iv.interval(0)) for p in points]

    def score(powers):
        values = {}
        for j in (2, 4, 8):
            words = powers[j]
            assert words[32] == 0 and all(words[k] == -words[-k] for k in range(1, 32))
            values[j] = [r for r, _ in phase.decoded(words, (F(1), F(1)), cosines, len(points))]
        curves = []
        for i in range(len(points)):
            row = {j: level[i] for j, level in values.items()}
            row[0] = phase.iv.interval(1)
            curves.append(phase.iv.mul(*real_branches(factors, row)))
        report = ideal_suffix(curves, inverse, targets, 3)
        if F(report["squared_upper"]) <= GATE**2:
            report["status"] = "passes"
        elif F(report["squared_lower"]) > GATE**2:
            report["status"] = "rejected"
        else:
            report["status"] = "inconclusive"
        return report

    result = {k: score(v) for k, v in (("stored", stored), ("ideal", ideal), ("first_order", corrected))}
    assert result["stored"]["status"] == "rejected"
    assert result["ideal"]["status"] == result["first_order"]["status"] == "passes"
    return {"schema": "mollu/b293-error-feedback-pilot/v1", "spec_sha256": sha256(SPEC.read_bytes()).hexdigest(),
            "b291_sha256": B291_SHA, "max_error_gate": str(GATE), "scores": result,
            "corrected_power_error_upper_squared": discrepancies,
            "maximum_corrected_power_error_upper_summary": sqrt(max(map(F, discrepancies.values())))}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = replay()
    if args.verify:
        assert phase.matches_receipt(result, json.loads(RECEIPT.read_text()))
    else:
        print(json.dumps(result, indent=2, allow_nan=False))
