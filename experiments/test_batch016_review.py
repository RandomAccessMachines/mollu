"""Independent tests for the campaign replay and frozen decision rule."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest

from experiments import replay_batch015_review as review


HISTORICAL = Path(__file__).resolve().parents[1] / "benchmarks/batch-015-pipeline-build-overlap-m1-max.json"


class CampaignReviewTest(unittest.TestCase):
    def test_stale_observer_cannot_admit_a_complete_campaign(self):
        report = json.loads(HISTORICAL.read_text())
        metrics = review.audit_campaign(report)
        self.assertEqual(metrics["pair_summary"]["count"], 8)
        self.assertEqual(review.decisions(report, metrics, bound=False)["timing_eligibility"], "ineligible")
        with tempfile.TemporaryDirectory() as directory:
            window = Path(directory) / "window.json"
            window.write_text(json.dumps({
                "start": "2020-01-01T00:00:00+00:00",
                "end": "2020-01-01T00:10:00+00:00",
                "checks": 1,
                "sample_interval_seconds": 2,
                "exit": 0,
                "competing_build_or_test_observations": [],
            }))
            with self.assertRaises(ValueError):
                review.audit_window(window, HISTORICAL)

    def test_predeclared_threshold_uses_paired_ratios_and_every_key_draw(self):
        native, grouped = review.NATIVE, review.GROUPED
        report = {
            "mode": "confirmation",
            "key_blocks": [
                {"workers_in_execution_order": [
                    {"arm": native, "samples": [{"two_cycle_online_ns": 1000}] * 2},
                    {"arm": grouped, "samples": [{"two_cycle_online_ns": 950}] * 2},
                ]} for _ in range(4)
            ],
        }
        metrics = {"worker_metrics": {
            arm: {
                "loaded_key_coefficient_bytes": payload,
                "post_gc_heap_after_key_load_bytes": heap,
                "peak_process_rss_through_online_bytes": rss,
            } for arm, payload, heap, rss in ((native, 1000, 1100, 2000), (grouped, 900, 1000, 1999))
        }}
        decide = lambda: review.decisions(report, metrics, bound=True)
        self.assertEqual(decide()["latency_target"], "pass")
        self.assertEqual(decide()["memory_target"], "pass")
        report["key_blocks"][0]["workers_in_execution_order"][1]["samples"] = [
            {"two_cycle_online_ns": 1000}] * 2
        metrics["worker_metrics"][grouped]["peak_process_rss_through_online_bytes"] = 2000
        self.assertEqual(decide()["latency_target"], "missed")
        self.assertEqual(decide()["memory_target"], "missed")

    def test_independent_mixed_dependency_receipts(self):
        both_returns = (
            (review.NATIVE, "", 3988),
            (review.GROUPED, "indexed", 4001.5),
            (review.ONE_P_GROUPED, "indexed", 4001),
            (review.ONE_P_MIXED, "indexed", 3868),
            (review.TWO_P_MIXED, "indexed", 3868.5),
        )
        for arm, layout, expected_mib in both_returns:
            with self.subTest(arm=arm):
                closure = review.expected_manifest(arm, layout)
                coefficients = sum(key["loaded_coefficient_bytes"] for key in closure.values())
                self.assertEqual(2 * coefficients, int(2 * expected_mib) << 20)
                serialized = sum(key["serialized_bytes"] for key in closure.values())
                if arm == review.NATIVE:
                    self.assertEqual(serialized, 4181870832)
                if arm == review.GROUPED:
                    self.assertEqual(serialized, 4196025088)
                if arm in review.MIXED_ARMS:
                    self.assertNotIn("grouped-15873", closure)
                    consumer = review.use("trace", "step_0", 16)
                    self.assertIn(consumer, closure["native-15873"]["consumers"])
                    self.assertEqual(6, sum(key["kind"] == "exact-galois" for key in closure.values()))

    def test_three_arm_audit_rejects_merely_parameter_matched_return(self):
        # Synthetic audit fixture derived from archived format and count
        # receipts. Its latencies, hashes and output records are not evidence.
        report = json.loads(HISTORICAL.read_text())
        _, _, arms = review.MODES["mixed-one-p"]
        report["mode"] = "mixed-one-p"
        for draw, block in enumerate(report["key_blocks"]):
            block["inputs_warmup_then_timed"] = [
                {**item, "public_fixture": 1800 + 10 * draw + index}
                for index, item in enumerate(block["inputs_warmup_then_timed"])
            ]
            base_worker = block["workers_in_execution_order"][0]
            block["workers_in_execution_order"] = []
            block["manifests_in_execution_order"] = []
            for position, idx in enumerate(review.MIXED_ORDERS[draw]):
                arm = arms[idx]
                layout = "" if arm == review.NATIVE else "indexed"
                keys = [
                    {**key, "material_sha256": digest(f"{draw}:{key['id']}"), "generation_ns": 1,
                     "aggregation_ns": 1, "serialization_and_hash_ns": 1}
                    for key in review.expected_manifest(arm, layout).values()
                ]
                manifest = {"arm": arm, "grouped_trace_layout": layout, "log_n": 15,
                            "log_slots": review.LOG_SLOTS, "keys": keys}
                block["manifests_in_execution_order"].append(manifest)
                worker = deepcopy(base_worker)
                worker.update(
                    arm=arm,
                    pid=10000 + 10 * draw + position,
                    warmup_input=block["inputs_warmup_then_timed"][0],
                    loaded_key_ids=[key["id"] for key in keys],
                    loaded_key_serialized_bytes=sum(key["serialized_bytes"] for key in keys),
                    loaded_key_coefficient_bytes=sum(key["loaded_coefficient_bytes"] for key in keys),
                    return_scratch_coefficient_bytes=23330816,
                    grouped_trace_scratch_coefficient_bytes=0 if arm == review.NATIVE else 50593792,
                )
                for index, sample in enumerate(worker["samples"], 1):
                    sample["input"] = block["inputs_warmup_then_timed"][index]
                    source_hash = sample["input"]["ciphertext_sha256"]
                    for cycle_index, cycle in enumerate(sample["cycles"]):
                        target = digest(f"{draw}:{arm}:{index}:{cycle_index}")
                        cycle.update(pre_drop_input_sha256=source_hash, projected_output_sha256=target)
                        source_hash = target
                block["workers_in_execution_order"].append(worker)
                if arm == review.ONE_P_MIXED and draw == 0:
                    block["mixed_phase_outside_timing"] = [
                        {
                            "cycle": i + 1,
                            "input_sha256": cycle["pre_drop_input_sha256"],
                            "projection_sha256": cycle["projected_output_sha256"],
                            "final_trace_ciphertext_sha256": digest(f"synthetic-trace:{i}"),
                            "input_phase_residual_linf_q0": "0",
                            "bridge_phase_residual_linf_q0": "0",
                            "return_phase_residual_linf_q": "0",
                            "normalized_return_residual_linf_q": "0",
                            "steps": [
                                {
                                    "galois": g,
                                    "key_id": f'{"native" if step == 0 else "grouped"}-{g}',
                                    "local_residual_linf": "0",
                                    "trace_only_residual_linf": "0",
                                    "propagated_return_residual_linf": "0",
                                    "residual_with_return_linf": "0",
                                }
                                for step, g in enumerate(review.trace_galois_sequence())
                            ],
                        }
                        for i, cycle in enumerate(worker["samples"][0]["cycles"])
                    ]
        evidence = review.audit_campaign(report)
        self.assertEqual(evidence["process_position_counts"], {
            review.NATIVE: [2, 0, 2], review.ONE_P_GROUPED: [1, 2, 1], review.ONE_P_MIXED: [1, 2, 1],
        })
        comparisons = evidence["comparison_by_reference_then_candidate"]
        self.assertEqual(len(comparisons), 3)
        self.assertTrue(all(result["pair_summary"]["count"] == 8 for result in comparisons.values()))
        self.assertTrue(all(len(result["by_first_arm"]) == 2
                            for result in comparisons.values()))

        output_bank = report["key_blocks"][0]["manifests_in_execution_order"][2]["keys"]
        next(key for key in output_bank if key["id"] == "return-full-q-p0")["material_sha256"] = digest("unpaired return")
        with self.assertRaisesRegex(ValueError, "different realized material"):
            review.audit_campaign(report)


def digest(label):
    return sha256(label.encode()).hexdigest()
