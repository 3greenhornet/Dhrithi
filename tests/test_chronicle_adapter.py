"""Tests for the Chronicle JSON-LD HTTP ingestion adapter (dhriti/adapters/chronicle.py)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from test_plumbing import DhritiTestCase

from dhriti.adapters.chronicle import ingest, map_record
from dhriti.record import Record


class TestChronicleAdapter(DhritiTestCase):
    def test_maps_chronicle_action_types(self):
        s = map_record({"@type": "SearchAction", "source": "chrome", "sourceId": "1", "query": "python generators"})
        self.assertEqual((s["kind"], s["surface"], s["text"]), ("search", "chronicle:chrome", "python generators"))
        self.assertTrue(s["entry"].startswith("chr-"))

        w = map_record({"@type": "WatchAction", "source": "youtube", "sourceId": "abc", "name": "SQL joins", "url": "https://youtu.be/abc"})
        self.assertEqual((w["kind"], w["url"]), ("video", "https://youtu.be/abc"))

        m = map_record({"@type": "ListenAction", "source": "spotify", "name": "Nuvole Bianche"})
        self.assertEqual(m["kind"], "music")

        c = map_record({"@type": "Base", "source": "claude-code", "sourceId": "s1", "text": "fix the parser"})
        self.assertEqual((c["kind"], c["surface"]), ("ask", "chronicle:claude-code"))

        o = map_record({"@type": "DigitalDocument", "source": "obsidian", "name": "System Design Notes", "url": "javascript:alert(1)"})
        self.assertEqual((o["kind"], o["url"]), ("page", ""))  # non-http URLs stripped

        self.assertIsNone(map_record({"@type": "Base", "source": "shell"}))

    def test_ingest_writes_into_record_store(self):
        res = ingest(self.home, [
            {"@type": "SearchAction", "source": "chrome", "sourceId": "42", "query": "b-tree indexing"},
            {"@type": "Base", "source": "shell"},  # empty -> skipped
        ])
        self.assertEqual((res["accepted"], res["skipped"]), (1, 1))
        rows = Record(self.home).run("SELECT surface, place, text FROM item")
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]["surface"], rows[0]["place"], rows[0]["text"]), ("search", "chronicle:chrome", "b-tree indexing"))
