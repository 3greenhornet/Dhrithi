"""One switch for every cloud analysis of recorded activity.

The env file with keys was never permission: before this, Today's classification,
the day's project stories and the butler's check-ins went to a cloud model whenever
an env file existed, with no switch anywhere. These hold the whole agreement:

- the switch exists, is named honestly, and is OFF unless the operator turns it on;
- with it off, no part asks any provider — the classifier returns nothing, the
  stories answer from the day's cache at most, and the butler speaks local words;
- the pages say the same thing the code does.
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

ROOT = Path(__file__).resolve().parents[1]


def read(*parts):
    return (ROOT.joinpath(*parts)).read_text(encoding="utf-8", errors="replace")


class TheSwitchItself(unittest.TestCase):
    def test_the_feature_exists_off_by_default(self):
        from dhriti import tester
        feat = next((f for f in tester.FEATURES if f["id"] == "online_analysis"), None)
        self.assertIsNotNone(feat)
        self.assertEqual(feat["default"], "off")
        self.assertIn("off", feat["levels"])
        self.assertIn("on", feat["levels"])

    def test_a_pause_does_not_switch_cloud_analysis_on(self):
        from dhriti import tester
        self.assertNotIn("online_analysis", tester.THROUGH_PAUSE)

    def test_helper_reads_the_operators_own_choice(self):
        from dhriti import tester
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            self.assertFalse(tester.online_ok(home))          # nothing set: off
            home.mkdir(parents=True, exist_ok=True)
            (home / "tester.json").write_text(
                '{"master": "on", "features": {"online_analysis": "on"}}', encoding="utf-8")
            self.assertTrue(tester.online_ok(home))
            (home / "tester.json").write_text(
                '{"master": "on", "features": {"online_analysis": "off"}}', encoding="utf-8")
            self.assertFalse(tester.online_ok(home))
            # A previously enabled switch must not keep sending activity while paused.
            (home / "tester.json").write_text(
                '{"master": "paused", "features": {"online_analysis": "on"}}', encoding="utf-8")
            self.assertFalse(tester.online_ok(home))

    def test_every_llm_call_site_of_the_operators_activity_is_gated(self):
        bridge = read("dhriti", "bridge.py")
        gated_calls = (bridge.count("allow_llm=online_ok(home)") +
                       bridge.count("allow_llm=bool(env_file) and online_ok(home)"))
        self.assertGreaterEqual(gated_calls, 4, "every activity-analysis LLM call must require the user's online-analysis switch")
        self.assertNotIn("allow_llm=True", bridge)     # no call site may bypass the switch


class TheClassifierAsksFirst(unittest.TestCase):
    def test_switch_off_sends_nothing_even_when_allowed_online(self):
        from dhriti.classifier import ActivityClassifier
        with tempfile.TemporaryDirectory() as tmp:
            clf = ActivityClassifier(Path(tmp))
            boom = mock.Mock(side_effect=AssertionError("a provider was asked"))
            with mock.patch("dhriti.classifier.call_multi_json", boom):
                out = clf.classify_thread(
                    entry_ids=["x"], title="sql joins practice", path=["SQL"],
                    secs=600, goals=["learn SQL"], allow_online=True)
            self.assertIsNone(out)      # the caller has a local fallback for exactly this

    def test_switch_on_asks_and_the_answer_is_taken(self):
        from dhriti.classifier import ActivityClassifier
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "tester.json").write_text(
                '{"master": "on", "features": {"online_analysis": "on"}}', encoding="utf-8")
            clf = ActivityClassifier(home)
            canned = ({"bucket": "competency", "kind": "try", "topic": "SQL joins",
                       "goal_match": False, "confidence": 0.9, "reason": "practiced joins"},
                      "groq:test", 100, 5, False)
            with mock.patch("dhriti.classifier.call_multi_json",
                            mock.Mock(return_value=canned)) as asked:
                out = clf.classify_thread(
                    entry_ids=["x"], title="sql joins", path=["SQL"], secs=300,
                    goals=[], allow_online=True)
            self.assertTrue(asked.called)
            self.assertEqual(out["bucket"], "competency")
            self.assertEqual(out["source"], "groq:test")


class TheStoriesAskFirst(unittest.TestCase):
    def _home_with_a_day(self, tmp: str) -> Path:
        import datetime as _dt
        import sqlite3
        home = Path(tmp)
        day = _dt.date(2026, 12, 27)
        d0 = _dt.datetime(day.year, day.month, day.day, 9, 0).timestamp()
        c = sqlite3.connect(home / "record.sqlite3")
        c.execute("CREATE TABLE item (id TEXT, at REAL, surface TEXT, place TEXT, text TEXT, title TEXT, url TEXT, private INTEGER, hidden INTEGER)")
        for n in range(3):
            c.execute("INSERT INTO item VALUES (?,?,?,?,?,?,?,?,?)",
                      (f"i{n}", d0 + n * 60, "chat", "ChatGPT",
                       f"how do i write sql join {n}", "", "", 0, 0))
        c.commit(); c.close()
        c = sqlite3.connect(home / "screen.sqlite3")
        c.execute("CREATE TABLE span (app TEXT, site TEXT, topic TEXT, start REAL, end REAL, entry TEXT)")
        c.execute("INSERT INTO span VALUES ('ChatGPT', 'chatgpt.com', 'sql', ?, ?, 'i0')", (d0, d0 + 600))
        c.commit(); c.close()
        return home

    def test_switch_off_answers_from_the_cache_at_most(self):
        from dhriti.projects import ProjectStories
        with tempfile.TemporaryDirectory() as tmp:
            home = self._home_with_a_day(tmp)
            boom = mock.Mock(side_effect=AssertionError("a provider was asked"))
            with mock.patch("dhriti.projects.call_multi_json", boom):
                out = ProjectStories(home).analyze_day("2026-12-27", allow_online=True)
            self.assertTrue(out["ok"])
            self.assertEqual(out["stories"], [])
            self.assertEqual(out["source"], "miss")

    def test_switch_on_asks_and_takes_the_answer(self):
        from dhriti.projects import ProjectStories
        with tempfile.TemporaryDirectory() as tmp:
            home = self._home_with_a_day(tmp)
            (home / "tester.json").write_text(
                '{"master": "on", "features": {"online_analysis": "on"}}', encoding="utf-8")
            canned = ({"stories": [{"project": "SQL study", "summary": "practised joins",
                                    "role_note": "hands-on",
                                    "chapters": [{"title": "joins", "event_ids": ["e1"], "why": "same subject"}],
                                    "linked_apps": []}],
                       "ruled_out": []}, "groq:test", 100, 5, False)
            with mock.patch("dhriti.projects.call_multi_json",
                            mock.Mock(return_value=canned)) as asked:
                out = ProjectStories(home).analyze_day("2026-12-27", allow_online=True)
            self.assertTrue(asked.called)
            self.assertTrue(out["ok"])
            self.assertEqual(len(out["stories"]), 1)
            self.assertEqual(out["source"], "groq:test")


class ThePagesTellTheSameTruth(unittest.TestCase):
    def test_both_footers_name_the_switch(self):
        for page in ("day.html", "time.html"):
            html = read("dashboard", page)
            self.assertIn("Cloud analysis of what was recorded", html, page)
            self.assertIn("Settings", html, page)

    def test_today_names_the_local_way_when_the_switch_is_off(self):
        js = read("dashboard", "day.js")
        self.assertIn('ps.source === "miss"', js)
        self.assertIn("Cloud analysis of what was recorded", js)


if __name__ == "__main__":
    unittest.main()
