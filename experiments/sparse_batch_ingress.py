"""Exact sparse packed ingress and the direct BatchBoot geometry budget."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import random
from zipfile import ZipFile

from experiments.aligned_odd_carrier_screen import code_at
from experiments.batchboot_mask import ARCHIVE_SHA256
from experiments.periodic_state_screen import ROOT, QK_FIXTURE, center, digest, read
from experiments.taylor_weighted_return_screen import guard, taylor_intervals


ARCHIVE = "benchmarks/batch-235-sparse-batch-ingress.json"
SPEC = "research/batches/235-sparse-batch-ingress-spec.md"
B178 = "benchmarks/batch-178-module-sign-raw.json"
B221 = "benchmarks/batch-221-split-residual-replay.json"
B229 = "benchmarks/batch-229-packed-selector.json"
C_HARDENED = "experiments/batchboot_signed_main.c"
N, RANK, TURN = 16384, 16, 32768
OUTER = N // RANK
Q0, Q1, T = 2303098641060364289, 576460752304439297, 70368744570881
Q, P, R = 87961108481, 4503599627763713, 2305843009211662337
FIELDS = (1249, 1409, 1601)


def sparse(values):
    return {j: word for j, word in enumerate(values) if word}


def combine(*polynomials):
    total = Counter()
    for poly in polynomials:
        total.update(poly)
    return {j: x % Q0 for j, x in total.items() if x % Q0}


def scale(poly, k):
    return {j: x * k % Q0 for j, x in poly.items() if x * k % Q0}


def mul(a, b):
    total = Counter()
    for i, x in a.items():
        for j, y in b.items():
            index = i + j
            total[index % N] += x * y if index < N else -x * y
    return {j: x % Q0 for j, x in total.items() if x % Q0}


def relocate(poly, exponent):
    return {(k % N): (-x if k // N % 2 else x) % Q0 for k, x in
            ((exponent(j), x) for j, x in poly.items())}


def phase(ct, key):
    return combine(ct[0], mul(ct[1], key))


def issue(message, source, mask):
    """Issue an exact phase fixture, with no encryption-sampler claim."""
    return combine(message, scale(mul(mask, source), -1)), mask


def add(a, b, sign=1):
    return tuple(combine(x, scale(y, sign)) for x, y in zip(a, b, strict=True))


def attach(body, mask, key):
    return add((body, {}), tuple(mul(mask, row) for row in key))


def auto(ct, g, key):
    body, mask = (relocate(poly, lambda j: j * g) for poly in ct)
    return attach(body, mask, key)


def labels():
    return [word for j in range(128)
            if 16 * (word := sum((j >> d & 1) * 3**d for d in range(7))) + 14 < N]


def build_source(records):
    """Three encrypted operand groups and exact, public evaluation-row algebra at q0."""
    rng = random.Random(235)

    def mask(degree):
        return {j: rng.randrange(1, Q0) for j in rng.sample(range(N), degree)}

    dense, low = mask(7), {16 * j + 1: 1 for j in range(31, 993, 31)}
    assert len(low) == 32 and Q0 == 32729 * T + 40
    relin = issue(mul(dense, dense), dense, mask(3))
    g, h = N + 1, N // 2 + 1
    galois = {a: issue(relocate(dense, lambda j: a * j), dense, mask(3)) for a in (g, h)}
    lb = labels()
    dots, jobs = [], []
    for start in range(0, 256, len(lb)):
        query, previous, current = {}, {}, {}
        group = start // len(lb)
        for local, word in enumerate(lb[:256 - start]):
            index = start + local
            record, head = records[index // 8], index % 8
            ops = (record["query_f20"][head], record["previous_key_f20"][head],
                   record["current_key_f20"][head])
            for d, (x, y, z) in enumerate(zip(*ops, strict=True)):
                query[8 * word + d] = x
                previous[8 * word + 7 - d] = y
                current[8 * word + 7 - d] = z
            jobs.append((16 * word + group, record["tokens"], head, record["new_gap_f40"][head]))
        q, k0, k1 = (issue(scale(poly, pow(T, -1, Q0)), dense, mask(4))
                      for poly in (query, previous, current))
        a, b = q
        c, d = add(k0, k1, -1)
        body = mul(a, c)
        linear = combine(mul(a, d), mul(b, c))
        quadratic = mul(b, d)
        dots.append(tuple(scale(poly, T) for poly in
                          add((body, linear), tuple(mul(quadratic, row) for row in relin))))

    outer = []
    for i in range(2):
        parts = [tuple(relocate(poly, lambda j: j + b * (1 + i * 3 * N // 2) - 7) for poly in ct)
                 for b, ct in enumerate(dots)]
        even, odd = add(parts[0], parts[2]), parts[1]
        left = add(even, odd)
        right = auto(add(even, odd, -1), g, galois[g])
        outer.append(add(left, right))
    source = add(outer[0], auto(outer[1], h, galois[h]))
    body, a = (scale(x, -10) for x in source)
    converted = attach(body, a, issue(dense, low, mask(4)))
    # Add one issued zero so all public mask coordinates exercise rounding.
    # The zero's coefficients are diagnostic and carry the same declared low key.
    converted = add(converted, issue({}, low, mask(N)))
    decoded = phase(converted, low)
    assert len(jobs) == 256 and len({row[0] for row in jobs}) == 256
    assert all(decoded.get(i, 0) == 32729 * m % Q0 for i, _, _, m in jobs)
    return converted, low, jobs


def round_address(word):
    return ((word % Q0) * TURN + Q0 // 2) // Q0 % TURN


def shifts(values, d, modulus):
    """The exponent changes sign on an outer negacyclic wrap."""
    size = len(values)
    out = [0] * size
    for i, value in enumerate(values):
        wrap, j = divmod(i + d, size)
        out[j] = (-value if wrap % 2 else value) % modulus
    return out


def extract_module(body, mask, residue):
    a = [mask[(residue - j) % RANK::RANK] for j in range(RANK)]
    # The positive rotation by Y multiplies the last coefficient by -1.
    return body[residue::RANK], [shifts(poly, 1, TURN) if residue < j else poly
                                 for j, poly in enumerate(a)]


def encrypted_action(body, masks, support):
    """Noiseless exponent action of Algorithm 3, separated by secret sign."""
    state = body[:]
    for a, terms in zip(masks, support, strict=True):
        for sign in (1, -1):
            positions = [j for j, x in terms if x == sign]
            cursor = 0
            for j in positions:
                state = shifts(state, cursor - j, TURN)
                state = [(x + sign * y) % TURN for x, y in zip(state, a, strict=True)]
                cursor = j
            state = shifts(state, cursor, TURN)
    return state


def scalar_phase(body, mask, secret, i, previous_column=None):
    j = i if previous_column is None else previous_column
    return (body[i] + sum(x * mask[(j - k) % N] * (1 if j >= k else -1)
                          for k, x in secret.items())) % TURN


def probe():
    supports, _, radius = guard()
    fixture = read(QK_FIXTURE)
    source, secret, jobs = build_source(fixture["pairs"])
    body, mask = ([round_address(x.get(j, 0)) for j in range(N)] for x in source)
    parts = [[] for _ in range(RANK)]
    for i, x in sorted(secret.items()):
        parts[i % RANK].append((i // RANK, x))
    module = [extract_module(body, mask, g) for g in range(3)]
    output = [encrypted_action(b, a, parts) for b, a in module]
    no_wrap = [encrypted_action(body[g::RANK], [mask[(g-j) % RANK::RANK] for j in range(RANK)], parts)
               for g in range(3)]
    bounds = taylor_intervals(max(abs(a) for head in supports for a in head))
    first_pair = []
    peak_delta = 0
    wrap_misses = 0
    distinct_masks = {0, 432}
    produced = []
    for i, tokens, head, gap in jobs:
        g, j = i % RANK, i // RANK
        address = scalar_phase(body, mask, secret, i)
        assert output[g][j] == address
        signed = center(address, TURN)
        assert signed in supports[head]
        discrepancy = abs(center(address * (1 << 46) - gap * TURN, TURN * (1 << 46)))
        assert discrepancy <= radius * TURN * (1 << 40)
        peak_delta = max(peak_delta, discrepancy)
        wrap_misses += no_wrap[g][j] != address
        code = code_at(signed, bounds)
        produced.append(code)
        if i in distinct_masks:
            other = scalar_phase(body, mask, secret, i, 0)
            first_pair.append({"coefficient": i, "head": head, "tokens": tokens, "F40": gap,
                               "address": signed, "rounded_body": body[i], "words": code,
                               "reuse_coefficient_zero_mask_address": center(other, TURN),
                               "omitting_polyphase_wrap_address": center(no_wrap[g][j], TURN)})
    assert len(first_pair) == 2 and first_pair[0]["address"] != first_pair[1]["address"]
    assert first_pair[1]["address"] != first_pair[1]["reuse_coefficient_zero_mask_address"]
    assert wrap_misses > 0
    # Also exercise both signs in the semilinear recurrence with the same public mask.
    signed_secret = {i: (x if count % 2 else -x) for count, (i, x) in enumerate(sorted(secret.items()))}
    signed_parts = [[] for _ in range(RANK)]
    for i, s in signed_secret.items():
        signed_parts[i % RANK].append((i // RANK, s))
    for g, (b, a) in enumerate(module):
        assert encrypted_action(b, a, signed_parts) == [
            scalar_phase(body, mask, signed_secret, RANK * j + g) for j in range(OUTER)
        ]
    return {"checked_actual_operand_layout_phases": len(jobs), "phase_cosets": dict(Counter(i % RANK for i, *_ in jobs)),
            "mixed_sign_ambient_module_checks": 3 * OUTER, "no_wrap_misses": wrap_misses,
            "polyphase_secret_support": parts, "witnesses": first_pair,
            "max_address_delta_numerator_denominator": [peak_delta, TURN * (1 << 46)],
            "low_mask_sha256": sha256(json.dumps(mask, separators=(",", ":")).encode()).hexdigest()}, produced


def stock_templates(path):
    if sha256(path.read_bytes()).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("BatchBoot archive SHA-256 mismatch")
    with ZipFile(path) as bundle:
        source = bundle.read("src/function.c")
    code = source.decode()
    template_count = sum(f"enc[{i}] = {name}" in code for i, name in enumerate(
        ("trgsw_new_sample(0, ", "trgsw_new_sample(1, ", "tau_trgsw_new_sample(0, ", "tau_trgsw_new_sample(1, ")
    ))
    assert template_count == 4
    assert "ptr->k0 = bsk[rows[0]][0]" in code and "ptr->k0 = bsk[rows[i]][0]" in code
    return {"archive_sha256": ARCHIVE_SHA256, "function_c_sha256": sha256(source).hexdigest(),
            "reused_selector_templates": template_count, "branch_list_references_shared_templates": True}


def trace_indices(n):
    return [1 + n // (1 << j) for j in range(n.bit_length() - 1)]


def trace_polynomial(words, modulus):
    n = len(words)
    for g in trace_indices(n):
        acted = [0] * n
        for i, x in enumerate(words):
            wrap, index = divmod(i*g, n)
            acted[index] = -x if wrap % 2 else x
        words = [(x + y) % modulus for x, y in zip(words, acted, strict=True)]
    return [x * pow(n, -1, modulus) % modulus for x in words]


def return_model(codes):
    # An even-limb projection commutes with multiplying by an even secret.
    # Verify the compatibility on both actual prime limbs at a small degree.
    for modulus in (Q, P):
        for j in range(16):
            for k in range(8):
                idx = (j + 2*k) % 16
                if j % 2:
                    assert idx % 2
                else:
                    assert idx == 2 * ((j//2 + k) % 8) and ((j + 2*k) >= 16) == ((j//2 + k) >= 8)
            unit = [int(j == k) for k in range(16)]
            expected = [int(j == 0), *([0] * 7)]
            assert trace_polynomial(unit, modulus)[::2] == trace_polynomial(unit[::2], modulus) == expected
        assert modulus % (2*N) == 1
    for t in FIELDS:
        primitive = next(pow(k, (t-1)//32, t) for k in range(2, t) if pow(k, (t-1)//2, t) == t-1)
        roots = [pow(primitive, 2*j+1, t) for j in range(16)]
        for channel in (0, 1):
            for panel in (0, 1):
                for head in range(8):
                    vals = [codes[128*panel + 8*j + head][channel] for j in range(16)]
                    coefficients = [sum(v * pow(r, -ell, t) for r, v in zip(roots, vals, strict=True))
                                    * pow(16, -1, t) % t for ell in range(16)]
                    coordinates = [512*ell + head for ell in range(16)]
                    assert coordinates[-1] < 8192
                    assert [sum(v * pow(r, ell, t) for ell, v in enumerate(coefficients)) % t
                            for r in roots] == [v % t for v in vals]
    galois = trace_indices(N)
    full_keys = len(galois) * 2 * 2 * 3 * N * 8
    small_galois = trace_indices(N // 2)
    small_keys = len(small_galois) * 2 * 2 * 3 * (N // 2) * 8
    native_tail = read(B221)["key_bytes"]["actual_common_key"]
    maps = 3 * 2 * 256
    return {"field_primes": FIELDS, "ring_degree": [N, 8192], "Q": Q, "P": P, "switch_auxiliary_R": R,
            "galois_elements": galois, "expanded_trace_key_coefficient_bytes": full_keys,
            "seeded_trace_body_bytes": full_keys // 2, "B221_shared_low_relin_serialized_bytes": native_tail,
            "trace_actions": maps * len(galois), "even_limb_extractions": maps,
            "public_lagrange_polynomial_multiplies": maps, "interpolated_field_samples_verified": maps,
            "review_project_first": {"galois_elements": small_galois, "trace_actions": maps * len(small_galois),
                                     "expanded_trace_key_coefficient_bytes": small_keys,
                                     "seeded_trace_body_bytes": small_keys // 2,
                                     "small_ring_trace_order_basis_checks": 32},
            "conditional_return_tensor_tail": {
                "QP_tensors": 12, "QP_encrypted_mean_adds": 6, "degree_two_centered_P_lowers": 12,
                "low_relinearizations": 12, "encrypted_skip_adds": 6,
            }}


def budget(stock, ret):
    observed = read(B178)
    keys = ("bgv_relin", "low_dense_to_sparse", "trace_even", "trace_outer")
    upstream = sum(k["bytes"] for k in observed["blocks"][0]["published_keys"] if k["name"] in keys)
    assert observed["q_source"] == Q0 and upstream == 3408496
    model = read(B229)["workload_model"]
    incumbent = model["b168_full_projection_measured_control"]
    gap_positions = list(range(31, 993, 31))
    v = [y-x for x, y in zip([0, *gap_positions[:-1]], gap_positions, strict=True)]
    digits = sum((x.bit_length() + 1)//2 for x in v)
    tail_digits = (gap_positions[-1].bit_length() + 1)//2
    assert len(v) == 32 and digits == 96 and tail_digits == 5
    digits_fixed = (32 + RANK) * 5
    assert len({(0-d) % OUTER for d in range(4**5)}) == OUTER
    spectra = 7
    storage = {}
    for degree in (N, 512):
        for description, count in (("witness_excluding_tail", digits), ("fixed_unsigned", digits_fixed)):
            body_bytes = degree * spectra * count * 2 * 8
            storage[f"{degree}_{description}"] = {"rank_one_torus_seeded_body": body_bytes,
                                                "rank_one_torus_expanded": 2 * body_bytes,
                                                "rank_one_qPR_seeded_body": 3 * body_bytes,
                                                "rank_one_qPR_expanded": 6 * body_bytes}
    stock_public = stock["reused_selector_templates"] * N * 4 * 8
    work = {name: {"four_way_external_products": 3 * OUTER * count * 4,
                   "large_carrier_coefficient_visits": 3 * OUTER * count * 4 * N,
                   "equivalent_small_strand_external_products": 3 * OUTER * count * 4 * (N // 512)}
            for name, count in (("witness_excluding_tail", digits), ("fixed_unsigned", digits_fixed))}
    assert storage[f"{N}_witness_excluding_tail"]["rank_one_torus_seeded_body"] > incumbent["serialized_bank_bytes"]
    compact = storage["512_fixed_unsigned"]["rank_one_qPR_seeded_body"]
    compact += upstream + ret["seeded_trace_body_bytes"] + ret["B221_shared_low_relin_serialized_bytes"]
    smaller_return = compact - ret["seeded_trace_body_bytes"] + ret["review_project_first"]["seeded_trace_body_bytes"]
    return {"upstream_serialized_B178": upstream, "B168_measured_comparator": incumbent,
            "support_positions_in_one_outer_component": gap_positions, "witness_radix_four_digits_excluding_tail": digits,
            "witness_tail_digits": tail_digits, "fixed_unsigned_radix_four_digits": digits_fixed,
            "stock_reused_templates_expanded_words_bytes": stock_public, "fresh_spectra_per_digit": spectra,
            "outer_positions_required_by_one_arbitrary_hidden_ten_bit_shift": OUTER,
            "storage": storage, "work": work,
            "seeded_small_strand_QPR_plus_trace_and_measured_keys_stress_bytes": compact,
            "seeded_small_strand_with_project_first_return_stress_bytes": smaller_return,
            "prior_B229_gain_and_carry_coefficient_visits": model["degree_coefficient_visits"]["independent"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batchboot", required=True, type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    probe_result, emitted_codes = probe()
    stock = stock_templates(args.batchboot)
    ret = return_model(emitted_codes)
    files = (SPEC, C_HARDENED, B178, B221, B229, QK_FIXTURE, "experiments/sparse_batch_ingress.py",
             "experiments/batchboot_mask.py", "experiments/taylor_weighted_return_screen.py",
             "experiments/quantized/stories_module_sign_return_test.go",
             "experiments/quantized/stories_packed_gain_ingress_test.go",
             "experiments/quantized/stories_aligned_torus_test.go",
             "experiments/quantized/stories_b219_small_field_receiver_test.go")
    out = {"schema": "mollu/batch-235/sparse-batch-ingress/v1", "source_q_chain": [Q0, Q1],
           "source_auxiliary_prime": R, "source_active_phase_q": Q0, "source_plaintext_prime": T,
           "source_degree": N, "module_degree": OUTER, "module_rank": RANK, "logical_blind_rotation_turn": TURN,
           "exact_fixture": probe_result, "stock_template_source_audit": stock, "receiver_geometry": ret,
           "cost_model": budget(stock, ret), "source_sha256": {name: digest(name) for name in files}}
    text = json.dumps(out, indent=2, sort_keys=True) + "\n"
    if args.verify:
        if (ROOT / ARCHIVE).read_text() != text:
            raise SystemExit(f"Exact replay differs from {ARCHIVE}")
        print(f"Exact replay matches {ARCHIVE}")
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
