"""Tests for upgraded dhriti/trail_decay.py (multi-parent Hawkes, no-table, provenance tiers, hub/tie guards)."""
import unittest

from dhriti.trail_decay import CandidateNode, effective_half_life, rank_candidates, score_link


class TestTrailDecay(unittest.TestCase):
    def test_immediate_associative_jump_is_tentative(self):
        d = score_link(dt_seconds=5 * 60, similarity=0.65, provenance=False)
        self.assertEqual(d.action, "tentative")
        self.assertEqual(d.sure, "maybe")
        self.assertFalse(d.echo_parent)

    def test_resumed_click_after_3_hours_overrides_decay(self):
        d = score_link(dt_seconds=180 * 60, similarity=0.65, provenance_kind="click")
        self.assertEqual(d.action, "attach")
        self.assertEqual(d.sure, "fact")
        self.assertFalse(d.echo_parent)

    def test_idle_tab_reuse_after_3_hours_is_downgraded(self):
        d = score_link(dt_seconds=180 * 60, similarity=0.20, provenance_kind="tab_reuse", context_shift=True)
        self.assertEqual(d.action, "tentative")
        self.assertEqual(d.sure, "maybe")
        self.assertIn("idle tab", d.reason)

    def test_delayed_latent_echo_starts_new_root_with_ghost_link(self):
        d = score_link(dt_seconds=180 * 60, similarity=0.65, provenance=False)
        self.assertEqual(d.action, "new_root")
        self.assertTrue(d.echo_parent)
        self.assertGreater(d.p_new_root, 0.90)

    def test_delayed_unrelated_topic_is_clean_isolated_root(self):
        d = score_link(dt_seconds=180 * 60, similarity=0.12, provenance=False)
        self.assertEqual(d.action, "new_root")
        self.assertFalse(d.echo_parent)

    def test_bcpa_persistence_and_user_pinning(self):
        brief = effective_half_life(prior_secs=20, prior_depth=1)
        deep = effective_half_life(prior_secs=25 * 60, prior_depth=5)
        pinned = effective_half_life(prior_secs=10, prior_depth=1, user_pinned=True)
        self.assertLess(brief, 22.0)
        self.assertGreater(deep, 50.0)
        self.assertEqual(pinned, 60.0)

    def test_competing_parents_find_interleaved_cobbler(self):
        # cobbler -> YouTube (unrelated) -> canvas shoes (5 min after cobbler)
        cands = [
            CandidateNode("youtube", dt_seconds=60, similarity=0.10),
            CandidateNode("cobbler", dt_seconds=5 * 60, similarity=0.68),
        ]
        r = rank_candidates(cands)
        self.assertEqual(r.parent_id, "cobbler")
        self.assertEqual(r.action, "tentative")
        # shares + p_new_root sum to ~1.0
        total = r.p_new_root + sum(share for _, share in r.ranked)
        self.assertAlmostEqual(total, 1.0, places=2)

    def test_rejected_pair_is_zeroed_and_boosts_mu(self):
        cands = [
            CandidateNode("cobbler", dt_seconds=180 * 60, similarity=0.70),
        ]
        r_ok = rank_candidates(cands)
        r_no = rank_candidates(cands, rejected_ids={"cobbler"})
        self.assertTrue(r_ok.is_echo)
        self.assertFalse(r_no.is_echo)
        self.assertIsNone(r_no.also_id)
        self.assertEqual(r_no.p_new_root, 1.0)

    def test_echo_tie_and_hub_guard(self):
        # Two older nodes tied closely -> abstain from echo bridge
        tied = [
            CandidateNode("a", dt_seconds=180 * 60, similarity=0.64),
            CandidateNode("b", dt_seconds=190 * 60, similarity=0.62),
        ]
        r_tie = rank_candidates(tied)
        self.assertEqual(r_tie.action, "new_root")
        self.assertFalse(r_tie.is_echo)
        self.assertIsNone(r_tie.also_id)

        # Broad hub node already spawned 3 echoes -> disqualified
        hub = [CandidateNode("dict", dt_seconds=180 * 60, similarity=0.80, echo_count=3)]
        r_hub = rank_candidates(hub)
        self.assertFalse(r_hub.is_echo)


if __name__ == "__main__":
    unittest.main()
