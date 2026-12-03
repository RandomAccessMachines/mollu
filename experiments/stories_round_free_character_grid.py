"""Finite exact integer scan for the F29 one-product character candidate."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from math import comb, inf, isfinite, nextafter
import os
from pathlib import Path
import platform
import subprocess

from experiments.stories_bin_local_affine_grid import N, ROOT, TABLE, load_table, verify_cubic_table
from experiments.stories_bin_local_grid import GATE, THREADS, modulus_for
from experiments.stories_bin_local_round_free_grid import FEATURES, HEADS, TOKENS, VALUE_BITS, table_receipt
from experiments.stories_bin_local_round_free_grid import RECEIPT as B147, verify as verify_b147
from experiments.stories_nibble_table_fold import digest, prime64


SCHEMA = "mollu/batch-151/round-free-character-grid/v1"
SPEC = ROOT / "research/batches/151-round-free-character-grid.md"
RECEIPT = ROOT / "benchmarks/batch-151-round-free-character-grid.json"
FRAC = 29
COEFFICIENT_BITS = (16, 11)
MEAN_FACTOR = 1 << (FRAC - VALUE_BITS - 1)
SLAB = 8
PROFILE = {"output_fractional_bits": FRAC, "coefficient_fractional_bits": list(COEFFICIENT_BITS),
           "unary_fractional_bits": VALUE_BITS, "mean_factor": MEAN_FACTOR, "ring_degree": N,
           "bin_shift": 37, "gap_word_rounding_shift": 31, "local_fractional_bits": 5,
           "binary64_gate": str(GATE)}
SOURCES = (
    Path(__file__).resolve(), TABLE, B147, ROOT / "requirements.txt",
    ROOT / "experiments/stories_bin_local_affine_grid.py",
    ROOT / "experiments/stories_bin_local_grid.py",
    ROOT / "experiments/stories_bin_local_round_free_grid.py",
    ROOT / "experiments/stories_modular_attention.py",
    ROOT / "experiments/stories_nibble_table_fold.py",
)
INGRESS = ("checkpoint_sha256", "nominal_bin_range", "integer_local_range", "max_abs_quantized_unary")


def bindings():
    spec, *_ = SPEC.read_bytes().split(b"\n## Outcome\n", 1)
    return {"frozen_spec_sha256": sha256(spec.rstrip() + b"\n").hexdigest(),
            "source_sha256": {str(path.relative_to(ROOT)): digest(path) for path in SOURCES}}


def affine_table(replay=False):
    original = verify_cubic_table(load_table())
    rows = []
    for beta in range(-256, 256):
        raw = original[beta // 2]
        center = 64 * beta + 32
        if replay:
            b0, b1, b2, b3 = (
                32**k * sum(comb(j, k) * raw[j] * 512 ** (3 - j) * center ** (j - k)
                            for j in range(k, 4))
                for k in range(4)
            )
            constant, slope = Fraction(2 * b0 + b2, 1 << 45), Fraction(4 * b1 + 3 * b3, 1 << 46)
        else:
            lo, half_lo, mid, half_hi, hi = (
                sum(a * 512 ** (3 - k) * x**k for k, a in enumerate(raw))
                for x in (center - 32, center - 16, center, center + 16, center + 32)
            )
            constant = Fraction(2 * mid + lo + hi, 4 << 44)
            slope = Fraction(hi - lo + half_hi - half_lo, 3 << 44)
        rows.append((round(constant * (1 << COEFFICIENT_BITS[0])), round(slope * (1 << COEFFICIENT_BITS[1]))))
    return rows


def numerator_bound(unary_max, table_data):
    constant, slope = table_data["max_abs_table_coefficient"]
    return HEADS * 2 * unary_max * (MEAN_FACTOR + constant + 32 * slope)


def scalar_heads(inputs, table, ingress):
    inputs = tuple(inputs)
    heads = []
    if len(inputs) != HEADS:
        raise ValueError("incomplete direct head witness")
    for word, u, v in inputs:
        beta = word // (1 << 37)
        h = round(Fraction(word, 1 << 31)) - (64 * beta + 32)
        lo, hi = ingress["nominal_bin_range"]
        low_local, high_local = ingress["integer_local_range"]
        if (any(type(a) is not int for a in (word, u, v)) or not lo <= beta <= hi or not low_local <= h <= high_local
                or max(abs(u), abs(v)) > ingress["max_abs_quantized_unary"]):
            raise ValueError("direct head witness exceeds the bound input domain")
        a0, a1 = table[beta + 256]
        gate = a0 + h * a1
        contribution = u * (MEAN_FACTOR + gate) + v * (MEAN_FACTOR - gate)
        heads.append({"gap_word": word, "u": u, "v": v, "bin": beta, "local": h, "coefficients": [a0, a1],
                      "affine_numerator": gate, "numerator": contribution})
    return heads


def scan(checkpoint):
    import numpy as np

    from experiments.stories_modular_attention import model_inputs, round_dyadic

    verify_b147(B147)
    prior = json.loads(B147.read_bytes())
    if np.__version__ != "2.3.5" or any(os.environ.get(var) != "1" for var in THREADS):
        raise ValueError("expected the pinned single-thread NumPy 2.3.5 environment")
    projected, gates, words = model_inputs(checkpoint)
    if (projected.shape != (HEADS, TOKENS, FEATURES) or gates.shape != (HEADS, TOKENS, TOKENS)
            or words.shape != gates.shape):
        raise ValueError("grid shape differs from the established public checkpoint")
    bins = words >> 37
    local = round_dyadic(words, 31) - (64 * bins + 32)
    rounded = np.rint(np.ldexp(projected, VALUE_BITS))
    if not np.isfinite(rounded).all() or np.max(np.abs(rounded)) >= 1 << 53:
        raise ValueError("unary F13 quantization cannot be converted exactly")
    unary = rounded.astype(np.int64)
    ingress = {"checkpoint_sha256": digest(checkpoint), "nominal_bin_range": [int(bins.min()), int(bins.max())],
               "integer_local_range": [int(local.min()), int(local.max())],
               "max_abs_quantized_unary": int(np.abs(unary).max())}
    if any(ingress[key] != prior[key] for key in INGRESS):
        raise ValueError("B151 ingress differs from the archived B147 domain")
    table = affine_table()
    table_data = table_receipt(table)
    bound = numerator_bound(ingress["max_abs_quantized_unary"], table_data)
    if not 0 < bound < 1 << 53:
        raise OverflowError("intermediates may not convert exactly to binary64")
    affine = np.asarray(table, dtype=np.int64)[bins + 256]
    affine = affine[..., 0] + affine[..., 1] * local
    middle, ideal_middle = unary.sum(axis=0), projected.sum(axis=0)
    low_gate, high_gate = nextafter(float(GATE), -inf), nextafter(float(GATE), inf)
    extrema = {}
    words_seen, failures, near = 0, 0, 0
    for start in range(0, TOKENS, SLAB):
        rows = slice(start, start + SLAB)
        out = MEAN_FACTOR * (middle[rows, None, :] + middle[None, :, :])
        ideal = 0.5 * (ideal_middle[rows, None, :] + ideal_middle[None, :, :])
        for h in range(HEADS):
            out += (unary[h, rows, None, :] - unary[h, None, :, :]) * affine[h, rows, :, None]
            ideal += (gates[h, rows, :, None] - 0.5) * (projected[h, rows, None, :] - projected[h, None, :, :])
        error = np.abs(np.ldexp(out.astype(np.float64), -FRAC) - ideal)
        if not np.isfinite(error).all():
            raise ValueError("nonfinite error in finite grid")

        def exact_at(position):
            return abs(Fraction(int(out[position]), 1 << FRAC) - Fraction(float(ideal[position])))

        def capture(label, position, order):
            if label in extrema and order <= extrema[label][0]:
                return
            i, j, f = map(int, position)
            pair = [start + i, j]
            heads = scalar_heads(((int(words[h, pair[0], j]), int(unary[h, pair[0], f]), int(unary[h, j, f]))
                                  for h in range(HEADS)), table, ingress)
            numerator = int(out[i, j, f])
            if sum(head["numerator"] for head in heads) != numerator:
                raise ValueError("scalar replay disagrees with int64 grid accumulation")
            extrema[label] = order, {"tokens": pair, "feature": f, "numerator": numerator, "heads": heads,
                                     "target_binary64": float(ideal[i, j, f]).hex(), "exact_error": str(exact_at(position))}

        low, high = (np.unravel_index(arg, out.shape) for arg in (out.argmin(), out.argmax()))
        capture("minimum", low, -int(out[low]))
        capture("maximum", high, int(out[high]))
        for index in np.argwhere(error == error.max()):
            position = tuple(index)
            capture("peak", position, exact_at(position))
        borderline = np.argwhere((error >= low_gate) & (error <= high_gate))
        near += len(borderline)
        failures += int(np.count_nonzero(error > high_gate))
        failures += sum(exact_at(tuple(pos)) > GATE for pos in borderline)
        words_seen += out.size

    peak_error, peak = extrema["peak"]
    outward = nextafter(float(peak_error), inf)
    low, high = (extrema[k][1] for k in ("minimum", "maximum"))
    interval = [low["numerator"], high["numerator"]]
    required = 2 * max(map(abs, interval)) + 1
    prime = modulus_for(required, N)
    if words_seen != TOKENS**2 * FEATURES or (failures == 0) != (peak_error <= GATE):
        raise ValueError("threshold and complete grid count disagree")
    return {"schema": SCHEMA, "profile": PROFILE, **bindings(), **ingress, **table_data,
            "source_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
            "numpy": np.__version__, "python": platform.python_version(), "platform": platform.platform(),
            "threads": {var: os.environ[var] for var in THREADS},
            "ordered_pairs": TOKENS**2, "features": FEATURES, "output_words": words_seen,
            "wrong_model_words": failures, "border_words_compared_exactly": near, "passes_finite_gate": failures == 0,
            "theoretical_numerator_bound": bound, "affine_numerator_range": [int(affine.min()), int(affine.max())],
            "numerator_range": interval, "range_witnesses": [low, high], "exact_peak_witness": peak,
            "max_outward_error": str(Fraction(outward)), "max_outward_error_decimal": outward,
            "required_centered_modulus": required, "minimum_ntt_prime_N16384": prime, "minimum_prime_bits": prime.bit_length()}


def check_witness(witness, table, data):
    if (len(witness["tokens"]) != 2 or any(type(i) is not int or not 0 <= i < TOKENS for i in witness["tokens"])
            or type(witness["feature"]) is not int or not 0 <= witness["feature"] < FEATURES):
        raise ValueError("invalid token or feature location")
    heads = scalar_heads((tuple(h[key] for key in ("gap_word", "u", "v")) for h in witness["heads"]), table, data)
    total = sum(h["numerator"] for h in heads)
    a, b = data["affine_numerator_range"]
    target = float.fromhex(witness["target_binary64"])
    if (heads != witness["heads"] or total != witness["numerator"] or not isfinite(target)
            or any(not a <= h["affine_numerator"] <= b for h in heads)):
        raise ValueError("archived head contributions disagree with the independently translated table")
    error = abs(Fraction(total, 1 << FRAC) - Fraction(target))
    if error != Fraction(witness["exact_error"]):
        raise ValueError("incorrect exact archived error")
    return total, error


def verify(path):
    verify_b147(B147)
    prior = json.loads(B147.read_bytes())
    data = json.loads(path.read_bytes())
    table = affine_table(replay=True)
    table_data = table_receipt(table)
    bound = numerator_bound(data["max_abs_quantized_unary"], table_data)
    if (data["schema"] != SCHEMA or data["profile"] != PROFILE
            or any(data[key] != value for key, value in (bindings() | table_data).items())
            or any(data[key] != prior[key] for key in INGRESS)
            or data["numpy"] != "2.3.5" or data["threads"] != dict.fromkeys(THREADS, "1")
            or (data["ordered_pairs"], data["features"], data["output_words"]) != (TOKENS**2, FEATURES, TOKENS**2 * FEATURES)
            or not 0 < bound == data["theoretical_numerator_bound"] < 1 << 53):
        raise ValueError("wrong exact profile, table, model inputs or source binding")
    low, high = (check_witness(w, table, data)[0] for w in data["range_witnesses"])
    peak_numerator, error = check_witness(data["exact_peak_witness"], table, data)
    outward = nextafter(float(error), inf)
    pass_gate = error <= GATE
    if ([low, high] != data["numerator_range"] or not -bound <= low <= peak_numerator <= high <= bound
            or Fraction(data["max_outward_error"]) != Fraction(outward) or data["max_outward_error_decimal"] != outward
            or any(type(data[key]) is not int or not 0 <= data[key] <= data["output_words"]
                   for key in ("wrong_model_words", "border_words_compared_exactly"))
            or (data["wrong_model_words"] == 0) != pass_gate or data["passes_finite_gate"] is not pass_gate):
        raise ValueError("invalid archived extrema or exact accuracy gate")
    required = 2 * max(abs(low), abs(high)) + 1
    step = 2 * N
    prime = ((required + step - 2) // step) * step + 1
    while not prime64(prime):
        prime += step
    if (data["required_centered_modulus"], data["minimum_ntt_prime_N16384"], data["minimum_prime_bits"]) != (
            required, prime, prime.bit_length()):
        raise ValueError("incorrect minimum splitting prime or centered modulus")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--checkpoint", type=Path, help="scan the complete model grid")
    mode.add_argument("--verify", type=Path, nargs="?", const=RECEIPT, help="replay archived exact witnesses")
    args = parser.parse_args()
    if args.checkpoint is not None:
        print(json.dumps(scan(args.checkpoint), allow_nan=False, indent=2, sort_keys=True))
    else:
        verify(args.verify)
        print("B151 exact table, witnesses and first splitting prime verified")


if __name__ == "__main__":
    main()
