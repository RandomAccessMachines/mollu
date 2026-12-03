"""Exact support, lift, and key-shape checks for Batch 180's preflight."""

from fractions import Fraction
from hashlib import sha256
from itertools import combinations, product
import json
from math import isqrt, prod
from pathlib import Path
from random import Random
from statistics import median


ROOT = Path(__file__).resolve().parents[1]
SOURCE_DEGREE = 16384
COMPACT_DEGREE = 4096
STRIDE = 16
GAIN_ERROR = Fraction(9, 100000)
SOURCES = (
    "experiments/quantized/stories_aligned_torus_test.go",
    "experiments/quantized/stories_packed_gain_ingress_test.go",
    "experiments/quantized/stories_packed_gain_slots_test.go",
    "experiments/quantized/stories_projected_gain_return_test.go",
    "research/batches/180-compact-periodic-spec.md",
    "benchmarks/batch-154-projection-fixture.json",
    "benchmarks/batch-166-projected-full-raw.json",
    "benchmarks/batch-168-shared-weighted-comparison-raw.json",
    "benchmarks/batch-173-guarded-coordinates.json",
)


def read_json(name):
    return json.loads((ROOT / "benchmarks" / name).read_text())


def center(value, modulus):
    return (value + modulus // 2) % modulus - modulus // 2


def groups_for(lanes):
    labels = []
    for ordinal in range(128):
        label = sum(((ordinal >> j) & 1) * 3**j for j in range(7))
        if STRIDE * label + 14 >= SOURCE_DEGREE:
            break
        labels.append(label)
    return [labels[:lanes * 8 - first] for first in range(0, lanes * 8, len(labels))]


def possible_support(labels):
    short_degree = SOURCE_DEGREE // STRIDE
    support = {}
    trace_powers = [1, 1 + SOURCE_DEGREE, 1 + SOURCE_DEGREE // 2, 1 + 3 * SOURCE_DEGREE // 2]
    for a, b in product(labels, repeat=2):
        # After X^-7, the feature-pair offset lies in [-7, 7].
        for feature_delta in range(-7, 8):
            exponent = 8 * (a + b) + feature_delta
            destinations = [exponent * power % (2 * SOURCE_DEGREE) for power in trace_powers]
            if exponent % 4:
                signed_counts = {}
                for j in destinations:
                    k = j % SOURCE_DEGREE
                    signed_counts[k] = signed_counts.get(k, 0) + (1 if j < SOURCE_DEGREE else -1)
                assert not any(signed_counts.values())
            elif exponent % STRIDE == 0:
                assert feature_delta == 0 and destinations == [exponent] * 4
                index = exponent // STRIDE
                assert 0 <= index < short_degree
                support.setdefault(index, (a, b))
    assert support.keys() == {(a + b) // 2 for a, b in product(labels, repeat=2) if (a + b) % 2 == 0}
    return support


def source_words(packet, groups, t):
    rows = [(row, head) for row in packet for head in range(8)]
    first = 0
    streams = []
    for labels in groups:
        jobs = rows[first:first + len(labels)]
        first += len(labels)
        left, right = [], []
        for row, head in jobs:
            q = row["query_f20"][head]
            diff = [x - y for x, y in zip(row["previous_key_f20"][head], row["current_key_f20"][head], strict=True)]
            assert len(q) == 8 and sum(a * b for a, b in zip(q, diff, strict=True)) == row["new_gap_f40"][head]
            left.append(q)
            right.append(diff)
        coefficients = [0] * (SOURCE_DEGREE // STRIDE)
        for i, j in product(range(len(labels)), repeat=2):
            exponent = labels[i] + labels[j]
            if exponent % 2 == 0:
                coefficients[exponent // 2] += sum(a * b for a, b in zip(left[i], right[j], strict=True))
        coefficients = [center(x, t) for x in coefficients]
        assert [coefficients[x] for x in labels] == [row["new_gap_f40"][head] for row, head in jobs]
        streams.append(coefficients)
    assert first == len(rows)
    return streams


def check_keyless_splice(packet, t):
    n = SOURCE_DEGREE // STRIDE
    groups = groups_for(len(packet))
    support = [possible_support(labels) for labels in groups]
    streams = source_words(packet, groups, t)
    packet_support = [{i for i, x in enumerate(stream) if x} for stream in streams]
    pair_results = []
    for a, b in combinations(range(len(groups)), 2):
        blocked = {(x - y) % n for x, y in product(groups[a], support[b])}
        blocked.update((x - y) % n for x, y in product(support[a], groups[b]))
        packet_blocked = {(x - y) % n for x, y in product(groups[a], packet_support[b])}
        packet_blocked.update((x - y) % n for x, y in product(packet_support[a], groups[b]))
        target_collisions = {(x - y) % n for x, y in product(groups[a], groups[b])}
        assert len(blocked) == n
        pair_results.append({"groups": [a, b], "relative_shifts": n,
                             "legal_shifts": n - len(blocked),
                             "legal_shifts_in_literal_packet": n - len(packet_blocked),
                             "shifts_without_target_collisions": n - len(target_collisions)})

    # Exhibit a shift that separates wanted targets but corrupts one of them.
    a, b = 0, 2
    shift = min(set(range(n)) - {(x - y) % n for x, y in product(groups[a], groups[b])})
    target = next(j for j in groups[b] if streams[a][(j + shift) % n])
    wrap, destination = divmod(target + shift, n)
    wanted = streams[b][target] * (-1 if wrap else 1)
    contribution = streams[a][destination]
    assert destination not in groups[a]
    return {
        "target_counts": list(map(len, groups)),
        "possible_signal_support_counts": list(map(len, support)),
        "minimum_contaminated_group_zero_targets_under_any_coordinate_permutation_of_group_one":
            len(groups[0]) + len(support[1]) - n,
        "packet_signal_support_counts": [sum(bool(x) for x in row) for row in streams],
        "pair_checks": pair_results,
        "packet_witness": {"target_group": b, "nuisance_group": a, "target_coefficient": target,
                           "target_group_shift": shift, "nuisance_coefficient": destination,
                           "signed_wanted_word": wanted, "signed_added_word": contribution,
                           "result_word_mod_t": center(wanted + contribution, t)},
    }


def negacyclic(a, b):
    result = [0] * len(a)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            carry, k = divmod(i + j, len(a))
            result[k] += (-x if carry else x) * y
    return result


def small_return_check():
    """Compare full signed convolution with projected exact QP lowering."""
    rng = Random(570180)
    n, q, p = 128, 769, 257
    small_n = n // 4
    trials = 12
    nonzero = 0
    for _ in range(trials):
        body, mask = ([center(rng.randrange(q), q) for _ in range(n)] for _ in range(2))
        old = [0] * n
        for i in rng.sample(range(n), 32):
            old[i] = rng.choice((-1, 1))
        new = [rng.choice((-1, 0, 1)) for _ in range(small_n)]
        original_phase = [x + y for x, y in zip(body, negacyclic(mask, old), strict=True)]
        projected, projected_body = ([0] * small_n for _ in range(2))
        for j, g in product(range(n // STRIDE), range(3)):
            projected[4 * j + g] = original_phase[STRIDE * j + g]
            projected_body[4 * j + g] = body[STRIDE * j + g]
        accumulator = [[0] * small_n for _ in range(2)]
        phase_error = [0] * small_n
        for residue in range(STRIDE):
            digit, payload = ([0] * small_n for _ in range(2))
            for j in range(n // STRIDE):
                payload[4 * j] = old[STRIDE * j + residue]
                for g in range(3):
                    wrap, k = divmod(4 * (j + (g < residue)) + g, small_n)
                    digit[k] = (-1 if wrap else 1) * mask[STRIDE * j + (g - residue) % STRIDE]
            eta = [rng.randint(-3, 3) for _ in range(small_n)]
            row_a = [rng.randrange(q * p) for _ in range(small_n)]
            row_b = [(p * x + e - a) % (q * p) for x, e, a in zip(payload, eta, negacyclic(row_a, new), strict=True)]
            for c, row in enumerate((row_b, row_a)):
                for j, x in enumerate(negacyclic(digit, row)):
                    accumulator[c][j] += x
            for j, e in enumerate(negacyclic(digit, eta)):
                phase_error[j] += e
        rho = [[center(x, p) for x in c] for c in accumulator]
        lowered = [[(x - r) // p for x, r in zip(c, rem, strict=True)] for c, rem in zip(accumulator, rho, strict=True)]
        numerator = [e - z - s for e, z, s in zip(phase_error, rho[0], negacyclic(rho[1], new), strict=True)]
        assert all(x % p == 0 for x in numerator)
        nonzero += sum(bool(center(x // p, q)) for x in numerator)
        x, y = lowered[0], negacyclic(lowered[1], new)
        assert [(b + u + v) % q for b, u, v in zip(projected_body, x, y, strict=True)] == [
            (v + e // p) % q for v, e in zip(projected, numerator, strict=True)]
    assert nonzero > 0
    return {"old_degree": n, "compact_degree": small_n, "q": q, "p": p, "rng_seed": 570180,
            "signed_qp_row_fixtures": trials, "nonzero_centered_error_coordinates": nonzero}


def gain_bounds(word):
    x = Fraction(word, 1 << 40)
    assert 0 < x < 5
    term = total = Fraction(1)
    for j in range(1, 61):
        term = term * x / j
        total += term
    tail = (term * x / 61) / (1 - x / 62)
    return (total - 1) / (2 * (total + 1)), (total + tail - 1) / (2 * (total + tail + 1))


def round_out(interval, scale):
    a, b = interval
    return [a.numerator * scale // a.denominator, -(-b.numerator * scale // b.denominator)]


def check_integer_lifts(q, k, words, h):
    residues = [center(k * word, q) for word in words]
    bounds = [gain_bounds(word) for word in words]
    assert residues == sorted(residues) and len(set(residues)) == 2
    difference = (bounds[1][0] - bounds[0][1], bounds[1][1] - bounds[0][0])
    assert difference[0] > 2 * GAIN_ERROR
    carry_max = (h + 1) // 2
    lifted = [carry * q + r for carry in range(-carry_max, carry_max + 1) for r in residues]
    assert lifted == sorted(lifted) and len(set(lifted)) == len(lifted)
    for word in lifted:
        # Contributions to one signed extracted coordinate are independently selectable
        # with H32. Opposite signs are absorbed by the selected mask representatives.
        each, extra = divmod(word, h + 1)
        values = [each + int(j < extra) for j in range(h + 1)]
        assert all(center(v, q) == v for v in values) and sum(values) == word

    degree = len(lifted) - 1
    ceil_bits = (degree - 1).bit_length()
    return {"f40_words": words, "residues_mod_q0": residues, "carry_bounds": [-carry_max, carry_max],
            "gain_difference_outward_f52": round_out(difference, 1 << 52), "gain_error_budget": str(GAIN_ERROR),
            "distinct_scalar_lifts": len(lifted), "threshold_crossings": degree, "minimum_polynomial_degree": degree,
            "minimum_multiplicative_depth": ceil_bits}


def compatible_primes(degree, count):
    result = []
    candidate = 2 * degree + 1
    while len(result) != count:
        if all(candidate % d for d in range(3, isqrt(candidate) + 1, 2)):
            result.append(candidate)
        candidate += 2 * degree
    return result


def bit_reverse(x, width):
    return int(f"{x:0{width}b}"[::-1], 2)


def check_slot_embedding():
    """The subring injection repeats the compact slot period four times."""
    small_n, full_n, prime = 8, 32, 193
    omega = next(x for x in range(2, prime) if pow(x, full_n, prime) == prime - 1)
    compact = [-1, 0, 3, 2, 1, 4, 3, -7]
    wide = [compact[j // 4] if j % 4 == 0 else 0 for j in range(full_n)]

    def slots(poly, root):
        return [sum(c * pow(root, i * pow(5, slot, 2 * len(poly)), prime) for i, c in enumerate(poly)) % prime
                for slot in range(len(poly) // 2)]

    small_slots = slots(compact, pow(omega, 4, prime))
    assert len(set(small_slots)) > 1 and slots(wide, omega) == small_slots * 4
    return {"toy_compact_degree": small_n, "toy_source_degree": full_n, "q": prime, "distinct_slots": len(set(small_slots)),
            "physical_replicas_after_embedding": SOURCE_DEGREE // COMPACT_DEGREE}


def merge_maps(groups, replicas):
    slots = COMPACT_DEGREE // 2
    per_half = [{}, {}]
    job = 0
    for g, labels in enumerate(groups):
        for label in labels:
            half, position = divmod(4 * label + g, slots)
            source = bit_reverse(position, slots.bit_length() - 1)
            query, head = divmod(job, 8)
            for j in range(replicas):
                dest = query + 32 * head + 256 * j
                offset = (source - dest) % slots
                assert dest not in per_half[half].get(offset, {})
                per_half[half].setdefault(offset, {})[dest] = (source, job + 1)
            job += 1
    assert job == 256
    expected = {q + 32 * h + 256 * j: q * 8 + h + 1 for q, h, j in product(range(32), range(8), range(replicas))}
    actual = {}
    for diagonals in per_half:
        for offset, coords in diagonals.items():
            assert actual.keys().isdisjoint(coords)
            for destination, (source, value) in coords.items():
                assert (destination + offset) % slots == source
                actual[destination] = value
    assert actual == expected
    return per_half


def best_bsgs(per_half):
    slots = COMPACT_DEGREE // 2
    choices = []
    for diags in per_half:
        options = []
        for log in range(slots.bit_length()):
            split = 1 << log
            baby = {offset % split for offset in diags} - {0}
            giant = {offset // split * split for offset in diags} - {0}
            options.append((split, baby | giant, len(baby) + len(giant)))
        choices.append(options)
    candidates = [(len(l[1] | r[1]), l[2] + r[2], l[0], r[0], sorted(l[1] | r[1]))
                  for l, r in product(*choices)]
    keys, rotations, l, r, offsets = min(candidates)
    assert len({pow(5, j, 2 * COMPACT_DEGREE) for j in offsets}) == keys
    return {"direct_rotations": [len(set(ds) - {0}) for ds in per_half],
            "direct_key_union_count": len((set(per_half[0]) | set(per_half[1])) - {0}),
            "minimum_bsgs_key_union_count": keys, "bsgs_rotations_at_minimum": rotations,
            "per_half_split": [l, r], "rotation_offsets": offsets,
            "galois_ids": [pow(5, j, 2 * COMPACT_DEGREE) for j in offsets],
            "split_pairs_checked": len(candidates)}


def key_coeff_bytes(degree, level, rows):
    return 2 * degree * 8 * (level + 2) * rows


def costs(depth, q0, groups, upstream):
    output_level, cts_depth = 1, 3
    gather_level = output_level + depth + 1
    return_level = gather_level + cts_depth
    proof_primes = compatible_primes(COMPACT_DEGREE, depth + 1)
    top_primes = compatible_primes(COMPACT_DEGREE, return_level + 1)
    qp = q0 * prod(proof_primes)
    assert q0 % (2 * COMPACT_DEGREE) == 1 and q0 not in top_primes and qp > 1 << 106
    merges = []
    for replicas in (1, 8):
        result = best_bsgs(merge_maps(groups, replicas))
        result.update({"replicas_charged": replicas, "active_level_q": gather_level,
                       "minimum_bsgs_coefficient_bytes": result["minimum_bsgs_key_union_count"] *
                           key_coeff_bytes(COMPACT_DEGREE, gather_level, gather_level + 1)})
        merges.append(result)
    roles = {"actual_source_serialized": sum(upstream.values()),
             "projected_return_16_row_coefficients": key_coeff_bytes(COMPACT_DEGREE, return_level, 16),
             "optimistic_compact_to_wide_one_row_coefficients": key_coeff_bytes(SOURCE_DEGREE, 1, 1),
             "actual_native_geometry_compact_to_wide_q1_two_row_coefficients": key_coeff_bytes(SOURCE_DEGREE, 1, 2),
             "wide_q1_value_relinearization_coefficients": key_coeff_bytes(SOURCE_DEGREE, 1, 2),
             "wide_q0_head_fold_three_keys_coefficients": 3 * key_coeff_bytes(SOURCE_DEGREE, 0, 1)}
    return {"degree": COMPACT_DEGREE, "output_level_q_for_wide_value_product": output_level,
            "ct_s_rescales": cts_depth, "gather_in_level_q": gather_level, "return_in_level_q": return_level,
            "selected_stage_roles": roles, "merge_variants": merges,
            "minimum_active_qp_with_only_nonlinear_rescales": qp, "prime_factors_excluding_q0": proof_primes,
            "minimum_active_qp_with_declared_prefix": q0 * prod(top_primes), "declared_prefix_extra_primes": top_primes,
            "ordinary_reference_max_qp": 1 << 106,
            "omitted_from_partial_cost": ["all CtS rotations", "gain keys", "key file headers",
                                          "operands", "scratch", "all runtime operations"]}


def main():
    b166 = read_json("batch-166-projected-full-raw.json")
    b168 = read_json("batch-168-shared-weighted-comparison-raw.json")
    b173 = read_json("batch-173-guarded-coordinates.json")
    packet = read_json("batch-154-projection-fixture.json")
    fixture_digest = sha256((ROOT / "benchmarks/batch-154-projection-fixture.json").read_bytes()).hexdigest()
    assert b166["fixture_sha256"] == fixture_digest == b168["fixture_sha256"]
    source_roles = ("bgv_relin", "low_dense_to_sparse_q0", "bgv_trace_0", "bgv_trace_1")
    per_draw = [{item["name"]: item["bytes"] for item in draw["published_material"] if item["name"] in source_roles}
                for draw in b166["draws"]]
    assert all(set(bank) == set(source_roles) and bank == per_draw[0] for bank in per_draw)
    incumbent = [next(arm for arm in draw if arm["arm"] == "shared_weighted") for draw in b168["draws"]]
    incumbent_bytes = {arm["key_bank"]["bytes"] for arm in incumbent}
    assert len(incumbent_bytes) == 1
    for arm in incumbent:
        assert arm["key_coefficient_bytes"] == [key_coeff_bytes(SOURCE_DEGREE, level, level + 1)
                                                for level in arm["switch_caps"]]
    witnesses = b173["independent_gain_witness"]["inputs"]
    words = [witness["f40"] for witness in witnesses]
    for witness in witnesses:
        query, previous, current = witness["operands"]
        assert sum(q * (k0 - k1) for q, k0, k1 in zip(query, previous, current, strict=True)) == witness["f40"]
    profile = b166["phase_profile"]
    assert profile["q0"] == profile["t"] * profile["k"] + profile["remainder"]
    assert b166["log_n"] == 14 and b166["sparse_weight"] == 32 and b166["lanes"] == len(packet["pairs"]) == 32
    splice = check_keyless_splice(packet["pairs"], profile["t"])
    warmup = source_words([packet["warmup"]], groups_for(1), profile["t"])
    lifts = check_integer_lifts(profile["q0"], profile["k"], words, b166["sparse_weight"])
    geometry = costs(lifts["minimum_multiplicative_depth"], profile["q0"], groups_for(32), per_draw[0])
    bank = incumbent_bytes.pop()
    assert all(arm["minimum_bsgs_coefficient_bytes"] > bank for arm in geometry["merge_variants"])
    report = {"schema": "mollu/batch-180/compact-periodic-gain-screen/v1",
              "source_sha256": {name: sha256((ROOT / name).read_bytes()).hexdigest() for name in (*SOURCES, "experiments/compact_periodic_gain_screen.py")},
              "b168_complete_diagnostic": {"serialized_key_bytes": bank,
                                           "key_draws": len(incumbent),
                                           "marginal_median_process_cpu_ns": int(median(arm["packet"]["online_process_cpu_ns"] for arm in incumbent))},
              "protected_input_profile": profile, "checked_warmup_words": sum(len(g) for g in groups_for(1)),
              "warmup_nonzero_signal": sum(bool(x) for x in warmup[0]),
              "keyless_splice": splice, "physical_compact_return": small_return_check(),
              "gain_ring_embedding": check_slot_embedding(),
              "ordinary_scalar_lift": lifts, "cost_and_reference_screen": geometry,
              "upstream_roles": per_draw[0],
              "decision": "close unchanged 1024 shift merge and ordinary physical degree-4096 carry-polynomial plans"}
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
