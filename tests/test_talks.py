"""AI chats from the raw log: whole, with their answers, private ones only here. Invented words, a made-up local model."""
import hashlib
import tempfile
import unittest
import zipfile
from pathlib import Path

from dhriti import chats, daily_copy, talks, wants
from dhriti.links import Links
from dhriti.record import Record

T0 = 1_798_000_000.0
C = "https://chatgpt.com/c/"


class Model:
    """Words in common are closeness."""
    def embed(self, texts, kind="plain"):
        out = []
        for t in texts:
            v = [0.01] * 64
            for w in t.lower().split():
                v[int(hashlib.md5(w.encode()).hexdigest(), 16) % 64] += 1.0
            out.append(v)
        return out


class TestTalks(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(d.cleanup)
        self.home, self.t = Path(d.name), T0 + 5000
        self.rec, self.ch = Record(self.home, lambda: self.t), chats.Chats(self.home, Model(), lambda: self.t)
        chats._synced.clear(), wants._vecs.clear()

    def said(self, n, text, url, after="", private=False):
        self.rec.typed({"id": f"m{n}", "at": T0 + n * 60, "text": text, "url": url, "browser": "Brave", "how": "Enter"}, private)
        if after:
            self.rec.typed({"id": f"m{n}", "after": after}, private)

    def opened(self, n, url, private=False):
        self.rec.move({"id": f"o{n}", "at": T0 + n * 60 + 5, "how": "inside the site", "url": url, "browser": "Brave"}, private)

    def sync(self, **k):
        for c in talks.gather(self.rec):
            self.ch.sync(c, **k)
        return {c["id"]: self.ch.view(c["id"]) for c in self.ch.run("SELECT id FROM conv")}

    def test_passing_address_and_answers(self):
        self.said(0, "how do bees winter", "https://chatgpt.com/", "Worked for 9s ChatGPT said: They huddle together. Latest response Think")
        self.opened(0, C + "local-chatgpt%3Aabc"), self.opened(0.1, C + "real-1")
        self.said(1, "and the queen bees", C + "real-1", "She stays in the middle. ChatGPT is AI and can make mistakes.")
        v = list(self.sync().values())
        self.assertEqual(len(v), 1)
        self.assertEqual([(u["q"], u["a"]) for u in v[0]["units"]], [("how do bees winter", "They huddle together."), ("and the queen bees", "She stays in the middle.")])

    def test_a_chat_that_was_cut_in_two_is_joined(self):
        self.ch.add("e1", "chatgpt.com/new-xyz", "ChatGPT", "how do bees winter")
        self.said(0, "how do bees winter", C + "real-1", "They huddle.")
        self.said(1, "and the queen bees", C + "real-1", "In the middle.")
        self.rec.item("how do bees winter", "chat", "ChatGPT", False, C + "real-1", "e1")
        v = list(self.sync().values())
        self.assertEqual([len(x["units"]) for x in v], [2])
        self.assertEqual(v[0]["units"][0]["id"], "e1")

    def test_private_is_kept_apart_and_never_read_online(self):
        self.said(0, "how do bees winter", "https://chatgpt.com/uc/p1", "They huddle.", private=True)
        self.said(1, "a WORDTOHIDE bees thing", "https://chatgpt.com/uc/p1", "Fine.", private=True)
        self.said(2, "how do bees winter", C + "real-1", "They huddle.")
        vs = self.sync(hidden=lambda t, answer=False: "WORDTOHIDE" in t)
        p = next(v for v in vs.values() if v["private"])
        self.assertEqual(len(vs), 2)
        self.assertEqual([bool(u["line"]) for u in p["units"]], [True, True])         # placed, not shown
        self.assertNotIn("WORDTOHIDE", str(p))
        self.t += 600
        self.assertNotEqual(self.ch.due(), p["id"])
        self.assertFalse(self.ch.read(p["id"], lambda x: self.fail("a private chat was sent")))
        self.assertEqual(self.ch.kin(), {k: [] for k in vs})                         # the same words, yet private and ordinary do not meet
        daily_copy.ensure(self.home)
        with zipfile.ZipFile(daily_copy.copies(self.home)[0]) as z:
            z.extract("chats.sqlite3", self.home / "x")
        self.assertEqual([r["private"] for r in chats.Chats(self.home / "x").run("SELECT private FROM conv")], [0])
        self.rec.forget(private=True)
        self.assertEqual([r["private"] for r in self.ch.run("SELECT private FROM conv")], [0])

    def test_deleted_stays_deleted(self):
        self.said(0, "how do bees winter", C + "real-1", "They huddle."), self.said(1, "and the queen bees", C + "real-1", "Middle.")
        v = next(iter(self.sync().values()))
        self.ch.drop(v["units"][0]["id"])
        chats._synced.clear()
        self.assertEqual([u["q"] for u in next(iter(self.sync().values()))["units"]], ["and the queen bees"])
        self.ch.forget(v["id"]); chats._synced.clear()
        self.assertEqual(self.sync(), {})

    def test_a_correction_by_hand_survives(self):
        self.said(0, "how do bees winter", C + "real-1", "They huddle."), self.said(1, "and the queen bees", C + "real-1", "Middle.")
        v = next(iter(self.sync().values()))
        self.ch.move(v["units"][1]["id"], 0)
        self.said(2, "bees and honey", C + "real-1", "Sweet.")
        us = next(iter(self.sync().values()))["units"]
        self.assertEqual((us[1]["hand"], us[1]["line"] != us[0]["line"], len(us)), (1, True, 3))


class TestSameChat(unittest.TestCase):
    def test_messages_of_one_chat_hold_together(self):
        s = lambda i, t, at, chat: {"id": i, "at": T0 + at, "kind": "ask", "surface": "x", "text": t, "private": False, "chat": chat}
        L = Links()
        L.read(s("a", "how do bees winter", 0, "c1")), L.read(s("b", "cheap flights to oslo", 60, ""))
        self.assertEqual(L.read(s("c", "a persistent one then", 7200, "c1"))["parent"], "a")
        self.assertNotEqual(L.read(s("d", "quite another remark", 7300, "c9"))["parent"], "a")


class TestWants(unittest.TestCase):
    def test_said_only_when_much_of_a_chat_is_that(self):
        u = lambda w, q="is it good", a="Yes, very": {"q": q, "a": a, "want": w}
        self.assertEqual(wants.sum_up([u("yes")] * 2 + [u("know")])["said"], "")
        self.assertEqual(wants.sum_up([u("yes")] * 3 + [u("know")] * 9)["said"], "")
        self.assertEqual(wants.sum_up([u("yes")] * 3 + [u("yes", "so not a small hobby?", "No. It is not.")] + [u("know")])["said"],
                         "4 of 5 messages asked whether something is good or special. The answer agreed 4 of 4 times.")

    def test_a_nod_and_a_proposal_are_no_wish_for_a_yes(self):
        import want_samples as W
        for kind, t in W.DEV2 + W.HOLD2:
            if kind == W.N:
                self.assertFalse(wants._NOD.match(t) is None and wants._JUDGE.search(t) and wants._ASKED.search(t) and len(t.split()) <= 8, t)
        self.assertEqual(wants.of(Model(), ["ok !", "done ."]), ["tell", "tell"])

    def test_a_plain_no_is_no_agreement(self):
        self.assertFalse(wants.agrees("is it good enough", "No, the middle part drags."))
        self.assertFalse(wants.agrees("is it unique", "There are several like it."))


if __name__ == "__main__":
    unittest.main()
