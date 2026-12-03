"""One fixed F28 prescreen for B147's round-free affine value operand."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from math import comb, inf, isfinite, nextafter
import os
from pathlib import Path
import platform
from struct import pack
import subprocess

from experiments.stories_bin_local_affine_grid import (
    N,
    RECEIPT as B144,
    ROOT,
    TABLE,
    load_table,
    verify as verify_b144,
    verify_cubic_table,
)
from experiments.stories_bin_local_grid import GATE, THREADS, modulus_for
from experiments.stories_nibble_table_fold import digest, folded_table, prime64


SCHEMA = "mollu/batch-147/bin-local-round-free-grid/v1"
SPEC = ROOT / "research/batches/147-round-free-affine-ingress.md"
RECEIPT = ROOT / "benchmarks/batch-147-bin-local-round-free-grid.json"
SOURCES = (
    Path(__file__).resolve(), TABLE, B144, ROOT / "requirements.txt",
    ROOT / "experiments/stories_bin_local_affine_grid.py",
    ROOT / "experiments/stories_bin_local_grid.py",
    ROOT / "experiments/stories_modular_attention.py",
    ROOT / "experiments/stories_nibble_table_fold.py",
)
FRAC = 28
VALUE_BITS = 13
COEFFICIENT_BITS = (15, 10)
MEAN_FACTOR = 1 << (FRAC - VALUE_BITS - 1)
TOKENS, FEATURES, HEADS, SLAB = 512, 64, 8, 8


def profile():
    return {
        "output_fractional_bits": FRAC,
        "unary_fractional_bits": VALUE_BITS,
        "coefficient_fractional_bits": list(COEFFICIENT_BITS),
        "mean_factor": MEAN_FACTOR,
        "local_fractional_bits": 5,
        "gap_word_rounding_shift": 31,
        "bin_shift": 37,
        "binary64_gate": str(GATE),
        "ring_degree": N,
    }


def bindings():
    spec, *_ = SPEC.read_bytes().split(b"\n## Outcome\n", 1)
    return {
        "frozen_spec_sha256": sha256(spec.rstrip() + b"\n").hexdigest(),
        "source_sha256": {str(path.relative_to(ROOT)): digest(path) for path in SOURCES},
    }


def affine_table(source):
    """Translate the B102 cubics by the binomial theorem, then round each line."""
    original = folded_table(source)
    table = []
    for beta in range(-256, 256):
        raw = original[beta // 2 + 128]
        center = 64 * beta + 32
        b0, b1, b2, b3 = (
            32**k * sum(comb(j, k) * raw[j] * 512 ** (3 - j) * center ** (j - k)
                        for j in range(k, 4))
            for k in range(4)
        )
        table.append((round(Fraction(2 * b0 + b2, 1 << (45 - COEFFICIENT_BITS[0]))),
                      round(Fraction(4 * b1 + 3 * b3, 1 << (46 - COEFFICIENT_BITS[1])))))
    return table


def replay_table(source):
    """Recover the same line through five evaluations of each original cubic."""
    original = verify_cubic_table(source)
    table = []
    for beta in range(-256, 256):
        a0, a1, a2, a3 = original[beta // 2]
        center = 64 * beta + 32
        lo, lo_half, mid, hi_half, hi = (
            ((x * a3 + 512 * a2) * x + 512**2 * a1) * x + 512**3 * a0
            for x in (center - 32, center - 16, center, center + 16, center + 32)
        )
        c0 = Fraction(2 * mid + lo + hi, 4 << 44)
        c1 = Fraction(hi - lo + hi_half - lo_half, 3 << 44)
        table.append((round(c0 * (1 << COEFFICIENT_BITS[0])), round(c1 * (1 << COEFFICIENT_BITS[1]))))
    return table


def table_receipt(table):
    return {
        "table_sha256_i64le": sha256(b"".join(pack("<2q", *row) for row in table)).hexdigest(),
        "max_abs_table_coefficient": [max(map(abs, col)) for col in zip(*table, strict=True)],
    }


def max_numerator(unary_max, c0, c1):
    return HEADS * 2 * unary_max * (MEAN_FACTOR + c0 + 32 * c1)


def witness(output, target, tokens, f, words, unary, table):
    i, j = tokens
    heads = []
    for h in range(HEADS):
        word = int(words[h, i, j])
        beta = word // (1 << 37)
        local = round(Fraction(word, 1 << 31)) - (64 * beta + 32)
        u, v = int(unary[h, i, f]), int(unary[h, j, f])
        a0, a1 = table[beta + 256]
        gate = a0 + a1 * local
        heads.append({"gap_word": word, "bin": beta, "local": local, "u": u, "v": v,
                      "coefficients": [a0, a1], "affine_numerator": gate,
                      "numerator": (u + v) * MEAN_FACTOR + (u - v) * gate})
    if sum(head["numerator"] for head in heads) != output:
        raise ValueError("exact scalar witness disagrees with int64 execution")
    return {"tokens": list(tokens), "feature": f, "target_binary64": target.hex(),
            "numerator": output, "exact_error": str(abs(Fraction(output, 1 << FRAC) - Fraction(target))),
            "heads": heads}


def scan(checkpoint):
    import numpy as np

    from experiments.stories_modular_attention import model_inputs, round_dyadic

    if np.__version__ != "2.3.5" or any(os.environ.get(var) != "1" for var in THREADS):
        raise ValueError("expected NumPy 2.3.5 with the pinned single-thread environment")
    verify_b144(B144)
    prior = json.loads(B144.read_bytes())
    table = affine_table(load_table())
    table_data = table_receipt(table)
    projected, gates, words = model_inputs(checkpoint)
    if (projected.shape != (HEADS, TOKENS, FEATURES)
            or words.shape != (HEADS, TOKENS, TOKENS) or words.shape != gates.shape
            or digest(checkpoint) != prior["checkpoint_sha256"]):
        raise ValueError("wrong B144 checkpoint or grid geometry")
    bins = words >> 37
    local = round_dyadic(words, 31) - (64 * bins + 32)
    rounded = np.rint(np.ldexp(projected, VALUE_BITS))
    if not np.isfinite(rounded).all() or np.max(np.abs(rounded)) >= 1 << 53:
        raise ValueError("quantized unary value cannot be converted exactly")
    unary = rounded.astype(np.int64)
    ingress = {
        "nominal_bin_range": [int(bins.min()), int(bins.max())],
        "integer_local_range": [int(local.min()), int(local.max())],
        "max_abs_quantized_unary": int(np.max(np.abs(unary))),
    }
    if any(value != prior[name] for name, value in ingress.items()):
        raise ValueError("finite ingress range disagrees with the B144 profiles")
    bound = max_numerator(ingress["max_abs_quantized_unary"], *table_data["max_abs_table_coefficient"])
    if not 0 < bound < 1 << 53:
        raise OverflowError("integer intermediates or conversion to binary64 may lose exactness")
    coefficients = np.asarray(table, dtype=np.int64)[bins + 256]
    affine = coefficients[..., 0] + coefficients[..., 1] * local
    mean_u, mean_basis = unary.sum(axis=0), projected.sum(axis=0)
    ceil_gate, floor_gate = nextafter(float(GATE), inf), nextafter(float(GATE), -inf)
    peak, lowest, highest = None, None, None
    wrong, border, words_seen = 0, 0, 0
    for start in range(0, TOKENS, SLAB):
        rows = slice(start, start + SLAB)
        ref = 0.5 * (mean_basis[rows, None, :] + mean_basis[None, :, :])
        out = (mean_u[rows, None, :] + mean_u[None, :, :]) * MEAN_FACTOR
        for h in range(HEADS):
            delta = unary[h, rows, None, :] - unary[h, None, :, :]
            out += delta * affine[h, rows, :, None]
            ref += (gates[h, rows, :, None] - 0.5) * (projected[h, rows, None, :] - projected[h, None, :, :])
        measured = np.abs(np.ldexp(out.astype(np.float64), -FRAC) - ref)
        if not np.isfinite(measured).all():
            raise ValueError("nonfinite reference or error")

        def at(position):
            i, j, f = (int(k) for k in position)
            return witness(int(out[i, j, f]), float(ref[i, j, f]), (start + i, j), f, words, unary, table)

        lo, hi = np.unravel_index(out.argmin(), out.shape), np.unravel_index(out.argmax(), out.shape)
        if lowest is None or out[lo] < lowest["numerator"]:
            lowest = at(lo)
        if highest is None or out[hi] > highest["numerator"]:
            highest = at(hi)
        for position in np.argwhere(measured == measured.max()):
            # Check exact ties in the binary64 error ordering as well.
            current = at(position)
            if peak is None or Fraction(current["exact_error"]) > Fraction(peak["exact_error"]):
                peak = current
        wrong += int(np.count_nonzero(measured > ceil_gate))
        borderline = np.argwhere((measured >= floor_gate) & (measured <= ceil_gate))
        for i, j, f in borderline:
            wrong += abs(Fraction(int(out[i, j, f]), 1 << FRAC) - Fraction(float(ref[i, j, f]))) > GATE
        border += len(borderline)
        words_seen += out.size

    error = Fraction(peak["exact_error"])
    outward = nextafter(float(error), inf)
    if words_seen != TOKENS**2 * FEATURES or (wrong == 0) != (error <= GATE):
        raise ValueError("incomplete grid or inconsistent exact threshold count")
    extremes = [lowest["numerator"], highest["numerator"]]
    required = 2 * max(map(abs, extremes)) + 1
    return {
        "schema": SCHEMA, "profile": profile(), **bindings(),
        "source_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "checkpoint_sha256": prior["checkpoint_sha256"],
        "numpy": np.__version__, "python": platform.python_version(), "platform": platform.platform(),
        "threads": {var: os.environ[var] for var in THREADS},
        "ordered_pairs": TOKENS**2, "features": FEATURES, "output_words": words_seen,
        **ingress, **table_data,
        "theoretical_numerator_bound": bound,
        "affine_numerator_range": [int(affine.min()), int(affine.max())],
        "numerator_range": extremes, "range_witnesses": [lowest, highest],
        "exact_peak_witness": peak, "max_outward_error_decimal": outward,
        "max_outward_error": str(Fraction(outward)), "wrong_model_words": wrong,
        "border_words_compared_exactly": border, "passes_finite_gate": wrong == 0,
        "required_centered_modulus": required, "minimum_ntt_prime_N16384": modulus_for(required, N),
        "b145_t": prior["old_t"], "b145_t_contains_range": required <= prior["old_t"],
    }


def replay_witness(row, receipt, table):
    if (len(row["tokens"]) != 2 or any(type(i) is not int or not 0 <= i < TOKENS for i in row["tokens"])
            or type(row["feature"]) is not int or not 0 <= row["feature"] < FEATURES or len(row["heads"]) != HEADS):
        raise ValueError("invalid witness coordinate")
    total = 0
    for head in row["heads"]:
        word, u, v = (head[key] for key in ("gap_word", "u", "v"))
        if any(type(k) is not int for k in (word, u, v)) or max(abs(u), abs(v)) > receipt["max_abs_quantized_unary"]:
            raise ValueError("witness ingress exceeds exact input guard")
        beta = word >> 37
        h = round(Fraction(word, 1 << 31)) - (64 * beta + 32)
        if (not receipt["nominal_bin_range"][0] <= beta <= receipt["nominal_bin_range"][1]
                or not receipt["integer_local_range"][0] <= h <= receipt["integer_local_range"][1]):
            raise ValueError("witness lies outside the scanned bins or local domain")
        a0, a1 = table[beta + 256]
        affine = a0 + a1 * h
        term = (MEAN_FACTOR + affine) * u + (MEAN_FACTOR - affine) * v
        if (head["bin"], head["local"], head["coefficients"], head["affine_numerator"], head["numerator"]) != (
                beta, h, [a0, a1], affine, term):
            raise ValueError("witness differs from the independently evaluated table")
        if not receipt["affine_numerator_range"][0] <= affine <= receipt["affine_numerator_range"][1]:
            raise ValueError("witness gate lies outside the recorded range")
        total += term
    target = float.fromhex(row["target_binary64"])
    if not isfinite(target):
        raise ValueError("nonfinite archived model target")
    error = abs(Fraction(total, 1 << FRAC) - Fraction(target))
    if total != row["numerator"] or Fraction(row["exact_error"]) != error:
        raise ValueError("archived numerator or exact error is inconsistent")
    return total, error


def verify(path):
    verify_b144(B144)
    prior = json.loads(B144.read_bytes())
    data = json.loads(path.read_bytes())
    if (data["schema"] != SCHEMA or data["profile"] != profile()
            or any(data[key] != value for key, value in bindings().items())
            or data["numpy"] != "2.3.5" or data["threads"] != dict.fromkeys(THREADS, "1")
            or (data["ordered_pairs"], data["features"], data["output_words"]) != (TOKENS**2, FEATURES, TOKENS**2 * FEATURES)
            or any(data[key] != prior[key] for key in ("checkpoint_sha256", "nominal_bin_range",
                                                       "integer_local_range", "max_abs_quantized_unary"))):
        raise ValueError("detached or incorrect B147 fixed profile")
    table = replay_table(load_table())
    coefficients = table_receipt(table)
    bound = max_numerator(data["max_abs_quantized_unary"], *coefficients["max_abs_table_coefficient"])
    if (any(data[key] != value for key, value in coefficients.items())
            or not 0 < bound == data["theoretical_numerator_bound"] < 1 << 53):
        raise ValueError("incorrect table digest or integer bound")
    lo, hi = (replay_witness(row, data, table)[0] for row in data["range_witnesses"])
    peak, error = replay_witness(data["exact_peak_witness"], data, table)
    outward = nextafter(float(error), inf)
    passed = error <= GATE
    if ([lo, hi] != data["numerator_range"] or not -bound <= lo <= peak <= hi <= bound
            or Fraction(data["max_outward_error"]) != Fraction(outward) or data["max_outward_error_decimal"] != outward
            or any(type(data[key]) is not int or not 0 <= data[key] <= data["output_words"]
                   for key in ("wrong_model_words", "border_words_compared_exactly"))
            or (data["wrong_model_words"] == 0) != passed or data["passes_finite_gate"] is not passed):
        raise ValueError("incorrect archived extrema, threshold or outward error")
    required = 2 * max(abs(lo), abs(hi)) + 1
    stride = 2 * N
    prime = ((required + stride - 2) // stride) * stride + 1
    while not prime64(prime):
        prime += stride
    if (data["required_centered_modulus"] != required or data["minimum_ntt_prime_N16384"] != prime
            or data["b145_t"] != prior["old_t"] or data["b145_t_contains_range"] is not (required <= prior["old_t"])):
        raise ValueError("incorrect centered capacity or first splitting prime")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--checkpoint", type=Path, help="scan all finite model outputs exactly")
    mode.add_argument("--verify", type=Path, nargs="?", const=RECEIPT, help="replay the bound integer witnesses")
    args = parser.parse_args()
    if args.checkpoint is not None:
        print(json.dumps(scan(args.checkpoint), allow_nan=False, indent=2, sort_keys=True))
    else:
        verify(args.verify)
        print("B147 exact witnesses, source bindings and first splitting prime verified")


if __name__ == "__main__":
    main()
