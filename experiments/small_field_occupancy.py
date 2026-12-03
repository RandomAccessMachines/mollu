"""B217 exact full-packet CRT capacity and simultaneous coefficient errors."""

import argparse
from hashlib import sha256
from itertools import combinations, product
import json
from math import prod

from experiments.factored_noise_maps_screen import B201, B204, frozen_inputs
from experiments.periodic_state_screen import QK_FIXTURE, ROOT, VALUE_FIXTURE, center, digest, read
from experiments.projected_trace_storage_screen import prime64
from experiments.query_crt_head_fold import (
    ARCHIVE as B216,
    CHANNELS, HEADS, QUERY_COUNT, STRIDE, WIDTH,
    accumulate_product, evaluations, gain_entries, interpolation, lift, query_roots,
)


AMBIENT = STRIDE * QUERY_COUNT
SPEC = "research/batches/217-small-field-occupancy-spec.md"
ARCHIVE = "benchmarks/batch-217-small-field-occupancy.json"


def select_fields(capacity, count, primes):
    feasible = (f for f in combinations(primes, count) if prod(f) > 2 * capacity)
    return min(feasible, key=lambda f: (max(f), prod(f)))


def centered_joint_ceiling(t):
    """Universal pre-final decoder magnitude for the chosen coefficient support."""
    half = (t - 1) // 2
    gain_support = HEADS * QUERY_COUNT
    clean = gain_support * half ** 2 + half
    terms = AMBIENT * t + (AMBIENT + gain_support) * half + 1
    return clean + t * terms


def prepare(t, channel, roots, codes, packet):
    matrix = interpolation(roots, t)
    gain_slots = [[codes[heads[h][0]][channel] for _, heads in packet] for h in range(HEADS)]
    gains = [lift(slots, matrix, t) for slots in gain_slots]
    values = [0] * AMBIENT
    outputs = []
    for f in range(WIDTH):
        differences = [[row["u"][h][f] - row["v"][h][f] for row, _ in packet] for h in range(HEADS)]
        means = [sum(row["u"][h][f] + row["v"][h][f] for h in range(HEADS)) << 16
                 if channel == 0 else 0 for row, _ in packet]
        expected = [(sum(gain_slots[h][i] * differences[h][i] for h in range(HEADS)) +
                     means[i]) % t for i in range(QUERY_COUNT)]
        clean = lift(means, matrix, t)
        for h, difference in enumerate(differences):
            coeffs = lift(difference, matrix, t)
            for layer, word in enumerate(coeffs):
                values[STRIDE * layer + HEADS * f + HEADS - 1 - h] = word
            accumulate_product(clean, gains[h], coeffs)
        assert evaluations(clean, roots, t) == expected
        outputs.append((clean, expected))
    return gain_entries(gains), values, outputs


def endpoint_witness(q, t, roots, channel, sparse_gain, values, f, index, clean, expected, direction):
    target = STRIDE * index + HEADS * f + HEADS - 1
    gain = dict(sparse_gain)
    gain_error = [0] * AMBIENT
    value_error = [0] * AMBIENT
    for i in range(AMBIENT):
        j = (target - i) % AMBIENT
        sign = 1 if i <= target else -1
        a, d = gain.get(i, 0), values[j]
        corners = [(direction * sign * (d * e + a * v + t * e * v), e, v)
                   for e, v in product((-1, 1), repeat=2)]
        _, gain_error[i], value_error[j] = max(corners)

    arguments = []
    for layer, coefficient in enumerate(clean):
        k = STRIDE * layer + HEADS * f + HEADS - 1
        noisy = direction if k == target and channel == 0 else 0
        for i, e in enumerate(gain_error):
            j = (k - i) % AMBIENT
            sign = 1 if i <= k else -1
            noisy += sign * (values[j] * e + gain.get(i, 0) * value_error[j] + t * e * value_error[j])
        arguments.append(coefficient + t * noisy)
    decoded = evaluations([center(x, q) for x in arguments], roots, t)
    altered = [i for i, (a, b) in enumerate(zip(expected, decoded, strict=True)) if a != b]
    assert altered and (arguments[index] - center(arguments[index], q)) // q % t != 0
    return {
        "feature": f,
        "coordinate": target,
        "clean_argument": clean[index],
        "damaged_argument": arguments[index],
        "wrap_quotient": (arguments[index] - center(arguments[index], q)) // q,
        "opposite_field_replies": len(altered),
        "first_changed_query": altered[0],
        "expected": expected[altered[0]],
        "actual": decoded[altered[0]],
        "gain_error_sha256": sha256(bytes(x + 1 for x in gain_error)).hexdigest(),
        "value_error_sha256": sha256(bytes(x + 1 for x in value_error)).hexdigest(),
    }


def screen(q, t, channel, codes, packet):
    roots = query_roots(t, QUERY_COUNT)
    gain, values, outputs = prepare(t, channel, roots, codes, packet)
    half = (q - 1) // 2
    gain_weight = sum(abs(x) for _, x in gain)
    value_weight = sum(map(abs, values))
    common = AMBIENT * t + value_weight + (channel == 0)
    clean_peak = joint_peak = clean_misses = joint_crossings = value_crossings = 0
    first = None
    for f, (clean, expected) in enumerate(outputs):
        actual = evaluations([center(x, q) for x in clean], roots, t)
        clean_misses += sum(a != b for a, b in zip(actual, expected, strict=True))
        for layer, nominal in enumerate(clean):
            k = STRIDE * layer + HEADS * f + HEADS - 1
            plus = minus = common
            for i, a in gain:
                d = values[(k - i) % AMBIENT]
                signed_gain = a if i <= k else -a
                plus += abs(d + signed_gain) - abs(d)
                minus += abs(d - signed_gain) - abs(d)
            low, high = nominal - t * minus, nominal + t * plus
            clean_peak = max(clean_peak, abs(nominal))
            joint_peak = max(joint_peak, -low, high)
            value_crossings += abs(nominal) + t * gain_weight > half
            crosses = low < -half or high > half
            joint_crossings += crosses
            if crosses and first is None:
                direction = -1 if low < -half else 1
                first = endpoint_witness(q, t, roots, channel, gain, values, f, layer, clean, expected, direction)
                assert first["damaged_argument"] == (low if direction < 0 else high)
    return {
        "field": t,
        "channel": CHANNELS[channel],
        "gain_weight": gain_weight,
        "value_weight": value_weight,
        "clean_misses": clean_misses,
        "largest_clean_argument": clean_peak,
        "value_unit_box_crossings": value_crossings,
        "joint_unit_box_crossings": joint_crossings,
        "largest_joint_decoder_argument": joint_peak,
        "remaining_decoder_margin": half - joint_peak,
        "remaining_whole_coefficient_error_allowance": (half - joint_peak) // t,
        "first_wrong_joint_corner": first,
    }


def replay():
    previous = read(B216)
    q = previous["q0"]
    bounds = read(B204)["clear_coarse_weighted_capacities"]
    magnitude = max(bounds[name]["maximum_centered_numerator"]
                    for name in ("high_weighted_F30", "fine_weighted_F46"))
    assert q == 87961108481 and magnitude == 1022956373
    primes = [t for t in range(65, 4001, 64) if prime64(t)]
    _, codes, packet = frozen_inputs()
    packet = packet[:QUERY_COUNT]
    catalog = [tuple(previous["fields"]), select_fields(magnitude, 3, primes), select_fields(magnitude, 4, primes)]
    profiles = []
    for fields in catalog:
        results = [screen(q, t, c, codes, packet) for t in fields for c in range(len(CHANNELS))]
        tensors = len(results)
        profiles.append({
            "fields": list(fields),
            "crt_product": prod(fields),
            "full_packet_qp_tensors": tensors,
            "tensor_coefficient_positions_per_limb": tensors * AMBIENT,
            "relative_field_passes_vs_two_fields": [len(fields), 2],
            "joint_box_pass": all(not r["joint_unit_box_crossings"] and not r["clean_misses"] for r in results),
            "field_channels": results,
        })
    large_three = max(catalog[1])
    small_four = max(catalog[2])
    largest_lower_triple = max(prod(f) for f in combinations([t for t in primes if t < large_three], 3))
    next_prime = min(t for t in primes if t > large_three)
    large_three_value_weight = next(c["value_weight"] for c in profiles[1]["field_channels"]
                                    if c["field"] == large_three)
    centered_half = q // 2
    universal_four = centered_joint_ceiling(small_four)
    endpoint_floor = large_three * (AMBIENT * large_three + large_three_value_weight)
    carry_ceiling = (centered_joint_ceiling(4000) + centered_half) // q
    decode_interval_width = (q - 1) // large_three
    required_phase_diameter = 2 * (AMBIENT * large_three + large_three_value_weight)
    larger_interval_ceiling = (q - 1) // next_prime
    larger_diameter_floor = 2 * AMBIENT * next_prime
    assert (largest_lower_triple <= 2 * magnitude and endpoint_floor > centered_half and
            AMBIENT * next_prime ** 2 > centered_half and carry_ceiling < next_prime and
            2 * decode_interval_width + 4000 < centered_half and
            required_phase_diameter > decode_interval_width and larger_diameter_floor > larger_interval_ceiling and
            universal_four <= centered_half)
    sources = (B201, B204, B216, QK_FIXTURE, VALUE_FIXTURE, SPEC, "experiments/factored_noise_maps_screen.py",
               "experiments/query_crt_head_fold.py", "experiments/small_field_occupancy.py")
    return {
        "schema": "mollu/batch-217/small-field-occupancy/v1",
        "n": AMBIENT,
        "q": q,
        "queries": QUERY_COUNT,
        "required_guarded_magnitude": magnitude,
        "admitted_prime_catalog": primes,
        "selected_fields": next((p["fields"] for p in profiles if p["joint_box_pass"]), None),
        "catalog_bounds": {
            "max_product_of_three_below_selected_maximum": largest_lower_triple,
            "next_larger_prime": next_prime,
            "minimum_dense_corner_radius_at_next_larger_prime": AMBIENT * next_prime ** 2,
            "maximum_centered_box_carry_in_catalog": carry_ceiling,
            "three_field_required_half_width_under_representative_changes": endpoint_floor,
            "three_field_correct_decode_interval_width": decode_interval_width,
            "three_field_required_phase_diameter_for_same_code": required_phase_diameter,
            "larger_prime_correct_decode_interval_ceiling": larger_interval_ceiling,
            "larger_prime_required_phase_diameter_floor": larger_diameter_floor,
            "four_field_joint_box_universal_ceiling": universal_four,
            "four_field_universal_allowance_for_last_error": (centered_half - universal_four) // small_four,
        },
        "profiles": profiles,
        "source_sha256": {name: digest(name) for name in sources},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    options = parser.parse_args()
    data = json.dumps(replay(), sort_keys=True, indent=2) + "\n"
    if options.verify:
        if data != (ROOT / ARCHIVE).read_text():
            raise SystemExit(f"Exact replay differs from {ARCHIVE}")
        print(f"Exact replay matches {ARCHIVE}")
    else:
        print(data, end="")


if __name__ == "__main__":
    main()
