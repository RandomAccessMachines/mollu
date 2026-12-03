"""Exact numerical gate for diagonal Padé attention with homogeneous RMS."""

from fractions import Fraction
import json
from math import factorial, isqrt, prod
from statistics import median

from experiments.periodic_state_screen import (
    B166, QK_FIXTURE, VALUE_FIXTURE, ceil, digest, floor, gap_data, read,
)


B170 = "benchmarks/batch-170-residual-rms-fixture.json"
B171 = "benchmarks/batch-171-shared-rms-replay.json"
SOURCES = (QK_FIXTURE, VALUE_FIXTURE, B166, B170, B171, "Mollu/ProjectiveRMSNorm.lean",
           "experiments/periodic_state_screen.py", "experiments/projective_pade_attention.py",
           "research/batches/194-projective-pade-spec.md", "research/batches/194-projective-pade-conditioning-spec.md")
GAIN_GATE = Fraction(9, 100000)
PROJECTION_GATE = Fraction(1, 2000)
RMS_GATE = Fraction(1, 500)
OUTWARD_SCALE = 1 << 60


def diagonal_pade(n):
    return [Fraction(factorial(2 * n - j) * factorial(n), factorial(2 * n) * factorial(n - j) * factorial(j))
            for j in range(n + 1)]


def even_and_odd(coeffs, x):
    parts = [sum(coeffs[j] * x**j for j in range(parity, len(coeffs), 2)) for parity in range(2)]
    assert parts[0] >= 1
    return tuple(parts)


def paired_sum(leaves):
    assert len(leaves) == 8
    while len(leaves) > 1:
        leaves = [(tuple(x * d + y * b for x, y in zip(a, c, strict=True)), b * d)
                  for (a, b), (c, d) in zip(leaves[::2], leaves[1::2], strict=True)]
    return leaves[0]


def sqrt_enclosure(x):
    assert x > 0
    r = isqrt(floor(OUTWARD_SCALE**2 * x))
    lo, hi = Fraction(r, OUTWARD_SCALE), Fraction(r + 1, OUTWARD_SCALE)
    assert 0 < lo and lo * lo <= x < hi * hi
    return lo, hi


def outward(x):
    return [floor(OUTWARD_SCALE * x), ceil(OUTWARD_SCALE * x)]


def levels(order):
    numerator_monomial_degree = order + 1
    separate_leaf = (order - 1).bit_length() + 1
    absorbed_leaf = (numerator_monomial_degree - 1).bit_length()
    return {"separate_leaf_power_and_value_depth": separate_leaf,
            "balanced_monomial_leaf_depth": absorbed_leaf,
            "balanced_pair_merge_layers": 3,
            "per_merge_two_numerator_products_and_one_denominator_product": 3,
            "separate_depth_after_gap_through_projective_residual": separate_leaf + 3,
            "balanced_monomial_depth_after_gap_through_projective_residual": absorbed_leaf + 3,
            "balanced_monomial_depth_after_gap_including_existing_six_layer_suffix": absorbed_leaf + 9,
            "default_comparator_projection_from_gap_plus_suffix_depth": 12,
            "extra_dot_multiplication_layer_if_counting_raw_qk_boundary": 1}


def order_independent_conditioning(qk, values, rms, epsilon, interval):
    rows = {tuple(row["tokens"]): (row, uv, skip) for row, uv, skip in zip(qk, values, rms, strict=True)}
    def components(tokens):
        q, uv, s = rows[tokens]
        squares = [Fraction(word, 1 << 40)**2 for word in q["new_gap_f40"]]
        target_r = [Fraction(y) + Fraction(skip) for y, skip in zip(uv["real_target"], s["skip"], strict=True)]
        return squares, target_r

    high_tokens, low_tokens = (259, 421), (162, 10)
    high_sq, high_target = components(high_tokens)
    low_sq, low_target = components(low_tokens)
    assert all(v < 8 for v in low_sq)
    high_d_lower = prod(1 + v / 12 for v in high_sq)
    low_d_upper = prod(1 / (1 - v / 8) for v in low_sq)
    high_variance_lower = sum(max(abs(x) - PROJECTION_GATE, 0)**2 for x in high_target) / 64 + epsilon
    low_variance_upper = sum((abs(x) + PROJECTION_GATE)**2 for x in low_target) / 64 + epsilon
    ratio = (high_d_lower / low_d_upper)**2 * high_variance_lower / low_variance_upper
    assert ratio > interval[1] / interval[0]
    return {"high_pair": high_tokens, "low_pair": low_tokens,
            "high_denominator_lower_f60": floor(high_d_lower * OUTWARD_SCALE),
            "low_denominator_upper_f60": ceil(low_d_upper * OUTWARD_SCALE),
            "high_residual_variance_lower_f60": floor(high_variance_lower * OUTWARD_SCALE),
            "low_residual_variance_upper_f60": ceil(low_variance_upper * OUTWARD_SCALE),
            "projective_variance_ratio_exact_lower_f60": floor(ratio * OUTWARD_SCALE),
            "scoped_result": "any heterogeneous diagonal Pade even-part denominator orders >=2 under 5e-4 projection contract"}


def evaluate(order, gaps, all_values, all_rms, epsilon, gamma, interval):
    coeffs = diagonal_pade(order)
    max_gain_upper = max_projection_error = max_rms_upper = Fraction(0)
    max_gain_lower = Fraction(0)
    gain_witness = None
    variances = []
    for row_number, (values, norm) in enumerate(zip(all_values, all_rms, strict=True)):
        row_gaps = gaps[8 * row_number:8 * row_number + 8]
        tokens = tuple(values["tokens"])
        assert tuple(norm["tokens"]) == tokens and all(g.tokens == tokens for g in row_gaps)
        leaves = []
        rational_sum = [Fraction(0)] * 64
        for h, gap in enumerate(row_gaps):
            denom, odd = even_and_odd(coeffs, Fraction(gap.word, 1 << 40))
            gain = odd / (2 * denom)
            lo, hi = (Fraction(floor(gap.targets[0] * OUTWARD_SCALE), OUTWARD_SCALE),
                      Fraction(ceil(gap.targets[1] * OUTWARD_SCALE), OUTWARD_SCALE))
            upper = max(gain - lo, hi - gain)
            lower = max(gain - hi, lo - gain, 0)
            if upper > max_gain_upper:
                gain_witness = dict(gap.id(), gain_outward_f60=outward(gain),
                                    gain_lower_error_f60=floor(lower * OUTWARD_SCALE))
                max_gain_upper = upper
            max_gain_lower = max(max_gain_lower, lower)
            head = []
            for j, (u, v) in enumerate(zip(values["u"][h], values["v"][h], strict=True)):
                # Keep the issuer's F13 values, with exact rational gain.
                mean = Fraction(u + v, 1 << 14)
                diff = Fraction(u - v, 1 << 13)
                numerator = denom * mean + Fraction(1, 2) * odd * diff
                head.append(numerator)
                rational_sum[j] += mean + gain * diff
            leaves.append((tuple(head), denom))

        numerator, denom = paired_sum(leaves)
        assert denom == prod(d for _, d in leaves)
        assert all(a == denom * b for a, b in zip(numerator, rational_sum, strict=True))
        skip = [Fraction(s) for s in norm["skip"]]
        residual = [a + s for a, s in zip(rational_sum, skip, strict=True)]
        projected = [a + denom * s for a, s in zip(numerator, skip, strict=True)]
        assert all(a == denom * b for a, b in zip(projected, residual, strict=True))
        std_var = sum(x * x for x in residual) / 64 + epsilon
        proj_var = sum(x * x for x in projected) / 64 + epsilon * denom**2
        assert proj_var == std_var * denom**2
        variances.append((proj_var, std_var, denom, tokens, row_number))

        max_projection_error = max(max_projection_error, *(abs(a - Fraction(y)) for a, y in
                                   zip(rational_sum, values["real_target"], strict=True)))
        lo, hi = sqrt_enclosure(std_var)
        for x, weight, y in zip(residual, gamma, norm["model_norm"], strict=True):
            output = x * weight
            max_rms_upper = max(max_rms_upper, abs(output / lo - Fraction(y)), abs(output / hi - Fraction(y)))

    minimal, maximal = min(variances), max(variances)
    spread = maximal[0] / minimal[0]
    scale_sq_min, scale_sq_max = interval[0] / minimal[0], interval[1] / maximal[0]
    fits = scale_sq_min <= scale_sq_max
    assert fits == (spread <= interval[1] / interval[0])

    def variance_witness(v):
        return {"tokens": v[3], "row_including_warmup": v[4], "projective_variance_outward_f60": outward(v[0]),
                "ordinary_residual_variance_outward_f60": outward(v[1]), "positive_common_denominator_outward_f60": outward(v[2])}

    return {"pade_order": order, "positive_denominator": True,
            "gain_error_upper_f60": ceil(max_gain_upper * OUTWARD_SCALE),
            "gain_error_lower_f60": floor(max_gain_lower * OUTWARD_SCALE), "gain_witness": gain_witness,
            "projected_feature_error_upper_f60": ceil(max_projection_error * OUTWARD_SCALE),
            "ideal_normalized_model_error_upper_f60": ceil(max_rms_upper * OUTWARD_SCALE),
            "gain_gate": max_gain_upper <= GAIN_GATE, "projection_gate": max_projection_error <= PROJECTION_GATE,
            "ideal_normalization_model_gate": max_rms_upper <= RMS_GATE,
            "normalized_model_outcome_excludes_the_out_of_interval_P15": True,
            "ordinary_residual_variance_inside_existing_domain": all(interval[0] <= x[1] <= interval[1] for x in variances),
            "all_projective_variances_fit_one_public_scale": fits,
            "projective_variance_ratio_outward_f60": outward(spread),
            "minimum_projective_variance_witness": variance_witness(minimal),
            "maximum_projective_variance_witness": variance_witness(maximal),
            "depth_profile": levels(order)}


def main():
    qk, values, b166, b170, b171 = [read(p) for p in (QK_FIXTURE, VALUE_FIXTURE, B166, B170, B171)]
    assert qk["checkpoint_sha256"] == values["checkpoint_sha256"] == b170["checkpoint_sha256"]
    assert digest(VALUE_FIXTURE) == qk["b132_sha256"] == b170["b132_sha256"]
    assert digest(QK_FIXTURE) == b170["b154_sha256"] == b166["fixture_sha256"]
    qk_rows = qk["pairs"] + [qk["warmup"]]
    values_rows = values["pairs"] + [values["warmup"]]
    rms_rows = b170["pairs"] + [b170["warmup"]]
    assert len(qk_rows) == len(values_rows) == len(rms_rows) == 33 and values["value_frac"] == 13
    gaps = gap_data(qk_rows, b166["phase_profile"])
    epsilon, gamma, interval = Fraction(b170["epsilon"]), list(map(Fraction, b170["gamma"])), list(map(Fraction, b170["domain"]))
    assert epsilon > 0 and len(gamma) == 64 and interval == [Fraction(1, 32), Fraction(1, 4)]
    results = [evaluate(n, gaps, values_rows, rms_rows, epsilon, gamma, interval) for n in range(2, 9)]
    shared = [pair["shared_weighted"] for pair in b171["paired"]]
    key_bytes, = {row["key_bank_bytes"] for row in shared}
    report = {"schema": "mollu/batch-194/projective-pade-attention/v1",
              "source_sha256": {p: digest(p) for p in SOURCES},
              "checked_projection_gains": len(gaps), "checked_weighted_features": len(values_rows) * 64,
              "outward_fixed_point_power": 60,
              "B170_domain": list(map(str, interval)), "B170_epsilon_binary64_exact": str(epsilon),
              "B171_complete_paired_diagnostic": {"key_bank_serialized_bytes": key_bytes,
                                                  "process_cpu_median_ns": int(median(row["online_cpu_ns"] for row in shared))},
              "orders": results,
              "higher_order_followup": [evaluate(n, gaps, values_rows, rms_rows, epsilon, gamma, interval) for n in (9, 10)],
              "order_independent_two_row_witness": order_independent_conditioning(qk_rows, values_rows, rms_rows, epsilon, interval)}
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
