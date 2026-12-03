"""Instantiate the exact ingress obstruction on the B144 field and fixture."""

from fractions import Fraction
import json
from math import isqrt

from experiments.stories_bin_local_affine_grid import RECEIPT as B144
from experiments.stories_bin_local_affine_native import affine_table
from experiments.stories_nibble_table_fold import B102, B132, digest


def result():
    grid = json.loads(B144.read_bytes())
    fixture = json.loads(B132.read_bytes())
    modulus = grid["old_t"]
    if modulus != 95_813_633 or any(modulus % divisor == 0 for divisor in range(2, isqrt(modulus) + 1)):
        raise ValueError("the frozen plaintext basis must be a field")
    lo, hi = (beta + 256 for beta in grid["nominal_bin_range"])
    row = range(112, 128)
    domain = range(lo, hi + 1)
    if (lo, hi) != (111, 402) or not all(a in domain for a in row):
        raise ValueError("unexpected scalar contract")
    roots = {address % modulus for address in domain if address not in row}
    if len(roots) != len(domain) - len(row) or 112 % modulus in roots or len(roots) <= 256:
        raise ValueError("field roots do not instantiate the depth obstruction")

    source = json.loads(B102.read_bytes())
    table = affine_table(source)
    inverse = pow(256, -1, modulus)
    changed_products = changed_features = 0
    first = None
    for pair in (fixture["warmup"], *fixture["pairs"]):
        discrepancy = [0] * 64
        for head, (word, u, v) in enumerate(zip(pair["gap_words"], pair["u"], pair["v"], strict=True)):
            beta = word >> 37
            gap = round(Fraction(word, 1 << 31))
            local = gap - (64 * beta + 32)
            slope = table[beta + 256][1]
            for f, (a, b) in enumerate(zip(u, v, strict=True)):
                product = (a - b) * local
                exact, residue = round(Fraction(product, 256)), product * inverse % modulus
                changed = exact % modulus != residue
                if changed != (product % 256 != 0):
                    raise ValueError("unexpected modular alias in a nearest-even remainder")
                if changed and first is None:
                    first = {"tokens": pair["tokens"], "head": head, "feature": f, "word": word,
                             "beta": beta, "gap": gap, "local": local, "u": a, "v": b, "slope": slope,
                             "integer_product": product, "rounded_value": exact, "field_inverse_value": residue}
                discrepancy[f] += slope * (residue - exact)
                changed_products += changed
        changed_features += sum(bool(value % modulus) for value in discrepancy)
    if not first or changed_features == 0:
        raise ValueError("no distinct right operand or model feature")

    boundary = []
    for word in (-1, 0):
        beta, gap = word >> 37, round(Fraction(word, 1 << 31))
        local = gap - 64 * beta - 32
        a0, a1 = table[beta + 256]
        difference = 8192
        value = a0 * difference + a1 * round(Fraction(difference * local, 256))
        boundary.append({"word": word, "rounded_gap": gap, "beta": beta, "local": local,
                         "weighted_numerator_f25": value})
    if (boundary[0]["rounded_gap"] != boundary[1]["rounded_gap"] or
            boundary[0]["weighted_numerator_f25"] == boundary[1]["weighted_numerator_f25"]):
        raise ValueError("missing exact boundary ambiguity")
    return {
        "schema": "mollu/batch-146/raw-selector-obstruction/v1",
        "input_sha256": {key: digest(path) for key, path in (("b102", B102), ("b132", B132), ("b144", B144))},
        "modulus": modulus, "trial_division_through": isqrt(modulus),
        "admitted_addresses": [lo, hi], "selector_row": [row.start, row.stop - 1],
        "distinct_off_row_roots": len(roots), "multiplicative_depth_lower_bound": (len(roots) - 1).bit_length(),
        "field_division_changed_head_products": changed_products,
        "field_division_changed_aggregated_features": changed_features,
        "products_checked": (1 + len(fixture["pairs"])) * 8 * 64,
        "aggregate_features_checked": (1 + len(fixture["pairs"])) * 64,
        "first_field_division_witness": first,
        "rounded_gap_collision": {"difference_f13": 8192, "mean": 0, "operands": boundary},
    }


if __name__ == "__main__":
    print(json.dumps(result(), sort_keys=True, indent=2, allow_nan=False))
