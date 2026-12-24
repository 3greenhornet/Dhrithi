"""Paths: what is carried from step to step, the operator's reasons, and the end of the teaching (dhriti/paths.py)."""
import json
import sqlite3
import unittest
import zipfile

from test_plumbing import DhritiTestCase

from dhriti import ideas, paths
from dhriti.browser_history import collect
from dhriti.record import Record

# label and what its page says; the quality that is carried, or none. The subjects differ on purpose.
WALKS = [
    ("caring", [("village healer", "A gentle healer who tends the wounded sailors"), ("lighthouse nurse", "The nurse of the island, kind and warm"), ("old midwife", "Known for her caring hands")]),
    ("contest", [("falcon vs heron", "Which bird wins the race"), ("rook against bishop", "A chess duel explained"), ("oak versus pine", "The rival timbers compared")]),
    ("duty", [("the ferryman", "A dedicated man who puts his duty before comfort"), ("captain of the brig", "He would sacrifice his ship for the crew"), ("honest judge", "A drama about integrity")]),
    ("how it works", [("why do tides turn", "The mechanism explained"), ("anglerfish light", "The biology of the deep"), ("origins of glass", "How sand became glass")]),
    ("drive", [("harbour theme music", "The anthem of the rowing club"), ("rowing final", "A comeback in the last minute"), ("coach speech", "The motivational talk before the race")]),
    ("dark side", [("fog street", "A noir about a harbour clerk"), ("the ledger", "Corruption in the port office"), ("grey coat", "A detective follows the money")]),
    ("", [("bread oven", "Opening times"), ("train timetable", "Platform four"), ("umbrella repair", "Shop near the station")]),
    ("", [("painting a fence", "Which brush to take"), ("engineer wanted", "Apply before Friday"), ("console table", "Oak, 120 cm")]),      # not pain, engine, consoling
]


class PathCase(DhritiTestCase):
    def setUp(self):
        super().setUp()
        self.t = 1_798_100_000.0
        self.r = Record(self.home, now=lambda: self.t)

    def walk(self, steps, at=-3000, name="s", private=False, site="https://s{}.example/"):
        for i, (label, says) in enumerate(steps):
            t = self.t + at + i * 60
            self.r.typed({"id": f"{name}{i}", "at": t, "how": "Enter", "text": label, "url": site.format(i), "browser": "Brave"}, private)
            self.r.move({"id": f"{name}p{i}", "at": t + 1, "how": "form", "url": site.format(i) + "x", "came": site.format(i), "browser": "Brave", "tab": "1", "title": label, "detail": {"description": says}}, private)

    def quals(self, steps):
        ns = [{"id": str(i), "at": i * 60.0, "private": 0, "how": "typed", "label": a, "about": a + " " + b, "answer": "", "marks": paths._marks([a]), "facts": [], "where": "", "came": []} for i, (a, b) in enumerate(steps)]
        got = [q for p in paths.join(ns) if len(p["nodes"]) >= 2 for q in paths.summary(p, paths.Counter(), 3)["qualities"]]
        return got[0] if got else ""


class TestWhatIsCarried(PathCase):
    def test_the_quality_and_not_the_subject(self):
        self.assertEqual([self.quals(s) for _, s in WALKS], [q for q, _ in WALKS])

    def test_a_shared_maker_joins_what_shares_no_quality(self):
        self.walk([("salt road film", "A film by Ila Brandvold"), ("ila brandvold", "Profile"), ("ila brandvold other films", "List")])
        ideas.keep(self.r)
        p, = paths.paths_on(self.r)
        self.assertEqual((p["n"], p["shared"][0]), (3, "brandvold"))

    def test_the_menu_of_a_site_says_nothing_about_a_thing(self):
        self.walk([(f"item number {w}", "Our caring nurses are here for you") for w in ("lamp", "rope", "sail", "keel", "mast")], site="https://one.example/")
        self.assertEqual([p["qualities"] for p in paths.paths_on(self.r)], [[]] if paths.paths_on(self.r) else [])

    def test_private_and_normal_windows_are_never_one_path(self):
        self.walk(WALKS[0][1]); self.walk(WALKS[0][1], at=-2990, name="v", private=True)
        self.assertEqual(sorted(p["private"] for p in paths.paths_on(self.r)), [0, 1])


class TestReasons(PathCase):
    def test_a_reason_is_asked_and_learned_without_words_of_the_record(self):
        self.walk(WALKS[0][1])
        p, = paths.paths_on(self.r)
        self.assertEqual((p["reason"], p["taught"]), ("", 0))
        paths.answer(self.r, p["id"], reason="missing someone who looks after me")
        self.walk([("ship's cook", "A motherly cook, warm to everyone"), ("harbour matron", "Gentle and caring"), ("night warden", "She will comfort anyone")], at=-600, name="n")
        new = paths.paths_on(self.r)[-1]
        self.assertEqual((new["offer"][0], new["taught"], new["reason"]), ("missing someone who looks after me", 1, ""))
        kept = (self.home / "lessons.json").read_text(encoding="utf-8")
        self.assertFalse([w for label, says in WALKS[0][1] for w in (label, says) if w in kept])
        paths.answer(self.r, p["id"], reason="")
        self.assertEqual(paths.Lessons(self.home).d["reasons"], [])

    def test_a_test_does_not_count_as_the_operator(self):
        for d in range(4):
            self.t += 86400
            self.walk(WALKS[0][1], name=f"d{d}")
            paths.keep(self.r)
        self.assertEqual(paths.returning(self.r)[0], {"quality": "caring", "days": 4})
        for x in self.r.run("SELECT id, day FROM path"):
            paths.answer(self.r, x["id"], x["day"], test=True)
        self.assertEqual(paths.returning(self.r), [])


class TestTheEnd(PathCase):
    def test_everything_raw_goes_and_the_lessons_stay(self):
        self.walk(WALKS[0][1])
        ideas.keep(self.r); paths.keep(self.r)
        paths.answer(self.r, paths.paths_on(self.r)[0]["id"], reason="curiosity")
        for name in ("chats", "trail"):
            c = sqlite3.connect(self.home / f"{name}.sqlite3"); c.execute("CREATE TABLE x (t TEXT)"); c.execute("INSERT INTO x VALUES ('village healer')"); c.commit(); c.close()
        (self.home / "backups").mkdir()
        z = self.home / "backups" / "dhriti-2026-11-01.zip"
        with zipfile.ZipFile(z, "w") as a:
            a.write(self.home / "chats.sqlite3", "chats.sqlite3"); a.writestr("focus.json", "{}")
        got = self.r.finish()
        self.assertEqual((got["chats"], got["trail"], got["copies"]), (1, 1, 1))
        with zipfile.ZipFile(z) as a:
            self.assertEqual(a.namelist(), ["focus.json"])
        for f in self.home.rglob("*"):
            if f.is_file():
                self.assertNotIn(b"village healer", f.read_bytes(), f.name)
        self.assertEqual(len(json.loads((self.home / "lessons.json").read_text(encoding="utf-8"))["reasons"]), 1)
        self.assertEqual(self.r.wiped(), self.t)

    def test_how_long_a_page_stood_does_not_wipe_what_it_said(self):
        self.walk(WALKS[0][1][:1])
        self.r.move({"id": "sp0", "url": "https://s0.example/x", "detail": {"secs": "41", "far": "80%"}}, False)
        d = self.r.steps_on()[0]["detail"]
        self.assertEqual((d["secs"], d["description"]), ("41", WALKS[0][1][0][1]))


class TestPrivateStaysHere(DhritiTestCase):
    def test_nothing_of_a_private_window_is_asked_online(self):
        from unittest import mock
        from dhriti import intent
        class Model:
            def embed(self, texts, kind="plain"):
                return [[1.0, 0.0] for _ in texts]
        svc = intent.IntentService(self.db, Model(), home=self.home)
        with mock.patch.object(intent, "ask_safety_llm", return_value={"block": False, "why": "", "provider": "x"}) as ask, mock.patch.object(svc, "_llm_on", return_value=True):
            svc.check_query("bo*ks about ships", private=True)
            self.assertEqual(ask.call_count, 0)
            svc.check_query("bo*ks about ships")
            self.assertEqual(ask.call_count, 1)
            svc.check_query("Yes, because he works hard. Also, what's next?")      # an ordinary sentence is no disguise
            self.assertEqual(ask.call_count, 1)


if __name__ == "__main__":
    unittest.main()
