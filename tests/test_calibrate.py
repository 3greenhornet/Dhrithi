"""Tests for dhriti/calibrate.py (Learn-then-Test + deadband + hysteresis + cross-inhibition)."""
import unittest

from dhriti.calibrate import (
    CalibConfig,
    KnobState,
    cross_inhibit,
    evaluate_knob,
    record_feedback,
    wilson_upper,
)


class TestCalibrate(unittest.TestCase):
    def test_wilson_upper_sanity(self):
        self.assertGreater(wilson_upper(0, 2), wilson_upper(0, 20))
        self.assertLessEqual(wilson_upper(2, 20), 0.25)

    def test_holds_default_on_sparse_clicks(self):
        st = KnobState(CalibConfig())
        for _ in range(3):
            record_feedback(st, 0.60, False, at_days=10.0)
        res = evaluate_knob(st, now_days=10.0)
        self.assertFalse(res.moved)
        self.assertEqual(res.value, 0.58)

    def test_tightens_after_hysteresis_one_step_only(self):
        st = KnobState(CalibConfig())
        for _ in range(8):
            record_feedback(st, 0.59, False, at_days=10.0)
        for _ in range(4):
            record_feedback(st, 0.65, True, at_days=10.0)
        r1 = evaluate_knob(st, now_days=10.0)
        self.assertFalse(r1.moved)  # waiting for 2nd confirming evaluation
        r2 = evaluate_knob(st, now_days=10.0)
        self.assertTrue(r2.moved)
        self.assertEqual(r2.direction, 1)
        self.assertEqual(r2.value, 0.61)  # exactly 1 grid step from 0.58

    def test_loosening_requires_more_confirmations_than_tightening(self):
        cfg = CalibConfig(tighten_streak=2, loosen_streak=4)
        st = KnobState(cfg)
        for _ in range(8):
            record_feedback(st, 0.52, True, at_days=10.0)
        # First 3 evaluations must still hold (loosen_streak = 4)
        for _ in range(3):
            r = evaluate_knob(st, now_days=10.0)
            self.assertFalse(r.moved)
        r4 = evaluate_knob(st, now_days=10.0)
        self.assertTrue(r4.moved)
        self.assertEqual(r4.direction, -1)
        self.assertEqual(r4.value, 0.55)

    def test_cross_inhibition_adds_light_weight_false_event(self):
        st = KnobState(CalibConfig())
        cross_inhibit(st, 0.60, at_days=5.0)
        self.assertEqual(len(st.events), 1)
        self.assertFalse(st.events[0].is_right)
        self.assertAlmostEqual(st.events[0].weight, 0.25)


if __name__ == "__main__":
    unittest.main()
