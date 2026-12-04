#!/usr/bin/env python3
"""Exact scale replay of the pinned stock scalar planner. No encrypted operands."""
import argparse
from dataclasses import dataclass, replace
from fractions import Fraction
from functools import cache
import hashlib
from itertools import count, islice
import json
from math import prod
from pathlib import Path

from projected_trace_storage_screen import prime64

ROOT = Path(__file__).resolve().parents[1]
STOCK_HASH = "80c851458a8bda7c430a3d12bb030c4afaf9f88d0cf1cafc567f6790531114ab"
FIT_HASH = "62e9d66617d6e736b5a1b37cb0735c10ccbf9b557b4f24890cd20a64bfd8e955"


def pinned(path, expected_hash):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_hash:
        raise ValueError(f"unexpected contents for {path}")
    return json.loads(raw)


def log2_floor(value):
    numerator, denominator = value.numerator, value.denominator
    estimate = numerator.bit_length() - denominator.bit_length()
    return estimate - (value < Fraction(2)**estimate)


def optimal_split(log_degree):
    low = log_degree // 2
    high = log_degree - low
    base_cost = (1 << low) + (1 << high) + high - 3
    larger_cost = (1 << (low+1)) + (1 << (high-1)) + high - 4
    return low + (base_cost > larger_cost)


@dataclass(frozen=True)
class State:
    level: int
    scale8: Fraction


@dataclass(frozen=True)
class Baby:
    coeffs: tuple
    state: State


def plan(q, level, f, coeffs, cheb, target8, *, strict_guard_ratios=None):
    """Giant simulation follows the pinned PatersonStockmeyerPolynomial."""
    degree = len(coeffs) - 1
    log_degree = degree.bit_length()

    @cache
    def power(n):
        if n == 1:
            return State(level, Fraction(f**8))
        if n & (n-1) == 0:
            a = n // 2
        else:
            a = (1 << ((n-1).bit_length()-1)) - 1
        lhs, rhs = power(a), power(n-a)
        cap = min(lhs.level, rhs.level)
        return State(cap-1, lhs.scale8 * rhs.scale8 / q[cap]**8)

    def split_poly(cs, n):
        remainder = list(cs[:n])
        upper = list(cs[n:])
        if cheb:
            for j in range(1, len(upper)):
                remainder[n-j] -= upper[j]
                upper[j] *= 2
        return tuple(upper), tuple(remainder)

    def recurse(cs, lead, max_degree, split, cap, result8):
        deg = len(cs) - 1
        base = 1 << split
        if deg < base:
            if lead and split > 1 and max_degree > (
                (1 << max_degree.bit_length()) - (base//2)
            ):
                return recurse(cs, lead, max_degree, optimal_split(deg.bit_length()), cap, result8)
            baby8 = result8 * q[cap]**8 if lead else result8
            state = State(cap, baby8)
            return [Baby(cs, state)], state

        pivot = base
        while pivot <= deg // 2:
            pivot *= 2
        spec = power(pivot)
        upper, lower = split_poly(cs, pivot)
        upper8 = result8 * q[cap if lead else cap+1]**8 / spec.scale8
        upper_babies, u = recurse(upper, lead, max_degree, split, cap+1, upper8)
        product = State(min(u.level-1, spec.level),
                        u.scale8 / q[u.level]**8 * spec.scale8)
        rest_max = pivot-1 if max_degree == deg else max_degree-(deg-pivot+1)
        lower_babies, r = recurse(lower, False, rest_max, split, cap, product.scale8)
        if product.scale8 != r.scale8:
            raise ValueError("inconsistent simulated giant join")
        return upper_babies + lower_babies, product

    babies, _ = recurse(coeffs, True, degree, optimal_split(log_degree),
                        level-(log_degree-1), target8)
    checks = []
    executed_states = []
    for index, baby in enumerate(babies):
        degree = len(baby.coeffs) - 1
        deg_nonzero = degree-int(cheb)
        powers = () if deg_nonzero == 0 else range(degree, 0, -1)
        state = baby.state
        for n in powers:
            if cheb and n % 2:
                continue
            op = power(n)
            ratio8 = op.scale8 / state.scale8
            if strict_guard_ratios is not None:
                strict_guard_ratios.append(ratio8)
            guard = ("rejected" if ratio8 > 1 else
                     "equal_exact_model" if ratio8 == 1 else "strictly_feasible")
            checks.append({"baby": index, "power": n, "baby_q": state.level,
                           "power_q": op.level, "guard": guard,
                           "floor_log2_power_over_baby": log2_floor(ratio8)//8})
            if (strict_guard_ratios is None and guard == "equal_exact_model"
                    and baby.coeffs[n].denominator != 1):
                q_use = min(state.level, op.level)
                state = replace(state, scale8=state.scale8 * q[q_use]**8)
        executed_states.append((degree, state))

    first = next((check for check in checks if check["guard"] != "strictly_feasible"), None)
    output_q = None
    output_scale_matches = None
    if first is None:
        # Executable giant ordering joins adjacent equal-degree babies.
        # The only isolated low-degree baby is promoted as in EvaluateGiantStep.
        nodes = executed_states[::-1]
        while len(nodes) > 1:
            updated = []
            i = 0
            while i < len(nodes):
                deg, lhs = nodes[i]
                if i == len(nodes)-1:
                    updated.append((nodes[i-1][0], lhs))
                    i += 1
                elif deg == nodes[i+1][0]:
                    _, rhs = nodes[i+1]
                    n = 1 << deg.bit_length()
                    x_pow = power(n)
                    scale8 = rhs.scale8 / q[rhs.level]**8 * x_pow.scale8
                    if lhs.scale8 != scale8:
                        raise ValueError("inconsistent exact executable giant join")
                    updated.append((2*n-1, State(min(lhs.level, rhs.level-1, x_pow.level), scale8)))
                    i += 2
                else:
                    updated.append((deg, lhs))
                    i += 1
            nodes = updated
        _, res = nodes[0]
        output_q = res.level - 1
        output_scale_matches = res.scale8 / q[res.level]**8 == target8

    return {"input_q": level, "checks": checks, "first_non_strict": first,
            "modeled_output_q": output_q, "requested_scale_satisfied": output_scale_matches}


def sine_plan(q, level, f, coeffs, *, strict_guard_ratios=None):
    depth = (len(coeffs)-2).bit_length()
    primes = q[level-depth-2:level-depth+1]
    a, b, c = primes
    target8 = Fraction(f * a * b**2 * c**4)
    result = plan(q, level, f, coeffs, True, target8, strict_guard_ratios=strict_guard_ratios)
    output8 = target8
    for prime in reversed(primes):
        output8 = output8**2 / prime**8
    assert output8 == f**8
    out_q = result["modeled_output_q"]
    result["modeled_q_after_double_angles"] = None if out_q is None else out_q-3
    return result


def run():
    stock = pinned(ROOT/"benchmarks/batch-268-stock-refresh-screen-raw.json", STOCK_HASH)
    fit = pinned(ROOT/"benchmarks/batch-272-fused-inverse.json", FIT_HASH)
    profile = stock["profiles"][47]
    assert profile["k"] == 18 and profile["sqrt_2pi"] == 1
    full = tuple(map(Fraction, profile["cos_exact_dyadic"]))
    assert len(full) == 64 and all(c == 0 for c in full[1::2])
    short = full[:29]
    selected = next(p for p in fit["fits"] if p["degree"] == fit["selected_degree"])
    inverse = tuple(Fraction(int(n), 2**40)
                    for n in selected["quantized_monomial_numerators_in_2^-40"])
    assert len(inverse) == 16
    q = [36028797017456641, 9007199253921793]
    q.extend(islice((n for n in count(32769, 32768) if prime64(n)), 14))
    control = sine_plan(q, 14, 2**23, full)["first_non_strict"]
    assert control == {"baby": 2, "power": 2, "baby_q": 12, "power_q": 13,
                       "guard": "rejected", "floor_log2_power_over_baby": 55}
    q.pop()
    p = 9007199252840449
    assert len(set(q+[p])) == 16 and all(x % 32768 == 1 and prime64(x) for x in q+[p])
    assert prod(q)*p < 2**430

    rows = []
    for exponent in range(18, 24):
        f = 2**exponent
        sine = sine_plan(q, 13, f, short)
        inv = plan(q, 5, f, inverse, False, Fraction(f**8))
        if sine["first_non_strict"] is None:
            assert sine["modeled_output_q"] == 8 and sine["requested_scale_satisfied"]
        if inv["first_non_strict"] is None:
            assert inv["modeled_output_q"] == 1 and inv["requested_scale_satisfied"]
        rows.append({"log_f": exponent, "cosine": sine, "f40": inv})

    return {"schema": "mollu/b278-short-scale/v1", "lattigo": "v6.2.0",
            "stock_sha256": STOCK_HASH, "fit_sha256": FIT_HASH, "q": q, "p": [p],
            "qp_product": str(prod(q)*p), "b277_control": control, "profiles": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", type=Path, help="assert receipt equality instead of printing")
    args = parser.parse_args()
    result = run()
    if args.check is None:
        print(json.dumps(result, indent=2))
    elif result != json.loads(args.check.read_text()):
        parser.exit(1, "the replay differs from the archived receipt\n")


if __name__ == "__main__":
    main()
