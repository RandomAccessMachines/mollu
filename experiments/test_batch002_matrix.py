import unittest

from experiments.batch002_matrix import (
    block_selector,
    coefficient_contract,
    gl_costs,
    matmul,
    quotient_regressions,
    report,
    sandwich_witness,
    transpose,
)


class MatrixRepresentationsTest(unittest.TestCase):
    def test_rectangular_quotient_agrees_through_two_appends(self):
        observations = report()["observations"]
        self.assertEqual(len(observations), 6)
        for x in observations:
            self.assertTrue(x["score_matches_matrix"])
            self.assertTrue(x["output_matches_matrix"])
            self.assertTrue(x["output_matches_summary"])
            self.assertTrue(x["summary_matches_full_cache"])

    def test_modular_wrap_unit_and_reciprocal_are_required(self):
        examples = quotient_regressions()
        self.assertEqual(examples["correct"], examples["expected"])
        self.assertNotEqual(examples["without_reciprocal"], examples["expected"])
        self.assertNotEqual(examples["without_inverse_unit"], examples["expected"])
        with self.assertRaises(ValueError):
            coefficient_contract([[1, 4]], [[3, 2]], 15, 5)
        self.assertEqual(coefficient_contract([[2, 1, 3]], [[3, 2, 4], [1, 0, 3]], 15, 2), [[5, 11]])

    def test_sandwich_bridge_forces_both_secret_blocks(self):
        witness = sandwich_witness()
        checks = witness["checks"]
        self.assertEqual(len(checks), 4)
        for check in checks:
            self.assertEqual(check["required"], check["with_secret_bridge"])
            self.assertEqual(check["required"], check["extracted_block"])
        self.assertEqual(checks[1]["extracted_block"], witness["left_secret"])
        self.assertEqual(checks[2]["extracted_block"], witness["right_secret"])
        self.assertNotEqual(checks[1]["required"], checks[1]["with_identity_bridge"])
        self.assertNotEqual(checks[2]["required"], checks[2]["with_identity_bridge"])
        self.assertEqual(block_selector(0, 1)[0], [0, 0, 1, 0])

    def test_summary_cannot_recover_all_scores(self):
        x = report()["same_summary_different_scores"]
        for i, cache in enumerate(("a", "b")):
            k, v = x[f"cache_{cache}_K"], x[f"cache_{cache}_V"]
            self.assertEqual(matmul(transpose(k), v, 31), x["summary"])
            self.assertEqual(matmul(x["query"], transpose(k), 31), x["scores"][i])
        self.assertNotEqual(*x["scores"])

    def test_gl_direct_and_factored_storage_formulas(self):
        d = 16
        costs = gl_costs(d, 256, 3, 4, 1)
        direct = costs["direct_two_key_bytes"]
        factored = costs["trace_factored_key_bytes"]
        self.assertEqual(2 * d * (direct - factored), (d - 1) * direct)
        self.assertEqual(costs["extension_integer_rank"], d * costs["base_integer_rank"])


if __name__ == "__main__":
    unittest.main()
