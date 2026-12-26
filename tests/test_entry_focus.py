"""Tests for dhriti/entry_focus.py (short-query Rocchio + long-paste splitting)."""
import unittest

from dhriti.entry_focus import directional_overlap, expand_short_query, partition_entry


class TestEntryFocus(unittest.TestCase):
    def test_short_query_expands_from_local_context(self):
        ctx = [
            "Spring Boot dependency injection bean controller",
            "Java Spring Boot REST API tutorial",
        ]
        r = expand_short_query("Spring", ctx)
        self.assertFalse(r.abstain)
        self.assertIn("boot", r.expanded_terms)

    def test_short_query_subtracts_rejected_context(self):
        ctx = ["Spring Boot Java controller", "Spring garden flowers planting"]
        rej = ["garden flowers planting"]
        r = expand_short_query("Spring", ctx, rejected_docs=rej)
        self.assertFalse(r.abstain)
        self.assertIn("boot", r.expanded_terms)
        self.assertNotIn("flowers", r.expanded_terms)

    def test_short_query_abstains_on_cold_empty_context(self):
        r = expand_short_query("Apple", ["linear algebra eigenvalues", "java interview prep"])
        self.assertTrue(r.abstain)
        self.assertEqual(r.expanded_terms, ())

    def test_short_query_abstains_on_disjoint_tie(self):
        ctx = [
            "Apple pie baking cinnamon crust",
            "Apple Swift iOS Xcode app",
        ]
        r = expand_short_query("Apple", ctx)
        self.assertTrue(r.abstain)

    def test_long_pasted_entry_separates_quote_from_live_question(self):
        pasted = (
            "> " + " ".join(["hawkes process seismology background immigration rate"] * 8) + "\n\n"
            "> " + " ".join(["epidemiology transphylo unobserved bridge host"] * 8) + "\n\n"
            "Can we synthesize this cleanly without bloating the repo?"
        )
        p = partition_entry(pasted)
        self.assertEqual(p.mode, "long")
        self.assertIn("synthesize", p.live_ask.lower())
        self.assertGreaterEqual(len(p.reference_blocks), 1)
        self.assertNotIn("seismology", p.live_ask.lower())

    def test_directional_overlap_distinguishes_narrow_vs_broad(self):
        narrow = ["bean", "boot"]
        broad = ["java", "spring", "boot", "bean", "controller", "api", "rest", "notes"]
        self.assertEqual(directional_overlap(narrow, broad), 1.0)
        self.assertLess(directional_overlap(broad, narrow), 0.30)


if __name__ == "__main__":
    unittest.main()
