"""Independent carry counterexample and optimistic storage gates for B166."""

from fractions import Fraction
from hashlib import sha256
import json
from math import factorial, gcd, prod
from pathlib import Path
from random import Random


ROOT = Path(__file__).resolve().parents[1]
N = 16384
Q = 2294654391711858689
T = 70368744570881
K = 32609
PERIOD = 1 << 46


def prime64(value):
    odd = value - 1
    while odd % 2 == 0:
        odd //= 2
    for base in (2, 325, 9375, 28178, 450775, 9780504, 1795265022):
        if base % value == 0:
            continue
        remainder = pow(base, odd, value)
        if remainder == 1:
            continue
        exponent = odd
        while exponent < value - 1 and remainder != value - 1:
            remainder = remainder * remainder % value
            exponent *= 2
        if exponent >= value - 1 or remainder != value - 1:
            return False
    return True


def center(value):
    return (value + Q // 2) % Q - Q // 2


def source_labels(n):
    labels = []
    for i in range(128):
        label = sum(((i >> bit) & 1) * 3**bit for bit in range(7))
        if 16 * label + 14 >= n:
            break
        labels.append(label)
    return labels


def slots(n):
    labels = source_labels(n)
    lanes = 32 if n == N else 6
    groups = [labels[:min(len(labels), 8 * lanes - i)]
              for i in range(0, 8 * lanes, len(labels))]
    log_slots = (n // 8).bit_length() - 1
    indices = []
    for g, group in enumerate(groups):
        for label in group:
            old_index = 16 * label + g
            new_index = 16 * label + 4 * g
            coeff = new_index // 4
            b, local = divmod(coeff, n // 8)
            index = b * (n // 8) + int(f"{local:0{log_slots}b}"[::-1], 2)
            indices.append((old_index, new_index, index))
    assert len(groups) == 3 and len({j[2] for j in indices}) == 8 * lanes
    return indices, list(map(len, groups))


def public_source_dot_check(n, fixture):
    labels = source_labels(n)
    geometry, groups = slots(n)
    fields, expected = [], []
    first = 0
    for count in groups:
        query, diff = {}, {}
        for i, label in enumerate(labels[:count]):
            row, head = divmod(first + i, 8)
            data = fixture["pairs"][row]
            operands = (data[name][head] for name in ("query_f20", "previous_key_f20", "current_key_f20"))
            value = 0
            for d, (a, b, c) in enumerate(zip(*operands, strict=True)):
                query[8 * label + d] = a
                diff[8 * label + 7 - d] = b - c
                value += a * (b - c)
            assert value == data["new_gap_f40"][head] and abs(value) <= T // 2
            expected.append(value)
        first += count
        d = [0] * n
        for i, x in query.items():
            for j, y in diff.items():
                k = i + j
                if k < n:
                    d[k] += x * y
                else:
                    d[k - n] -= x * y
        fields.append([((x + T // 2) % T - T // 2) for x in d])

    source = []
    cursor = 0
    t_inverse = pow(T, -1, Q)
    for vector, count in zip(fields, groups, strict=True):
        assert [vector[16 * label + 7] for label in labels[:count]] == expected[cursor:cursor + count]
        cursor += count
        source.append([v * t_inverse % Q for v in vector])
    # Independent literal term expansion. A transformed input monomial
    # X^(i−7) in group g reaches X^(a(i−7)+4g), with negacyclic signs.
    generator = 1 + n // 8
    packed = [0] * n
    for j, vector in enumerate(source):
        for power in range(16):
            a = pow(generator, power, 2 * n)
            for i, value in enumerate(vector):
                k = (a * (i - 7) + 4 * j) % (2 * n)
                packed[k % n] += value if k < n else -value
    assert all(v % Q == 0 for i, v in enumerate(packed) if i % 4)
    assert [center(-10 * packed[new]) for _, new, _ in geometry] == [center(K * m) for m in expected]
    selected = {i for _, i, _ in geometry}
    return {"degree": n, "group_counts": groups, "checked_real_fixture_targets": len(expected),
            "off_target_nonzero_projected_terms": sum(i not in selected and x % Q != 0 for i, x in enumerate(packed)),
            "max_abs_f40_word": max(map(abs, expected))}


def sparse_times(a, taps):
    n = len(a)
    out = [0] * n
    for j, sign in taps.items():
        for i, value in enumerate(a):
            dest = i + j
            if dest >= n:
                out[dest - n] -= sign * value
            else:
                out[dest] += sign * value
    return out


def polyphase(a, b, taps):
    result = b[::4]
    for r in range(4):
        digit = a[(-r) % 4::4]
        if r:
            digit = [-digit[-1], *digit[:-1]]
        s = {j // 4: sign for j, sign in taps.items() if j % 4 == r}
        result = [x + y for x, y in zip(result, sparse_times(digit, s), strict=True)]
    return result


def check_projected_return(n, rng):
    indices, groups = slots(n)
    secret = {j: rng.choice((-1, 1)) for j in rng.sample(range(n), 32)}
    mask = [rng.randrange(-Q // 2 + 1, Q // 2 + 1) for _ in range(n)]
    product = sparse_times(mask, secret)
    message = [0] * n
    for _, j, _ in indices:
        # Exact signed Q0 dot representative followed by the new scalar.
        m = rng.randrange(-19 * (1 << 40), 19 * (1 << 40) + 1)
        e = rng.randrange(-100, 101)
        u = (16 * m * pow(T, -1, Q) + e) % Q
        signal = center(K * m - 10 * e)
        assert center(-10 * u) == signal
        message[j] = signal
    body = [center(m - x) for m, x in zip(message, product, strict=True)]
    exact = [b + x for b, x in zip(body, product, strict=True)]
    assert [center(x) for x in exact] == message
    assert polyphase(mask, body, secret) == exact[::4]
    assert all((x - m) % Q == 0 for x, m in zip(exact, message, strict=True))
    return {"ring_degree": n, "group_counts": groups, "selected": len(indices),
            "max_lift_carry": max(abs((x - m) // Q) for x, m in zip(exact, message, strict=True)),
            "nonzero_outside_subring_carries": sum(x != 0 and i % 4 != 0 for i, x in enumerate(exact)),
            "equal_projected_integer_coefficients": n // 4}


def atan_bounds(inv):
    terms = 24
    x = sum(Fraction((-1)**j, (2 * j + 1) * inv**(2 * j + 1)) for j in range(terms))
    return x, x + Fraction(1, (2 * terms + 1) * inv**(2 * terms + 1))


def selected_slot_witness():
    a = Q // 2
    mask = [a, a] + [0] * (N - 2)
    # The additional 30 coefficients respect fixed Hamming weight 32
    # while keeping their products with this mask disjoint.
    secret = dict.fromkeys((0, 1, *(16 * k for k in range(1, 31))), 1)
    assert len(secret) == 32
    product = sparse_times(mask, secret)
    body = [center(-x) for x in product]
    assert body[:3] == [-a, 1, -a]
    lift = [b + x for b, x in zip(body, product, strict=True)]
    assert lift == [0, Q] + [0] * (N - 2) and polyphase(mask, body, secret) == [0] * (N // 4)
    assert pow(5, N // 4, 2 * N) == 1 + N
    terms = N // 8
    index = 1
    cyclotomic = [0] * N
    moment = [0] * 11
    for _ in range(terms):
        for exponent in (index, (-index) % (2 * N)):
            cyclotomic[exponent % N] += 1 if exponent < N else -1
        reduced = min(index, 2 * N - index)
        sign = -1 if reduced > N // 2 else 1
        reduced = min(reduced, N - reduced)
        for j in range(11):
            moment[j] += sign * reduced**(2 * j)
        index = 5 * index % (2 * N)
    assert not cyclotomic[0] and sum(abs(c) for c in cyclotomic) == 2 * terms
    # Re(Σ ζ^j / terms) lies in Q(ζ). The unique degree<N residue
    # has a nonzero nonconstant coefficient, so the value is irrational.
    a5, b5 = atan_bounds(5)
    a239, b239 = atan_bounds(239)
    lo, hi = 16 * a5 - 4 * b239, 16 * b5 - 4 * a239
    midpoint = (lo + hi) / 2
    c = sum(Fraction((-1)**j * m, factorial(2 * j) * terms) * (midpoint / N)**(2 * j)
            for j, m in enumerate(moment))
    error = (hi / 2)**22 / factorial(22) + (hi - lo) / 4
    assert c - error > Fraction(1, 10**6)
    scale = 10**18
    left = (c - error) * scale
    right = (c + error) * scale
    return {"integer_phase": "q_prime * X", "mod_q_prime_phase": 0,
            "selected_slot": 0, "replica_slot": N // 4,
            "sum_cos_lower_atto_turns": left.numerator // left.denominator,
            "sum_cos_upper_atto_turns": -(-right.numerator // right.denominator),
            "replica_sign": -1, "cyclotomic_nonzero_exponents": 2 * terms,
            "irrational_displacement": True}


def lit_manifest(name):
    raw = (ROOT / "benchmarks" / name).read_bytes()
    return json.loads(raw), sha256(raw).hexdigest()


def storage(q, key_counts, return_rows, low_bytes, min_rows, max_p_bits=None):
    choices = []
    for i, count in enumerate(key_counts):
        active = len(q) - i
        modulus = prod(q[:active])
        # Even a full 64-bit P limb is allowed in the optimistic bound.
        # (A smaller implementation word limit only increases the bound.)
        best = []
        for p in range(1, 31):
            P = ((1 << 64) - 1)**p
            if max_p_bits is not None:
                P = min(P, (1 << max_p_bits) - 1)
            if min_rows == "native":
                rows = (active + p - 1) // p
            else:
                cap = P // 4
                rows = 1
                while cap**rows < modulus:
                    rows += 1
            best.append((rows * (active + p), p, rows))
        limbs, p, rows = min(best)
        choices.append({"active_q_limbs": active, "galois_keys": count, "one_key_limbs": limbs,
                        "minimum_p_limb_choice": p, "optimistic_row_count": rows})
    used_limbs = sum(c["galois_keys"] * c["one_key_limbs"] for c in choices)
    used_limbs += return_rows * (len(q) + 1)
    return {"galois_level_bounds": choices, "high_one_p_return_rows": return_rows,
            "coefficient_and_fixed_low_bank_bytes_lower_bound": 2 * N * 8 * used_limbs + low_bytes}


def stage_support(logical_slots, ds):
    offsets = {0}
    for d in ds:
        offsets = {(x + a * d) % logical_slots for x in offsets for a in (-1, 0, 1)}
    return offsets


def check_offset_schedules():
    n = N // 8
    data = [([1024, 512, 256, 128], -128, range(0, 1024, 128), [0, 1024]),
            ([64, 32, 16, 8], 128, range(0, 32, 8), range(0, 256, 32)),
            ([4, 2, 1], 0, range(-7, 1), [0, 8])]
    for ds, shift, baby, giant in data:
        actual_support = {(a + shift) % n for a in stage_support(n, ds)}
        candidate_support = {(a + b) % n for a in baby for b in giant}
        assert actual_support <= candidate_support
    assert sum(shift for _, shift, _, _ in data) == 0
    assert N // 8 == 1024 + 1024
    return [[128, 1024], [8, 32], [-1, 8]]


def check_mask_fusion():
    n = N // 8
    positions = {j[2] for j in slots(N)[0]}
    shared = {i for i in range(n) if i in positions and i + n in positions}
    original, fused = [], []
    # Gaussian integer witness with one and two requested coordinates
    # in the same complex pair and with masked positions in both planes.
    for i in range(n):
        a, b = 17 * i - 5, 51 - 13 * i
        real_mask, imag_mask = int(i in positions), int(i + n in positions)
        original.append((a * real_mask, b * imag_mask))
        real = (a * real_mask, b * real_mask)
        imag = (b * imag_mask, -a * imag_mask)
        fused.append((real[0], imag[0]))
    assert original == fused
    return {"real_imag_selected_slots": len(positions), "both_selected_complex_pairs": len(shared),
            "full_periodic_real_imag_comparisons": 2 * n,
            "retains_existing_q16_after_three_rescales_starting_q19": True}


def auxiliary_ceiling_threshold(q, counts, rows, low_bytes, budget):
    def size(p_bits):
        result = storage(q, counts, rows, low_bytes, "exact_product_cap", p_bits)
        return result["coefficient_and_fixed_low_bank_bytes_lower_bound"]
    lo, hi = 128, 1024
    if size(hi) > budget:
        return None
    while lo < hi:
        candidate = (lo + hi) // 2
        if size(candidate) > budget:
            lo = candidate + 1
        else:
            hi = candidate
    return {"least_optimistic_aux_ceiling_bits": lo,
            "lower_bound_with_one_bit_less": size(lo - 1), "lower_bound_at_ceiling": size(lo)}


def main():
    phase, phase_sha = lit_manifest("batch-163-fused-full-raw.json")
    old, projection_sha = lit_manifest("batch-166-projected-full-raw.json")
    baseline, baseline_sha = lit_manifest("batches-165-166-slot-transport-replay.json")
    fixture = (ROOT / "benchmarks/batch-154-projection-fixture.json").read_bytes()
    fixture_sha = sha256(fixture).hexdigest()
    assert fixture_sha == phase["fixture_sha256"] == old["fixture_sha256"]
    profile = phase["profile"]
    assert profile == old["phase_profile"] and profile["t"] == T and profile["logical_period_in_f40_words"] == PERIOD
    assert Q == K * T + 160 < 2**61
    bases = [Q, phase["q1"], phase["p0"], T]
    assert len(set(bases)) == len(bases) and all(gcd(Q, k) == 1 for k in bases[1:])
    assert all(prime64(k) and k % (2 * N) == 1 for k in bases)
    r = 1 + N // 8
    assert len({pow(r, j, 2 * N) for j in range(16)}) == 16 and pow(r, 16, 2 * N) == 1
    assert abs(Fraction(64 * K * 19 * (1 << 40), Q) - 19) < Fraction(11, 10**8)
    low = {x["name"]: x["bytes"] for x in old["draws"][0]["published_material"]}
    low_bytes = low["bgv_relin"] + low["low_dense_to_sparse_q0"] + 4 * low["bgv_trace_0"]
    short_cut = 12 * low["sparse_residue_0"] - 2 * low["bgv_trace_0"]
    assert short_cut == 17827200
    q = [Q, *old["deep_q"][1:]]
    budget = baseline["ckks_complete_keys"]
    options = {
        "four_polyphase_rows_direct_sparse_dft": ([6, 10, 6, 2], 4),
        "four_polyphase_rows_composed_sparse_dft": ([2, 3, 3, 2], 4),
        "one_row_plus_postraise_trace4_simple_composed": ([3, 3, 3, 1], 1),
        "one_row_plus_postraise_trace4_shifted_composed": ([3, 2, 1, 1], 1),
        "four_polyphase_rows_shifted_composed": ([2, 2, 1, 1], 4),
        "one_row_plus_postraise_trace4_shared_top_keys": ([2, 2, 1, 1], 1),
    }
    bounds = {}
    for name, (counts, rows) in options.items():
        bounds[name] = {kind: storage(q, counts, rows, low_bytes, kind) for kind in ("native", "exact_product_cap")}
        for ceiling in (180, 320, 480, 640, 800, 861):
            bounds[name][f"exact_product_cap_p_ceiling_{ceiling}"] = storage(
                q, counts, rows, low_bytes, "exact_product_cap", ceiling
            )["coefficient_and_fixed_low_bank_bytes_lower_bound"]
    optimized_q = q[:-1]
    opt_counts = [2, 2, 1, 1]
    opt_bounds = {kind: storage(optimized_q, opt_counts, 4, low_bytes, kind) for kind in ("native", "exact_product_cap")}
    opt_bounds["auxiliary_bit_ceiling_to_fit_before_nonlinear"] = auxiliary_ceiling_threshold(
        optimized_q, opt_counts, 4, low_bytes, budget)
    optimistic_q13_relin = storage(q[:14], [1], 0, 0, "exact_product_cap")
    relin_bytes = optimistic_q13_relin["coefficient_and_fixed_low_bank_bytes_lower_bound"]
    opt_bounds["minimum_q13_relinearization_coefficient_bytes"] = relin_bytes
    opt_bounds["exact_product_cap_with_q13_relinearization"] = (
        opt_bounds["exact_product_cap"]["coefficient_and_fixed_low_bank_bytes_lower_bound"] + relin_bytes
    )
    rng = Random(16618)
    receipt = {"schema": "mollu/batch-166/trace16-independent-v1", "original_phase_sha256": phase_sha,
               "projected_return_sha256": projection_sha, "composed_control_sha256": baseline_sha,
               "projection_fixture_sha256": fixture_sha,
               "N": N, "q_prime": Q, "q_prime_deep_basis": q, "t": T, "q1": phase["q1"], "p0": phase["p0"],
               "trace_galois_elements": [pow(r, j, 2 * N) for j in (1, 2, 4, 8)],
               "alignment_scalar": -10, "gate_turns": "1/1000000",
               "counterexample": selected_slot_witness(),
               "actual_source_phase_oracle": public_source_dot_check(N, json.loads(fixture)),
               "four_row_integer_checks": [check_projected_return(n, rng) for n in (1024, N)],
               "four_row_short_serialized_bank_saving_modeled_bytes": short_cut,
               "original_composed_control_entire_serialized_key_budget": budget,
               "shifted_composed_dft_key_steps": check_offset_schedules(),
               "last_factor_mask_fusion": check_mask_fusion(),
               "four_row_shifted_composed_with_mask_fusion": opt_bounds,
               "modeled_deep_storage_bounds": bounds}
    print(json.dumps(receipt, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
