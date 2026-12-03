"""Exact active inverse degree bound and all-head scalar broadcast screen."""

from fractions import Fraction
import json
from math import comb
from pathlib import Path

from experiments.stories_b202_factored_rms import (
    ARCHIVES, BENCH, CENTER, DEGREE, GATE, RADIUS, cohorts, digest, divided,
    exact_value, extrema, read, rms_arrays,
)


FIT = BENCH / "batch-202-factored-rms.json"
SOURCE = Path(__file__).resolve()
SPEC = BENCH.parent / "research/batches/205-broadcast-inverse-spec.md"
EPSILON = Fraction(1, 1024)


def polynomial(fit):
    c, h = [Fraction(fit[key][0]) for key in ("centers", "radii")]
    previous = [Fraction(1)] + [Fraction(0)] * DEGREE
    powers = [-c/h, 1/h] + [Fraction(0)] * (DEGREE-1)
    coeffs = list(map(Fraction, fit["coefficients"][:DEGREE]))
    coeffs.append(Fraction(fit["coefficients"][-1]) * h**DEGREE)
    result = [coeffs[0] * a for a in previous]
    for term in coeffs[1:]:
        result = [a + term*b for a, b in zip(result, powers, strict=True)]
        shifted = [Fraction(0), *powers[:-1]]
        previous, powers = powers, [2*(x-c*y)/h - z for x, y, z in zip(shifted, powers, previous, strict=True)]
    return result


def bernstein_interval(coeffs, lo, hi):
    degree = len(coeffs) - 1
    power = [(hi-lo)**j * sum(coeffs[i]*comb(i, j)*lo**(i-j) for i in range(j, degree+1))
             for j in range(degree+1)]
    enclosure = [sum(power[k]*Fraction(comb(j, k), comb(degree, k)) for k in range(j+1))
                 for j in range(degree+1)]
    return min(enclosure), max(enclosure)


def chart_bound(coeffs):
    real_boxes = [bernstein_interval(coeffs, Fraction(j-16, 16), Fraction(j-15, 16)) for j in range(32)]
    real_max = max(abs(end) for interval in real_boxes for end in interval)
    derivative = sum(j * abs(c) * (1 + EPSILON)**(j-1) for j, c in enumerate(coeffs) if j)
    total = real_max + EPSILON*derivative
    outward = lambda v: -(-v.numerator*(1 << 50)//v.denominator)
    return {"subintervals": 32, "imaginary_radius": str(EPSILON),
            "real_max_upper_q50": outward(real_max), "imaginary_change_upper_q50": outward(EPSILON*derivative),
            "broadcast_upper_q50": outward(total), "passes_guard_bound": total < 8}


def replay_cohorts(fit, coeffs, groups):
    summary = {}
    for name, rows in groups.items():
        largest, peak = Fraction(0), None
        for r, _ in rows:
            for head, v in enumerate(r["fitted_paired_energies"]):
                chart = (Fraction(float(v)) - CENTER)/RADIUS
                ev = exact_value(fit, v, 0)
                assert sum(a*chart**j for j, a in enumerate(coeffs)) == ev
                if abs(ev) > largest:
                    largest, peak = abs(ev), {"tokens": r["tokens"], "head": head}
        summary[name] = {"pairs": len(rows), "maximum_magnitude": str(largest), "peak": peak}
    return summary


def main():
    raw = read(FIT)
    source = {k: read(v) for k, v in ARCHIVES.items()}
    assert raw["sources"] == {k: digest(v) for k, v in ARCHIVES.items()}
    coeffs = polynomial(raw["fit"])
    groups = cohorts(source)
    bound = chart_bound(coeffs)
    energy, target = rms_arrays(groups["fit"], source["rms"]["chebyshev"])
    ids = extrema(energy, 0, 6)
    value, weight = divided(energy, target, 0, ids)
    lower = abs(value)/weight
    payload = 4 * (11+10) * 32768 * 8
    result = {"schema": "mollu/batch-205/scalar-inverse/v1",
              "source_sha256": {p.name: digest(p) for p in (FIT, SOURCE, SPEC)},
              "complex_chart_bound": bound, "sample_cohorts": replay_cohorts(raw["fit"], coeffs, groups),
              "depth_two": {"head": 0, "sites": [groups["fit"][i][0]["tokens"] for i in ids],
                            "exact_inverse_error_lower_bound": str(lower),
                            "crosses_inverse_gate": lower > GATE, "gate": str(GATE)},
              "encoded_operand_model": {"removed_vector_operands": 8, "removed_prepared_coefficient_bytes": payload,
                                        "scalar_additions": 8, "consumed_levels": 3}}
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
