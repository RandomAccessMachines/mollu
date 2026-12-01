"""Finite exact checks for centered digits and distinct-basis lowering."""

import json
from fractions import Fraction
from itertools import product
from math import gcd, lcm

from experiments.foundations import centered


def check_centered_digits():
    count = 0
    for a, b in product(range(3, 22, 2), repeat=2):
        if gcd(a, b) != 1:
            continue
        modulus = a * b
        a_inverse = pow(a, -1, b)
        b_inverse = pow(b, -1, a)
        for x in range(modulus):
            left, right = centered(x, a), centered(x, b)
            digit = left + a * centered(a_inverse * (right - left), b)
            crt_sum = b * centered(b_inverse * left, a) + a * centered(a_inverse * right, b)
            carry = (crt_sum + modulus // 2) // modulus
            if digit != centered(x, modulus) or digit != crt_sum - carry * modulus:
                raise AssertionError((a, b, x, digit, carry))
            if carry not in (-1, 0, 1):
                raise AssertionError((a, b, x, carry))
            count += 1

    # Values of the union digit on the coordinate inputs determine a linear map.
    pairs = ((1, 0), (0, 1), (1, -1))
    actual = tuple(
        centered(next(x for x in range(15) if x % 3 == u % 3 and x % 5 == v % 5), 15)
        for u, v in pairs
    )
    predicted = (actual[0] - actual[1]) % 7
    if actual != (-5, 6, 4) or predicted != 3:
        raise AssertionError((actual, predicted))
    return count, predicted, actual[2]


def check_combined_lowering():
    q = 11
    count = 0
    for p_left, p_right in ((3, 5), (3, 9), (5, 5), (5, 7)):
        common = lcm(p_left, p_right)
        for left, right in product(range(q * p_left), range(q * p_right)):
            extended = (common // p_left) * left + (common // p_right) * right
            canonical = extended % (q * common)
            merged = (canonical - centered(canonical, common)) // common
            left_rem, right_rem = centered(left, p_left), centered(right, p_right)
            separate = (left - left_rem) // p_left + (right - right_rem) // p_right
            fractional = Fraction(left_rem, p_left) + Fraction(right_rem, p_right)
            adjustment = (fractional + Fraction(1, 2)) // 1
            if (merged - separate - adjustment) % q:
                raise AssertionError((p_left, p_right, left, right))
            count += 1
    return count


def main():
    digits, wrong, correct = check_centered_digits()
    print(json.dumps({
        "centered_digit_cases": digits,
        "linear_complement_counterexample": {"predicted": wrong, "correct": correct},
        "combined_lowering_cases": check_combined_lowering(),
    }, indent=2))


if __name__ == "__main__":
    main()
