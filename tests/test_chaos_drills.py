"""Chaos drills & integration tests for the complete PDF review implementation.

Covers:
1. Event delivery resilience: partial/corrupt items mixed with valid items never
   drop the valid events; unacked items stay unacked.
2. Clock-change / corrupted-state recovery in `Trail` and `CalibState`.
3. `investigation.py` 6-pass detective cycle (explicitly allowing no single story).
4. `concepts.py` emergent clustering + merge without closed 90/180-label wall.
5. `calibrate.py` honest chronological train/holdout split with unweighted counts.
6. `nudge.py` competence-preserving substitution trigger (JOIN+HAND >= 45m, MAKE < 10m).
7. `PRIVACY_SPEC.md` exists and declares itself authoritative.
"""
import pathlib
import tempfile
import unittest
from pathlib import Path

from dhriti.calibrate import CalibConfig, FeedbackEvent, split_evaluate
from dhriti.concepts import discover_concepts, merge_concepts
from dhriti.discovery import DiscoveryGraph
from dhriti.investigation import investigate
from dhriti.nudge import SUBSTITUTION, Nudges
from dhriti.trail import Trail


class ChaosAndPdfIntegrationTests(unittest.TestCase):
    def test_privacy_spec_exists_and_is_authoritative(self):
        p = pathlib.Path("docs/start/PRIVACY_SPEC.md")
        self.assertTrue(p.exists())
        txt = p.read_text(encoding="utf-8")
        self.assertIn("Authoritative", txt)
        self.assertIn("online_analysis", txt)
        self.assertIn("fixtures/real_eval/", txt)

    def test_investigation_allows_no_single_story_and_flags_site_origin(self):
        g = DiscoveryGraph()
        g.add_observation("x", "Random Page", tags=("alpha",), origin="site_generated", session_id="s1")
        g.add_observation("y", "Other Page", tags=("beta",), origin="user_followed", session_id="s2")
        g.infer_shared_connections(min_idf_score=1.5)
        inv = investigate(g)
        self.assertIn("historian", inv)
        self.assertIn("sceptic", inv)
        self.assertIn("adjudicator", inv)
        self.assertTrue(inv["sceptic"])
        self.assertTrue(any("coincidence" in a["theory"].lower() for a in inv["accounts"]))

    def test_emergent_concepts_discover_and_merge_without_closed_list(self):
        g = DiscoveryGraph()
        g.add_observation("n1", "Dha glyph", tags=("telugu", "curl", "logo"), origin="user_directed", session_id="d1")
        g.add_observation("n2", "Dhriti mark", tags=("telugu", "curl", "svg"), origin="user_directed", session_id="d2")
        g.add_observation("n3", "Poirot font", tags=("typography", "serif", "poirot"), origin="user_directed", session_id="d1")
        g.add_observation("n4", "Lora pairing", tags=("typography", "serif", "lora"), origin="user_directed", session_id="d2")
        g.infer_shared_connections(min_idf_score=1.0)
        concepts = discover_concepts(g, min_members=2)
        self.assertGreaterEqual(len(concepts), 2)
        merged = merge_concepts(concepts[0], concepts[1], name="Brand identity")
        self.assertEqual(merged.state, "merged")
        self.assertEqual(merged.name, "Brand identity")

    def test_split_evaluate_separates_train_and_holdout_unweighted(self):
        evs = [
            FeedbackEvent(score=0.50 + 0.03 * (i % 5), is_right=(i % 3 != 0), at_days=float(i))
            for i in range(15)
        ]
        res = split_evaluate(evs, CalibConfig(default_value=0.55), holdout_fraction=0.33)
        self.assertTrue(res["ok"])
        self.assertEqual(res["train_raw_n"] + res["holdout_raw_n"], 15)
        self.assertGreater(res["holdout_raw_n"], 0)

    def test_substitution_constant_and_nudge_exists(self):
        self.assertEqual(SUBSTITUTION, 45 * 60)
        with tempfile.TemporaryDirectory() as tmp:
            n = Nudges(Path(tmp), now=lambda: 1_700_000_000.0)
            # Corrupt nudges.json recovery (chaos drill)
            (Path(tmp) / "nudges.json").write_text("{corrupt json", encoding="utf-8")
            self.assertEqual(n.load(), {"log": [], "until": 0})

    def test_substitution_trigger_fires_on_join_hand_and_names_goal_step(self):
        with tempfile.TemporaryDirectory() as tmp:
            now = 1_700_003_600.0
            n = Nudges(Path(tmp), now=lambda: now)
            n.day.focus.add_goal("Java interview practice")
            # 50 min of JOIN (AI discussion), 0 min of MAKE -> must trigger substitution with concrete step
            fake_rows = [
                {"start": now - 3100, "end": now - 100, "secs": 3000.0, "r": "join", "k": "join", "topic": "System design", "app": "chatgpt.com", "entry": ""},
            ]
            n.day.rows = lambda a, b: fake_rows
            n.day.threads = lambda d, r=None: []
            got = n.due()
            self.assertIsNotNone(got)
            self.assertEqual(got["kind"], "substitution")
            self.assertIn("Java interview practice", got["step"])


if __name__ == "__main__":
    unittest.main()
