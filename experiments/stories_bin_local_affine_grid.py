"""B144 two-term half-bin grid scan and exact archived witness replay."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from math import comb, inf, nextafter
import os
from pathlib import Path
import platform
from struct import pack

from experiments.stories_bin_local_grid import GATE, THREADS, modulus_for
from experiments.stories_nibble_table_fold import folded_table, prime64

ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / "benchmarks/batch-102-categorical-cubic-fixture.json"
PRIOR = ROOT / "benchmarks/batch-138-bin-local-grid.json"
RECEIPT = ROOT / "benchmarks/batch-144-bin-local-affine-grid.json"
DENOMINATOR_BITS = 25
LEFT_BITS = (12, 15)
RIGHT_BITS = (13, 10)
SLAB_SIZE = 8
OLD_T = 95_813_633
N = 16_384
SCHEMA = "mollu/batch-144/bin-local-affine-grid/v1"
MODEL_SCOPE = "exact integer accumulation against the pinned binary64 scores"
LOCAL_FORMULA = "beta=word>>37, center=64*beta+32, theta=(rounded_g-center)/32"
APPROXIMATION = "c0=b0+b2/2; c1=b1+3*b3/4"
SOURCES = (
    Path(__file__).resolve(),
    TABLE,
    PRIOR,
    ROOT / "requirements.txt",
    ROOT / "experiments/stories_bin_local_grid.py",
    ROOT / "experiments/stories_nibble_table_fold.py",
    ROOT / "experiments/stories_modular_attention.py",
    ROOT / "experiments/stories_two_token_lut.py",
    ROOT / "experiments/stories_two_token_rank.py",
    ROOT / "experiments/stories_first_layer_fit.py",
    ROOT / "experiments/capture_stories_ffn.py",
    ROOT / "benchmarks/batch-089-two-token-lut.json",
)


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def source_hashes():
    return {str(path.relative_to(ROOT)): sha(path) for path in SOURCES}


def load_table():
    table = json.loads(TABLE.read_bytes())
    if (
        table["schema"],
        table["signed_origin"],
        len(table["table"]),
        table["coefficient_scale"],
    ) != ("mollu/batch-102/fixture/v1", -77, 155, 1 << 17):
        raise ValueError("unexpected original B102 table")
    return table


def max_numerator(max_unary, c0max, c1max):
    mean = (2 * max_unary) << 11
    return 8 * (
        mean + c0max * (2 * max_unary) + c1max * ((2 * max_unary * 32) // (1 << 8) + 1)
    )


def affine_table(rows):
    table = []
    for beta in range(-256, 256):
        raw = rows[beta // 2 + 128]
        center = 64 * beta + 32
        b = [
            Fraction(
                32**k
                * sum(
                    comb(j, k) * raw[j] * 512 ** (3 - j) * center ** (j - k)
                    for j in range(k, 4)
                ),
                1 << 44,
            )
            for k in range(4)
        ]
        c = (b[0] + b[2] / 2, b[1] + 3 * b[3] / 4)
        table.append(
            tuple(
                round(value * (1 << bits))
                for value, bits in zip(c, LEFT_BITS, strict=True)
            )
        )
    return table


def witness(output, reference, bins, errors, words, unary, lut, tokens, feature):
    i, j = tokens
    head_rows = []
    for h in range(8):
        beta = int(bins[h, i, j])
        r = int(errors[h, i, j])
        u, v = int(unary[h, i, feature]), int(unary[h, j, feature])
        weight = u - v, round(Fraction((u - v) * r, 1 << 8))
        c = tuple(map(int, lut[beta + 256]))
        contribution = ((u + v) << 11) + sum(
            a * b for a, b in zip(c, weight, strict=True)
        )
        head_rows.append(
            {
                "gap_word": int(words[h, i, j]),
                "bin": beta,
                "local": r,
                "u": u,
                "v": v,
                "c": c,
                "weights": weight,
                "numerator": contribution,
            }
        )
    if sum(row["numerator"] for row in head_rows) != output:
        raise ValueError("scalar witness disagrees with integer accumulation")
    error = abs(Fraction(output, 1 << DENOMINATOR_BITS) - Fraction(reference))
    return dict(
        tokens=tokens,
        feature=feature,
        target_binary64=reference.hex(),
        numerator=output,
        exact_error=str(error),
        heads=head_rows,
    )


def scan(checkpoint):
    import numpy as np

    from experiments.stories_modular_attention import model_inputs, round_dyadic

    if np.__version__ != "2.3.5" or any(os.environ.get(var) != "1" for var in THREADS):
        raise ValueError("expected pinned single-thread numerical environment")
    src = load_table()
    lut = np.asarray(affine_table(folded_table(src)), dtype=np.int64)
    projected, gates, words = model_inputs(checkpoint)
    if (
        projected.shape != (8, 512, 64)
        or gates.shape != (8, 512, 512)
        or words.shape != gates.shape
    ):
        raise ValueError("wrong full-grid input geometry")
    bins = words >> 37
    if bins.min() < -256 or bins.max() > 255:
        raise ValueError("wrong physical 9-bit bin range")
    nominal_lower = 2 * src["signed_origin"]
    nominal_upper = 2 * (src["signed_origin"] + len(src["table"])) - 1
    if bins.min() < nominal_lower or bins.max() > nominal_upper:
        raise ValueError("nominal bins extend beyond the measured original B102 domain")
    errors = round_dyadic(words, 31) - (64 * bins + 32)
    if errors.min() < -32 or errors.max() > 32:
        raise ValueError("quantized gap escaped positive or negative half-bin boundary")
    rounded = np.rint(np.ldexp(projected, 13))
    if not np.isfinite(rounded).all() or np.max(np.abs(rounded)) >= 1 << 53:
        raise ValueError("projected unary quantization lost exact conversion")
    unary = rounded.astype(np.int64)
    max_unary = int(np.max(np.abs(unary)))
    c0max, c1max = map(int, np.abs(lut).max(axis=0))
    bound = max_numerator(max_unary, c0max, c1max)
    if max(2 * max_unary * 32, bound) >= 1 << 53:
        raise OverflowError(
            "integer intermediates or float conversion may lose exactness"
        )
    mean_u = unary.sum(axis=0)
    mean_basis = projected.sum(axis=0)
    ceil_gate = float(np.nextafter(float(GATE), np.inf))
    floor_gate = float(np.nextafter(float(GATE), -np.inf))
    peak, wrong, border, words_seen = 0.0, 0, 0, 0
    peak_witness, low_witness, high_witness = None, None, None
    max_weights = [0, 0]
    for start in range(0, 512, SLAB_SIZE):
        end = min(start + SLAB_SIZE, 512)
        i = slice(start, end)
        ref = 0.5 * (mean_basis[i, None, :] + mean_basis[None, :, :])
        out = (mean_u[i, None, :] + mean_u[None, :, :]) << 11
        for h in range(8):
            diff = unary[h, i, None, :] - unary[h, None, :, :]
            r = errors[h, i]
            weights = (diff, round_dyadic(diff * r[..., None], 8))
            for k, weight in enumerate(weights):
                max_weights[k] = max(max_weights[k], int(np.abs(weight).max()))
                out += lut[bins[h, i] + 256, k][..., None] * weight
            ref += (gates[h, i, :, None] - 0.5) * (
                projected[h, i, None, :] - projected[h, None, :, :]
            )
        if not np.isfinite(ref).all():
            raise ValueError("nonfinite reference")
        for find_min in (True, False):
            idx = np.argmin(out) if find_min else np.argmax(out)
            a, b, f = map(int, np.unravel_index(idx, out.shape))
            z, y = int(out[a, b, f]), float(ref[a, b, f])
            old = low_witness if find_min else high_witness
            if old is None or (
                z < old["numerator"] if find_min else z > old["numerator"]
            ):
                w = witness(z, y, bins, errors, words, unary, lut, (start + a, b), f)
                if find_min:
                    low_witness = w
                else:
                    high_witness = w
        measured = np.abs(np.ldexp(out.astype(np.float64), -DENOMINATOR_BITS) - ref)
        peak = max(peak, float(np.nextafter(float(measured.max()), np.inf)))
        a, b, f = map(int, np.unravel_index(measured.argmax(), measured.shape))
        z, y = int(out[a, b, f]), float(ref[a, b, f])
        exact = abs(Fraction(z, 1 << DENOMINATOR_BITS) - Fraction(y))
        if peak_witness is None or exact > Fraction(peak_witness["exact_error"]):
            peak_witness = witness(
                z, y, bins, errors, words, unary, lut, (start + a, b), f
            )
        certain = int(np.count_nonzero(measured > ceil_gate))
        borderline = np.argwhere((measured >= floor_gate) & (measured <= ceil_gate))
        for a, b, f in borderline:
            certain += (
                abs(
                    Fraction(int(out[a, b, f]), 1 << DENOMINATOR_BITS)
                    - Fraction(float(ref[a, b, f]))
                )
                > GATE
            )
        border += len(borderline)
        wrong += certain
        words_seen += out.size
    low, high = low_witness["numerator"], high_witness["numerator"]
    if words_seen != 512**2 * 64 or (not wrong) != (Fraction(peak) <= GATE):
        raise ValueError("ordered pair count or complete gate disagrees")
    required = 2 * max(abs(low), abs(high)) + 1
    return {
        "schema": SCHEMA,
        "model": MODEL_SCOPE,
        "local_formula": LOCAL_FORMULA,
        "approximation_formula": APPROXIMATION,
        "denominator_bits": DENOMINATOR_BITS,
        "left_bits": LEFT_BITS,
        "right_bits": RIGHT_BITS,
        "source_sha256": source_hashes(),
        "checkpoint_sha256": sha(checkpoint),
        "numpy": np.__version__,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "threads": {v: os.environ[v] for v in THREADS},
        "binary64_gate": str(GATE),
        "max_outward_error": str(Fraction(peak)),
        "max_outward_error_decimal": peak,
        "exact_peak_witness": peak_witness,
        "wrong_model_words": wrong,
        "border_words_compared_exactly": border,
        "passes_finite_gate": not wrong,
        "ordered_pairs": 512**2,
        "features": 64,
        "output_words": words_seen,
        "nominal_bin_range": [int(bins.min()), int(bins.max())],
        "integer_local_range": [int(errors.min()), int(errors.max())],
        "max_abs_quantized_unary": max_unary,
        "theoretical_numerator_bound": bound,
        "max_abs_table_coefficient": [c0max, c1max],
        "max_abs_weight": max_weights,
        "numerator_range": [low, high],
        "range_witnesses": [low_witness, high_witness],
        "required_centered_modulus": required,
        "minimum_ntt_prime_N16384": modulus_for(required, N),
        "old_t": OLD_T,
        "old_t_contains_range": required <= OLD_T,
        "table_sha256_i64le": sha256(lut.astype("<i8").tobytes()).hexdigest(),
    }


def nearest_even(numerator, bits):
    denominator = 1 << bits
    quotient, remainder = divmod(numerator, denominator)
    return quotient + int(
        2 * remainder > denominator
        or (2 * remainder == denominator and quotient % 2 == 1)
    )


def verify_cubic_table(src):
    """Extend directly from the signed B102 chart for the scalar replay."""
    original = dict(enumerate(src["table"], src["signed_origin"]))
    extended = {}
    for i in range(-128, 128):
        neighbor = i + 128 if i < 0 else i - 128
        if i not in original:
            extended[i] = [-value for value in original[neighbor]]
        else:
            extended[i] = original[i]
            if neighbor in original and any(
                a + b for a, b in zip(original[i], original[neighbor], strict=True)
            ):
                raise ValueError("inconsistent signed B102 chart")
    return extended


def affine_horner(raw, beta):
    """Translate as a polynomial in H by Horner, then substitute H=32 theta."""
    center = 64 * beta + 32
    coeff = [raw[3]]
    for k in (2, 1, 0):
        lifted = [raw[k] * 512 ** (3 - k)] + [0] * len(coeff)
        for i, x in enumerate(coeff):
            lifted[i] += center * x
            lifted[i + 1] += x
        coeff = lifted
    b0, b1, b2, b3 = (coeff[k] << (5 * k) for k in range(4))
    return (
        nearest_even(2 * b0 + b2, 45 - LEFT_BITS[0]),
        nearest_even(4 * b1 + 3 * b3, 46 - LEFT_BITS[1]),
    )


def scalar_error(data, rows, rec):
    tokens = rec["tokens"]
    if len(tokens) != 2 or any(type(i) is not int or not 0 <= i < 512 for i in tokens):
        raise ValueError("wrong witness token pair")
    feature, heads = rec["feature"], rec["heads"]
    if type(feature) is not int or not 0 <= feature < 64 or len(heads) != 8:
        raise ValueError("incomplete feature witness")
    total = 0
    for h in heads:
        word, u, v = (h[k] for k in ("gap_word", "u", "v"))
        if (
            any(type(x) is not int for x in (word, u, v))
            or max(abs(u), abs(v)) > data["max_abs_quantized_unary"]
        ):
            raise ValueError("witness must preserve exact integer ingress")
        beta = word // (1 << 37)
        local = nearest_even(word, 31) - (64 * beta + 32)
        if not data["nominal_bin_range"][0] <= beta <= data["nominal_bin_range"][
            1
        ] or not (
            data["integer_local_range"][0] <= local <= data["integer_local_range"][1]
        ):
            raise ValueError("witness outside the recorded input range")
        a, b = affine_horner(rows[beta // 2], beta)
        w0, w1 = u - v, nearest_even((u - v) * local, 8)
        contribution = ((u + v) << 11) + (a * w0) + (b * w1)
        if (h["bin"], h["local"], h["c"], h["weights"], h["numerator"]) != (
            beta,
            local,
            [a, b],
            [w0, w1],
            contribution,
        ):
            raise ValueError("archived head does not replay from the signed B102 table")
        if abs(w0) > data["max_abs_weight"][0] or abs(w1) > data["max_abs_weight"][1]:
            raise ValueError("archived head exceeds the recorded weight extrema")
        total += contribution
    error = abs(
        Fraction(total, 1 << DENOMINATOR_BITS)
        - Fraction(float.fromhex(rec["target_binary64"]))
    )
    if rec["numerator"] != total or Fraction(rec["exact_error"]) != error:
        raise ValueError(
            "archived centered result or error does not match independent head replay"
        )
    return total, error


def verify(path):
    data = json.loads(path.read_bytes())
    src = load_table()
    old = json.loads(PRIOR.read_bytes())
    if (
        data["schema"] != SCHEMA
        or data["model"] != MODEL_SCOPE
        or data["local_formula"] != LOCAL_FORMULA
        or data["approximation_formula"] != APPROXIMATION
        or data["source_sha256"] != source_hashes()
        or data["checkpoint_sha256"] != src["checkpoint_sha256"]
        or data["checkpoint_sha256"] != old["checkpoint_sha256"]
        or (data["ordered_pairs"], data["features"], data["output_words"])
        != (512**2, 64, 512**2 * 64)
        or (data["denominator_bits"], data["left_bits"], data["right_bits"])
        != (DENOMINATOR_BITS, list(LEFT_BITS), list(RIGHT_BITS))
        or data["binary64_gate"] != str(GATE)
        or data["numpy"] != "2.3.5"
        or data["threads"] != {var: "1" for var in THREADS}
        or data["old_t"] != OLD_T
    ):
        raise ValueError("detached exact affine profile or receipt")
    bounds = (data["nominal_bin_range"], data["integer_local_range"])
    table_end = src["signed_origin"] + len(src["table"]) - 1
    for (a, b), (lo, hi) in zip(
        bounds, ((2 * src["signed_origin"], 2 * table_end + 1), (-32, 32)), strict=True
    ):
        if type(a) is not int or type(b) is not int or not lo <= a <= b <= hi:
            raise ValueError("unadmitted bin or gap range")
    rows = verify_cubic_table(src)
    table = [affine_horner(rows[beta // 2], beta) for beta in range(-256, 256)]
    digest = sha256(
        b"".join(pack("<q", coefficient) for row in table for coefficient in row)
    ).hexdigest()
    c_max = [
        max(abs(coefficient) for coefficient in column)
        for column in zip(*table, strict=True)
    ]
    if (
        data["table_sha256_i64le"] != digest
        or data["max_abs_table_coefficient"] != c_max
    ):
        raise ValueError("affine table does not match exact Horner translation")
    u_max = data["max_abs_quantized_unary"]
    bound = max_numerator(u_max, *c_max)
    if (
        type(u_max) is not int
        or not 0 < u_max < 1 << 53
        or data["theoretical_numerator_bound"] != bound
        or bound >= 1 << 53
    ):
        raise ValueError("invalid exact-accumulation bound")
    for got, limit in zip(
        data["max_abs_weight"], (2 * u_max, (2 * u_max * 32) // 256 + 1), strict=True
    ):
        if type(got) is not int or not 0 <= got <= limit:
            raise ValueError("invalid recorded weight maximum")
    z, error = scalar_error(data, rows, data["exact_peak_witness"])
    lo, hi = (scalar_error(data, rows, w)[0] for w in data["range_witnesses"])
    if [lo, hi] != data["numerator_range"] or not -bound <= lo <= z <= hi <= bound:
        raise ValueError("archive disagrees with exact centered extrema")
    outward = nextafter(float(error), inf)
    if (
        Fraction(outward) != Fraction(data["max_outward_error"])
        or data["max_outward_error_decimal"] != outward
    ):
        raise ValueError("invalid outward enclosure of exact peak witness")
    passed = Fraction(outward) <= GATE
    wrong = data["wrong_model_words"]
    border = data["border_words_compared_exactly"]
    if (
        type(wrong) is not int
        or type(border) is not int
        or any(not 0 <= count <= data["output_words"] for count in (wrong, border))
        or (wrong == 0) != passed
        or passed != data["passes_finite_gate"]
    ):
        raise ValueError("threshold count contradicts the witnessed maximum")
    required = 2 * max(-lo, hi) + 1
    stride = 2 * N
    first_prime = ((required - 2) // stride + 1) * stride + 1
    while not prime64(first_prime):
        first_prime += stride
    if (
        required != data["required_centered_modulus"]
        or (required <= OLD_T) != data["old_t_contains_range"]
        or first_prime != data["minimum_ntt_prime_N16384"]
    ):
        raise ValueError("incorrect centered width or first splitting prime")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--checkpoint", type=Path, help="scan every finite model output")
    mode.add_argument(
        "--verify",
        type=Path,
        nargs="?",
        const=RECEIPT,
        help="replay the archived exact witnesses",
    )
    args = cli.parse_args()
    if args.verify is None:
        print(
            json.dumps(scan(args.checkpoint), sort_keys=True, indent=2, allow_nan=False)
        )
    else:
        verify(args.verify)
        print(
            "Batch 144 exact affine witnesses, source bindings and centered ranges verified"
        )
