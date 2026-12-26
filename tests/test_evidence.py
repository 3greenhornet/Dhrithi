"""Unit tests for dhriti.evidence (Observation != Interpretation, graduated policy, TrustLedger)."""
import pathlib
import tempfile
import unittest

from dhriti.evidence_layer import EvidenceRecord, INTERVENTION_LADDER, TrustLedger, graduated_policy
from dhriti.pipeline import IncomingEvent, IntelligencePipeline


class TestEvidenceLayer(unittest.TestCase):
    def test_graduated_policy_abstains_when_appropriate(self):
        self.assertEqual(graduated_policy(drift_state="spiral", provenance="autoplay", obs_confidence=0.9, typing_active=True), "abstain")
        self.assertEqual(graduated_policy(drift_state="spiral", provenance="autoplay", obs_confidence=0.2), "abstain")
        self.assertEqual(graduated_policy(drift_state="settled_rest", provenance="vidura", obs_confidence=0.9), "abstain")
        self.assertEqual(graduated_policy(drift_state="spiral", provenance="swipe_feed", obs_confidence=0.9, swipe_feed=True), "capture")
        self.assertEqual(graduated_policy(drift_state="unclear", provenance="direct", obs_confidence=0.9, stance="participant_study"), "observe")
        self.assertEqual(graduated_policy(drift_state="unclear", provenance="direct", obs_confidence=0.9, meta_streak=True), "question")
        self.assertEqual(graduated_policy(drift_state="spiral", provenance="autoplay", obs_confidence=0.9, mark_only=False), "warn")
        self.assertEqual(graduated_policy(drift_state="spiral", provenance="autoplay", obs_confidence=0.9, has_active_promise=True, mark_only=False), "block")

    def test_trust_ledger_precision(self):
        with tempfile.TemporaryDirectory() as td:
            tl = TrustLedger(pathlib.Path(td))
            self.assertIsNone(tl.summary()["precision"])
            tl.record("useful_reminder", record_id="e1")
            tl.record("correct_abstention", record_id="e2")
            tl.record("correct_abstention", record_id="e3")
            s = tl.record("unwanted_interruption", record_id="e4", note="was taking a break")
            self.assertEqual(s["total"], 4)
            self.assertAlmostEqual(s["precision"], 0.75)

    def test_pipeline_emits_separate_evidence_record(self):
        p = IntelligencePipeline()
        out = p.process(IncomingEvent(event_id="ev-1", at=100.0, text="teach me SQL joins step by step", domain="gemini", dwell_s=45.0))
        self.assertIsInstance(out.evidence, EvidenceRecord)
        self.assertIn(out.evidence.intervention, INTERVENTION_LADDER)
        self.assertEqual(out.evidence.observation, "teach me SQL joins step by step")
        self.assertEqual(out.evidence.interpretation["stance"], "participant_study")
        # Swipe feed emits capture evidence without polluting lanes
        out_sw = p.process(IncomingEvent(event_id="sw-1", at=120.0, text="funny cat #shorts", domain="youtube", dwell_s=12.0))
        self.assertEqual(out_sw.evidence.intervention, "capture")
        self.assertTrue(out_sw.evidence.interpretation["swipe_feed"])


if __name__ == "__main__":
    unittest.main()
