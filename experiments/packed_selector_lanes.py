"""Exact screen of independently addressed, shared-key selector lanes."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import median


ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT / "benchmarks/batch-229-packed-selector.json"


def mul(a, b, modulus):
    n = len(a)
    out = [0]*n
    for i, ai in enumerate(a):
        for j, bj in enumerate(b):
            index, sign = (i+j, 1) if i+j < n else (i+j-n, -1)
            out[index] += sign*ai*bj
    return tuple(c % modulus for c in out)


def add(a, b, modulus):
    return tuple((x+y) % modulus for x, y in zip(a, b, strict=True))


def scale(a, k, modulus):
    return tuple(k*x % modulus for x in a)


def center(x, modulus):
    return (x + modulus//2) % modulus - modulus//2


def lower(aq, ap, q, p):
    return tuple((u-center(v, p))*pow(p, -1, q) % q for u, v in zip(aq, ap, strict=True))


def join(even, odd):
    return tuple(x for group in zip(even, odd, strict=True) for x in group)


def diagonal(poly):
    return join(poly, (0,)*len(poly))


def project(poly, alpha, modulus):
    return add(poly[::2], mul(poly[1::2], alpha, modulus), modulus)


def crt_pack(u, v, alpha, modulus):
    alpha_inv = mul(alpha, (0, -1), modulus)  # alpha² = Y
    half = pow(2, -1, modulus)
    return join(scale(add(u, v, modulus), half, modulus),
                mul(scale(add(u, scale(v, -1, modulus), modulus), half, modulus), alpha_inv, modulus))


def phase(ct, secret, modulus):
    return add(ct[0], mul(ct[1], secret, modulus), modulus)


def rows_for_bit(secret, bit, q, p):
    qp = q*p
    rows = []
    errors = ((2, -1), (-2, 3))
    for mask, payload, error in zip(((103, 82), (171, 302)), ((1, 0), secret), errors, strict=True):
        body = add(add(scale(payload, p*bit, qp), error, qp), scale(mul(mask, secret, qp), -1, qp), qp)
        rows.append((body, mask))
        assert phase((body, mask), secret, qp) == add(scale(payload, p*bit, qp), error, qp)
    return rows, errors


def external_product(ct, rows, q, p):
    # Here each Q component is the single unsigned native digit. Its
    # coefficients are integers until evaluated in the active Q/P limbs.
    raw = tuple(add(mul(ct[0], rows[0][j], q*p), mul(ct[1], rows[1][j], q*p), q*p) for j in range(2))
    return tuple(lower(a, a, q, p) for a in raw), raw


def exact_replay():
    q, p = 17, 41
    y, x = (0, 1), (0, 1, 0, 0)
    alphas = {q: (3, 3), p: (12, 12)}
    hom_checks = 0
    for modulus, alpha in alphas.items():
        minus = scale(alpha, -1, modulus)
        assert mul(alpha, alpha, modulus) == mul(minus, minus, modulus) == y
        basis = [tuple(int(j == i) for j in range(4)) for i in range(4)]
        for a in basis:
            u, v = (project(a, root, modulus) for root in (alpha, minus))
            assert crt_pack(u, v, alpha, modulus) == a
            for b in basis:
                for root in (alpha, minus):
                    assert project(mul(a, b, modulus), root, modulus) == mul(
                        project(a, root, modulus), project(b, root, modulus), modulus)
                    hom_checks += 1
        table = crt_pack((4, 7), (12, 8), alpha, modulus)
        rotate = crt_pack(y, (0, modulus-1), alpha, modulus)  # distinct +1 and -1 lane rotations
        after = mul(table, rotate, modulus)
        assert project(after, alpha, modulus) == mul((4, 7), y, modulus)
        assert project(after, minus, modulus) == mul((12, 8), (0, modulus-1), modulus)

    wide_lower = project(lower((0,)*4, x, q, p), alphas[q], q)
    lane_lower = lower((0, 0), project(x, alphas[p], p), q, p)
    assert wide_lower == (2, 2) and lane_lower == (8, 8)
    q_lift = project(x, alphas[p], p)
    lane_lift = project(x, alphas[q], q)
    assert q_lift == (12, 12) and lane_lift == (3, 3)

    secret = (0, 1)
    assert {project(diagonal(secret), a, m) for m, alpha in alphas.items()
            for a in (alpha, scale(alpha, -1, m))} == {secret}
    old = (((4, 7), (8, 9)), ((12, 8), (2, 13)))
    shifts = (y, (0, -1))
    comparisons = 0
    sample = None
    crt_failure = None
    for bit in (0, 1):
        rows, errors = rows_for_bit(secret, bit, q, p)
        diffs = tuple(tuple(add(mul(c, r, q), scale(c, -1, q), q) for c in ct) for ct, r in zip(old, shifts, strict=True))
        wide_rows = tuple(tuple(diagonal(c) for c in row) for row in rows)
        together, raw = external_product(tuple(join(a, b) for a, b in zip(*diffs, strict=True)),
                                         wide_rows, q, p)
        after = []
        switched = []
        for lane, (ct, diff) in enumerate(zip(old, diffs, strict=True)):
            separate, accum = external_product(diff, rows, q, p)
            assert tuple(c[lane::2] for c in together) == separate
            assert tuple(c[lane::2] for c in raw) == accum
            rho = tuple(tuple(center(c, p) for c in part) for part in accum)
            delta = add(mul(diff[0], errors[0], q), mul(diff[1], errors[1], q), q)
            residual = scale(add(delta, scale(phase(rho, secret, q), -1, q), q), pow(p, -1, q), q)
            current = tuple(add(c, d, q) for c, d in zip(ct, separate, strict=True))
            ideal = add(phase(ct, secret, q), scale(phase(diff, secret, q), bit, q), q)
            assert phase(current, secret, q) == add(ideal, residual, q)
            switched.append(phase(separate, secret, q))
            after.append({"phase": phase(current, secret, q), "local_error": residual})
            comparisons += 1
        if bit:
            sample = after
            alpha = alphas[q]
            crt_digits = tuple(crt_pack(a, b, alpha, q) for a, b in zip(*diffs, strict=True))
            crt_product, _ = external_product(crt_digits, wide_rows, q, p)
            crt_phase = phase(crt_product, diagonal(secret), q)
            projected = [project(crt_phase, a, q) for a in (alpha, scale(alpha, -1, q))]
            assert crt_digits == ((1, 15, 14, 2), (14, 13, 9, 12))
            assert projected == [(0, 16), (16, 10)] and switched == [(6, 14), (11, 9)]
            crt_failure = {"crt_joined_input_differences": crt_digits, "crt_then_switch_phases": projected,
                           "separate_same_key_switch_phases": switched}
    return {"degree_two_same_secret": secret, "q": q, "p": p, "fixed_prime_product_basis_checks": hom_checks,
            "same_bank_exact_strand_external_products": comparisons, "nonzero_bit_example": sample,
            "reachable_crt_switch_counterexample": crt_failure,
            "q_to_p_lift_wide_then_project": q_lift, "q_to_p_lift_project_then_lift": lane_lift,
            "p_to_q_lower_wide_then_project": wide_lower, "p_to_q_lower_project_then_lower": lane_lower}


def max_negacyclic_degree(prime):
    return ((prime-1) & -(prime-1))//2


def read(name):
    return json.loads((ROOT / "benchmarks" / name).read_bytes())


def model():
    b220 = read("batch-220-protected-carrier-native.json")
    b227 = read("batch-227-native-direct-carry-raw.json")
    b168 = read("batch-168-shared-weighted-replay.json")
    q, p, r = (b220[n] for n in ("q", "p", "aux"))
    n, addresses = b227["physical_degree"], 32*8
    assert (q, p, n) == (b227["q"], b227["p"], 512) and b227["execution_ok"]
    d, c = b227["donor"], b227["carry"]
    gain, carry = d["donor_carrier_external_products"], c["signed_external_products"]
    assert (gain, carry) == (d["binary_projected_dimension"]*b220["rank"],
                             2*n*b227["logical_degree"]//n) == (21984, 4096)
    roots = {name: max_negacyclic_degree(prime) for name, prime in (("q", q), ("p", p), ("r", r))}
    outer_gain = min(roots.values())//n
    outer_carry = min(roots["q"], roots["p"])//n
    gain_rows = addresses*gain
    carry_rows = addresses*carry
    independent = n*(gain_rows+carry_rows)
    packed = (gain_rows//outer_gain)*(n*outer_gain) + (carry_rows//outer_carry)*(n*outer_carry)
    assert independent == packed

    base = sum(k["bytes"] for k in d["issued_b220_keys"])
    signed, trace = c["native_signed_selector_bank"]["bytes"], sum(k["bytes"] for k in c["constant_trace_keys"])
    union = base+signed+trace
    native = [x["shared_weighted"] for x in b168["paired"]]
    kbytes, products, rescales = (set(x[i] for x in native) for i in ("serialized_key_bytes", "ct_products", "rescales"))
    assert len(kbytes) == len(products) == len(rescales) == 1
    ref, = kbytes
    # Component/limb raw storage only, before headers and all other keys.
    gain_coeff_bytes = d["binary_projected_dimension"]*2*2*3*n*8
    carry_coeff_bytes = n*2*4*2*n*8
    return {"queries": 32, "independent_heads": 8, "optimistic_carries_per_address": 1, "addresses": addresses,
            "native_prime_root_caps": roots,
            "crt_lanes_per_degree_512_strand": {"gain_qpr": outer_gain, "carry_qp": outer_carry},
            "crt_lanes_per_unsplit_logical_state": {"gain_qpr": outer_gain//b220["rank"],
                                                        "carry_qp": outer_carry*n//b227["logical_degree"]},
            "degree_512_external_products": {"gain": gain_rows, "carry": carry_rows},
            "optimistic_wide_calls_by_packing_corresponding_strands": {"gain": gain_rows//outer_gain,
                                                                       "carry": carry_rows//outer_carry},
            "degree_coefficient_visits": {"gain": n*gain_rows, "carry": n*carry_rows,
                                            "independent": independent, "packed": packed},
            "modeled_transformed_limb_coefficient_visits": n*(12*gain_rows+10*carry_rows),
            "existing_single_serialized_bank_bytes": union,
            "difference_over_b168_bytes": union-ref,
            "degree_wide_bank_coefficient_bytes_before_headers": {
                "gain": gain_coeff_bytes*outer_gain, "carry": carry_coeff_bytes*outer_carry},
            "b168_full_projection_measured_control": {"serialized_bank_bytes": ref, "ct_products": next(iter(products)),
                                                       "rescales": next(iter(rescales)), "diagnostic_cpu_median_ns": int(median(x["cpu_ns"] for x in native))}}


def replay():
    bound = ["batch-220-protected-carrier-native.json", "batch-227-native-direct-carry-raw.json",
             "batch-168-shared-weighted-replay.json"]
    return {"schema": "mollu/batch-229/packed-selector/v1",
            "decision": "reject_degree_scaled_independent_address_packing_as_arithmetic_improvement",
            "input_sha256": {name: sha256((ROOT / "benchmarks" / name).read_bytes()).hexdigest() for name in bound},
            "toy_ring": exact_replay(), "workload_model": model(), "native_execution": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    # JSON normalization keeps tuples structural in the executable oracle.
    result = json.dumps(replay(), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.verify:
        if result != RECEIPT.read_text():
            raise ValueError("B229 exact replay differs from the archived receipt")
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
