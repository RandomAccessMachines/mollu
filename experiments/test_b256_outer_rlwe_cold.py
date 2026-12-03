"""Exercise the separate B256 launch protocol without any native clocks."""

import unittest

from experiments import execution_provenance as p
from experiments import observe_cpu_window as observer
from experiments import replay_b253_cold_first_transaction as b253
from experiments import replay_b256_outer_rlwe_cold as b256
from experiments import test_b253_cold_first_transaction as fixture
from experiments.b256_cold_outer_overlay import generate


class OuterColdPlanTests(unittest.TestCase):
    def setUp(self):
        base = fixture.ColdPlanTransactions()
        base.setUp()
        self.addCleanup(base.doCleanups)
        self.base = base
        compiled = base.manifest["prepared"]
        compiled.pop("b253_overlay")
        overlay = generate(base.attempt.parent/"b256-overlay",b253.ROOT/"experiments/quantized")
        compiled["b256_overlay"] = overlay
        compiled["command"][5] = overlay["definition"]
        base.manifest = observer.make_expected(compiled,base.manifest["reservation"],p.OUTER_COLD_CLASSIFIER,
                                               base.attempt,base.manifest["host"])
        base.window["protocol"] = base.manifest["protocol"]
        base.report.update(schema=b256.SCHEMA,mode=p.OUTER_COLD_CLASSIFIER,
                           overlay_sha256=overlay["replacement_sha256"],driver_sha256=overlay["driver_sha256"])
        for block in base.report["blocks"]:
            for row in block["arms"]:
                for sample in row["samples"]:
                    sample["shared_private_encoder"] = row["arm"] != "A"
                    sample["outer_rlwe_constructor_count"] = int(row["arm"] == "C")

    def test_binds_both_overlays_and_all_fresh_transactions(self):
        audit = self.base.audit()
        self.assertEqual(audit["samples_bound_to_execution"],72)
        self.assertEqual(audit["eligibility"]["timing_eligibility"],"eligible")
        self.assertTrue(b253.summarize(self.base.report,audit)["contrasts"]["C/B"]["practical_target"])
        self.base.report["driver_sha256"] = "0"*64
        with self.assertRaisesRegex(ValueError,"runner overlays differ"):
            self.base.audit()

    def test_rejects_wrong_constructor_and_loss_of_reply_reuse(self):
        a,b,c = self.base.report["blocks"][0]["arms"]
        c["samples"][0]["outer_rlwe_constructor_count"] = 0
        with self.assertRaisesRegex(ValueError,"outer descriptor use disagrees"):
            self.base.audit()
        c["samples"][0]["outer_rlwe_constructor_count"] = 1
        b["samples"][1]["shared_private_encoder"] = False
        with self.assertRaisesRegex(ValueError,"reply or client codec differs"):
            self.base.audit()
        b["samples"][1]["shared_private_encoder"] = True
        a["samples"][0]["outer_rlwe_constructor_count"] = 1
        with self.assertRaisesRegex(ValueError,"outer descriptor use disagrees"):
            self.base.audit()


if __name__ == "__main__":
    unittest.main()
