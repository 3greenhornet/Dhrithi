"""End-to-end tests for breakpoint.py + unified pipeline.py conductor."""
import unittest

from dhriti.breakpoint import BreakpointGate, FrozenPrompt
from dhriti.pipeline import IncomingEvent, IntelligencePipeline


class TestBreakpointGate(unittest.TestCase):
    def test_sterile_cockpit_vetoes_and_flushes_on_seam(self):
        g = BreakpointGate()
        p = FrozenPrompt("p1", "e1", "lane-1", "drift_sprt", 3.1, "resting or drifting?", queued_at=100.0)
        self.assertTrue(g.queue(p, 100.0))
        # Active typing vetoes even on a seam
        self.assertIsNone(g.try_flush(120.0, seam="tab_switch", typing_active=True))
        # Non-seam stays queued
        self.assertIsNone(g.try_flush(130.0))
        # Natural seam flushes cleanly
        got = g.try_flush(140.0, seam="tab_close")
        self.assertIsNotNone(got)
        self.assertEqual(got.raw_score, 3.1)

    def test_token_bucket_and_ttl_expiry(self):
        g = BreakpointGate()
        g.queue(FrozenPrompt("p1", "e1", "l1", "drift_sprt", 3.0, "msg", queued_at=0.0), 0.0)
        # Expires silently after 10 min
        self.assertIsNone(g.try_flush(700.0, seam="tab_close"))
        # Second prompt flushes once, then bucket blocks immediate repeat
        g.queue(FrozenPrompt("p2", "e2", "l1", "drift_sprt", 3.0, "msg", queued_at=800.0), 800.0)
        self.assertIsNotNone(g.try_flush(810.0, seam="video_end"))
        g.queue(FrozenPrompt("p3", "e3", "l1", "drift_sprt", 3.0, "msg", queued_at=900.0), 900.0)
        self.assertIsNone(g.try_flush(910.0, seam="video_end"))


class TestIntelligencePipeline(unittest.TestCase):
    def test_end_to_end_forward_pass_and_frozen_feedback(self):
        pipe = IntelligencePipeline()
        # Drive a real spiral on one lane
        evs = [
            IncomingEvent("e1", 0, "random celebrity clip", tab_id="t1", vec=(1, 0, 0), dwell_s=80, provenance="offered", local_sim=0.2, goal_sim=0.1),
            IncomingEvent("e2", 82, "another meme video", tab_id="t1", vec=(0.9, 0.1, 0), dwell_s=55, provenance="autoplay", local_sim=0.15, goal_sim=0.1),
            IncomingEvent("e3", 138, "car crash compilation", tab_id="t1", vec=(0.8, 0.2, 0), dwell_s=35, provenance="autoplay", local_sim=0.1, goal_sim=0.05),
            IncomingEvent("e4", 174, "prank shorts", tab_id="t1", vec=(0.85, 0.15, 0), dwell_s=25, provenance="offered", local_sim=0.1, goal_sim=0.05, seam="video_end"),
        ]
        outs = [pipe.process(e) for e in evs]
        self.assertEqual(outs[-1].drift.state, "spiral")
        self.assertIsNotNone(outs[-1].delivered_prompt)
        pid = outs[-1].delivered_prompt.prompt_id
        frozen = outs[-1].delivered_prompt.raw_score

        # Feedback uses the exact frozen raw score stamped at decision time
        fb = pipe.record_user_feedback(pid, is_right=False, at=200.0, rejected_parent="e1", dismissed=True, resting=True)
        self.assertTrue(fb["ok"])
        self.assertEqual(fb["frozen_score"], frozen)
        # Prompt was queued at e3 (the exact event that crossed A) and flushed at e4's video_end seam
        self.assertEqual(outs[-1].delivered_prompt.event_id, "e3")
        self.assertIn(("e3", "e1"), pipe.rejected_pairs)

    def test_long_paste_cleaned_before_routing(self):
        pipe = IntelligencePipeline()
        pasted = "> " + " ".join(["hawkes seismology background rate"] * 12) + "\n\nHow do we wire this cleanly?"
        out = pipe.process(IncomingEvent("p1", 10, pasted, tab_id="t1", vec=(0, 1, 0), dwell_s=60))
        self.assertEqual(out.partition.mode, "long")
        self.assertIn("wire this cleanly", out.partition.live_ask.lower())
        self.assertNotIn("seismology", out.partition.live_ask.lower())


if __name__ == "__main__":
    unittest.main()
