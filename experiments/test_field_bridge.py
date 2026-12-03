"""Failure regressions for the prepared-value receipt gates."""

import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from experiments.stories_field_bridge import ROOT, replay


class DeepValueReceiptTests(unittest.TestCase):
    def test_rejects_missing_inputs_nonfinite_timers_and_broken_fold(self):
        receipt = json.loads(
            (ROOT / "benchmarks/batch-128-deep-field-value-raw.json").read_bytes()
        )

        def drop_input(packet):
            packet["input_sha256"].pop()

        def nonfinite_timer(packet):
            packet["arms"][0]["online_cpu_ns"] = float("nan")

        def change_phase(packet):
            packet["arms"][0]["final_features"][0]["phases"][0] += 1

        with TemporaryDirectory() as base:
            path = Path(base) / "tampered.json"
            for tamper, message in (
                (drop_input, "missing input fingerprints"),
                (nonfinite_timer, "nonfinite receipt value"),
                (change_phase, "do not reproduce final ciphertext phase"),
            ):
                with self.subTest(tamper=tamper.__name__):
                    raw = copy.deepcopy(receipt)
                    tamper(raw["draws"][0]["probes"][0])
                    path.write_text(json.dumps(raw))
                    with self.assertRaisesRegex(ValueError, message):
                        replay(128, path)


if __name__ == "__main__":
    unittest.main()
