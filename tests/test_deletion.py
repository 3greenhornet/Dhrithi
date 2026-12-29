"""The end of the teaching, proven: a word that exists nowhere else goes in through every door, then "Finish", then every byte is searched.

A new place that keeps words of searches, chats or pages belongs in `through_every_door`. What the operator wrote on purpose
(goals, notes, parked thoughts, convictions) is not raw material and stays."""
import json
import sqlite3
import unittest
import zipfile

from test_observer import Model, vec
from test_plumbing import DhritiTestCase

from dhriti import daily_copy, ideas
from dhriti.chats import Chats
from dhriti.content_store import ContentStore
from dhriti.observer import Observer
from dhriti.record import Record
from dhriti.thought import Thoughts
from dhriti.topic_gate import TopicGate
from dhriti.trail import Trail

WORD, NEXT = "zwirbelquartz", "plomferlaub"


def places(home, word=WORD) -> set:
    """Every file that holds it, also inside the daily copies."""
    out = set()
    for f in home.rglob("*"):
        if not f.is_file():
            continue
        b = f.read_bytes().lower()
        if word.encode() in b or word.encode("utf-16-le") in b:
            out.add(f.name.removesuffix("-wal"))        # Linux and macOS: what was written last is in a file beside it
        if zipfile.is_zipfile(f):
            with zipfile.ZipFile(f) as z:
                out |= {f"{f.name}:{n}" for n in z.namelist() if word.encode() in z.read(n).lower()}
    return out


class TestDeletion(DhritiTestCase):
    def setUp(self):
        super().setUp()
        self.t = 1_793_600_000.0
        self.r = Record(self.home, lambda: self.t)

    def through_every_door(self, w):
        r, private = self.r, (False, True)
        for p in private:
            n = f"{w}{int(p)}"
            i = r.item(f"what is {w}", "search", "Google search", p, f"https://www.google.com/search?q={w}", entry="e" + n)
            r.answer("e" + n, f"{w} is a stone"); r.step(i, "subject", "laptop", w, w)
            r.seen({"url": f"https://a.example/{w}", "title": f"About {w}", "page": f"{w} honey " * 20, "secs": 30}, p)
            r.typed({"id": "t" + n, "text": f"more about {w}", "how": "enter", "url": "https://b.example/", "title": w, "after": w}, p)
            r.move({"id": "m" + n, "how": "click", "label": w, "url": f"https://a.example/{w}", "came": "https://b.example/", "title": w, "detail": {"description": f"{w} honey", "shown": [w]}}, p)
        r.run("INSERT INTO history VALUES (?,?,?,?,?,?,?,?)", ("h" + w, self.t - 60, "Brave", w, w, f"https://c.example/{w}", "typed", ""))
        ideas.keep(r)
        o = Observer(self.home, lambda: self.t, Model())
        o.born()
        o.run("INSERT INTO kept (id, first, last, n, words) VALUES (?,?,?,?,?)", ("k" + w, self.t, self.t, 3, f'{{"{w}": 3}}')) if "words" in {c["name"] for c in o.run("PRAGMA table_info(kept)")} else None
        for q in (f"{w} honey", f"{w} hive"):
            self.t += 30
            r.item(q, "search", "Google search", False, f"https://www.google.com/search?q={q}")
        self.t += 1200
        o.tick()
        Thoughts(o)._put(o.run("SELECT id FROM step WHERE private=0 LIMIT 1")[0]["id"], f"looking at {w}", "high", [], [w], "groq", 2)
        c = Chats(self.home, None, lambda: self.t)
        c.add("c" + w, f"https://chatgpt.com/c/{w}", "ChatGPT", f"tell me about {w}", [{"q": f"first {w}", "a": f"{w}!"}]); c.answer("c" + w, f"{w} again")
        t = Trail(self.home, Model(), now=lambda: self.t)
        t._save({"id": "r" + w, "at": self.t, "surface": "chat", "place": "", "topic": w, "step": "start", "mark": "", "goal": "", "points": [w], "h": "", "parent": "", "also": "", "link": "", "sure": "", "move": "",
                 "label": w, "guess": f"Looking at {w}", "secs": 0, "flag": "", "said": "", "worth": "", "kind": "", "ask": w, "title": w, "chat": ""}, False)
        g = ContentStore(str(self.home / "guard_content.sqlite3"))
        g.put_text(f"a hidden answer about {w}", "hidden_response", meta={"why": w}); g.kv_set("state", {"last": w}); g.conn.close()
        TopicGate(self.db).check_query(f"{w} pictures", [])
        self.db.execute("INSERT INTO query_eval_log (query_text, allowed, score, reason, created_at) VALUES (?,0,0,'','')", (f"older {w}",))
        from dhriti.caching import AnswerCache, Requests
        AnswerCache(self.home).put("safety", "v", "groq:m", "k" + w, {"block": False, "why": f"asks about {w}"})      # a reason can quote the words
        AnswerCache(self.home).put("goal", "v", "groq:m", "g" + w, {"relevant": False, "why": f"not about {w}"})
        Requests(self.home).sent("links", "groq:m", 900, 8)          # the diary keeps counts only: it stays
        from dhriti.hypotheses import Hypotheses
        from dhriti.patterns import Patterns
        from dhriti.commitments import Commitments
        Hypotheses(self.home).observe("sql", f"off-focus: {w}", witness="test")
        Patterns(self.home).see("topic", f"looked at {w}", words=[w])
        Commitments(self.home).add(f"suggested {w}", "2026-12-30", authority="suggested")
        with (self.home / "tester_watch.jsonl").open("a", encoding="utf-8") as f:
            f.write(f'{{"feature": "x", "url": "https://{w}.example/"}}\n')

    def test_a_marked_word_is_nowhere_afterwards(self):
        self.nowhere()

    def test_nor_with_a_write_ahead_log_while_somebody_has_it_open(self):
        self.db.conn.execute("PRAGMA journal_mode=WAL")
        self.nowhere()

    def nowhere(self):
        import datetime as dt
        self.through_every_door(WORD)
        daily_copy.ensure(self.home, dt.date(2026, 11, 1))
        self.through_every_door(NEXT)
        before = places(self.home)
        self.assertLessEqual({"record.sqlite3", "observer.sqlite3", "chats.sqlite3", "trail.sqlite3", "guard_content.sqlite3", "dhriti.sqlite3", "tester_watch.jsonl", "answers.sqlite3", "hypotheses.json", "patterns.json", "commitments.json",
                              "dhriti-2026-11-01.zip:chats.sqlite3", "dhriti-2026-11-01.zip:trail.sqlite3", "dhriti-2026-11-01.zip:dhriti.sqlite3"}, before)      # or the test proves nothing
        self.r.finish()
        self.assertEqual((places(self.home), places(self.home, NEXT)), (set(), set()))
        with zipfile.ZipFile(self.home / "backups" / "dhriti-2026-11-01.zip") as z:            # the rest of the copy is still good
            self.assertIn("dhriti.sqlite3", z.namelist())
            self.assertIsNone(z.testzip())
        self.assertEqual(self.db.query("PRAGMA integrity_check")[0]["integrity_check"], "ok")

    def test_the_end_stops_everything_that_records(self):
        from pathlib import Path
        from dhriti import record, tester
        words = {f["id"] for f in tester.FEATURES if "record" in f["id"].split("_")}
        self.assertEqual(set(record.RECORDING), words)
        self.assertIn("for f in RECORDING:", (Path(tester.__file__).parent / "bridge.py").read_text(encoding="utf-8"))

    def test_the_main_database_no_longer_gets_the_words(self):
        TopicGate(self.db).check_query(f"{WORD} pictures", [{"text": "sql"}])
        self.assertEqual({r["query_text"] for r in self.db.query("SELECT query_text FROM query_eval_log")} - {""}, set())


    def test_data_hub_finds_and_deletes_imported_browser_history(self):
        from dhriti.data_hub import DataHub

        history_id = "central-history-needle"
        self.r.run(
            "INSERT INTO history VALUES (?,?,?,?,?,?,?,?)",
            (history_id, self.t - 60, "Brave", "browser-history-needle",
             "A retained title", "https://example.test/needle", "typed", ""),
        )
        hub = DataHub(self.home)
        found = hub.search(query="browser-history-needle")
        self.assertIn(
            history_id,
            {row["id"] for row in found["results"] if row["kind"] == "history"},
        )

        removed = hub.delete("history", history_id)
        self.assertEqual(removed["deleted"], 1)
        remaining = hub.search(query="browser-history-needle")
        self.assertNotIn(history_id, {row["id"] for row in remaining["results"]})
        self.assertEqual([], self.r.run("SELECT id FROM history WHERE id=?", (history_id,)))


    def test_data_hub_searches_persisted_trail_rows_without_a_private_column(self):
        from dhriti.data_hub import DataHub

        trail_id = "central-trail-needle"
        trail = Trail(self.home, Model(), now=lambda: self.t)
        trail._save({
            "id": trail_id, "at": self.t, "surface": "search", "place": "Google",
            "topic": "data hub trail needle", "step": "start", "mark": "", "goal": "",
            "points": [], "h": "hash-trail-needle", "parent": "", "also": "", "link": "",
            "sure": "", "move": "", "label": "data hub trail needle", "guess": "",
            "secs": 0, "flag": "", "said": "", "worth": "", "kind": "", "ask": "",
            "title": "data hub trail needle", "chat": "",
        }, False)

        hub = DataHub(self.home)
        found = hub.search(query="data hub trail needle")
        self.assertIn(trail_id, {row["id"] for row in found["results"] if row["kind"] == "trail"})

        removed = hub.delete("trail", trail_id)
        self.assertEqual(1, removed["deleted"])
        self.assertIn("Trail", removed["removed_from"])
        self.assertIsNone(trail._get(trail_id, False))

    def test_private_memory_only_trail_is_findable_and_individually_deletable(self):
        from dhriti.data_hub import DataHub

        trail_id = "private-central-trail-needle"
        import time as _t
        now_ts = _t.time()
        trail = Trail(self.home, Model(), now=lambda: now_ts)
        trail._save({
            "id": trail_id, "at": now_ts, "surface": "search", "place": "Private window",
            "topic": "private trail needle", "step": "start", "mark": "", "goal": "",
            "points": [], "h": "hash-private-needle", "parent": "", "also": "", "link": "",
            "sure": "", "move": "", "label": "private trail needle", "guess": "",
            "secs": 0, "flag": "", "said": "", "worth": "", "kind": "", "ask": "",
            "title": "private trail needle", "chat": "",
        }, True)

        hub = DataHub(self.home)
        self.assertNotIn(trail_id, {row["id"] for row in hub.search(query="private trail needle")["results"]})
        found = hub.search(query="private trail needle", include_private=True)
        private_row = next(row for row in found["results"] if row["id"] == trail_id)
        self.assertTrue(private_row["private"])

        removed = hub.delete("trail", trail_id, private=True)
        self.assertEqual(1, removed["deleted"])
        self.assertIn("Trail", removed["removed_from"])
        self.assertIsNone(trail._get(trail_id, True))

    def test_private_delete_clears_memory_only_trail_and_reports_it(self):
        from dhriti.data_hub import DataHub

        trail_id = "private-trail-clear-needle"
        import time as _t
        now_ts = _t.time()
        trail = Trail(self.home, Model(), now=lambda: now_ts)
        trail._save({
            "id": trail_id, "at": now_ts, "surface": "search", "place": "Private window",
            "topic": "private trail clear needle", "step": "start", "mark": "", "goal": "",
            "points": [], "h": "hash-private-clear", "parent": "", "also": "", "link": "",
            "sure": "", "move": "", "label": "private trail clear needle", "guess": "",
            "secs": 0, "flag": "", "said": "", "worth": "", "kind": "", "ask": "",
            "title": "private trail clear needle", "chat": "",
        }, True)

        result = DataHub(self.home).delete("private", "private")
        self.assertIn("Private-window screen-time spans", result["removed_from"])
        self.assertEqual(1, result["trail_memory_deleted"])
        self.assertEqual([], trail._last(True))

    def test_data_hub_scrubs_imported_history_from_older_record_backups(self):
        from dhriti.data_hub import DataHub

        history_id = "archived-history-needle"
        term = "older-browser-history-needle"
        self.r.run(
            "INSERT INTO history VALUES (?,?,?,?,?,?,?,?)",
            (history_id, self.t - 60, "Brave", term, term,
             "https://example.test/archived-needle", "typed", ""),
        )

        # Older releases may have included record.sqlite3 in a daily archive.
        backup_dir = self.home / "backups"
        backup_dir.mkdir(exist_ok=True)
        archive = backup_dir / "dhriti-2026-11-01.zip"
        old_db = self.home / "old-record.sqlite3"
        con = sqlite3.connect(old_db)
        try:
            con.execute("CREATE TABLE history (id TEXT PRIMARY KEY, at REAL, who TEXT, term TEXT, title TEXT, url TEXT, how TEXT, came TEXT)")
            con.execute(
                "INSERT INTO history VALUES (?,?,?,?,?,?,?,?)",
                (history_id, self.t - 60, "Brave", term, term,
                 "https://example.test/archived-needle", "typed", ""),
            )
            con.commit()
        finally:
            con.close()
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(old_db, "record.sqlite3")

        DataHub(self.home).delete("history", history_id)

        cleaned_db = self.home / "cleaned-record.sqlite3"
        with zipfile.ZipFile(archive) as z:
            cleaned_db.write_bytes(z.read("record.sqlite3"))
        con = sqlite3.connect(cleaned_db)
        try:
            self.assertEqual(0, con.execute("SELECT COUNT(*) FROM history WHERE id=?", (history_id,)).fetchone()[0])
            self.assertIsNone(con.execute("SELECT 1 FROM history WHERE term=?", (term,)).fetchone())
            self.assertEqual("ok", con.execute("PRAGMA integrity_check").fetchone()[0])
        finally:
            con.close()


    def test_finish_removes_raw_recorder_database_from_older_daily_copies(self):
        backup_dir = self.home / "backups"
        backup_dir.mkdir(exist_ok=True)
        archive = backup_dir / "dhriti-2026-11-02.zip"
        old_db = self.home / "old-recorder.sqlite3"
        con = sqlite3.connect(old_db)
        try:
            con.execute("CREATE TABLE item (id TEXT, text TEXT)")
            con.execute("INSERT INTO item VALUES (?,?)", ("old-item", "raw recorder secret"))
            con.commit()
        finally:
            con.close()
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(old_db, "record.sqlite3")

        result = self.r.finish()

        self.assertEqual(1, result["copies"])
        with zipfile.ZipFile(archive) as z:
            self.assertNotIn("record.sqlite3", z.namelist())

    def test_deleting_one_chat_message_keeps_a_far_earlier_identical_raw_question(self):
        from dhriti.data_hub import DataHub

        question = "same question repeated in a later chat"
        chat_unit = "unit-near-repeat"
        self.t -= 3600
        raw_id = self.r.item(
            question, "chat", "ChatGPT", False,
            "https://chatgpt.com/c/old", entry="old-chat-entry",
        )
        self.t += 3600
        Chats(self.home, None, lambda: self.t).add(
            chat_unit, "https://chatgpt.com/c/new", "ChatGPT", question,
        )

        DataHub(self.home).delete("chat_message", chat_unit, private=False)

        self.assertEqual(1, len(self.r.run("SELECT id FROM item WHERE id=?", (raw_id,))))

    def test_deleting_one_chat_message_removes_its_nearby_raw_question(self):
        from dhriti.data_hub import DataHub

        question = "matching question in the same chat window"
        chat_unit = "unit-near-match"
        self.t -= 60
        raw_id = self.r.item(
            question, "chat", "ChatGPT", False,
            "https://chatgpt.com/c/current", entry="current-chat-entry",
        )
        self.t += 60
        Chats(self.home, None, lambda: self.t).add(
            chat_unit, "https://chatgpt.com/c/current", "ChatGPT", question,
        )

        DataHub(self.home).delete("chat_message", chat_unit, private=False)

        self.assertEqual([], self.r.run("SELECT id FROM item WHERE id=?", (raw_id,)))


    def test_deleting_source_record_removes_derived_project_case_file(self):
        from dhriti.data_hub import DataHub
        from dhriti.pieces import Pieces

        item_id = self.r.item(
            "a source question for a saved project narrative",
            "search", "Google search", False,
            "https://www.google.com/search?q=project-source",
        )
        observer = Observer(self.home, lambda: self.t)
        Pieces(observer)
        piece_id = "p-case-file-source"
        observer.run(
            "INSERT INTO step (id,at,last,private,kind,surface,text) VALUES (?,?,?,?,?,?,?)",
            (item_id, self.t, self.t, 0, "search", "Google search",
             "a source question for a saved project narrative"),
        )
        observer.run(
            "INSERT INTO piece VALUES (?,?,?,?,?,?)",
            (piece_id, "Project narrative", "A derived project summary", 0, self.t, "groq"),
        )
        observer.run(
            "INSERT INTO placed VALUES (?,?,?,?,?)",
            (item_id, piece_id, "source question", "groq", self.t),
        )
        observer.run(
            "CREATE TABLE IF NOT EXISTS case_file "
            "(piece TEXT, day TEXT, said TEXT, evidence INTEGER, at REAL, change TEXT, PRIMARY KEY(piece,day))"
        )
        observer.run(
            "INSERT INTO case_file VALUES (?,?,?,?,?,?)",
            (piece_id, "2026-12-28", "The source question led to a saved decision.",
             1, self.t, "A saved decision"),
        )

        result = DataHub(self.home).delete("record", item_id)

        self.assertTrue(result["ok"])
        self.assertEqual([], observer.run("SELECT * FROM case_file WHERE piece=?", (piece_id,)))
        self.assertEqual([], observer.run("SELECT * FROM piece WHERE id=?", (piece_id,)))


    def test_deleting_saved_chat_message_removes_orphan_observer_step_and_story(self):
        from dhriti.data_hub import DataHub
        from dhriti.pieces import Pieces

        question = "an Observer-only copy of a saved chat question"
        unit_id = "saved-chat-observer-only"
        chats = Chats(self.home, None, lambda: self.t)
        chats.add(unit_id, "https://chatgpt.com/c/observer-only", "ChatGPT", question)
        conv = chats.run("SELECT conv FROM unit WHERE id=?", (unit_id,))[0]["conv"]

        observer = Observer(self.home, lambda: self.t)
        Pieces(observer)
        step_id, piece_id = "orphan-observer-step", "p-orphan-chat-story"
        observer.run(
            "INSERT INTO step (id,at,last,private,kind,surface,text,chat) VALUES (?,?,?,?,?,?,?,?)",
            (step_id, self.t, self.t, 0, "ask", "ChatGPT", question, conv),
        )
        observer.run(
            "INSERT INTO piece VALUES (?,?,?,?,?,?)",
            (piece_id, "Saved chat story", "A narrative derived from this question", 0, self.t, "groq"),
        )
        observer.run(
            "INSERT INTO placed VALUES (?,?,?,?,?)",
            (step_id, piece_id, "chat question", "groq", self.t),
        )
        observer.run(
            "CREATE TABLE IF NOT EXISTS case_file "
            "(piece TEXT, day TEXT, said TEXT, evidence INTEGER, at REAL, change TEXT, PRIMARY KEY(piece,day))"
        )
        observer.run(
            "INSERT INTO case_file VALUES (?,?,?,?,?,?)",
            (piece_id, "2026-12-28", "The question was part of this project.", 1, self.t, "Question captured"),
        )

        DataHub(self.home).delete("chat_message", unit_id, private=False)

        self.assertEqual([], observer.run("SELECT id FROM step WHERE id=?", (step_id,)))
        self.assertEqual([], observer.run("SELECT * FROM case_file WHERE piece=?", (piece_id,)))
        self.assertEqual([], observer.run("SELECT id FROM piece WHERE id=?", (piece_id,)))

    def test_deleting_chat_conversation_removes_all_observer_steps_without_raw_records(self):
        from dhriti.data_hub import DataHub
        from dhriti.pieces import Pieces

        chats = Chats(self.home, None, lambda: self.t)
        chats.add("conversation-unit-a", "https://chatgpt.com/c/observer-conversation", "ChatGPT", "first retained question")
        chats.add("conversation-unit-b", "https://chatgpt.com/c/observer-conversation", "ChatGPT", "second retained question")
        conv = chats.run("SELECT conv FROM unit WHERE id=?", ("conversation-unit-a",))[0]["conv"]

        observer = Observer(self.home, lambda: self.t)
        Pieces(observer)
        for idx, question in enumerate(("first retained question", "second retained question"), 1):
            step_id, piece_id = f"orphan-conversation-step-{idx}", f"p-orphan-conversation-{idx}"
            observer.run(
                "INSERT INTO step (id,at,last,private,kind,surface,text,chat) VALUES (?,?,?,?,?,?,?,?)",
                (step_id, self.t + idx, self.t + idx, 0, "ask", "ChatGPT", question, conv),
            )
            observer.run(
                "INSERT INTO piece VALUES (?,?,?,?,?,?)",
                (piece_id, f"Conversation piece {idx}", "A derived summary", 0, self.t, "groq"),
            )
            observer.run(
                "INSERT INTO placed VALUES (?,?,?,?,?)",
                (step_id, piece_id, "chat question", "groq", self.t),
            )
            observer.run(
                "CREATE TABLE IF NOT EXISTS case_file "
                "(piece TEXT, day TEXT, said TEXT, evidence INTEGER, at REAL, change TEXT, PRIMARY KEY(piece,day))"
            )
            observer.run(
                "INSERT INTO case_file VALUES (?,?,?,?,?,?)",
                (piece_id, "2026-12-28", f"Derived story {idx}", 1, self.t, "Question captured"),
            )

        DataHub(self.home).delete("chat_conversation", conv)

        self.assertEqual([], observer.run("SELECT id FROM step WHERE chat=?", (conv,)))
        self.assertEqual([], observer.run("SELECT * FROM case_file WHERE piece LIKE 'p-orphan-conversation-%'"))
        self.assertEqual([], observer.run("SELECT id FROM piece WHERE id LIKE 'p-orphan-conversation-%'"))


    def test_delete_all_scrubs_legacy_record_database_from_daily_archives(self):
        from dhriti.data_hub import DataHub

        phrase = "legacy-daily-recorder-delete-all-needle"
        item_id = self.r.item(
            phrase, "search", "Google search", False,
            "https://www.google.com/search?q=legacy-daily-recorder-delete-all-needle",
        )
        history_id = "legacy-history-delete-all-needle"
        self.r.run(
            "INSERT INTO history VALUES (?,?,?,?,?,?,?,?)",
            (history_id, self.t - 30, "Brave", phrase, phrase,
             "https://example.test/legacy-delete-all", "typed", ""),
        )

        archive_dir = self.home / "backups"
        archive_dir.mkdir(exist_ok=True)
        archive = archive_dir / "dhriti-2026-11-02.zip"
        snapshot = self.home / "legacy-record-snapshot.sqlite3"
        src = sqlite3.connect(self.home / "record.sqlite3")
        dst = sqlite3.connect(snapshot)
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(snapshot, "record.sqlite3")

        result = DataHub(self.home).delete("all", "all")

        self.assertTrue(result["ok"])
        cleaned = self.home / "cleaned-legacy-record.sqlite3"
        with zipfile.ZipFile(archive) as z:
            if "record.sqlite3" not in z.namelist():
                return
            cleaned.write_bytes(z.read("record.sqlite3"))
        con = sqlite3.connect(cleaned)
        try:
            self.assertEqual(0, con.execute("SELECT COUNT(*) FROM item WHERE id=?", (item_id,)).fetchone()[0])
            self.assertEqual(0, con.execute("SELECT COUNT(*) FROM history WHERE id=?", (history_id,)).fetchone()[0])
            self.assertEqual("ok", con.execute("PRAGMA integrity_check").fetchone()[0])
        finally:
            con.close()


    def test_data_hub_finds_and_deletes_observer_interpretation_without_source(self):
        from dhriti.data_hub import DataHub
        from dhriti.readings import Readings

        observer = Observer(self.home, lambda: self.t)
        line_id = "observer-interpretation-line"
        observer.run(
            "INSERT INTO step (id,at,last,private,kind,surface,text) VALUES (?,?,?,?,?,?,?)",
            (line_id, self.t, self.t, 0, "search", "Google", "a source step that must remain"),
        )
        observer.run(
            "INSERT INTO thought VALUES (?,?,?,?,?,?,?,?)",
            (line_id, self.t, "Researching a unique-observer-thought-needle", "high",
             json.dumps([line_id]), "[]", "groq", 3),
        )
        Readings(observer)
        observer.run(
            "INSERT INTO reading VALUES (?,?,?,?,?,?,?,?)",
            (line_id, "An earlier interpretation", self.t, "groq", 0.2, None, "{}", None),
        )

        found = DataHub(self.home).search(query="unique-observer-thought-needle")
        self.assertIn(
            line_id,
            {row["id"] for row in found["results"] if row["kind"] == "observer_thought"},
        )
        removed = DataHub(self.home).delete("observer_thought", line_id)
        self.assertTrue(removed["ok"])
        self.assertEqual([], observer.run("SELECT line FROM thought WHERE line=?", (line_id,)))
        self.assertEqual([], observer.run("SELECT line FROM reading WHERE line=?", (line_id,)))
        self.assertEqual(1, len(observer.run("SELECT id FROM step WHERE id=?", (line_id,))))

    def test_data_hub_does_not_surface_private_observer_interpretations(self):
        from dhriti.data_hub import DataHub

        observer = Observer(self.home, lambda: self.t)
        line_id = "private-observer-interpretation"
        observer.run(
            "INSERT INTO step (id,at,last,private,kind,surface,text) VALUES (?,?,?,?,?,?,?)",
            (line_id, self.t, self.t, 1, "search", "Private window", "private-source-needle"),
        )
        observer.run(
            "INSERT INTO thought VALUES (?,?,?,?,?,?,?,?)",
            (line_id, self.t, "private-source-needle secret interpretation", "high",
             json.dumps([line_id]), "[]", "you", 1),
        )
        found = DataHub(self.home).search(query="private-source-needle", include_private=True)
        self.assertNotIn(
            line_id,
            {row["id"] for row in found["results"] if row["kind"] == "observer_thought"},
        )

    def test_data_hub_finds_and_deletes_a_retained_interest_summary(self):
        from dhriti.data_hub import DataHub

        observer = Observer(self.home, lambda: self.t)
        interest_id = "long-term-interest-summary"
        kept = {
            "id": interest_id,
            "first": self.t - 86400 * 12,
            "last": self.t - 60,
            "n": 8,
            "kinds": {"search": 5, "page": 3},
            "words": {"rare-observer-memory-needle": 3, "recurring": 2},
            "again": 1,
            "days": {str(int(self.t // 86400) - 12): 2, str(int(self.t // 86400)): 3},
            "fresh": {},
            "own": {},
        }
        observer.run("INSERT INTO kept VALUES (?,?,?)", (interest_id, json.dumps(kept), None))
        self.assertIn(interest_id, observer.mind()["interests"].all)

        found = DataHub(self.home).search(query="rare-observer-memory-needle")
        self.assertIn(
            interest_id,
            {row["id"] for row in found["results"] if row["kind"] == "observer_memory"},
        )
        removed = DataHub(self.home).delete("observer_memory", interest_id)
        self.assertTrue(removed["ok"])
        self.assertEqual([], observer.run("SELECT id FROM kept WHERE id=?", (interest_id,)))
        self.assertNotIn(interest_id, observer.mind()["interests"].all)


    def test_central_search_respects_redactions_and_true_delete_clears_marker(self):
        from dhriti.data_hub import DataHub
        from dhriti.redact import Redactions

        secret = "sensitive-redaction-needle"
        entry_id = "trail-entry-redaction-needle"
        item_id = self.r.item(
            secret, "search", "Google search", False,
            "https://www.google.com/search?q=sensitive-redaction-needle", entry=entry_id,
        )
        Redactions(self.home).redact(
            entry_id, surface="search", place="Google", at=self.t,
        )
        archive_dir = self.home / "backups"
        archive_dir.mkdir(exist_ok=True)
        archive = archive_dir / "dhriti-2026-11-03.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("redactions.json", json.dumps(Redactions(self.home).all()))

        found = DataHub(self.home).search(query=secret)
        rows = [row for row in found["results"] if row["kind"] == "record" and row["id"] == item_id]
        self.assertEqual(1, len(rows))
        self.assertTrue(rows[0]["redacted"])
        self.assertTrue(rows[0]["hidden"])
        self.assertEqual("Deleted Google search", rows[0]["label"])
        self.assertNotIn(secret, rows[0]["label"] + " " + rows[0]["detail"])

        removed = DataHub(self.home).delete("record", item_id)
        self.assertTrue(removed["ok"])
        self.assertFalse(Redactions(self.home).is_redacted(entry_id))
        self.assertEqual([], self.r.run("SELECT id FROM item WHERE id=?", (item_id,)))
        with zipfile.ZipFile(archive) as z:
            archived_redactions = json.loads(z.read("redactions.json").decode("utf-8"))
        self.assertNotIn(entry_id, archived_redactions)

    def test_central_search_does_not_reveal_redacted_ai_chat_question(self):
        from dhriti.data_hub import DataHub
        from dhriti.redact import Redactions

        question = "redacted saved chat question needle"
        raw_id = self.r.item(
            question, "chat", "ChatGPT", False,
            "https://chatgpt.com/c/redacted-question", entry="redacted-chat-trail-entry",
        )
        Chats(self.home, None, lambda: self.t).add(
            "redacted-chat-unit", "https://chatgpt.com/c/redacted-question",
            "ChatGPT", question,
        )
        Redactions(self.home).redact(
            "redacted-chat-trail-entry", surface="chat", place="ChatGPT", at=self.t,
        )

        found = DataHub(self.home).search(query="redacted saved chat question")
        shown = [row for row in found["results"] if row["kind"] in ("record", "chat_message")]
        self.assertGreaterEqual(len(shown), 2)
        for row in shown:
            self.assertTrue(row["redacted"])
            self.assertTrue(row["hidden"])
            self.assertNotIn(question, row["label"] + " " + row["detail"])


    def test_private_delete_clears_redaction_markers_in_memory_and_backups(self):
        from dhriti.data_hub import DataHub
        from dhriti.redact import Redactions

        item_id = self.r.item(
            "private redaction should not linger", "chat", "ChatGPT", True,
            "https://chatgpt.com/c/private-redacted", entry="private-redacted-trail-entry",
        )
        Observer(self.home, lambda: self.t).run(
            "INSERT INTO step (id,at,last,private,kind,surface,text) VALUES (?,?,?,?,?,?,?)",
            (item_id, self.t, self.t, 1, "ask", "ChatGPT", "private redaction should not linger"),
        )
        redactions = Redactions(self.home)
        redactions.redact("private-redacted-trail-entry", surface="chat", place="ChatGPT", at=self.t)

        archive_dir = self.home / "backups"
        archive_dir.mkdir(exist_ok=True)
        archive = archive_dir / "dhriti-2026-11-04.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("redactions.json", json.dumps(redactions.all()))

        DataHub(self.home).delete("private", "private")

        self.assertFalse(redactions.is_redacted("private-redacted-trail-entry"))
        with zipfile.ZipFile(archive) as z:
            archived = json.loads(z.read("redactions.json").decode("utf-8"))
        self.assertNotIn("private-redacted-trail-entry", archived)

    def test_delete_all_removes_live_and_archived_redaction_metadata(self):
        from dhriti.data_hub import DataHub
        from dhriti.redact import Redactions

        item_id = self.r.item(
            "all redactions should be cleared", "search", "Google search", False,
            "https://www.google.com/search?q=all-redactions", entry="all-delete-redaction-entry",
        )
        Redactions(self.home).redact("all-delete-redaction-entry", surface="search", place="Google", at=self.t)

        archive_dir = self.home / "backups"
        archive_dir.mkdir(exist_ok=True)
        archive = archive_dir / "dhriti-2026-11-05.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("redactions.json", json.dumps(Redactions(self.home).all()))

        DataHub(self.home).delete("all", "all")

        self.assertFalse((self.home / "redactions.json").exists())
        with zipfile.ZipFile(archive) as z:
            self.assertNotIn("redactions.json", z.namelist())


if __name__ == "__main__":
    unittest.main()
