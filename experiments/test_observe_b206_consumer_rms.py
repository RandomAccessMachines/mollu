"""Regression checks for the archived complete, timing-ineligible B206 run."""

from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
import uuid

from experiments.execution_provenance import strict_json
from experiments.observe_b206_consumer_rms import ROOT, atomic_json, audit, require_window


ATTEMPT = ROOT / "benchmarks/batch-206-paired-consumer-rms/4c75f9e1-fa2b-4829-ac18-d9a47af2ba02"


class CampaignReplay(unittest.TestCase):
    def test_complete_but_interfered(self):
        result = audit(ATTEMPT)
        self.assertEqual(result, strict_json((ATTEMPT/"summary.json").read_bytes()))
        self.assertEqual(result["independent_blocks"], 4)
        self.assertEqual(result["interfering_observations"], 4)
        self.assertFalse(result["eligible"])

    def test_other_execution_uuid(self):
        with TemporaryDirectory() as directory:
            attempt = Path(directory)/ATTEMPT.name
            shutil.copytree(ATTEMPT,attempt)
            path = attempt/"observer.json"
            observer = strict_json(path.read_bytes())
            observer["run_uuid"] = str(uuid.uuid4())
            atomic_json(path,observer)
            with self.assertRaisesRegex(ValueError, "unbound execution manifest"):
                audit(attempt)

    def test_changed_timed_packet(self):
        with TemporaryDirectory() as directory:
            attempt = Path(directory)/ATTEMPT.name
            shutil.copytree(ATTEMPT,attempt)
            path = attempt/"campaign.json"
            campaign = strict_json(path.read_bytes())
            campaign["blocks"][0][0]["samples"][1]["wall_ns"] += 1
            atomic_json(path,campaign)
            with self.assertRaisesRegex(ValueError, "mismatched completion hashes"):
                audit(attempt)

    def test_window_requires_full_acknowledgment(self):
        manifest = strict_json((ATTEMPT/"expected.json").read_bytes())
        reservation,host = manifest["reservation"],manifest["host"]
        begin = reservation["start_wall_ns"]
        require_window(reservation,host,begin,begin+1)
        for malformed in ({k:v for k,v in reservation.items() if k!="coordination_end_wall_ns"},
                          dict(reservation,end_wall_ns=reservation["end_wall_ns"]-1)):
            with self.assertRaisesRegex(ValueError, "missing acknowledged 300-second reservation"):
                require_window(malformed,host,begin,begin+1)


if __name__ == "__main__":
    unittest.main()
