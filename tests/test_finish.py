"""The end of the teaching, no motives in the app, and private windows that stay here."""
import re
import sqlite3
import unittest
import zipfile
from pathlib import Path

from test_plumbing import DhritiTestCase

from dhriti import ideas
from dhriti.browser_history import collect
from dhriti.record import Record

WALK = [("village healer", "A gentle healer who tends the wounded sailors"), ("lighthouse nurse", "The nurse of the island, kind and warm"), ("old midwife", "Known for her caring hands")]
ROOT = Path(__file__).resolve().parents[1]


class WalkCase(DhritiTestCase):
    def setUp(self):
        super().setUp()
        self.t = 1_798_100_000.0
        self.r = Record(self.home, now=lambda: self.t)

    def walk(self, steps, at=-3000, name="s", private=False, site="https://s{}.example/"):
        for i, (label, says) in enumerate(steps):
            t = self.t + at + i * 60
            self.r.typed({"id": f"{name}{i}", "at": t, "how": "Enter", "text": label, "url": site.format(i), "browser": "Brave"}, private)
            self.r.move({"id": f"{name}p{i}", "at": t + 1, "how": "form", "url": site.format(i) + "x", "came": site.format(i), "browser": "Brave", "tab": "1", "title": label, "detail": {"description": says}}, private)


class TestTheEnd(WalkCase):
    def test_everything_raw_goes(self):
        self.walk(WALK)
        ideas.keep(self.r)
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
        self.assertEqual(self.r.wiped(), self.t)

    def test_how_long_a_page_stood_does_not_wipe_what_it_said(self):
        self.walk(WALK[:1])
        self.r.move({"id": "sp0", "url": "https://s0.example/x", "detail": {"secs": "41", "far": "80%"}}, False)
        d = self.r.steps_on()[0]["detail"]
        self.assertEqual((d["secs"], d["description"]), ("41", WALK[0][1]))


class TestNoMotives(unittest.TestCase):
    def test_no_page_offers_a_motive(self):
        """What the operator explained in confidence is for understanding, never a button or a category (2026-12-25)."""
        rx = re.compile(r"(wanting|wishing|longing) (to (save|be cared|be loved|deserve)|someone)|missing (closeness|someone)", re.I)
        for d in ("dashboard", "extension", "dhriti"):
            for f in (ROOT / d).glob("*"):
                if f.suffix in (".py", ".js", ".html"):
                    self.assertIsNone(rx.search(f.read_text(encoding="utf-8", errors="replace")), f.name)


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
