"""Focused acceptance regressions against the archived isolated workers."""

from copy import deepcopy
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
from unittest import TestCase

from experiments.observe_b210_isolated_first_block import audit
from experiments.replay_b210_isolated_first_block import BENCH, load, packet_gates, references, summarize


ATTEMPT = BENCH / "batch-210-isolated-first-block/8be33bfd-f5e5-41ea-b78d-cba337cc8bc6"
QUALIFICATION = BENCH / "batch-210-isolated-qualification"


class IsolatedFirstBlockAcceptance(TestCase):
    def test_eligible_public_replay(self):
        report = audit(ATTEMPT)
        self.assertEqual(report, load(ATTEMPT / "summary.json"))
        self.assertTrue(report["eligible"])
        self.assertEqual(report["independent_key_draws"], 4)
        self.assertFalse(report["timing"]["wall_ns"]["numeric_target_pass"])

    def test_completed_observer_rejects_changed_public_records(self):
        with TemporaryDirectory() as d:
            attempt = Path(d) / ATTEMPT.name
            copytree(ATTEMPT, attempt)
            path = attempt / "records/draw-0-delayed_p15-worker.json"
            path.write_bytes(path.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "completion artifact hash mismatch"):
                audit(attempt)

    def test_qualification_rejects_nonfinite_error_over_budget_or_wrong_level(self):
        report = load(QUALIFICATION / "qualification.json")
        arm = report["blocks"][0][0]
        base = arm["trusted"][1]
        sample = arm["worker"]["samples"][1]
        profiles, kappa, _ = references()
        q, _, _, _, levels = profiles[arm["name"]]
        for field, value in (("max_complex_error", float("nan")),
                             ("max_complex_error", float("inf")),
                             ("max_complex_error", .002001), ("level", 1)):
            with self.subTest(field=field, value=value):
                packet = deepcopy(base)
                packet["checks"]["layer"][field] = value
                with self.assertRaises(ValueError):
                    packet_gates(packet, q, levels, False, kappa, sample)

    def test_qualification_rejects_reordered_workers(self):
        report = load(QUALIFICATION / "qualification.json")
        report["blocks"][0].reverse()
        with self.assertRaisesRegex(ValueError, "wrong frozen worker order"):
            summarize(report, QUALIFICATION / "records")
