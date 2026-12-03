"""Check sparse-lift multiplication on valid masked ciphertexts with exact arithmetic."""

import argparse
import json
import random
from collections import defaultdict
from fractions import Fraction
from hashlib import sha256
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "benchmarks/batch-109-modular-value-fixture.json"
LOOKUP = ROOT / "benchmarks/batch-102-categorical-cubic-fixture.json"
REPORT = ROOT / "benchmarks/batch-111-guarded-lift-exact.json"
RING_DEGREE = 2048
TORUS = 2**64
PLAINTEXT_MODULUS = 2**59


def nearest(word, denominator):
    """Use the half-open centered cell [-1/2, 1/2)."""
    return (2 * word + denominator) // (2 * denominator)


def ring_add(left, right, scale=1):
    result = dict(left)
    for index, value in right.items():
        result[index] = result.get(index, 0) + scale * value
    return {index: value for index, value in result.items() if value}


def ring_mul(left, right):
    result = defaultdict(int)
    for i, a in left.items():
        for j, b in right.items():
            index = i + j
            sign = 1 if index < RING_DEGREE else -1
            result[index % RING_DEGREE] += sign * a * b
    return {index: value for index, value in result.items() if value}


def digit_mul(left, right):
    """Multiply over Z[X]/(X^N+1) and truncate the digit degree."""
    digit_count = len(left)
    result = [defaultdict(int) for _ in range(digit_count)]
    for i, coeff_a in enumerate(left):
        for j, coeff_b in enumerate(right[:digit_count - i]):
            for index, value in ring_mul(coeff_a, coeff_b).items():
                result[i + j][index] += value
    return [{index: value for index, value in part.items() if value} for part in result]


def coordinate_basis(coords, radix, top):
    result = []
    for i, coeff in enumerate(coords):
        cell = radix if i < len(coords) - 1 else top
        previous = coords[i - 1] if i else {}
        result.append(ring_add({j: cell * v for j, v in coeff.items()}, previous, -1))
    return result


def round_product_components(product, radix, top):
    """Return a tensor to the torus without relinearizing its secret."""
    output = []
    for component in product:
        coords = []
        previous = {}
        for i, coeff in enumerate(component):
            divisor = radix if i < len(component) - 1 else top
            quotients = {}
            for j, value in ring_add(coeff, previous).items():
                quotients[j], remainder = divmod(value, divisor)
                if remainder:
                    raise ValueError("The product escaped the integral lattice-coordinate tensor")
            coords.append({j: nearest(v, TORUS) % TORUS for j, v in quotients.items()})
            previous = quotients
        output.append(coordinate_basis(coords, radix, top))
    return output


def greedy_lift(polynomial, radix, top):
    result = [part.copy() for part in polynomial]
    for i, coeff in enumerate(result):
        cell = radix if i < len(result) - 1 else top
        carry = {j: TORUS * nearest(v, cell * TORUS) for j, v in coeff.items()}
        result[i] = ring_add(coeff, carry, -cell)
        if i < len(result) - 1:
            result[i + 1] = ring_add(result[i + 1], carry)
    return result


def phase(ciphertext, secret):
    result = [{} for _ in ciphertext[0]]
    for component in reversed(ciphertext):
        result = [ring_add(ring_mul(a, secret), b) for a, b in zip(result, component)]
    return result


def round_phase(lift, denominator):
    result = [{index: nearest(value, denominator) for index, value in coeff.items()} for coeff in lift]
    return [{index: value for index, value in coeff.items() if value} for coeff in result]


def evaluate_digits(coefficients, radix):
    """Decode one polynomial over Z/pZ in the X basis."""
    result = {}
    for coeff in reversed(coefficients):
        result = ring_add(coeff, result, radix)
        result = {index: value % PLAINTEXT_MODULUS for index, value in result.items() if value % PLAINTEXT_MODULUS}
    return result


def sparse_leaf(word, mask, secret, radix, top, planes):
    body = []
    for i, part in enumerate(mask):
        divisor = min(radix ** (i + 1), PLAINTEXT_MODULUS)
        message = {0: word * (TORUS // divisor)} if i < planes else {}
        uncentered = ring_add(message, ring_mul(part, secret), -1)
        centered = {j: x - TORUS * nearest(x, TORUS) for j, x in uncentered.items()}
        body.append({j: x for j, x in centered.items() if x})
    ciphertext = tuple(coordinate_basis(component, radix, top) for component in (body, mask))
    if any(greedy_lift(component, radix, top) != component for component in ciphertext):
        raise ValueError("The witness escaped a greedy short-lift cell")
    return ciphertext


def witness(m, n, radix, digit_count, planes, carry):
    top = PLAINTEXT_MODULUS // (radix ** (digit_count - 1))
    # This is a supported long-key shape. All set bits are in the unblocked tail.
    secret = dict.fromkeys(range(630, 630 + 2 * carry), 1)
    m_mask = [{1: 2**32}] + [{} for _ in range(digit_count - 1)]
    # Negacyclic extraction changes the sign of the selected first-plane coefficients.
    n_mask = [{RING_DEGREE - j: 1 - TORUS // 2 for j in secret}] + [{} for _ in range(digit_count - 1)]
    left = sparse_leaf(m, m_mask, secret, radix, top, planes)
    right = sparse_leaf(n, n_mask, secret, radix, top, planes)
    left_phase, right_phase = (phase(ct, secret) for ct in (left, right))
    left_digits, right_digits = (round_phase(value, TORUS) for value in (left_phase, right_phase))
    if evaluate_digits(left_digits, radix) != {0: m % PLAINTEXT_MODULUS} or evaluate_digits(right_digits, radix) != {0: n % PLAINTEXT_MODULUS}:
        raise ValueError("A leaf failed exact decoding before multiplication")

    cross_left, cross_right = digit_mul(left[0], right[1]), digit_mul(left[1], right[0])
    product = (digit_mul(left[0], right[0]), [ring_add(a, b) for a, b in zip(cross_left, cross_right)], digit_mul(left[1], right[1]))
    product_lift = phase(product, secret)
    reference_lift = digit_mul(left_digits, right_digits)
    decoded = evaluate_digits(round_phase(product_lift, TORUS**2), radix)
    rounded_lift = phase(round_product_components(product, radix, top), secret)
    rounded = evaluate_digits(round_phase(rounded_lift, TORUS), radix)
    if rounded != decoded:
        raise ValueError("The quadratic torus return changed the reproducible failure or guard")
    error = [Fraction(a.get(0, 0), TORUS**2) - b.get(0, 0) for a, b in zip(product_lift, reference_lift)]
    return {
        "radix": radix,
        "planes": planes,
        "secret_weight": len(secret),
        "constant_phase_m": [str(Fraction(digit.get(0, 0), TORUS)) for digit in left_phase],
        "constant_phase_n": [str(Fraction(digit.get(0, 0), TORUS)) for digit in right_phase],
        "product_constant_error": [str(x) for x in error],
        "residue_difference": (decoded.get(0, 0) - m * n) % PLAINTEXT_MODULUS,
        "nonconstant_decoded_coefficients": sum(index != 0 for index in decoded),
        "nonzero_quadratic_mask": any(product[2]),
    }


def scalar_mul(left, right):
    return [sum(left[i] * right[j - i] for i in range(j + 1)) for j in range(len(left))]


def scalar_basis(values, radix, top):
    coords = [{0: value} if value else {} for value in values]
    return [coeff.get(0, 0) for coeff in coordinate_basis(coords, radix, top)]


def fused_product(left, right, radix, top):
    convolved = scalar_mul(left, right)
    result = [radix * convolved[j] - (convolved[j - 1] if j else 0) for j in range(len(left) - 1)]
    cross_top = left[0] * right[-1] + left[-1] * right[0]
    result.append(radix * cross_top + (radix // top) * (radix * (convolved[-1] - cross_top) - convolved[-2]))
    return result


def check_coordinate_identities():
    rng = random.Random(111021)
    product_checks = 0
    shift_checks = 0
    scalar_shift_checks = 0
    for bits in (9, 10, 15, 17):
        radix, count = 2**bits, (59 + bits - 1) // bits
        top = PLAINTEXT_MODULUS // (radix ** (count - 1))
        for _ in range(128):
            left = [rng.randrange(-TORUS // 2, TORUS // 2) for _ in range(count)]
            right = [rng.randrange(-TORUS // 2, TORUS // 2) for _ in range(count)]
            lifted = scalar_mul(scalar_basis(left, radix, top), scalar_basis(right, radix, top))
            result = fused_product(left, right, radix, top)
            if scalar_basis(result, radix, top) != lifted:
                raise ValueError("Fusing the coordinate map changed the chosen lifted product")
            if any(nearest(x % TORUS**2, TORUS) % TORUS != nearest(x, TORUS) % TORUS for x in result):
                raise ValueError("A modular intermediate changed the rounded torus word")
            shifted = [0, *left[:-1]]
            shifted[-1] *= radix // top
            if scalar_basis(shifted, radix, top) != [0, *scalar_basis(left, radix, top)[:-1]]:
                raise ValueError("Digit multiplication by B did not commute with the coordinate shift")
            product_checks += 1
            scalar_shift_checks += 1
        for skip in range(count):
            for _ in range(32):
                short = [rng.randrange(-TORUS // 2, TORUS // 2) for _ in range(count - skip)]
                if scalar_basis([0] * skip + short, radix, top) != [0] * skip + scalar_basis(short, radix, top):
                    raise ValueError("Extending a shorter modulus did not commute with the digit shift")
                shift_checks += 1
    return product_checks, shift_checks, scalar_shift_checks


def asymmetric_envelope(table, origin, radix):
    """Conservative signed gap/address range with the fixed B107 rounding."""
    result = [{"magnitude": 0}, {"magnitude": 0}]
    for gap in range(-9386, 9387):
        hi = (gap + radix // 2) // radix
        lo = gap - radix * hi
        first_bin = ((2 * gap - 1) // 32 - 10) // 8
        last_bin = ((2 * gap + 1) // 32 + 10) // 8
        for cell in range(first_bin, last_bin + 1):
            a3 = table[cell - origin][-1]
            for i, digit in enumerate((lo, hi)):
                if abs(a3 * digit) > result[i]["magnitude"]:
                    result[i] = {"magnitude": abs(a3 * digit), "signed_digit": digit, "a3": a3, "gap": gap, "table_bin": cell}
    return {"radix": radix, "digit_envelopes": result}


def signed_lookup_table(lookup):
    period = RING_DEGREE // 16
    rows = {}
    for index, raw in enumerate(lookup["table"], lookup["signed_origin"]):
        sign = -1 if (index // period) % 2 else 1
        row = tuple(sign * coefficient for coefficient in raw)
        position = index % period
        if position in rows and rows[position] != row:
            raise ValueError("The public table is inconsistent across negacyclic wraps")
        rows[position] = row
    if len(rows) != period:
        raise ValueError("The public table lacks a complete period")
    return rows


def guarded_cubic_record(lookup):
    """Compare exact signed truncation and the next possible value handoff."""
    scale, radix, planes = 512, 1024, 6
    rows = signed_lookup_table(lookup)
    words = {row["label"]: row["gap_word"] for row in lookup["probes"]}
    words["witness:5:113:0"] = 126909080447
    roster = ("witness:5:113:0", "model:259:421:2", "model:169:160:0", "model:416:457:1",
              "edge:-1024:1", "limit:4864")

    def signed_row(address):
        bin_index = address // 8
        sign = -1 if (bin_index // len(rows)) % 2 else 1
        return tuple(sign * coefficient for coefficient in rows[bin_index % len(rows)])

    def gap_power_digits(label):
        gap = round(Fraction(words[label], 2**31))
        powers = [(1,)]
        for exponent, width in enumerate((2, 3, 5), start=1):
            remaining = gap**exponent
            digits = []
            for _ in range(width):
                digit = (remaining + radix // 2) % radix - radix // 2
                digits.append(digit)
                remaining = (remaining - digit) // radix
            if remaining:
                raise ValueError("The balanced power digits exceed the declared arity")
            powers.append(tuple(digits))
        return gap, powers

    def cells(coefficients, powers, cuts):
        residuals = [Fraction(0) for _ in range(planes)]
        for index, (coefficient, digits) in enumerate(zip(coefficients, powers, strict=True)):
            cut = cuts[index // 2]
            for offset, digit in enumerate(digits[:planes - cut]):
                residuals[cut + offset] -= Fraction(scale**(3-index) * coefficient * digit, radix**cut)
        return residuals

    guarded_powers = [gap_power_digits(label)[1] for label in roster]
    maximum = max(abs(e) for powers in guarded_powers for row in rows.values() for e in cells(row, powers, (5, 4)))
    if maximum != Fraction(1, 128):
        raise ValueError("The guarded layout's exact noiseless test envelope changed")
    failures = []
    for label, address, cuts, expected_difference in (
        ("model:259:421:2", 579, (4, 4), -8796093022208),
        ("model:416:457:1", -118, (5, 3), -1100585369600),
    ):
        if abs(address - words[label] // (2**35)) > 10:
            raise ValueError("The shorter-window witness is outside the address contract")
        g, powers = gap_power_digits(label)
        deltas = cells(signed_row(address), powers, cuts)
        correction = sum(nearest(e.numerator, e.denominator) * radix**j for j, e in enumerate(deltas))
        if correction != expected_difference:
            raise ValueError("The shorter-window witness no longer produces its wrong residue")
        failures.append({"fixture": label, "gap_integer": g, "address": address, "cutoffs": list(cuts),
                         "digit_residuals": [str(e) for e in deltas], "residue_difference": correction})

    label, address = "witness:5:113:0", 1
    g, _ = gap_power_digits(label)
    even = [sum(scale**(3-j) * a * g**j for j, a in enumerate(signed_row(address + i)))
            for i in range(RING_DEGREE // 2)]
    cross_term = -even[-1]
    if not all(x % PLAINTEXT_MODULUS for x in even) or cross_term != 506200431352:
        raise ValueError("The uncancelled multiplication cross term changed")
    return {
        "exact_noiseless_guard_envelope": str(maximum),
        "scope": "even coefficients over all folded table rows at the six frozen gaps",
        "one_less_plane_witnesses": failures,
        "ordinary_value_product_witness": {"fixture": label, "gap_integer": g, "address": address,
                                           "nonzero_even_coefficients": len(even), "value_monomial_degree": 2,
                                           "desired_coefficient_zero": 0, "actual_coefficient_zero": cross_term},
    }


def asymmetric_tail_record(fixture):
    raw = LOOKUP.read_bytes()
    lookup = json.loads(raw)
    if fixture["b102_sha256"] != sha256(raw).hexdigest():
        raise ValueError("The signed table is detached from the modular held-out fixture")
    envelopes = [asymmetric_envelope(lookup["table"], lookup["signed_origin"], b) for b in (2**15, 2**10)]
    case = next(row for row in fixture["cases"][1] if row["tokens"] == [490, 505])
    m, n = case["coefficients"][3][-1], case["gaps"][3]
    if (m, n) != (-2335, -315):
        raise ValueError("The held-out asymmetric witness changed")
    return {
        "lookup_sha256": sha256(raw).hexdigest(),
        "conditional_envelopes": envelopes,
        "held_out_2_plane_witness": {
            "draw": 1, "tokens": [490, 505], "head": 3, "a3": m, "gap": n, "radix": 2**10, "retained_planes": 2,
            "omitted_digit_error": str(Fraction(-m * n, 2**20)),
            "residue_difference": -2**20,
        },
        "guarded_cubic": guarded_cubic_record(lookup),
    }


def audit():
    raw = FIXTURE.read_bytes()
    fixture = json.loads(raw)
    case = fixture["cases"][1][8]
    m, n = case["coefficients"][0][-1], case["gaps"][0]
    if (case["tokens"], m, n) != ([59, 218], -2648, 59):
        raise ValueError("The frozen held-out row changed")
    rows = [
        witness(m, n, 2**15, 4, 2, 7),
        witness(m, n, 2**15, 4, 3, 7),
        witness(m, n, 2**10, 6, 3, 203),
        witness(m, n, 2**10, 6, 4, 203),
    ]
    if [row["residue_difference"] for row in rows] != [2**30, 0, 2**30, 0]:
        raise ValueError("A frozen counterexample or guarded control changed")
    if any(not row["nonzero_quadratic_mask"] for row in rows) or any(rows[i]["nonconstant_decoded_coefficients"] for i in (1, 3)):
        raise ValueError("Witness masks or complete guarded output changed")
    product_checks, shift_checks, scalar_shift_checks = check_coordinate_identities()
    return {
        "schema": "mollu/batch-111/guarded-lift-exact/v1",
        "fixture_sha256": sha256(raw).hexdigest(),
        "ring_degree": RING_DEGREE,
        "plaintext_modulus": str(PLAINTEXT_MODULUS),
        "torus_modulus": str(TORUS),
        "held_out_row": {"draw": 1, "tokens": [59, 218], "head": 0, "a3": m, "gap": n},
        "rows": rows,
        "coordinate_products_checked": product_checks,
        "zero_low_plane_injections_checked": shift_checks,
        "scalar_coordinate_shifts_checked": scalar_shift_checks,
        "asymmetric_operand": asymmetric_tail_record(fixture),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="require exact equality with the frozen archive")
    args = parser.parse_args()
    result = audit()
    if args.verify:
        if result != json.loads(REPORT.read_bytes()):
            raise SystemExit("Guarded-lift exact archive differs")
        print("Guarded-lift exact archive verified")
    else:
        print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
