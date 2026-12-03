"""Exact B201 table placement, precision lattice and weighted-return price."""

import argparse
import hashlib
import json
import random
from fractions import Fraction

from experiments.periodic_state_screen import (
    B166, B168, B178, QK_FIXTURE, ROOT, ceil, digest, exp_bounds, floor, gap_data, nearest, read,
)
from experiments.shared_mask_cohort_screen import retained_positions
from experiments.smooth_affine_gain_screen import bound_data


B196 = "benchmarks/batch-196-shared-stochastic-mask.json"
B197 = "benchmarks/batch-197-shared-mask-cohort.json"
B199 = "benchmarks/batch-199-low-code-rotation-replay.json"
SPEC = "research/batches/201-weighted-return-spec.md"
RECEIPT = "benchmarks/batch-201-weighted-return.json"
N, CHUNKS = 16384, 32
CIRCLE = 2 * N
DYADIC = 1 << 60
GADGET_STEP = 1 << 46
DELTA = Fraction(63, 512)
ARC_ADDRESSES = (-781, -771, -65, -398, 226, -2230, -2923, -2132, -667, 1335, 5770, 837, 398, 65, 771, 827)


def guard():
    fixture, profile, native, archived = map(read, (QK_FIXTURE, B166, B178, B196))
    gaps = gap_data([*fixture["pairs"], fixture["warmup"]], profile["phase_profile"])
    _, upstream = bound_data(native["q_small"])
    rounding = archived["tail"]["absolute_error_cells"]
    assert Fraction(rounding, 512) == DELTA
    radius = upstream + DELTA
    support = [set() for _ in range(8)]
    for gap in gaps:
        x = Fraction(gap.word, 2**40)
        low, high = ceil((x - radius) * 512), floor((x + radius) * 512)
        support[gap.head].update(range(low, high + 1))
    assert len(gaps) == 264
    addresses = set.union(*support)
    archived_mode, = [p for p in archived["screen"]["profiles"] if p["full_turn_cells"] == CIRCLE]
    assert len(addresses) == archived_mode["occupied_coarse_cells_in_sufficient_guard"]
    assert len({a % N for a in addresses}) == len(addresses) and all(-N <= a < N for a in addresses)
    return support, Fraction(archived_mode["gain_gate_margin"]), radius


def ceil_div(x, d):
    return -(-x // d)


def taylor_intervals(maximum):
    # Outward integer powers of exp(1/512), then interval arithmetic for g, p, |g p|.
    scale = 1 << 64
    a, b = exp_bounds(Fraction(1, 512), 16)
    lower_factor, upper_factor = floor(a * scale), ceil(b * scale)
    below = above = scale
    bounds = []
    for _ in range(maximum + 1):
        low = ((below - scale) * DYADIC) // (2 * (below + scale))
        high = ceil_div((above - scale) * DYADIC, 2 * (above + scale))
        p_low = DYADIC // 4 - ceil_div(high * high, DYADIC)
        p_high = DYADIC // 4 - low * low // DYADIC
        bounds.append(((low, high), (p_low, p_high), (low * p_low // DYADIC, ceil_div(high * p_high, DYADIC))))
        below = below * lower_factor // scale
        above = ceil_div(above * upper_factor, scale)
    return bounds


def bitset(indices):
    return sum(1 << i for i in set(indices))


def rotated_bits(bits, d, width=N):
    return ((bits << d) | (bits >> (width - d))) & ((1 << width) - 1)


def least_bit(bits):
    return (bits & -bits).bit_length() - 1 if bits else None


def placements(d1s, d2s, differences, width):
    d1_bits, d2_bits, d_bits = bitset(d1s), bitset(d2s), bitset(differences)
    while d1_bits:
        d = least_bit(d1_bits)
        match = d2_bits & rotated_bits(d_bits, d, width)
        if match:
            return [0, d, least_bit(match)]
        d1_bits &= d1_bits - 1
    return None


def disjoint_screen(support):
    assert exp_bounds(Fraction(2), 5)[0] > 7
    per_head, all_safe = [], []
    for entries in support:
        occupied = bitset(p % N for p in entries)
        saturated = bitset(p % N for p in entries if abs(p) >= 1024)
        safe, conflicts = [], []
        for d in range(N):
            shifted = rotated_bits(occupied, d)
            if not (occupied & shifted):
                safe.append(d)
            if not (saturated & shifted):
                conflicts.append(d)
        same_chunk = [d for d in safe if d % CHUNKS == 0]
        per_head.append({"occupied": len(entries), "saturated_magnitude_cells": saturated.bit_count(),
                         "disjoint_offsets_mod_half": len(safe), "magnitude_conflict_free_offsets": len(conflicts),
                         "disjoint_triple": placements(safe, safe, safe, N),
                         "same_chunk_disjoint_triple": placements(same_chunk, same_chunk, safe, N)})
        all_safe.append(set(same_chunk))
    return per_head, all_safe


def signed_intervals(entries, bounds, function):
    canonical = {}
    bands = {}
    for a in entries:
        lo, hi = bounds[abs(a)][function]
        bucket = lo * 64 // DYADIC
        if hi * 64 < (bucket + 1) * DYADIC:
            bands.setdefault(bucket, []).append(a % N)
        sign = (-1 if a < 0 and function != 1 else 1) * (-1 if function == 2 else 1)
        sign *= -1 if a < 0 else 1  # Reduce the signed address to the canonical half-table.
        assert a % N not in canonical
        canonical[a % N] = (lo, hi) if sign == 1 else (-hi, -lo)
    return canonical, {i: bitset(j) for i, j in bands.items()}


def overlap_offsets(left, right, max_diff):
    cells_a, bands_a = left
    cells_b, bands_b = right
    categories = sum(bands_a.values())
    bad_bands = [(categories & ~(bands_a.get(j-1, 0) | bands_a.get(j, 0) | bands_a.get(j+1, 0)), table)
                 for j, table in bands_b.items()]
    assert max_diff < DYADIC // 64
    remaining = []
    for d in range(N):
        if any(bad & rotated_bits(table, d) for bad, table in bad_bands):
            continue
        for flip in (1, -1):
            for i, (lo_b, hi_b) in cells_b.items():
                wrap, dest = divmod(i + d, N)
                interval_a = cells_a.get(dest)
                if interval_a is None:
                    continue
                if flip * (-1 if wrap else 1) < 0:
                    lo_b, hi_b = -hi_b, -lo_b
                lo_a, hi_a = interval_a
                if lo_a - hi_b > max_diff or lo_b - hi_a > max_diff:
                    break
            else:
                remaining.append(d + (N if flip < 0 else 0))
    return remaining


def signed_overlap_screen(support, all_bounds, tolerance):
    result = []
    tolerances = [ceil(tolerance * DYADIC / DELTA**i) for i in range(3)]
    for h in (0, 2):
        functions = [signed_intervals(support[h], all_bounds, i) for i in range(3)]
        offsets = [overlap_offsets(functions[i], functions[j], tolerances[i] + tolerances[j])
                   for i, j in ((0, 1), (0, 2), (1, 2))]
        result.append({"head": h, "kept_relative_offsets_over_full_turn": [len(d) for d in offsets],
                       "remaining_triple": placements(*offsets, CIRCLE)})
    return result


def lattice_screen(support, all_bounds, tolerance):
    period = DYADIC >> 18
    segments = []
    for a in ARC_ADDRESSES:
        assert a in support[0]
        lo, hi = all_bounds[abs(a)][0]
        if a < 0:
            lo, hi = -hi, -lo
        assert lo // period == hi // period
        segments.append((lo % period, hi % period, a))
    segments.sort()
    assert all(a[1] < b[0] for a, b in zip(segments, segments[1:]))
    left = [s[0] for s in segments]
    right = [s[1] for s in segments[1:]] + [segments[0][1] + period]
    largest_gap = Fraction(max(b-a for a, b in zip(left, right, strict=True)), period)
    gap_required = 1 - 2 * tolerance * 2**18
    assert largest_gap < gap_required
    # A fixed zero public body and one selected word reach these aligned
    # coarse addresses in the ideal short-input model used by the LUT gate.
    for a in ARC_ADDRESSES:
        aligned_mask_word = (a * (2**64 // CIRCLE)) % 2**64
        assert aligned_mask_word // (2**64 // CIRCLE) == a % CIRCLE
    return {"separated_gain_margin": str(tolerance), "maximum_F18_circular_gap_upper": str(largest_gap),
            "minimum_gap_required": str(gap_required), "guarded_cells_in_residue_order": [a for _, _, a in segments],
            "fixed_public_coarse_body": 0, "largest_torus_scale_granted": 2**64, "raw_gadget_step": GADGET_STEP}


def two_gain_codes(lo, hi):
    gain_midpoint = Fraction(lo + hi, 2 * DYADIC)
    u = nearest(gain_midpoint * 2**17)
    remainder = gain_midpoint - Fraction(u, 2**17)
    v = nearest(remainder * 2**33)
    assert abs(u) <= 2**16 and abs(v) <= 2**15
    return u, v


def two_output_screen(support, safe, bounds):
    result = []
    for h, entries in enumerate(support):
        shared = safe[h] & safe[h ^ 1]
        shift = min(shared if shared else safe[h])
        table = [0] * N
        assigned = set()
        expected = {}
        max_error = 0
        for a in sorted(entries):
            lo, hi = bounds[abs(a)][0]
            if a < 0:
                lo, hi = -hi, -lo
            u, v = two_gain_codes(lo, hi)
            for angle, code in ((a, u), (a + shift, v)):
                wrap, index = divmod(angle, N)
                assert index not in assigned
                assigned.add(index)
                table[index] = (-1 if wrap % 2 else 1) * code * GADGET_STEP
            fused = u * (DYADIC >> 17) + v * (DYADIC >> 33)
            max_error = max(max_error, abs(fused - lo), abs(fused - hi))
            expected[a] = (u, v)
        for a, (u, v) in expected.items():
            recovered = []
            for angle in (a, a + shift):
                wrap, index = divmod(angle, N)
                recovered.append((-1 if wrap % 2 else 1) * table[index] // GADGET_STEP)
            assert recovered == [u, v]
        assert max_error < DYADIC >> 32
        result.append({"head": h, "fine_offset": shift, "fine_within_chunk": shift // CHUNKS,
                       "same_fine_offset_as_paired_head": bool(shared),
                       "signed_address_pairs": len(entries), "assigned_cells": len(assigned),
                       "upper_gain_error_dyadic_60": max_error,
                       "table_sha256": hashlib.sha256(json.dumps(table, separators=(",", ":")).encode()).hexdigest()})
    return result


def ring_monic(poly, shift):
    output = [0] * len(poly)
    for i, x in enumerate(poly):
        wrap, index = divmod(i + shift, len(poly))
        output[index] = (-1 if wrap % 2 else 1) * x
    return output


def ring_mult(a, b, q):
    out = [0] * len(a)
    for i, x in enumerate(a):
        for j, term in enumerate(ring_monic(b, i)):
            out[j] = (out[j] + x * term) % q
    return out


def toy_update_screen():
    q, grid, degree = 2**64, GADGET_STEP, 8
    rng = random.Random(201)
    secret = [rng.randrange(2) for _ in range(degree)]
    test_vector = [rng.randrange(q) for _ in range(degree)]
    start = ring_monic(test_vector, -3)
    acc = [start, [0] * degree]

    def phase(ct):
        return [(b - v) % q for b, v in zip(ct[0], ring_mult(ct[1], secret, q), strict=True)]

    updates = 0
    for block in range(4):
        digits = [[nearest(Fraction(x, grid)) for x in poly] for poly in acc]
        selected = rng.randrange(4)
        delta = [[0] * degree for _ in range(2)]
        for trial in range(3):
            bit = int(trial == selected)
            output = [[0] * degree for _ in range(2)]
            for j, plain in enumerate(([bit * grid] + [0] * (degree - 1), [-bit * grid * v for v in secret])):
                random_mask = [rng.randrange(q) for _ in range(degree)]
                body = [(x + m) % q for x, m in zip(ring_mult(random_mask, secret, q), plain, strict=True)]
                for i, component in enumerate((body, random_mask)):
                    values = ring_mult(component, digits[j], q)
                    output[i] = [(x + m) % q for x, m in zip(output[i], values, strict=True)]
            assert all(x % grid == 0 for x in phase(output))
            angle = 2 + 3 * trial - block
            for i, poly in enumerate(output):
                delta[i] = [(d + a - p) % q for d, a, p in zip(delta[i], ring_monic(poly, angle), poly, strict=True)]
            updates += 1
        for i, poly in enumerate(delta):
            acc[i] = [(x + d) % q for x, d in zip(acc[i], poly, strict=True)]
        assert [x % grid for x in phase(acc)] == [x % grid for x in start]
    step = ring_mult([1, -1] + [0] * (degree - 2), [1] * degree, q)
    assert step == [2] + [0] * (degree - 1)
    return {"toy_degree": degree, "toy_seed": 201, "synthetic_gadget_products": updates,
            "integer_phase_grid": grid, "step_identity": step[0]}


def prices():
    b197, b199, b168 = map(read, (B197, B199, B168))
    two, = [x for x in b197["conditional_three_mask_variants"] if x["lanes"] == 2]
    baseline = b197["budget"]
    raw, = {next(arm["q"][0] for arm in draw if arm["arm"] == "shared_weighted") for draw in b168["draws"]}
    work = two["work"]
    bank = two["ordinary_mask_seeded_body_bytes"]
    row = 2 * (1 << b168["log_n"]) * 8
    budget = baseline["maximum_CM_coarse_plus_return_bytes"]
    original_digit, = [x for x in b199["two_lane_model"] if x["digits"] == 1]
    assert GADGET_STEP == 2 * original_digit["positive_first_retained_word"]
    assert original_digit["base_log2"] == 18 and original_digit["declared_seeded_bytes"] == bank
    templates = []
    for mode, multiplier in (("one_overlay", 1), ("three_separate_rotations", 3), ("three_stride_four", 4)):
        templates.append({"mode": mode, "two_lane_seeded_bank_bytes": bank,
                          "extended_external_products": work["cm_extended_external_products"] * multiplier,
                          "polynomial_products": work["cm_polynomial_products"] * multiplier})
    pairs = []
    for group in retained_positions():
        assert len(group) % 8 == 0
        for i, pos in enumerate(group):
            if i & 2:
                continue
            assert group[i ^ 2] - pos == 3
            pairs.append((i % 8, (i ^ 2) % 8))
    extra = sum(pair == (0, 2) for pair in pairs)
    n = two["input_coordinates"] + 2
    mixed_products = (len(pairs) + extra) * CHUNKS * n
    mixed = {"mode": "pair_heads_0_and_2_for_extra_derivative", "coarse_pairs": len(pairs), "extra_pairs": extra,
             "key_template": [0, 3], "common_input_coordinates": n,
             "two_lane_seeded_bank_bytes": n * 2 * (3 + 2) * 512 * 8,
             "extended_external_products": mixed_products, "polynomial_products": mixed_products * (3 + 2)**2}
    templates.append(mixed)
    return {"B168_complete": baseline, "B168_output_level": b168["output_level"],
            "B168_output_scale": 2**b168["output_log_scale"], "B168_output_q0": raw,
            "ordinary_Q0_seeded_row_stress_bytes": row,
            "headroom_after_three_Q0_stress_rows_bytes": budget - bank - 3 * row,
            "headroom_after_nine_Q0_stress_rows_bytes": budget - bank - 9 * row,
            "two_digit_bank_before_return_excess_bytes": 2 * bank - budget,
            "one_digit_base_receipt_sha256": digest(B199), "arithmetic_controls": templates}


def replay():
    support, tolerance, radius = guard()
    bounds = taylor_intervals(max(abs(a) for head in support for a in head))
    geometry, safe = disjoint_screen(support)
    sources = (QK_FIXTURE, B166, B168, B178, B196, B197, B199, SPEC,
               "experiments/periodic_state_screen.py", "experiments/smooth_affine_gain_screen.py",
               "experiments/shared_mask_cohort_screen.py", "experiments/taylor_weighted_return_screen.py",
               "experiments/quantized/go.mod")
    return {"schema": "mollu/batch-201/weighted-return/v1", "guard_radius_gap_units": str(radius),
            "geometry": geometry, "compatible_overlap_control": signed_overlap_screen(support, bounds, tolerance),
            "one_scalar_lattice": lattice_screen(support, bounds, tolerance), "noiseless_update": toy_update_screen(),
            "two_output_gain_escape": two_output_screen(support, safe, bounds), "prices": prices(),
            "source_sha256": {p: digest(p) for p in sources}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    data = json.dumps(replay(), indent=2, sort_keys=True) + "\n"
    if args.verify:
        if data != (ROOT / RECEIPT).read_text():
            raise SystemExit(f"Exact replay differs from {RECEIPT}")
        print(f"Exact replay matches {RECEIPT}")
    else:
        print(data, end="")


if __name__ == "__main__":
    main()
