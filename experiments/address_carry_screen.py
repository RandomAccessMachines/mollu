"""Exact low-base quotient and carry interface for the guarded field chart."""

from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from random import Random

from experiments.periodic_state_screen import (
    B166,
    B178,
    PHASE_ERROR,
    QK_FIXTURE,
    ROOT,
    VALUE_FIXTURE,
    addresses,
    ceil,
    floor,
    free_cell_field_screen,
    gap_data,
    read,
)


PERIOD = 1 << 17
BLOCKS = 229
DEPTH_SCREEN = "benchmarks/batch-184-periodic-state-screen.json"
SOURCES = (B166, B178, QK_FIXTURE, VALUE_FIXTURE, DEPTH_SCREEN,
           "experiments/periodic_state_screen.py", "experiments/address_carry_screen.py")


def literal_address(r, q):
    return (2 * PERIOD * r + q) // (2 * q)


def carry_address(c, v, q):
    return c + int(2 * (PERIOD * v - c) > q)


def test_remainder_classes(q, d, limit, centered):
    dependent = []
    samples = 0
    for v in range(d):
        c_lo, c_hi = -((limit + v) // d), (limit - v) // d
        possible = [PERIOD * v - c_hi, PERIOD * v - c_lo]
        assert -q < 2 * possible[0] <= 2 * possible[1] < 3 * q
        # The affine comparison is monotone across every C in the interval.
        boundary = (2 * PERIOD * v - q) // 2
        if c_lo <= boundary < c_hi:
            dependent.append(v)
        for c in {c_lo, c_hi, boundary, boundary + 1}:
            if c_lo <= c <= c_hi:
                samples += 1
                r = d * c + v
                actual = literal_address(r, q)
                assert actual == carry_address(c, v, q)
                if centered:
                    half_toward_zero = (2 * abs(r) + d - 1) // (2 * d)
                    assert actual == (-half_toward_zero if r < 0 else half_toward_zero)
    assert dependent == list(range(dependent[0], dependent[-1] + 1))
    return {"remainder_classes_checked": d, "endpoint_and_boundary_cases_checked": samples,
            "comparison_depends_on_quotient_for": len(dependent),
            "dependent_remainder_range": [dependent[0], dependent[-1]]}


def split_public_terms(q, d, limit):
    rng = Random(187)
    witness = 2 * q + d // 2 - 1
    c, v = divmod(witness, d)
    wrong = (2 * witness + d) // (2 * d)
    right = literal_address(witness, q)
    assert abs(witness) < limit and v != d // 2 and wrong == right + 1

    centered = (q - 1) // 2
    outside = 0
    trials = 32
    for _ in range(trials):
        parts = [rng.randint(-centered, centered) for _ in range(3 * BLOCKS + 1)]
        chosen = [rng.randrange(4) for _ in range(BLOCKS)]
        active = [1] + [int(i == j) for j in chosen for i in range(3)]
        r = sum(a * s for a, s in zip(parts, active, strict=True))
        split = [divmod(a, d) for a in parts]
        a = sum(u * s for (u, _), s in zip(split, active, strict=True))
        b = sum(v * s for (_, v), s in zip(split, active, strict=True))
        small_c, small_v = divmod(b, d)
        assert abs(r) <= limit and (a + small_c, small_v) == divmod(r, d)
        assert literal_address(r, q) == carry_address(a + small_c, small_v, q)
        outside += int(abs(r) > centered)
    return {"rng_seed": 187, "trials": trials, "trials_exceeding_centered_phase": outside,
            "small_remainder_sum_worst_case": (BLOCKS + 1) * (d - 1),
            "no_correction_counterexample": {"unwrapped_r": witness, "quotient": c, "remainder": v,
                                              "plain_divisor_round": wrong, "exact_phase_address": right}}


def chart_interface(q, profile, qk, values, old):
    gaps = gap_data([*qk["pairs"], qk["warmup"]], profile)
    counts, unique, named = Counter(), set(), {}
    same, different = 0, []
    head_two = {(307, 479), (233, 109)}
    for gap in gaps:
        center = Fraction(gap.word, 1 << 46)
        lo = ceil(q * (center - PHASE_ERROR))
        hi = floor(q * (center + PHASE_ERROR))
        assert -(q - 1) // 2 <= lo <= hi <= (q - 1) // 2
        # The monotone scaled step is smaller than one, so every intermediate integer is attained.
        actual = list(range(literal_address(lo, q), literal_address(hi, q) + 1))
        before = list(addresses(gap, PERIOD // 2, "ideal_final_round", 0))
        counts[len(actual)] += 1
        unique.update((gap.head, a % (PERIOD // 2)) for a in actual)
        if actual == before:
            same += 1
        else:
            different.append({"tokens": gap.tokens, "head": gap.head, "old": before, "actual": actual})
        if gap.head == 2 and gap.tokens in head_two:
            nominal = literal_address(round(center * q), q)
            named[str(gap.tokens)] = {"nominal_address": nominal, "admitted_addresses": actual}
    assert len(gaps) == 264 and len(named) == 2
    assert sorted(r["nominal_address"] for r in named.values()) == [263, 265]
    assert not different, different
    budget = old["cost_screen"]["B168_complete_projection_budget"]["serialized_keys"]
    upstream = old["cost_screen"]["B178_protected_ingress_serialized_bytes"]
    field = free_cell_field_screen(gaps, qk, [*values["pairs"], values["warmup"]],
                                   PERIOD // 2, profile["t"], upstream, budget)
    assert field == old["free_cell_split_field_gain"]
    return {"matching_labeled_address_sets": same, "distinct_per_head_cells": len(unique),
            "set_size_distribution": dict(counts), "colliding_lower_width_head_two_cases": named,
            "guarded_chart_max_gain_error_f60": field["uniform_ideal_final_round_max_gain_error_enclosure_f60"],
            "guarded_chart_max_feature_error_exact": field["uniform_ideal_final_round_max_feature_error_exact"],
            "guarded_chart_features_checked": field["checked_features_including_warmup"]}


def run():
    phase, base, qk, values, old = map(read, (B178, B166, QK_FIXTURE, VALUE_FIXTURE, DEPTH_SCREEN))
    q = phase["q_small"]
    d, remainder = divmod(q, PERIOD)
    assert d == 15360 and remainder == 1 and d % 2 == 0
    assert old["first_nominally_admitted_half_width"] == PERIOD // 2
    assert old["protected_profile"]["transport_basis"] == [q, phase["aux_p"]]
    assert sha256((ROOT / QK_FIXTURE).read_bytes()).hexdigest() == phase["fixture_sha256"] == base["fixture_sha256"]
    assert sha256((ROOT / VALUE_FIXTURE).read_bytes()).hexdigest() == qk["b132_sha256"]
    limit = (q - 1) // 2 * (BLOCKS + 1)
    return {"schema": "mollu/batch-187/address-carry-screen/v1", "protected_phase_prime": q,
            "address_period": PERIOD, "public_divisor": d,
            "canonical_quotient_check": test_remainder_classes(q, d, (q - 1) // 2, centered=True),
            "unwrapped_quotient_check": test_remainder_classes(q, d, limit, centered=False),
            "split_mask_check": split_public_terms(q, d, limit),
            "actual_guarded_chart_interface": chart_interface(q, base["phase_profile"], qk, values, old),
            "source_sha256": {name: sha256((ROOT / name).read_bytes()).hexdigest() for name in SOURCES}}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
