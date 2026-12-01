import itertools
import unittest

from experiments.finite import apply_diagonals
from experiments.planner import apply_splits, direct_plan, optimize, report, shared_composite_plan, stage_plans


def coordinates(points):
    return [(point["rotations"], point["added_key_bytes"]) for point in points]


class PlannerTests(unittest.TestCase):
    def test_supplied_witnesses_and_tradeoffs(self):
        data = report()
        self.assertEqual(coordinates(data["zero_free_16"]["canonical"]), [(4, 520)])
        self.assertEqual(coordinates(data["zero_free_16"]["rebased"]), [(3, 0)])
        self.assertEqual(coordinates(data["zero_free_16"]["arbitrary"]), [(3, 0)])

        active = data["zero_active_8"]
        self.assertEqual(active["supplied"]["splits"], ((0, 1, 7), (1, 1, 0), (2, 1, 1)))
        self.assertEqual((active["supplied"]["rotations"], active["supplied"]["keys"]), (3, (1, 7)))
        self.assertEqual(coordinates(active["canonical"]), [(2, 520)])
        self.assertEqual(coordinates(active["rebased"]), [(2, 520)])
        self.assertEqual(coordinates(active["arbitrary"]), [(2, 260)])
        self.assertEqual(active["shared_baby_path_key_1"]["rotations"], 2)
        self.assertEqual(active["shared_baby_path_key_1"]["keys"], (1,))

        same_count = data["graph_same_rotations"]["arbitrary"]
        self.assertEqual(coordinates([same_count["greedy"]]), [(3, 700)])
        self.assertEqual(coordinates(same_count["joint"]), [(3, 520)])
        graph = data["graph_pareto_tradeoff"]
        self.assertEqual(coordinates(graph["arbitrary"]["joint"]), [(3, 440), (4, 260)])
        self.assertEqual(coordinates(graph["shared_baby_paths_key_1"]), [(4, 260)])

    def test_key_level_upgrade_and_budget(self):
        plan = direct_plan(4, (0, 1), (0, 1))
        for level, added in ((0, 0), (1, 60), (2, 170)):
            point, = optimize(4, [(level, (plan,))], (0, 90, 150, 260), {1: 0})
            self.assertEqual((point.rotations, point.added_key_bytes), (1, added))
        with self.assertRaises(ValueError):
            optimize(4, [(2, (plan,))], (0, 100, 90, 200))
        with self.assertRaises(ValueError):
            optimize(4, [(0, (plan,))], (0, 90), max_transitions=0)
        with self.assertRaises(ValueError):
            stage_plans(8, (0, 1, 2), "arbitrary", max_assignments=511)

    def test_all_tiny_splits_and_joint_frontier(self):
        n, q = 4, 31
        supports = ((0, 1, 2), (1, 3))
        profile = (0, 11, 29)
        cached = {3: 0}
        expected_costs = set()
        for choices in itertools.product(range(n), repeat=5):
            total_rotations = 0
            expected_demand = list((0, 0, 0, 1))
            for level, support, babies in ((1, supports[0], choices[:3]), (0, supports[1], choices[3:])):
                giants = {((k - b) % n) for k, b in zip(support, babies)} - {0}
                baby_set = set(babies) - {0}
                total_rotations += len(giants) + len(baby_set)
                for key in giants | baby_set:
                    expected_demand[key] = max(expected_demand[key], level + 1)
                masks = {k: [((i + 3 * k) ** 2 + 1) % q for i in range(n)] for k in support}
                values = [10, -3, 6, -8]
                self.assertEqual(
                    apply_splits(masks, values, q, direct_plan(n, support, babies)),
                    apply_diagonals(masks, values, q),
                )
            expected_costs.add((total_rotations, sum(profile[d] for d in expected_demand) - 11))

        expected = sorted((r, k) for r, k in expected_costs if not any(
            (s, l) != (r, k) and s <= r and l <= k for s, l in expected_costs
        ))
        options = [(1, stage_plans(n, supports[0], "arbitrary")), (0, stage_plans(n, supports[1], "arbitrary"))]
        self.assertEqual([(p.rotations, p.added_key_bytes) for p in optimize(n, options, profile, cached)], expected)

    def test_composite_giant_paths_count_separately(self):
        stages = direct_plan(8, (0, 1, 2), (0, 0, 0))
        composite = shared_composite_plan(8, stages, (1,))
        self.assertEqual((composite.rotations, composite.keys), (3, (1,)))
        self.assertIsNone(shared_composite_plan(8, stages, (2,)))


if __name__ == "__main__":
    unittest.main()
