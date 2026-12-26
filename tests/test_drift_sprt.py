"""Tests for dhriti/drift_sprt.py (SPRT + Creep + OS yield + Tube axis)."""
import unittest

from dhriti.drift_sprt import DriftState, StepEvent, reset_drift, update_drift


class TestDriftSPRT(unittest.TestCase):
    def test_minute_one_never_accuses_even_on_direct_leisure(self):
        s = DriftState()
        r = update_drift(s, StepEvent(dwell_s=20, local_sim=0.1, goal_sim=0.1, provenance="offered"))
        self.assertEqual(r.state, "unclear")
        self.assertEqual(r.mirror, "")

    def test_planned_break_clears_quietly(self):
        s = DriftState(timer_break=True)
        update_drift(s, StepEvent(dwell_s=45, local_sim=0.4, goal_sim=0.2, provenance="vidura"))
        r = update_drift(s, StepEvent(dwell_s=360, local_sim=0.8, goal_sim=0.2, same_domain=True, provenance="vidura"))
        self.assertEqual(r.state, "settled_rest")
        self.assertEqual(r.mirror, "")

    def test_autoplay_spiral_triggers_calm_mirror(self):
        s = DriftState()
        snaps = [
            update_drift(s, StepEvent(dwell_s=80, switch_gap_s=2, local_sim=0.2, goal_sim=0.1, provenance="offered")),
            update_drift(s, StepEvent(dwell_s=55, switch_gap_s=1, local_sim=0.15, goal_sim=0.1, provenance="autoplay")),
            update_drift(s, StepEvent(dwell_s=35, switch_gap_s=1, local_sim=0.1, goal_sim=0.05, provenance="autoplay")),
            update_drift(s, StepEvent(dwell_s=25, switch_gap_s=1, local_sim=0.1, goal_sim=0.05, provenance="offered")),
        ]
        self.assertEqual(snaps[-1].state, "spiral")
        self.assertIn("resting or drifting?", snaps[-1].mirror)
        self.assertLess(snaps[-1].useful_yield, 0.70)
        self.assertGreater(snaps[-1].dwell_accel, 0.0)

    def test_curious_detour_stays_exempt_along_tube_axis(self):
        s = DriftState()
        for d in (120, 140, 150, 180):
            r = update_drift(s, StepEvent(dwell_s=d, switch_gap_s=10, local_sim=0.72, goal_sim=0.2, provenance="search"))
        self.assertNotEqual(r.state, "spiral")

    def test_reset_after_user_choice(self):
        s = DriftState()
        update_drift(s, StepEvent(dwell_s=30, switch_gap_s=1, local_sim=0.1, goal_sim=0.1, provenance="autoplay"))
        reset_drift(s, timer_break=True)
        self.assertEqual(s.steps, [])
        self.assertLess(s.log_odds, 0.0)

    def test_transit_redirect_under_5s_is_ignored(self):
        s = DriftState()
        r = update_drift(s, StepEvent(dwell_s=2.0, local_sim=0.1, goal_sim=0.1, provenance="direct"))
        self.assertEqual(r.n_steps, 0)
        self.assertEqual(r.log_odds, 0.0)
        self.assertEqual(r.state, "unclear")


if __name__ == "__main__":
    unittest.main()
