"""Replay the public projections and finite integer ingress for B154 and B155."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import platform

from experiments.capture_stories_ffn import CHECKPOINT_HASH, CONFIG, pinned
from experiments.stories_terminal_packed_attention import B089, ROOT, verify_fixture


BENCH = ROOT / "benchmarks"
B132 = BENCH / "batch-132-terminal-packed-attention-fixture.json"
B152 = BENCH / "batch-152-round-free-f30-grid.json"
SOURCE = Path(__file__).resolve()
FIELDS = (12, 13, 14, 15, 20)
FIELD = 3065085953
GATE = Fraction(1, 2000)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def preparation(checkpoint):
    import numpy as np

    from experiments.stories_first_layer_fit import energy, layer_zero
    from experiments.stories_modular_attention import model_inputs
    from experiments.stories_two_token_rank import model

    env = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")
    if any(os.environ.get(key) != "1" for key in env) or np.__version__ != "2.3.5":
        raise ValueError("expected one numerical worker and pinned NumPy")
    raw = pinned(checkpoint.read_bytes(), CHECKPOINT_HASH, "Stories260K checkpoint")
    width, _, layers, heads, kv_heads, vocab, _ = CONFIG
    term = width // heads
    kv = term * kv_heads
    words = np.frombuffer(raw, "<f4", offset=28).astype(np.float64)
    start = vocab * width + layers * width
    wq = words[start:start + width * width].reshape(width, width)
    start += layers * width * width
    wk = words[start:start + kv * width].reshape(kv, width)
    embedding, gamma, _, _ = layer_zero(raw)
    normalized = embedding * gamma / np.sqrt(energy(embedding))[:, None]
    query = (normalized @ wq.T).reshape(vocab, heads, term).transpose(1, 0, 2)
    previous = (normalized @ wk.T).reshape(vocab, kv_heads, term)
    previous = previous.repeat(heads // kv_heads, axis=1).transpose(1, 0, 2)
    phase = 1 / 10000 ** (np.arange(0, term, 2) / term)

    def rotate(x):
        out = np.empty_like(x)
        out[..., ::2] = np.cos(phase) * x[..., ::2] - np.sin(phase) * x[..., 1::2]
        out[..., 1::2] = np.sin(phase) * x[..., ::2] + np.cos(phase) * x[..., 1::2]
        return out

    query = rotate(query) / np.sqrt(term)
    current = rotate(previous)
    old_gap = model(raw)[-1]
    actual = previous @ query.swapaxes(1, 2) - (current * query).sum(axis=2)[:, None, :]
    if not np.isfinite(actual).all() or np.max(np.abs(actual - old_gap)) > 5e-13:
        raise ValueError("bad model orientation for the separate projections")
    projection, gates, old_words = model_inputs(checkpoint)
    return np, (query, previous, current), projection, gates, old_words, old_gap


def integer_dot(np, triples, bits):
    operands = []
    for projection in triples:
        words = np.rint(np.ldexp(projection, bits))
        if not np.isfinite(words).all() or np.max(np.abs(words)) >= 1 << 31:
            raise ValueError("unsupported integer word")
        operands.append(words.astype(np.int64))
    query, previous, current = operands
    q, k0, k1 = (int(np.abs(m).max()) for m in operands)
    if 8 * q * (k0 + k1) >= 1 << 63:
        raise OverflowError("signed dot can overflow")
    result = previous @ query.swapaxes(1, 2) - (current * query).sum(axis=2)[:, None, :]
    return operands, result


def fixture(checkpoint):
    np, triples, _, _, _, _ = preparation(checkpoint)
    archive, _ = verify_fixture(B132)
    (query, previous, current), words = integer_dot(np, triples, 20)

    def record(ids):
        i, j = ids
        return {"tokens": [i, j], "query_f20": query[:, j, :].tolist(),
                "previous_key_f20": previous[:, i, :].tolist(),
                "current_key_f20": current[:, j, :].tolist(),
                "new_gap_f40": words[:, i, j].tolist()}

    order = json.loads(B132.read_bytes())
    return {"schema": "mollu/batch-154/projection-fixture/v1", "checkpoint_sha256": digest(checkpoint),
            "b089_sha256": digest(B089), "b132_sha256": digest(B132), "source_sha256": digest(SOURCE),
            "numpy": np.__version__, "python": platform.python_version(), "radii": archive["selected_ckks"]["radii"],
            "warmup": record(tuple(order["warmup"]["tokens"])),
            "pairs": [record(tuple(pair["tokens"])) for pair in order["pairs"]]}


def integer_gain(word, table):
    beta = word // (1 << 37)
    if not -256 <= beta < 256:
        raise ValueError("word outside the F30 bin chart")
    a0, a1 = table[256 + beta]
    return a0 + a1 * (round(Fraction(word, 1 << 31)) - 64 * beta - 32)


def exact_sticky_witness(table):
    a, b = 1 << 30, (1 << 30) + (1 << 14)
    high_a, high_b = ((w + (1 << 45)) >> 30 for w in (a, b))
    gain_a, gain_b = (integer_gain(w, table) for w in (a, b))
    separation = Fraction(3 * 8192 * abs(gain_a - gain_b), 1 << 30)
    if high_a != high_b or not separation > 2 * GATE:
        raise ValueError("sticky omission no longer violates the synthetic contract")
    return {"gap_words": [str(a), str(b)], "same_f26_lattice": [a >> 14, b >> 14], "shared_upper_word": high_a,
            "affine_gains": [gain_a, gain_b], "head_count": 3, "difference_word_each": 8192,
            "output_separation": str(separation), "twice_gate": str(2 * GATE)}


def plateau(bits, lo, hi, field, table):
    if not lo <= 0 <= hi or hi - lo >= field:
        raise ValueError("cannot inject the entire tested interval into the field")
    bin_width = 1 << (2 * bits - 3)
    end = hi // bin_width
    first = next((beta for beta in range(end + 1) if all(row == (65536, 0) for row in table[256 + beta:257 + end])), None)
    if first is None:
        raise ValueError("no positive constant suffix in the admitted chart")
    lower = max(lo, first * bin_width)
    roots = hi - lower + 1
    at_zero = integer_gain(0, table)
    if not 1 <= roots < field or (at_zero - 65536) % field == 0:
        raise ValueError("invalid plateau degree witness")
    return {"first_bin": first, "unscaled_first_root": lower, "unscaled_last_root": hi,
            "field": field, "gain_on_roots": 65536, "gain_at_zero": at_zero,
            "roots_and_minimum_degree": roots, "minimum_product_depth": (roots - 1).bit_length()}


def finite_scan(checkpoint):
    from experiments.stories_modular_attention import round_dyadic
    from experiments.stories_bin_local_grid import modulus_for
    from experiments.stories_nibble_table_fold import prime64
    from experiments.stories_round_free_f30_grid import affine_table

    np, triples, projected, gates, original, true = preparation(checkpoint)
    if not prime64(FIELD) or FIELD % (2 * 16384) != 1:
        raise ValueError("invalid realized F30 field")
    table = affine_table(replay=True)
    table_np = np.asarray(table, dtype=np.int64)
    unary = np.rint(np.ldexp(projected, 13)).astype(np.int64)
    max_gain = max(abs(a0) + 32 * abs(a1) for a0, a1 in table)
    if 8 * 2 * int(np.abs(unary).max()) * ((1 << 16) + max_gain) >= 1 << 53:
        raise OverflowError("unary accumulator would lose exactness")
    tests = []
    for bits in FIELDS:
        _, raw = integer_dot(np, triples, bits)
        words = raw << (40 - 2 * bits)
        if not np.array_equal(words >> (40 - 2 * bits), raw):
            raise OverflowError("widened dyadic word would overflow")
        beta = words >> 37
        if int(beta.min()) < -256 or int(beta.max()) >= 256:
            raise ValueError("selected quantization exceeds the F30 table")
        rounded = round_dyadic(words, 31)
        local = rounded - (64 * beta + 32)
        if int(np.abs(local).max()) > 32:
            raise ValueError("local coordinate outside half-bin")
        coeffs = table_np[beta + 256]
        gain = coeffs[..., 0] + local * coeffs[..., 1]
        sticky = int(np.count_nonzero(words % (1 << 30)))
        width = 2 * bits - 10
        half = (raw >> width) & 1
        lower = raw % (1 << width)
        quotient = raw >> (width + 1)
        if sticky != int(np.count_nonzero(lower)) or not np.array_equal(rounded, quotient + (half & ((lower != 0) | ((quotient & 1) != 0)))):
            raise ValueError("coarse lattice disagrees with the shorter exact sticky rule")
        result = {"operand_fraction_bits": bits, "gap_fraction_bits": 2 * bits,
                  "unscaled_gap_range": [int(raw.min()), int(raw.max())],
                  "max_abs_clear_gap_shift": float(np.max(np.abs(np.ldexp(raw.astype(np.float64), -2 * bits) - true))),
                  "different_nominal_bins_vs_b089": int(np.count_nonzero(beta != original >> 37)),
                  "different_rounded_words_vs_b089": int(np.count_nonzero(rounded != round_dyadic(original, 31))),
                  "sticky_width": width, "nonzero_sticky_segments": sticky, "features": 0, "failures": 0}
        result["fits_centered_field"] = 2 * max(map(abs, result["unscaled_gap_range"])) < FIELD
        peak_error = Fraction(-1)
        low_gate = math.nextafter(float(GATE), -math.inf)
        high_gate = math.nextafter(float(GATE), math.inf)
        mid = projected.sum(axis=0)
        for start in range(0, 512, 8):
            slab = slice(start, start + 8)
            a = gain[:, slab, :, None]
            u, v = unary[:, slab, None, :], unary[:, None, :, :]
            out = (((1 << 16) + a) * u + ((1 << 16) - a) * v).sum(axis=0, dtype=np.int64)
            target = (mid[slab, None, :] + mid[None, :, :]) * 0.5
            for h in range(8):
                target += (gates[h, slab, :, None] - 0.5) * (projected[h, slab, None, :] - projected[h, None, :, :])
            error = np.abs(np.ldexp(out.astype(np.float64), -30) - target)
            if not np.isfinite(error).all():
                raise ValueError("nonfinite model or error")

            def exact_at(pos):
                return abs(Fraction(int(out[pos]), 1 << 30) - Fraction(float(target[pos])))

            index = np.unravel_index(error.argmax(), error.shape)
            lower_peak = math.nextafter(float(error[index]), -math.inf)
            for pos in map(tuple, np.argwhere(error >= lower_peak)):
                error_word = exact_at(pos)
                if error_word > peak_error:
                    i, j, f = map(int, pos)
                    i += start
                    operands = [(int(words[h, i, j]), int(unary[h, i, f]), int(unary[h, j, f])) for h in range(8)]
                    numerator = sum(((1 << 16) + integer_gain(g, table)) * u + ((1 << 16) - integer_gain(g, table)) * v for g, u, v in operands)
                    if numerator != int(out[pos]):
                        raise ValueError("scalar and vector F30 numerators disagree")
                    peak_error = error_word
                    result["worst_feature"] = {"tokens": [i, j], "feature": f, "integer_inputs": operands,
                                               "target_binary64": float(target[pos]).hex(), "numerator": numerator,
                                               "exact_error": str(peak_error)}
            result["features"] += out.size
            result["failures"] += int(np.count_nonzero(error > high_gate)) + sum(
                exact_at(pos) > GATE for pos in map(tuple, np.argwhere((error >= low_gate) & (error <= high_gate)))
            )
        if result["features"] != 512**2 * 64 or (peak_error > GATE) != (result["failures"] != 0):
            raise ValueError("inconsistent frozen feature gate")
        result["max_error_outward"] = math.nextafter(float(peak_error), math.inf)
        tests.append(result)
    chosen = next((row for row in tests if not row["failures"] and row["fits_centered_field"]), None)
    narrow = next(row for row in tests if not row["failures"])
    widened = modulus_for(2 * max(map(abs, narrow["unscaled_gap_range"])) + 1, 16384)
    return {"schema": "mollu/batch-155/coarse-ingress/v1", "checkpoint_sha256": digest(checkpoint),
            "b089_sha256": digest(B089), "b152_sha256": digest(B152), "source_sha256": digest(SOURCE),
            "numpy": np.__version__, "python": platform.python_version(), "platform": platform.platform(),
            "field": FIELD, "feature_gate": str(GATE), "profiles": tests, "sticky_counterexample": exact_sticky_witness(table),
            "chosen": None if chosen is None else chosen["operand_fraction_bits"],
            "scalar_field_depth_witnesses": [plateau(row["operand_fraction_bits"], *row["unscaled_gap_range"], field, table)
                                              for row, field in ((tests[1], FIELD), (narrow, widened))]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", required=True, type=Path)
    parser.add_argument("--mode", choices=("fixture", "finite"), required=True)
    a = parser.parse_args()
    data = fixture(a.checkpoint) if a.mode == "fixture" else finite_scan(a.checkpoint)
    print(json.dumps(data, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
