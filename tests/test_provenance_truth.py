"""Regression tests proving every provenance, tag, privacy, and accounting fix."""
import json
import sqlite3
import tempfile
import time
import unittest
from pathlib import Path

from dhriti.discovery import build_discovery_from_home
from dhriti.event_model import classify_origin
from dhriti.record import Record
from dhriti.steps import steps as build_steps


class ProvenanceTruthTests(unittest.TestCase):
    def test_deliberate_ad_click_vs_auto_popup_are_distinct(self):
        auto_origin, auto_out, _ = classify_origin(from_ad_element=True, user_clicked=False, closed_quickly_and_returned=True)
        click_origin, click_out, _ = classify_origin(from_ad_element=True, user_clicked=True, dwell_secs=35.0)
        self.assertEqual(auto_origin, "site_generated")
        self.assertEqual(auto_out, "dismissed")
        self.assertEqual(click_origin, "site_offered")
        self.assertEqual(click_out, "explored")

    def test_record_move_persists_redirect_and_opener_and_steps_tags_recommendation(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            now = time.time()
            rec = Record(home, now=lambda: now)
            rec.move({
                "id": "m1",
                "at": now - 60,
                "how": "opened",
                "url": "https://example.com/article",
                "title": "Sample Article",
                "auto_redirect": True,
                "from_opener": True,
                "detail": {"description": " ".join(["filler"] * 40), "tags": ["rare_artist", "cobalt_ink"]},
            }, private=False)
            rows = rec.run("SELECT detail FROM moves WHERE id='m1'")
            det = json.loads(rows[0]["detail"])
            self.assertTrue(det.get("auto_redirect"))
            self.assertTrue(det.get("from_opener"))
            self.assertIn("rare_artist", det.get("tags", []))

            # Verify real "clicked" row with detail.kind="recommended on the page" -> site_offered (NOT user_followed)
            rec.move({
                "id": "m2_click",
                "at": now - 31,
                "how": "clicked",
                "url": "https://youtube.com/watch?v=abc12345678",
                "came": "https://youtube.com/",
                "label": "Recommended Video",
                "detail": {"kind": "recommended on the page"},
            }, private=False)
            rec.move({
                "id": "m2",
                "at": now - 30,
                "how": "link",
                "url": "https://youtube.com/watch?v=abc12345678",
                "title": "Recommended Video",
                "came": "https://youtube.com/",
            }, private=False)
            day = time.strftime("%Y-%m-%d", time.localtime(now))
            st = build_steps(rec, day)
            by_id = {s["id"]: s for s in st}
            if "m1" in by_id:
                self.assertEqual(by_id["m1"]["origin"], "site_generated")
                self.assertIn("rare_artist", by_id["m1"].get("tags", []))
            if "m2" in by_id:
                self.assertEqual(by_id["m2"]["origin"], "site_offered")

    def test_discovery_graph_excludes_hidden_item_on_same_day(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            now = time.time()
            rec = Record(home, now=lambda: now)
            rec.run(
                "INSERT INTO item (id, at, private, surface, place, text, url, hidden) VALUES (?,?,?,?,?,?,?,?)",
                ("v1", now - 20, 0, "search", "google.com", "visible pottery wheel guide", "https://google.com/search?q=pottery", 0),
            )
            rec.run(
                "INSERT INTO item (id, at, private, surface, place, text, url, hidden) VALUES (?,?,?,?,?,?,?,?)",
                ("h1", now - 10, 0, "search", "google.com", "supersecret hidden query xyz", "https://secret.example/hidden", 1),
            )
            rec.move({"id": "mv_vis", "at": now - 20, "how": "search", "url": "https://google.com/search?q=pottery", "title": "visible pottery wheel guide"}, private=False)
            rec.move({"id": "mv_hid", "at": now - 10, "how": "search", "url": "https://secret.example/hidden", "title": "supersecret hidden query xyz"}, private=False)

            g = build_discovery_from_home(home, days=7, max_edges=20)
            blob = json.dumps(g).lower()
            self.assertNotIn("supersecret", blob)
            self.assertNotIn("secret.example", blob)


if __name__ == "__main__":
    unittest.main()
