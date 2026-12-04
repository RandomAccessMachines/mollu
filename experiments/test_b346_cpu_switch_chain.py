"""Independent endpoint and work-accounting regressions for the B346 mode."""

from copy import deepcopy
import hashlib
from pathlib import Path
import unittest

from experiments.execution_provenance import configuration, go_test_args
from experiments.replay_b346_cpu_switch_chain import (
    ARENA_BYTES, B346_CONFIG, DECK, NATIVE_WORK, ORDER, SCRATCH_BYTES,
    SOURCE_BYTES, STATE_BYTES, reference_work, summarize, validate_report,
)


def synthetic_run():
    def digest(name):
        return hashlib.sha256(name.encode()).hexdigest()

    start = 1_000_000_000
    key_blocks = []
    for draw, order in enumerate(ORDER):
        qualified = [
            {"fixture_id": 3 * draw + n, "input_sha256": digest(f"fixture {draw}/{n}"),
             "identical_checkpoint_sha256": [digest(f"output {draw}/{n}/{i}") for i in range(len(DECK))],
             "checkpoint_max_complex_error": [1e-8] * len(DECK), "protected_work": reference_work()}
            for n in range(3)
        ]
        arms = []
        for name in order:
            protected = name == "protected"
            times = []
            for fixture in qualified[1:]:
                elapsed = 9_000_000 if protected else 10_000_000
                times.append({"fixture_id": fixture["fixture_id"], "input_sha256": fixture["input_sha256"],
                              "output_sha256": fixture["identical_checkpoint_sha256"][-1],
                              "whole_chain_ns": elapsed, "execution": {"run_uuid": "bound", "started_wall_ns": start,
                                                                       "ended_wall_ns": start + elapsed},
                              "online_mallocs_delta": 0, "online_total_alloc_delta": 0, "online_gc_delta": 0,
                              "work": reference_work() if protected else NATIVE_WORK.copy()})
                start += elapsed + 1
            arms.append({"name": name, "prepare_ns": 10, "public_plan_ns": 1 if protected else 0,
                         "disjoint_warmup_sha256": qualified[0]["identical_checkpoint_sha256"][-1],
                         "named_backing": {"common_expanded_source_bytes": SOURCE_BYTES, "chain_coefficient_buffers_bytes": STATE_BYTES,
                                           "arena_coefficients_bytes": ARENA_BYTES if protected else 0,
                                           "descriptor_backing_bytes": 1 if protected else 0,
                                           "request_slice_backing_bytes": 1 if protected else 0,
                                           "plan_selected_ids": 1 if protected else 0,
                                           "owned_coefficient_scratch_bytes": SCRATCH_BYTES if protected else 0},
                         "samples": times})
        key_blocks.append({"independent_draw": draw, "key_generation_ns": 10,
                           "common_key_sha256": [digest(f"key {draw}/{name}") for name in ["A", "B"]],
                           "qualified": qualified, "timed_in_execution_order": arms})
    return {"configuration": deepcopy(B346_CONFIG), "key_blocks": key_blocks, "execution": {"run_uuid": "bound"},
            "common_process_peak_rss_bytes": 12_345, "execution_complete": True, "accepted": True, "numerical_status": "pass"}


class CpuSwitchChain(unittest.TestCase):
    def test_protocol(self):
        spec = Path(__file__).resolve().parents[1] / "research/batches/346-cpu-switch-chain-spec.md"
        self.assertEqual(configuration(B346_CONFIG["mode"])["spec_sha256"], hashlib.sha256(spec.read_bytes()).hexdigest())
        self.assertEqual(go_test_args(B346_CONFIG["mode"])[0], "-test.run=^TestBatch346SwitchChain$")
        changed = configuration(B346_CONFIG["mode"])
        changed["chain"][0][1] = 63
        changed["arm_order"][0].reverse()
        self.assertEqual(configuration(B346_CONFIG["mode"])["chain"][0], [1, 64])
        self.assertEqual(configuration(B346_CONFIG["mode"])["arm_order"][0], ["native", "protected"])
        self.assertEqual(reference_work(), {"lowerings": 12, "arena_hits": 809, "arena_misses": 1526,
                                            "hit_batches": 28, "miss_batches": 50, "staged_key_bytes": 25001984,
                                            "peak_populated_slots": 192, "evictions": 426, "promotions": 586,
                                            "final_persistent_slots": 160})

    def test_bound_work_and_pairing(self):
        report = synthetic_run()
        self.assertEqual(validate_report(report, B346_CONFIG, 10**9, 2*10**9), 16)
        result = summarize(report)
        self.assertEqual(result["median_ratio"], 0.9)
        self.assertEqual(result["independent_key_draws"], 4)
        self.assertTrue(result["target_met"])

    def test_reject_altered_evidence(self):
        mutations = [
            lambda r, b, a, s: r["configuration"]["chain"][0].__setitem__(1, 63),
            lambda r, b, a, s: b["timed_in_execution_order"].reverse(),
            lambda r, b, a, s: b["qualified"][0]["checkpoint_max_complex_error"].__setitem__(0, float("nan")),
            lambda r, b, a, s: b["qualified"][0]["identical_checkpoint_sha256"].pop(),
            lambda r, b, a, s: a["samples"].pop(),
            lambda r, b, a, s: s.__setitem__("input_sha256", b["qualified"][0]["input_sha256"]),
            lambda r, b, a, s: s["execution"].__setitem__("run_uuid", "previous-run"),
            lambda r, b, a, s: s["work"].__setitem__("lowerings", 11),
        ]
        for mutate in mutations:
            r = synthetic_run()
            b = r["key_blocks"][0]
            a = b["timed_in_execution_order"][0]
            mutate(r, b, a, a["samples"][0])
            with self.assertRaises(ValueError):
                validate_report(r, B346_CONFIG, 10**9, 2*10**9)


if __name__ == "__main__":
    unittest.main()
