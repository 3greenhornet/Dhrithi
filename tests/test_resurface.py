"""Tests for dhriti/resurface.py (FSRS + seed-bank stagger + Thompson + MMR)."""
import random
import unittest

from dhriti.resurface import (
    ResurfaceConfig,
    ShelfStats,
    VideoMemory,
    pick_slots,
    retrievability,
    stagger_batch_stability,
    update_memory,
)


class TestResurface(unittest.TestCase):
    def test_fsrs_power_law_equals_90_percent_at_stability(self):
        self.assertAlmostEqual(retrievability(3.0, 3.0), 0.90, places=5)
        self.assertAlmostEqual(retrievability(7.0, 7.0), 0.90, places=5)

    def test_ignored_twice_doubles_stability_and_mutes(self):
        m = VideoMemory("v1", "coding", "ch1", last_seen_days=0.0, stability_days=3.0)
        update_memory(m, "ignored", now_days=10.0)
        self.assertFalse(m.muted)
        self.assertGreater(m.stability_days, 5.0)
        update_memory(m, "ignored", now_days=25.0)
        self.assertTrue(m.muted)

    def test_seed_bank_staggers_batch_saves(self):
        stabilities = [stagger_batch_stability(3.0, i, watch_rate=0.35) for i in range(6)]
        self.assertEqual(stabilities[0], 3.0)
        self.assertGreater(stabilities[-1], stabilities[0])

    def test_picks_context_slots_plus_distinct_shelf_gem_no_duplicate_channel(self):
        items = [
            VideoMemory("c1", "coding", "chA", last_seen_days=0, stability_days=3, context_score=0.90, vec=(1, 0, 0)),
            VideoMemory("c2", "coding", "chA", last_seen_days=0, stability_days=3, context_score=0.88, vec=(1, 0, 0)),
            VideoMemory("c3", "coding", "chB", last_seen_days=0, stability_days=3, context_score=0.80, vec=(0, 1, 0)),
            VideoMemory("new", "coding", "chC", last_seen_days=14.9, stability_days=3, context_score=0.95, vec=(0, 0, 1)),
            VideoMemory("gem", "music", "chD", last_seen_days=0, stability_days=3, context_score=0.05, vec=(0, 0, 1)),
        ]
        picked = pick_slots(items, now_days=15.0, cfg=ResurfaceConfig(context_slots=2, gem_slots=1), rng=random.Random(42))
        ids = [p.item_id for p in picked]
        self.assertIn("c1", ids)
        self.assertNotIn("c2", ids)   # same channel blocked
        self.assertIn("c3", ids)
        self.assertNotIn("new", ids)  # R ~ 1.0, brand new stays tucked away
        self.assertEqual(ids[-1], "gem")  # distinct shelf quiet forgotten gem


if __name__ == "__main__":
    unittest.main()
