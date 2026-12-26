"""Tests for dhriti/trail_decay.py (Hawkes + BCPA + TransPhylo synthesis)."""
import unittest

from dhriti.trail_decay import effective_half_life, score_link


class TestTrailDecay(unittest.TestCase):
    def test_immediate_associative_jump_is_tentative(self):
        # cobbler -> canvas shoes, 5 min later, fresh tab, sim=0.65
        d = score_link(dt_seconds=5 * 60, similarity=0.65, provenance=False)
        self.assertEqual(d.action, "tentative")
        self.assertEqual(d.sure, "maybe")
        self.assertFalse(d.echo_parent)

    def test_resumed_tab_after_3_hours_overrides_decay(self):
        # Left cobbler tab open, returned 3 h later and clicked/searched inside it
        d = score_link(dt_seconds=180 * 60, similarity=0.65, provenance=True)
        self.assertEqual(d.action, "attach")
        self.assertEqual(d.sure, "fact")
        self.assertFalse(d.echo_parent)
        self.assertIn("resumed", d.reason)

    def test_delayed_latent_echo_starts_new_root_with_ghost_link(self):
        # cobbler -> canvas shoes, 3 h later, fresh search, high similarity (0.65)
        d = score_link(dt_seconds=180 * 60, similarity=0.65, provenance=False)
        self.assertEqual(d.action, "new_root")
        self.assertTrue(d.echo_parent)
        self.assertGreater(d.p_new_root, 0.90)
        self.assertIn("echo", d.reason)

    def test_delayed_unrelated_topic_is_clean_isolated_root(self):
        # cobbler -> weather forecast, 3 h later, fresh search, low similarity (0.12)
        d = score_link(dt_seconds=180 * 60, similarity=0.12, provenance=False)
        self.assertEqual(d.action, "new_root")
        self.assertFalse(d.echo_parent)
        self.assertGreater(d.p_new_root, 0.95)

    def test_bcpa_persistence_scales_half_life(self):
        brief = effective_half_life(prior_secs=20, prior_depth=1)
        deep = effective_half_life(prior_secs=25 * 60, prior_depth=5)
        self.assertLess(brief, 22.0)
        self.assertGreater(deep, 50.0)
        # Same 30 min gap: deep thread retains more signal than a 20 s mix-up
        d_brief = score_link(dt_seconds=30 * 60, similarity=0.65, prior_secs=20, prior_depth=1)
        d_deep = score_link(dt_seconds=30 * 60, similarity=0.65, prior_secs=25 * 60, prior_depth=5)
        self.assertGreater(d_deep.decay, d_brief.decay)
        self.assertGreater(d_deep.score, d_brief.score)

    def test_context_shift_raises_immigration_probability(self):
        stay = score_link(dt_seconds=15 * 60, similarity=0.50, context_shift=False)
        wake = score_link(dt_seconds=15 * 60, similarity=0.50, context_shift=True)
        self.assertGreater(wake.p_new_root, stay.p_new_root)


if __name__ == "__main__":
    unittest.main()
