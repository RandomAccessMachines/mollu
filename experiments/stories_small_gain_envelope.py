"""B160 exact direct-gain phase grids and the frozen smaller clip."""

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

from experiments.stories_direct_gain_envelope import (
    BENCH, DECIMAL_PREC, FEATURES, FIELD, GAIN_BITS, GATE, HEADS, MEAN_FACTOR, OUTPUT_BITS,
    RECEIPT as B158, ROOT, SLAB, THREADS, TOKENS, WORD_BITS, digest, first_split_prime, gain_table,
    integer_dot, known_inputs, preparation, verify as verify_b158,
)


SCHEMA = "mollu/batch-160/small-gain-envelope/v1"
SPEC = ROOT / "research/batches/160-small-gain-envelope.md"
RECEIPT = BENCH / "batch-160-small-gain-envelope.json"
CLIP = 8202
DISTURBANCES = (0, 1 << 27, 1 << 29)
GRIDS = ((32, 16384, CLIP), *((period, degree, None) for period in (64, 32) for degree in (16384, 32768, 65536)))
SOURCES = (
    Path(__file__).resolve(), B158, ROOT / "experiments/stories_direct_gain_envelope.py",
    ROOT / "experiments/stories_projection_ingress.py", ROOT / "experiments/stories_modular_attention.py",
    ROOT / "requirements.txt",
)
FINE_BITS = 12
FROZEN_SCAN_SHA256 = "e4d7bb54550bd27a959ca16c7383376856cf646f4ec77b40a41315ecf2e4081e"
LARGE_CAP_COORDINATES = ((2, 293, 133), (0, 350, 421))


def bindings():
    freeze, *_ = SPEC.read_bytes().split(b"\n## Outcome\n", 1)
    return {"frozen_spec_sha256": sha256(freeze.rstrip() + b"\n").hexdigest(),
            "source_sha256": {str(path.relative_to(ROOT)): digest(path) for path in SOURCES}}


def tables():
    cached = gain_table()
    old_radius = len(cached) // 2
    fine_radius = 19 << FINE_BITS
    positive = [0]
    half = 1 << (GAIN_BITS - 1)
    with localcontext() as ctx:
        ctx.prec = DECIMAL_PREC
        for i in range(1, fine_radius + 1):
            if i % 4 == 0:
                positive.append(cached[old_radius + i // 4])
                continue
            approx = (Decimal(i) / Decimal(1 << FINE_BITS)).exp()
            lo, hi = (Fraction(x) for x in (approx.next_minus(), approx.next_plus()))
            left, right = (round(half * (v - 1) / (v + 1)) for v in (lo, hi))
            if left != right:
                raise ValueError(f"fine-grid gain rounding ambiguous at index {i}")
            positive.append(left)
    fine = tuple(-x for x in positive[:0:-1]) + tuple(positive)
    if any(a > b for a, b in zip(fine, fine[1:])) or fine[-1] != half:
        raise ValueError("wrong order in exact fine gain table")
    return {b: fine[::1 << (FINE_BITS - b)] for b in range(9, FINE_BITS + 1)}


def word_hash(values):
    return sha256(pack(f"<{len(values)}i", *values)).hexdigest()


def index_fraction(period, degree):
    return (2 * degree // period).bit_length() - 1


def index(word, bits, cap):
    rounded = round(Fraction(word, 1 << (WORD_BITS - bits)))
    return rounded if cap is None else max(-cap, min(cap, rounded))


def reachable(np, low, high):
    lower, upper = int(low.min()), int(high.max())
    size = upper - lower + 2
    enter = np.bincount((low - lower).ravel(), minlength=size)
    leave = np.bincount((high - lower + 1).ravel(), minlength=size)
    return lower, upper, tuple(int(i) + lower for i in np.flatnonzero(np.cumsum(enter - leave)))


def signed_alias(indices, degree, table):
    radius = len(table) // 2
    occupied = {}
    for i in indices:
        q, r = divmod(i, degree)
        value = table[radius + i]
        normalized = -value if q % 2 else value
        if r in occupied and occupied[r][0] != normalized:
            return occupied[r][1], i
        occupied[r] = (normalized, i)
    return None


def reach_witness(np, low, high, words, bits, cap, delta, target):
    where = tuple(map(int, np.unravel_index(((low <= target) & (target <= high)).argmax(), words.shape)))
    word = int(words[where])
    point = max(word - delta, min(word + delta, target * (1 << (WORD_BITS - bits))))
    if index(point, bits, cap) != target:
        raise ValueError("claimed folded alias is outside the actual reachable set")
    return {"head_and_tokens": list(where), "gap_f40": word, "disturbance_f40": point - word,
            "attained_index": target}


def feature_witness(inputs, numerical_target, location, table, bits, cap, delta):
    radius = len(table) // 2
    heads = []
    for word, u, v in inputs:
        first, last = (index(word + d, bits, cap) for d in (-delta, delta))
        a, b = table[radius + first], table[radius + last]
        lo, hi = sorted(((u - v) * a, (u - v) * b))
        base = (u + v) * MEAN_FACTOR
        heads.append({"gap_f40": word, "u_f13": u, "v_f13": v, "indices": [first, last],
                      "gains_q17": [a, b], "numerators": [base + lo, base + hi]})
    low, high = (sum(h["numerators"][i] for h in heads) for i in (0, 1))
    error = max(abs(Fraction(value, 1 << OUTPUT_BITS) - Fraction(numerical_target)) for value in (low, high))
    return {"coordinate": list(location), "target_binary64": numerical_target.hex(),
            "heads": heads, "numerators": [low, high], "exact_peak_error": str(error)}


def envelope(np, gains, words, unary, projected, gates, table, bits, cap, delta):
    left, right = gains
    mid, word_mid = projected.sum(axis=0), unary.sum(axis=0)
    failures = border = features = 0
    extrema = {}
    below_gate, above_gate = nextafter(float(GATE), -inf), nextafter(float(GATE), inf)
    for start in range(0, TOKENS, SLAB):
        slab = slice(start, start + SLAB)
        lower = (word_mid[slab, None, :] + word_mid[None, :, :]) * MEAN_FACTOR
        upper = lower.copy()
        target = 0.5 * (mid[slab, None, :] + mid[None, :, :])
        for h in range(HEADS):
            difference = unary[h, slab, None, :] - unary[h, None, :, :]
            a, b = left[h, slab, :, None] * difference, right[h, slab, :, None] * difference
            lower += np.minimum(a, b)
            upper += np.maximum(a, b)
            target += (gates[h, slab, :, None] - .5) * (projected[h, slab, None, :] - projected[h, None, :, :])
        distance = np.maximum(np.abs(np.ldexp(lower.astype(float), -OUTPUT_BITS) - target),
                              np.abs(np.ldexp(upper.astype(float), -OUTPUT_BITS) - target))
        if not np.isfinite(distance).all():
            raise ValueError("nonfinite target or realized bound")

        def absolute_at(pos):
            reference = Fraction(float(target[pos]))
            return max(abs(Fraction(int(out[pos]), 1 << OUTPUT_BITS) - reference) for out in (lower, upper))

        def capture(name, pos, order):
            if name in extrema and order <= extrema[name][0]:
                return
            i, j, f = map(int, pos)
            i += start
            inputs = [(int(words[h, i, j]), int(unary[h, i, f]), int(unary[h, j, f])) for h in range(HEADS)]
            claim = feature_witness(inputs, float(target[pos]), (i, j, f), table, bits, cap, delta)
            if claim["numerators"] != [int(lower[pos]), int(upper[pos])]:
                raise ValueError("independent scalar integer outputs disagree")
            extrema[name] = order, claim

        lo, hi = (np.unravel_index(k, lower.shape) for k in (lower.argmin(), upper.argmax()))
        capture("lower", lo, -int(lower[lo]))
        capture("upper", hi, int(upper[hi]))
        for pos in map(tuple, np.argwhere(distance == distance.max())):
            capture("peak", pos, absolute_at(pos))
        near = tuple(map(tuple, np.argwhere((below_gate <= distance) & (distance <= above_gate))))
        failures += int(np.count_nonzero(distance > above_gate)) + sum(absolute_at(pos) > GATE for pos in near)
        border += len(near)
        features += lower.size

    minimum, maximum = (extrema[name][1] for name in ("lower", "upper"))
    exact_error, peak = extrema["peak"]
    span = [minimum["numerators"][0], maximum["numerators"][1]]
    required = 2 * max(map(abs, span)) + 1
    if features != TOKENS**2 * FEATURES or (failures == 0) != (exact_error <= GATE):
        raise ValueError("incomplete full model gate")
    return {"accuracy_passes": failures == 0, "failing_features": failures, "features_checked": features,
            "borderline_exact_checks": border, "outward_max_abs_error": nextafter(float(exact_error), inf),
            "peak_witness": peak, "centered_output_range": span, "range_witnesses": [minimum, maximum],
            "required_centered_modulus": required, "smallest_output_split_N16384": first_split_prime(required),
            "fits_b153_output_field": FIELD >= required, "qualifies_finite_model": failures == 0 and FIELD >= required}


def grid_rows(np, words, unary, projected, gates, grids):
    from experiments.stories_modular_attention import round_dyadic

    for period, degree, cap in GRIDS:
        bits = index_fraction(period, degree)
        table = grids[bits]
        radius = len(table) // 2
        lut = np.asarray(table, dtype=np.int64)
        for delta in DISTURBANCES:
            low, high = (round_dyadic(words + d, WORD_BITS - bits) for d in (-delta, delta))
            if cap is not None:
                low, high = (np.clip(a, -cap, cap) for a in (low, high))
            lower, upper, indices = reachable(np, low, high)
            if not -radius <= lower <= upper <= radius:
                raise ValueError("candidate exceeds the signed table domain")
            row = {"logical_period": period, "degree": degree, "index_fraction_bits": bits, "clip_radius": cap,
                   "absolute_disturbance_f40": delta, "disturbance_real": str(Fraction(delta, 1 << WORD_BITS)),
                   "index_interval": [lower, upper], "reachable_indices": len(indices),
                   "signed_index_bits": 1 + max((-lower - 1).bit_length(), upper.bit_length())}
            collision = signed_alias(indices, degree, table)
            if collision is None:
                gains = tuple(lut[a + radius] for a in (low, high))
                row.update(phase_compatible=True, finite=envelope(np, gains, words, unary, projected, gates, table,
                                                                  bits, cap, delta))
            else:
                a, b = collision
                row.update(phase_compatible=False, alias={"indices": [a, b], "residue": a % degree,
                           "gains_q17": [table[radius + i] for i in (a, b)],
                           "inputs": [reach_witness(np, low, high, words, bits, cap, delta, i) for i in (a, b)]})
            yield row


def check_reference_control(rows, b158):
    old = {r["absolute_disturbance_f40"]: r for r in b158["records"]}
    for row in rows:
        delta = row["absolute_disturbance_f40"]
        if row["logical_period"] == 64 and row["degree"] == 32768 and delta in old:
            new = row["finite"]
            for label in ("outward_max_abs_error", "failing_features", "centered_output_range", "fits_b153_output_field"):
                if new[label] != old[delta][label]:
                    raise ValueError("new F10 replay differs from the B158 finite hold-out")


def small_cap_counterexamples(rows, table):
    """Reuse observed exact clip witnesses for all smaller integer caps at zero error."""
    witnesses = {}
    for row in rows:
        if row["clip_radius"] == CLIP:
            witness = row["finite"]["peak_witness"]
            witnesses[tuple(witness["coordinate"])] = witness
    scalar_terms = []
    for w in witnesses.values():
        target = Fraction(float.fromhex(w["target_binary64"]))
        terms = [(index(h["gap_f40"], 10, None), (h["u_f13"] + h["v_f13"]) * MEAN_FACTOR,
                  h["u_f13"] - h["v_f13"]) for h in w["heads"]]
        scalar_terms.append((target, terms))
    radius = len(table) // 2
    minima = None
    rejected = 0
    for cap in range(CLIP + 1):
        worst_error = max(
            abs(Fraction(sum(base + diff * table[radius + max(-cap, min(cap, i))] for i, base, diff in terms),
                         1 << OUTPUT_BITS) - target)
            for target, terms in scalar_terms
        )
        rejected += worst_error > GATE
        if minima is None or worst_error < minima[0]:
            minima = worst_error, cap
    return {"caps_inclusive": [0, CLIP], "disturbance_f40": 0, "feature_coordinates": [list(k) for k in witnesses],
            "rejected_caps": rejected, "minimax_error_on_witnesses": str(minima[0]), "first_minimizing_cap": minima[1]}


def larger_cap_inputs(prepared, words):
    query, previous, current = prepared
    return [{"head_and_tokens": [h, i, j], "gap_f40": int(words[h, i, j]), "query_f20": query[h, j].tolist(),
             "previous_key_f20": previous[h, i].tolist(), "current_key_f20": current[h, j].tolist()}
            for h, i, j in LARGE_CAP_COORDINATES]


def cap_family(rows, table, large_inputs):
    small = small_cap_counterexamples(rows, table)
    large_indices = []
    for row, coordinate in zip(large_inputs, LARGE_CAP_COORDINATES, strict=True):
        words = [row[k] for k in ("query_f20", "previous_key_f20", "current_key_f20")]
        if (row["head_and_tokens"] != list(coordinate) or any(len(v) != 8 or any(type(x) is not int for x in v) for v in words)
                or sum(q * (previous - current) for q, previous, current in zip(*words, strict=True)) != row["gap_f40"]):
            raise ValueError("larger-cap witness does not reproduce the original F20 projection dot")
        large_indices.append(index(row["gap_f40"], 10, None))
    first = max(map(abs, large_indices))
    if first != CLIP + 1 or signed_alias(large_indices, 16384, table) is None:
        raise ValueError("larger-cap pair does not certify all remaining integer caps")
    large = {"first_cap": first, "disturbance_f40": 0, "indices": large_indices,
             "gains_q17": [table[len(table) // 2 + i] for i in large_indices], "inputs": large_inputs}
    return {"source_sha256": digest(Path(__file__).resolve()), "small_caps": small, "larger_caps": large,
            "all_symmetric_integer_caps_rejected": small["rejected_caps"] == CLIP + 1}


def bound_inputs(checkpoint, b158):
    source, word_range = known_inputs()
    np, operands, projected, gates, _, _ = preparation(checkpoint)
    prepared, words = integer_dot(np, operands, 20)
    archive = sha256(words.astype("<i8").tobytes()).hexdigest()
    if (archive != b158["wide_f40_sha256_le_i64"] or digest(checkpoint) != source["checkpoint_sha256"]
            or [int(words.min()), int(words.max())] != word_range):
        raise ValueError("B160 input gap words differ from the established B158 corpus")
    return np, words, prepared, projected, gates, archive


def scan(checkpoint):
    verify_b158(B158)
    b158 = json.loads(B158.read_bytes())
    np, words, prepared, projected, gates, archive = bound_inputs(checkpoint, b158)
    rounded = np.rint(np.ldexp(projected, 13))
    if not np.isfinite(rounded).all() or int(np.abs(rounded).max()) != b158["max_abs_unary_f13"]:
        raise ValueError("B160 unary width differs from the established B158 corpus")
    grids = tables()
    hashes = {str(bits): word_hash(table) for bits, table in grids.items()}
    if hashes["10"] != b158["table_sha256_le_i32"] or CLIP != b158["phase_geometry"]["largest_unchanged_f10_clip_for_16384_cells"]:
        raise ValueError("wrong F10 table or preselected smaller clip")
    rows = list(grid_rows(np, words, rounded.astype(np.int64), projected, gates, grids))
    check_reference_control(rows, b158)
    family = cap_family(rows, grids[10], larger_cap_inputs(prepared, words))
    return {"schema": SCHEMA, **bindings(), "checkpoint_sha256": digest(checkpoint),
            "source_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
            "numpy": np.__version__, "python": platform.python_version(), "platform": platform.platform(),
            "threads": {k: os.environ[k] for k in THREADS}, "feature_gate": str(GATE), "output_field": FIELD,
            "f40_input_sha256_le_i64": archive, "gain_sha256_le_i32_by_resolution": hashes, "rows": rows,
            "supplemental_clip_family": family}


def verify_feature(witness, table, bits, cap, delta, b158):
    target = float.fromhex(witness["target_binary64"])
    i, j, f = witness["coordinate"]
    inputs = [tuple(h[k] for k in ("gap_f40", "u_f13", "v_f13")) for h in witness["heads"]]
    low, high = b158["wide_f40_range"]
    unary_max = b158["max_abs_unary_f13"]
    if (not isfinite(target) or not 0 <= i < TOKENS or not 0 <= j < TOKENS or not 0 <= f < FEATURES
            or len(inputs) != HEADS or any(any(type(x) is not int for x in (w, u, v)) or not low <= w <= high
                                           or max(abs(u), abs(v)) > unary_max for w, u, v in inputs)):
        raise ValueError("malformed finite envelope witness")
    result = feature_witness(inputs, target, witness["coordinate"], table, bits, cap, delta)
    if result != witness:
        raise ValueError("finite envelope witness does not replay")


def verify(path, require_family=True):
    verify_b158(B158)
    b158 = json.loads(B158.read_bytes())
    r = json.loads(path.read_bytes())
    grids = tables()
    expected_bindings = bindings()
    own_path = str(Path(__file__).resolve().relative_to(ROOT))
    if r["source_sha256"][own_path] == FROZEN_SCAN_SHA256:
        expected_bindings["source_sha256"][own_path] = FROZEN_SCAN_SHA256
    if (r["schema"] != SCHEMA or any(r[k] != v for k, v in expected_bindings.items())
            or r["checkpoint_sha256"] != b158["checkpoint_sha256"] or r["f40_input_sha256_le_i64"] != b158["wide_f40_sha256_le_i64"]
            or r["output_field"] != FIELD or r["feature_gate"] != str(GATE) or r["numpy"] != "2.3.5"
            or r["threads"] != dict.fromkeys(THREADS, "1")
            or r["gain_sha256_le_i32_by_resolution"] != {str(bits): word_hash(table) for bits, table in grids.items()}):
        raise ValueError("stale B160 input, source, or table binding")
    expected = [(r, n, c, d) for r, n, c in GRIDS for d in DISTURBANCES]
    for row, (period, degree, cap, delta) in zip(r["rows"], expected, strict=True):
        bits = index_fraction(period, degree)
        table = grids[bits]
        old_lo, old_hi = b158["wide_f40_range"]
        bounds = [index(old_lo - delta, bits, cap), index(old_hi + delta, bits, cap)]
        if ((row["logical_period"], row["degree"], row["clip_radius"], row["absolute_disturbance_f40"]) !=
                (period, degree, cap, delta) or row["index_fraction_bits"] != bits
                or row["disturbance_real"] != str(Fraction(delta, 1 << WORD_BITS)) or row["index_interval"] != bounds
                or not 1 <= row["reachable_indices"] <= bounds[1] - bounds[0] + 1
                or row["signed_index_bits"] != 1 + max((-bounds[0] - 1).bit_length(), bounds[1].bit_length())):
            raise ValueError("incorrect checked grid or disturbance")
        if row["phase_compatible"]:
            if signed_alias(range(bounds[0], bounds[1] + 1), degree, table) is not None:
                raise ValueError("claimed compatible grid fails at an admitted interval coordinate")
            finite = row["finite"]
            for w in (finite["peak_witness"], *finite["range_witnesses"]):
                verify_feature(w, table, bits, cap, delta, b158)
            low, high = (finite["range_witnesses"][i]["numerators"][i] for i in (0, 1))
            required = 2 * max(abs(low), abs(high)) + 1
            peak = Fraction(finite["peak_witness"]["exact_peak_error"])
            fails = finite["failing_features"]
            if (finite["outward_max_abs_error"] != nextafter(float(peak), inf)
                    or finite["features_checked"] != TOKENS**2 * FEATURES or not 0 <= fails <= finite["features_checked"]
                    or (fails == 0) != (peak <= GATE) or finite["accuracy_passes"] is not (fails == 0)
                    or finite["centered_output_range"] != [low, high] or finite["required_centered_modulus"] != required
                    or finite["smallest_output_split_N16384"] != first_split_prime(required)
                    or finite["fits_b153_output_field"] is not (required <= FIELD)
                    or finite["qualifies_finite_model"] is not (fails == 0 and required <= FIELD)):
                raise ValueError("invalid centered output or accepted gate")
        else:
            alias = row["alias"]
            a, b = alias["indices"]
            if (a == b or a % degree != b % degree or alias["residue"] != a % degree
                    or signed_alias((a, b), degree, table) is None
                    or alias["gains_q17"] != [table[len(table) // 2 + i] for i in (a, b)] or "finite" in row):
                raise ValueError("missing signed incompatibility in a rejected grid")
            for witness, i in zip(alias["inputs"], (a, b), strict=True):
                word, d = witness["gap_f40"], witness["disturbance_f40"]
                h, x, y = witness["head_and_tokens"]
                if (not 0 <= h < HEADS or not 0 <= x < TOKENS or not 0 <= y < TOKENS
                        or not old_lo <= word <= old_hi or abs(d) > delta
                        or witness["attained_index"] != i or index(word + d, bits, cap) != i):
                    raise ValueError("signed alias lacks actual bounded integer input witnesses")
    check_reference_control(r["rows"], b158)
    if require_family or "supplemental_clip_family" in r:
        proof = r["supplemental_clip_family"]
        if proof != cap_family(r["rows"], grids[10], proof["larger_caps"]["inputs"]):
            raise ValueError("incorrect supplemental symmetric cap family record")


def add_cap_family(path, checkpoint):
    """Append the exact witness-only supplement without rerunning the full envelope."""
    verify(path, require_family=False)
    b158 = json.loads(B158.read_bytes())
    _, words, prepared, _, _, _ = bound_inputs(checkpoint, b158)
    data = json.loads(path.read_bytes())
    data["supplemental_clip_family"] = cap_family(data["rows"], gain_table(), larger_cap_inputs(prepared, words))
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--checkpoint", type=Path, help="scan the fixed profiles on the full finite model")
    mode.add_argument("--verify", type=Path, nargs="?", const=RECEIPT, help="replay exact held-out and phase witnesses")
    parser.add_argument("--extend", type=Path, help="with --checkpoint, attach only the cap family proof to an earlier scan")
    args = parser.parse_args()
    if args.extend is not None and args.checkpoint is None:
        parser.error("--extend needs --checkpoint")
    if args.checkpoint is not None:
        data = scan(args.checkpoint) if args.extend is None else add_cap_family(args.extend, args.checkpoint)
        print(json.dumps(data, sort_keys=True, indent=2, allow_nan=False))
    else:
        verify(args.verify)
        print("B160 exact signed phase conflicts, full-grid witnesses and held-out control verified")


if __name__ == "__main__":
    main()
