"""Learning is real capability-building; competency is earned by evidence.

Two defects held here, both named from outside and both true when this was
written: a goal attached to a thread made it "competency" before the classifier
was even asked (a day of searching about Java was reported as built skill), and
studying — reading, tutorials, follow-up questions — was counted as neither
learning nor skill but as passive watching, or inflated into competency. Now:

- learner is a first-class answer; a goal or a belief establishes relevance,
  never competency; competency needs an attempt or something made;
- the classifier's answers must be coherent pairs (competency with only reading
  is refused as a whole), and what the person taught and stands for is part of
  the question, so a new lesson or a new belief reconsiders old cached answers;
- Today says the three measures apart: learning, doing, and what the doing
  rested on; and a one-off lookup keeps its own name and its own correction.
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from test_plumbing import DhritiTestCase
from dhriti import focus as F, trail as T
from dhriti.my_day import MyDay

ROOT = Path(__file__).resolve().parents[1]


class DayCase(DhritiTestCase):
    def setUp(self):
        super().setUp()
        import datetime as dt
        self.t = dt.datetime.now().replace(hour=12, minute=0, second=0, microsecond=0).timestamp()
        T._live.clear()
        self.d = MyDay(self.home, now=lambda: self.t + 7200)

    def span(self, at, secs, topic="", site="", app="Brave", entry="", kind=""):
        self.d.screen.run("INSERT INTO span (id, start, end, app, site, topic, entry, kind) VALUES (?,?,?,?,?,?,?,?)", (f"s{at}", self.t + at, self.t + at + secs, app, site, topic, entry, kind))

    def entry(self, eid, at, parent="", surface="search", topic="SQL databases", kind="know", mark="off", goal="", **kw):
        e = {"id": eid, "at": self.t + at, "surface": surface, "place": "", "topic": topic, "step": "close", "mark": mark, "goal": goal, "points": [], "h": "",
             "parent": parent, "also": "", "link": "", "sure": "", "move": "deeper", "label": eid, "guess": "", "secs": 0, "flag": "", "said": "", "worth": "",
             "kind": kind, "ask": "", "title": "", "chat": "", **kw}
        self.d.trail._save(e, False)


class TestTheGoalIsNotASkill(DayCase):
    def test_a_goal_linked_day_of_studying_is_learning_not_competency(self):
        self.entry("s1", 0, kind="read", mark="on", goal="sql joins")
        self.entry("s2", 300, "s1", kind="read", mark="on", goal="sql joins")
        self.span(0, 600, entry="s1", kind="read", site="x.test")
        threads = {x["id"]: x for x in self.d.threads(self.d.today())}
        self.assertEqual(threads["s1"]["bucket"], "learner")
        self.assertEqual(threads["s1"]["ai_source"], "goal")      # the goal names the direction, never the skill

    def test_goal_linked_practice_is_competency(self):
        self.entry("p1", 0, kind="try", mark="on", goal="sql joins")
        self.span(0, 600, entry="p1", kind="try", site="x.test")
        threads = {x["id"]: x for x in self.d.threads(self.d.today())}
        self.assertEqual(threads["p1"]["bucket"], "competency")   # an attempt under a chosen goal is evidence

    def test_study_without_a_goal_is_still_learning(self):
        self.entry("q1", 0, kind="read", mark="off", label="sql joins lesson")
        self.span(0, 400, entry="q1", kind="read", site="x.test")
        threads = {x["id"]: x for x in self.d.threads(self.d.today())}
        self.assertEqual(threads["q1"]["bucket"], "learner")

    def test_open_ended_watching_stays_audience(self):
        self.entry("v1", 0, topic="Celebrity news", kind="know", mark="off")
        self.span(0, 400, entry="v1", kind="know", site="x.test")
        threads = {x["id"]: x for x in self.d.threads(self.d.today())}
        self.assertEqual(threads["v1"]["bucket"], "curiosity")

    def test_the_persons_own_word_stands_above_all(self):
        self.entry("h1", 0, kind="read!", mark="on", goal="sql joins")   # corrected: studied
        self.span(0, 400, entry="h1", kind="read", site="x.test")
        threads = {x["id"]: x for x in self.d.threads(self.d.today())}
        self.assertEqual(threads["h1"]["bucket"], "learner")
        self.assertTrue(threads["h1"]["fixed"])
        self.entry("h2", 600, kind="try!", mark="off")                   # corrected: practised
        self.span(600, 400, entry="h2", kind="try", site="x.test")
        threads = {x["id"]: x for x in self.d.threads(self.d.today())}
        self.assertEqual(threads["h2"]["bucket"], "competency")
        self.assertTrue(threads["h2"]["fixed"])


class TestTheThreeMeasures(DayCase):
    def test_learning_doing_and_evidence_are_kept_apart(self):
        self.entry("s1", 0, kind="read", mark="on", goal="sql")
        self.entry("p1", 600, kind="try", mark="on", goal="sql")
        self.span(0, 600, entry="s1", kind="read", site="x.test")
        self.span(600, 300, entry="p1", kind="try", site="x.test")
        v = self.d.view()
        self.assertEqual(v["measures"]["learning"], 600)
        self.assertEqual(v["measures"]["doing"], 300)
        self.assertEqual(len(v["measures"]["evidence"]), 1)      # what the practice rested on, by name


class TestTheClassifierHoldsTheLine(unittest.TestCase):
    def _ask(self, home, answer):
        from dhriti.classifier import ActivityClassifier
        (home / "tester.json").write_text(
            '{"master": "on", "features": {"online_analysis": "on"}}', encoding="utf-8")
        with mock.patch("dhriti.classifier.call_multi_json",
                        mock.Mock(return_value=(answer, "groq:test", 100, 5, False))):
            return ActivityClassifier(home).classify_thread(
                entry_ids=["x"], title="sql", path=["SQL"], secs=300, goals=[], allow_online=True)

    def test_competency_with_only_reading_is_refused_whole(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = self._ask(Path(tmp), {"bucket": "competency", "kind": "read", "topic": "SQL",
                                        "goal_match": True, "confidence": 0.9, "reason": "studied hard"})
            self.assertIsNone(out)          # studying is learner; the pair is refused, not half-corrected

    def test_learner_is_a_first_class_answer(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = self._ask(Path(tmp), {"bucket": "learner", "kind": "read", "topic": "SQL joins",
                                        "goal_match": True, "confidence": 0.8, "reason": "studying joins"})
            self.assertEqual(out["bucket"], "learner")

    def test_a_string_goal_match_is_parsed_never_bool_trusted(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = self._ask(Path(tmp), {"bucket": "curiosity", "kind": "know", "topic": "random",
                                        "goal_match": "false", "confidence": 0.7, "reason": "random lookup"})
            self.assertIs(out["goal_match"], False)   # bool("false") is True in Python; here it is not

    def test_what_the_person_taught_and_stands_for_is_part_of_the_question(self):
        from dhriti.classifier import ActivityClassifier
        with tempfile.TemporaryDirectory() as tmp:
            clf = ActivityClassifier(Path(tmp))
            base = dict(entry_ids=["x"], title="t", path=["p"], snippets=["s"], goals=["g"])
            k1 = clf._cache_key(**base, beliefs=["b1"], few_shot=[])
            k2 = clf._cache_key(**base, beliefs=["b1"], few_shot=[{"label": "sql practice", "user_kind": "try"}])
            k3 = clf._cache_key(**base, beliefs=["b2"], few_shot=[])
            self.assertNotEqual(k1, k2)     # a new lesson reconsiders the old cached answer
            self.assertNotEqual(k1, k3)     # so does a new conviction


class TestThePageSaysIt(unittest.TestCase):
    def setUp(self):
        self.js = (ROOT / "dashboard" / "day.js").read_text(encoding="utf-8")

    def test_three_corrections_one_per_honest_answer(self):
        for label in ("Practised (Performer)", "Studied (Learning)", "Curiosity (Audience)"):
            self.assertIn(label, self.js, label)
        self.assertNotIn("Built skill", self.js)     # the old two-way lie is gone

    def test_learning_has_its_own_place_on_the_day(self):
        self.assertIn('"Learning"', self.js)
        self.assertIn('bucketOf(t) === "learner"', self.js)

    def test_a_one_off_lookup_keeps_its_own_name_and_correction(self):
        self.assertIn("Looked up once", self.js)
        self.assertIn("small.slice(0, 20)", self.js)   # each one shown, not one vanished sentence


if __name__ == "__main__":
    unittest.main()
