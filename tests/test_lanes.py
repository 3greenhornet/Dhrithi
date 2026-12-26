"""Tests for dhriti/lanes.py (4-lane interleaved thread router)."""
import unittest

from dhriti.lanes import LaneEvent, LaneRouter

DSA = (1.0, 0.0, 0.0, 0.0, 0.0)
EXAM = (0.0, 1.0, 0.0, 0.0, 0.0)
MUSIC = (0.0, 0.0, 1.0, 0.0, 0.0)
SHOP = (0.0, 0.0, 0.0, 1.0, 0.0)
CHORE = (0.0, 0.0, 0.0, 0.0, 1.0)


class TestLaneRouter(unittest.TestCase):
    def test_interleaved_a_b_a_returns_to_lane_a_without_jump(self):
        r = LaneRouter()
        a1 = r.route(LaneEvent("a1", at=0, tab_id="tA", domain="leetcode.com", vec=DSA, dwell_s=300))
        b1 = r.route(LaneEvent("b1", at=300, tab_id="tB", domain="exam.edu", vec=EXAM, dwell_s=60))
        a2 = r.route(LaneEvent("a2", at=360, tab_id="tA", domain="leetcode.com", vec=DSA, dwell_s=240))
        self.assertEqual(a1.lane_id, a2.lane_id)
        self.assertNotEqual(a1.lane_id, b1.lane_id)
        self.assertEqual(a2.action, "switch")
        self.assertFalse(a2.pinball)

    def test_dual_purpose_tab_breaks_lock_on_unrelated_fresh_search(self):
        r = LaneRouter()
        a1 = r.route(LaneEvent("a1", at=0, tab_id="t1", domain="google.com", vec=DSA, dwell_s=600))
        b1 = r.route(LaneEvent("b1", at=60, tab_id="t1", domain="google.com", vec=EXAM, fresh_search=True, dwell_s=30))
        self.assertNotEqual(a1.lane_id, b1.lane_id)
        # Lane A's frozen prototype stays purely DSA
        self.assertEqual(r.lanes[a1.lane_id].prototype, [1.0, 0.0, 0.0, 0.0, 0.0])

    def test_eviction_keeps_deep_paused_task_over_quick_chore(self):
        r = LaneRouter(max_lanes=4)
        dsa = r.route(LaneEvent("a1", at=0, tab_id="tA", vec=DSA, dwell_s=1800))
        r.route(LaneEvent("a2", at=60, tab_id="tA", vec=DSA, dwell_s=600))
        r.route(LaneEvent("b1", at=120, tab_id="tB", vec=EXAM, dwell_s=10))
        r.route(LaneEvent("c1", at=130, tab_id="tC", vec=MUSIC, dwell_s=10))
        r.route(LaneEvent("d1", at=140, tab_id="tD", vec=SHOP, dwell_s=10))
        # 5th thread arrives -> deep DSA lane must survive!
        r.route(LaneEvent("e1", at=150, tab_id="tE", vec=CHORE, dwell_s=10))
        self.assertIn(dsa.lane_id, r.lanes)
        self.assertEqual(len(r.lanes), 4)

    def test_closed_lane_rehydrates_by_tab_id_within_reach(self):
        r = LaneRouter(max_lanes=2)
        dsa = r.route(LaneEvent("a1", at=0, tab_id="tA", vec=DSA, dwell_s=10))
        r.route(LaneEvent("b1", at=60, tab_id="tB", vec=EXAM, dwell_s=100))
        r.route(LaneEvent("c1", at=120, tab_id="tC", vec=MUSIC, dwell_s=100))
        self.assertNotIn(dsa.lane_id, r.lanes)
        back = r.route(LaneEvent("a2", at=300, tab_id="tA", vec=DSA, dwell_s=60))
        self.assertEqual(back.lane_id, dsa.lane_id)
        self.assertEqual(back.action, "rehydrate")

    def test_rapid_pinball_across_three_lanes_sets_flag(self):
        r = LaneRouter()
        r.route(LaneEvent("a1", at=0, tab_id="tA", vec=DSA))
        r.route(LaneEvent("b1", at=15, tab_id="tB", vec=EXAM))
        r.route(LaneEvent("c1", at=30, tab_id="tC", vec=MUSIC))
        r.route(LaneEvent("a2", at=45, tab_id="tA", vec=DSA))
        last = r.route(LaneEvent("b2", at=60, tab_id="tB", vec=EXAM))
        self.assertTrue(last.pinball)


if __name__ == "__main__":
    unittest.main()
