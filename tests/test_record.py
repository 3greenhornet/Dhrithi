"""The full record: exact words next to every step, what is left out, and the blind reading."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

from test_plumbing import DhritiTestCase

from dhriti import daily_copy, tester
from dhriti.chats import Chats, conv_id
from dhriti.record import KEEP_DAYS, Record, address, blocked, cut, wanted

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

    def test_a_google_ai_chat_is_kept_message_by_message(self):
        """2026-12-24: five messages were kept as one search, cut off in the second answer."""
        url = "https://www.google.com/search?q=i+like+tall+shps&udm=50"
        i = self.r.item("i like tall shps", "search", "Google search", True, url, "e1")
        t = [{"i": 0, "q": "i like tall ships", "a": "Clippers."}, {"i": 1, "q": "yes", "a": "Brigs. " * 1500}, {"i": 2, "q": "tell the names", "a": ""}, {"i": 3, "q": "yes", "a": "Sch"}]
        say = lambda turns, secs=0: self.r.seen({"url": url, "of": i, "first": "i like tall ships", "turns": turns, "secs": secs}, True)
        older = self.r.item("yes", "chat", "ChatGPT", True, "", "e0"); self.r.answer("e0", "Fine."); self.t += 60      # the same word in another chat
        say(t[:2]); self.assertEqual(self.r.run("SELECT answer FROM item WHERE id=?", (older,))[0]["answer"], "Fine.")
        self.r.run("DELETE FROM item WHERE id=?", (older,)); self.t += 700
        self.r.item("tell the names", "chat", "Google AI", True, "", "e2")       # the trail was faster
        say(t[2:]); self.t += 700
        say([{"i": 3, "q": "yes", "a": "Schooners."}], 20); say(t[:3])          # the answer grew; the page was loaded again
        rows = self.rows()
        self.assertEqual([x["text"] for x in rows], ["i like tall shps", "yes", "tell the names", "yes"])
        self.assertEqual(([x["answer"] for x in rows][0], len(rows[1]["answer"]) > 10000, rows[3]["answer"], rows[3]["secs"], rows[2]["entry"]), ("Clippers.", True, "Schooners.", 20, "e2"))
        self.assertEqual({x["place"] for x in rows}, {"Google AI"})

    def test_opened_is_not_blocked_and_a_block_keeps_its_words(self):
        self.r.seen({"url": "https://a.example/x", "title": "zzbad", "secs": 5}, True, lambda t, h: True)
        self.assertEqual([(x["hidden"], blocked(x)) for x in self.r.day()], [(1, False)])
        self.r.seen({"wall": "your locked list", "url": "https://www.google.com/search?q=zzbad", "q": "zzbad"}, True)
        self.t += 60
        self.r.seen({"wall": "your locked list", "url": "https://www.google.com/search?q=zzbad", "q": "zzbad"}, True)
        x = self.r.day()[-1]
        self.assertEqual((x["text"], blocked(x), len(x["steps"])), ("zzbad", True, 2))
        self.r.seen({"wall": "page check", "url": "https://a.example/x"}, True)      # opened first, stopped later
        self.assertTrue(blocked(self.r.day()[0]))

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
        on = {"full_record": "on", "record_private": "on"}
        self.assertTrue(wanted(on, True))
        self.assertFalse(wanted({**on, "record_private": "off"}, True))
        self.assertTrue(wanted({**on, "record_private": "off"}, False))
        self.assertFalse(wanted({**on, "full_record": "off"}, False))

    def test_unknown_means_off_and_a_new_installation_keeps_no_words(self):
        for lv in (None, {}, {"full_record": "on"}):
            self.assertFalse(wanted(lv, True))
        self.assertFalse(wanted({}, False))
        off = {f["id"] for f in tester.FEATURES if f["default"] == "off"}
        self.assertLessEqual({"full_record", "record_private", "record_history", "chat_record", "trail_links"}, off)

    def test_old_goes_and_the_daily_copy_has_none(self):
        self.r.item("old", "search")
        self.t += (KEEP_DAYS + 1) * 86400
        self.assertEqual(self.r.days(), [])
        import zipfile
        with zipfile.ZipFile(daily_copy.ensure(self.home)) as z:
            self.assertNotIn("record.sqlite3", z.namelist())


class TestTyped(RecordCase):
    """The raw log: everything sent is one entry, whatever it is."""
    def test_nothing_is_merged_and_the_same_report_twice_is_one(self):
        for i, t in enumerate(["yes", "yes", "k", "why is rice sticky"]):
            for _ in range(2):          # sent again after a restart
                self.assertTrue(self.r.typed({"id": f"a{i}", "at": self.t + i - 10, "text": t, "url": "https://forum.example/x?token=abc", "how": "Enter", "browser": "Brave"}, True))
        self.r.typed({"id": "a3", "after": "Starch. " * 1000}, True)
        rows = self.r.typed_on()
        self.assertEqual([x["text"] for x in rows], ["yes", "yes", "k", "why is rice sticky"])
        self.assertEqual((len(rows[3]["after"]), rows[0]["url"], self.rows()), (7999, "https://forum.example/x", []))

    def test_money_and_sign_in_sites_are_left_out_and_it_can_be_deleted(self):
        for u in ("https://accounts.google.com/x", "https://www.mybank.example/", "https://login.example.com/"):
            self.assertFalse(self.r.typed({"id": "b", "text": "me", "url": u}, False))
        self.r.typed({"id": "c", "text": "card 4111 1111 1111 1111", "url": "https://shop.example/"}, False)
        self.r.typed({"id": "d", "text": "hello", "url": "https://mail.google.com/"}, True)
        self.assertEqual([x["text"] for x in self.r.typed_on()], ["card [left out]", "hello"])
        self.assertEqual((self.r.forget(private=True), self.r.forget("c"), self.r.typed_on()), (1, 1, []))


class TestMoves(RecordCase):
    def test_steps_with_their_title_and_what_is_left_out(self):
        m = lambda i, how, url, came="", **k: self.r.move({"id": i, "at": self.t - 50 + int(i), "how": how, "url": url, "came": came, **k}, True)
        m("1", "clicked", "https://b.example/boats", "https://a.example/", label="Old boats")
        m("2", "link", "https://b.example/boats", "https://a.example/")
        self.r.move({"id": "2", "url": "https://b.example/boats", "title": "Boats"}, True)
        self.assertFalse(m("3", "link", "https://www.mybank.example/me"))
        m("4", "clicked", "https://b.example/z", "https://mail.google.com/u/0", label="Letter from someone")
        m("5", "left the browser", "")
        self.assertEqual([(x["how"], x["label"], x["title"], x["came"]) for x in self.r.moves_on()],
                         [("clicked", "Old boats", "", "https://a.example/"), ("link", "", "Boats", "https://a.example/"), ("clicked", "", "", "https://mail.google.com/"), ("left the browser", "", "", "")])
        self.assertEqual((self.r.forget(private=True), self.r.moves_on()), (4, []))


class TestStepDetail(RecordCase):
    def test_what_a_page_said_and_what_the_hand_did(self):
        m = lambda i, how, url, came="", **k: self.r.move({"id": str(i), "at": self.t - 100 + i, "how": how, "url": url, "came": came, "browser": "Brave", "tab": "1", **k}, True)
        m(1, "clicked", "https://b.example/2", "https://b.example/1", label="Brig", detail={"kind": "recommended on the page", "under": "Related"})
        m(2, "link", "https://b.example/2", "https://b.example/1")
        self.r.move({"id": "2", "url": "https://b.example/2", "detail": {"description": "A brig", "tags": ["boats", "sails", 5]}}, True)
        self.r.typed({"id": "t", "at": self.t - 80, "how": "Enter", "text": "schooner", "url": "https://b.example/2", "browser": "Brave"}, True)
        m(21, "inside the site", "https://b.example/3", "https://b.example/2")
        m(50, "inside the site", "https://b.example/4", "https://b.example/3")
        rows = self.r.steps_on()
        self.assertEqual([x["by"] for x in rows], ["", "clicked: recommended on the page", "typed: schooner", "no click or typing seen before it"])
        self.assertEqual(rows[1]["detail"], {"description": "A brig", "tags": ["boats", "sails"]})
        self.r.move({"id": "m", "how": "link", "url": "https://mail.google.com/x", "detail": {"text": "a letter"}}, False)
        self.assertEqual(self.r.steps_on()[-1]["detail"], {})


class TestIdeas(RecordCase):
    def setUp(self):
        super().setUp()
        from dhriti import ideas
        self.i = ideas
        m = lambda i, at, how, url, **k: self.r.move({"id": i, "at": self.t - 900 + at, "how": how, "url": url, "came": "https://b.example/", "browser": "Brave", "tab": "1", **k}, True)
        m("p1", 0, "link", "https://b.example/1", detail={"tags": ["red sails", "harbour"], "text": "An old brig, blade works"})
        m("c1", 60, "clicked", "https://b.example/2", label="red sails", detail={"kind": "tag or category"})
        m("c2", 61, "clicked", "https://b.example/2", label="2", detail={"kind": "link on the page"})
        m("c3", 62, "clicked", "https://b.example/3", label="Next >", detail={"kind": "link on the page"})
        m("c4", 63, "clicked", "https://b.example/4", label="blue keel", detail={"kind": "link on the page"})
        for i, at, text in (("t1", 120, "harbour lantern_maker"), ("t2", 300, "do you know the harbour with quiet foghorn music"), ("t3", 400, "lantern_maker")):
            self.r.typed({"id": i, "at": self.t - 900 + at, "how": "Enter", "text": text, "url": "https://b.example/2", "browser": "Brave"}, True)
        self.i.keep(self.r)
        self.got = self.i.ideas_on(self.r)

    def test_clicked_seen_own_and_new(self):
        say = lambda k: [(o["term"], o["how"], o["what"]) for o in self.got[k]]
        self.assertEqual(say("c1"), [("red sails", "clicked", "tag on a page")])
        self.assertNotIn("c3", self.got)
        self.assertEqual(self.i.say(self.got["c4"][0], self.t), "first seen on the page where it was clicked")
        self.assertNotIn("c2", self.got)                    # a page number is no idea
        self.assertEqual(say("t1"), [("harbour", "seen", "tag on a page"), ("lantern maker", "new", "")])
        self.assertEqual(say("t2"), [("harbour", "seen", "tag on a page"), ("quiet foghorn music", "new", "")])
        self.assertEqual(say("t3"), [("lantern maker", "own", "typed")])
        src = self.i.sources(self.r)
        self.assertEqual([(o["term"], o["how"]) for o in self.i.terms("about the blade runner", self.t, src)], [("blade runner", "new")])
        self.assertEqual(self.i.say(self.got["t1"][0], self.t - 780), "seen before: tag on a page, 2 min before")

    def test_nothing_twice_a_normal_window_does_not_tell_of_a_private_one_and_deleting_deletes(self):
        self.assertEqual(self.i.keep(self.r), 0)
        self.r.typed({"id": "t4", "at": self.t - 100, "how": "Enter", "text": "red sails", "url": "https://c.example/", "browser": "Brave"}, False)
        self.i.keep(self.r)
        self.assertEqual([o["how"] for o in self.i.ideas_on(self.r)["t4"]], ["new"])
        self.r.forget("t1")
        self.assertEqual(self.r.run("SELECT * FROM idea WHERE row='t1'"), [])

    def test_the_message_the_box_did_not_report(self):
        turn = lambda q, i, **k: {"url": "https://www.google.com/search?udm=50&q=boats", "of": "x", "first": "f", "turns": [{"i": i, "q": q, "a": "An answer", **k}]}
        self.r.seen(turn("an older message", 1), True)
        self.r.seen(turn("which boats", 2, fresh=True), True)
        self.r.seen(turn("which boats", 2, fresh=True), True)
        self.assertEqual([x["text"] for x in self.r.typed_on() if x["how"] == "seen in the chat"], ["which boats"])


    def test_a_suggestion_and_a_title_scrolled_past_count_as_seen(self):
        self.r.move({"id": "h1", "at": self.t - 50, "how": "link", "url": "https://tube.example/", "browser": "Brave", "detail": {"suggested": ["foghorn ballad"], "shown": ["Quiet Lantern Songs"]}}, False)
        for k, text in (("a1", "foghorn ballad"), ("a2", "quiet lantern")):
            self.r.typed({"id": k, "at": self.t - 10, "how": "Enter", "text": text, "url": "https://tube.example/", "browser": "Brave"}, False)
        self.i.keep(self.r, settle=0)
        got = self.i.ideas_on(self.r)
        self.assertEqual([(got[k][0]["how"], got[k][0]["what"]) for k in ("a1", "a2")], [("seen", "suggestion under a search box"), ("seen", "title that passed on the screen")])


class TestScripts(unittest.TestCase):
    def test_a_telugu_word_stays_whole(self):
        from dhriti.ideas import norm
        self.assertEqual(norm("\u0c38\u0c02\u0c17\u0c40\u0c24\u0c02, song").split(), ["\u0c38\u0c02\u0c17\u0c40\u0c24\u0c02", "song"])


class TestAddress(RecordCase):
    def test_what_page_it_was_stays_and_keys_go(self):
        self.assertEqual(address("https://a.example/index.php?page=post&tags=red+boat&token=abc&utm_source=x"), "https://a.example/index.php?page=post&tags=red+boat")
        self.assertEqual(address("https://a.example/art/1407-1424567890"), "https://a.example/art/1407-1424567890")
        self.assertIn("[left out]", cut("4111 1111 1111 1111", 99))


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
        self.assertNotIn("zzforbidden", blind + full); self.assertIn("OPENED, holds a listed word", blind)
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
