"""Full-grid public correctness prescreen for the fixed nominal-bin profiles."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from math import comb, inf, isqrt, nextafter
import os
from pathlib import Path
import platform
from struct import pack
import subprocess

ROOT = Path(__file__).resolve().parents[1]


PROFILES = ((25, (12, 15, 18, 20), (13, 10, 7, 5)),
            (24, (11, 15, 17, 19), (13, 9, 7, 5)))
GATE = Fraction(1, 2000)
THREADS = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")
TABLE = ROOT / "benchmarks/batch-102-categorical-cubic-fixture.json"
WITNESS = ROOT / "benchmarks/batch-129-held-out-witness.json"
FULL_GRID = ROOT / "benchmarks/batch-129-full-grid-r27.json"
RECEIPT = ROOT / "benchmarks/batch-138-bin-local-grid.json"
SOURCES = (
    Path(__file__).resolve(), ROOT / "experiments/stories_modular_attention.py",
    ROOT / "experiments/stories_two_token_lut.py", ROOT / "experiments/stories_two_token_rank.py",
    ROOT / "experiments/stories_first_layer_fit.py", ROOT / "experiments/capture_stories_ffn.py",
    ROOT / "benchmarks/batch-089-two-token-lut.json", ROOT / "requirements.txt", TABLE, WITNESS, FULL_GRID,
)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def source_hashes():
    return {str(p.relative_to(ROOT)): digest(p) for p in SOURCES}


def signed_round(x, bits):
    return round(Fraction(x, 1 << bits))


def local_table(table, left):
    rows = []
    exact = []
    for beta, coefficients in enumerate(table["table"], table["signed_origin"]):
        center = 128 * beta + 64
        numerator = tuple(
            64**k * sum(comb(j, k) * coefficients[j] * 512**(3 - j) * center**(j - k)
                        for j in range(k, 4))
            for k in range(4)
        )
        exact.append(numerator)
        rows.append([signed_round(x, 44 - b) for x, b in zip(numerator, left, strict=True)])
    return rows, exact


def modulus_for(n, degree):
    step = 2 * degree
    p = ((n - 1 + step - 1) // step) * step + 1
    while any(p % d == 0 for d in range(3, isqrt(p) + 1, 2)):
        p += step
    return p


def assessment(n, left, right, table):
    import numpy as np

    if any(a + b != n for a, b in zip(left, right, strict=True)) or right[0] != 13:
        raise ValueError("invalid frozen fraction allocation")
    rows, exact_table = local_table(table, left)
    field_table = np.array(rows, dtype=np.int64)
    return {
        "output_fraction": n, "left_fractional_bits": left, "right_fractional_bits": right,
        "quantized_table_sha256_i64le": sha256(field_table.astype("<i8").tobytes()).hexdigest(),
        "max_abs_local_scalar_coefficient": [
            str(Fraction(max(abs(row[k]) for row in exact_table), 1 << 44)) for k in range(4)
        ],
        "ordered_pairs": 0, "features": 64, "output_words": 0,
        "wrong_model_words": 0, "exact_border_comparisons": 0,
        "max_abs_issued_weight": [0] * 4,
        "numerator_range": [0, 0], "range_witnesses": [None, None],
        "outward_error_binary64": 0.0, "exact_peak_witness": None,
    }, field_table


def verify_witness(record, witness, qwords, unary, coeffs, origin):
    i, j = witness["tokens"]
    f = witness["feature"]
    right = record["right_fractional_bits"]
    mean_shift = record["output_fraction"] - 14
    total = 0
    heads = []
    for h in range(8):
        w, u, v = int(qwords[h, i, j]), int(unary[h, i, f]), int(unary[h, j, f])
        beta = w >> 38
        gap = signed_round(w, 31)
        local = gap - (128 * beta + 64)
        weights = tuple(signed_round((u-v) * local**k, 13 + 6*k - b) for k, b in enumerate(right))
        coefficients = list(map(int, coeffs[beta-origin]))
        mean = (u+v) << mean_shift
        contribution = mean + sum(a*b for a, b in zip(coefficients, weights, strict=True))
        total += contribution
        heads.append({
            "gap_word": w, "u": u, "v": v, "table_bin": beta, "gap_local": local,
            "shifted_coefficients": coefficients, "rounded_right_weights": weights,
            "head_numerator": contribution,
        })
    if total != witness["numerator"]:
        raise ValueError("scalar exact replay disagrees with slab accumulator")
    witness["heads"] = heads


def scan(checkpoint, slab_size):
    import numpy as np
    from experiments.stories_modular_attention import model_inputs, round_dyadic

    if any(os.environ.get(var) != "1" for var in THREADS):
        raise ValueError("run with one worker in each native math backend")
    table = json.loads(TABLE.read_bytes())
    if (table["schema"], table["signed_origin"], len(table["table"]), table["coefficient_scale"]) != (
        "mollu/batch-102/fixture/v1", -77, 155, 1 << 17
    ):
        raise ValueError("unexpected published signed B102 table")
    origin = table["signed_origin"]
    projected, gates, qwords = model_inputs(checkpoint)
    if projected.shape != (8, 512, 64) or gates.shape != (8, 512, 512) or qwords.shape != gates.shape:
        raise ValueError("wrong full-grid input geometry")
    beta = qwords >> 38
    if beta.min() < origin or beta.max() >= origin + len(table["table"]):
        raise ValueError("nominal chart is outside the published signed table")
    errors = round_dyadic(qwords, 31) - (128*beta + 64)
    if errors.min() < -64 or errors.max() > 64:
        raise ValueError("rounded 9-bit gaps do not fit their nominal bin")
    rounded = np.rint(np.ldexp(projected, 13))
    if not np.isfinite(rounded).all() or np.max(np.abs(rounded)) >= 1 << 53:
        raise ValueError("projected unary quantization is not exactly convertible to int64")
    unary = rounded.astype(np.int64)
    max_unary = int(np.max(np.abs(unary)))
    mean_u = unary.sum(axis=0)
    mean_basis = projected.sum(axis=0)
    if 2 * max_unary * 64**3 >= 1 << 62:
        raise OverflowError("integer product or division guard failed")
    entries = [assessment(*profile, table) for profile in PROFILES]
    bound_ceil_gate = float(np.nextafter(float(GATE), np.inf))
    bound_floor_gate = float(np.nextafter(float(GATE), -np.inf))
    for rec, lut in entries:
        max_coeff = np.max(np.abs(lut), axis=0).tolist()
        den = 1 << rec["output_fraction"]
        bound = max_unary << (rec["output_fraction"] - 13)
        for k, (coefficient, bits) in enumerate(zip(max_coeff, rec["right_fractional_bits"], strict=True)):
            shift = 13 + 6*k - bits
            bound += int(coefficient) * ((2 * max_unary * 64**k) // (1 << shift) + 1)
        rec["analytic_numerator_abs_int64_guard"] = 8 * bound
        if 8 * bound >= 1 << 53 or den > 1 << 53:
            raise OverflowError("required exact integer and binary64 conversion range is not guaranteed")

    for start in range(0, 512, slab_size):
        i = slice(start, start+slab_size)
        reference = (mean_basis[i, None, :] + mean_basis[None, :, :]) * 0.5
        mean = mean_u[i, None, :] + mean_u[None, :, :]
        points = [mean << (rec["output_fraction"]-14) for rec, _ in entries]
        for h in range(8):
            left, right = unary[h, i, None, :], unary[h, None, :, :]
            diff = left - right
            reference += (gates[h, i, :, None] - 0.5) * (projected[h, i, None, :] - projected[h, None, :, :])
            bins = beta[h, i] - origin
            local = errors[h, i]
            for k in range(4):
                product = diff if k == 0 else diff * (local**k)[..., None]
                for output, (rec, lut) in zip(points, entries, strict=True):
                    bits = rec["right_fractional_bits"][k]
                    weight = product if k == 0 else round_dyadic(product, 13 + 6*k - bits)
                    rec["max_abs_issued_weight"][k] = max(
                        rec["max_abs_issued_weight"][k], abs(int(weight.min())), abs(int(weight.max()))
                    )
                    output += lut[bins, k][..., None] * weight

        if not np.isfinite(reference).all():
            raise ValueError("reference contains a nonfinite value")
        for output, (rec, lut) in zip(points, entries, strict=True):
            n = rec["output_fraction"]
            for endpoint, index_fn in enumerate((np.argmin, np.argmax)):
                a, b, f = map(int, np.unravel_index(index_fn(output), output.shape))
                val = int(output[a, b, f])
                if rec["range_witnesses"][endpoint] is None or (val < rec["numerator_range"][endpoint] if endpoint == 0 else val > rec["numerator_range"][endpoint]):
                    rec["numerator_range"][endpoint] = val
                    witness = {"tokens": [start+a, b], "feature": f, "numerator": val}
                    verify_witness(rec, witness, qwords, unary, lut, origin)
                    rec["range_witnesses"][endpoint] = witness
            measured = np.abs(np.ldexp(output.astype(np.float64), -n) - reference)
            if not np.isfinite(measured).all():
                raise ValueError("comparison contains a nonfinite value")
            # Integer-to-binary64 conversion and the power-of-two scale are exact.
            # Outward-enclose the only rounded operation in this comparison, the subtraction.
            maximum = float(measured.max())
            outward = float(np.nextafter(maximum, np.inf))
            rec["outward_error_binary64"] = max(rec["outward_error_binary64"], outward)
            a, b, f = map(int, np.unravel_index(measured.argmax(), measured.shape))
            z = int(output[a, b, f])
            y = float(reference[a, b, f])
            exact = abs(Fraction(z, 1 << n) - Fraction(y))
            w = rec["exact_peak_witness"]
            if w is None or exact > Fraction(w["exact_error"]):
                w = {"tokens": [start+a, b], "feature": f, "numerator": z,
                     "target_binary64": y.hex(), "exact_error": str(exact)}
                verify_witness(rec, w, qwords, unary, lut, origin)
                rec["exact_peak_witness"] = w
            certain = int(np.count_nonzero(measured > bound_ceil_gate))
            borderline = np.argwhere((measured >= bound_floor_gate) & (measured <= bound_ceil_gate))
            for a, b, f in borderline:
                certain += abs(Fraction(int(output[a, b, f]), 1 << n) - Fraction(float(reference[a, b, f]))) > GATE
            rec["exact_border_comparisons"] += len(borderline)
            rec["wrong_model_words"] += certain
            rec["ordered_pairs"] += output.shape[0] * output.shape[1]
            rec["output_words"] += output.size

    witness = json.loads(WITNESS.read_bytes())
    a, b = witness["tokens"]
    feat = witness["feature"]
    records = []
    for rec, lut in entries:
        if (rec["ordered_pairs"], rec["output_words"]) != (512**2, 512**2*64):
            raise ValueError("incomplete nominal grid")
        rec["required_centered_modulus"] = 2 * max(map(abs, rec["numerator_range"])) + 1
        rec["minimum_ntt_prime_N16384"] = modulus_for(rec["required_centered_modulus"], 16384)
        rec["max_outward_error"] = str(Fraction(rec.pop("outward_error_binary64")))
        rec["passes_finite_gate"] = Fraction(rec["max_outward_error"]) <= GATE
        if rec["wrong_model_words"] or rec["passes_finite_gate"]:
            if rec["passes_finite_gate"] != (rec["wrong_model_words"] == 0):
                raise ValueError("outward error and rigorous threshold count disagree")
        rec["prior_heldout"] = {"tokens": [a, b], "feature": feat, "target_binary64": witness["target_binary64"]}
        heldout = rec["prior_heldout"]
        numerator = 0
        for h, (old_gap, old_bin, old_u, old_v) in enumerate(witness["heads"]):
            word = int(qwords[h, a, b])
            if (signed_round(word,31), word>>35, int(unary[h, a, feat]), int(unary[h, b, feat])) != (old_gap, old_bin, old_u, old_v):
                raise ValueError("model no longer reproduces archived held-out inputs")
            local = old_gap - (128*(word>>38) + 64)
            coeffs = lut[(word>>38)-origin]
            numerator += (old_u+old_v) << (rec["output_fraction"]-14)
            numerator += sum(int(coefficient)*signed_round((old_u-old_v)*local**k, 13+6*k-right)
                             for k, (coefficient, right) in enumerate(zip(coeffs, rec["right_fractional_bits"], strict=True)))
        heldout["numerator"] = numerator
        heldout["exact_error"] = str(abs(Fraction(numerator, 1 << rec["output_fraction"]) - Fraction(float.fromhex(heldout["target_binary64"]))))
        records.append(rec)
    return {
        "schema": "mollu/batch-138/bin-local-grid/v1",
        "mode": "public model values at deterministic nominal bins",
        "exact_gate": str(GATE), "slab_size": slab_size,
        "source_sha256": source_hashes(),
        "checkout_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "checkpoint_sha256": digest(checkpoint), "python": platform.python_version(), "numpy": np.__version__,
        "platform": platform.platform(), "native_thread_limits": {var: os.environ[var] for var in THREADS},
        "nominal_bin_range": [int(beta.min()), int(beta.max())], "gap_local_range": [int(errors.min()), int(errors.max())],
        "max_abs_quantized_unary": max_unary, "records": records,
    }


def exact_round(numerator, bits):
    """Integer-only tie treatment for archived witnesses, separate from the scanner."""
    denominator = 1 << bits
    quotient, remainder = divmod(numerator, denominator)
    return quotient + int(2 * remainder > denominator or (2 * remainder == denominator and quotient % 2 == 1))


def translated(raw, beta):
    # Evaluate the original signed polynomial in H+center by a polynomial Horner recurrence.
    center = 128 * beta + 64
    polynomial = [raw[3]]
    for k in (2, 1, 0):
        updated = [0] * (len(polynomial) + 1)
        updated[0] = raw[k] * 512**(3-k)
        for j, value in enumerate(polynomial):
            updated[j] += center * value
            updated[j+1] += value
        polynomial = updated
    return [coefficient * 64**k for k, coefficient in enumerate(polynomial)]


def archived_head(profile, table, beta, gap, u, v):
    origin = table["signed_origin"]
    if not origin <= beta < origin + len(table["table"]):
        raise ValueError("witness is outside the signed bin table")
    local = gap - (128 * beta + 64)
    if not -64 <= local <= 64:
        raise ValueError("witness has a different gap and nominal bin")
    exact = translated(table["table"][beta-origin], beta)
    a = [exact_round(x, 44-b) for x, b in zip(exact, profile["left_fractional_bits"], strict=True)]
    w = [exact_round((u-v) * local**k, 13+6*k-b) for k, b in enumerate(profile["right_fractional_bits"])]
    value = ((u+v) << (profile["output_fraction"]-14)) + sum(x*y for x, y in zip(a, w, strict=True))
    return local, a, w, value


def validate_witness(profile, table, witness):
    if len(witness["tokens"]) != 2 or any(type(x) is not int or not 0 <= x < 512 for x in witness["tokens"]):
        raise ValueError("wrong witness token pair")
    if not 0 <= witness["feature"] < 64 or len(witness["heads"]) != 8:
        raise ValueError("incomplete feature witness")
    total = 0
    for head in witness["heads"]:
        word, u, v = (head[k] for k in ("gap_word", "u", "v"))
        if any(type(x) is not int for x in (word, u, v)):
            raise ValueError("a witness must preserve exact integer ingress")
        beta, gap = word // (1 << 38), exact_round(word, 31)
        local, a, w, value = archived_head(profile, table, beta, gap, u, v)
        if (head["table_bin"], head["gap_local"], head["shifted_coefficients"],
                head["rounded_right_weights"], head["head_numerator"]) != (beta, local, a, w, value):
            raise ValueError("archived head does not replay from the published table")
        total += value
    if total != witness["numerator"]:
        raise ValueError("archived centered numerator does not match its head fold")
    return total


def validate_receipt(path):
    table, data, old_witness, previous = (json.loads(p.read_bytes()) for p in (TABLE, path, WITNESS, FULL_GRID))
    if (data["schema"] != "mollu/batch-138/bin-local-grid/v1" or data["source_sha256"] != source_hashes()
            or data["checkpoint_sha256"] != previous["checkpoint_sha256"]
            or data["checkpoint_sha256"] != table["checkpoint_sha256"]
            or data["exact_gate"] != str(GATE) or any(data["native_thread_limits"].get(k) != "1" for k in THREADS)
            or [row["output_fraction"] for row in data["records"]] != [x[0] for x in PROFILES]):
        raise ValueError("detached finite-grid receipt")
    for profile, (n, left, right) in zip(data["records"], PROFILES, strict=True):
        if (profile["left_fractional_bits"], profile["right_fractional_bits"]) != (list(left), list(right)):
            raise ValueError("unexpected precision intervention")
        if (profile["ordered_pairs"], profile["features"], profile["output_words"]) != (512**2, 64, 512**2*64):
            raise ValueError("incomplete recorded grid")
        rows = [translated(row, beta) for beta, row in enumerate(table["table"], table["signed_origin"])]
        integers = b"".join(pack("<q", exact_round(x, 44-b)) for row in rows for x, b in zip(row, left, strict=True))
        if profile["quantized_table_sha256_i64le"] != sha256(integers).hexdigest():
            raise ValueError("wrong public translated table")
        scalar_max = [str(Fraction(max(abs(row[k]) for row in rows), 1 << 44)) for k in range(4)]
        if scalar_max != profile["max_abs_local_scalar_coefficient"]:
            raise ValueError("wrong local coefficient maxima")
        peak = profile["exact_peak_witness"]
        z = validate_witness(profile, table, peak)
        error = abs(Fraction(z, 1 << n) - Fraction(float.fromhex(peak["target_binary64"])))
        outward = Fraction(nextafter(float(error), inf))
        if error != Fraction(peak["exact_error"]) or outward != Fraction(profile["max_outward_error"]):
            raise ValueError("incorrect exact error or outward rounding for the recorded maximum")
        if not 0 <= profile["wrong_model_words"] <= profile["output_words"] or profile["passes_finite_gate"] != (outward <= GATE):
            raise ValueError("wrong finite-model gate")
        if (profile["wrong_model_words"] != 0) != (error > GATE):
            raise ValueError("threshold count contradicts the witnessed maximum")
        lower, upper = [validate_witness(profile, table, w) for w in profile["range_witnesses"]]
        if [lower, upper] != profile["numerator_range"] or not lower <= z <= upper:
            raise ValueError("centered width contradicts the recorded extrema")
        required = 2 * max(-lower, upper) + 1
        if (profile["required_centered_modulus"] != required
                or profile["minimum_ntt_prime_N16384"] != modulus_for(required, 16384)):
            raise ValueError("wrong minimum centered modulus or NTT-compatible prime")
        heldout = profile["prior_heldout"]
        if any(heldout[k] != old_witness[k] for k in ("tokens", "feature", "target_binary64")):
            raise ValueError("detached older held-out witness")
        old = sum(archived_head(profile, table, nominal // 8, gap, u, v)[3]
                  for gap, nominal, u, v in old_witness["heads"])
        old_error = abs(Fraction(old, 1 << n) - Fraction(float.fromhex(old_witness["target_binary64"])))
        if old != heldout["numerator"] or old_error != Fraction(heldout["exact_error"]):
            raise ValueError("prior held-out numerical result disagrees")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--checkpoint", type=Path, help="rescan the entire finite model")
    mode.add_argument("--verify", type=Path, nargs="?", const=RECEIPT, help="validate the archived exact witnesses and receipt bindings")
    parser.add_argument("--slab-size", type=int, default=8)
    args = parser.parse_args()
    if not 1 <= args.slab_size <= 16:
        parser.error("slabs must have 1–16 left tokens")
    if args.verify is None:
        print(json.dumps(scan(args.checkpoint, args.slab_size), sort_keys=True, indent=2, allow_nan=False))
    else:
        validate_receipt(args.verify)
        print("Batch 138 archived witnesses, source bindings, and centered ranges verified")
