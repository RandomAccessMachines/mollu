"""Regression coverage for the CI subring and projective RMSNorm models."""

from copy import deepcopy
import json
import unittest
from pathlib import Path

from experiments import conjugate_invariant, projective_normalized, projective_rmsnorm

ROOT = Path(__file__).resolve().parent.parent


class TestBatches019To022(unittest.TestCase):
    def test_batch_019_conjugate_invariant_exact(self):
        res = conjugate_invariant.run_reference()
        self.assertTrue(res["subring_closure_verified"])
        self.assertTrue(res["midpoint_vanishes"])
        self.assertTrue(res["all_odd_galois_preserve_ci"])
        self.assertTrue(res["two_real_pack_exact_recovery"])
        self.assertTrue(res["imaginary_obstruction_verified"])
        self.assertEqual(res["odd_galois_elements_checked"], 16)

    def test_batch_020_projective_rmsnorm_grid_and_merge_model(self):
        res = projective_rmsnorm.run_reference()
        self.assertLess(res["exact_cancellation_max_err"], 1e-14)
        self.assertTrue(res["negative_opposite_verified"])
        self.assertGreater(res["negative_sign_flip_err"], 1.0)
        self.assertLessEqual(res["perturbation_empirical_err"], res["perturbation_public_bound_estimate"])
        cheb = res["chebyshev_worst_case_comparison"]
        self.assertEqual(cheb[0]["net_levels_saved"], 3)
        self.assertEqual(cheb[1]["net_levels_saved"], 3)
        self.assertIsNone(cheb[2]["proj_total_levels"])
        self.assertEqual(res["residual_merge_growth"][4]["balanced_denom_degree"], 16)
        self.assertEqual(res["residual_merge_growth"][4]["linear_denom_degree"], 5)

    def test_saved_benchmark_receipts_match_current_code(self):
        self.assertEqual(
            json.loads((ROOT / "benchmarks/batch-019-conjugate-invariant.json").read_text()),
            conjugate_invariant.run_reference(),
        )
        path = ROOT / "benchmarks/batch-020-projective-rmsnorm-regression.json"
        projective_rmsnorm.check_regression(json.loads(path.read_text()), projective_rmsnorm.receipt())

    def test_batch_020_regression_distinguishes_sample_drift_and_changed_levels(self):
        reference = json.loads(
            (ROOT / "benchmarks/batch-020-projective-rmsnorm-regression.json").read_text())
        changed = deepcopy(reference)
        results = changed["results"]
        results["perturbation_empirical_err"] += 1e-13
        projective_rmsnorm.check_regression(reference, changed)
        results["chebyshev_worst_case_comparison"][0]["net_levels_saved"] -= 1
        with self.assertRaisesRegex(ValueError, "exact field changed"):
            projective_rmsnorm.check_regression(reference, changed)

        for bad in (float("nan"), float("inf"), 100.0):
            changed = deepcopy(reference)
            changed["results"]["perturbation_empirical_err"] = bad
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "regression"):
                projective_rmsnorm.check_regression(reference, changed)

    def test_batch_023_exact_model_and_encrypted_receipt_identity(self):
        realized = projective_normalized.normalized_oracle()
        archived = json.loads((ROOT / "benchmarks/batch-023-projective-normalized-oracle.json").read_text())
        self.assertEqual(realized["oracle"], archived["oracle"])
        self.assertEqual(realized["oracle_sha256"], archived["oracle_sha256"])
        encrypted = json.loads((ROOT / "benchmarks/batch-023-projective-normalized-ckks.json").read_text())
        self.assertEqual(encrypted["oracle_sha256"], realized["oracle_sha256"])


if __name__ == "__main__":
    unittest.main()
