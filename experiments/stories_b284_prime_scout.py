"""Check the four frozen B284 prime orders using B283's exact guards."""

import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from math import ceil, prod
from pathlib import Path

from stories_b283_scale_budget import (
    BENCH, FIT_HASH, FIXED, STOCK_HASH, guard_ratios, log2_floor, log_floor_256,
    pinned, plan, prime64, sine_plan, split_primes,
)


SPEC = BENCH.parent / "research/batches/284-prime-scout-spec.md"
RECEIPT = BENCH / "batch-284-prime-scout.json"
B281_HASH = "4014455887ac556c45d84896152f5b1bad72bbdc42b112dc80552ef5c796ad70"
B283_HASH = "4e9e9bc01611f2a28aa761c80c78dd00687a576e2a9875694fa4d62314dc94b2"
STRIDE = 32768
LOG_F, LOG_O = 24, 33
POSITIONS = (6, 7, 8, 9, 2, 10, 11, 3, 12, 4)
ROSTER = (None, (11, 3), (4, 12), (2, 9))


def prime_at_or_above(lo, excluded):
    start = lo + (1 - lo) % STRIDE
    for p in range(start, start+1024*STRIDE, STRIDE):
        if p < 2**61 and p not in excluded and prime64(p):
            return p
    raise ValueError("splitting prime search exhausted the frozen 1024 candidates")


def monomial_rows(cosine, inverse):
    columns = []
    for j in range(17):
        values = [2**int(i == j) for i in range(17)]
        observed = guard_ratios(values[:15], values[15].bit_length()-1, values[16].bit_length()-1,
                                cosine, inverse)
        exponents = tuple(log2_floor(v) for v in observed)
        assert [F(2)**x for x in exponents] == observed
        columns.append(exponents)
    assert columns[0] == columns[1] == columns[14] == (0,)*22
    return list(zip(*columns, strict=True))


def choose_size(row_values, rows, index, excluded):
    def ratio(row):
        return prod(F(v)**e for j, (v, e) in enumerate(zip(row_values, row, strict=True))
                    if e and j != index)

    assert all(row[index] <= 0 for row in rows)
    guards = [(ratio(row), -row[index]) for row in rows if row[index] != 0]

    def accepts(value):
        return all(c < value**exponent for c, exponent in guards)

    lo, hi = 1, 2**61-1
    assert accepts(hi)
    while lo < hi:
        mid = (lo+hi)//2
        if accepts(mid):
            hi = mid
        else:
            lo = mid+1
    assert accepts(lo) and (lo == 1 or not accepts(lo-1))
    return lo, prime_at_or_above(lo, excluded)


def screen(fixed, top, floor_top_product, simple_primes, swap, rows, cosine, inverse):
    q0, q1, _, p0 = fixed
    q = [1]*15
    q[0], q[1], q[14] = q0, q1, top
    for index, prime in zip(POSITIONS, simple_primes, strict=True):
        q[index] = prime
    if swap is not None:
        i, j = swap
        q[i], q[j] = q[j], q[i]
    floors = {}
    for index in (13, 5):
        floors[str(index)], q[index] = choose_size([*q, 2**LOG_F, 2**LOG_O], rows, index, {*q, p0})
    all_primes = [*q,p0]
    assert len(set(all_primes)) == 16 and all(x < 2**61 and x % STRIDE == 1 and prime64(x) for x in all_primes)
    exact = guard_ratios(q, LOG_F, LOG_O, cosine, inverse)
    assert exact == [prod(F(v)**e for v, e in zip([*q, 2**LOG_F, 2**LOG_O], row, strict=True) if e)
                     for row in rows]
    sine = sine_plan(q, 13, 2**LOG_F, cosine)
    final = plan(q, 5, 2**LOG_F, inverse, False, F(2**(8*LOG_O)))
    strict = all(x < 1 for x in exact)
    assert strict == (sine["first_non_strict"] is None and final["first_non_strict"] is None)
    magnitude = prod(all_primes)
    lower_qp = int(256 * log_floor_256(magnitude))
    lower_scalar = int(256 * log_floor_256(prod(q[2:14])))
    report = {"swap": list(swap) if swap else None, "q": q, "p": [p0],
              "minimum_integers_before_prime_rounding": floors,
              "qp_product": str(magnitude), "log2_qp_bracket_units_1_256": [lower_qp, lower_qp+1],
              "log2_scalar_product_bracket_units_1_256": [lower_scalar, lower_scalar+1],
              "max_power_over_baby_eighth_power_by_stage": [str(max(y)) for y in (exact[:11], exact[11:])],
              "cosine": sine, "inverse": final,
              "passes": strict and magnitude <= 2**430 and floor_top_product <= top*2**LOG_F}
    if strict:
        assert sine["modeled_q_after_double_angles"] == 5 and sine["requested_scale_satisfied"]
        assert final["modeled_output_q"] == 1 and final["requested_scale_satisfied"]
    return report


def run():
    b281 = pinned(BENCH/"batch-281-wide-energy-replay.json", B281_HASH)["geometry_and_prices"]
    certificate = pinned(BENCH/"batch-283-scale-budget.json", B283_HASH)
    b281_q = b281["high_q"]
    fixed = b281_q[0], b281_q[1], b281_q[-1], b281["high_p"][0]
    assert len(b281_q) == 15 and len(b281["high_p"]) == 1
    assert fixed == tuple(certificate["fixed_q0_q1_q14_p"]) == FIXED
    stock = pinned(BENCH/"batch-268-stock-refresh-screen-raw.json", STOCK_HASH)
    fit = pinned(BENCH/"batch-272-fused-inverse.json", FIT_HASH)
    cosine = tuple(map(F, stock["profiles"][47]["cos_exact_dyadic"][:29]))
    inverse = tuple(F(int(n), 2**40) for n in
                    next(r for r in fit["fits"] if r["degree"] == 15)["quantized_monomial_numerators_in_2^-40"])
    rows = monomial_rows(cosine, inverse)
    simple_primes = split_primes()[:10]
    floor_top_product = 2**20*fixed[2]
    top = prime_at_or_above(ceil(F(floor_top_product, 2**LOG_F)), fixed)
    attempts = [screen(fixed, top, floor_top_product, simple_primes, swap, rows, cosine, inverse) for swap in ROSTER]
    passing = [row for row in attempts if row["passes"]]
    selected = min(passing, key=lambda row: int(row["qp_product"])) if passing else None
    output_product_half_modulus_multiple = F(fixed[0]*fixed[1], 2**(1+51+LOG_O))
    return {"schema": "mollu/b284-exact-prime-scout/v1", "spec_sha256": sha256(SPEC.read_bytes()).hexdigest(),
            "b281_sha256": B281_HASH, "b283_sha256": B283_HASH, "stock_sha256": STOCK_HASH,
            "b272_sha256": FIT_HASH, "f": 2**LOG_F, "output": 2**LOG_O,
            "top": top, "p": [fixed[3]], "cts_scale_times_top_ratio_to_b281": str(F(top*2**LOG_F, floor_top_product)),
            "half_q1_product_over_residual_and_output_scales": str(output_product_half_modulus_multiple),
            "profiles": attempts, "selected_q": selected["q"] if selected else None}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = run()
    if args.verify:
        assert result == json.loads(RECEIPT.read_text()), "B284 exact prime-scout receipt changed"
    else:
        print(json.dumps(result, indent=2, allow_nan=False))
