"""Exact B216 query-CRT head fold and centered value-error screen."""

import argparse
from hashlib import sha256
import json

from experiments.factored_noise_maps_screen import B201, CHANNELS, WIDTH, frozen_inputs
from experiments.periodic_state_screen import QK_FIXTURE, ROOT, VALUE_FIXTURE, center, digest, read


HEADS = 8
STRIDE = HEADS * WIDTH
QUERY_COUNT = 32
SIZES = (1, 2, 4, 8, 16, QUERY_COUNT)
SOURCE = "benchmarks/batch-211-factored-noise-maps.json"
SPEC = "research/batches/216-query-crt-head-fold-spec.md"
ARCHIVE = "benchmarks/batch-216-query-crt-head-fold.json"


def query_roots(t, b):
    nonresidue = next(x for x in range(2, t) if pow(x, (t - 1) // 2, t) == t - 1)
    assert (t - 1) % (2 * b) == 0
    primitive = pow(nonresidue, (t - 1) // (2 * b), t)
    roots = [pow(primitive, 2 * i + 1, t) for i in range(b)]
    assert len(set(roots)) == b and all(pow(root, b, t) == t - 1 for root in roots)
    return roots


def interpolation(roots, t):
    return [[pow(root, -k, t) * pow(len(roots), -1, t) % t for root in roots]
            for k in range(len(roots))]


def lift(values, matrix, t):
    return [center(sum(value * scalar for value, scalar in zip(values, row, strict=True)), t)
            for row in matrix]


def evaluations(coefficients, roots, t):
    values = []
    for root in roots:
        acc = 0
        for coefficient in reversed(coefficients):
            acc = (acc * root + coefficient) % t
        values.append(acc)
    return values


def accumulate_product(result, left, right):
    """Add one exact product modulo Y^b+1 without modular coefficient reduction."""
    b = len(result)
    for i, x in enumerate(left):
        for j, y in enumerate(right):
            if i + j < b:
                result[i + j] += x * y
            else:
                result[i + j - b] -= x * y


def sign(x):
    return (x > 0) - (x < 0)


def gain_entries(gains):
    return [(STRIDE * layer + h, x)
            for h, poly in enumerate(gains) for layer, x in enumerate(poly) if x]


def coefficient_product(sparse, values, k):
    n = len(values)
    return sum(x * values[(k - i) % n] * (1 if i <= k else -1) for i, x in sparse)


def wrapped_corner(t, q, roots, sparse, ideal, feature, index, expected, row_start, direction):
    b = len(roots)
    target = STRIDE * index + HEADS * feature + HEADS - 1
    errors = [0] * (STRIDE * b)
    for i, x in sparse:
        j = (target - i) % len(errors)
        assert errors[j] == 0
        errors[j] = direction * sign(x) * (1 if i <= target else -1)
    output = []
    for k, clean in enumerate(ideal):
        out_index = STRIDE * k + HEADS * feature + HEADS - 1
        output.append(clean + t * coefficient_product(sparse, errors, out_index))
    removed = (output[index] - center(output[index], q)) // q
    actual = evaluations([center(x, q) for x in output], roots, t)
    difference = next(i for i, (a, e) in enumerate(zip(actual, expected, strict=True)) if a != e)
    assert removed % t != 0
    assert output[index] == ideal[index] + direction * t * sum(abs(x) for _, x in sparse)
    return {
        "ambient_coefficient": target,
        "block_start": row_start,
        "feature": feature,
        "direction": direction,
        "ideal": ideal[index],
        "unwrapped_decoder_argument": output[index],
        "removed_q_carry": removed,
        "first_wrong_query": row_start + difference,
        "expected_residue": expected[difference],
        "actual_residue": actual[difference],
        "error_vector_support": len(sparse),
        "error_vector_sha256": sha256(bytes(x + 1 for x in errors)).hexdigest(),
    }


def screen_channel(q, t, b, channel, codes, packet):
    roots = query_roots(t, b)
    matrix = interpolation(roots, t)
    half_q = (q - 1) // 2
    peak_argument = peak_slope = 0
    clean_wrapped = clean_wrong = unit_wrapped = algebra_checked = 0
    radii = []
    first_corner = None
    for start in range(0, QUERY_COUNT, b):
        block = packet[start:start + b]
        gain_slots = [[codes[heads[h][0]][channel] for _, heads in block] for h in range(HEADS)]
        gains = [lift(slots, matrix, t) for slots in gain_slots]
        sparse = gain_entries(gains)
        signed_error_slope = t * sum(abs(x) for _, x in sparse)
        peak_slope = max(peak_slope, signed_error_slope)
        peak = 0
        for f in range(WIDTH):
            differences = [[row["u"][h][f] - row["v"][h][f] for row, _ in block] for h in range(HEADS)]
            means = [sum(row["u"][h][f] + row["v"][h][f] for h in range(HEADS)) << 16
                     if channel == 0 else 0 for row, _ in block]
            expected = [(sum(gain_slots[h][i] * differences[h][i] for h in range(HEADS)) +
                         means[i]) % t for i in range(b)]
            ideal = lift(means, matrix, t)
            for gain, difference in zip(gains, differences, strict=True):
                accumulate_product(ideal, gain, lift(difference, matrix, t))
            assert evaluations(ideal, roots, t) == expected
            algebra_checked += b
            decoded = evaluations([center(x, q) for x in ideal], roots, t)
            clean_wrong += sum(a != e for a, e in zip(decoded, expected, strict=True))
            for index, coefficient in enumerate(ideal):
                peak = max(peak, abs(coefficient))
                clean_wrapped += abs(coefficient) > half_q
                if abs(coefficient) + signed_error_slope > half_q:
                    unit_wrapped += 1
                    if first_corner is None:
                        first_corner = wrapped_corner(
                            t, q, roots, sparse, ideal, f, index, expected, start,
                            -1 if coefficient < 0 else 1)
        peak_argument = max(peak_argument, peak)
        if signed_error_slope:
            radii.append((half_q - peak) // signed_error_slope)
    return {
        "field": t,
        "channel": CHANNELS[channel],
        "root_order": roots,
        "field_residues_checked": algebra_checked,
        "largest_clean_argument": peak_argument,
        "largest_value_unit_error_term": peak_slope,
        "noiseless_wrapped_coefficients": clean_wrapped,
        "noiseless_wrong_query_features": clean_wrong,
        "unit_box_wrapped_coefficients": unit_wrapped,
        "largest_uniform_nowrap_value_error_radius": min(radii) if radii else None,
        "first_wrong_unit_corner": first_corner,
    }


def replay():
    previous = read(SOURCE)["simultaneous_unit_error_prime_screen"]
    q = previous["q"]
    fields = [term["p"] for term in previous["selected_guarded_pair"]]
    assert q == 87961108481 and fields == [40961, 50177]
    _, codes, packet = frozen_inputs()
    assert len(packet) == QUERY_COUNT + 1
    sizes = []
    for b in SIZES:
        screens = [screen_channel(q, t, b, channel, codes, packet)
                   for t in fields for channel in range(len(CHANNELS))]
        tensors = len(screens) * QUERY_COUNT // b
        sizes.append({
            "queries_per_ciphertext": b,
            "ring_degree": STRIDE * b,
            "tensor_calls_per_packet": tensors,
            "coefficient_positions_per_tensor_limb_across_packet": tensors * STRIDE * b,
            "inverse_dft_dense_gain_and_values_multiply_adds_per_packet": (
                len(fields) * (HEADS * len(CHANNELS) + HEADS * WIDTH + WIDTH) * QUERY_COUNT * b),
            "dense_selected_output_evaluation_multiply_adds_per_packet":
                len(screens) * WIDTH * QUERY_COUNT * b,
            "noiseless_valid": all(not s["noiseless_wrong_query_features"] for s in screens),
            "passes_value_unit_box": all(not s["unit_box_wrapped_coefficients"] for s in screens),
            "field_channels": screens,
        })
    sources = (SOURCE, B201, QK_FIXTURE, VALUE_FIXTURE, SPEC, "experiments/query_crt_head_fold.py")
    return {
        "schema": "mollu/batch-216/query-crt-head-fold/v1",
        "q0": q,
        "occupied_pairs": QUERY_COUNT,
        "included_timed_tokens": [row["tokens"] for row, _ in packet[:QUERY_COUNT]],
        "fields": fields,
        "largest_unit_box_size": max((s["queries_per_ciphertext"] for s in sizes
                                      if s["passes_value_unit_box"]), default=None),
        "sizes": sizes,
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
