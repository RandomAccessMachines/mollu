"""Exact quotient preflight and guarded no-comparator chart for B188."""

from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json

from experiments.address_carry_screen import BLOCKS, PERIOD, carry_address, literal_address
from experiments.periodic_state_screen import (
    B166,
    B178,
    FIELD_SCALE,
    GAIN_GATE,
    PHASE_ERROR,
    QK_FIXTURE,
    ROOT,
    TORUS_SCALE,
    VALUE_FIXTURE,
    VALUE_GATE,
    ceil,
    center,
    field_readout,
    floor,
    free_cells,
    gap_data,
    interpolate,
    read,
    root_of_unity,
)


B184 = "benchmarks/batch-184-periodic-state-screen.json"
B187 = "benchmarks/batch-187-address-carry-screen.json"
SOURCES = (B166, B178, QK_FIXTURE, VALUE_FIXTURE, B184, B187,
           "experiments/periodic_state_screen.py", "experiments/address_carry_screen.py",
           "experiments/protected_quotient_screen.py")
LOW_RADIX = 1024
DIVISOR = 15 * LOW_RADIX


def folded_parts(word):
    high, low = divmod(word, LOW_RADIX)
    upper, tail = divmod(high, 256)
    middle, lower = divmod(tail, 16)
    digit_sum = upper + middle + lower
    fold = int(digit_sum >= 15) + int(digit_sum >= 30)
    return 17 * upper + middle + fold, LOW_RADIX * (digit_sum - 15 * fold) + low


def check_divisor():
    bound = (BLOCKS + 1) * (DIVISOR - 1)
    max_high, max_low = divmod(bound + DIVISOR // 2, LOW_RADIX)
    max_digit_sum = 0
    tests = 0
    for high in range(max_high + 1):
        upper = high // 256
        middle = high // 16 % 16
        lower = high % 16
        max_digit_sum = max(max_digit_sum, upper + middle + lower)
        # The quotient is constant and the remainder advances by one
        # throughout the low suffix of each high word.
        for low in (0, max_low if high == max_high else LOW_RADIX - 1):
            word = LOW_RADIX * high + low
            assert folded_parts(word) == divmod(word, DIVISOR)
            tests += 1
    assert max_digit_sum < 45
    return {"max_unshifted_dividend": bound, "max_half_shifted_high_word": max_high,
            "max_high_word_nibble_sum": max_digit_sum, "low_suffix_endpoint_checks": tests}


def make_polynomials(codes, t, z):
    polys = []
    for head in codes:
        d = len(head) if len(head) % 2 else len(head) - 1
        points = [pow(z, 2 * a, t) for a in head]
        values = [v * pow(z, d * a, t) % t for a, v in head.items()]
        assert d % 2 == 1 and len(points) == len(set(points))
        polys.append((d, interpolate(points, values, t)))
    return polys


def residue_bounds(q, gap):
    turns = Fraction(gap.word, 1 << 46)
    return ceil(q * (turns - PHASE_ERROR)), floor(q * (turns + PHASE_ERROR))


def chart_ranges(q, gaps):
    limit = (BLOCKS + 1) * ((q - 1) // 2)
    exact_ranges, relaxed_ranges, new = [], [], []
    checked_residues, primary_plateau = 0, {}
    for gap in gaps:
        first, last = residue_bounds(q, gap)
        assert -(q - 1) // 2 <= first <= last <= (q - 1) // 2
        # Extremal lifts are feasible. As r increments, both r+k
        # endpoints advance by at most one. The lifted image is an interval.
        lowest_lift = -((limit + first) // q)
        highest_lift = (limit - last) // q
        lower = (first + lowest_lift + DIVISOR // 2) // DIVISOR
        upper = (last + highest_lift + DIVISOR // 2) // DIVISOR
        exact, relaxed = Counter(), set()
        for residue in range(first, last + 1):
            c, v = divmod(residue, DIVISOR)
            addr = literal_address(residue, q)
            assert addr == carry_address(c, v, q) == c + int(v > DIVISOR // 2 + c // PERIOD)
            exact[addr] += 1
            lift_lo, lift_hi = -((limit + residue) // q), (limit - residue) // q
            relaxed.update(range(
                (residue + lift_lo + DIVISOR // 2) // DIVISOR,
                (residue + lift_hi + DIVISOR // 2) // DIVISOR + 1,
            ))
            checked_residues += 1
        assert relaxed == set(range(lower, upper + 1))
        assert exact.keys() <= relaxed
        exact_ranges.append(sorted(exact))
        relaxed_ranges.append(sorted(relaxed))
        if exact.keys() != relaxed:
            added = []
            for address in sorted(relaxed - exact.keys()):
                residue, lift = (first, lowest_lift) if address == lower else (last, highest_lift)
                phase = residue + lift * q
                a, b = divmod(phase, DIVISOR)
                assert abs(phase) <= limit and literal_address(phase, q) % PERIOD in {
                    old_address % PERIOD for old_address in exact
                }
                assert (a + folded_parts(b + DIVISOR // 2)[0]) % PERIOD == address % PERIOD
                added.append({"address": address, "centered_phase": residue, "lift": lift, "unwrapped_phase": phase})
            new.append(dict(gap.id(), exact=sorted(exact), added=added))
        if len(exact) == 2 and max(exact.values()) > primary_plateau.get("count", 0):
            # Fix the public body at first. Seven blocks spanning base 4
            # realize all first..last with a constant quotient sum A.
            assert last - first < 4**7 and abs(first) < (q - 1) // 2
            address = max(exact, key=exact.get)
            primary_plateau = dict(gap.id(), residues=[first, last], address=address,
                                   count=exact[address], required_depth=(exact[address] - 1).bit_length())
    return exact_ranges, relaxed_ranges, new, primary_plateau, checked_residues


def chart_bands(gaps, relaxed_ranges):
    bands = [{} for _ in range(8)]
    for gap, row in zip(gaps, relaxed_ranges, strict=True):
        lo, hi = gap.code_interval()
        for address in row:
            antipode, cell = divmod(address % PERIOD, PERIOD // 2)
            left, right = (-hi, -lo) if antipode else (lo, hi)
            prev_left, prev_right = bands[gap.head].get(cell, (left, right))
            bands[gap.head][cell] = max(prev_left, left), min(prev_right, right)
    return bands


def fit_chart(bands, t, z):
    step = TORUS_SCALE // FIELD_SCALE
    codes = []
    for head in bands:
        selected = {}
        for cell, (lo, hi) in sorted(head.items()):
            low, high = -(-lo // step), hi // step
            assert low <= high, (cell, lo, hi)
            selected[cell] = (low + high) // 2
        codes.append(selected)
    return make_polynomials(codes, t, z), [len(head) for head in codes]


def check_release(gaps, values, exact, relaxed, t, old, polys, z):
    code_bands, failed_old = [], []
    gain_error = Fraction(0)
    for gap, before, after in zip(gaps, exact, relaxed, strict=True):
        for address in set(after) - set(before):
            old_code = field_readout(old[gap.head], pow(z, address, t), t)
            estimate = Fraction(old_code, FIELD_SCALE)
            error_lower = max(gap.targets[0] - estimate, estimate - gap.targets[1], 0)
            if error_lower > GAIN_GATE:
                failed_old.append(dict(gap.id(), address=address, old_f30=old_code,
                                       error_lower_f60=floor((1 << 60) * error_lower)))
        codes = [field_readout(polys[gap.head], pow(z, a, t), t) for a in after]
        code_bands.append((min(codes), max(codes)))
        gain_error = max(gain_error, *(abs(Fraction(u, FIELD_SCALE) - y) for u in codes for y in gap.targets))
    assert gain_error <= GAIN_GATE
    feature_error = max_numerator = Fraction(0)
    features = 0
    for index, row in enumerate(values):
        for j, target in enumerate(row["real_target"]):
            lo = hi = 0
            for h, (c_lo, c_hi) in enumerate(code_bands[8 * index:8 * index + 8]):
                u, v = row["u"][h][j], row["v"][h][j]
                a, b = sorted((u + v) * (FIELD_SCALE // 2) + (u - v) * c for c in (c_lo, c_hi))
                lo += a
                hi += b
            assert lo == center(lo, t) and hi == center(hi, t)
            max_numerator = max(max_numerator, abs(lo), abs(hi))
            feature_error = max(feature_error, *(abs(Fraction(c, 1 << 43) - Fraction(target)) for c in (lo, hi)))
            features += 1
    assert feature_error <= VALUE_GATE
    return {"old_chart_failures": failed_old, "max_gain_error_enclosure_f60": ceil((1 << 60) * gain_error),
            "max_feature_error_exact": str(feature_error), "max_abs_f43_numerator": int(max_numerator),
            "features_checked": features}


def coarsening_control(q, gaps, rows, t, z, exact, old):
    limit = (BLOCKS + 1) * ((q - 1) // 2)
    results = []
    for grid in (2, 4, 8, 16, 32):
        # Round each public term to this lattice, independently of the secret.
        # The accumulated error is at most 115 grid units expressed in q residues.
        envelope = (BLOCKS + 1) * (grid // 2)
        ranges = []
        for gap in gaps:
            first, last = residue_bounds(q, gap)
            low = first - (limit + first) // q - envelope
            high = last + (limit - last) // q + envelope
            low, high = -(-low // grid) * grid, (high // grid) * grid
            assert low <= high
            ranges.append(range((low + DIVISOR // 2) // DIVISOR, (high + DIVISOR // 2) // DIVISOR + 1))
        bands = chart_bands(gaps, ranges)
        conflicts = [{"head": h, "cell": a, "disjoint_gap_f62": lo - hi}
                     for h, head in enumerate(bands) for a, (lo, hi) in head.items() if hi < lo]
        result = {"public_rounding_grid": grid, "sufficient_head_cells": sum(map(len, bands)),
                  "shifted_dividend_bound": (BLOCKS + 1) * (DIVISOR // grid - 1) + DIVISOR // (2 * grid),
                  "reduced_divisor": DIVISOR // grid, "conflicts": conflicts}
        if not conflicts:
            polys, _ = fit_chart(bands, t, z)
            evidence = check_release(gaps, rows, exact, ranges, t, old, polys, z)
            evidence.pop("old_chart_failures")
            max_exponent = max(abs(2 * j - d) for d, cs in polys for j, c in enumerate(cs) if c)
            result.update(evidence, max_abs_exponent=max_exponent,
                          readout_depth=(max_exponent - 1).bit_length())
        results.append(result)
    return results


def fixed_mask_screen(q, t, z):
    assert DIVISOR - 1 < 4**7 <= (q - 1) // 2
    limit = 4**7 - 1 + (BLOCKS - 7) * (DIVISOR - 1)
    translates = limit - DIVISOR + 1
    assert limit < min(t, (q - 1) // 2)
    # First seven blocks cover every base-4 word. Each additional
    # choice shifts that interval by d-1, so no gap opens.
    # Since C < M, the exact address jumps at remainder d/2+1.
    assert limit // DIVISOR < PERIOD
    for remainder in (0, DIVISOR // 2, DIVISOR // 2 + 1, DIVISOR - 1):
        assert pow(z, literal_address(remainder + DIVISOR, q), t) == (
            z * pow(z, literal_address(remainder, q), t) % t
        )
    depth = (translates - 1).bit_length()
    return {"fixed_body": 0, "base4_blocks": 7, "width_d_minus_one_blocks": BLOCKS - 7,
            "reachable_interval": [0, limit], "A": 0, "distinct_shift_witnesses": translates,
            "scalar_character_min_depth": depth}


def missing_remainder_witness(q, gaps):
    body, selected = 4_049_223, [15_359, 1_053]
    # Two choices alter separate one-of-three blocks. Both have zero
    # per-term quotient, so the exposed A and the public mask are the same.
    assert all(a // DIVISOR == 0 for a in selected)
    phases = [body, body + sum(selected)]
    pair = [(307, 479), (233, 109)]
    bands = []
    for tokens, residue in zip(pair, phases, strict=True):
        gap = next(g for g in gaps if g.tokens == tokens and g.head == 2)
        assert abs(Fraction(residue, q) - Fraction(gap.word, 1 << 46)) <= PHASE_ERROR
        bands.append(gap.code_interval())
    separation = max(bands[0][0] - bands[1][1], bands[1][0] - bands[0][1])
    assert separation > 0
    addresses = [(r + DIVISOR // 2) // DIVISOR for r in phases]
    assert addresses == [264, 265]
    return {"fixed_body": body, "nonzero_mask_terms_separate_blocks": selected, "same_A": body // DIVISOR,
            "phases": phases, "relaxed_addresses": addresses, "head": 2, "token_pairs": pair,
            "separation_f62": separation}


def storage_model(base, depth):
    upstream = base["cost_screen"]["B178_protected_ingress_serialized_bytes"]
    budget = base["cost_screen"]["B168_complete_projection_budget"]["serialized_keys"]
    profiles = []
    # One terminal product may consume no rescale. Place the first
    # relinearization after one rescale and before subsequent products.
    level = depth - 2
    for old in base["free_cell_split_field_gain"]["structural_profiles"]:
        n = old["degree"]
        modulus_floor = 46 + depth * n.bit_length()
        relin = 2 * n * 8 * (level + 1) * (level + 2)
        ref = old["Category_128_ordinary_reference_log2"]
        assert relin + upstream > budget or modulus_floor >= ref
        profiles.append({"ring_degree": n, "minimum_modeled_first_relin_level": level,
                         "first_relin_coeff_bytes": relin, "ingress_plus_relin_bytes": upstream + relin,
                         "strict_log2_qp_floor": modulus_floor, "ordinary_table_log2": ref})
    return {"serialized_incumbent_keys": budget, "protected_ingress_serialized": upstream, "profiles": profiles}


def run():
    phase, base, qk, values, b184, b187 = map(read, (B178, B166, QK_FIXTURE, VALUE_FIXTURE, B184, B187))
    q, t = phase["q_small"], base["phase_profile"]["t"]
    assert q == b187["protected_phase_prime"] == PERIOD * DIVISOR + 1
    z = root_of_unity(t, PERIOD // 2)
    gaps = gap_data([*qk["pairs"], qk["warmup"]], base["phase_profile"])
    rows = [*values["pairs"], values["warmup"]]
    assert [g.tokens for g in gaps[::8]] == [tuple(row["tokens"]) for row in rows]
    exact, relaxed, new, plateau, tested = chart_ranges(q, gaps)
    anchor = {tuple(gap.tokens): region for gap, region in zip(gaps, exact, strict=True)
              if gap.head == 2 and gap.tokens in {(307, 479), (233, 109)}}
    assert anchor == {(307, 479): [263, 264], (233, 109): [265]}
    old = make_polynomials(free_cells(gaps, PERIOD // 2), t, z)
    old_hash = sha256(json.dumps(old, separators=(",", ":")).encode()).hexdigest()
    assert old_hash == b184["free_cell_split_field_gain"]["per_head_chart_coefficient_sha256"]
    polys, counts = fit_chart(chart_bands(gaps, relaxed), t, z)
    exponents = [max(abs(2 * j - d) for j, c in enumerate(coeffs) if c) for d, coeffs in polys]
    release = check_release(gaps, rows, exact, relaxed, t, old, polys, z)
    witness = fixed_mask_screen(q, t, z)
    return {"schema": "mollu/batch-188/protected-quotient/v1", "protected_phase_prime": q, "field": t,
            "divisor": check_divisor(), "checked_centered_residues": tested, "lanes": len(gaps),
            "single_lane_plateau": plateau, "fixed_mask_raw_character": witness,
            "dropping_remainder_sum_counterexample": missing_remainder_witness(q, gaps),
            "exploratory_component_rounding": coarsening_control(q, gaps, rows, t, z, exact, old),
            "no_comparator": {"extra_addresses": new, "head_cells": counts, "max_abs_exponents": exponents,
                              "readout_depth": (max(exponents) - 1).bit_length(),
                              "old_polynomial_sha256": old_hash,
                              "polynomial_sha256": sha256(json.dumps(polys, separators=(",", ":")).encode()).hexdigest(),
                              **release},
            "relaxed_character_storage_model": storage_model(b184, witness["scalar_character_min_depth"]),
            "source_sha256": {name: sha256((ROOT / name).read_bytes()).hexdigest() for name in SOURCES}}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
