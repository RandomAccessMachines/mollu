"""Replay exact parity factoring and source-level CKKS charges for Batch 095."""

import argparse
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import struct


B089_DIGEST = "ee141d28af6e5ed90ccf189c2a3fdeb7988f32cfaa1b3eb0babe30bda4068ece"
RING_DEGREE = 32768
INPUT_LEVEL = 19
VALUE_OUTPUT_LEVEL = 12


def odd_factor(coefficients):
    """Find R with x R(T_2(x)) = P(x) in the Chebyshev basis."""
    if len(coefficients) != 48 or any(coefficients[::2]):
        raise ValueError("expected the archived odd degree-47 coefficients")

    reduced = [Fraction(0)] * 24
    for j, coefficient in enumerate(coefficients[1::2]):
        for i in range(j + 1):
            reduced[i] += coefficient * (-1) ** (j - i) * (2 if i else 1)

    reconstructed = [Fraction(0)] * 48
    reconstructed[1] = reduced[0]
    for i, coefficient in enumerate(reduced[1:], start=1):
        reconstructed[2 * i - 1] += coefficient / 2
        reconstructed[2 * i + 1] += coefficient / 2
    if reconstructed != coefficients:
        raise ValueError("parity factor changed the archived polynomial")
    return reduced


def divide_by_t8(coefficients):
    """Divide a rational Chebyshev polynomial by T_8."""
    remainder = coefficients.copy()
    quotient = [Fraction(0)] * (len(remainder) - 8)
    for i in reversed(range(8, len(remainder))):
        coefficient = remainder[i]
        if i == 8:
            quotient[0] = coefficient
        else:
            quotient[i - 8] = 2 * coefficient
            remainder[abs(i - 16)] -= coefficient
        remainder[i] = Fraction(0)
    return quotient, remainder[:8]


def multiply_by_t8(coefficients):
    result = [Fraction(0)] * (len(coefficients) + 8)
    for i, coefficient in enumerate(coefficients):
        result[i + 8] += coefficient / 2
        result[abs(i - 8)] += coefficient / 2
    return result


def exact_blocks(reduced):
    first_quotient, b0 = divide_by_t8(reduced)
    b2, b1 = divide_by_t8(first_quotient)
    reconstructed = b2
    for block in (b1, b0):
        reconstructed = multiply_by_t8(reconstructed)
        for i, coefficient in enumerate(block):
            reconstructed[i] += coefficient
    if reconstructed != reduced:
        raise ValueError("T_8 division changed the parity factor")
    return b0, b1, b2


def coefficient_metrics(rows):
    def error(row):
        return sum(abs(q - Fraction(float(q))) for q in row)

    return {
        "max_exact_coefficient_l1": str(max(sum(map(abs, row)) for row in rows)),
        "max_exact_binary64_rounding_l1": str(max(map(error, rows))),
        "coefficients_binary64": [list(map(float, row)) for row in rows],
    }


def optimal_split(degree):
    """Return the pinned bignum.OptimalSplit result as a log block width."""
    bit_length = degree.bit_length()
    half = bit_length // 2
    small = (1 << half) + (1 << (bit_length - half)) + bit_length - half - 3
    large = (1 << (half + 1)) + (1 << (bit_length - half - 1)) + bit_length - half - 4
    return half + (small > large)


def power_split(degree):
    if degree & (degree - 1) == 0:
        return degree // 2, degree // 2
    pivot = 1 << ((degree - 1).bit_length() - 1)
    return pivot - 1, degree + 1 - pivot


@dataclass(frozen=True)
class Layer:
    degree: int
    level: int
    ciphertext_degree: int = 1


def stock_leaves(degree, max_degree, leading, level, log_split):
    """Reproduce the shape and target levels of the pinned PS simulation."""
    width = 1 << log_split
    if degree < width:
        if leading and log_split > 1:
            threshold = (1 << max_degree.bit_length()) - (width // 2)
            if max_degree > threshold:
                return stock_leaves(degree, max_degree, leading, level, optimal_split(degree))
        return [Layer(degree, level)]

    giant = width
    while giant <= degree // 2:
        giant *= 2
    remainder_max = giant - 1 if max_degree == degree else max_degree - (degree - giant + 1)
    return stock_leaves(giant - 1, remainder_max, False, level, log_split) + stock_leaves(
        degree - giant, max_degree, leading, level + 1, log_split
    )


def stock_ps(degree, input_level, odd):
    """Charge eager Chebyshev power relins and lazy giant-step relins separately."""
    powers = {1: input_level}
    products, relins = [], []

    def gen(n):
        if n not in powers:
            a, b = power_split(n)
            level = min(gen(a), gen(b))
            products.append((f"T{n}", level))
            relins.append((f"T{n}", level))
            powers[n] = level - 1
            if a != b:
                gen(abs(a - b))
        return powers[n]

    log_split = optimal_split(degree)
    depth_without_last_drop = degree.bit_length() - 1
    gen(1 << depth_without_last_drop)
    for i in reversed(range(3, 1 << log_split)):
        if not odd or i % 2 == 1:
            gen(i)

    leaves = stock_leaves(degree, degree, True, input_level - depth_without_last_drop, log_split)
    for leaf in leaves:
        indices = range(1, leaf.degree + 1, 2 if odd else 1)
        if any(powers[i] < leaf.level for i in indices):
            raise ValueError("baby step exceeded a live Chebyshev power")
    coefficients = sum((leaf.degree + 1) // 2 if odd else leaf.degree for leaf in leaves)
    layers = leaves.copy()
    while len(layers) > 1:
        merged = []
        i = 0
        while i < len(layers):
            a = layers[i]
            if i == len(layers) - 1:
                merged.append(Layer(merged[-1].degree, a.level, a.ciphertext_degree))
                i += 1
                continue
            b = layers[i + 1]
            if a.degree != b.degree:
                merged.append(a)
                i += 1
                continue
            giant = 1 << a.degree.bit_length()
            if b.ciphertext_degree == 2:
                relins.append((f"giant T{giant} right operand", b.level))
            level = min(b.level - 1, powers[giant])
            products.append((f"giant T{giant}", level))
            merged.append(Layer(2 * giant - 1, min(level, a.level), 2))
            i += 2
        if merged == layers:
            raise ValueError("giant steps failed to merge")
        layers = merged
    end = layers[0]
    if end.ciphertext_degree == 2:
        relins.append(("PS output", end.level))
    return {
        "products": products,
        "relins": relins,
        "coefficient_multiplications": coefficients,
        "leaf_levels": [leaf.level for leaf in leaves],
        "output_level": end.level - 1,
        "block_width": 1 << log_split,
    }


def weighted_words(levels):
    return sum(2 * RING_DEGREE * (level + 1) * (level + 2) for level in levels)


def summarize(products, relins, coefficient_multiplications):
    return {
        "ct_products_including_value": len(products),
        "relinearizations_including_value": len(relins),
        "linear_coefficient_multiplications": coefficient_multiplications,
        "multiplication_source_levels": [[name, level] for name, level in products],
        "relinearization_levels": [[name, level] for name, level in relins],
        "modeled_native_gadget_row_words": weighted_words(level for _, level in relins),
    }


def stock_control(factored):
    degree, level = (23, INPUT_LEVEL - 1) if factored else (47, INPUT_LEVEL)
    plan = stock_ps(degree, level, odd=not factored)
    initial = [("T2(x)", INPUT_LEVEL), ("x times value difference", INPUT_LEVEL)] if factored else []
    if plan["output_level"] != VALUE_OUTPUT_LEVEL + 1:
        raise ValueError("stock evaluator missed the fixed output level")
    final = [("final value product", plan["output_level"])]
    control = summarize(
        initial + plan["products"] + final,
        initial + plan["relins"] + final,
        plan["coefficient_multiplications"],
    )
    return {
        "public_degree": degree,
        "odd_metadata": True,
        "even_metadata": factored,
        "gate_level_after_pow2_and_value_factor": level,
        "gate_output_before_final_value_product": plan["output_level"],
        "block_width": plan["block_width"],
        "baby_block_levels": plan["leaf_levels"],
        **control,
    }


def explicit_control(merge_raw_products):
    level = INPUT_LEVEL
    pre = [("T2(x)", level), ("x times value difference", level)]
    powers = {1: level - 1}
    for n in range(2, 9):
        source = min(powers[n // 2], powers[(n + 1) // 2])
        pre.append((f"T{n}(T2(x))", source))
        powers[n] = source - 1
    y = powers[8]
    y2 = y - 1
    block = min(powers[i] for i in range(1, 8)) - 1
    pre.append(("Y squared", y))
    join = [("block 1 times Y", min(block, y)), ("block 2 times Y squared", min(block, y2))]
    if merge_raw_products and join[0][1] != join[1][1]:
        raise ValueError("raw products have incompatible prefixes")
    after_join = min(l for _, l in join) - 1
    if after_join - 1 != VALUE_OUTPUT_LEVEL:
        raise ValueError("explicit evaluator missed the fixed output level")
    final = [("final value product", after_join)]
    join_relins = [("sum of two raw giant products", join[0][1])] if merge_raw_products else join
    return summarize(pre + join + final, pre + join_relins + final, 3 * 7)


def run(b089):
    evidence = b089.read_bytes()
    if sha256(evidence).hexdigest() != B089_DIGEST:
        raise ValueError("unrecognized Batch 089 receipt")
    archive = json.loads(evidence)
    stock = archive["selected_ckks"]
    coefs = stock["coefficients"]
    coef_bytes = b"".join(struct.pack("<d", v) for row in coefs for v in row)
    if sha256(coef_bytes).hexdigest() != stock["coefficients_sha256_f64le"]:
        raise ValueError("archived coefficient digest did not match")
    reduced = [odd_factor(list(map(Fraction, row))) for row in coefs]
    blocks = [[coefficient for block in exact_blocks(row) for coefficient in block] for row in reduced]
    transforms = {"R_in_chebyshev": coefficient_metrics(reduced), "T8_blocks_flat": coefficient_metrics(blocks)}
    coefficient_error = max(Fraction(row["max_exact_binary64_rounding_l1"]) for row in transforms.values())
    sensitivity = Fraction(611, 200)
    if sensitivity <= archive["max_sum_abs_output_head_sensitivity"]:
        raise ValueError("frozen feature sensitivity did not bound the archived measurement")
    output_error = sensitivity * coefficient_error
    inherited_peak = Fraction(stock["nominal"]["maximum_abs"])
    if inherited_peak + output_error >= Fraction(1, 2000):
        raise ValueError("coefficient conversion exhausted the archived feature gate")

    native, factored = stock_control(False), stock_control(True)
    explicit_eager = explicit_control(False)
    explicit_lazy = explicit_control(True)
    sched = stock["schedule"]
    original_cost = sched["modeled_native_gadget_row_words"]
    if weighted_words(sched["multiplication_q_levels_including_value"]) != original_cost:
        raise ValueError("archived word geometry did not match")
    lookup = archive["selected_table"]["shared_mvb"]
    lookup_words = lookup["optimistic_expanded_br_row_words"] + lookup["public_poly_component_product_words"]
    native_cost = native["modeled_native_gadget_row_words"]
    factored_cost = factored["modeled_native_gadget_row_words"]
    return {
        "schema": "mollu/batch-095/factored-gap-control/v1",
        "b089_receipt_sha256": B089_DIGEST,
        "source_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "lattigo_version_for_source_model": "v6.2.0",
        "degree": RING_DEGREE,
        "input_q_level_after_gap_dot": INPUT_LEVEL,
        "output_q_level_after_value_product": VALUE_OUTPUT_LEVEL,
        "ordinary_successor_q_level": VALUE_OUTPUT_LEVEL - 1,
        "relinearization_family_cap_set_by_ingress_q_level": INPUT_LEVEL + 1,
        "finite_pairs_in_inherited_fit": archive["finite_pairs"],
        "head_rows_checked_exactly": len(coefs),
        "transforms": transforms,
        "inherited_finite_peak": float(inherited_peak),
        "finite_feature_sensitivity_upper_for_coefficient_conversion": str(sensitivity),
        "max_exact_feature_perturbation_from_coeff_rounding": str(output_error),
        "max_feature_perturbation_from_coeff_rounding": float(output_error),
        "b089_archived_eager": sched,
        "stock_odd_degree47": native,
        "stock_factored_degree23": factored,
        "explicit_factored_eager": explicit_eager,
        "explicit_factored_merged": explicit_lazy,
        "lookup_words_before_conversion": lookup_words,
        "lookup_over_b095_stock_odd": str(Fraction(lookup_words, native_cost)),
        "factored_stock_over_direct_stock_words": str(Fraction(factored_cost, native_cost)),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--b089", type=Path, required=True)
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    result = run(args.b089)
    if args.verify:
        archived = json.loads(args.verify.read_bytes())
        if result != archived:
            raise ValueError("receipt differs from exact Batch 095 replay")
        print("Batch 095 exact receipt verified")
    else:
        print(json.dumps(result, indent=2, allow_nan=False))
