"""The detective may claim only what the evidence backs.

Two findings from the outside review held here, both true when this was written:
the IDE window-title parser existed but was never wired into the story evidence
(the collector read only site names and a hard-coded path hint), and the model's
answer was shown as received — event ids and app names it invented were never
checked against the day's actual records. These hold the repaired behaviour:
workspaces come from evidence, a story keeps only chapters with real event ids,
and an unbacked story is not told."""
import datetime as _dt
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dhriti.projects import ProjectStories, extract_project_from_title


def _day_db(home: Path, day="2026-12-27"):
    d = _dt.datetime.strptime(day, "%Y-%m-%d")
    d0 = _dt.datetime(d.year, d.month, d.day, 9, 0).timestamp()
    c = sqlite3.connect(home / "record.sqlite3")
    c.execute("CREATE TABLE item (id TEXT, at REAL, surface TEXT, place TEXT, text TEXT, title TEXT, url TEXT, private INTEGER, hidden INTEGER)")
    for n in range(3):
        c.execute("INSERT INTO item VALUES (?,?,?,?,?,?,?,?,?)",
                  (f"i{n}", d0 + n * 60, "chat", "ChatGPT",
                   f"why does my sql join duplicate rows {n}", "", "", 0, 0))
    c.commit(); c.close()
    return d0


class TheTitleParser(unittest.TestCase):
    def test_the_standard_formats(self):
        got = extract_project_from_title("app.py - my-project - Visual Studio Code")
        self.assertEqual(got["project"], "my-project")
        self.assertEqual(got["file"], "app.py")
        got = extract_project_from_title("dhriti-repo - Antigravity IDE - DHRITI_FULL_AUDIT.md")
        self.assertEqual(got["project"], "dhriti-repo")
        self.assertEqual(got["file"], "DHRITI_FULL_AUDIT.md")
        got = extract_project_from_title("my-project \u2013 main.py (PyCharm)")
        self.assertEqual(got["project"], "my-project")

    def test_an_ide_name_alone_names_no_project(self):
        self.assertEqual(extract_project_from_title("Antigravity IDE")["project"], "")


class TheEvidenceIsWired(unittest.TestCase):
    def test_the_parser_finally_feeds_the_collector(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            d0 = _day_db(home)
            c = sqlite3.connect(home / "screen.sqlite3")
            c.execute("CREATE TABLE span (app TEXT, site TEXT, topic TEXT, start REAL, end REAL, entry TEXT)")
            c.execute("INSERT INTO span VALUES ('Visual Studio Code', '', 'app.py - my-project - Visual Studio Code', ?, ?, '')", (d0, d0 + 1800))
            c.execute("INSERT INTO span VALUES ('ChatGPT', 'chatgpt.com', 'sql joins', ?, ?, 'i0')", (d0 + 2000, d0 + 2600))
            c.commit(); c.close()
            ev = ProjectStories(home).gather_day_evidence("2026-12-27")
            # the workspace comes from the window title the screen already saw,
            # not from a hard-coded path hint (home.parent has no dhriti-repo here)
            self.assertIn("my-project", ev["detected_projects"])
            self.assertEqual(ev["ide_sessions"][0]["app_project"], "my-project")
            self.assertEqual(ev["ide_sessions"][0]["mins"], 30)

    def test_a_busy_day_keeps_the_events_that_name_the_work(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            d0 = _day_db(home)
            c = sqlite3.connect(home / "screen.sqlite3")
            c.execute("CREATE TABLE span (app TEXT, site TEXT, topic TEXT, start REAL, end REAL, entry TEXT)")
            c.execute("INSERT INTO span VALUES ('Visual Studio Code', '', 'app.py - my-project - Visual Studio Code', ?, ?, '')", (d0, d0 + 1800))
            c.commit(); c.close()
            c = sqlite3.connect(home / "record.sqlite3")
            for n in range(3, 60):        # the morning fills the old earliest-40 cap
                c.execute("INSERT INTO item VALUES (?,?,?,?,?,?,?,?,?)",
                          (f"i{n}", d0 + n, "search", "Google", f"unrelated morning search {n}", "", "", 0, 0))
            c.execute("INSERT INTO item VALUES (?,?,?,?,?,?,?,?,?)",
                      ("late", d0 + 3600, "chat", "ChatGPT", "my-project why is this loop slow", "", "", 0, 0))
            c.commit(); c.close()
            ev = ProjectStories(home).gather_day_evidence("2026-12-27")
            texts = " ".join(e["text"] for e in ev["events"])
            self.assertIn("my-project", texts)      # the evening event that names the work survives
            self.assertLessEqual(len(ev["events"]), 40)


class TheAnswerIsChecked(unittest.TestCase):
    def _home(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name)
        d0 = _day_db(home)
        c = sqlite3.connect(home / "screen.sqlite3")
        c.execute("CREATE TABLE span (app TEXT, site TEXT, topic TEXT, start REAL, end REAL, entry TEXT)")
        c.execute("INSERT INTO span VALUES ('ChatGPT', 'chatgpt.com', 'sql', ?, ?, 'i0')", (d0, d0 + 300))
        c.commit(); c.close()
        (home / "tester.json").write_text(
            '{"master": "on", "features": {"online_analysis": "on"}}', encoding="utf-8")
        return home

    def _ask(self, home, answer):
        with mock.patch("dhriti.projects.call_multi_json",
                        mock.Mock(return_value=(answer, "groq:test", 100, 5, False))):
            return ProjectStories(home).analyze_day("2026-12-27", allow_online=True)

    def test_invented_event_ids_are_dropped_and_real_ones_kept(self):
        home = self._home()
        out = self._ask(home, {"stories": [{
            "project": "SQL study", "summary": "practised joins", "role_note": "hands-on",
            "chapters": [
                {"title": "joins", "event_ids": ["e1", "e99", "madeup"], "why": "same subject"},
                {"title": "ghost", "event_ids": ["e999"], "why": "nothing real"},
            ],
            "linked_apps": [{"app": "ChatGPT", "confidence": "strong", "why": "asked there"},
                             {"app": "TotallyInvented IDE", "confidence": "fact", "why": "nope"}],
        }], "ruled_out": [{"event_id": "e2", "label": "unrelated", "why": "different subject"},
                           {"event_id": "e77", "label": "ghost", "why": "does not exist"}]})
        self.assertEqual(len(out["stories"]), 1)
        ch = out["stories"][0]["chapters"]
        self.assertEqual(len(ch), 1)                          # the ghost chapter is gone
        self.assertEqual(ch[0]["event_ids"], ["e1"])          # invented ids are gone
        apps = [a["app"] for a in out["stories"][0]["linked_apps"]]
        self.assertEqual(apps, ["ChatGPT"])                  # the invented IDE is gone
        self.assertEqual(out["ruled_out"][0]["event_id"], "e2")
        self.assertEqual(len(out["ruled_out"]), 1)

    def test_a_story_with_no_real_evidence_is_not_told(self):
        home = self._home()
        out = self._ask(home, {"stories": [{
            "project": "Big plan", "summary": "sounds lovely",
            "chapters": [{"title": "x", "event_ids": ["e500"], "why": "invented"}],
        }], "ruled_out": []})
        self.assertEqual(out["stories"], [])
        self.assertEqual(out["unbacked_dropped"], 1)

    def test_the_prompt_no_longer_rehearses_one_project(self):
        home = self._home()
        sent = {}
        def grab(**kw):
            sent["prompt"] = kw.get("prompt", "")
            return ({"stories": [], "ruled_out": []}, "groq:test", 100, 5, False)
        with mock.patch("dhriti.projects.call_multi_json", mock.Mock(side_effect=lambda **kw: grab(**kw))):
            ProjectStories(home).analyze_day("2026-12-27", allow_online=True)
        p = sent["prompt"]
        self.assertNotIn("Telugu", p)          # the detective works for any project, not one rehearsed example
        self.assertIn("ide_sessions", p)        # and it is told where the workspace evidence stands
        self.assertIn("MUST come from the DAY EVIDENCE", p)


class TheResolversWordReachesTheStories(unittest.TestCase):
    """One continuity model: the stories read what the resolver (pieces.py) already
    decided the day's items belong to, instead of deciding the same question again
    with a second opinion."""

    def test_undertakings_are_part_of_the_evidence_and_the_prompt(self):
        import datetime as _dt
        d0 = _dt.datetime(2026, 12, 27, 9, 0).timestamp()
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            c = sqlite3.connect(home / "observer.sqlite3")
            c.execute("CREATE TABLE step (id TEXT, at REAL, last REAL, private INTEGER, kind TEXT, surface TEXT, text TEXT)")
            c.execute("CREATE TABLE piece (id TEXT, name TEXT, what TEXT, private INTEGER, at REAL, by TEXT)")
            c.execute("CREATE TABLE placed (step TEXT, piece TEXT, label TEXT, by TEXT, at REAL)")
            c.execute("INSERT INTO piece VALUES ('p1', 'Keeping bees', 'Getting a hive through winter', 0, ?, 'groq')", (d0,))
            for n in range(2):
                c.execute("INSERT INTO step VALUES (?,?,?,?,?,?,?)", (f"s{n}", d0 + n * 60, d0 + n * 60 + 30, 0, "search", "x.example", "bee hive winter care"))
                c.execute("INSERT INTO placed VALUES (?,?,?,?,?)", (f"s{n}", "p1", "hive", "groq", d0))
            c.execute("INSERT INTO step VALUES ('priv', ?, ?, 1, 'search', 'x.example', 'private thing')", (d0, d0 + 30))
            c.execute("INSERT INTO placed VALUES ('priv', 'p1', 'x', 'groq', ?)", (d0,))
            c.commit(); c.close()
            c = sqlite3.connect(home / "record.sqlite3")
            c.execute("CREATE TABLE item (id TEXT, at REAL, surface TEXT, place TEXT, text TEXT, title TEXT, url TEXT, private INTEGER, hidden INTEGER)")
            c.execute("INSERT INTO item VALUES (?,?,?,?,?,?,?,?,?)", ("i0", d0, "search", "Google", "bee hive winter care", "", "", 0, 0))
            c.commit(); c.close()
            (home / "tester.json").write_text(
                '{"master": "on", "features": {"online_analysis": "on"}}', encoding="utf-8")
            sent = {}
            def grab(**kw):
                sent["prompt"] = kw.get("prompt", "")
                return ({"stories": [], "ruled_out": []}, "groq:test", 100, 5, False)
            with mock.patch("dhriti.projects.call_multi_json", mock.Mock(side_effect=lambda **kw: grab(**kw))):
                from dhriti.projects import ProjectStories
                ev = ProjectStories(home).gather_day_evidence("2026-12-27")
                self.assertEqual(ev["undertakings"], [{"name": "Keeping bees", "what": "Getting a hive through winter", "items": 2}])  # the private step is not counted
                ProjectStories(home).analyze_day("2026-12-27", allow_online=True)
            self.assertIn("Keeping bees", sent["prompt"])      # the resolver's word is in the question
            self.assertIn("never invent a second opinion", sent["prompt"])


class TheOrderOfAsking(unittest.TestCase):
    """Rule 1 of the reasoning controller: what the resolver already decided stands.
    The events it placed ride under their undertaking's name, the model is asked
    only for what it left waiting, and a placed event can never be ruled out."""

    def _home(self, extra_waiting=("why is the sky blue",)):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name)
        d0 = _dt.datetime(2026, 12, 27, 9, 0).timestamp()
        c = sqlite3.connect(home / "observer.sqlite3")
        c.execute("CREATE TABLE step (id TEXT, at REAL, last REAL, private INTEGER, kind TEXT, surface TEXT, text TEXT)")
        c.execute("CREATE TABLE piece (id TEXT, name TEXT, what TEXT, private INTEGER, at REAL, by TEXT)")
        c.execute("CREATE TABLE placed (step TEXT, piece TEXT, label TEXT, by TEXT, at REAL)")
        c.execute("INSERT INTO piece VALUES ('p1', 'Keeping bees', 'Getting a hive through winter', 0, ?, 'groq')", (d0,))
        c.commit(); c.close()
        c = sqlite3.connect(home / "record.sqlite3")
        c.execute("CREATE TABLE item (id TEXT, at REAL, surface TEXT, place TEXT, text TEXT, title TEXT, url TEXT, private INTEGER, hidden INTEGER)")
        rows = [("i0", 0, "bee hive winter care", "p1"), ("i1", 60, "bee suit sizes", "p1")] + \
               [(f"w{n}", 120 + n * 60, t, "") for n, t in enumerate(extra_waiting)]
        for rid, mins, text, piece in rows:
            c.execute("INSERT INTO item VALUES (?,?,?,?,?,?,?,?,?)",
                      (rid, d0 + mins, "search", "Google", text, "", "", 0, 0))
            if piece:
                o = sqlite3.connect(home / "observer.sqlite3")
                o.execute("INSERT INTO step VALUES (?,?,?,?,?,?,?)", (rid, d0 + mins, d0 + mins + 30, 0, "search", "Google", text))
                o.execute("INSERT INTO placed VALUES (?,?,?,?,?)", (rid, piece, "", "same", d0 + mins))
                o.commit(); o.close()
        c.commit(); c.close()
        (home / "tester.json").write_text(
            '{"master": "on", "features": {"online_analysis": "on"}}', encoding="utf-8")
        return home

    def test_placed_events_are_not_asked_again(self):
        home = self._home()
        ev = ProjectStories(home).gather_day_evidence("2026-12-27")
        # the waiting item is the only one left to the model
        self.assertEqual([e["text"] for e in ev["events"]], ["why is the sky blue"])
        # the placed ones ride under the undertaking, ids intact
        u = ev["undertakings"][0]
        self.assertEqual(u["name"], "Keeping bees")
        self.assertEqual([e["id"] for e in u["events"]], ["e1", "e2"])
        self.assertEqual(ev["_event_piece"], {"e1": "p1", "e2": "p1"})
        # no internal id ever leaves for the model — the payload is what was asked
        blob = json.dumps(ev)
        self.assertNotIn("real_id", blob)

    def test_the_resolver_word_is_never_overruled(self):
        home = self._home()
        answer = {"stories": [{
            "project": "Keeping bees", "summary": "cared for the hive", "role_note": "",
            "chapters": [{"title": "winter care", "event_ids": ["e1", "e2"], "why": "anchors"}],
            "linked_apps": [],
        }], "ruled_out": [
            {"event_id": "e1", "label": "tries to overrule", "why": "placed events may not be ruled out"},
            {"event_id": "e3", "label": "curiosity", "why": "different subject"},
        ]}
        with mock.patch("dhriti.projects.call_multi_json",
                        mock.Mock(return_value=(answer, "t", 100, 5, False))):
            out = ProjectStories(home).analyze_day("2026-12-27", allow_online=True)
        # e1 is the resolver's word: not ruled out; e3 is waiting: it may be
        self.assertEqual([r["event_id"] for r in out["ruled_out"]], ["e3"])


class TheStrongerStoryWins(unittest.TestCase):
    """Rule 2: competing readings. A favourite resting on invented ids loses to a
    runner-up resting on real ones; when both stand, both are shown, with the ids
    that would tell them apart."""

    def _home(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name)
        d0 = _dt.date(2026, 12, 27).isoformat() == "2026-12-27" and _dt.datetime(2026, 12, 27, 9, 0).timestamp()
        c = sqlite3.connect(home / "record.sqlite3")
        c.execute("CREATE TABLE item (id TEXT, at REAL, surface TEXT, place TEXT, text TEXT, title TEXT, url TEXT, private INTEGER, hidden INTEGER)")
        c.execute("INSERT INTO item VALUES (?,?,?,?,?,?,?,?,?)", ("i0", d0, "chat", "ChatGPT", "help me plan a kitchen renovation budget", "", "", 0, 0))
        c.execute("INSERT INTO item VALUES (?,?,?,?,?,?,?,?,?)", ("i1", d0 + 60, "chat", "ChatGPT", "which tiles are easiest to clean", "", "", 0, 0))
        c.commit(); c.close()
        (home / "tester.json").write_text(
            '{"master": "on", "features": {"online_analysis": "on"}}', encoding="utf-8")
        return home

    def _ask(self, home, answer):
        with mock.patch("dhriti.projects.call_multi_json",
                        mock.Mock(return_value=(answer, "t", 100, 5, False))):
            return ProjectStories(home).analyze_day("2026-12-27", allow_online=True)

    def test_an_unbacked_favourite_loses_to_a_backed_runner_up(self):
        home = self._home()
        out = self._ask(home, {"stories": [{
            "project": "Castle in Spain", "summary": "lovely", "role_note": "",
            "chapters": [{"title": "ghost", "event_ids": ["e77"], "why": "invented"}],
            "alternate": {"project": "Tile shopping", "summary": "the second chat is tile shopping",
                          "why": "the favourite had no real ids", "event_ids": ["e2"]},
            "linked_apps": [],
        }], "ruled_out": []})
        self.assertEqual(len(out["stories"]), 1)
        q = out["stories"][0]
        self.assertEqual(q["project"], "Tile shopping")
        self.assertEqual(q["took"], "alternate")
        self.assertEqual(q["chapters"][0]["event_ids"], ["e2"])
        self.assertEqual(out["unbacked_dropped"], 0)   # nothing dropped: the runner-up was told

    def test_a_backed_favourite_carries_its_runner_up(self):
        home = self._home()
        out = self._ask(home, {"stories": [{
            "project": "Kitchen renovation", "summary": "planned a budget", "role_note": "delegating",
            "chapters": [{"title": "budget", "event_ids": ["e1"], "why": "the budget chat"}],
            "alternate": {"project": "Bathroom renovation", "summary": "could be a bathroom plan",
                          "why": "weaker fit", "event_ids": ["e2"]},
            "linked_apps": [],
        }], "ruled_out": []})
        q = out["stories"][0]
        self.assertEqual(q["project"], "Kitchen renovation")
        self.assertEqual(q["alternate"]["event_ids"], ["e2"])
        self.assertEqual(q["alternate"]["differ"], ["e2"])   # what would tell the two readings apart


class ACostumeIsRefused(unittest.TestCase):
    """Rule 3: qualitative confidence only. A percentage or a number is a costume;
    the entry wearing it is refused, never silently re-dressed as likely."""

    def test_percentages_and_numbers_are_refused(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name)
        d0 = _dt.datetime(2026, 12, 27, 9, 0).timestamp()
        c = sqlite3.connect(home / "record.sqlite3")
        c.execute("CREATE TABLE item (id TEXT, at REAL, surface TEXT, place TEXT, text TEXT, title TEXT, url TEXT, private INTEGER, hidden INTEGER)")
        c.execute("INSERT INTO item VALUES (?,?,?,?,?,?,?,?,?)", ("i0", d0, "chat", "ChatGPT", "explain sql joins", "", "", 0, 0))
        c.execute("INSERT INTO item VALUES (?,?,?,?,?,?,?,?,?)", ("i1", d0 + 60, "chat", "ChatGPT", "sql join practice", "", "", 0, 0))
        c.commit(); c.close()
        c = sqlite3.connect(home / "screen.sqlite3")
        c.execute("CREATE TABLE span (app TEXT, site TEXT, topic TEXT, start REAL, end REAL, entry TEXT)")
        c.execute("INSERT INTO span VALUES ('ChatGPT', 'chatgpt.com', 'sql', ?, ?, '')", (d0, d0 + 300))
        c.commit(); c.close()
        (home / "tester.json").write_text(
            '{"master": "on", "features": {"online_analysis": "on"}}', encoding="utf-8")
        answer = {"stories": [{
            "project": "SQL study", "summary": "studied joins", "role_note": "learning",
            "chapters": [{"title": "joins", "event_ids": ["e1", "e2"], "why": "same subject"}],
            "linked_apps": [
                {"app": "ChatGPT", "confidence": "strong", "why": "asked there"},
                {"app": "ChatGPT", "confidence": "78%", "why": "a costume"},
                {"app": "ChatGPT", "confidence": 0.95, "why": "another costume"},
            ],
        }], "ruled_out": []}
        with mock.patch("dhriti.projects.call_multi_json",
                        mock.Mock(return_value=(answer, "t", 100, 5, False))):
            out = ProjectStories(home).analyze_day("2026-12-27", allow_online=True)
        q = out["stories"][0]
        self.assertEqual([a["confidence"] for a in q["linked_apps"]], ["strong"])
        self.assertEqual(out["refused_confidence"], 2)


class TheCaseFile(unittest.TestCase):
    """Persistent, evolving stories: each day's story appended under the undertaking
    it served, the file carried into the next day's question, contradictions named."""

    def _home(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name)
        c = sqlite3.connect(home / "record.sqlite3")
        c.execute("CREATE TABLE item (id TEXT, at REAL, surface TEXT, place TEXT, text TEXT, title TEXT, url TEXT, private INTEGER, hidden INTEGER)")
        c.commit(); c.close()
        o = sqlite3.connect(home / "observer.sqlite3")
        o.execute("CREATE TABLE step (id TEXT, at REAL, last REAL, private INTEGER, kind TEXT, surface TEXT, text TEXT)")
        o.execute("CREATE TABLE piece (id TEXT, name TEXT, what TEXT, private INTEGER, at REAL, by TEXT)")
        o.execute("CREATE TABLE placed (step TEXT, piece TEXT, label TEXT, by TEXT, at REAL)")
        o.execute("INSERT INTO piece VALUES ('p1', 'Menu design', 'The menu screen', 0, 0, 'groq')")
        o.commit(); o.close()
        (home / "tester.json").write_text(
            '{"master": "on", "features": {"online_analysis": "on"}}', encoding="utf-8")
        return home

    def _day(self, home, day, text, answer, grab=False):
        d0 = _dt.datetime.strptime(day, "%Y-%m-%d").replace(hour=9).timestamp()
        c = sqlite3.connect(home / "record.sqlite3")
        c.execute("INSERT INTO item VALUES (?,?,?,?,?,?,?,?,?)", (f"s{day}", d0, "search", "Google", text, "", "", 0, 0))
        c.commit(); c.close()
        o = sqlite3.connect(home / "observer.sqlite3")
        o.execute("INSERT INTO step VALUES (?,?,?,?,?,?,?)", (f"s{day}", d0, d0 + 30, 0, "search", "Google", text))
        o.execute("INSERT INTO placed VALUES (?,?,?,?,?)", (f"s{day}", "p1", "", "same", d0))
        o.commit(); o.close()
        sent = {}
        def _grab(**kw):
            sent["prompt"] = kw.get("prompt", "")
            return (answer, "t", 100, 5, False)
        with mock.patch("dhriti.projects.call_multi_json", mock.Mock(side_effect=_grab)):
            out = ProjectStories(home).analyze_day(day, allow_online=True)
        return out, sent.get("prompt", "")

    def test_the_file_appends_carries_and_names(self):
        home = self._home()
        out, _ = self._day(home, "2026-12-20", "menu screen ideas", {
            "stories": [{"project": "Menu design", "summary": "Explored menu ideas and font pairings.",
                         "role_note": "design discussion",
                         "chapters": [{"title": "ideas", "event_ids": ["e1"], "why": "the undertaking's event"}],
                         "change": "continues", "linked_apps": []}], "ruled_out": []})
        self.assertTrue(out["ok"], out)
        o = sqlite3.connect(home / "observer.sqlite3")
        rows = o.execute("SELECT day, said, evidence, change FROM case_file WHERE piece='p1' ORDER BY day").fetchall()
        o.close()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][0], "2026-12-20")
        self.assertEqual(rows[0][2], 1)
        # day two: the file rides into the question, and a change is named as a change
        out, prompt = self._day(home, "2026-12-22", "poiret one chosen for the menu", {
            "stories": [{"project": "Menu design", "summary": "Chose Poiret One.",
                         "role_note": "a decision was made",
                         "chapters": [{"title": "the choice", "event_ids": ["e1"], "why": "the undertaking's event"}],
                         "change": "yesterday this was design discussion; today a font was chosen",
                         "linked_apps": []}], "ruled_out": []}, grab=True)
        self.assertIn("Explored menu ideas and font pairings.", prompt)   # what stood before is in the question
        self.assertIn("needs stronger", prompt)                            # and the law that governs contradicting it
        o = sqlite3.connect(home / "observer.sqlite3")
        rows = o.execute("SELECT day, change FROM case_file WHERE piece='p1' ORDER BY day").fetchall()
        o.close()
        self.assertEqual([r[0] for r in rows], ["2026-12-20", "2026-12-22"])
        self.assertIn("a font was chosen", rows[1][1])                    # the contradiction, named
        # the story's card carries the whole file
        self.assertEqual(len(out["stories"][0]["file"]), 2)

        # the piece's card shows the file too (pieces.day reads what the stories wrote)
        from dhriti.observer import Observer
        from dhriti.pieces import Pieces
        ob = Observer(home, now=lambda: _dt.datetime(2026, 12, 22, 12).timestamp())
        d0 = _dt.datetime.strptime("2026-12-22", "%Y-%m-%d").replace(hour=9).timestamp()
        steps = [{"id": "s2026-12-22", "at": d0, "last": d0 + 30, "kind": "search", "surface": "Google", "text": "poiret one"}]
        view = Pieces(ob).day(steps)
        q = next(p for p in view["pieces"] if p["name"] == "Menu design")
        self.assertEqual([f["day"] for f in q["file"]], ["2026-12-20", "2026-12-22"])


if __name__ == "__main__":
    unittest.main()
