"""Regressions for the Batch 022 exposure binding and attainable attack costs."""

import json
import math
from pathlib import Path
import unittest

from experiments.lattice_security_audit import (
    DEFAULT_RECEIPT, check_replay, dual_attack, primal_usvp, run_audit,
)
from experiments.lattice_security_external import ATTACKS, ESTIMATOR_REVISION
from experiments.security_exposure import CAMPAIGNS, deployed_inventory, read_receipt


class SecurityExposureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.audit = run_audit()
        cls.profiles = {record["id"]: record for record in cls.audit["audited_profiles"]}

    def test_missing_published_bank(self):
        record, source = read_receipt(CAMPAIGNS["confirmation"])
        manifests = record["key_blocks"][0]["manifests_in_execution_order"]
        grouped = next(item for item in manifests if item["arm"] == "grouped")
        grouped["keys"] = [key for key in grouped["keys"] if key["id"] != "return-full-q-p0p1"]
        with self.assertRaisesRegex(ValueError, "wrong key closure"):
            deployed_inventory(record, "confirmation", source)

    def test_understated_modulus(self):
        record, source = read_receipt(CAMPAIGNS["confirmation"])
        # Keep the two basis names but charge one auxiliary prime in both.
        record["exact_bases"]["full-q-p0p1"] = record["exact_bases"]["full-q-p0"]
        with self.assertRaisesRegex(ValueError, "understated exposed modulus"):
            deployed_inventory(record, "confirmation", source)

    def test_reference_table_transcription(self):
        rows = self.audit["calibration_bossuat2024_table52"]
        self.assertEqual([(r["ring_degree"], r["log2_q"]) for r in rows],
                         [(4096, 106), (8192, 214), (16384, 430), (32768, 868)])
        self.assertEqual([r["delta_from_128"] for r in rows], [3.97, 2.93, 2.76, 2.30])

    def test_historical_and_later_grouped_basis(self):
        b010 = self.profiles["B010-grouped-two35-dense"]
        mixed = self.profiles["B016-018-asymmetric-grouped-mixed-dense"]
        self.assertEqual(b010["basis"]["p"], [34357116929, 34356068353])
        self.assertEqual(mixed["basis"]["p"], [72057594038321153, 786433])
        self.assertEqual(mixed["best_raw_bdgl16_bits"], 132.05)
        self.assertEqual(mixed["calibration_bias_adjusted_bits"], 129.75)
        self.assertEqual(mixed["ordinary_lwe_verdict"], "borderline_requires_sage_matzov")

    def test_infeasible_sparse_primal_and_dual_do_not_report_success(self):
        key = "B011-018-sparse-bridge-Q0P0"
        realized = self.audit["external_check_inputs"][key]
        n = realized["dimension"]
        log_qp = math.log2(int(realized["basis"]["qp_decimal"]))
        sigma_s = math.sqrt(realized["secret"]["hamming_weight"] / n)
        for attack in (primal_usvp, dual_attack):
            cost = attack(n, log_qp, 3.19, sigma_s, max_m=n)
            self.assertEqual(cost["status"], "unavailable_within_search")
            self.assertNotIn("beta", cost)
            self.assertNotIn("bdgl16_classical_bits", cost)
        self.assertEqual(self.profiles[key]["selected_attack"], "mitm_hybrid")
        self.assertEqual(self.profiles[key]["best_raw_bdgl16_bits"], 130.74)

    def test_corrected_receipt(self):
        recorded = json.loads(DEFAULT_RECEIPT.read_text())
        check_replay(recorded, self.audit)

    def test_external_receipt_binds_all_realized_inputs(self):
        record = json.loads(Path("benchmarks/batch-022-external-sage.json").read_text())
        self.assertEqual(record["revision"], ESTIMATOR_REVISION)
        self.assertEqual(record["red_cost_model"], "RC.MATZOV")
        inputs = self.audit["external_check_inputs"]
        self.assertEqual(record["profiles"].keys(), inputs.keys())
        for name, profile in record["profiles"].items():
            with self.subTest(name=name):
                expected = inputs[name]
                self.assertEqual(profile["input"], expected)
                self.assertEqual(profile["nominal_independent_scalar_samples"],
                                 expected["ordinary_error_rows"] * expected["dimension"])
                self.assertEqual(set(profile["attacks"]), set(ATTACKS))
                for cost in profile["attacks"].values():
                    bits = cost.get("log2_rop")
                    if cost["status"] == "complete":
                        self.assertTrue(math.isfinite(bits) and bits > 0)
                    else:
                        self.assertIn(cost["status"], ("unsupported", "timeout", "no_finite_cost"))
                        self.assertIsNone(bits)


if __name__ == "__main__":
    unittest.main()
