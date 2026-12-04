import unittest

from experiments.replay_b282_fresh_scalar import same_summary


class TestScalarReplay(unittest.TestCase):
    def test_b282_hosted_roundoff_in_a_descriptive_diagnostic(self):
        recorded = {"max_clear_phase_to_inverse_error": 0.06919968661564131, "stage_count": 2}
        replayed = {"max_clear_phase_to_inverse_error": 0.06919968661571933, "stage_count": 2}
        self.assertTrue(same_summary(replayed, recorded))
        self.assertFalse(same_summary(dict(replayed, stage_count=3), recorded))
        self.assertFalse(same_summary(dict(replayed, stage_count=2.0), recorded))
        self.assertFalse(same_summary(dict(replayed, max_clear_phase_to_inverse_error=0.06919), recorded))

    def test_nonfinite_summaries_are_not_accepted(self):
        for value in (float("nan"), float("inf"), -float("inf")):
            self.assertFalse(same_summary({"error": value}, {"error": value}))
