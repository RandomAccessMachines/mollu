"""Regression checks for the B313 numerical, packet and execution linkage."""

from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from experiments import execution_provenance as provenance
from experiments import observe_cpu_window as observer
from experiments.replay_b313_live_square import (
    CI_CENTERS, CI_SQUARE_CENTER, JOINT, PROFILES, SCHEMA, STAGES, packet_sizes, pinned,
    square_references, summarize, validate_report,
)
from experiments.test_b304_dense_fresh_client import report_fixture
from experiments import test_execution_provenance as execution_fixtures


def live_report_fixture():
    report = report_fixture()
    config = provenance.configuration(provenance.LIVE_SQUARE_CLASSIFIER)
    report.update(mode=config["mode"], spec_sha256=config["spec_sha256"], schema=SCHEMA,
                  qualifications=deepcopy(config["qualifications"]))
    for block in report["blocks"]:
        for row in block["arms"]:
            arm = row["arm"]
            name, ring, q, scales, score_q, square_q = PROFILES[arm]
            centers = pinned(JOINT)["envelope"]["centers"] if arm == "A" else list(CI_CENTERS)
            row.update(profile=name, ring=ring, q=list(q), scales_hex=list(scales), release_decoder_q=list(square_q), square_decoder_q=list(square_q),
                       score_frame_q=list(score_q), square_frame_q=list(square_q), centers=centers,
                       square_center=0 if arm == "A" else CI_SQUARE_CENTER)
            for phase in ("warmup", "sample"):
                trial = row[phase]
                request, scores, square = packet_sizes(arm)
                duration = 19 if arm == "A" else 20
                start = 10 + 100 * trial["client_ordinal"]
                stages = dict.fromkeys(STAGES, 1)
                stages["successor"] += duration - sum(stages.values())
                trial.update(request_bytes=request, reply_bytes=scores, square_reply_bytes=square,
                             square_reply_sha256=sha256(f"square{trial['client_ordinal']}".encode()).hexdigest(),
                             contrast_by_group=deepcopy(trial["release_by_group"]),
                             square_by_group=deepcopy(trial["release_by_group"]),
                             incorrect_delivered_squares=0, incorrect_field_squares=0,
                             started_wall_ns=start, ended_wall_ns=start + duration, complete_ns=duration,
                             process_cpu_ns=duration, stages_ns=stages)
    return report


class LiveSquareReplayTests(unittest.TestCase):
    def setUp(self):
        self.config = provenance.configuration(provenance.LIVE_SQUARE_CLASSIFIER)
        self.report = live_report_fixture()

    def validate(self):
        return validate_report(self.report, self.config, 1, 100_000_000)

    def test_complete_campaign_and_exact_practical_threshold(self):
        self.assertEqual(self.validate(), 24)
        outcome = summarize(self.report, {"eligibility": {"timing_eligibility": "eligible"}})
        self.assertEqual(outcome["contrast"]["wall_median_ratio"], 0.95)
        self.assertEqual(outcome["contrast"]["wire_delta_bytes"], -6012928)
        self.assertTrue(outcome["contrast"]["joint_target"])
        self.assertIn("successor", outcome["profiles"]["A"]["stage_median_ns"])
        descriptive = summarize(self.report, {"eligibility": {"timing_eligibility": "ineligible"}})
        self.assertIsNone(descriptive["contrast"]["joint_target"])

    def test_reject_changed_qualification_basis_packet_and_order(self):
        block = self.report["blocks"][0]
        arm = block["arms"][1]
        trial = arm["sample"]
        changes = (
            (self.report["qualifications"], "ci_review", "1" * 64),
            (arm, "square_decoder_q", arm["score_frame_q"]),
            (arm, "score_frame_q", arm["square_frame_q"]),
            (arm, "scales_hex", arm["scales_hex"][:3]),
            (arm, "square_center", 0),
            (trial, "square_reply_bytes", trial["reply_bytes"]),
            (trial, "square_reply_sha256", trial["request_sha256"]),
            (trial, "incorrect_field_squares", 1),
            (trial["square_by_group"][0], "max_complex_error", float("inf")),
            (block, "order", "BA"),
        )
        for row, field, value in changes:
            with self.subTest(field=field):
                prior = row[field]
                row[field] = value
                with self.assertRaises(ValueError):
                    self.validate()
                row[field] = prior
        self.assertEqual(self.validate(), 24)

    def test_reject_missing_successor_and_square_reply(self):
        trial = self.report["blocks"][0]["arms"][0]["sample"]
        stage = trial["stages_ns"].pop("successor")
        with self.assertRaises(ValueError):
            self.validate()
        trial["stages_ns"]["successor"] = stage
        del trial["square_reply_sha256"]
        with self.assertRaises((KeyError, ValueError)):
            self.validate()

    def test_half_unit_ci_square_refusal_stops_at_warmup(self):
        self.report["blocks"] = self.report["blocks"][:1]
        arm = self.report["blocks"][0]["arms"][1]
        trial = arm["warmup"]
        want = square_references("calibration")[0][3][0]
        trial["square_by_group"][0].update(max_complex_error=0.5, outside_gate=1, wrong_rounded=1,
                                            worst_slot=0, worst_column=0, worst_expected=want,
                                            worst_observed_complex=[want + 0.5, 0])
        trial.update(passed=False, incorrect_delivered_squares=1)
        self.report.update(execution_complete=False, accepted=False, numerical_status="fail", client_context_count=3)
        with self.assertRaises(ValueError):
            self.validate()
        del arm["sample"]
        self.assertEqual(self.validate(), 1)
        result = summarize(self.report, {"eligibility": {"timing_eligibility": "ineligible"}})
        self.assertIsNone(result["contrast"])
        self.assertEqual(result["first_refusal"]["arm"], "B")
        self.assertEqual(result["first_refusal"]["incorrect_delivered_squares"], 1)

    def test_exact_field_square_refusal_remains_attestable(self):
        arm = self.report["blocks"][-1]["arms"][-1]
        self.assertEqual(arm["arm"], "A")
        arm["sample"].update(incorrect_field_squares=1, passed=False)
        self.report.update(accepted=False, numerical_status="fail")
        self.assertEqual(self.validate(), 24)
        self.assertIsNone(summarize(self.report, {"eligibility": {"timing_eligibility": "ineligible"}})["contrast"])


class LiveSquareObserverTests(unittest.TestCase):
    def test_live_square_dispatch_and_manifest_qualification_binding(self):
        fixture = execution_fixtures.BoundExecutionTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        temp = fixture.attempt.parent
        binary = temp / "quantized.test"
        binary.write_bytes(b"synthetic prepared live square")
        workdir = temp / "quantized"
        workdir.mkdir()
        config = provenance.configuration(provenance.LIVE_SQUARE_CLASSIFIER)
        prepared = execution_fixtures.prepared(binary, workdir)
        prepared.update(source_dirty=False, qualifications=deepcopy(config["qualifications"]))
        fixture.manifest = observer.make_expected(prepared, fixture.manifest["reservation"], config["mode"],
                                                  fixture.attempt, fixture.host)
        fixture.window["protocol"] = fixture.manifest["protocol"]
        for sample in fixture.window["samples"]:
            if sample["campaign_process"] is not None:
                sample["campaign_process"]["program"] = "quantized.test"
        previous = fixture.report
        fixture.report = live_report_fixture()
        fixture.report.update(execution=previous["execution"], compiled_source_revision=previous["compiled_source_revision"])
        fixture.report["execution"]["executable_sha256"] = prepared["executable_sha256"]
        start = previous["execution"]["started_wall_ns"]
        for block in fixture.report["blocks"]:
            for arm in block["arms"]:
                for kind in ("warmup", "sample"):
                    arm[kind]["started_wall_ns"] += start
                    arm[kind]["ended_wall_ns"] += start
        fixture.write_bundle()
        self.assertEqual(provenance.audit_execution(fixture.obs, fixture.report_path)["samples_bound_to_execution"], 24)
        self.assertIn("-test.run=^TestBatch313LiveSquareClient$", fixture.manifest["command"])
        fixture.manifest["prepared"]["qualifications"]["bgv_review"] = "3" * 64
        fixture.manifest["prepared_sha256"] = provenance.digest_json(fixture.manifest["prepared"])
        fixture.write_bundle()
        fixture.assert_rejected("prepared qualification differs")

    def test_preparation_rejects_missing_or_stale_bound_qualification(self):
        with TemporaryDirectory() as tmp:
            repo = Path(tmp)
            spec = repo / provenance.B313_SPEC
            spec.parent.mkdir(parents=True)
            spec.write_bytes(Path(provenance.B313_SPEC).read_bytes())
            with self.assertRaises(FileNotFoundError):
                provenance.b313_prepared_qualification(repo)
            raw = repo / provenance.B313_QUALIFICATION_FILES["bgv"][0]
            raw.parent.mkdir(parents=True)
            raw.write_text('{"status":"complete","qualified":true}')
            with self.assertRaisesRegex(ValueError, "pinned bgv"):
                provenance.b313_prepared_qualification(repo)


if __name__ == "__main__":
    unittest.main()
