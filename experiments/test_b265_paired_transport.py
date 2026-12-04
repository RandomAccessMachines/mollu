import copy
import json
from pathlib import Path
import tempfile
import unittest

from experiments.execution_provenance import PAIRED_RMS, configuration, strict_json
from experiments.replay_b265_paired_transport import check_roster, pilot


ROOT = Path(__file__).resolve().parents[1] / "benchmarks"
PILOT = ROOT / "batch-265-paired-transport-pilot.json"
CAMPAIGN = (ROOT / "batch-265-paired-transport" / "fca7d1a7-42b2-462e-bd26-7162bf22ae14" / "campaign.json")


class PairedTransportTests(unittest.TestCase):
    def test_missing_pilot_state_is_rejected(self):
        report = strict_json(PILOT.read_bytes())
        report["blocks"][0]["samples"][0]["decoded_le"].pop()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "incomplete.json"
            path.write_text(json.dumps(report))
            with self.assertRaisesRegex(ValueError, "missing B265 pilot encrypted state"):
                pilot(path)

    def test_warmup_and_pass_status_are_required(self):
        report = strict_json(CAMPAIGN.read_bytes())
        config = configuration(PAIRED_RMS)
        check_roster(report, config, timed=True)
        missing = copy.deepcopy(report)
        missing["blocks"][0]["warmups"].pop()
        with self.assertRaisesRegex(ValueError, "wrong B265 warmup order"):
            check_roster(missing, config, timed=True)
        first = report["blocks"][0]["warmups"][0]
        first["gate_passed"] = False
        first["failures"][0] = "sampled warmup gate"
        with self.assertRaisesRegex(ValueError, "wrong B265 gate outcome"):
            check_roster(report, config, timed=True)
