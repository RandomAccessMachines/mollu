"""Exercise cooperative resource exclusion across actual command processes."""

import fcntl
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

from experiments.execution_provenance import validate_reservation


SCRIPT = Path(__file__).resolve().parents[1] / "tools/research_resources.py"


class ResearchResourcesTests(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.path = Path(self.scratch.name)
        self.command = [sys.executable, str(SCRIPT), "--state", str(self.path / "state")]

    def launch(self, *options):
        return [*self.command, "run", "--owner", "fixture", "--kind", "experiment", "--cpu", "1", "--ram-mib", "8", *options]

    def status(self):
        return json.loads(subprocess.check_output([*self.command, "status"], timeout=15))

    def test_exclusive_reservation_blocks_both_directions(self):
        for exclusive in (False, True):
            with self.subTest(existing_exclusive=exclusive):
                ready, done = self.path / "ready", self.path / "done"
                holder = [sys.executable, "-c", "import os,time,pathlib; "
                          "pathlib.Path('ready').write_text(os.environ['FHE_RESEARCH_LEASE_ID']); "
                          "exec(\"while not pathlib.Path('done').exists(): time.sleep(0.02)\")"]
                with subprocess.Popen(self.launch(*(["--exclusive"] if exclusive else []), "--", *holder),
                                      cwd=self.path, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as process:
                    try:
                        deadline = time.monotonic() + 15
                        while not ready.exists() and time.monotonic() < deadline and process.poll() is None:
                            time.sleep(0.02)
                        active = self.status()["active"]
                        self.assertEqual(len(active), 1)
                        self.assertEqual(active[0]["reservation_id"], ready.read_text())
                        self.assertEqual(active[0]["exclusive"], exclusive)
                        blocked = subprocess.run(self.launch(*([] if exclusive else ["--exclusive"]), "--", "true"),
                                                 capture_output=True, text=True, check=False, timeout=15)
                        self.assertEqual(blocked.returncode, 75)
                        self.assertIn("exclusive window", blocked.stderr)
                    finally:
                        done.touch()
                        process.wait(timeout=15)
                self.assertEqual(self.status()["active"], [])
                done.unlink()
                ready.unlink()

    def test_capacity_failure_and_child_exit(self):
        cap = self.status()["capacity"]
        excessive = subprocess.run(self.launch("--cpu", str(cap["cpu"] + 1), "--", "true"),
                                   capture_output=True, text=True, check=False, timeout=15)
        self.assertEqual(excessive.returncode, 2)
        self.assertIn("exceeds host capacity", excessive.stderr)
        child = subprocess.run(self.launch("--", sys.executable, "-c", "raise SystemExit(7)"),
                               capture_output=True, text=True, check=False, timeout=15)
        self.assertEqual(child.returncode, 7)
        self.assertEqual(self.status()["active"], [])

    def test_wait_limit_includes_ledger_contention(self):
        state = self.path / "state"
        state.mkdir()
        with (state / ".admission").open("ab") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            result = subprocess.run(self.launch("--wait-seconds", "0", "--", "true"),
                                    capture_output=True, text=True, check=False, timeout=15)
        self.assertEqual(result.returncode, 75)
        self.assertIn("admission ledger is active", result.stderr)

    def test_existing_observer_can_consume_a_coordinated_window(self):
        receipt = self.path / "reservation.json"
        acknowledged_end = time.time_ns() + 60_000_000_000
        response = subprocess.run(self.launch("--exclusive", "--observer-reservation", str(receipt), "--window-seconds", "10",
                                              "--coordination-evidence", "fixture acknowledgment",
                                              "--coordination-end-wall-ns", str(acknowledged_end), "--", sys.executable, "-c",
                                              "import os; print(os.environ['MOLLU_RESEARCH_RESERVATION'])"),
                                  capture_output=True, text=True, check=True, timeout=15)
        self.assertEqual(response.stdout.strip(), str(receipt.resolve()))
        record = json.loads(receipt.read_text())
        start = record["start_wall_ns"]
        self.assertEqual(record["coordination_end_wall_ns"], acknowledged_end)
        validate_reservation(record, {"name": self.status()["host"]}, start, start + 1)
        record["end_wall_ns"] = acknowledged_end + 1
        with self.assertRaisesRegex(ValueError, "exceeds the acknowledged hold"):
            validate_reservation(record, {"name": self.status()["host"]}, start, start + 1)
        self.assertEqual(self.status()["active"], [])

    def test_admission_cannot_renew_a_peer_hold(self):
        receipt = self.path / "reservation.json"
        for remaining in (None, -1, 2):
            with self.subTest(remaining=remaining):
                hold = [] if remaining is None else [
                    "--coordination-end-wall-ns", str(time.time_ns() + remaining * 1_000_000_000)]
                response = subprocess.run(self.launch(
                    "--exclusive", "--observer-reservation", str(receipt), "--window-seconds", "10",
                    "--coordination-evidence", "fixture acknowledgment", *hold,
                    "--", sys.executable, "-c", "print('started')"),
                    capture_output=True, text=True, check=False, timeout=15)
                self.assertEqual(response.returncode, 2)
                self.assertIn("acknowledged hold" if hold else "--coordination-end-wall-ns", response.stderr)
                self.assertEqual(response.stdout, "")
                self.assertFalse(receipt.exists())
                self.assertEqual(self.status()["active"], [])

    def test_running_command_failure_leaves_existing_observer_receipt_intact(self):
        receipt = self.path / "reservation.json"
        receipt.write_text("original")
        response = subprocess.run(self.launch("--exclusive", "--observer-reservation", str(receipt), "--window-seconds", "10",
                                              "--coordination-evidence", "fixture acknowledgment",
                                              "--coordination-end-wall-ns", str(time.time_ns() + 60_000_000_000), "--", "true"),
                                  capture_output=True, check=False, timeout=15)
        self.assertEqual(response.returncode, 2)
        self.assertIn(b"File exists", response.stderr)
        self.assertEqual(receipt.read_text(), "original")
        self.assertEqual(self.status()["active"], [])


if __name__ == "__main__":
    unittest.main()
