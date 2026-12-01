import random
import unittest

from experiments.finite import (
    apply_diagonals, best_schedule, compose_diagonals, exact_report, grouped_apply, split,
)


class FiniteResearchTests(unittest.TestCase):
    def test_offsets_shift_wrap_and_compose(self):
        rng = random.Random(1935)
        for n in (1, 2, 4, 8, 16):
            for _ in range(20):
                q = rng.choice((3, 17, 31))
                a, t = (
                    {k: [rng.randrange(q) for _ in range(n)] for k in range(n) if rng.randrange(2)}
                    for _ in range(2)
                )
                x = [rng.randrange(q) for _ in range(n)]
                sequential = apply_diagonals(a, apply_diagonals(t, x, q), q)
                product = compose_diagonals(a, t, n, q)
                self.assertEqual(sequential, apply_diagonals(product, x, q))
                for shift in range(n):
                    self.assertEqual(sequential, grouped_apply(product, x, q, n, shift))

    def test_zero_and_cancellation(self):
        # (I - R²)(I + R²) = 0 for four cyclic slots.
        a = {0: [1] * 4, 2: [-1] * 4}
        t = {0: [1] * 4, 2: [1] * 4}
        self.assertEqual(compose_diagonals(a, t, 4, 31), {})

    def test_pareto_regression(self):
        n, q = 16, 31
        t = {k: [1] * n for k in (0, 1, 2, 3)}
        a = {k: [1] * n for k in (0, 4, 8, 12)}
        fused = compose_diagonals(a, t, n, q)
        self.assertEqual(set(fused), set(range(n)))
        self.assertEqual(best_schedule(a, n, set(), True)[0] + best_schedule(t, n, set(), True)[0], 4)
        self.assertEqual(best_schedule(fused, n, set(), True)[0], 6)

    def test_rebase_and_mask_reuse_witnesses(self):
        report = exact_report()
        self.assertEqual(report["canonical_schedule"][0], 4)
        self.assertEqual(report["rebased_schedule"], [3, 0, 4, 15])
        leak = report["mask_reuse"]
        self.assertEqual(leak["cases"], 729)
        self.assertEqual(leak["square_profiles"], 5)
        self.assertEqual(leak["uniform_difference_acceptance"], "125/961")
        self.assertEqual(leak["balanced_zero_vs_square_success"], "17/18")
        self.assertEqual(leak["witness"]["recovered_square"], [0, -2])
        self.assertEqual(leak["witness"]["opposite_root_error"], [-15, 3])

    def test_schedule_matches_exhaustive_score(self):
        rng = random.Random(956)
        for n in (1, 2, 4, 8, 16, 32):
            for _ in range(30):
                offsets = {k for k in range(n) if rng.randrange(2)}
                known = {k for k in range(n) if rng.randrange(3) == 0} | {0}
                candidates = []
                for power in range(n.bit_length()):
                    width = 1 << power
                    for shift in range(n):
                        pairs = [split(k, n, width, shift) for k in offsets]
                        baby = {b for b, _ in pairs} - {0}
                        giant = {g for _, g in pairs} - {0}
                        candidates.append((len(baby) + len(giant), len((baby | giant) - known), width, shift))
                self.assertEqual(best_schedule(offsets, n, known, True), min(candidates))


if __name__ == "__main__":
    unittest.main()
