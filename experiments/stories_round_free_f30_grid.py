"""Single fixed F30 integer and outward-error scan for Batch 152."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from math import gcd, inf, isfinite, nextafter
import os
from pathlib import Path
import platform
import subprocess

from experiments.replay_bin_local_native import GUARDED_P, GUARDED_Q
from experiments.stories_bin_local_affine_grid import RECEIPT as B144, ROOT, TABLE, load_table, verify_cubic_table
from experiments.stories_bin_local_grid import modulus_for
from experiments.stories_character_affine import prime_factors
from experiments.stories_nibble_table_fold import digest, prime64
from experiments.stories_round_free_character_grid import (
    FEATURES, GATE, HEADS, INGRESS, N, THREADS, TOKENS, VALUE_BITS, table_receipt,
)
from experiments.stories_round_free_character_grid import RECEIPT as B151, verify as verify_b151


SCHEMA = "mollu/batch-152/round-free-f30-grid/v1"
SPEC = ROOT / "research/batches/152-round-free-f30-grid.md"
RECEIPT = ROOT / "benchmarks/batch-152-round-free-f30-grid.json"
FRAC, MEAN, SLAB = 30, 1 << 16, 8
LEFT_BITS = (17, 12)
PROFILE = {"output_fractional_bits": FRAC, "coefficient_fractional_bits": list(LEFT_BITS),
           "unary_fractional_bits": VALUE_BITS, "mean_factor": MEAN, "ring_degree": N,
           "bin_shift": 37, "gap_word_rounding_shift": 31, "local_fractional_bits": 5,
           "binary64_gate": str(GATE)}
SOURCES = (
    Path(__file__).resolve(), TABLE, B144, B151, ROOT / "requirements.txt",
    ROOT / "experiments/stories_round_free_character_grid.py",
    ROOT / "experiments/stories_bin_local_affine_grid.py",
    ROOT / "experiments/stories_modular_attention.py",
    ROOT / "experiments/stories_character_affine.py",
    ROOT / "experiments/replay_bin_local_native.py",
)


def bindings():
    freeze, *_ = SPEC.read_bytes().split(b"\n## Outcome\n", 1)
    return {"frozen_spec_sha256": sha256(freeze.rstrip() + b"\n").hexdigest(),
            "source_sha256": {str(path.relative_to(ROOT)): digest(path) for path in SOURCES}}


def affine_table(replay=False):
    rows = verify_cubic_table(load_table())
    result = []
    for beta in range(-256, 256):
        raw = rows[beta // 2]
        center = 64 * beta + 32
        if replay:
            lo, half_lo, mid, half_hi, hi = (
                sum(a * 512 ** (3 - k) * x**k for k, a in enumerate(raw))
                for x in (center - 32, center - 16, center, center + 16, center + 32)
            )
            c0 = Fraction(2 * mid + lo + hi, 4 << 44)
            c1 = Fraction(hi - lo + half_hi - half_lo, 3 << 44)
        else:
            a0, a1, a2, a3 = (a * 512 ** (3 - k) for k, a in enumerate(raw))
            b0 = ((a3 * center + a2) * center + a1) * center + a0
            b1 = ((3 * a3 * center + 2 * a2) * center + a1) << 5
            b2 = (3 * a3 * center + a2) << 10
            b3 = a3 << 15
            c0 = Fraction(2 * b0 + b2, 1 << 45)
            c1 = Fraction(4 * b1 + 3 * b3, 1 << 46)
        result.append((round(c0 * (1 << LEFT_BITS[0])), round(c1 * (1 << LEFT_BITS[1]))))
    return result


def theoretical_bound(unary_max, table_data):
    c0, c1 = table_data["max_abs_table_coefficient"]
    return HEADS * 2 * unary_max * (MEAN + c0 + 32 * c1)


def scalar_heads(inputs, table, profile):
    heads = []
    for word, u, v in inputs:
        if any(type(x) is not int for x in (word, u, v)) or max(abs(u), abs(v)) > profile["max_abs_quantized_unary"]:
            raise ValueError("noninteger or out-of-range unary witness")
        beta = word // (1 << 37)
        h = round(Fraction(word, 1 << 31)) - (64 * beta + 32)
        lo, hi = profile["nominal_bin_range"]
        hlo, hhi = profile["integer_local_range"]
        if not lo <= beta <= hi or not hlo <= h <= hhi:
            raise ValueError("witness outside the admitted signed chart")
        a0, a1 = table[beta + 256]
        gain = a0 + a1 * h
        heads.append({"gap_word": word, "u": u, "v": v, "bin": beta, "local": h, "coefficients": [a0, a1],
                      "affine_numerator": gain, "numerator": (u + v) * MEAN + (u - v) * gain})
    if len(heads) != HEADS:
        raise ValueError("wrong witness head count")
    return heads


def prospective_guard(prime):
    if (not prime64(prime) or prime % (2 * N) != 1 or not prime < 1 << 32 or not prime < GUARDED_Q[0]
            or any(gcd(prime, modulus) != 1 for modulus in (*GUARDED_Q, *GUARDED_P))):
        raise ValueError("first splitting prime lies outside the prospective native arithmetic contract")
    factors = prime_factors(prime - 1)
    generator = next(g for g in range(3, prime) if all(pow(g, (prime - 1) // f, prime) != 1 for f in factors))
    psi = pow(generator, (prime - 1) // (2 * N), prime)
    ratio = pow(psi, pow(5, N // 8, 2 * N) - 1, prime)
    if pow(psi, N, prime) != prime - 1 or pow(ratio, 2, prime) != prime - 1:
        raise ValueError("new plaintext field has the wrong root order or four-head character ratio")
    # A worst-case encoded RingT coefficient in [0,t−1] plus t times the residual.
    strict_radius = (GUARDED_Q[0] // 2 - (prime - 1) - 1) // prime
    return {"q": list(GUARDED_Q), "p": list(GUARDED_P), "t_bits": prime.bit_length(),
            "primitive_generator": generator, "negacyclic_root": psi, "row_zero_head_ratio": ratio,
            "high_selector_scale": GUARDED_Q[2] % prime, "value_operand_scale": GUARDED_Q[1] % prime,
            "strict_terminal_residual_limit": strict_radius,
            "stock_sampler": {"ternary_nonzero_probability": "2/3", "gaussian_sigma": "3.2", "gaussian_bound": "19.2"},
            "sampler_evidence": "pinned Lattigo v6.2.0 source defaults for a prospective experiment"}


def scan(checkpoint):
    import numpy as np

    from experiments.stories_modular_attention import model_inputs, round_dyadic

    verify_b151(B151)
    prior = json.loads(B151.read_bytes())
    reference = json.loads(B144.read_bytes())
    if np.__version__ != "2.3.5" or any(os.environ.get(var) != "1" for var in THREADS):
        raise ValueError("expected the pinned one-thread NumPy 2.3.5 environment")
    projected, gates, words = model_inputs(checkpoint)
    if (projected.shape != (HEADS, TOKENS, FEATURES) or words.shape != (HEADS, TOKENS, TOKENS)
            or gates.shape != words.shape):
        raise ValueError("changed checkpoint geometry")
    bins = words >> 37
    local = round_dyadic(words, 31) - (64 * bins + 32)
    rounded = np.rint(np.ldexp(projected, VALUE_BITS))
    if not np.isfinite(rounded).all() or np.max(np.abs(rounded)) >= 1 << 53:
        raise ValueError("invalid quantized unary word")
    unary = rounded.astype(np.int64)
    input_data = {"checkpoint_sha256": digest(checkpoint), "nominal_bin_range": [int(bins.min()), int(bins.max())],
                  "integer_local_range": [int(local.min()), int(local.max())],
                  "max_abs_quantized_unary": int(np.abs(unary).max())}
    delta_max = int((unary.max(axis=1) - unary.min(axis=1)).max())
    if any(input_data[k] != prior[k] for k in INGRESS) or delta_max != reference["max_abs_weight"][0]:
        raise ValueError("input domain or difference bound differs from the archived checkpoint")

    table = affine_table()
    table_data = table_receipt(table)
    bound = theoretical_bound(input_data["max_abs_quantized_unary"], table_data)
    if not 0 < bound < 1 << 53:
        raise OverflowError("unsafe integer accumulator or binary64 conversion")
    active_table = np.asarray(table, dtype=np.int64)[bins + 256]
    active_max = [int(v) for v in np.abs(active_table).max(axis=(0, 1, 2))]
    affine = active_table[..., 0] + active_table[..., 1] * local
    mid = projected.sum(axis=0)
    minima, maxima, peak = None, None, None
    passed_words, above, border = 0, 0, 0
    low_gate, high_gate = nextafter(float(GATE), -inf), nextafter(float(GATE), inf)
    for start in range(0, TOKENS, SLAB):
        slab = slice(start, start + SLAB)
        gain = affine[:, slab, :, None]
        left = (MEAN + gain) * unary[:, slab, None, :]
        right = (MEAN - gain) * unary[:, None, :, :]
        out = (left + right).sum(axis=0, dtype=np.int64)
        target = 0.5 * (mid[slab, None, :] + mid[None, :, :])
        for h in range(HEADS):
            target += (gates[h, slab, :, None] - 0.5) * (projected[h, slab, None, :] - projected[h, None, :, :])
        error = np.abs(np.ldexp(out.astype(np.float64), -FRAC) - target)
        if not np.isfinite(error).all():
            raise ValueError("nonfinite finite-grid target or error")

        def exact_at(pos):
            return abs(Fraction(int(out[pos]), 1 << FRAC) - Fraction(float(target[pos])))

        def witness(pos):
            i, j, f = map(int, pos)
            q = start + i
            values = ((int(words[h, q, j]), int(unary[h, q, f]), int(unary[h, j, f])) for h in range(HEADS))
            heads = scalar_heads(values, table, input_data)
            numerator = int(out[pos])
            if sum(h["numerator"] for h in heads) != numerator:
                raise ValueError("independently grouped scalar witness disagrees with vector accumulation")
            return {"tokens": [q, j], "feature": f, "numerator": numerator, "heads": heads,
                    "target_binary64": float(target[pos]).hex(), "exact_error": str(exact_at(pos))}

        lo, hi = (np.unravel_index(a, out.shape) for a in (out.argmin(), out.argmax()))
        if minima is None or int(out[lo]) < minima["numerator"]:
            minima = witness(lo)
        if maxima is None or int(out[hi]) > maxima["numerator"]:
            maxima = witness(hi)
        for pos in map(tuple, np.argwhere(error == error.max())):
            if peak is None or exact_at(pos) > Fraction(peak["exact_error"]):
                peak = witness(pos)
        close = tuple(map(tuple, np.argwhere((error >= low_gate) & (error <= high_gate))))
        above += int(np.count_nonzero(error > high_gate)) + sum(exact_at(pos) > GATE for pos in close)
        border += len(close)
        passed_words += out.size

    exact_peak = Fraction(peak["exact_error"])
    outward = nextafter(float(exact_peak), inf)
    interval = [minima["numerator"], maxima["numerator"]]
    capacity = 2 * max(map(abs, interval)) + 1
    prime = modulus_for(capacity, N)
    if passed_words != TOKENS**2 * FEATURES or (above == 0) != (exact_peak <= GATE):
        raise ValueError("full-grid count or accuracy gate is inconsistent")
    return {"schema": SCHEMA, "profile": PROFILE, **bindings(), **input_data, **table_data,
            "source_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
            "numpy": np.__version__, "python": platform.python_version(), "platform": platform.platform(),
            "threads": {var: os.environ[var] for var in THREADS},
            "ordered_pairs": TOKENS**2, "features": FEATURES, "output_words": passed_words,
            "wrong_model_words": above, "border_words_compared_exactly": border, "passes_finite_gate": above == 0,
            "theoretical_numerator_bound": bound, "max_abs_difference": delta_max, "max_abs_active_coefficients": active_max,
            "affine_numerator_range": [int(affine.min()), int(affine.max())],
            "numerator_range": interval, "range_witnesses": [minima, maxima], "exact_peak_witness": peak,
            "max_outward_error": str(Fraction(outward)), "max_outward_error_decimal": outward,
            "required_centered_modulus": capacity, "minimum_ntt_prime_N16384": prime,
            "prospective_native_guard": prospective_guard(prime)}


def check_witness(witness, table, data):
    pair, f = witness["tokens"], witness["feature"]
    if (len(pair) != 2 or any(type(i) is not int or not 0 <= i < TOKENS for i in pair)
            or type(f) is not int or not 0 <= f < FEATURES):
        raise ValueError("invalid witness coordinate")
    input_words = (tuple(h[key] for key in ("gap_word", "u", "v")) for h in witness["heads"])
    heads = scalar_heads(input_words, table, data)
    total = sum(h["numerator"] for h in heads)
    target = float.fromhex(witness["target_binary64"])
    if total != witness["numerator"] or heads != witness["heads"] or not isfinite(target):
        raise ValueError("witness mismatch")
    lo, hi = data["affine_numerator_range"]
    limits = data["max_abs_active_coefficients"]
    for h in heads:
        if (not lo <= h["affine_numerator"] <= hi or abs(h["u"] - h["v"]) > data["max_abs_difference"]
                or any(abs(a) > limit for a, limit in zip(h["coefficients"], limits, strict=True))):
            raise ValueError("witness exceeds recorded active coefficient ranges")
    error = abs(Fraction(total, 1 << FRAC) - Fraction(target))
    if Fraction(witness["exact_error"]) != error:
        raise ValueError("witness fails exact model error replay")
    return total, error


def verify(path):
    verify_b151(B151)
    prior = json.loads(B151.read_bytes())
    reference = json.loads(B144.read_bytes())
    data = json.loads(path.read_bytes())
    table = affine_table(replay=True)
    table_data = table_receipt(table)
    bound = theoretical_bound(data["max_abs_quantized_unary"], table_data)
    if (data["schema"] != SCHEMA or data["profile"] != PROFILE
            or any(data[k] != v for k, v in (bindings() | table_data).items())
            or any(data[k] != prior[k] for k in INGRESS)
            or data["numpy"] != "2.3.5" or data["threads"] != dict.fromkeys(THREADS, "1")
            or (data["ordered_pairs"], data["features"], data["output_words"]) != (TOKENS**2, FEATURES, TOKENS**2 * FEATURES)
            or data["max_abs_difference"] != reference["max_abs_weight"][0]
            or not 0 < bound == data["theoretical_numerator_bound"] < 1 << 53):
        raise ValueError("stale or incorrect F30 profile or input binding")
    low, high = (check_witness(w, table, data)[0] for w in data["range_witnesses"])
    peak, error = check_witness(data["exact_peak_witness"], table, data)
    outward = nextafter(float(error), inf)
    passed = error <= GATE
    # Nearest-even at the one-bit-finer lattice implies this prior-grid capacity envelope.
    nested_bound = 2 * max(map(abs, prior["numerator_range"])) + HEADS * data["max_abs_difference"] * 33
    if ([low, high] != data["numerator_range"] or not -nested_bound <= low <= peak <= high <= nested_bound
            or Fraction(data["max_outward_error"]) != Fraction(outward) or data["max_outward_error_decimal"] != outward
            or any(type(data[k]) is not int or not 0 <= data[k] <= data["output_words"]
                   for k in ("wrong_model_words", "border_words_compared_exactly"))
            or (data["wrong_model_words"] == 0) != passed or data["passes_finite_gate"] is not passed):
        raise ValueError("archived extrema, exact error or capacity enclosure is inconsistent")
    required = 2 * max(abs(low), abs(high)) + 1
    step = 2 * N
    prime = ((required + step - 2) // step) * step + 1
    while not prime64(prime):
        prime += step
    if (data["required_centered_modulus"] != required or data["minimum_ntt_prime_N16384"] != prime
            or data["prospective_native_guard"] != prospective_guard(prime)):
        raise ValueError("incorrect minimum splitting field or native arithmetic guard")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--checkpoint", type=Path, help="run the single fixed full-model scan")
    mode.add_argument("--verify", type=Path, nargs="?", const=RECEIPT, help="replay scalar witnesses and the guard")
    args = parser.parse_args()
    if args.checkpoint is not None:
        print(json.dumps(scan(args.checkpoint), indent=2, sort_keys=True, allow_nan=False))
    else:
        verify(args.verify)
        print("B152 exact table, witness, capacity and arithmetic guards verified")


if __name__ == "__main__":
    main()
