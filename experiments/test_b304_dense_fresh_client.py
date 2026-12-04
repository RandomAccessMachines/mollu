"""Regression checks for B304's timing and numerical refusal gates."""

from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from experiments.execution_provenance import DENSE_CLASSIFIER, RECENTERED_CLASSIFIER, configuration, validate_b306_qualification
from experiments.replay_b304_dense_fresh_client import (
    FIXTURE_HASH, JOINT, MODEL_HASH, SCHEMAS, STAGES, packet_sizes, pinned, profile_contracts, summarize, validate_report,
)


def report_fixture(mode=DENSE_CLASSIFIER):
    config = configuration(mode)
    profiles = profile_contracts(mode)
    gate = {"outside_gate": 0, "nonfinite": 0, "wrong_rounded": 0, "max_complex_error": 0,
            "worst_observed_complex": [0, 0]}
    report = {k: config[k] for k in ("mode", "gomaxprocs", "gomemlimit", "gogc", "spec_sha256",
                                   "holdout_sha256", "calibration_sha256")}
    report.update(schema=SCHEMAS[mode], model_sha256=MODEL_HASH, fixture_sha256=FIXTURE_HASH,
                  execution_complete=True, accepted=True, numerical_status="pass")
    if mode == RECENTERED_CLASSIFIER:
        report["qualification_sha256"] = config["qualification_sha256"]
    report["public_plans"] = {
        arm: dict(material_sha256_before=hex(i)[2:] * 64, material_sha256_after=hex(i)[2:] * 64,
                  prepare_ns=100, allocation_bytes=1000, server_workspace_count=1)
        for i, arm in enumerate(profiles)
    }
    ordinal = 0
    report["blocks"] = []
    for i, order in enumerate(config["arm_order"]):
        block = {"draw": i, "order": order, "arms": []}
        for arm in order:
            name, ring, q, scales = profiles[arm]
            request, reply = packet_sizes(q)
            row = dict(arm=arm, profile=name, ring=ring, q=list(q), scales_hex=list(scales), p=[],
                       release_decoder_q=[q[0]], evaluation_key_bytes=0,
                       secret={"Type": "Ternary", "P": 2 / 3},
                       error={"Type": "DiscreteGaussian", "Sigma": 3.2, "Bound": 19.2})
            if mode == RECENTERED_CLASSIFIER:
                row.update(centers=(config["ci_centers"] if arm == "B" else pinned(JOINT)["envelope"]["centers"]),
                           frame_contract_sha256=(config["ci_frame_contract_sha256"] if arm == "B" else MODEL_HASH))
            for phase, kind, groups in (("warmup", "calibration", 1), ("sample", "holdout", 3)):
                duration = len(STAGES)
                t0 = 10 + 2 * duration * ordinal
                def stamp(tag):
                    return sha256(f"{tag}{ordinal}".encode()).hexdigest()
                row[phase] = dict(started_wall_ns=t0, ended_wall_ns=t0 + duration, complete_ns=duration,
                                  process_cpu_ns=duration, stages_ns=dict.fromkeys(STAGES, 1), allocation_bytes=100,
                                  gc=0, input=kind, input_sha256=config[kind + "_sha256"], query_count=config["query_count"],
                                  request_bytes=request, reply_bytes=reply, request_sha256=stamp("request"),
                                  reply_sha256=stamp("reply"), client_ordinal=ordinal, client_key_distinct=True,
                                  passed=True, incorrect_delivered_scores=0, hidden_by_group=[deepcopy(gate) for _ in range(groups)],
                                  release_by_group=[deepcopy(gate) for _ in range(groups)])
                ordinal += 1
            block["arms"].append(row)
        report["blocks"].append(block)
    report["client_context_count"] = ordinal
    return report


class DenseClassifierReplayTest(unittest.TestCase):
    def setUp(self):
        self.config = configuration(DENSE_CLASSIFIER)
        self.report = report_fixture()
        self.not_timed = {"eligibility": {"timing_eligibility": "ineligible"}}

    def validate(self):
        return validate_report(self.report, self.config, 1, 100_000_000)

    def test_complete_campaign_and_diagnostic_target(self):
        self.assertEqual(self.validate(), 24)
        summary = summarize(self.report, self.not_timed)
        self.assertEqual(summary["contrast"]["wall_median_ratio"], 1)
        self.assertIsNone(summary["contrast"]["joint_target"])

    def test_reject_missing_observation_and_order_discrepancy(self):
        self.report["blocks"][0]["arms"].reverse()
        with self.assertRaises(ValueError):
            self.validate()
        self.report["blocks"][0]["arms"].reverse()
        self.report["blocks"].pop()
        with self.assertRaises(ValueError):
            self.validate()

    def test_reject_reused_client_or_fixture_or_nonfinite(self):
        trial = self.report["blocks"][0]["arms"][0]["sample"]
        for field, bad in (("client_key_distinct", False), ("input_sha256", "0" * 64)):
            good = trial[field]
            trial[field] = bad
            with self.assertRaises(ValueError):
                self.validate()
            trial[field] = good
        trial["release_by_group"][2]["max_complex_error"] = float("inf")
        with self.assertRaises(ValueError):
            self.validate()

    def test_real_refusal_stops_at_warmup(self):
        self.report.update(execution_complete=False, accepted=False, numerical_status="fail", client_context_count=1)
        self.report["blocks"] = self.report["blocks"][:1]
        self.report["blocks"][0]["arms"] = self.report["blocks"][0]["arms"][:1]
        last = self.report["blocks"][0]["arms"][0]
        last["warmup"]["release_by_group"][0]["nonfinite"] = 1
        last["warmup"]["passed"] = False
        with self.assertRaises(ValueError):
            self.validate()
        del last["sample"]
        self.assertEqual(self.validate(), 0)
        summary = summarize(self.report, self.not_timed)
        self.assertIsNone(summary["contrast"])
        self.assertEqual(summary["first_refusal"], {"draw": 0, "arm": "A", "input": "calibration"})

    def test_real_refusal_on_last_timed_transaction(self):
        trial = self.report["blocks"][-1]["arms"][-1]["sample"]
        trial.update(passed=False, incorrect_delivered_scores=1)
        self.report.update(accepted=False, numerical_status="fail")
        self.assertEqual(self.validate(), 24)
        summary = summarize(self.report, self.not_timed)
        self.assertIsNone(summary["contrast"])
        self.assertEqual(summary["first_refusal"], {"draw": 11, "arm": "A", "input": "holdout"})


    def test_recentered_campaign_binds_receipt_centers_frame_and_scale(self):
        self.config = configuration(RECENTERED_CLASSIFIER)
        self.report = report_fixture(RECENTERED_CLASSIFIER)
        self.assertEqual(self.validate(), 24)
        row = self.report["blocks"][0]["arms"][1]
        for target, field, bad in (
            (self.report, "qualification_sha256", "0" * 64),
            (row, "scales_hex", ["0x1.8p+28"]),
            (row, "centers", [0] * 10),
            (row, "frame_contract_sha256", MODEL_HASH),
        ):
            good = target[field]
            target[field] = bad
            with self.assertRaises(ValueError):
                self.validate()
            target[field] = good

    def test_recentered_preparation_rejects_missing_or_altered_qualification(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "qualification.json"
            with self.assertRaises(FileNotFoundError):
                validate_b306_qualification(path)
            path.write_text('{"status":"complete"}')
            with self.assertRaises(ValueError):
                validate_b306_qualification(path)


if __name__ == "__main__":
    unittest.main()
