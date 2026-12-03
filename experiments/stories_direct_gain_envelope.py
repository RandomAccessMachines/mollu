"""Exact finite endpoint envelopes for the B158 direct F10 gain table."""

import argparse
from decimal import Decimal, localcontext
from fractions import Fraction
from hashlib import sha256
import json
from math import inf, isfinite, nextafter
import os
from pathlib import Path
import platform
from struct import pack
import subprocess

from experiments.stories_bin_local_grid import THREADS
from experiments.stories_nibble_table_fold import prime64
from experiments.stories_projection_ingress import BENCH, FIELD, GATE, ROOT, digest, integer_dot, preparation


SCHEMA = "mollu/batch-158/direct-gain-envelope/v1"
SPEC = ROOT / "research/batches/158-gain-envelope.md"
RECEIPT = BENCH / "batch-158-direct-gain-envelope.json"
B154 = BENCH / "batch-154-projection-fixture.json"
B157 = BENCH / "batch-157-two-limb-gap-raw.json"
B156 = BENCH / "batch-156-centered-split-grid.json"
SOURCES = (
    Path(__file__).resolve(), B154, B156, B157, ROOT / "requirements.txt",
    ROOT / "experiments/stories_projection_ingress.py",
    ROOT / "experiments/stories_modular_attention.py",
    ROOT / "experiments/stories_bin_local_grid.py",
    ROOT / "experiments/stories_nibble_table_fold.py",
)
DISTURBANCES = (0, 1 << 29, 1 << 30)
INDEX_BITS, GAIN_BITS, OUTPUT_BITS, WORD_BITS = 10, 17, 30, 40
N, TOKENS, FEATURES, HEADS = 16_384, 512, 64, 8
SLAB, MEAN_FACTOR, DECIMAL_PREC = 8, 1 << 16, 80
TABLE_RADIUS = 19 << INDEX_BITS
WIDE_FIELD = 40_311_838_474_241
TRUSTED_PROFILES = {"input_fraction_bits": 20, "word_fraction_bits": WORD_BITS,
                    "index_fraction_bits": INDEX_BITS, "gain_fraction_bits": GAIN_BITS,
                    "output_fraction_bits": OUTPUT_BITS, "unary_fraction_bits": 13,
                    "gain_table_radius": TABLE_RADIUS, "decimal_precision": DECIMAL_PREC,
                    "feature_gate": str(GATE), "output_field": FIELD}


def bindings():
    freeze, *_ = SPEC.read_bytes().split(b"\n## Outcome\n", 1)
    return {"frozen_spec_sha256": sha256(freeze.rstrip() + b"\n").hexdigest(),
            "source_sha256": {str(path.relative_to(ROOT)): digest(path) for path in SOURCES}}


def gain_table():
    """Enclose each positive exp evaluation and round the exact rational endpoints."""
    half = 1 << (GAIN_BITS - 1)
    positive = [0]
    with localcontext() as ctx:
        ctx.prec = DECIMAL_PREC
        for i in range(1, TABLE_RADIUS + 1):
            exponent = Decimal(i) / Decimal(1 << INDEX_BITS)
            # Decimal.exp is correctly rounded at the working precision.
            exp_rounded = exponent.exp()
            lo, hi = (Fraction(x) for x in (exp_rounded.next_minus(), exp_rounded.next_plus()))
            a, b = (round(half * (x - 1) / (x + 1)) for x in (lo, hi))
            if a != b:
                raise ValueError(f"gain table rounding ambiguous at index {i}")
            positive.append(a)
    table = tuple(-x for x in positive[:0:-1]) + tuple(positive)
    if (len(table) != 2 * TABLE_RADIUS + 1 or any(a > b for a, b in zip(table, table[1:]))
            or any(a != -b for a, b in zip(table, reversed(table), strict=True))
            or table[-1] != half):
        raise ValueError("wrong dimension, order or sign in regenerated gain table")
    return table


def gain_at(table, index, bits=INDEX_BITS):
    return table[TABLE_RADIUS + (index << (INDEX_BITS - bits))]


def exact_endpoint_pair(word, u, v, error, table, bits=INDEX_BITS, clip=None):
    step = 1 << (WORD_BITS - bits)
    lo, hi = (round(Fraction(word + disturbance, step)) for disturbance in (-error, error))
    if clip is not None:
        lo, hi = (max(-clip, min(clip, index)) for index in (lo, hi))
    a, b = (gain_at(table, j, bits) for j in (lo, hi))
    p, q = sorted(((u - v) * a, (u - v) * b))
    return {"gap_f40": word, "u_f13": u, "v_f13": v, "indices": [lo, hi], "gains_f17": [a, b],
            "numerators": [(u + v) * MEAN_FACTOR + p, (u + v) * MEAN_FACTOR + q]}


def witness_at(table, inputs, target, location, delta, index_bits=INDEX_BITS, clip=None):
    if len(inputs) != HEADS:
        raise ValueError("incomplete extremum witness")
    heads = [exact_endpoint_pair(*args, delta, table, index_bits, clip) for args in inputs]
    lo, hi = (sum(h["numerators"][i] for h in heads) for i in range(2))
    error = max(abs(Fraction(x, 1 << OUTPUT_BITS) - Fraction(target)) for x in (lo, hi))
    return {"coordinate": list(location), "target_binary64": target.hex(), "exact_peak_error": str(error),
            "numerators": [lo, hi], "heads": heads}


def first_split_prime(minimum):
    step = 2 * N
    out = ((minimum + step - 2) // step) * step + 1
    while not prime64(out):
        out += step
    return out


def compatible_fold(table, lower, upper, size):
    occupied = {}
    for index in range(lower, upper + 1):
        quotient, residue = divmod(index, size)
        value = gain_at(table, index)
        normalized = -value if quotient % 2 else value
        if residue in occupied and occupied[residue][1] != normalized:
            previous, _ = occupied[residue]
            return {"indices": [previous, index], "gains": [gain_at(table, previous), value]}
        occupied[residue] = (index, normalized)
    return None


def capacity(table, bounds):
    lower, upper = bounds
    if not -TABLE_RADIUS <= lower <= 0 <= upper <= TABLE_RADIUS:
        raise ValueError("admitted index interval exceeds the fixed signed chart")
    fold, witness = 1, None
    while reason := compatible_fold(table, lower, upper, fold):
        witness = reason
        fold *= 2
    width = 1 + max((-lower - 1).bit_length(), upper.bit_length())
    ordinary = 1 << (upper - lower).bit_length()
    return {"index_bounds": [lower, upper], "logical_signed_bits": width,
            "ordinary_cells": ordinary, "negacyclic_cells": fold, "fold_residue_bits": fold.bit_length() - 1,
            "conditional_degree_at_stride_16": 16 * fold,
            "first_shorter_fold": fold // 2, "shorter_fold_collision": witness}


def profile(table, words, unary, projected, gates, delta, np, round_dyadic):
    lut = np.asarray(table, dtype=np.int64)
    low_indices = round_dyadic(words - delta, WORD_BITS - INDEX_BITS)
    high_indices = round_dyadic(words + delta, WORD_BITS - INDEX_BITS)
    geometry = capacity(table, (int(low_indices.min()), int(high_indices.max())))
    low_gains, high_gains = lut[low_indices + TABLE_RADIUS], lut[high_indices + TABLE_RADIUS]
    model_mean, word_mean = projected.sum(axis=0), unary.sum(axis=0)
    edge_above, edge_below = nextafter(float(GATE), inf), nextafter(float(GATE), -inf)
    extrema = {}
    fails, outputs, border = 0, 0, 0
    for start in range(0, TOKENS, SLAB):
        block = slice(start, start + SLAB)
        lower = (word_mean[block, None, :] + word_mean[None, :, :]) * MEAN_FACTOR
        upper = lower.copy()
        reference = 0.5 * (model_mean[block, None, :] + model_mean[None, :, :])
        for h in range(HEADS):
            difference = unary[h, block, None, :] - unary[h, None, :, :]
            first = low_gains[h, block, :, None] * difference
            second = high_gains[h, block, :, None] * difference
            lower += np.minimum(first, second)
            upper += np.maximum(first, second)
            reference += (gates[h, block, :, None] - 0.5) * (projected[h, block, None, :] - projected[h, None, :, :])
        abs_error = np.maximum(np.abs(np.ldexp(lower.astype(float), -OUTPUT_BITS) - reference),
                               np.abs(np.ldexp(upper.astype(float), -OUTPUT_BITS) - reference))
        if not np.isfinite(abs_error).all():
            raise ValueError("nonfinite public model or endpoint error")

        def absolute_at(pos):
            true = Fraction(float(reference[pos]))
            return max(abs(Fraction(int(a[pos]), 1 << OUTPUT_BITS) - true) for a in (lower, upper))

        def capture(label, pos, order):
            if label in extrema and order <= extrema[label][0]:
                return
            i, j, f = map(int, pos)
            i += start
            heads = [(int(words[h, i, j]), int(unary[h, i, f]), int(unary[h, j, f])) for h in range(HEADS)]
            claim = witness_at(table, heads, float(reference[pos]), (i, j, f), delta)
            if claim["numerators"] != [int(lower[pos]), int(upper[pos])]:
                raise ValueError("scalar endpoints disagree with vector envelope")
            extrema[label] = (order, claim)

        at_lo, at_hi = (np.unravel_index(arg, lower.shape) for arg in (lower.argmin(), upper.argmax()))
        capture("lower", at_lo, -int(lower[at_lo]))
        capture("upper", at_hi, int(upper[at_hi]))
        for pos in map(tuple, np.argwhere(abs_error == abs_error.max())):
            capture("peak", pos, absolute_at(pos))
        near = tuple(map(tuple, np.argwhere((edge_below <= abs_error) & (abs_error <= edge_above))))
        fails += int(np.count_nonzero(abs_error > edge_above)) + sum(absolute_at(pos) > GATE for pos in near)
        outputs += lower.size
        border += len(near)
    exact, peak = extrema["peak"]
    min_witness, max_witness = (extrema[k][1] for k in ("lower", "upper"))
    span = [min_witness["numerators"][0], max_witness["numerators"][1]]
    if outputs != TOKENS**2 * FEATURES or (fails == 0) != (exact <= GATE):
        raise ValueError("incomplete grid or inconsistent exact gate")
    required = 2 * max(map(abs, span)) + 1
    return {"absolute_disturbance_f40": delta, "absolute_disturbance_real": str(Fraction(delta, 1 << WORD_BITS)),
            "features_checked": outputs, "failing_features": fails, "borderline_exact_checks": border,
            "peak_witness": peak, "outward_max_abs_error": nextafter(float(exact), inf),
            "centered_output_range": span, "range_witnesses": [min_witness, max_witness],
            "required_centered_modulus": required, "first_split_output_prime_N16384": first_split_prime(required),
            "fits_b153_output_field": FIELD >= required, "index_capacity": geometry}


def known_inputs():
    source, campaign, finite = (json.loads(path.read_bytes()) for path in (B154, B157, B156))
    expected_t = {arm["t"] for draw in campaign["draws"] for arm in draw["arms"] if arm["arm"] == "exact_wide_f40"}
    intervals = {tuple(profile["exact_f40_range"]) for profile in finite["profiles"]}
    if (campaign["f20_sha256"] != digest(B154) or expected_t != {WIDE_FIELD} or len(intervals) != 1
            or finite["checkpoint_sha256"] != source["checkpoint_sha256"]):
        raise ValueError("B154, B156 and B157 integer fixtures are detached")
    return source, list(intervals.pop())


def phase_geometry(table, word_range, near_zero):
    # Two allowed disturbances reach zero and T/2 from actual finite gaps.
    maximal = word_range[1]
    zero_disturbance = -near_zero["word_f40"]
    adjustment = Fraction(WIDE_FIELD, 2) - maximal
    high_index = round(Fraction(WIDE_FIELD, 2 << (WORD_BITS - INDEX_BITS)))
    if (abs(zero_disturbance) > DISTURBANCES[1] or not 0 <= adjustment <= DISTURBANCES[1]
            or gain_at(table, high_index) == -gain_at(table, 0)):
        raise ValueError("the announced signed torus obstruction lacks a witness")
    normalized_t = first_split_prime((1 << 46) + 1)
    drift = Fraction(max(map(abs, word_range)), 1 << WORD_BITS) * abs(Fraction(1 << 46, normalized_t) - 1)
    saturated_at = next(i for i in range(TABLE_RADIUS + 1) if gain_at(table, i) == 1 << (GAIN_BITS - 1))
    clip = N // 2
    while gain_at(table, clip + 1) == gain_at(table, N - (clip + 1)):
        clip += 1
    return {"b157_t": WIDE_FIELD, "same_phase_signed_alias": {"addresses_f40": ["0", str(Fraction(WIDE_FIELD, 2))],
            "gain_indices": [0, high_index], "gains": [gain_at(table, 0), gain_at(table, high_index)],
            "exact_max_gap_word": maximal, "added_disturbance_f40": str(adjustment),
            "nominal_near_zero": near_zero, "disturbance_to_zero_f40": zero_disturbance,
            "unperturbed_exponent_under_f10_fold_size": round(Fraction(2 * 32768 * maximal, WIDE_FIELD))},
            "first_split_input_t_at_dyadic_span": normalized_t, "normalized_real_gap_drift_upper": str(drift),
            "normalized_real_gap_drift_upper_decimal": nextafter(float(drift), inf),
            "saturation_first_index": saturated_at,
            "exact_saturated_clip_capacity": capacity(table, (-saturated_at, saturated_at)),
            "largest_unchanged_f10_clip_for_16384_cells": clip,
            "largest_short_clip_capacity": capacity(table, (-clip, clip))}


def normalization_checks(table, words, unary, projected, gates, pairs, geometry):
    mid = projected.sum(axis=0)
    clip = geometry["largest_unchanged_f10_clip_for_16384_cells"]

    def signed_probe(i, j, f, bits, cap):
        target = 0.5 * (mid[i, f] + mid[j, f])
        for h in range(HEADS):
            target += (gates[h, i, j] - 0.5) * (projected[h, i, f] - projected[h, j, f])
        inputs = [(int(words[h, i, j]), int(unary[h, i, f]), int(unary[h, j, f])) for h in range(HEADS)]
        return witness_at(table, inputs, float(target), (i, j, f), DISTURBANCES[1], bits, cap)

    short = [signed_probe(i, j, f, INDEX_BITS, clip) for i, j in pairs for f in range(FEATURES)]
    worst = max(short, key=lambda row: Fraction(row["exact_peak_error"]))
    f9 = signed_probe(271, 300, 20, 9, None)
    return {"short_clip_disturbance_f40": DISTURBANCES[1], "clip_radius": clip, "clip_features": len(short),
            "token_pairs": [list(pair) for pair in pairs], "clip_peak": worst,
            "clip_failing_features": sum(Fraction(row["exact_peak_error"]) > GATE for row in short),
            "normalized_f9_point": f9, "normalized_f9_point_fails": Fraction(f9["exact_peak_error"]) > GATE}


def scan(checkpoint):
    from experiments.stories_modular_attention import round_dyadic

    source, word_range = known_inputs()
    np, operands, projected, gates, _, _ = preparation(checkpoint)
    prepared, words = integer_dot(np, operands, 20)
    if ([int(words.min()), int(words.max())] != word_range or words.shape != (HEADS, TOKENS, TOKENS)
            or projected.shape != (HEADS, TOKENS, FEATURES) or gates.shape != words.shape
            or digest(checkpoint) != source["checkpoint_sha256"]):
        raise ValueError("unpinned finite wide-gap domain")
    roster = (source["warmup"], *source["pairs"])
    for row in roster:
        i, j = row["tokens"]
        actual = (prepared[0][:, j, :].tolist(), prepared[1][:, i, :].tolist(), prepared[2][:, j, :].tolist(),
                  words[:, i, j].tolist())
        if actual != tuple(row[key] for key in ("query_f20", "previous_key_f20", "current_key_f20", "new_gap_f40")):
            raise ValueError("reconstructed projections differ from an actual B157 input fixture")
    rounded = np.rint(np.ldexp(projected, 13))
    unary_max = int(np.abs(rounded).max())
    if not np.isfinite(rounded).all() or not 0 < 8 * 2 * unary_max * (MEAN_FACTOR + (1 << (GAIN_BITS - 1))) < 1 << 53:
        raise ValueError("nonfinite or nonexact int64/binary64 endpoint input")
    unary = rounded.astype(np.int64)
    table = gain_table()
    closest = tuple(map(int, np.unravel_index(np.abs(words).argmin(), words.shape)))
    near_zero = {"head_and_tokens": list(closest), "word_f40": int(words[closest])}
    geom = phase_geometry(table, word_range, near_zero)
    extrema = [tuple(map(int, np.unravel_index(i, words.shape))) for i in (words.argmin(), words.argmax())]
    pairs = tuple(dict.fromkeys([tuple(row["tokens"]) for row in roster] + [pos[1:] for pos in extrema]))
    table_sha = sha256(pack(f"<{len(table)}i", *table)).hexdigest()
    return {"schema": SCHEMA, "profile": TRUSTED_PROFILES, **bindings(), "checkpoint_sha256": digest(checkpoint),
            "source_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
            "numpy": np.__version__, "python": platform.python_version(), "platform": platform.platform(),
            "threads": {var: os.environ[var] for var in THREADS}, "b157_verified_roster_count": len(roster),
            "wide_f40_range": word_range, "wide_f40_sha256_le_i64": sha256(words.astype("<i8").tobytes()).hexdigest(),
            "wide_f40_range_coordinates": extrema, "max_abs_unary_f13": unary_max, "table_sha256_le_i32": table_sha,
            "phase_geometry": geom, "normalization_checks": normalization_checks(table, words, unary, projected, gates, pairs, geom),
            "records": [profile(table, words, unary, projected, gates, delta, np, round_dyadic) for delta in DISTURBANCES]}


def check_witness(table, row, words, unary_max, delta, bits=INDEX_BITS, clip=None):
    i, j, f = row["coordinate"]
    target = float.fromhex(row["target_binary64"])
    if (not isfinite(target) or not 0 <= i < TOKENS or not 0 <= j < TOKENS or not 0 <= f < FEATURES
            or any(type(h[key]) is not int for h in row["heads"] for key in ("gap_f40", "u_f13", "v_f13"))):
        raise ValueError("malformed scalar gain witness")
    hs = [tuple(h[key] for key in ("gap_f40", "u_f13", "v_f13")) for h in row["heads"]]
    if any(not words[0] <= g <= words[1] or max(abs(u), abs(v)) > unary_max for g, u, v in hs):
        raise ValueError("scalar witness uses a gap or unary outside the archived domain")
    if witness_at(table, hs, target, row["coordinate"], delta, bits, clip) != row:
        raise ValueError("archived scalar endpoints do not equal independent exact replay")


def verify(path):
    data = json.loads(path.read_bytes())
    source, words = known_inputs()
    table = gain_table()
    table_hash = sha256(pack(f"<{len(table)}i", *table)).hexdigest()
    if (data["schema"] != SCHEMA or data["profile"] != TRUSTED_PROFILES or data["table_sha256_le_i32"] != table_hash
            or data["checkpoint_sha256"] != source["checkpoint_sha256"] or data["wide_f40_range"] != words
            or any(data[key] != value for key, value in bindings().items())
            or data["b157_verified_roster_count"] != TOKENS // 16 + 1 or data["numpy"] != "2.3.5"
            or data["threads"] != dict.fromkeys(THREADS, "1")):
        raise ValueError("archived table, input or profile bindings differ")
    near_zero = data["phase_geometry"]["same_phase_signed_alias"]["nominal_near_zero"]
    h, i, j = near_zero["head_and_tokens"]
    if (not 0 <= h < HEADS or not 0 <= i < TOKENS or not 0 <= j < TOKENS
            or type(near_zero["word_f40"]) is not int or not words[0] <= near_zero["word_f40"] <= words[1]):
        raise ValueError("invalid near-zero antipodal witness")
    geom = phase_geometry(table, words, near_zero)
    if data["phase_geometry"] != geom:
        raise ValueError("incorrect public fold or phase geometry")
    unary = data["max_abs_unary_f13"]
    for row, delta in zip(data["records"], DISTURBANCES, strict=True):
        for w in (row["peak_witness"], *row["range_witnesses"]):
            check_witness(table, w, words, unary, delta)
        c = [round(Fraction(w + sign * delta, 1 << (WORD_BITS - INDEX_BITS))) for w, sign in zip(words, (-1, 1), strict=True)]
        span = [row["range_witnesses"][i]["numerators"][i] for i in (0, 1)]
        required = 2 * max(map(abs, span)) + 1
        exact = Fraction(row["peak_witness"]["exact_peak_error"])
        fails = row["failing_features"]
        if (row["absolute_disturbance_f40"] != delta or row["absolute_disturbance_real"] != str(Fraction(delta, 1 << WORD_BITS))
                or row["features_checked"] != TOKENS**2 * FEATURES or type(fails) is not int
                or not 0 <= fails <= row["features_checked"] or (fails == 0) != (exact <= GATE)
                or row["outward_max_abs_error"] != nextafter(float(exact), inf) or row["centered_output_range"] != span
                or row["required_centered_modulus"] != required or row["first_split_output_prime_N16384"] != first_split_prime(required)
                or row["fits_b153_output_field"] is not (FIELD >= required) or row["index_capacity"] != capacity(table, c)):
            raise ValueError("incorrect archived envelope, output width or folded capacity")
    norm = data["normalization_checks"]
    check_witness(table, norm["clip_peak"], words, unary, DISTURBANCES[1], INDEX_BITS, norm["clip_radius"])
    check_witness(table, norm["normalized_f9_point"], words, unary, DISTURBANCES[1], 9)
    if (norm["clip_radius"] != geom["largest_unchanged_f10_clip_for_16384_cells"]
            or norm["clip_features"] != FEATURES * len(norm["token_pairs"])
            or norm["clip_peak"]["coordinate"][:2] not in norm["token_pairs"]
            or (norm["clip_failing_features"] == 0) != (Fraction(norm["clip_peak"]["exact_peak_error"]) <= GATE)
            or norm["normalized_f9_point"]["coordinate"] != [271, 300, 20]
            or norm["normalized_f9_point_fails"] is not (Fraction(norm["normalized_f9_point"]["exact_peak_error"]) > GATE)):
        raise ValueError("incorrect smaller-range control")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--checkpoint", type=Path, help="scan all three exact endpoint envelopes")
    mode.add_argument("--verify", type=Path, nargs="?", const=RECEIPT, help="replay the finite witnesses and folded geometry")
    args = parser.parse_args()
    if args.checkpoint is not None:
        print(json.dumps(scan(args.checkpoint), sort_keys=True, indent=2, allow_nan=False))
    else:
        verify(args.verify)
        print("B158 high-precision table, exact endpoint witnesses and signed fold replay verified")


if __name__ == "__main__":
    main()
