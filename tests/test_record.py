"""The full record: exact words next to every step, what is left out, and the blind reading."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

from test_plumbing import DhritiTestCase

from dhriti import daily_copy
from dhriti.chats import Chats, conv_id
from dhriti.record import KEEP_DAYS, Record, address, cut, wanted

ROOT = Path(__file__).resolve().parents[1]


class RecordCase(DhritiTestCase):
    def setUp(self):
        super().setUp()
        self.t = 1_800_000_000.0
        self.r = Record(self.home, now=lambda: self.t)

    def rows(self):
        return self.r.run("SELECT * FROM item ORDER BY at")


class TestWords(RecordCase):
    def test_one_search_reported_three_times_is_one_item(self):
        self.r.checked("why is rice sticky", {"verdict": "allow", "reason": "far from"}, False, "google", "https://www.google.com/search?q=why+is+rice+sticky")
        a = self.r.item("why is rice sticky", "search", "Google search", False, "https://www.google.com/search?q=why+is+rice+sticky", "e1")
        b = self.r.seen({"url": "https://www.google.com/search?q=why+is+rice+sticky&sxsrf=XYZ", "q": "why is rice sticky", "title": "rice - Google", "page": "Result one", "answer": "Starch.", "secs": 5}, False)
        self.assertEqual(a, b)
        x, = self.rows()
        self.assertEqual((x["text"], x["answer"], x["place"], x["entry"]), ("why is rice sticky", "Starch.", "Google search", "e1"))
        self.assertNotIn("sxsrf", x["url"])

    def test_same_short_message_twice_in_a_chat_is_two(self):
        a, b = self.r.item("yes", "chat", "ChatGPT", True, entry="e1"), self.r.item("yes", "chat", "ChatGPT", True, entry="e2")
        self.assertNotEqual(a, b)
        self.r.answer("e2", "Then we go on.")
        self.assertEqual([x["answer"] for x in self.rows()], ["", "Then we go on."])
        self.assertEqual(self.r.item("yes", "chat", "ChatGPT", True, entry="e2"), b)     # reloaded

    def test_answer_is_kept_without_the_model(self):
        i = self.r.item("why", "chat", "ChatGPT", True)             # the reading failed: no trail entry
        self.assertEqual(self.r.seen({"said": "why", "place": "ChatGPT", "answer": "Because."}, True), i)
        self.assertEqual(self.rows()[0]["answer"], "Because.")

    def test_an_old_chat_opened_twice_is_kept_once(self):
        old = {"chat": [{"q": "what is a mast", "a": "A pole."}, {"q": "and a crew", "a": "People."}], "place": "ChatGPT", "url": "https://chatgpt.com/c/1"}
        self.assertEqual([self.r.seen(old, True), self.r.seen(old, True)], ["2", "0"])
        self.assertEqual([x["text"] for x in self.rows()], ["what is a mast", "and a crew"])

    def test_a_wall_is_kept_without_words_on_the_page(self):
        self.r.checked("zzbad", {"verdict": "block", "reason": "your block list"}, True, "google", "https://www.google.com/search?q=zzbad")
        self.r.seen({"wall": "search check", "url": "https://www.google.com/search?q=zzbad"}, True)
        self.assertEqual([x["hidden"] for x in self.rows()], [1])

    def test_private_and_normal_never_mix(self):
        a, b = self.r.item("same words", "search", "Google search", False), self.r.item("same words", "search", "Google search", True)
        self.assertNotEqual(a, b)
        self.assertEqual(self.r.forget(private=True), 1)
        self.assertEqual([x["id"] for x in self.rows()], [a])

    def test_seconds_add_up_and_a_page_is_one_visit(self):
        i = self.r.seen({"url": "https://example.org/a", "title": "A", "page": "First lines", "secs": 4}, False)
        self.r.seen({"id": i, "secs": 20}, False)
        self.t += 60
        self.assertEqual(self.r.seen({"url": "https://example.org/a", "title": "A", "secs": 4}, False), i)
        self.assertEqual(self.rows()[0]["secs"], 28)


class TestLeftOut(RecordCase):
    def test_personal_pages_are_named_only(self):
        self.r.seen({"url": "https://mail.google.com/mail/u/0/#inbox/abc", "title": "Offer letter", "page": "Dear", "secs": 4}, False)
        self.r.seen({"url": "https://shop.example/account?x=1", "personal": True, "title": "My orders", "page": "Dear", "secs": 4}, False)
        said = json.dumps(self.rows())
        for w in ("Offer", "Dear", "inbox", "orders", "account"):
            self.assertNotIn(w, said)
        self.assertIn("mail.google.com", said)

    def test_keys_cards_and_sign_in_addresses(self):
        self.assertNotIn("gsk_", cut("my key gsk_" + "a1B2" * 8, 500))
        self.assertNotIn("4111", cut("card 4111 1111 1111 1111 ok", 500))
        self.assertIn("5 days 60000", cut("5 days 60000", 500))
        self.assertEqual(address("https://a.org/p?token=s3cret&q=rice#x"), "https://a.org/p?q=rice")
        self.assertEqual(address("javascript:alert(1)"), "")

    def test_switches(self):
        self.assertTrue(wanted({}, True))
        self.assertFalse(wanted({"record_private": "off"}, True))
        self.assertTrue(wanted({"record_private": "off"}, False))
        self.assertFalse(wanted({"full_record": "off"}, False))

    def test_old_goes_and_the_daily_copy_has_none(self):
        self.r.item("old", "search")
        self.t += (KEEP_DAYS + 1) * 86400
        self.assertEqual(self.r.days(), [])
        import zipfile
        with zipfile.ZipFile(daily_copy.ensure(self.home)) as z:
            self.assertNotIn("record.sqlite3", z.namelist())


class TestReview(RecordCase):
    def test_first_look_is_blind_and_blocked_words_are_never_printed(self):
        i = self.r.item("steel balls weapon", "search", "Google search", True, entry="e1")
        self.r.step(i, "subject", "laptop", "World history", "closest: ...")
        self.r.say(i, "wrong", "it was about cannons")
        self.r.item("zzforbidden", "search", "Google search", False, hidden=True)
        day = self.r.days()[0]
        run = lambda *a: subprocess.run([sys.executable, str(ROOT / "scripts" / "read_record.py"), "--home", str(self.home), "--day", day, *a], capture_output=True, text=True, encoding="utf-8").stdout
        blind, full = run(), run("--readings")
        self.assertIn("steel balls weapon", blind); self.assertIn("PRIVATE", blind)
        self.assertNotIn("World history", blind); self.assertNotIn("cannons", blind)
        self.assertIn("World history", full); self.assertIn("OPERATOR SAYS wrong: it was about cannons", full)
        self.assertNotIn("zzforbidden", blind + full); self.assertIn("BLOCKED", blind)
        self.assertEqual(self.r.score(), {"right": 0, "wrong": 1})


class TestNewChatKey(RecordCase):
    def test_a_new_chat_keeps_its_messages_when_it_gets_an_address(self):
        c = Chats(self.home, None, now=lambda: self.t)
        c.add("e1", "chatgpt.com/new-abc", "ChatGPT", "first question")
        c.rekey("chatgpt.com/new-abc", "chatgpt.com/c/77")
        c.add("e2", "chatgpt.com/c/77", "ChatGPT", "second question")
        self.assertEqual([u["q"] for u in c.units(conv_id("chatgpt.com/c/77"))], ["first question", "second question"])
        self.assertEqual(c.units(conv_id("chatgpt.com/new-abc")), [])


if __name__ == "__main__":
    unittest.main()
