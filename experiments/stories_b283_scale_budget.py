"""Check an exact necessary prime-budget bound for the strict B282 evaluator."""

import argparse
from fractions import Fraction as F
from itertools import count, islice
import json
from math import prod
from pathlib import Path

from projected_trace_storage_screen import prime64
from stories_b278_short_scale import FIT_HASH, STOCK_HASH, log2_floor, pinned, plan, sine_plan


ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
OUTPUT = BENCH / "batch-283-scale-budget.json"
FIXED = (17179672577, 9007199253921793, 562949952798721, 9007199252840449)
WEIGHTS = {
    2: "1/80", 12: "1/48",
    22: "5/6", 23: "2/3", 24: "1/3", 26: "79/80", 27: "39/40",
    28: "19/20", 29: "9/10", 30: "4/5", 31: "7/10", 32: "2/5", 35: "1/6",
}


def guard_ratios(q, log_f, log_output, cosine, inverse):
    ratios = []
    f = 2**log_f
    sine_plan(q, 13, f, cosine, strict_guard_ratios=ratios)
    plan(q, 5, f, inverse, False, F(2**(8*log_output)), strict_guard_ratios=ratios)
    return ratios


def split_primes():
    return list(islice((q for q in count(32769, 32768) if prime64(q)), 12))


def log_floor_256(q):
    return F((q**256).bit_length()-1, 256)


def replay():
    stock = pinned(BENCH / "batch-268-stock-refresh-screen-raw.json", STOCK_HASH)
    cosine = tuple(map(F, stock["profiles"][47]["cos_exact_dyadic"][:29]))
    fit = pinned(BENCH / "batch-272-fused-inverse.json", FIT_HASH)
    selected = next(row for row in fit["fits"] if row["degree"] == 15)
    inverse = tuple(F(int(n), 2**40) for n in selected["quantized_monomial_numerators_in_2^-40"])
    assert len(cosine) == 29 and len(inverse) == 16

    def ratios_at_basis(column=None):
        logs = [int(i == column) for i in range(17)]  # Q0 through Q14, F, requested output.
        return guard_ratios([2**v for v in logs[:15]], logs[15], logs[16], cosine, inverse)

    exact_base = ratios_at_basis()
    assert exact_base == [1]*22
    columns = [
        [log2_floor(value) for value in ratios_at_basis(i)]
        for i in range(17)
    ]
    for i, column in enumerate(columns):
        assert [F(2)**exponent for exponent in column] == ratios_at_basis(i)
    assert columns[0] == columns[1] == columns[14] == [0]*22
    primes = split_primes()
    assert all(q % 32768 == 1 and prime64(q) for q in FIXED)
    assert len(set((*FIXED, *primes))) == 16
    q = [*FIXED[:2], *primes, FIXED[2]]
    for log_f, log_output in [(20, 20), (21, 32), (24, 33)]:
        values = list(map(F, [*q, 2**log_f, 2**log_output]))
        for row, observed in zip(zip(*columns, strict=True),
                                 guard_ratios(q, log_f, log_output, cosine, inverse),
                                 strict=True):
            assert prod(base**exponent for base, exponent in zip(values, row, strict=True)) == observed

    # The left-hand vector order is [log Q2 .. log Q13, log output].
    # Modeled nonstrict guards have A*x >= f_coefficient*log F.
    a = [[-v for v in row] for row in zip(*columns[2:14], columns[16], strict=True)]
    f_terms = list(columns[15])
    constants = [0]*22
    for i in range(13):
        a.append([int(i == j) for j in range(13)])
        f_terms.append(int(i == 12))
        constants.append(16 if i < 12 else 0)
    a.append([0]*12 + [-1])
    f_terms.append(0)
    constants.append(-33)
    weights = [F(WEIGHTS.get(i, "0")) for i in range(len(a))]
    assert all(w >= 0 for w in weights)
    assert [sum(w*row[j] for w,row in zip(weights,a,strict=True)) for j in range(13)] == [1]*12+[0]
    slope = sum(w*v for w,v in zip(weights,f_terms,strict=True))
    intercept = sum(w*b for w,b in zip(weights,constants,strict=True))
    correction = sum(w*(log_floor_256(q)-16)
                     for w,q in zip(sorted(weights[22:34], reverse=True), primes, strict=True))
    lower = 24*slope + intercept + correction
    allowed = F(430)-log_floor_256(prod(FIXED))
    assert slope == F(209,48) > 0
    assert lower == F(3748711,15360) and lower > allowed
    return {"schema": "mollu/b283-strict-scale-budget/v1",
            "fixed_q0_q1_q14_p": list(FIXED), "input_log_scale_lower": 24,
            "output_log_scale_upper": 33, "modeled_stock_guard_count": 22,
            "scalar_indices": list(range(2, 14)), "distinct_split_primes_lower": primes,
            "weights_by_zero_based_guard_index": {str(i): weight for i, weight in WEIGHTS.items()},
            "slope_bits_per_input_log_scale": str(slope),
            "linear_bound_intercept": str(intercept),
            "ordered_prime_correction": str(correction),
            "width_lower_at_input_log24": str(lower), "width_allowed_upper": str(allowed),
            "decision": "fixed-endpoint-strict-profile-excluded"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = replay()
    if args.verify:
        assert result == json.loads(OUTPUT.read_text()), "B283 exact certificate changed"
    else:
        print(json.dumps(result, indent=2))
