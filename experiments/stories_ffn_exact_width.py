"""Freeze and replay degree-eight exact numerator capacity on Stories260K."""

import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import platform
from statistics import median

import numpy as np

from experiments import stories_ffn_exact_basis as basis
from experiments import stories_ffn_integrated as integrated
from experiments import stories_ffn_screen as screen
from experiments.rns_joint import is_prime


INTERPOLANTS = Path("benchmarks/batch-052-stories-ffn-transfer.json")
REFERENCE = Path("benchmarks/batch-053-stories-ffn-prefix-m1max.json")
DEGREE_EIGHT_REFERENCE = Path("benchmarks/batch-054-stories-ffn-degree-eight-m1max.json")
FRAME_FIELDS = ("basis_codes", "centers", "output_contents")
INTEGER_FIELDS = ("activation_denominator", "output_denominator", "calibration_centered_width")


def read_receipt(path):
    raw = path.read_bytes()
    return json.loads(raw), sha256(raw).hexdigest()


def integer_record(program, convert):
    return {
        **program,
        **{name: [convert(word) for word in program[name]] for name in FRAME_FIELDS},
        **{name: convert(program[name]) for name in INTEGER_FIELDS},
    }


def calibrate(previous, archive_path):
    archive, archive_hash = read_receipt(archive_path)
    source = archive["profile"]
    content = {key: value for key, value in source.items() if key != "profile_sha256"}
    if integrated.profile_digest(content) != source["profile_sha256"]:
        raise ValueError("altered interpolant archive")
    selected, = (fit for fit in source["fits"] if fit["degree"] == 8)
    profile = {"gate_scale": source["gate_scale"], "chosen": selected}
    manifest, capture_hash, tensors, weights = screen.read_capture(previous)
    if (source["calibration_manifest_sha256"] != capture_hash
            or source["weights_sha256"] != manifest["weights"]["sha256"]):
        raise ValueError("calibration capture differs from the archived model")
    cal = {name: values[:integrated.NCAL] for name, values in tensors.items()}
    *_, reference, _ = screen.reference(cal, weights)
    target = basis.even_power_coefficients(profile)
    locked = {}
    for name, central in (("integer_powers", False), ("central_factorials", True)):
        chosen = basis.select(reference, cal["x"], weights, target, basis.integer_basis(len(target), central))
        locked[name] = integer_record(chosen, str)
    frozen = {
        "schema": "mollu/batch-055/degree-eight-calibration/v1", "source_archive_sha256": archive_hash,
        "source_profile_sha256": source["profile_sha256"], "calibration_manifest_sha256": capture_hash,
        "weights_sha256": manifest["weights"]["sha256"], "profile": profile,
        "projection_scales": [basis.INPUT_SCALES, basis.GATE_SCALES, basis.OTHER_SCALES],
        "calibration_limits": integrated.RESERVE, "arms": locked,
    }
    return {**frozen, "calibration_sha256": integrated.profile_digest(frozen)}


def prime_allowed(candidate, excluded, denominators):
    return candidate not in excluded and math.gcd(candidate, denominators) == 1 and is_prime(candidate)


def prime_lanes(width, q, p, order, denominators):
    product, primes = 1, []
    first = ((q[0] - 2) // order) * order + 1
    excluded = set(q + p)
    for candidate in range(first, order, -order):
        if prime_allowed(candidate, excluded, denominators):
            primes.append(candidate)
            product *= candidate
            if product >= width:
                return primes
    raise ValueError("insufficient distinct admissible batching primes")


def two_lane_ceiling(width, excluded, order, denominators):
    # Before ceil(sqrt(width)) even the product with the next-largest
    # previous prime is too small. Capacity grows monotonically from there.
    root = math.isqrt(width - 1) + 1
    start = ((root - 2) // order + 1) * order + 1
    prior = next((candidate for candidate in range(start - order, order, -order)
                  if prime_allowed(candidate, excluded, denominators)), None)
    for candidate in range(start, 1 << 64, order):
        if prime_allowed(candidate, excluded, denominators):
            if prior is not None and prior * candidate >= width:
                return {"minimum_primes": [str(prior), str(candidate)],
                        "product": str(prior * candidate), "bits_in_larger_prime": candidate.bit_length()}
            prior = candidate
    raise ValueError("two-lane requirement exceeds the prime-search domain")


def largest_distance(words, centers):
    differences = np.abs(words - centers)
    row, col = map(int, np.unravel_index(np.argmax(differences), differences.shape))
    distance = int(differences[row, col])
    return 2 * distance + 1, {
        "combined_row": row, "output_coordinate": col,
        "distance": str(distance), "frozen_center": str(centers[col]), "numerator": str(words[row, col]),
    }


def degree_nine_witness(prime, projected, program, terms):
    _, gate, up, down = (array.astype(object) for array in projected)
    # Substitute t for one input coordinate and 0 for the other inputs.
    # This coefficient has no lower-degree contributions.
    power_coefficient = program["basis_codes"][-1] * pow(terms[-1][1], -1, prime) % prime
    contents = [pow(word, -1, prime) for word in program["output_contents"]]
    field_witness = {"prime": str(prime)}
    order_eight_alias = None
    for ray in range(gate.shape[1]):
        if "degree_nine_coefficient" not in field_witness:
            top = (up[:, ray] * gate[:, ray]**8) % prime
            for out, value in enumerate(down @ top):
                coefficient = int(value) * power_coefficient * contents[out] % prime
                if coefficient:
                    field_witness |= {"input_coordinate": ray, "output_coordinate": out,
                                      "degree_nine_coefficient": str(coefficient)}
                    break
        if order_eight_alias is None:
            # An order-eight projection also selects the coefficient of z^9
            # from F(G+z U). The primitive's top term is P_8 / 9.
            ninth = down @ (up[:, ray]**9 % prime)
            for out, value in enumerate(ninth):
                alias = int(value) * power_coefficient * pow(9, -1, prime) * contents[out] % prime
                if alias:
                    order_eight_alias = {"input_coordinate": ray, "output_coordinate": out,
                                         "alias_coefficient": str(alias)}
                    break
        if "degree_nine_coefficient" in field_witness and order_eight_alias is not None:
            break
    return {**field_witness, "order_eight_alias": order_eight_alias}


def endpoint_bytes(ring_degree, q_in, q_out, lanes):
    return {
        "input_limbs_per_lane": len(q_in), "output_limbs_per_lane": len(q_out),
        "degree_one_array_bytes": 2 * ring_degree * 8 * (len(q_in) + len(q_out)) * lanes,
        "strict_bit_packed_coefficient_bytes": (
            2 * ring_degree * sum(prime.bit_length() for prime in q_in + q_out) * lanes + 7
        ) // 8,
    }


def capacity(full_width, calibration_width, projected, program, terms, q, p, ring_degree):
    order = 2 * ring_degree
    denominators = math.lcm(*(divisor for _, divisor in terms), *program["output_contents"])
    calibration_primes = prime_lanes(calibration_width, q, p, order, denominators)
    enough_primes = prime_lanes(full_width, q, p, order, denominators)
    count = len(enough_primes)
    witnesses = [degree_nine_witness(prime, projected, program, terms) for prime in enough_primes]
    return {
        "ring_degree": ring_degree, "batching_order": order,
        "calibration_primes": list(map(str, calibration_primes)),
        "minimum_full_width_primes": list(map(str, enough_primes)),
        "minimum_full_width_prime_product": str(math.prod(enough_primes)),
        "minimum_full_width_lanes": count, "degree_nine_witnesses": witnesses,
        "two_lane_capacity_only_threshold": two_lane_ceiling(full_width, set(q + p), order, denominators),
        "one_limb_both_endpoints": endpoint_bytes(ring_degree, q[:1], q[:1], count),
        "shared_reference_input_prefix": endpoint_bytes(ring_degree, q, q[:1], count),
        "rescaled_degree_nine_lower_bound": (
            endpoint_bytes(ring_degree, q[:5], q[:1], count)
            if all("degree_nine_coefficient" in witness for witness in witnesses) else None
        ),
    }


def real_control(path, *, trace_hash=None):
    raw, raw_hash = read_receipt(path)
    setup = raw["profile_setup"]
    arms = (
        arm for arm in ("standard", "packed-split", "packed-factored", "packed-blocked-eight")
        if arm in setup
    )
    passing = {}
    for arm in arms:
        samples = [sample for block in raw["blocks"] if block["arm"] == arm for sample in block["samples"]]
        squared = sum(s["squared_residual"] for s in samples)
        energy = sum(s["expected_energy"] for s in samples)
        if (len(samples) == 8 and energy > 0 and math.sqrt(squared / energy) <= screen.AGGREGATE_LIMIT
                and all(sample["worst_row_error"] <= screen.ROW_LIMIT
                        and sample["max_backend_error"] <= 5e-4 for sample in samples)):
            passing[arm] = samples
    control = min(passing, key=lambda arm: median(sample["complete_ns"] for sample in passing[arm]))
    profile = setup[control]
    q, p = profile["q"], profile["p"]
    if (raw["completed"] is not True or raw["comparison_policy"] != "arm-specific-prefix"
            or raw["n"] != 16384 or raw["queries"] != 32 or len(q) != 7
            or profile["input_level"] != 6 or profile["output_level"] != 0):
        raise ValueError("CRT comparison requires the expected seven-prime endpoint geometry")
    if trace_hash is not None and (trace_hash != raw["holdout_sha256"] or profile["degree"] != 8):
        raise ValueError("degree-eight reference has a different capture or polynomial degree")
    samples = passing[control]
    observed, = {sample["input_bytes"] + sample["output_bytes"] for sample in samples}
    return {
        "receipt_sha256": raw_hash, "arm": control, "degree": profile["degree"],
        "ring_degree": raw["n"], "queries": raw["queries"], "q": list(map(str, q)), "p": list(map(str, p)),
        "strict_plaintext_prime_upper_bound": str(q[0]),
        "observed_wire_bytes": observed,
        "median_complete_ns": median(sample["complete_ns"] for sample in samples),
        **endpoint_bytes(raw["n"], q, q[:1], 1),
    }, q, p


def evaluate(locked, previous, fresh, prompts, reference_path, degree_eight_path):
    frozen, freeze_hash = read_receipt(locked)
    content = {key: value for key, value in frozen.items() if key != "calibration_sha256"}
    manifest, previous_hash, original, weights = screen.read_capture(previous)
    if (frozen["schema"] != "mollu/batch-055/degree-eight-calibration/v1"
            or integrated.profile_digest(content) != frozen["calibration_sha256"]
            or previous_hash != frozen["calibration_manifest_sha256"]
            or frozen["weights_sha256"] != manifest["weights"]["sha256"]):
        raise ValueError("stale or altered calibration")
    prompt_hash = sha256(prompts.read_bytes()).hexdigest()
    capture, fresh_hash, tensors, _ = screen.read_capture(fresh, prompts, prompt_hash)
    ncal = integrated.NCAL
    if (capture["weights"]["sha256"] != frozen["weights_sha256"]
            or not all(np.array_equal(original[key][:ncal], tensors[key][:ncal]) for key in original)):
        raise ValueError("fresh capture changed a calibration tensor or the public weights")
    seen = {row.tobytes() for row in original["x"]}
    clean = [i for i in range(ncal, len(tensors["x"])) if tensors["x"][i].tobytes() not in seen]
    *_, expected, _ = screen.reference(tensors, weights)
    target = basis.even_power_coefficients(frozen["profile"])
    if len(target) != 5:
        raise ValueError("wrong frozen degree")
    baseline, q, p = real_control(reference_path)
    degree_eight, q8, p8 = real_control(degree_eight_path, trace_hash=capture["trace"]["sha256"])
    if (q, p, baseline["observed_wire_bytes"]) != (q8, p8, degree_eight["observed_wire_bytes"]):
        raise ValueError("degree-eight control has a different reference basis or transport")
    arms = {}
    for name, locked_program in frozen["arms"].items():
        central = name == "central_factorials"
        terms = basis.integer_basis(len(target), central)
        program = integer_record(locked_program, int)
        projected = basis.quantize_projection(tensors["x"], weights, program["scales"])
        words, contents, scale, divisor = basis.exact_numerators(
            projected, (program["activation_denominator"], program["basis_codes"]), program["scales"], terms)
        if (contents, scale, divisor) != (program["output_contents"], program["output_denominator"],
                                         program["activation_fixed_divisor"]):
            raise ValueError("floating/field release normalization changed")
        cal_width, _ = largest_distance(words[:ncal], program["centers"])
        full_width, width_witness = largest_distance(words, program["centers"])
        if cal_width != program["calibration_centered_width"]:
            raise ValueError("calibration integer width changed")
        output = (words * contents).astype(float) / scale
        limits = (screen.AGGREGATE_LIMIT, screen.ROW_LIMIT)
        layouts = [capacity(full_width, cal_width, projected, program, terms, q, p, n) for n in (16384, 8192)]
        primes = list(map(int, layouts[0]["calibration_primes"]))
        recovered = basis.exact_compiled_crt(projected, program, terms, primes)
        product = math.prod(primes)
        offsets = words - program["centers"]
        wrapped = ((offsets + product // 2) % product) - product // 2 + program["centers"]
        if not np.array_equal(recovered, wrapped):
            raise ValueError("compiled field program did not match exact centered reduction")
        accuracy = integrated.metrics(output[ncal:], expected[ncal:], limits)
        mismatches = int(np.count_nonzero(recovered != words))
        stopped = []
        if not accuracy["passes"]:
            stopped.append("fresh full-block model fidelity gate")
        if mismatches:
            stopped.append("calibration-sized field lanes wrap")
        smallest = layouts[-1]["rescaled_degree_nine_lower_bound"]
        if (smallest is not None and smallest["degree_one_array_bytes"] > baseline["observed_wire_bytes"]
                and smallest["strict_bit_packed_coefficient_bytes"] > baseline["strict_bit_packed_coefficient_bytes"]):
            stopped.append("rescaled transport lower bounds exceed the packed-factored CKKS reference")
        arms[name] = {
            "held_out": accuracy, "fresh_feature_subset": integrated.metrics(output[clean], expected[clean], limits),
            "frozen_center_width_all": str(full_width), "frozen_center_width_bits": full_width.bit_length(),
            "full_width_witness": width_witness, "calibration_lane_product": str(product),
            "calibration_lane_wraps_all": mismatches,
            "calibration_lane_wraps_held_out": int(np.count_nonzero(recovered[ncal:] != words[ncal:])),
            "modeled_layouts": layouts, "stop_reasons": stopped,
        }
    return {
        "schema": "mollu/batch-055/degree-eight-exact-width/v1", "frozen_calibration_sha256": freeze_hash,
        "calibration": frozen, "fresh_manifest_sha256": fresh_hash, "fresh_prompt_sha256": prompt_hash,
        "held_out_positions": int(len(expected) - ncal), "fresh_feature_positions": len(clean),
        "environment": {"python": platform.python_version(), "numpy": np.__version__},
        "predeclared_real_control": baseline, "matched_degree_eight_control": degree_eight, "arms": arms,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    lock = commands.add_parser("calibrate")
    lock.add_argument("previous", type=Path)
    lock.add_argument("--archive", default=INTERPOLANTS, type=Path)
    replay = commands.add_parser("evaluate")
    for name in ("calibration", "previous", "fresh", "prompts"):
        replay.add_argument(name, type=Path)
    replay.add_argument("--reference", default=REFERENCE, type=Path)
    replay.add_argument("--degree-eight-reference", default=DEGREE_EIGHT_REFERENCE, type=Path)
    args = parser.parse_args()
    if args.command == "calibrate":
        result = calibrate(args.previous, args.archive)
    else:
        result = evaluate(args.calibration, args.previous, args.fresh, args.prompts,
                          args.reference, args.degree_eight_reference)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
