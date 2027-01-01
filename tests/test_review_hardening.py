import http.client
import json
import pathlib
import tempfile
import unittest
from pathlib import Path

from dhriti.bridge import RECIPES, BridgeServer, BridgeState
from dhriti.discovery import DiscoveryGraph
from dhriti.event_model import classify_origin


class ReviewHardeningTests(unittest.TestCase):
    def test_pyproject_aligns_python_311(self):
        txt = pathlib.Path("pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('requires-python = ">=3.11"', txt)

    def test_max_privacy_recipe_disables_online_analysis(self):
        mp = next(r for r in RECIPES if r["id"] == "max_privacy")
        self.assertEqual(mp["set"].get("online_analysis"), "off")

    def test_event_origin_distinguishes_ads_redirects_and_searches(self):
        self.assertEqual(classify_origin(from_ad_element=True, closed_quickly_and_returned=True)[:2], ("site_generated", "dismissed"))
        self.assertEqual(classify_origin(auto_redirect=True, closed_quickly_and_returned=True)[:2], ("site_generated", "returned"))
        self.assertEqual(classify_origin(typed_query=True, dwell_secs=30)[:2], ("user_directed", "explored"))
        self.assertEqual(classify_origin(from_recommendation=True, dwell_secs=25)[:2], ("site_offered", "explored"))
        self.assertEqual(classify_origin()[:2], ("unknown", "unknown"))

    def test_discovery_graph_separates_observed_and_inferred_and_ignores_ads(self):
        g = DiscoveryGraph()
        g.add_observation("a", "Artist A", tags=("common", "rare_motif", "ink"), origin="user_directed", session_id="s1")
        g.add_observation("ad", "Popup Ad", tags=("common",), origin="site_generated", session_id="s1", from_node="a")
        g.add_observation("b", "Artist B", tags=("common", "rare_motif"), origin="user_directed", session_id="s2")
        g.add_observation("c", "Page C", tags=("common",), origin="user_followed", session_id="s3")

        # Ad navigation must NOT pollute observed navigational edges
        obs_edges = [e for e in g.edges if e.layer == "observed"]
        self.assertEqual(len(obs_edges), 0)

        inferred = g.infer_shared_connections(min_idf_score=1.0)
        self.assertTrue(any({e.src, e.dst} == {"a", "b"} and e.relation == "convergent" and e.layer == "inferred" for e in inferred))

    def test_bridge_event_acks_dedup_and_foreign_origin_and_get_shutdown(self):
        received = []
        with tempfile.TemporaryDirectory() as tmp:
            srv = BridgeServer(
                host="127.0.0.1",
                port=0,
                token="test-tok-123",
                state=BridgeState(),
                ledger=None,
                home=Path(tmp),
                on_event=lambda _l, e: received.append(e),
            )
            srv.start()
            port = srv.port_bound
            try:
                # 1. All 180 events ingested & acknowledged (no silent drop at 100!)
                batch = [{"event_id": f"ev-{i}", "url": f"https://example.com/{i}"} for i in range(180)]
                conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
                conn.request("POST", "/events", body=json.dumps({"events": batch}),
                             headers={"Content-Type": "application/json", "X-Dhriti-Token": "test-tok-123"})
                r = conn.getresponse()
                body = json.loads(r.read())
                conn.close()
                self.assertEqual(r.status, 200)
                self.assertEqual(body["ingested"], 180)
                self.assertEqual(len(body["acked"]), 180)
                self.assertEqual(body["duplicates"], 0)

                # 2. Retry is idempotent: 0 re-ingested, 180 duplicates, all 180 acked
                conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
                conn.request("POST", "/events", body=json.dumps({"events": batch}),
                             headers={"Content-Type": "application/json", "X-Dhriti-Token": "test-tok-123"})
                r = conn.getresponse()
                body2 = json.loads(r.read())
                conn.close()
                self.assertEqual(body2["ingested"], 0)
                self.assertEqual(body2["duplicates"], 180)
                self.assertEqual(len(received), 180)

                # 3. GET shutdown is refused (405 Method Not Allowed)
                for p in ("/api/daemon/stop", "/api/system/shutdown"):
                    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
                    conn.request("GET", p, headers={"X-Dhriti-Token": "test-tok-123"})
                    r = conn.getresponse()
                    r.read()
                    conn.close()
                    self.assertEqual(r.status, 405, f"GET {p} should return 405")

                # 4. Foreign Origin is refused on state-changing & exempted routes
                for p in ("/api/gallery/upload", "/api/gallery/delete", "/break-glass/emergency",
                          "/pivot/declare", "/api/safe_anchor", "/api/daemon/stop", "/events"):
                    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
                    conn.request("POST", p, body="{}", headers={
                        "Content-Type": "application/json",
                        "Origin": "https://evil.example",
                        "X-Dhriti-Token": "test-tok-123",
                    })
                    r = conn.getresponse()
                    r.read()
                    conn.close()
                    self.assertIn(r.status, (401, 403), f"Foreign Origin on {p} must be refused, got {r.status}")
            finally:
                srv.stop()


if __name__ == "__main__":
    unittest.main()
