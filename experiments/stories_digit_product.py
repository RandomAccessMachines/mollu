"""Replay the direct and prepared-GGSW digit products without invoking a secret key."""

import argparse
import json
import math
from pathlib import Path
from statistics import median

from experiments.stories_digit_lookup import (
    DEGREE,
    MODULUS_BITS,
    ROOT,
    TORUS,
    cell_bounds,
    centered,
    digest,
    emit,
    replay as replay_lookup,
    torus_word,
)


PROBES = {"witness:5:113:0", "model:273:426:5"}
PLAINTEXT = 1 << MODULUS_BITS
SOURCES = {112: "stories_digit_product_test.go", 114: "stories_asymmetric_digit_product_test.go"}
SOURCE_FIELDS = {112: "product_source_sha256", 114: "asymmetric_product_source_sha256"}
RAW_NAMES = {112: "batch-112-digit-product-raw.json", 114: "batch-114-asymmetric-digit-product-raw.json"}


def nonnegative(value):
    if not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ValueError("expected finite nonnegative value")
    return value


def expected_shapes(bits):
    depth = (MODULUS_BITS+bits-1)//bits
    guard = 3 if bits == 15 else 4
    return ((1, 1), (2, 2), (2, depth), (guard, guard), (depth, depth))


def normalized_cells(digits, denominator_bits):
    return max(abs(int(x)) for x in digits) / (1 << denominator_bits)


def check_direct(row, probe, reading, shape):
    bits = reading["base_bits"]
    depth = (MODULUS_BITS+bits-1)//bits
    a_count, b_count = (min(k+1, depth) for k in shape)
    output_count = min(a_count+b_count-1, depth)
    terms = 4*sum(i+j < output_count for i in range(a_count) for j in range(b_count))
    primes = row["ntt_primes"]
    if (tuple(row["active_planes_left_right"]) != shape or row["base_bits"] != bits
            or len(primes) != 4 or len(set(primes)) != 4
            or not all((1 << 49) < q < (1 << 51) and q % (2*DEGREE) == 1 for q in primes)
            or row["ring_products"] != terms or row["output_coefficient_payload_bytes"] != 3*output_count*4*DEGREE*8):
        raise ValueError("direct evaluator shape or footprint does not replay")
    # Conservative independent worst-case size for any ternary key in this ring.
    bound = depth*DEGREE*((1+DEGREE)*((1 << bits)+1)*(TORUS//2))**2
    if 2*bound >= math.prod(primes):
        raise ValueError("CRT product cannot reconstruct the declared signed phase")
    lhs = next(r for r in reading["prefixes"] if r["planes"] == shape[0])["decoded_word_at_zero"]
    rhs = row["decoded_gap"]
    target = probe["coefficient_a3"]*probe["gap_integer"]
    gap_closure = row["gap_off_constant_message_coefficients"] == 0
    exact_inputs = lhs == probe["coefficient_a3"] and rhs == probe["gap_integer"] and gap_closure
    errors = [int(x) for x in row["product_selected_column_digit_errors_numerators_at_2pow128"]]
    if (len(errors) != output_count or row["decoded_coefficient"] != lhs or row["required_product"] != target
            or row["operands_exact"] != exact_inputs or not gap_closure
            or any(len(row[key]) != 2 or any(nonnegative(v) != v for v in row[key]) for key in (
                "input_max_abs_lifted_phase_left_right", "input_max_abs_fractional_residual_left_right",
                "input_selected_column_max_abs_fractional_residual_left_right"))):
        raise ValueError("selected operands or decrypted phase scope detached")
    half, denominator = 1 << 127, 1 << 128
    carry = sum(((x+half)//denominator) << (i*bits) for i, x in enumerate(errors))
    result = centered(lhs*rhs+carry, PLAINTEXT)
    peak = normalized_cells(errors, 128)
    if (row["decoded_product"] != result or row["product_exact"] != (result == target)
            or not math.isclose(peak, row["product_selected_column_max_abs_error_from_integer_product"], rel_tol=1e-15)):
        raise ValueError("bad decoded product or lift-error scale")
    return exact_inputs, result == target, None, peak


def check_external(row, probe, reading, shape):
    bits = reading["base_bits"]
    keep = shape[0]
    depth = (MODULUS_BITS+bits-1)//bits
    count = min(keep+1, depth)
    base = 1 << bits
    target = probe["coefficient_a3"]*probe["gap_integer"]
    digit0, digit1 = row["gap_digits"]
    source = next(r for r in reading["prefixes"] if r["planes"] == keep)
    actual = source["decoded_word_at_zero"]
    if (row["base_bits"], row["gap_word"], row["active_lookup_planes"], row["output_planes"], row["external_products"],
            row["output_coefficient_payload_bytes"], row["prepared_gap_serialized_bytes"], row["decoded_input"], row["required_product"]) != (
            bits, probe["gap_integer"], keep, count, keep+count-1, count*2*DEGREE*8, 2*(32+4*3*DEGREE*8), actual, target):
        raise ValueError("wrong asynchronous product shape, byte counts or operands")
    if digit0+base*digit1 != probe["gap_integer"] or not -base//2 <= digit0 < base//2:
        raise ValueError("invalid signed decomposition of the prepared gap")
    errors = row["torus_coordinate_equation_selected_errors"]
    maxima = row["torus_coordinate_equation_all_ring_peak_errors"]
    if (len(errors) != count or len(maxima) != count
            or not all(-(TORUS//2) <= x < TORUS//2 and abs(x) <= y <= TORUS//2 for x, y in zip(errors, maxima))):
        raise ValueError("invalid external-product error evidence")
    upper_factor = base // (1 << (MODULUS_BITS-bits*(depth-1)))
    source_phase = [torus_word(probe["coefficient_a3"], bits, i)+error
                    for i, error in enumerate(reading["coefficient_zero_torus_errors"][:keep])]
    inferred = []
    for i, error in enumerate(errors):
        low = digit0*source_phase[i] if i < keep else 0
        high = ((upper_factor if i == depth-1 else 1)*digit1*source_phase[i-1]) if i else 0
        inferred.append(centered(low+high+error-torus_word(target, bits, i), TORUS))
    padded = inferred + [0]*(depth-count)
    cells = [lo for lo, _ in cell_bounds([(x, x) for x in padded], target, bits, count)]
    carry = sum(((x+TORUS//2)//TORUS) << (bits*i) for i, x in enumerate(cells))
    result = centered(target+carry, PLAINTEXT)
    peak = normalized_cells(cells, 64)
    lift_in, lift_out = row["input_lift_residual"], row["output_lift_residual"]
    if (row["decoded_product"] != result or row["product_exact"] != (result == target)
            or lift_in["decoded_word_at_zero"] != actual or lift_out["decoded_word_at_zero"] != result
            or int(lift_in["coefficient_zero_peak_cell_numerator"]) != int(source["coefficient_zero_peak_cell_numerator"])
            or int(lift_out["coefficient_zero_peak_cell_numerator"]) != max(map(abs, cells))):
        raise ValueError("output phase and carry-lattice decoder do not replay")
    mismatches = row["ring_coefficient_mismatches_against_decoded_input"]
    old_wrong = (result-target) % PLAINTEXT != 0
    new_wrong = (result-actual*probe["gap_integer"]) % PLAINTEXT != 0
    if not 0 <= mismatches <= DEGREE or lift_out["wrong_ring_coefficients"] != mismatches+old_wrong-new_wrong:
        raise ValueError("inconsistent all-ring mismatch count")
    ring_pass = source["wrong_ring_coefficients"] == 0 and mismatches == 0 and result == target
    return actual == probe["coefficient_a3"], result == target, ring_pass, peak


def summarize(batch, raw_path, binary=None):
    lookup = replay_lookup(raw_path, binary)
    data = json.loads(raw_path.read_bytes())
    source_digest = digest(ROOT/"experiments/quantized"/SOURCES[batch])
    observations, groups, issued = [], {}, {}
    for draw in data["draws"]:
        for probe in draw["probes"]:
            for reading in probe["readings"]:
                bits = reading["base_bits"]
                rows = reading.get("product_diagnostics", [])
                is_target = reading["layout"] == "clean" and probe["label"] in PROBES
                shapes = expected_shapes(bits) if is_target else ()
                if len(rows) != len(shapes):
                    raise ValueError("wrong product roster")
                for shape, row in zip(shapes, rows):
                    if batch == 114 and shape[0] != shape[1]:
                        if row != {"status": "already_measured_for_this_left_prefix"}:
                            raise ValueError("unequal GLWE prefix control should not reissue GGSW gap")
                        continue
                    if row[SOURCE_FIELDS[batch]] != source_digest:
                        raise ValueError("wrong product source hash")
                    if batch == 112:
                        inputs, exact, ring_pass, peak = check_direct(row, probe, reading, shape)
                    else:
                        inputs, exact, ring_pass, peak = check_external(row, probe, reading, shape)
                        identity = (draw["draw"], probe["label"], bits)
                        issuance = tuple(row[key] for key in (
                            "prepared_gap_sha256", "prepared_gap_serialized_bytes", "prepared_gap_issue_process_cpu_ns",
                            "prepared_gap_issue_wall_ns"))
                        if len(issuance[0]) != 64 or issuance[0].lower() != issuance[0] or issued.setdefault(identity, issuance) != issuance:
                            raise ValueError("multiple gap issuances inside one product comparison")
                    timing = nonnegative(row["product_process_cpu_ns"])
                    nonnegative(row["product_wall_ns"])
                    nonnegative(row["product_allocated_bytes"])
                    result = {"draw": draw["draw"], "label": probe["label"], "base_bits": bits, "shape": list(shape),
                              "operands_exact": inputs, "product_exact": exact, "ring_exact": ring_pass,
                              "peak_selected_digit_error": peak, "required_product": row["required_product"],
                              "decoded_product": row["decoded_product"], "cpu_ns": timing}
                    observations.append(result)
                    groups.setdefault((bits, shape), []).append(result)
    measurements = []
    for (bits, shape), rows in sorted(groups.items(), reverse=True):
        measurements.append({"base_bits": bits, "shape": list(shape), "count": len(rows),
                             "operands_exact": sum(r["operands_exact"] for r in rows),
                             "products_exact": sum(r["product_exact"] for r in rows),
                             "entire_ring_exact": None if batch == 112 else sum(r["ring_exact"] for r in rows),
                             "maximum_digit_error": max(r["peak_selected_digit_error"] for r in rows),
                             "median_cpu_ns": median(r["cpu_ns"] for r in rows)})
    if batch == 114 and (len(issued) != 8 or len({i[0] for i in issued.values()}) != 8):
        raise ValueError("gap material was reused across cases or key draws")
    return {"schema": f"mollu/batch-{batch}/digit-product-replay/v1", "raw_sha256": lookup["raw_sha256"],
            "lookup_input_sha256": lookup["fixture_sha256"], "observations": observations, "profiles": measurements,
            "separate_gap_issuance": None if not issued else {
                "requests": len(issued), "serialized_bytes_each": sorted({i[1] for i in issued.values()}),
                "median_cpu_ns": median(i[2] for i in issued.values())}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", type=int, choices=(112, 114), required=True)
    parser.add_argument("--raw", type=Path)
    parser.add_argument("--binary", type=Path)
    args = parser.parse_args()
    emit(summarize(args.batch, args.raw or ROOT/"benchmarks"/RAW_NAMES[args.batch], args.binary))


if __name__ == "__main__":
    main()
