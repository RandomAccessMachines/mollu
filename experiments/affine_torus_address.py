"""Public affine preparation for one packed high-bit address extraction."""

from fractions import Fraction
from hashlib import sha256
import json
from random import Random

from experiments.periodic_state_screen import (
    B166, B178, B178_REPLAY, QK_FIXTURE, ROOT, VALUE_FIXTURE, ceil, center, field_readout,
    gap_data, interpolate, nearest, read, root_of_unity,
)
from experiments.protected_quotient_screen import (
    B184, BLOCKS, DIVISOR, PERIOD, chart_bands, check_release, fit_chart, residue_bounds,
)


GRID = 16
D = DIVISOR // GRID
MAX_REMAINDER = (BLOCKS + 1) * (D - 1)
MAX_SYMMETRIC = (BLOCKS + 1) * (D // 2)
EXACT = (26, 69_905, 14_720)
SOURCES = (B166, B178, B178_REPLAY, B184, QK_FIXTURE, VALUE_FIXTURE, "benchmarks/batch-188-protected-quotient.json",
           "experiments/periodic_state_screen.py", "experiments/protected_quotient_screen.py",
           "experiments/affine_torus_address.py")


def envelope(q, gap):
    limit = (BLOCKS + 1) * ((q - 1) // 2)
    error = (BLOCKS + 1) * (GRID // 2)
    lo, hi = residue_bounds(q, gap)
    return ceil(Fraction(lo - (limit + lo) // q - error, GRID)), (hi + (limit - hi) // q + error) // GRID


def addresses(bounds, minimum, maximum, shift, multiplier, bias):
    scale = 1 << shift
    drift = multiplier * D - scale
    ranges = []
    for start, stop in bounds:
        lo = hi = None
        for value in range(start, stop + 1):
            q, r = divmod(value, D)
            c_lo, c_hi = -((r - minimum) // D), (maximum - r) // D
            assert c_lo <= c_hi
            base = multiplier * (r + D // 2) + bias
            a, b = sorted((base + drift * c) // scale + q for c in (c_lo, c_hi))
            lo = a if lo is None else min(a, lo)
            hi = b if hi is None else max(b, hi)
        ranges.append(range(lo, hi + 1))
    return ranges


def screen(gaps, values, bounds, t, z, minimum, maximum):
    exact_ranges = [range((lo + D // 2) // D, (hi + D // 2) // D + 1) for lo, hi in bounds]
    old, old_counts = fit_chart(chart_bands(gaps, exact_ranges), t, z)
    assert sum(old_counts) == 461
    assert addresses(bounds, minimum, maximum, *EXACT) == exact_ranges
    roster = []
    for k in range(11, 26):
        scale = 1 << k
        for m in sorted({scale // D, -(-scale // D)} - {0}):
            bias = ceil(Fraction((scale - m * D) * (minimum + maximum + D), 2 * D) - Fraction(1, 2))
            ranges = addresses(bounds, minimum, maximum, k, m, bias)
            bands = chart_bands(gaps, ranges)
            record = {"shift": k, "multiplier": m, "bias": bias, "torus_bits": k + 17,
                      "head_cells": sum(map(len, bands))}
            roster.append(record)
            step = (1 << 62) // (1 << 30)
            conflict = next(({"head": h, "cell": a, "gap_f62": max(0, lo - hi)}
                             for h, head in enumerate(bands) for a, (lo, hi) in head.items()
                             if -(-lo // step) > hi // step), None)
            if conflict:
                record.update(decision="infeasible_gain_band", witness=conflict)
                continue
            polys, _ = fit_chart(bands, t, z)
            exponent = max(abs(2 * j - offset) for offset, cs in polys for j, a in enumerate(cs) if a)
            depth = (exponent - 1).bit_length()
            record.update(max_abs_exponent=exponent, readout_depth=depth)
            if depth > 6:
                record.update(decision="readout_depth")
                continue
            try:
                result = check_release(gaps, values, exact_ranges, ranges, t, old, polys, z)
            except AssertionError:
                record.update(decision="weighted_release_or_centered_capacity")
                continue
            result.pop("old_chart_failures")
            record.update(result, decision="clear_pass")
            direct = direct_readout(gaps, ranges, polys, t, z)
            return {"remainder_sum": [minimum, maximum], "exact_torus_bits": EXACT[0] + 17,
                    "selection": record, "direct_scalar_readout": direct, "examined": roster}
    return {"remainder_sum": [minimum, maximum], "exact_torus_bits": EXACT[0] + 17,
            "selection": None, "examined": roster}


def direct_readout(gaps, ranges, polys, t, z):
    tables = [{} for _ in range(8)]
    for gap, region in zip(gaps, ranges, strict=True):
        for cell in region:
            address = cell % PERIOD
            tables[gap.head][address] = field_readout(polys[gap.head], pow(z, cell, t), t)
    coefficients = []
    for table in tables:
        addresses = sorted(table)
        poly = interpolate(addresses, [table[address] for address in addresses], t)
        for address, expected in table.items():
            result = 0
            for coefficient in reversed(poly):
                result = (result * address + coefficient) % t
            assert center(result, t) == expected
        coefficients.append(poly)
    degrees = [max(i for i, c in enumerate(poly) if c) for poly in coefficients]
    return {"per_head_points": list(map(len, tables)), "per_head_degrees": degrees,
            "equivalent_codes": sum(map(len, tables)), "depth": (max(degrees) - 1).bit_length(),
            "coefficients_sha256": sha256(json.dumps(coefficients, separators=(",", ":")).encode()).hexdigest()}


def split(word, symmetric):
    reduced = nearest(Fraction(word, GRID))
    c = nearest(Fraction(reduced, D)) if symmetric else reduced // D
    return c, reduced - D * c


def lift_term(word, shift, multiplier, symmetric):
    c, v = split(word, symmetric)
    return (c << shift) + multiplier * v


def check_maps(q, symmetric_selection):
    lower = -MAX_SYMMETRIC
    shift, m, b = EXACT
    assert all((m * (v + D // 2) + b) >> shift == (v + D // 2) // D
               for v in range(lower, MAX_REMAINDER + 1))
    a = GRID
    euclidean_error = lift_term(a, shift, m, False) + lift_term(-a, shift, m, False)
    assert euclidean_error == m * D - (1 << shift) == -64

    selected = [EXACT]
    if symmetric_selection is not None:
        selected.append(tuple(symmetric_selection[key] for key in ("shift", "multiplier", "bias")))
    count, wrap_terms, changed_addresses = 0, 0, 0
    rng = Random(190)
    for shift, m, b in selected:
        modulus = PERIOD << shift
        for _ in range(32):
            active = [3 * j + s for j in range(BLOCKS) if (s := rng.randrange(4)) < 3]
            n, coeff = 1024, rng.randrange(1024)
            mask = [rng.randrange(-(q - 1) // 2, (q + 1) // 2) for _ in range(n)]
            body = rng.randrange(-(q - 1) // 2, (q + 1) // 2)
            prepared = [lift_term(x, shift, m, True) for x in mask]
            positive = [i for i in active if i <= coeff]
            negative = [i for i in active if i > coeff]
            lifted = lift_term(body, shift, m, True) + m * (D // 2) + b
            lifted += sum(prepared[coeff-i] for i in positive)
            lifted -= sum(prepared[n+coeff-i] for i in negative)
            terms = [body, *(mask[coeff-i] for i in positive), *(-mask[n+coeff-i] for i in negative)]
            pieces = [split(x, True) for x in terms]
            c, v = (sum(column) for column in zip(*pieces, strict=True))
            decoded = (lifted % modulus) >> shift
            assert decoded == (c + ((m * (v + D // 2) + b) >> shift)) % PERIOD
            exact = (c + (v + D // 2) // D) % PERIOD
            if (shift, m, b) == EXACT:
                assert decoded == exact
            changed_addresses += int(decoded != exact)
            count += 1
            wrap_terms += len(negative)
    return {"seed": 190, "packed_coefficient_cases": count, "negated_terms": wrap_terms,
            "euclidean_term_oddness_witness": {"input_q_units": a, "sum_signed_encoding": euclidean_error},
            "sampled_approximate_address_changes": changed_addresses}


def packed_witnesses(q, gaps, selected):
    shift, m, b = (selected[k] for k in ("shift", "multiplier", "bias"))
    body = 4_049_216
    # Use the same three selected bits and body in both cases.
    # Only the raw ciphertext masks differ before component rounding.
    masks = [[0, 0, 0], [7680, 7680, 1072]]
    pairs = [(307, 479), (233, 109)]
    residue = [body + sum(terms) for terms in masks]
    bands = []
    for tokens, phase in zip(pairs, residue, strict=True):
        gap = next(g for g in gaps if g.head == 2 and g.tokens == tokens)
        low, high = residue_bounds(q, gap)
        assert low <= phase <= high
        bands.append(gap.code_interval())
    assert bands[0][1] < bands[1][0] or bands[1][1] < bands[0][0]
    collisions = []
    for k, multiplier, bias in (EXACT, (shift, m, b)):
        p = 1 << k
        body_word = lift_term(body, k, multiplier, True) + multiplier * (D // 2) + bias
        encoded = [[lift_term(x, k, multiplier, True) for x in mask] for mask in masks]
        precise = [((body_word + sum(mask)) % (PERIOD * p)) // p for mask in encoded]
        rounded_body = nearest(Fraction(body_word, p)) % PERIOD
        rounded_masks = [[nearest(Fraction(a, p)) % PERIOD for a in row] for row in encoded]
        assert precise == [264, 265] and rounded_body == 264 and rounded_masks == [masks[0], masks[0]]
        collisions.append({"shift": k, "true_high_addresses": precise, "raw_torus_masks": encoded,
                           "switched_body": rounded_body, "switched_masks": rounded_masks})

    gap = next(g for g in gaps if g.head == 0 and g.tokens == (423, 111))
    body, wrapped = 28_277_760, [-3840, -3840]
    phase = body - sum(wrapped)
    assert residue_bounds(q, gap)[0] <= phase <= residue_bounds(q, gap)[1]
    word = lift_term(body, shift, m, True) + m * (D // 2) + b
    word -= sum(lift_term(x, shift, m, True) for x in wrapped)
    new, exact = (word >> shift) % PERIOD, ((phase // GRID + D // 2) // D) % PERIOD
    assert new == 1841 and exact == 1842
    return {"ordinary_component_rounding_collision": {"head": 2, "tokens": pairs, "phases": residue,
                                                       "both_encodings": collisions},
            "signed_approximation_changes_address": {"head": 0, "tokens": gap.tokens, "phase": phase,
                                                      "word": word, "high17": new, "exact_grid16": exact}}


def smaller_shift_counterexamples(q, gaps):
    pairs = [(235, 119), (17, 53)]
    phases = [next(g for g in gaps if g.head == 0 and g.tokens == tokens) for tokens in pairs]
    assert phases[0].code_interval()[1] < phases[1].code_interval()[0]
    controls = []
    for m, b, right_body, right_terms in (
        (136, 256, 1_858_568, [(116, 7656), (1, 7655), (111, 7648), (1, 6448)]),
        (137, -224, 5_345_288, [(227, -7640), (1, -1321), (1, 8)]),
    ):
        cases = []
        for gap, (body, terms) in zip(phases, [(3_594_240, [(1, -6224)]), (right_body, right_terms)], strict=True):
            assert sum(n for n, _ in terms) <= BLOCKS
            residue = body + sum(n * x for n, x in terms)
            low, high = residue_bounds(q, gap)
            assert low <= residue <= high
            word = lift_term(body, 17, m, True) + m * (D // 2) + b
            word += sum(n * lift_term(x, 17, m, True) for n, x in terms)
            high_bits = (word >> 17) % PERIOD
            exact = (nearest(Fraction(body, GRID)) + sum(n * nearest(Fraction(x, GRID)) for n, x in terms) + D // 2) // D
            cases.append({"token_pair": gap.tokens, "body": body, "count_and_term": terms, "phase": residue,
                          "high_bits": high_bits, "exact_grid16": exact})
        assert [c["high_bits"] for c in cases] == [234, 234]
        assert [c["exact_grid16"] for c in cases] == [234, 235]
        controls.append({"shift": 17, "multiplier": m, "bias": b, "colliding_public_cases": cases})
    return controls


def run():
    phase, profile, qk, values, b178 = map(read, (B178, B166, QK_FIXTURE, VALUE_FIXTURE, B178_REPLAY))
    q, t = phase["q_small"], profile["phase_profile"]["t"]
    assert q == PERIOD * DIVISOR + 1
    gaps = gap_data([*qk["pairs"], qk["warmup"]], profile["phase_profile"])
    rows = [*values["pairs"], values["warmup"]]
    bounds = [envelope(q, gap) for gap in gaps]
    z = root_of_unity(t, PERIOD // 2)
    euclidean = screen(gaps, rows, bounds, t, z, 0, MAX_REMAINDER)
    centered = screen(gaps, rows, bounds, t, z, -MAX_SYMMETRIC, MAX_SYMMETRIC)
    implementation = check_maps(q, centered["selection"])
    witnesses = packed_witnesses(q, gaps, centered["selection"])
    online = b178["serial_256_diagnostic_pbs_only_model_ns"] * 17
    depth = (BLOCKS - 1).bit_length()
    relinearization_level = depth + centered["direct_scalar_readout"]["depth"]
    relin_bytes = 2 * 16_384 * 8 * (relinearization_level + 1) * (relinearization_level + 2)
    ingress = read(B184)["cost_screen"]["B178_protected_ingress_serialized_bytes"]
    return {"schema": "mollu/batch-190/affine-torus-address/v1", "q": q, "coarsening_grid": GRID,
            "reduced_divisor": D, "euclidean_after_extraction": euclidean, "symmetric_before_extraction": centered,
            "coefficient_model": implementation, "witnesses": witnesses,
            "shift17_counterexamples": smaller_shift_counterexamples(q, gaps),
            "unfinished_online_model": {"stock_sign_queries_per_packet": 256 * 17,
                "diagnostic_serial_substitution_cpu_ns": int(online),
                "ordinary_raw_secret_bit_extractor_parity_variables": BLOCKS,
                "ordinary_raw_secret_bit_extractor_min_depth": depth,
                "native_first_relin_after_rescale_at_degree_16384": relinearization_level,
                "ordinary_relin_coeff_bytes_plus_B178_ingress": relin_bytes + ingress,
                "B168_complete_projection": b178["b168_complete_weighted_projection"]},
            "source_sha256": {name: sha256((ROOT / name).read_bytes()).hexdigest() for name in SOURCES}}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
