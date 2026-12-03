"""Exact interpolation and retrospective wider address check."""

from fractions import Fraction
import json
from math import ceil
from pathlib import Path

from experiments.replay_stories_cubic import B097
from experiments.stories_masked_multivalue import B089, GAP_SCALE, digest, emit


def derivative_bound(subintervals=1024):
    bounds = []
    for i in range(subintervals):
        a, b = Fraction(i, subintervals), Fraction(i+1, subintervals)
        bounds.append(b*(1-a*a)*max(abs(2-3*a*a), abs(2-3*b*b))/4)
    worst = max(bounds)
    return bounds.index(worst), worst


def tail_bound():
    term = partial_sum = Fraction(1)
    for k in range(1, 65):
        term *= Fraction(93, 8*k)
        partial_sum += term
    return 1/partial_sum


def error_budget(evidence):
    partition, derivative = derivative_bound()
    product = max(abs((z-Fraction(9, 64))*(z-Fraction(1, 64)))
                  for z in (Fraction(0), Fraction(5, 64), Fraction(1, 4)))
    rounding = sum(Fraction(1, 2)**k for k in range(4)) / (1 << 18)
    interpolation = derivative*product/24
    tail = tail_bound()
    gap = Fraction(ceil(Fraction(evidence["exact_logit"]["max_finite_gap_error"])*GAP_SCALE), GAP_SCALE)
    sensitivity = Fraction(611, 200)
    if sensitivity < Fraction(evidence["max_sum_abs_output_head_sensitivity"]):
        raise ValueError("declared sensitivity no longer encloses the archived value")
    error = (max(interpolation+rounding, tail)+gap/4)*sensitivity
    return {"largest_derivative_partition": partition, "sigmoid_fourth_derivative": derivative,
            "nodal_product": product, "local_coefficient_rounding": rounding, "interpolation": interpolation,
            "tail": tail, "upstream_gap_error": gap, "head_sensitivity": sensitivity,
            "conditional_clear_feature_error": error, "feature_margin": Fraction(1, 2000)-error}


def retrospectively_check(fixture, raw, budget):
    origin, scale = fixture["signed_origin"], fixture["coefficient_scale"]
    if (origin, scale) != (-77, 1 << 17) or fixture["table"][50-origin] != [scale//2, 0, 0, 0]:
        raise ValueError("newly reachable negative tail does not fold against positive bin 50")
    margin = budget["feature_margin"]
    if margin <= 0:
        raise ValueError("wider clear contract exceeds the error gate")
    shifts = fixture["torus_shifts"]
    arms = []
    for arm in raw["arms"]:
        distance_max = real_error_max = Fraction(0)
        outside = []
        for probe, o in zip(fixture["probes"], arm["observations"], strict=True):
            gap, index = Fraction(probe["gap_word"], GAP_SCALE), o["coarse_address"]//8
            if probe["label"] != o["label"]:
                raise ValueError("incorrect archival observation")
            distance = abs(gap-Fraction(2*index+1, 8))
            distance_max = max(distance_max, distance)
            if distance > Fraction(1, 2):
                outside.append(probe["label"])
            if not -78 <= index <= 77:
                raise ValueError("observed index outside the wider table")
            expected = [-scale//2, 0, 0, 0] if index == -78 else fixture["table"][index-origin]
            if o["table_words"] != expected:
                raise ValueError("cubic words changed since the encrypted observation")
            error = abs(sum(Fraction(phase-(word << shift), scale << shift)*gap**k
                            for k, (phase, word, shift) in enumerate(zip(o["sample_phases"], expected, shifts, strict=True))))
            real_error_max = max(real_error_max, error)
        weighted_error = budget["head_sensitivity"]*real_error_max
        arms.append({"draw": arm["draw"], "degree": arm["degree"], "digits": arm["digits"],
                     "maximum_gap_to_selected_center": str(distance_max),
                     "maximum_gap_to_selected_center_real": float(distance_max), "outside_probe_labels": outside,
                     "maximum_projected_real_error": float(weighted_error),
                     "passes_retrospective_margin": not outside and weighted_error <= margin})
    return arms


def main():
    fixture_path, raw_path = (Path(str(B097)+suffix) for suffix in ("-fixture.json", "-raw.json"))
    evidence, fixture, raw = (json.loads(p.read_bytes()) for p in (B089, fixture_path, raw_path))
    if raw["fixture_sha256"] != digest(fixture_path) or fixture["b089_sha256"] != digest(B089):
        raise ValueError("input archives disagree")
    budget = error_budget(evidence)
    arms = retrospectively_check(fixture, raw, budget)
    emit({"schema": "mollu/batch-098/address-envelope/v1", "b089_sha256": digest(B089),
          "fixture_sha256": digest(fixture_path), "raw_sha256": digest(raw_path),
          "exact_budget": {key: str(value) for key, value in budget.items()},
          "clear_feature_error": float(budget["conditional_clear_feature_error"]),
          "remaining_feature_margin": float(budget["feature_margin"]), "retrospective": arms})


if __name__ == "__main__":
    main()
