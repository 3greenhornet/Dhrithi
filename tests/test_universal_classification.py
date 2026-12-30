import sqlite3
import tempfile
import unittest
from pathlib import Path

from dhriti.trail import OTHER, Trail, _live
from dhriti.trail_links import prompt as links_prompt
from dhriti.trail_topics import TOPICS


class _FakeClient:
    """Deterministic unit-vector embedder: maps text length/keyword to controlled vectors."""
    def __init__(self, dim=len(TOPICS)):
        self.dim = dim
        self.topics = list(TOPICS)

    def embed(self, texts, kind="plain"):
        out = []
        for t in texts:
            s = str(t).lower()
            v = [0.0] * self.dim
            # Match topic description if exact topic words appear, else spread thin
            hit = False
            for i, desc in enumerate(TOPICS.values()):
                if s == desc.lower():
                    v[i] = 1.0
                    hit = True
                    break
            if not hit:
                if "inter" in s and len(s.split()) <= 2:
                    # Simulate a mediocre 0.60 match to Sports (above NAME_FROM=0.55, below SHORT_FROM=0.68)
                    si = self.topics.index("Sports")
                    v[si] = 0.60
                    for k in range(1, 5):
                        v[(si + k) % self.dim] = 0.40
                else:
                    # Clear match to Work tasks
                    wi = self.topics.index("Work tasks")
                    v[wi] = 1.0
            out.append(v)
        return out


class UniversalClassificationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.now = 1_700_000_000.0
        self.tr = Trail(self.home, client=_FakeClient(), now=lambda: self.now)

    def tearDown(self):
        self.tmp.cleanup()

    def test_links_prompt_includes_topic_when_provided(self):
        p = links_prompt([], [{"n": 1, "text": "Inter", "kind": "search"}], {}, topics=["Design", "Sports"])
        self.assertIn('"topic"', p)
        self.assertIn('"Design"', p)
        self.assertIn("Other topic", p)

    def test_short_ambiguous_query_abstains_instead_of_guessing_sports(self):
        res = self.tr.add("Inter", surface="search", place="google.com")
        self.assertEqual(res["entry"]["topic"], OTHER)

    def test_chat_prompt_deduplicates_within_window_even_with_intervening_search(self):
        r1 = self.tr.add("Explain my belief system architecture", surface="chat", place="chatgpt.com")
        self.now += 20
        self.tr.add("Some unrelated search query here", surface="search", place="google.com")
        self.now += 20
        r2 = self.tr.add("Explain my belief system architecture", surface="chat", place="chatgpt.com")
        self.assertEqual(r1["entry"]["id"], r2["entry"]["id"])

    def test_llm_topic_replaces_embedding_and_syncs_screen_sqlite(self):
        # Create screen.sqlite3 with a span pointing to the new trail entry
        r = self.tr.add("Inter", surface="search", place="google.com", online=True)
        eid = r["entry"]["id"]
        sp = self.home / "screen.sqlite3"
        c = sqlite3.connect(sp)
        c.execute("CREATE TABLE span (id INTEGER PRIMARY KEY, start REAL, end REAL, app TEXT, site TEXT, topic TEXT, entry TEXT, kind TEXT)")
        c.execute("INSERT INTO span (start, end, app, site, topic, entry, kind) VALUES (1, 10, 'Brave', 'google.com', 'Sports', ?, 'know')", (eid,))
        c.commit()
        c.close()

        self.tr.link_waiting(lambda p: [{"n": 1, "parent": 0, "sure": "high", "label": "Inter font", "topic": "Design", "domain": "Design & Media", "project": "Typography system"}])
        updated = self.tr._get(eid, False)
        self.assertEqual(updated["topic"], "Design")
        self.assertEqual(updated["domain"], "Design & Media")
        self.assertEqual(updated["project"], "Typography system")
        self.assertTrue(_live[eid].get("llm_topic"))

        c = sqlite3.connect(sp)
        span_topic = c.execute("SELECT topic FROM span WHERE entry=?", (eid,)).fetchone()[0]
        c.close()
        self.assertEqual(span_topic, "Design")

    def test_links_prompt_includes_open_project_and_metaphor_rule(self):
        p = links_prompt([], [{"n": 1, "text": "Butler shoe repair metaphor", "kind": "asked an AI"}], {},
                         topics=["Home and repair", "AI tools"], domains=["Software & AI", "Personal & Life"])
        self.assertIn('"domain"', p)
        self.assertIn('"project"', p)
        self.assertIn("metaphor", p.lower())


if __name__ == "__main__":
    unittest.main()
