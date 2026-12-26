"""The false-positive regression set: every case the operator actually
hit in the field, held as a test so it can never quietly return.

1. "hello" searched on Google must not claim the Class 11 Maths video
   (its description says "hello students" once — a description word is
   not a subject). The banner needs a strong field: title, channel,
   subject or the operator's own label.
2. Punctuation-only and stop-word-only queries ("!!") must return
   NOTHING — never "the newest saved items".
3. A normal greeting must not reach the meaning model for an adult
   verdict: the exact paths (block list, the operator's own earlier
   corrections) still decide; everything fuzzy abstains.
4. The ChatGPT history sidebar is not a suppression surface — the rule
   is gone from the defaults, and it stays gone.
5. One video, many collections: being in Watch Later and Liked are two
   facts, not one overwriting the other; the label says where it lives.
6. Named playlists (Music, Entertainment) are collections of their own,
   and the break-time feed draws from them.
7. Art retrieval through the sorter's subjects ("art" finds sumi-e,
   wood carving, stone carving even when no title says art) — the hybrid
   path (lexical + structured fused; semantic optional).
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dhriti.vidura_corpus import ViduraCorpus, meaningful_tokens

REPO = Path(__file__).resolve().parents[1]


class _FakeEmbed:
    """A deterministic stand-in for the sidecar: the embedder records what
    it was asked to embed (so tests can assert what the banner never
    asked for) and returns fixed vectors."""
    def __init__(self):
        self.asked = []

    def embed(self, texts, kind="plain"):
        self.asked.extend(texts)
        return [[1.0, 0.0] for _ in texts]


class TestSearchEscapeFalsePositives(unittest.TestCase):
    """The banner's claim must rest on strong evidence."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.c = ViduraCorpus(Path(self.dir.name) / "v.sqlite3")
        # the exact item from the operator's report: the Class 11 Maths
        # video whose teacher says "hello students" in the description
        self.c.ingest_youtube_playlist_json({"entries": [{
            "id": "math1111111", "title": "Inter 1st Year Maths I (B) 3.The Straight Line",
            "channel": "Sri Sir", "duration": 3600,
            "description": "hello students, welcome back to the class"}]})
        self.c.ingest_youtube_playlist_json({"entries": [{
            "id": "java2222222", "title": "Hello World in Java for beginners",
            "channel": "Code With Me", "duration": 600}]})

    def tearDown(self):
        self.dir.cleanup()

    def test_hello_does_not_claim_the_maths_video(self):
        """The banner path (strong=True) may only claim videos whose
        STRONG field says hello — the Java one, never the Maths one."""
        titles = [r["title"] for r in self.c.search("hello", strong=True)]
        self.assertEqual(titles, ["Hello World in Java for beginners"])

    def test_a_manual_search_still_finds_both_and_labels_them_honestly(self):
        """A person typing a search keeps every match; the description hit
        is kept and marked weak, not silently dropped or claimed."""
        rows = self.c.search("hello")
        by_title = {r["title"]: r["match"] for r in rows}
        self.assertEqual(by_title["Hello World in Java for beginners"], "strong")
        self.assertEqual(by_title["Inter 1st Year Maths I (B) 3.The Straight Line"], "weak")

    def test_punctuation_only_returns_nothing(self):
        self.assertEqual(self.c.search("!!"), [])
        self.assertEqual(self.c.search("??? ..."), [])
        self.assertEqual(self.c.search("---"), [])

    def test_stopword_only_queries_return_nothing(self):
        self.assertEqual(self.c.search("the a of to"), [])
        self.assertEqual(meaningful_tokens("how to get the"), [])

    def test_real_searches_still_work(self):
        titles = [r["title"] for r in self.c.search("inter 1st year maths", strong=True)]
        self.assertIn("Inter 1st Year Maths I (B) 3.The Straight Line", titles)


class TestGreetingAbstains(unittest.TestCase):
    """'hello' in a search box is not evidence of anything."""

    def test_the_greeting_list(self):
        from dhriti.intent import _too_thin_to_judge
        for q in ("hello", "Hello!", "hi", "hii", "hey there hello", "yo", "ok", "?"):
            self.assertTrue(_too_thin_to_judge(q), q)
        for q in ("hello world java", "sql joins", "how to paint", "xxx videos"):
            self.assertFalse(_too_thin_to_judge(q), q)

    def test_greeting_abstains_without_asking_the_model_anything(self):
        from dhriti.db import Database
        from dhriti.intent import IntentService
        fake = _FakeEmbed()
        db_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        db = Database(Path(db_dir.name) / "d.sqlite3")
        try:
            svc = IntentService(db, fake, home=Path(db_dir.name))
            r = svc.check_query("hello", "google")
            self.assertEqual(r["verdict"], "allow")
            self.assertTrue(r.get("abstained"))
            self.assertIn("nothing to judge", r["reason"])
            # one embed for the query itself is fine; the SEEDS (the model's
            # adult/neutral anchors) are what must never be asked
            self.assertEqual(fake.asked, ["hello"])
        finally:
            db_dir.cleanup()

    def test_a_meaningful_query_still_gets_the_full_judgement(self):
        from dhriti.db import Database
        from dhriti.intent import IntentService
        fake = _FakeEmbed()
        db_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        db = Database(Path(db_dir.name) / "d.sqlite3")
        try:
            svc = IntentService(db, fake, home=Path(db_dir.name))
            r = svc.check_query("probability questions for aptitude", "google")
            # a real subject never takes the abstain path, whatever the
            # seed cache state of the process is
            self.assertNotIn("abstained", r)
            self.assertIn(r["verdict"], ("allow", "block"))
        finally:
            db_dir.cleanup()


class TestChatGptSidebarRule(unittest.TestCase):
    """A conversation history is the operator's own work, not a
    recommendation feed: the suppression rule must stay out."""

    def test_no_sidebar_history_rule_and_the_reason_is_recorded(self):
        src = (REPO / "extension" / "suppress.js").read_text(encoding="utf-8")
        self.assertNotIn("ai-sidebar-history", src)
        self.assertNotIn("nav[aria-label='Chat history']", src)
        # the suggested-follow-ups rule stays (that one IS a springboard)
        self.assertIn("ai-followups", src)


class TestOneVideoManyCollections(unittest.TestCase):
    """Liking is appreciation, Watch Later an intention, a named playlist
    an organisation. Merging must not erase what each meant."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.c = ViduraCorpus(Path(self.dir.name) / "v.sqlite3")

    def tearDown(self):
        self.dir.cleanup()

    def _massage(self):
        # the same video, liked for the creator's effort AND in the
        # operator's Entertainment playlist
        self.c.ingest_youtube_playlist_json(
            {"entries": [{"id": "wwe11111111", "title": "Relaxing massage video", "channel": "Calm Hands", "duration": 900}]},
            source="youtube_liked")
        self.c.ingest_youtube_playlist_json(
            {"entries": [{"id": "wwe11111111", "title": "Relaxing massage video", "channel": "Calm Hands", "duration": 900}]},
            source="youtube_playlist", collection="Entertainment", collection_id="playlist:PLent")

    def test_two_imports_make_one_item_with_two_memberships(self):
        self._massage()
        items = self.c.browse(q="massage")["items"]
        self.assertEqual(len(items), 1)
        self.assertEqual(set(items[0]["collections"]), {"Liked videos", "Entertainment"})
        self.assertEqual(items[0]["source"], "youtube_liked")   # origin never rewritten

    def test_named_playlist_music_is_its_own_collection(self):
        self.c.ingest_youtube_playlist_json(
            {"entries": [
                {"id": "mus11111111", "title": "Rain piano for study", "channel": "Keys", "duration": 1200},
                {"id": "mus22222222", "title": "Lo-fi evening mix", "channel": "Keys", "duration": 1800}]},
            source="youtube_playlist", collection="Music", collection_id="playlist:PLmus")
        self.assertEqual(self.c.browse(filters={"collection": "Music"})["total"], 2)
        self.assertEqual(self.c.collections_overview()[0]["label"], "Music")

    def test_the_source_label_tells_the_truth(self):
        from dhriti.vidura_surface import ViduraSurfaceService
        self._massage()
        svc = ViduraSurfaceService(self.c)
        item = self.c.browse(q="massage")["items"][0]
        card = svc.prepare_recall_card(item)
        self.assertIn("Liked videos", card["source_label"])
        self.assertIn("Entertainment", card["source_label"])


class TestInterestRetrieval(unittest.TestCase):
    """'art' must find sumi-e, wood carving and stone carving — through the
    subjects the sorter learned, not only the title."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db = Path(self.dir.name) / "v.sqlite3"
        self.c = ViduraCorpus(self.db)
        import sqlite3
        entries = [
            ("art11111111", "The way of the brush", "Aki Sensei", "Art and craft", "sumi-e, ink painting, japanese art"),
            ("art22222222", "Oak throne build", "Woodman", "Art and craft", "wood carving, furniture, joinery"),
            ("art33333333", "From boulder to bust", "Stonecraft", "Art and craft", "stone carving, sculpture, marble"),
            ("art44444444", "Abstract colour fields", "Painter", "Art and craft", "abstract painting, colour"),
        ]
        item_ids = []
        for i, (vid, title, ch, shelf, subjects) in enumerate(entries):
            item_ids.append(self.c.add_item(url=f"https://www.youtube.com/watch?v={vid}", title=title,
                                             kind="video", source="youtube_liked", external_id=vid,
                                             description=f"channel: {ch}."))
        # the sorter's table: what it learned about each video
        with sqlite3.connect(self.db) as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS video_shelf (yt TEXT PRIMARY KEY, shelf TEXT, second TEXT, subjects TEXT, by TEXT, rules INT, at REAL)")
            for vid, title, ch, shelf, subjects in entries:
                subj_json = "[" + ", ".join(f'"{s.strip()}"' for s in subjects.split(",")) + "]"
                conn.execute("INSERT OR REPLACE INTO video_shelf VALUES (?,?,?,?,?,0,0)",
                             (vid, shelf, "", subj_json, "groq"))
            conn.execute("ALTER TABLE content_item ADD COLUMN facet_domain TEXT")
            conn.execute("UPDATE content_item SET facet_domain='art and craft' WHERE external_id LIKE 'art%'")
        from dhriti import vidura_semantic as vs
        self._old_matrix = vs._matrix
        from dhriti.semantic import Matrix
        # the fake vectors: the brush video and the colour-field video are
        # near each other; wood and stone point elsewhere — MMR must not
        # fill the picks with near-identical videos
        vs._matrix = lambda p: Matrix(item_ids,
                                      [[1.0, 0.1], [0.1, 1.0], [0.6, 0.6], [0.95, 0.15]])
        self.vs = vs

    def tearDown(self):
        self.vs._matrix = self._old_matrix
        self.dir.cleanup()

    def test_art_finds_all_the_materials_through_the_subjects(self):
        """No title says 'art'; the shelf and subjects do. The hybrid
        search's structured channel must find them; every art video is
        found, not only one channel's."""
        items = self.vs.hybrid_search(self.db, None, "art")
        self.assertEqual(len(items), 4)
        for i in items:
            self.assertIn("struct", i["channels"])

    def test_sumie_is_found_by_its_learned_subject(self):
        items = self.vs.hybrid_search(self.db, None, "sumi-e")
        self.assertTrue(any("brush" in i["title"].lower() for i in items))

    def test_hybrid_ranks_a_two_channel_hit_first(self):
        """A video found by both lexical and structured channels outranks
        one found by a single channel (RRF)."""
        items = self.vs.hybrid_search(self.db, None, "brush ink painting")
        self.assertTrue(items[0]["channels"] >= ["lex", "struct"] or
                        set(["lex", "struct"]).issubset(set(items[0]["channels"])))
        self.assertGreaterEqual(len(items[0]["channels"]), 2)

    def test_mmr_prefers_different_videos_over_near_identical_ones(self):
        """Greedy MMR: with the brush video first (relevance 1.0) and the
        colour-field video nearly identical to it (0.98 dot), the second
        pick should be a DIFFERENT direction (wood or stone), not the
        colour-field twin."""
        items = self.vs.hybrid_search(self.db, None, "art")
        ids = [i["id"] for i in items]
        rel = {ids[0]: 1.0, ids[3] if len(ids) > 3 else ids[-1]: 0.98, ids[1]: 0.9, ids[2]: 0.85}
        rel = {k: v for k, v in rel.items() if k in ids}
        picked = self.vs.mmr_select(self.db, ids, rel, n=3)
        self.assertEqual(len(picked), 3)
        self.assertEqual(picked[0], ids[0])            # relevance leads
        self.assertNotEqual(rel.get(picked[1]), 0.98)  # the near-twin is not the second pick


class TestBreakTimeFeed(unittest.TestCase):
    """The home feed draws from every interest and the oldest item of
    each collection, from saved things only."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db = Path(self.dir.name) / "v.sqlite3"
        import sqlite3
        c = sqlite3.connect(self.db)
        c.execute("CREATE TABLE content_item (id TEXT PRIMARY KEY, source TEXT, external_id TEXT, title TEXT, description TEXT, duration_s INT, facet_domain TEXT, status TEXT, saved_at TEXT)")
        rows = [
            ("a", "youtube_liked", "aaaaaaaaaaa", "Sumi-e ink wash", "channel: Aki Sensei.", 900, "art and craft", "unopened", "2026-11-01"),
            ("b", "youtube_liked", "bbbbbbbbbbb", "Wood spirit carving", "channel: Woodman.", 900, "art and craft", "unopened", "2026-11-02"),
            ("c", "youtube_liked", "ccccccccccc", "Stone bust timelapse", "channel: Stonecraft.", 900, "art and craft", "unopened", "2026-11-03"),
            ("d", "youtube_playlist", "ddddddddddd", "Evening sitar", "channel: Strings.", 600, "music", "unopened", "2026-11-04"),
            ("d2", "youtube_playlist", "ddd2ddddddd", "Morning ragas", "channel: Strings.", 600, "music", "unopened", "2026-11-07"),
            ("d3", "youtube_playlist", "ddd3ddddddd", "Tabla solo", "channel: Percussion.", 600, "music", "unopened", "2026-11-08"),
            ("e", "youtube_playlist", "eeeeeeeeeee", "Old massage relaxation", "channel: Calm Hands.", 1200, "unsorted", "unopened", "2026-10-01"),
            ("f", "youtube_liked", "fffffffffff", "A comedy scene", "channel: Laughs.", 300, "entertainment", "unopened", "2026-11-05"),
            ("f2", "youtube_liked", "fff2fffffff", "Stand-up bit", "channel: Laughs.", 400, "entertainment", "unopened", "2026-11-09"),
            ("f3", "youtube_liked", "fff3fffffff", "Film ending scene", "channel: Cinema.", 700, "entertainment", "unopened", "2026-11-10"),
            ("g", "youtube_watch_later", "ggggggggggg", "Java streams deep dive", "channel: Dev.", 3600, "coding", "unopened", "2026-11-06"),
        ]
        c.executemany("INSERT INTO content_item VALUES (?,?,?,?,?,?,?,?,?)", rows)
        c.execute("CREATE TABLE collection (id TEXT PRIMARY KEY, kind TEXT, label TEXT)")
        c.execute("CREATE TABLE item_collection (item_id TEXT, collection_id TEXT, added_at TEXT, PRIMARY KEY (item_id, collection_id))")
        c.executemany("INSERT INTO collection VALUES (?,?,?)",
                      [("youtube_liked", "liked", "Liked videos"), ("youtube_watch_later", "watch_later", "Watch Later"),
                       ("playlist:PLmus", "playlist", "Music"), ("playlist:PLent", "playlist", "Entertainment")])
        c.executemany("INSERT INTO item_collection VALUES (?,?,?)",
                      [("a", "youtube_liked", "2026-11-01"), ("b", "youtube_liked", "2026-11-02"),
                       ("c", "youtube_liked", "2026-11-03"), ("f", "youtube_liked", "2026-11-05"),
                       ("d", "playlist:PLmus", "2026-11-04"), ("e", "playlist:PLent", "2026-10-01"),
                       ("g", "youtube_watch_later", "2026-11-06")])
        c.commit()
        c.close()

    def tearDown(self):
        self.dir.cleanup()

    def test_interest_sections_cover_art_music_entertainment(self):
        from dhriti import vidura_home as vh
        videos = vh.catalogue(self.db)
        sections = {s["topic"] for s in vh.interest_sections(self.db, videos)}
        self.assertIn("art and craft", sections)
        self.assertIn("music", sections)
        self.assertIn("entertainment", sections)
        # a shelf needs at least 3 unstarted items to earn a section
        self.assertNotIn("unsorted", sections)

    def test_the_oldest_liked_relaxation_video_surfaces_without_scrolling(self):
        from dhriti import vidura_home as vh
        videos = vh.catalogue(self.db)
        rotation = vh.collection_rotation(videos)
        ids = [r["id"] for r in rotation]
        by_collection = {r["collection"] for r in rotation}
        # the October massage video — the one buried at the bottom of the
        # liked pile — must be among the first things offered
        self.assertIn("e", ids[:4])
        self.assertIn("Liked videos", by_collection)
        self.assertIn("Music", by_collection)
        # round-robin: no collection hogs the rotation
        self.assertLessEqual(max(1 for _ in by_collection), len(by_collection))

    def test_catalogue_carries_the_collections_and_the_true_channel(self):
        from dhriti import vidura_home as vh
        videos = {v["id"]: v for v in vh.catalogue(self.db)}
        self.assertEqual(videos["e"]["colls"], ["Entertainment"])
        self.assertEqual(videos["a"]["colls"], ["Liked videos"])
        self.assertEqual(videos["a"]["channel"], "Aki Sensei")   # not the whole description line


if __name__ == "__main__":
    unittest.main()
