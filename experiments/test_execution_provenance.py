import copy
import json
import os
from pathlib import Path
import socket
import sys
import tempfile
import time
import unittest
from unittest import mock
import uuid

from experiments import execution_provenance as provenance
from experiments import observe_cpu_window as observer


NS = 1_000_000_000
NOW = 1_789_000_000 * NS
TREE = {"source_revision": "a" * 40, "source_tree_sha256": "b" * 64, "source_dirty": True}


def clock_point(seconds):
    return {"wall_ns": NOW + int(seconds * NS), "monotonic_ns": NS + int(seconds * NS)}


def prepared(binary, directory):
    return {
        "schema": provenance.PREPARED_SCHEMA, **TREE,
        "executable": str(binary), "working_directory": str(directory),
        "executable_sha256": provenance.file_sha256(binary),
        "command": ["go", "test", "-c", "-p=2", "-o", str(binary), "."],
        "exit": 0, "go_version": "go version go1.25.2 darwin/arm64",
    }


def lease(host, start, end):
    return {
        "schema": provenance.RESERVATION_SCHEMA, "reservation_id": "synthetic-unittest",
        "coordinator": "synthetic-unittest", "host": host, "start_wall_ns": start,
        "end_wall_ns": end, "covered_work": sorted(provenance.COVERED_WORK),
        "evidence": "test fixture only"
    }


class BoundExecutionTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        root = Path(self.temporary.name)
        self.run_id = str(uuid.uuid4())
        self.attempt = root / self.run_id
        self.attempt.mkdir()
        self.obs = self.attempt / "observer.json"
        self.expected = self.attempt / "expected.json"
        self.report_path = self.attempt / "campaign.json"
        self.log = self.attempt / "process.log"
        self.log.write_text("synthetic process output\n")
        binary = root / "ckks.test"
        binary.write_bytes(b"synthetic executable receipt")
        self.host = {"name": "synthetic", "system": "Darwin", "machine": "arm64",
                     "boot_identity": "synthetic-boot", "clock": "synthetic-monotonic"}
        self.manifest = observer.make_expected(
            prepared(binary, root), lease("synthetic", NOW - NS, NOW + 12 * NS),
            "confirmation", self.attempt, self.host)
        self.pid, self.ppid = 1225, 901
        self.report = {
            "execution": {"run_uuid": self.run_id, "runner_pid": self.pid, "runner_ppid": self.ppid,
                          "executable_sha256": self.manifest["executable_sha256"],
                          "started_wall_ns": NOW + NS // 10, "ended_wall_ns": NOW + 8 * NS},
            "mode": "confirmation", "grouped_trace_layout": "indexed", "log_n": 15, "log_slots": 7,
            "required_independent_draws": 4, "required_timed_inputs_per_draw": 2,
            "gomaxprocs": 2, "gomemlimit": "6800MiB", "compiled_source_revision": TREE["source_revision"],
            "execution_complete": True, "numerical_status": "pass", "accepted": True, "key_blocks": [],
        }
        start = NOW + NS // 2
        for draw in range(4):
            workers = []
            for arm in range(2):
                samples = []
                for _ in range(2):
                    end = start + NS // 8
                    samples.append({"two_cycle_online_ns": end - start,
                                    "execution": {"run_uuid": self.run_id,
                                                  "started_wall_ns": start, "ended_wall_ns": end}})
                    start += NS // 4
                workers.append({"pid": 1400 + draw * 2 + arm, "samples": samples})
            self.report["key_blocks"].append({"workers_in_execution_order": workers})
        self.window = {
            "schema": provenance.VERIFIED_OBSERVER_SCHEMA, "run_uuid": self.run_id,
            "protocol": self.manifest["protocol"], "host": self.host,
            "clock_origin": clock_point(0), "observer_error": None,
            "launch": {"pid": self.pid, "parent_pid": self.ppid, "before": clock_point(0.02),
                       "after": clock_point(0.04)},
            "exit": {"at": clock_point(8.2), "code": 0}, "completion": {"at": clock_point(8.5)},
            "sample_interval_ns": provenance.INTERVAL_NS, "maximum_gap_ns": provenance.MAX_GAP_NS,
            "samples": [],
        }
        witness = {"pid": self.pid, "ppid": self.ppid, "cpu_percent": 45, "program": "ckks.test"}
        for t, phase in [(0.01, "before_launch"), (0.1, "running"), (2.1, "running"), (4.1, "running"),
                         (6.1, "running"), (8.1, "running"), (8.3, "after_exit")]:
            samples = self.window["samples"]
            samples.append({"phase": phase, "index": len(samples), "start": clock_point(t),
                            "end": clock_point(t + 0.001), "parser_success": True, "processes_seen": 3,
                            "campaign_process": copy.deepcopy(witness) if phase == "running" else None,
                            "competing_processes": [], "exit_observed": False})
        self.window["checks"] = len(self.window["samples"])
        self.window["observed_maximum_gap_ns"] = max(
            b["end"]["monotonic_ns"] - a["start"]["monotonic_ns"]
            for a, b in zip(self.window["samples"], self.window["samples"][1:])
        )
        self.write_bundle()

    def write_bundle(self):
        observer.atomic_json(self.expected, self.manifest)
        expected_hash = provenance.file_sha256(self.expected)
        self.report["execution"]["expected_manifest_sha256"] = expected_hash
        self.window["expected_manifest_sha256"] = expected_hash
        observer.atomic_json(self.report_path, self.report)
        self.window["completion"].update({
            "expected_manifest_sha256": expected_hash, "campaign_sha256": provenance.file_sha256(self.report_path),
            "stdout_sha256": provenance.file_sha256(self.log),
            "executable_sha256_after": self.manifest["executable_sha256"],
            "observations_sha256": provenance.digest_json(self.window["samples"])
        })
        observer.atomic_json(self.obs, self.window)

    def assert_rejected(self, reason):
        with self.assertRaisesRegex(ValueError, reason):
            provenance.audit_execution(self.obs, self.report_path)

    def test_complete_synthetic_bundle(self):
        summary = provenance.audit_execution(self.obs, self.report_path)
        self.assertEqual(summary["samples_bound_to_execution"], 16)
        self.assertEqual(summary["eligibility"]["timing_eligibility"], "eligible")

    def test_balanced_cap_order_is_bound(self):
        mode = "cap-one-p-balanced"
        self.manifest = observer.make_expected(
            self.manifest["prepared"], self.manifest["reservation"], mode, self.attempt, self.host)
        self.window["protocol"] = self.manifest["protocol"]
        self.report["mode"] = mode
        blocks = self.report["key_blocks"] = []
        start = NOW + NS // 2
        for draw, order in enumerate(self.manifest["configuration"]["arm_order"]):
            workers = []
            for position, arm in enumerate(order):
                samples = []
                for _ in range(2):
                    end = start + NS // 16
                    samples.append({"two_cycle_online_ns": end - start,
                                    "execution": {"run_uuid": self.run_id,
                                                  "started_wall_ns": start, "ended_wall_ns": end}})
                    start += NS // 8
                workers.append({"arm": arm, "pid": 1400 + draw * 4 + position, "samples": samples})
            blocks.append({"independent_key_draw": draw, "workers_in_execution_order": workers,
                           "manifests_in_execution_order": [{"arm": arm} for arm in order]})
        self.write_bundle()
        self.assertEqual(provenance.audit_execution(self.obs, self.report_path)["samples_bound_to_execution"], 32)

        manifests = blocks[0]["manifests_in_execution_order"]
        manifests[1], manifests[2] = manifests[2], manifests[1]
        self.write_bundle()
        self.assert_rejected("balanced campaign arm order")

    def test_n8192_classifier_rejects_changed_roster_or_qualification(self):
        mode = provenance.N8192_LIVE_SQUARE_CLASSIFIER
        config = provenance.configuration(mode)
        quantized = self.attempt.parent / "quantized"
        quantized.mkdir()
        binary = quantized / "quantized.test"
        binary.write_bytes(b"synthetic N8192 executable")
        receipt = prepared(binary, quantized)
        receipt.update(source_dirty=False, qualifications=copy.deepcopy(config["qualifications"]))
        expected = observer.make_expected(receipt, self.manifest["reservation"], mode, self.attempt, self.host)
        self.assertEqual(provenance.validate_manifest(expected), config)

        changed = copy.deepcopy(expected)
        changed["configuration"]["arm_order"][0].reverse()
        changed["configuration_sha256"] = provenance.digest_json(changed["configuration"])
        with self.assertRaisesRegex(ValueError, "configuration or protocol mismatch"):
            provenance.validate_manifest(changed)

        changed = copy.deepcopy(expected)
        del changed["prepared"]["qualifications"]["bgv_sparse"]
        changed["prepared_sha256"] = provenance.digest_json(changed["prepared"])
        with self.assertRaisesRegex(ValueError, "prepared qualification differs"):
            provenance.validate_manifest(changed)

    def test_ambiguous_transaction_abort_stops_the_confirmation_series(self):
        protocol = provenance.PROTOCOLS[provenance.N8192_LIVE_SQUARE_CLASSIFIER]
        history = {"protocol": protocol, "launch": {"pid": 10}, "statuses": {
            "timing_eligibility": "ineligible", "numerical_and_metadata_correctness": "requires_diagnosis",
        }}
        observer.atomic_json(self.obs, history)
        with self.assertRaisesRegex(ValueError, "aborted transaction requires diagnosis"):
            observer.check_budget(self.attempt.parent, self.attempt.with_name(str(uuid.uuid4())), protocol)

    def test_legacy_stale_2020_window(self):
        observer.atomic_json(self.obs, {"start": "2020-06-05T12:30:00+00:00",
                                        "end": "2020-06-05T12:40:00+00:00", "checks": 1, "exit": 0,
                                        "sample_interval_seconds": 2,
                                        "competing_build_or_test_observations": []})
        self.assert_rejected("versioned execution evidence|legacy")

    def test_long_window_with_wrong_uuid(self):
        self.window["run_uuid"] = str(uuid.uuid4())
        self.write_bundle()
        self.assert_rejected("observer does not match its launch manifest")

    def test_mismatched_executable(self):
        self.report["execution"]["executable_sha256"] = "c" * 64
        self.write_bundle()
        self.assert_rejected("runner was not bound")

    def test_mismatched_configuration(self):
        self.report["gomemlimit"] = "6801MiB"
        self.write_bundle()
        self.assert_rejected("runner configuration mismatch")

    def test_mismatched_prepared_receipt(self):
        self.manifest["prepared"]["executable_sha256"] = "d" * 64
        self.write_bundle()
        self.assert_rejected("prepared receipt mismatch")

    def test_wrong_result_hash(self):
        self.report_path.write_bytes(self.report_path.read_bytes() + b" ")
        self.assert_rejected("completion artifact or executable hash mismatch")

    def test_wrong_stdout_hash(self):
        self.log.write_text("different process output\n")
        self.assert_rejected("completion artifact or executable hash mismatch")

    def test_wrong_runner_pid_with_consistent_hashes(self):
        self.report["execution"]["runner_pid"] = self.pid + 1
        self.write_bundle()
        self.assert_rejected("runner PID or parent PID")

    def test_mismatched_sample_uuid(self):
        self.report["key_blocks"][0]["workers_in_execution_order"][0]["samples"][0]["execution"]["run_uuid"] = (
            str(uuid.uuid4()))
        self.write_bundle()
        self.assert_rejected("unbound or unordered sample")

    def test_sample_outside_runner_coverage(self):
        first = self.report["key_blocks"][0]["workers_in_execution_order"][0]["samples"][0]["execution"]
        first["started_wall_ns"] = NOW
        self.write_bundle()
        self.assert_rejected("unbound or unordered sample")

    def test_truncated_observations(self):
        self.window["samples"].pop()
        self.write_bundle()
        self.assert_rejected("missing or truncated observations")

    def test_missing_completion(self):
        self.window.pop("completion")
        observer.atomic_json(self.obs, self.window)
        self.assert_rejected("missing versioned execution evidence")

    def test_excessive_gap_with_matching_count(self):
        samples = self.window["samples"]
        del samples[2:5]
        for i, sample in enumerate(samples):
            sample["index"] = i
        self.window["checks"] = len(samples)
        self.write_bundle()
        self.assert_rejected("excessive or inconsistent sampling gaps")

    def test_observer_failure(self):
        self.window["observer_error"] = "ps timed out"
        self.write_bundle()
        self.assert_rejected("observer terminated abnormally")

    def test_malformed_process_observation(self):
        self.window["samples"][1]["campaign_process"]["cpu_percent"] = "corrupt"
        self.write_bundle()
        self.assert_rejected("process witness differs")

    def test_observed_interference(self):
        self.window["samples"][1]["competing_processes"].append(
            {"pid": 44, "ppid": 2, "program": "sage", "cpu_percent": 77})
        self.write_bundle()
        summary = provenance.inspect_execution(self.obs, self.report_path)
        self.assertEqual(summary["eligibility"]["provenance_validation"], "pass")
        self.assertEqual(summary["eligibility"]["observed_interference"], "observed")
        self.assert_rejected("observed competing processes")

    def test_numerical_failure_is_a_distinct_attested_outcome(self):
        self.report["numerical_status"] = "fail"
        self.report["accepted"] = False
        self.window["exit"]["code"] = 1
        self.write_bundle()
        summary = provenance.inspect_execution(self.obs, self.report_path)
        self.assertEqual(summary["eligibility"]["execution_completeness"], "complete")
        self.assertEqual(summary["eligibility"]["provenance_validation"], "pass")
        self.assertEqual(summary["eligibility"]["numerical_and_metadata_correctness"], "fail")
        self.assert_rejected("complete accepted numerical execution required")

    def test_incomplete_reservation(self):
        self.manifest["reservation"]["end_wall_ns"] = NOW + NS
        self.manifest["reservation_sha256"] = provenance.digest_json(self.manifest["reservation"])
        self.write_bundle()
        self.assert_rejected("reservation does not cover actual execution")


class ObserverAttemptTests(unittest.TestCase):
    def test_preflight_failure_freshens_latest_without_overwriting_old_evidence(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            old_dir = root / str(uuid.uuid4())
            old_dir.mkdir()
            old = old_dir / "observer.json"
            observer.atomic_json(old, {"schema": provenance.VERIFIED_OBSERVER_SCHEMA,
                                       "protocol": provenance.PROTOCOLS["mixed-one-p"],
                                       "launch": {"pid": 1}, "statuses": {"timing_eligibility": "eligible",
                                                                         "numerical_and_metadata_correctness": "pass"}})
            observer.atomic_json(root / "latest.json", {"observer": f"{old_dir.name}/observer.json"})
            newest, eligible = observer.run_attempt(root, root / "missing-prepared.json", root / "missing-lease.json",
                                                    "confirmation")
            latest = json.loads((root / "latest.json").read_text())
            self.assertFalse(eligible)
            self.assertNotEqual(newest, old)
            self.assertEqual((root / latest["observer"]).resolve(), newest)
            self.assertEqual(json.loads(newest.read_text())["statuses"]["execution_completeness"], "not_started")
            self.assertEqual(json.loads(old.read_text())["statuses"]["timing_eligibility"], "eligible")

    def test_ps_parser_rejects_bad_fields(self):
        for text in ("", "27 1 NaN mystery", "31 missing", "31 5 2.4 test\n31 4 2.0 another"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                observer.parse_processes(text)

    def test_launcher_captures_real_synthetic_child_and_result(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            parent_path = root / "prepared.json"
            reservation_path = root / "reservation.json"
            child_code = root / "fake_campaign.py"
            child_code.write_text("""
import hashlib, json, os, time
from pathlib import Path
import sys
e = os.environ
m = Path(e['MOLLU_EXECUTION_MANIFEST']).read_bytes()
started = time.time_ns()
time.sleep(0.15)
blocks = []
for draw in range(4):
    workers = []
    for arm in range(2):
        samples = []
        for _ in range(2):
            before = time.time_ns()
            time.sleep(0.004)
            after = time.time_ns()
            samples.append(dict(two_cycle_online_ns=after-before, execution=dict(
                run_uuid=e['MOLLU_EXECUTION_UUID'], started_wall_ns=before, ended_wall_ns=after)))
        workers.append(dict(pid=1400+2*draw+arm, samples=samples))
    blocks.append(dict(workers_in_execution_order=workers))
execution = dict(run_uuid=e['MOLLU_EXECUTION_UUID'], expected_manifest_sha256=hashlib.sha256(m).hexdigest(),
                 executable_sha256=hashlib.sha256(Path(sys.executable).read_bytes()).hexdigest(),
                 runner_pid=os.getpid(), runner_ppid=os.getppid(), started_wall_ns=started,
                 ended_wall_ns=time.time_ns())
report = dict(mode='confirmation', grouped_trace_layout='indexed', log_n=15, log_slots=7,
              required_independent_draws=4, required_timed_inputs_per_draw=2,
              gomaxprocs=2, gomemlimit='6800MiB', compiled_source_revision='a'*40,
              execution_complete=True, numerical_status='pass', accepted=True, key_blocks=blocks,
              execution=execution)
Path(e['MOLLU_PIPELINE_REPORT']).write_text(json.dumps(report))
""")
            observer.atomic_json(parent_path, prepared(Path(sys.executable).resolve(), root))
            now = time.time_ns()
            observer.atomic_json(reservation_path, lease(socket.gethostname(), now - NS, now + 15 * NS))
            # This test uses a mock numerical runner and artificial coordinator
            # receipt. It still observes its actual Popen process and artifacts.
            with mock.patch.object(observer, "go_test_args", return_value=[str(child_code)]), \
                 mock.patch.object(provenance, "GO_TEST_ARGS", [str(child_code)]), \
                 mock.patch.object(observer, "source_identity", return_value=TREE), \
                 mock.patch.object(observer, "competing_processes", return_value=[]):
                result, eligible = observer.run_attempt(root / "series", parent_path, reservation_path,
                                                        "confirmation")
                self.assertTrue(eligible, result.read_text())
                audit = provenance.audit_execution(result, result.parent / "campaign.json")
                self.assertEqual(audit["samples_bound_to_execution"], 16)


if __name__ == "__main__":
    unittest.main()
