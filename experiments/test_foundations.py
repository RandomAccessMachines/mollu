import random
import unittest

from experiments.foundations import (
    balanced_digits, centered, centered_decode_polynomial, fixture, full_switch, multiply,
    projected_switch, shift, tower_multiply,
)


class TowerSwitchTests(unittest.TestCase):
    def test_tower_convolution_and_signed_gadget(self):
        rng = random.Random(2719)
        q = 65537
        for n in (2, 4, 8, 16):
            for _ in range(12):
                left = tuple(rng.randrange(q) for _ in range(2 * n))
                right = tuple(rng.randrange(q) for _ in range(2 * n))
                self.assertEqual(tower_multiply(left, right, q), multiply(left, right, q))
                head = left[::2]
                actual = tuple(tuple(d % q for d in digit) for digit in balanced_digits(shift(head, q), 5, 7, q))
                expected = tuple(shift(digit, q) for digit in balanced_digits(head, 5, 7, q))
                self.assertEqual(actual, expected)

    def test_full_switch_matches_both_small_limbs(self):
        rng = random.Random(2720)
        for n in (2, 8):
            for _ in range(8):
                ct, rows, _, _, _, q, _, base = fixture(n, rng)
                head = projected_switch(ct, rows, q, base)
                ordinary = full_switch(ct, rows, q, base)
                self.assertEqual(head, tuple(poly[::2] for poly in ordinary))

    def test_uncovered_signed_digit_raises(self):
        with self.assertRaises(ValueError):
            balanced_digits((32,), 3, 2, 97)

    def test_clear_refresh_decode_circuit(self):
        for q, p in ((17, 3), (31, 7)):
            for value in range(q):
                self.assertEqual(centered_decode_polynomial(value, q, p), centered(value, q) % p)
