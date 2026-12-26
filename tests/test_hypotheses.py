"""The hypothesis engine: rival explanations of an ambiguous situation,
never one story (adapted from ICE case_engine/induction.py).

The case from the operator's philosophy: activity moves away from an
open goal. A detector says "distracted"; the engine keeps six live
explanations, each structured, each falsifiable, the contrarian always
among them, and confidence earned only through predictions coming true.
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dhriti.hypotheses import Hypotheses, _CONTRARIAN


class TestHypothesisEngine(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.h = Hypotheses(Path(self.dir.name))

    def tearDown(self):
        self.dir.cleanup()

    def test_every_situation_holds_the_six_rival_stories(self):
        sit = self.h.observe("sql for the interview", "watched a comedy clip (youtube)")
        keys = {c["key"] for c in sit["candidates"]}
        self.assertEqual(keys, {"task_continuity", "related_exploration",
                                "intentional_leisure", "recommendation_driven",
                                "context_interruption", "observation_error"})
        for c in sit["candidates"]:
            # every story is fully structured, not a sentence
            for field in ("statement", "mechanism", "predictions",
                          "discriminating_test", "falsification", "assumptions",
                          "descriptors", "score_factors", "confidence"):
                self.assertIn(field, c, field)

    def test_the_contrarian_is_never_crowded_out(self):
        """The MAP-Elites archive keeps one candidate per (relation x
        mechanism) cell, so 'Dhriti may be misreading this' survives
        whatever else the evidence says."""
        sit = self.h.observe("sql for the interview",
                             "watched a relaxation massage video, autoplay chain, unrelated")
        self.assertIn(_CONTRARIAN, {c["key"] for c in sit["candidates"]})
        page = self.h.page()
        self.assertIsNotNone(page["situations"][0]["contrarian"])

    def test_one_story_gets_support_and_the_others_do_not(self):
        sit = self.h.observe("sql for the interview",
                             "watched a video from the home feed, recommended, autoplay")
        by_key = {c["key"]: c for c in sit["candidates"]}
        self.assertTrue(by_key["recommendation_driven"]["supporting"])
        self.assertFalse(by_key["task_continuity"]["supporting"])

    def test_confidence_is_born_low_and_grows_only_through_predictions(self):
        sit = self.h.observe("sql for the interview", "watched a comedy clip (youtube)",
                             witness="w1")
        born = {c["key"]: c["confidence"] for c in sit["candidates"]}
        self.assertTrue(all(v <= 0.3 for v in born.values()))
        # the same witness saying the same words again changes nothing
        sit1 = self.h.observe("sql for the interview", "watched a comedy clip (youtube)",
                              witness="w1")
        self.assertEqual(len(sit1["observations"]), 1)
        # Loose 2-word overlap does NOT falsely confirm a prediction
        self.h.observe("sql for the interview",
                       "saved something before",
                       witness="weak-overlap")
        # Genuine typed behavioral evidence confirms the prediction and raises confidence
        sit3 = self.h.observe("sql for the interview",
                              "watched a chosen item from their own collection (vidura)",
                              witness="operator",
                              meta={"provenance": "vidura", "in_vidura": True, "dwell_s": 180})
        leisure = next(c for c in sit3["candidates"] if c["key"] == "intentional_leisure")
        confirmed = [p for p in leisure["predictions"] if p["status"] == "confirmed"]
        self.assertTrue(confirmed)
        self.assertGreater(leisure["confidence"], born["intentional_leisure"])

    def test_date_scoping_isolates_yesterday_from_today(self):
        self.h.observe("sql for the interview", "watched a comedy clip (youtube)", day="2026-12-26")
        today_sit = self.h.observe("sql for the interview", "sql joins practice", day="2026-12-27")
        self.assertEqual(len(today_sit["observations"]), 1)
        self.assertEqual(today_sit["day"], "2026-12-27")
        # API page() exposes full predictions, assumptions, discriminating_test, falsification
        p = self.h.page()
        s = next(x for x in p["situations"] if x["day"] == "2026-12-27")
        self.assertIn("predictions", s["leading"])
        self.assertIn("assumptions", s["leading"])
        self.assertIn("discriminating_test", s["leading"])
        self.assertIn("falsification", s["leading"])

    def test_falsification_floors_a_story_and_marks_it(self):
        self.h.observe("sql for the interview", "watched a comedy clip (youtube)")
        sit = self.h.observe(
            "sql for the interview",
            "the person searched for each later subject themselves, searched",
            witness="operator")
        rec = next(c for c in sit["candidates"] if c["key"] == "recommendation_driven")
        # hmm — the falsification of recommendation_driven is about
        # searching; the observation names exactly that
        self.assertTrue(rec["falsified"])
        self.assertLessEqual(rec["confidence"], 0.15)

    def test_scores_are_recorded_never_silent(self):
        sit = self.h.observe("sql for the interview", "watched a comedy clip (youtube)")
        for c in sit["candidates"]:
            self.assertIn("coverage", c["score_factors"])
            self.assertIn("support_count", c["score_factors"])

    def test_the_page_shows_the_leading_story_and_its_rivals(self):
        self.h.observe("sql for the interview", "watched a comedy clip (youtube)")
        page = self.h.page("sql for the interview")
        sit = page["situations"][0]
        self.assertEqual(sit["observations"], 1)
        self.assertIsNotNone(sit["leading"])
        self.assertGreaterEqual(len(sit["candidates"]), 5)   # live rivals, not one

    def test_two_goals_hold_two_situations(self):
        self.h.observe("sql for the interview", "watched a comedy clip (youtube)")
        self.h.observe("aptitude speed math", "switched to a message quickly")
        page = self.h.page()
        goals = {s["goal"] for s in page["situations"]}
        self.assertEqual(len(goals), 2)

    def test_word_boundaries_prevent_substring_support_and_single_word_confirm(self):
        # "interest" must not match "rest", and a 1-word overlap must not confirm a prediction
        self.h.observe("learn python", "reading an interesting shortcut", witness="w1")
        p = self.h.page("learn python")["situations"][0]
        by_key = {c["key"]: c for c in p["candidates"]}
        self.assertEqual(by_key["intentional_leisure"]["supporting"], [])
        self.assertEqual(by_key["observation_error"]["supporting"], [])
        self.assertEqual(by_key["intentional_leisure"]["confidence"], 0.3)

    def test_negation_flips_support_to_conflict_and_provenance_weights_stronger(self):
        sit = self.h.observe(
            "sql prep",
            "this is not a deliberate break",
            witness="w1",
            meta={"from_offered": True},
        )
        by_key = {c["key"]: c for c in sit["candidates"]}
        self.assertEqual(by_key["intentional_leisure"]["supporting"], [])
        self.assertEqual(len(by_key["intentional_leisure"]["contradicting"]), 1)
        self.assertEqual(by_key["intentional_leisure"]["strong_conflict"], 1)
        self.assertEqual(by_key["recommendation_driven"]["strong_support"], 1)
        self.assertGreater(by_key["recommendation_driven"]["score"], by_key["intentional_leisure"]["score"])


if __name__ == "__main__":
    unittest.main()
