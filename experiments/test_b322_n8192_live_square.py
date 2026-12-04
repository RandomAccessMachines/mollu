"""Regressions for the B322 matched timings and recorded refusal path."""

from copy import deepcopy
from functools import cache
from gzip import decompress
from hashlib import sha256
from math import prod
from pathlib import Path
import unittest

from experiments import execution_provenance as provenance
from experiments import observe_cpu_window as observer
from experiments import test_execution_provenance as execution_fixtures
from experiments.replay_b322_n8192_live_square import (
    ARMS, ARM_ORDERS, CI_Q, CONTRASTS, DUPLICATE_COLUMNS, ERROR, FIXTURE_HASH, FRAME_FIELDS, KEY_METHOD,
    MODE, MODEL_HASH, PROFILES, PROJECTED_WORDS, RING_DEGREE, SAMPLER, SCHEMA, SLOTS, STAGES, T,
    duplicate_references, fixtures, packet_sizes, profile_centers, strict_json, summarize, validate_native_qualification,
    validate_report,
)


QUALIFICATIONS = {
    "bgv_repeated": "benchmarks/batch-316-bgv-sized-keep-raw.json.gz",
    "bgv_sparse": "benchmarks/batch-321-bgv-native-sparse-raw.json.gz",
    "ci": "benchmarks/batch-319-ci-n8192-native-raw.json.gz",
}


def stamp(value):
    return sha256(value.encode()).hexdigest()


@cache
def native_qualification(arm):
    root = Path(__file__).resolve().parent.parent
    return strict_json(decompress((root / QUALIFICATIONS[arm]).read_bytes()))


def pass_gate():
    return {"outside_gate": 0, "nonfinite": 0, "wrong_rounded": 0, "max_complex_error": 0,
            "worst_observed_complex": [0, 0]}


def campaign_fixture():
    config = {"mode": MODE, "draws": len(ARM_ORDERS), "arm_order": [list(row) for row in ARM_ORDERS],
              "warmups": 1, "timed_inputs": 1, "query_count": SLOTS, "gomaxprocs": 1, "gomemlimit": "3000MiB",
              "gogc": "100", "spec_sha256": stamp("spec"), "holdout_sha256": fixtures()["holdout"][0],
              "calibration_sha256": fixtures()["calibration"][0],
              "qualifications": {name: stamp(name) for arm in ARMS for name in (arm, arm + "_review")}}
    report = {key: config[key] for key in ("mode", "gomaxprocs", "gomemlimit", "gogc", "spec_sha256",
                                          "holdout_sha256", "calibration_sha256", "qualifications")}
    report.update(schema=SCHEMA, model_sha256=MODEL_HASH, fixture_sha256=FIXTURE_HASH, key_receipt_method=KEY_METHOD,
                  ci_public_guard=deepcopy(native_qualification("ci")["public"]), execution_complete=True,
                  accepted=True, numerical_status="pass", public_plans={}, blocks=[])
    report["qualifications"] = deepcopy(report["qualifications"])
    for arm in ARMS:
        plan_hash = stamp(f"{arm} plan")
        report["public_plans"][arm] = {"material_sha256_before": plan_hash, "material_sha256_after": plan_hash,
                                       "prepare_ns": 100, "allocation_bytes": 1000, "server_workspace_count": 1}
    ordinal = 0
    for i, order in enumerate(config["arm_order"]):
        block = {"draw": i, "order": order.copy(), "arms": []}
        for position, arm in enumerate(order):
            p = PROFILES[arm]
            centers, square_center = profile_centers(arm)
            row = dict(arm=arm, position=position, profile=p.name, ring=p.ring, q=list(p.q), scales_hex=list(p.scales),
                       score_frame_q=list(p.score_q), square_frame_q=list(p.square_q), release_decoder_q=list(p.square_q),
                       square_decoder_q=list(p.square_q), ring_degree=RING_DEGREE, ntt_order=p.ntt_order,
                       logical_queries=SLOTS, message_slots=p.message_slots, p=[], evaluation_key_bytes=0,
                       secret=SAMPLER.copy(), error=ERROR.copy(), centers=centers.copy(), square_center=square_center)
            row.update({key + "_frame_header_sha256": stamp(f"{arm} header {key}") for key in FRAME_FIELDS})
            if arm != "ci":
                row["t"] = T
            duration = {"bgv_repeated": 200, "bgv_sparse": 190, "ci": 200}[arm]
            request, scores, square = packet_sizes(arm)
            for name, fixture, groups in (("warmup", "calibration", 1), ("sample", "holdout", 3)):
                start = 10 + 1000 * ordinal
                stages = dict.fromkeys(STAGES, 1)
                stages["encode"] += duration - len(STAGES)
                trial = dict(input=fixture, input_sha256=config[fixture + "_sha256"], query_count=SLOTS,
                             client_ordinal=ordinal, client_key_distinct=True, passed=True, key_sha256=stamp(f"key {ordinal}"),
                             request_bytes=request, reply_bytes=scores, square_reply_bytes=square,
                             request_sha256=stamp(f"request {ordinal}"), reply_sha256=stamp(f"scores {ordinal}"),
                             square_reply_sha256=stamp(f"square {ordinal}"), started_wall_ns=start,
                             ended_wall_ns=start + duration, complete_ns=duration, process_cpu_ns=duration,
                             allocation_bytes=100, gc=1, stages_ns=stages,
                             incorrect_delivered_scores=0, incorrect_delivered_squares=0, incorrect_field_squares=0)
                for field in ("hidden", "release", "contrast", "square"):
                    trial[field + "_by_group"] = [pass_gate() for _ in range(groups)]
                if arm == "bgv_repeated":
                    trial["duplicate_gate"] = {"checked_values": DUPLICATE_COLUMNS * SLOTS, "gate": pass_gate()}
                if arm == "ci":
                    trial.update(projected_coefficients_checked=PROJECTED_WORDS,
                                 live_scores_by_group=[pass_gate() for _ in range(groups)])
                row[name] = trial
                ordinal += 1
            block["arms"].append(row)
        report["blocks"].append(block)
    report["client_context_count"] = ordinal
    return report, config


class N8192ReplayTests(unittest.TestCase):
    def setUp(self):
        self.report, self.config = campaign_fixture()

    def validate(self):
        return validate_report(self.report, self.config, 1, 100_000_000)

    def test_pinned_qualifications_and_actual_sizes(self):
        for arm in ARMS:
            validate_native_qualification(arm, native_qualification(arm))
        self.assertEqual(sum(packet_sizes("bgv_repeated")), 23_563_360)
        self.assertEqual(packet_sizes("bgv_repeated"), packet_sizes("bgv_sparse"))
        self.assertEqual(sum(packet_sizes("ci")), 33_708_128)

    def test_complete_pairing_threshold_and_sample_labels(self):
        self.assertEqual(self.validate(), 36)
        result = summarize(self.report, {"eligibility": {"timing_eligibility": "eligible"}})
        self.assertEqual(result["primary_contrast"], CONTRASTS[0])
        primary, secondary, within_bgv = (result["contrasts"][contrast] for contrast in CONTRASTS)
        self.assertEqual(primary["wall_median_ratio"], 0.95)
        self.assertEqual(primary["wire_delta_bytes"], -10_144_768)
        self.assertEqual(primary["relative_order"]["numerator_first"]["blocks"], 6)
        self.assertTrue(primary["joint_target"])
        self.assertFalse(secondary["speed_target"])
        self.assertTrue(within_bgv["speed_target"])
        self.assertFalse(within_bgv["joint_target"])
        result = summarize(self.report, {"eligibility": {"timing_eligibility": "ineligible"}})
        self.assertIsNone(result["contrasts"][CONTRASTS[0]]["joint_target"])

    def test_reject_changed_public_workload_layout_and_frame_receipts(self):
        block = self.report["blocks"][0]
        dense, sparse, ci = block["arms"]
        trial = sparse["sample"]
        changes = (
            (self.report["qualifications"], "ci_review", stamp("wrong CI review")),
            (block["order"], 0, "ci"),
            (dense, "message_slots", SLOTS),
            (sparse, "position", 0),
            (sparse, "message_slots", RING_DEGREE),
            (sparse, "request_frame_header_sha256", dense["request_frame_header_sha256"]),
            (ci, "square_frame_q", ci["score_frame_q"]),
            (trial, "request_bytes", trial["request_bytes"] + 8),
            (trial, "reply_sha256", trial["request_sha256"]),
            (trial, "query_count", RING_DEGREE),
            (trial, "key_sha256", sparse["warmup"]["key_sha256"]),
            (ci["sample"], "projected_coefficients_checked", PROJECTED_WORDS - 1),
        )
        for row, name, bad in changes:
            with self.subTest(field=name):
                prior = row[name]
                row[name] = bad
                with self.assertRaises(ValueError):
                    self.validate()
                row[name] = prior

    def test_reject_nonfinite_and_missing_accuracy_diagnostics(self):
        ci_sample = self.report["blocks"][0]["arms"][2]["sample"]
        group = ci_sample["live_scores_by_group"][0]
        group["max_complex_error"] = float("inf")
        with self.assertRaises(ValueError):
            self.validate()
        group["max_complex_error"] = 0
        del ci_sample["live_scores_by_group"]
        with self.assertRaises(KeyError):
            self.validate()

    def test_verified_duplicate_refusal_stops_at_warmup(self):
        row = self.report["blocks"][0]["arms"][0]
        self.report["blocks"] = self.report["blocks"][:1]
        self.report["blocks"][0]["arms"] = [row]
        self.report.update(execution_complete=False, accepted=False, numerical_status="fail", client_context_count=1)
        want = duplicate_references("calibration")[0][0][21]
        row["warmup"]["duplicate_gate"]["gate"].update(max_complex_error=1, outside_gate=1, wrong_rounded=1,
                                                       worst_slot=0, worst_column=21, worst_expected=want,
                                                       worst_observed_complex=[want + 1, 0])
        row["warmup"]["passed"] = False
        with self.assertRaisesRegex(ValueError, "timed a failed warmup"):
            self.validate()
        del row["sample"]
        self.assertEqual(self.validate(), 0)
        result = summarize(self.report, {"eligibility": {"timing_eligibility": "ineligible"}})
        self.assertIsNone(result["contrasts"])
        self.assertEqual(result["first_refusal"]["arm"], "bgv_repeated")

    def test_public_guard_rejection_can_be_recorded_without_samples(self):
        guard = self.report["ci_public_guard"][0]
        guard.update(square_peak=str(prod(CI_Q[:3])), square_pass=False, **{"pass": False})
        with self.assertRaisesRegex(ValueError, "public guard admission"):
            self.validate()
        self.report.update(blocks=[], first_failure="ci_public_guard", accepted=False, execution_complete=False,
                           client_context_count=0, numerical_status="fail")
        self.assertEqual(self.validate(), 0)
        result = summarize(self.report, {"eligibility": {"timing_eligibility": "ineligible"}})
        self.assertEqual(result["refusal_reason"], "ci_public_guard")


class N8192ObserverTests(unittest.TestCase):
    def test_observer_dispatches_all_three_arms_and_rechecks_rehashed_report(self):
        fixture = execution_fixtures.BoundExecutionTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        temp = fixture.attempt.parent
        binary = temp / "quantized.test"
        binary.write_bytes(b"synthetic prepared N8192 three-arm executable")
        workdir = temp / "quantized"
        workdir.mkdir()
        config = provenance.configuration(MODE)
        prepared = execution_fixtures.prepared(binary, workdir)
        prepared.update(source_dirty=False, qualifications=deepcopy(config["qualifications"]))
        fixture.manifest = observer.make_expected(prepared, fixture.manifest["reservation"], MODE,
                                                  fixture.attempt, fixture.host)
        fixture.window["protocol"] = fixture.manifest["protocol"]
        for sample in fixture.window["samples"]:
            if sample["campaign_process"] is not None:
                sample["campaign_process"]["program"] = binary.name

        previous = fixture.report
        fixture.report, _ = campaign_fixture()
        fixture.report.update(execution=previous["execution"], compiled_source_revision=previous["compiled_source_revision"],
                              spec_sha256=config["spec_sha256"], qualifications=config["qualifications"])
        fixture.report["execution"]["executable_sha256"] = prepared["executable_sha256"]
        started = fixture.report["execution"]["started_wall_ns"]
        for block in fixture.report["blocks"]:
            for row in block["arms"]:
                for phase in ("warmup", "sample"):
                    row[phase]["started_wall_ns"] += started
                    row[phase]["ended_wall_ns"] += started
        fixture.write_bundle()
        decision = provenance.audit_execution(fixture.obs, fixture.report_path)
        self.assertEqual(decision["samples_bound_to_execution"], 36)
        self.assertEqual(decision["eligibility"]["timing_eligibility"], "eligible")
        self.assertIn("-test.run=^TestBatch322N8192LiveSquareClient$", fixture.manifest["command"])

        trial = fixture.report["blocks"][0]["arms"][2]["sample"]
        trial["square_reply_bytes"] = trial["reply_bytes"]
        fixture.write_bundle()
        fixture.assert_rejected("B322 actual frame width")


if __name__ == "__main__":
    unittest.main()
