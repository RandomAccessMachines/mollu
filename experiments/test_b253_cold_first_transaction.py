"""Exercise the B253 observer extension with synthetic clocks only."""

import copy
from pathlib import Path
import tempfile
import unittest
import uuid

from experiments import execution_provenance as p
from experiments import observe_cpu_window as observer
from experiments import replay_b253_cold_first_transaction as b253
from experiments.b253_classifier_overlay import generate
from experiments.test_execution_provenance import NOW, NS, clock_point, lease, prepared


class ColdPlanTransactions(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.attempt = root / str(uuid.uuid4())
        self.attempt.mkdir()
        self.obs = self.attempt/"observer.json"
        self.campaign = self.attempt/"campaign.json"
        self.expected = self.attempt/"expected.json"
        self.log = self.attempt/"process.log"
        self.log.write_text("synthetic timestamps, no timed native launch\n")
        workdir = b253.ROOT/"experiments/quantized"
        binary = root/"quantized.test"
        binary.write_bytes(b"synthetic executable")
        compiled = prepared(binary,workdir)
        compiled["source_dirty"] = False
        compiled["b253_overlay"] = generate(root/"overlay",workdir)
        compiled["command"][4:4] = ["-overlay",compiled["b253_overlay"]["definition"]]
        host = {"name":"synthetic","system":"Darwin","machine":"arm64","boot_identity":"test-only","clock":"synthetic"}
        self.manifest = observer.make_expected(compiled,lease(host["name"],NOW-NS,NOW+6*NS),p.COLD_CLASSIFIER,self.attempt,host)
        pilot = p.strict_json((b253.BENCH/"batch-253-cold-first-transaction-pilot-raw.json").read_bytes())
        by_arm = {a["arm"]:a["samples"] for a in pilot["blocks"][0]["arms"]}
        self.report = copy.deepcopy(pilot)
        self.report.pop("binary_sha256")
        self.report["timing_class"] = "observer_required"
        self.report["compiled_source_revision"] = compiled["source_revision"]
        self.report["blocks"] = []
        ordinal = 0
        for d, order in enumerate(p.COLD_ORDERS):
            rows = []
            for arm in order:
                samples = []
                for ref in by_arm[arm]:
                    sample = copy.deepcopy(ref)
                    start = NOW+100_000_000+ordinal*35_000_000
                    step = {"A":1_700_000,"B":1_800_000,"C":1_600_000}[arm]
                    elapsed = step*len(b253.MEASURED)
                    sample.update(client_ordinal=ordinal, started_wall_ns=start, ended_wall_ns=start+elapsed,
                                  complete_ns=elapsed, process_cpu_ns=elapsed, allocation_bytes=4096,
                                  gc=0, public_setup_ns=step*len(b253.PUBLIC),
                                  request_sha256=p.sha256(f"synthetic request {ordinal}".encode()),
                                  reply_sha256=p.sha256(f"synthetic reply {ordinal}".encode()))
                    sample.update({stage+"_ns":step for stage in b253.MEASURED})
                    samples.append(sample)
                    ordinal += 1
                rows.append({"arm":arm,"samples":samples})
            self.report["blocks"].append({"draw":d,"order":order,"arms":rows})
        self.report.update(public_plan_count=ordinal,client_context_count=ordinal,
                           execution={"run_uuid":self.manifest["run_uuid"],"runner_pid":1337,"runner_ppid":42,
                                      "executable_sha256":compiled["executable_sha256"],
                                      "started_wall_ns":NOW+50_000_000,"ended_wall_ns":NOW+3*NS})
        process = {"program":"quantized.test","pid":1337,"ppid":42,"cpu_percent":100}
        samples = []
        for at, phase in ((.01,"before_launch"),(.09,"running"),(2.09,"running"),(3.2,"after_exit")):
            samples.append({"phase":phase,"index":len(samples),"start":clock_point(at),"end":clock_point(at+.001),
                            "parser_success":True,"processes_seen":2,"competing_processes":[],
                            "campaign_process":process if phase=="running" else None})
        self.window = {"schema":p.VERIFIED_OBSERVER_SCHEMA,"protocol":self.manifest["protocol"],"run_uuid":self.manifest["run_uuid"],
                       "host":host,"clock_origin":clock_point(0),"observer_error":None,"samples":samples,"checks":len(samples),
                       "sample_interval_ns":p.INTERVAL_NS,"maximum_gap_ns":p.MAX_GAP_NS,
                       "observed_maximum_gap_ns":max(b["end"]["monotonic_ns"]-a["start"]["monotonic_ns"] for a,b in zip(samples,samples[1:])),
                       "launch":{"pid":1337,"parent_pid":42,"before":clock_point(.02),"after":clock_point(.03)},
                       "exit":{"at":clock_point(3.1),"code":0},"completion":{"at":clock_point(3.3)}}

    def audit(self):
        observer.atomic_json(self.expected,self.manifest)
        expected = p.file_sha256(self.expected)
        self.report["execution"]["expected_manifest_sha256"] = expected
        observer.atomic_json(self.campaign,self.report)
        self.window["expected_manifest_sha256"] = expected
        self.window["completion"].update(expected_manifest_sha256=expected,campaign_sha256=p.file_sha256(self.campaign),
            stdout_sha256=p.file_sha256(self.log),observations_sha256=p.digest_json(self.window["samples"]),
            executable_sha256_after=self.manifest["executable_sha256"])
        observer.atomic_json(self.obs,self.window)
        return p.inspect_execution(self.obs,self.campaign)

    def test_binds_every_first_request_and_rejects_wrong_overlay(self):
        result = self.audit()
        self.assertEqual(result["samples_bound_to_execution"],72)
        self.assertEqual(result["eligibility"]["timing_eligibility"],"eligible")
        self.assertTrue(b253.summarize(self.report,result)["contrasts"]["C/B"]["practical_target"])
        bad = "0" * 64
        self.manifest["prepared"]["b253_overlay"]["replacement_sha256"] = bad
        self.manifest["prepared_sha256"] = p.digest_json(self.manifest["prepared"])
        self.report["overlay_sha256"] = bad
        with self.assertRaisesRegex(ValueError,"prepared build overlay mismatch"):
            self.audit()

    def test_wrong_order_timestamps_and_stage_cannot_qualify(self):
        original = copy.deepcopy(self.report)
        for defect, expectation in (("order","execution order"),("time","timing lies outside"),("stage","clock breakdown")):
            with self.subTest(defect=defect):
                self.report = copy.deepcopy(original)
                block = self.report["blocks"][0]
                sample = block["arms"][0]["samples"][0]
                if defect == "order":
                    block["arms"].reverse()
                elif defect == "time":
                    sample["started_wall_ns"] = 5
                else:
                    sample["public_setup_ns"] += 1
                with self.assertRaisesRegex(ValueError,expectation):
                    self.audit()

    def test_interference_keeps_diagnostics_ineligible(self):
        self.window["samples"][1]["competing_processes"] = [{"program":"unrelated","pid":3000,"ppid":1,"cpu_percent":100}]
        attestation = self.audit()
        self.assertEqual(attestation["eligibility"]["timing_eligibility"],"ineligible")
        self.assertIsNone(b253.summarize(self.report,attestation)["contrasts"]["C/B"]["practical_target"])


if __name__ == "__main__":
    unittest.main()
