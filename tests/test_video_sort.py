"""Sorting the saved videos: what is read, what may be sent, what a correction does."""
import json
import re
import sqlite3
import tempfile
import unittest
from pathlib import Path

from dhriti import video_facts as vf
from dhriti import video_sort as vs
from dhriti import vidura_home as vh
from dhriti.vidura_corpus import ViduraCorpus

ROOT = Path(__file__).resolve().parents[1]
PAGE = ('x"playabilityStatus":{"status":"OK"},"videoDetails":{"videoId":"aaaaaaaaaaa","title":"A \\"quoted\\" lamp","lengthSeconds":"60","keywords":["lamp","wood [oak]"],"channelId":"c",'
        '"shortDescription":"How it is made.\\nhttps://shop.example"},"microformat":{"category":"Howto \\u0026 Style","ownerChannelName":"The Workshop"}')


def fact(title, **k):
    return {"title": title, "channel": k.get("channel", "Someone"), "category": k.get("category", ""), "tags": k.get("tags", []), "about": k.get("about", "")}


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(ignore_cleanup_errors=True); self.addCleanup(d.cleanup)
        self.home = Path(d.name); self.path = self.home / "vidura.sqlite3"
        self.store = ViduraCorpus(self.path)
        self.now = 1_800_000_000.0

    def save(self, n, prefix="v"):
        ids = [f"{prefix}{i:010d}" for i in range(n)]
        with sqlite3.connect(self.path) as c:
            for i, yt in enumerate(ids):
                c.execute("INSERT INTO content_item (id, kind, source, external_id, url, title, description, duration_s, saved_at, status) VALUES (?,?,?,?,?,?,?,?,?,?)",
                          ("i" + yt, "video", "youtube_liked", yt, "https://www.youtube.com/watch?v=" + yt, f"Title {i}", "channel: Someone.", 300, f"2026-12-{1 + i % 28:02d}", "unopened"))
        c.close()
        return ids

    def sorter(self, bad=lambda t: "zzlisted" in t, **k):
        k.setdefault("fetch", lambda yt: fact("Lamp " + yt))
        return vs.Sorter(self.home, self.path, bad, key="k", clock=lambda: self.now, **k)


class TestWhatYouTubeSays(unittest.TestCase):
    def test_a_page_is_read(self):
        self.assertEqual(vf.read(PAGE), {"title": 'A "quoted" lamp', "channel": "The Workshop", "category": "Howto & Style", "tags": ["lamp", "wood [oak]"], "about": "How it is made.\nhttps://shop.example"})

    def test_gone_closed_and_refused_are_three_things(self):
        self.assertEqual(vf.read('"playabilityStatus":{"status":"ERROR","reason":"Video unavailable"}'), {"gone": True})
        self.assertEqual(vf.read('"playabilityStatus":{"status":"LOGIN_REQUIRED","messages":["This is a private video"]}'), {"gone": True})
        self.assertEqual(vf.read('"playabilityStatus":{"status":"LOGIN_REQUIRED","reason":"Sign in to confirm your age"}'), {"closed": True})
        self.assertIsNone(vf.read("<html>something else</html>"))
        with self.assertRaises(vf.Refused):
            vf.read('"playabilityStatus":{"status":"LOGIN_REQUIRED","reason":"Sign in to confirm you are not a bot"}')


class TestTheAnswer(unittest.TestCase):
    def test_only_real_shelves_and_asked_numbers_count(self):
        text = 'Sure: {"videos": [{"n": 1, "shelf": "music", "second": "Film", "subjects": ["Piano", "Piano", 3, "a", "b"]}, {"n": 2, "shelf": "Everything"}, {"n": 9, "shelf": "Music"}, {"n": 3, "shelf": "Unsorted", "second": "Unsorted"}, "x"]}'
        self.assertEqual(vs.parse(text, 3), {0: {"shelf": "Music", "second": "Film", "subjects": ["Piano", "a", "b"]}, 2: {"shelf": "Unsorted", "second": None, "subjects": []}})
        for junk in ("", "no", '{"videos": 4}', "[1]"):
            self.assertEqual(vs.parse(junk, 3), {})

    def test_shop_lines_and_addresses_are_left_out(self):
        t = vs.line(fact("Lamp", about="How to turn wood.\nSubscribe for more\nmy shop https://x.example/a?b mail me@x.example"))
        self.assertIn("How to turn wood.", t)
        self.assertNotRegex(t, r"https?:|@|Subscribe")


class TestTheLibrary(Base):
    def test_waits_for_a_full_request_then_sorts(self):
        self.save(30); asked = []

        def ask(key, videos, model, examples=()):
            asked.append((model, len(videos)))
            return {i: {"shelf": "Art and craft", "second": None, "subjects": ["Lamps"]} for i in range(len(videos))}
        s = self.sorter(asker=ask)
        for _ in range(24):
            s.read_one(); s.judge()
        self.assertEqual(asked, [])
        s.read_one()
        self.assertEqual(s.judge(), 25)
        self.assertEqual(asked, [(vs.MODELS[0][0], 25)])
        for _ in range(5):
            s.read_one()
        self.now += 100
        self.assertEqual(s.judge(), 5)          # the last few do not wait for ever
        v = vh.catalogue(self.path)[0]
        self.assertEqual((v["topic"], v["by"], v["subjects"]), ("art and craft", "groq", ["Lamps"]))

    def test_a_listed_word_anywhere_is_never_sent(self):
        ids = self.save(3); sent = []
        facts = {ids[0]: fact("Fine", tags=["zzlisted"]), ids[1]: fact("Fine", about="about zzlisted"), ids[2]: fact("Fine")}

        def ask(key, videos, model, examples=()):
            sent.extend(v["yt"] for v in videos); return {0: {"shelf": "Music", "second": None, "subjects": ["zzlisted", "Harp"]}}
        s = self.sorter(fetch=facts.get, asker=ask)
        for _ in ids:
            s.read_one()
        s.judge()
        self.assertEqual(sent, [ids[2]])
        self.assertEqual({v["yt"]: v["subjects"] for v in vh.catalogue(self.path)}[ids[2]], ["Harp"])

    def test_what_was_put_by_hand_stays_and_teaches(self):
        ids = self.save(2); seen = []
        self.store.set_facet("i" + ids[0], "domain", "Devotion")

        def ask(key, videos, model, examples=()):
            seen.append((len(videos), list(examples))); return {i: {"shelf": "Comedy", "second": None, "subjects": []} for i in range(len(videos))}
        s = self.sorter(asker=ask)
        s.read_one(); s.read_one(); s.judge()
        self.assertEqual(seen, [(1, [("Title 0", "Someone", "devotion")])])
        got = {v["yt"]: (v["topic"], v["by"]) for v in vh.catalogue(self.path)}
        self.assertEqual(got, {ids[0]: ("devotion", "you"), ids[1]: ("comedy", "groq")})
        self.assertIn("by Someone -> devotion", vs.prompt([fact("x")], seen[0][1]))

    def test_youtube_saying_stop_is_obeyed_and_longer_each_time(self):
        self.save(2); calls = []

        def fetch(yt):
            calls.append(yt); raise vf.Refused("429")
        s = self.sorter(fetch=fetch)
        for wait in (vs.REST, vs.REST * 2):
            with self.assertRaises(vf.Refused):
                s.read_one()
            n = len(calls); self.now += wait - 5
            self.assertFalse(s.read_one()); self.assertEqual(len(calls), n)
            self.now += 10

    def test_an_empty_allowance_goes_to_the_next_model_and_the_day_has_an_end(self):
        self.save(25); used = []

        def ask(key, videos, model, examples=()):
            used.append(model); raise vs.Full(5000)
        s = self.sorter(asker=ask)
        for _ in range(25):
            s.read_one()
        for _ in range(5):
            s.judge()
        self.assertEqual(used, [m for m, _ in vs.MODELS])
        used.clear(); s.asker = lambda key, videos, model, examples=(): used.append(model) or {}
        for _ in range(200):
            self.now += 0; s.full.clear(); s._again.clear(); s.judge()
        self.assertEqual({m: used.count(m) for m, _ in vs.MODELS}, {m: most - 1 for m, most in vs.MODELS})

    def test_gone_videos_leave_the_feed_and_fuller_words_are_searchable(self):
        ids = self.save(2)
        lib = vs.Library(self.path)
        lib.learn(ids[0], {"gone": True}); lib.learn(ids[1], fact("Lamp", channel="The Workshop", tags=["dovetail"], about="Oak and brass."))
        (v,) = vh.catalogue(self.path)
        self.assertEqual((v["yt"], v["channel"]), (ids[1], "The Workshop"))
        self.assertEqual(self.store.browse(q="dovetail")["total"], 1)

    def test_the_laptops_guess_never_replaces_a_judgement(self):
        from dhriti.semantic import dot, normalize, to_blob
        ids = self.save(2); names = list(vs.SHELVES)
        with sqlite3.connect(self.path) as c:
            c.execute("CREATE TABLE IF NOT EXISTS item_vec (item_id TEXT PRIMARY KEY, model TEXT, vec BLOB)")
            for yt in ids:
                c.execute("INSERT INTO item_vec VALUES (?,?,?)", ("i" + yt, "m", to_blob([1.0 if n == "Food" else 0.0 for n in names])))
        c.close()
        lib = vs.Library(self.path); lib.put({ids[0]: {"shelf": "Music", "second": None, "subjects": []}}, "groq")
        embed = lambda texts, kind: [[1.0 if i == j else 0.0 for j in range(len(names))] for i in range(len(texts))]
        self.assertEqual(lib.guess(embed, dot, normalize), 1)
        self.assertEqual({v["yt"]: (v["topic"], v["by"]) for v in vh.catalogue(self.path)}, {ids[0]: ("music", "groq"), ids[1]: ("food", "laptop")})
        self.assertEqual(lib.guess(embed, dot, normalize), 0)

    def test_a_laptop_that_is_not_sure_says_unsorted(self):
        from dhriti.semantic import dot, normalize, to_blob
        (yt,) = self.save(1); names = list(vs.SHELVES)
        with sqlite3.connect(self.path) as c:
            c.execute("CREATE TABLE IF NOT EXISTS item_vec (item_id TEXT PRIMARY KEY, model TEXT, vec BLOB)")
            c.execute("INSERT INTO item_vec VALUES (?,?,?)", ("i" + yt, "m", to_blob(normalize([1.0 if n == "Food" else 0.98 if n == "Music" else 0.0 for n in names]))))
        c.close()
        vs.Library(self.path).guess(lambda texts, kind: [[1.0 if i == j else 0.0 for j in range(len(names))] for i in range(len(texts))], dot, normalize)
        self.assertEqual(vh.catalogue(self.path)[0]["topic"], "unsorted")


class TestOnlyWithTheSwitch(unittest.TestCase):
    def test_titles_go_to_one_service_and_only_when_agreed(self):
        self.assertIn('k != "GROQ_API_KEY"', (ROOT / "dhriti/vidura_home.py").read_text(encoding="utf-8"))
        bridge = (ROOT / "dhriti/bridge.py").read_text(encoding="utf-8")
        self.assertRegex(bridge, r'vh\.ask_groups\(env, g, v\)\) if .*"library_sort", "off"\) == "on"')
        src = (ROOT / "dhriti/video_sort.py").read_text(encoding="utf-8")
        self.assertEqual(set(re.findall(r"https://([\w.]+)/", src)), {"api.groq.com"})


if __name__ == "__main__":
    unittest.main()
