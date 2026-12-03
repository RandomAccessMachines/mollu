import copy
from pathlib import Path
import unittest

from experiments import replay_b239_classifier_transaction as replay
from experiments.execution_provenance import configuration, inspect_execution, strict_json


BUNDLE = (Path(__file__).resolve().parents[1] / "benchmarks" / "batch-239-classifier-transaction"
          / "3b082775-f4e2-460a-8aab-8d1dc082ae7e")
EARLY_BUNDLE = (BUNDLE.parents[1] / "batch-241-early-bgv-transaction"
                / "68ff6813-6a74-4f11-a83c-c1d999a17e5d")


class ClassifierTransactionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.campaign = strict_json((BUNDLE / "campaign.json").read_bytes())
        cls.config = configuration(replay.MODE)

    def validate(self, report):
        execution = report["execution"]
        return replay.validate_report(report, self.config, execution["started_wall_ns"], execution["ended_wall_ns"])

    def test_archive_binds_every_sample_but_numerical_failure_blocks_decision(self):
        result = inspect_execution(BUNDLE / "observer.json", BUNDLE / "campaign.json")
        self.assertEqual(result["samples_bound_to_execution"], 72)
        self.assertEqual(result["eligibility"]["provenance_validation"], "pass")
        self.assertEqual(result["eligibility"]["timing_eligibility"], "ineligible")
        contrasts = replay.summarize(self.campaign, result)["contrasts"]
        self.assertTrue(all(c["joint_target"] is None and c["speed_target"] is None for c in contrasts.values()))

    def test_reject_improper_gate_promotion(self):
        altered = copy.deepcopy(self.campaign)
        real_arm = altered["blocks"][6]["arms"][2]
        self.assertEqual(real_arm["arm"], "C")
        warmup = real_arm["warmup"]
        self.assertFalse(warmup["score_gate"]["passed"])
        warmup["score_gate"]["passed"] = True
        warmup["passed"] = True
        with self.assertRaisesRegex(ValueError, "exceeds contract"):
            self.validate(altered)

    def test_reject_malformed_execution_or_wire_records(self):
        def mutate(field, value):
            report = copy.deepcopy(self.campaign)
            report["blocks"][0]["arms"][0]["samples"][0][field] = value
            return report

        for field, value, reason in (
            ("started_wall_ns", 1, "unbound classifier sample"),
            ("hidden_error", float("nan"), "invalid classifier correctness"),
            ("reply_bytes", 296992, "wire or query scope"),
            ("input", "confirmation1", "missing or reordered"),
        ):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, reason):
                self.validate(mutate(field, value))

    def test_early_profile_requires_its_actual_prime_basis_and_wire(self):
        path = EARLY_BUNDLE / "campaign.json"
        campaign = strict_json(path.read_bytes())
        provenance = inspect_execution(EARLY_BUNDLE / "observer.json", path)
        self.assertEqual(provenance["eligibility"]["timing_eligibility"], "eligible")
        result = replay.summarize(campaign, provenance)["contrasts"]["C/B"]
        self.assertTrue(result["joint_target"])
        self.assertEqual(result["wire_delta_bytes"], -434176)
        c = campaign["blocks"][0]["arms"][2]
        c["q"][1] += 2
        stamps = campaign["execution"]
        with self.assertRaisesRegex(ValueError, "incompatible classifier exposure"):
            replay.validate_report(campaign, configuration(replay.EARLY_BGV),
                                   stamps["started_wall_ns"], stamps["ended_wall_ns"])


if __name__ == "__main__":
    unittest.main()
