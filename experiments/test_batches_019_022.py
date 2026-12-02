"""Unit tests covering Batches 019-022 (CI-CKKS, Projective RMSNorm, Certified Precision, Key-Graph Security)."""

import json
import unittest
from pathlib import Path

from experiments import (
    certified_precision,
    conjugate_invariant,
    lattice_security_audit,
    projective_rmsnorm,
)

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

    def test_batch_020_projective_rmsnorm_exact_and_chebyshev(self):
        res = projective_rmsnorm.run_reference()
        self.assertLess(res["exact_cancellation_max_err"], 1e-14)
        self.assertTrue(res["negative_opposite_verified"])
        self.assertGreater(res["negative_sign_flip_err"], 1.0)
        self.assertLessEqual(res["perturbation_empirical_err"], res["perturbation_certified_bound_public"])
        cheb = res["chebyshev_worst_case_comparison"]
        self.assertEqual(cheb[0]["net_levels_saved"], 3)
        self.assertEqual(cheb[1]["net_levels_saved"], 3)
        self.assertIsNone(cheb[2]["proj_total_levels"])
        self.assertEqual(res["residual_merge_growth"][4]["balanced_denom_degree"], 16)
        self.assertEqual(res["residual_merge_growth"][4]["linear_denom_degree"], 5)

    def test_batch_021_certified_precision_computed_poly_and_replay(self):
        data = certified_precision.build_certified_catalog()
        self.assertEqual(len(data["conditional_modes"]), 2)
        for mode in data["conditional_modes"]:
            self.assertTrue(mode["poly_approx_audit"]["lattigo_cosdiscrete_feasible"])
            e_cert = mode["stage_bounds_msg_units"]["total_certified_error_linf"]
            units = mode["catalog_mode"]["errorUnits"]
            self.assertLessEqual(e_cert * certified_precision.UNITS_PER_SLOT, units)
        self.assertTrue(data["conditional_modes"][1]["tail_assumptions"]["meets_2e_neg40_tail_gate"])
        self.assertFalse(data["rejected_infeasible_counterexample_k25_deg30"]["lattigo_cosdiscrete_feasible"])
        selections = certified_precision.expected_selection(data["lean_replay_cases"])
        self.assertEqual(selections[0]["selected"], "conditional-logN11-K16-deg30")
        self.assertEqual(selections[1]["selected"], "conditional-logN15-K26-deg54")
        self.assertIsNone(selections[2]["selected"])
        self.assertAlmostEqual(data["domain_violation_half_err"], 0.5, places=12)

    def test_batch_022_lattice_security_audit_and_calibration(self):
        audit = lattice_security_audit.run_audit()
        for row in audit["calibration_bossuat2024_table52"]:
            self.assertLess(abs(row["delta_from_128"]), 3.0)
        self.assertFalse(audit["key_graph_acyclicity"]["mollu_refresh_pipeline"]["is_acyclic"])
        self.assertFalse(audit["key_graph_acyclicity"]["ci_ckks_domain_switcher"]["is_acyclic"])
        self.assertTrue(audit["key_graph_acyclicity"]["forward_only_bridge"]["is_acyclic"])
        by_id = {p["id"]: p for p in audit["audited_profiles"]}
        self.assertEqual(by_id["B002-refresh-two56-dense-H16384"]["ordinary_lwe_verdict"], "fails_128_ordinary_lwe")
        self.assertEqual(by_id["B002-refresh-two56-lattigo-H192"]["ordinary_lwe_verdict"], "fails_128_ordinary_lwe")
        self.assertEqual(by_id["B011-018-native-one56-dense"]["ordinary_lwe_verdict"], "clears_128_ordinary_lwe")
        self.assertEqual(by_id["B010-018-grouped-two35-mixed-dense"]["ordinary_lwe_verdict"], "clears_128_ordinary_lwe")
        self.assertEqual(by_id["B011-p56-p28-dense"]["ordinary_lwe_verdict"], "borderline_requires_sage_matzov")
        self.assertEqual(by_id["B011-018-sparse-bridge-Q0P0"]["ordinary_lwe_verdict"], "borderline_requires_sage_matzov")
        self.assertEqual(by_id["COUNTEREXAMPLE-sparse-H32-at-full-QP"]["ordinary_lwe_verdict"], "fails_128_ordinary_lwe")
        self.assertEqual(by_id["DEV-toy-LogN11-unit-test"]["primal_usvp"]["beta"], 2)
        self.assertEqual(by_id["DEV-toy-LogN8-N256"]["primal_usvp"]["beta"], 2)

    def test_saved_benchmark_receipts_match_current_code(self):
        self.assertEqual(
            json.loads((ROOT / "benchmarks/batch-019-conjugate-invariant.json").read_text()),
            conjugate_invariant.run_reference(),
        )
        self.assertEqual(
            json.loads((ROOT / "benchmarks/batch-020-projective-rmsnorm.json").read_text()),
            projective_rmsnorm.run_reference(),
        )
        self.assertEqual(
            json.loads((ROOT / "benchmarks/batch-022-lattice-security-audit.json").read_text()),
            lattice_security_audit.run_audit(),
        )


if __name__ == "__main__":
    unittest.main()
