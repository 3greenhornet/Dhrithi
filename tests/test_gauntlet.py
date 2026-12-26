"""18-scenario adversarial gauntlet modeled on real messy browsing & AI logs.

Tests the full synthesized stack (pipeline, lanes, trail_decay, drift_sprt,
entry_focus, prompt_stance, breakpoint, calibrate, resurface, butler) under
fast-forwarded clocks, spontaneous interruptions, pasted noise, multi-tab chaos,
and real behavioral patterns drawn from the operator's own history.
"""
from __future__ import annotations

import random
import tempfile
import unittest
from pathlib import Path

from dhriti.breakpoint import BreakpointConfig, BreakpointGate, FrozenPrompt
from dhriti.butler import Butler
from dhriti.calibrate import CalibConfig, KnobState, cross_inhibit, evaluate_knob, record_feedback
from dhriti.drift_sprt import DriftState, StepEvent, update_drift
from dhriti.entry_focus import expand_short_query, partition_entry
from dhriti.lanes import LaneEvent, LaneRouter
from dhriti.pipeline import IncomingEvent, IntelligencePipeline
from dhriti.prompt_stance import MetaStreakTracker, ThreadStanceTracker, classify_stance
from dhriti.resurface import ResurfaceConfig, ShelfStats, VideoMemory, pick_slots, retrievability, stagger_batch_stability, update_memory
from dhriti.trail_decay import CandidateNode, rank_candidates, score_link

V_JAVA = (1, 0, 0, 0, 0, 0)
V_KTB = (0, 1, 0, 0, 0, 0)
V_FILM = (0, 0, 1, 0, 0, 0)
V_UI = (0, 0, 0, 1, 0, 0)
V_MUSIC = (0, 0, 0, 0, 1, 0)
V_SHOP = (0, 0, 0, 0, 0, 1)


class TestAdversarialGauntlet(unittest.TestCase):
    # 1. Spontaneous unrelated memory (KTB 6.7h after PS3 repair) -> clean new_root
    def test_01_spontaneous_ktb_after_ps3_is_clean_new_root(self):
        pipe = IntelligencePipeline()
        pipe.process(IncomingEvent("ps3", 0.0, "can i repair my old ps3 and use it as ai server", tab_id="ai_mode", vec=V_SHOP, dwell_s=120))
        out = pipe.process(IncomingEvent("ktb", 401 * 60.0, "KTB Film 02 Krish Trish And Baltiboy", tab_id="youtube", vec=V_KTB, dwell_s=600))
        self.assertEqual(out.link.action, "new_root")
        self.assertFalse(out.link.is_echo)
        self.assertEqual(out.route.action, "new_lane")

    # 2. Butler -> cobbler -> 3h later brother mentions canvas shoes -> new root + optional echo, NOT merged sitting
    def test_02_cobbler_canvas_shoes_3h_gap_not_merged(self):
        d = score_link(dt_seconds=180 * 60, similarity=0.65, provenance=False)
        self.assertEqual(d.action, "new_root")
        self.assertTrue(d.echo_parent)
        self.assertGreater(d.p_new_root, 0.90)

    # 3. Resumed tab after 4 hours via direct click overrides decay
    def test_03_resumed_click_after_4h_overrides_decay(self):
        d = score_link(dt_seconds=240 * 60, similarity=0.25, provenance_kind="click")
        self.assertEqual(d.action, "attach")
        self.assertEqual(d.sure, "fact")

    # 4. Idle tab reuse after 3h with unrelated search downgrades (does NOT pretend fact)
    def test_04_idle_tab_reuse_after_3h_downgrades(self):
        d = score_link(dt_seconds=180 * 60, similarity=0.15, provenance_kind="tab_reuse", context_shift=True)
        self.assertEqual(d.action, "tentative")
        self.assertEqual(d.sure, "maybe")

    # 5. Real interleaved chaos: Java -> KTB -> Music -> Java -> LinkedIn -> Java
    def test_05_chaotic_interleaving_keeps_java_lane_alive_and_pure(self):
        r = LaneRouter(max_lanes=4)
        j1 = r.route(LaneEvent("j1", 0, tab_id="tJava", vec=V_JAVA, dwell_s=900))
        r.route(LaneEvent("k1", 900, tab_id="tKTB", vec=V_KTB, dwell_s=30))
        r.route(LaneEvent("m1", 930, tab_id="tMusic", vec=V_MUSIC, dwell_s=20))
        j2 = r.route(LaneEvent("j2", 950, tab_id="tJava", vec=V_JAVA, dwell_s=600))
        r.route(LaneEvent("s1", 1550, tab_id="tShop", vec=V_SHOP, dwell_s=15))
        j3 = r.route(LaneEvent("j3", 1565, tab_id="tJava", vec=V_JAVA, dwell_s=600))
        self.assertEqual(j1.lane_id, j2.lane_id)
        self.assertEqual(j2.lane_id, j3.lane_id)
        # Java centroid remains uncontaminated by KTB, Music, or Shop
        self.assertGreater(r.lanes[j1.lane_id].prototype[0], 0.99)

    # 6. Dual-purpose Google tab: DSA search -> fresh exam form query breaks tab lock
    def test_06_dual_purpose_tab_switches_lane_on_unrelated_fresh_search(self):
        r = LaneRouter()
        a = r.route(LaneEvent("a1", 0, tab_id="tGoogle", vec=V_JAVA, dwell_s=300))
        b = r.route(LaneEvent("b1", 60, tab_id="tGoogle", vec=V_SHOP, fresh_search=True, dwell_s=30))
        self.assertNotEqual(a.lane_id, b.lane_id)

    # 7. Real 15-turn SQL placement study flow with "next?", "ok", "why?", quiz answers
    def test_07_sql_15_turn_study_flow_never_drops_stance(self):
        tr = ThreadStanceTracker()
        t = 0.0
        self.assertEqual(tr.observe("sql", "i am studying sql for online assessments, go slow ok?", t).stance, "participant_study")
        turns = ["next ?", "1. allow both 2. c 3. option two", "ok", "why?", "next", "got it", "continue",
                 "done", "next", "yes", "more examples", "ok", "next", "got it"]
        for msg in turns:
            t += 120.0
            r = tr.observe("sql", msg, t)
            self.assertEqual(r.stance, "participant_study", f"dropped on {msg!r}")

    # 8. Real meta-avoidance streak (multi-AI audit ping-pong) fires at 3, resets on studying
    def test_08_meta_avoidance_audit_ping_pong_fires_and_resets(self):
        mt = MetaStreakTracker()
        self.assertFalse(mt.observe("You are the architectural auditor for this repo", 0, thread_id="c1").prompt_user)
        self.assertFalse(mt.observe("here is deepseek's response, audit again", 180, thread_id="c1").prompt_user)
        m3 = mt.observe("continue", 300, thread_id="c1")  # inherited!
        self.assertTrue(m3.prompt_user)
        self.assertEqual(m3.streak, 3)
        self.assertFalse(mt.observe("explain how INNER JOIN handles NULL in SQL", 360, thread_id="c1").prompt_user)

    # 9. Real false-positive guards ("special guests" poster, "iPhone shortcut", "not surface level I want to learn")
    def test_09_real_false_positives_never_trip_meta_validation(self):
        for text in (
            "artistic poster, no need to highlight the special guests",
            "How to create a shortcut in iPhone for pausing youtube videos",
            "in depth not surface level. I want to learn everything about Java",
        ):
            self.assertNotEqual(classify_stance(text).stance, "meta_validation", text)

    # 10. Giant pasted Java/HTML/brace blob -> splitter NEVER returns "}\n}" as live_ask
    def test_10_pasted_code_blob_skips_trailing_braces(self):
        blob = (
            "> " + " ".join(["class Student private int id String name"] * 12) + "\n\n"
            "Can you explain why s1.college differs from Student.college?\n\n"
            "}\n}"
        )
        p = partition_entry(blob)
        self.assertEqual(p.mode, "long")
        self.assertIn("college", p.live_ask.lower())
        self.assertNotEqual(p.live_ask.strip(), "}\n}")

    # 11. Short ambiguous query ("Spring") expands with context & abstains when cold/tied
    def test_11_short_query_disambiguation_and_cold_abstention(self):
        hit = expand_short_query("Spring", ["Spring Boot Java bean controller", "Java Spring REST"], rejected_docs=["garden"])
        self.assertFalse(hit.abstain)
        self.assertIn("boot", hit.expanded_terms)
        cold = expand_short_query("Apple", ["linear algebra eigenvalues", "java hashmap"])
        self.assertTrue(cold.abstain)

    # 12. Real browsing transit redirects (<5s) don't trigger false rabbit-hole alarms
    def test_12_sub_5s_transit_redirects_ignored_by_sprt(self):
        ds = DriftState()
        for _ in range(10):
            snap = update_drift(ds, StepEvent(dwell_s=2.0, switch_gap_s=1.0, local_sim=0.0, goal_sim=0.0, provenance="offered"))
        self.assertEqual(snap.n_steps, 0)
        self.assertEqual(snap.state, "unclear")

    # 13. Picking 3 ambiance videos (45s each) then settling on 20-min sculpting -> settled_rest, NOT spiral
    def test_13_ambiance_picking_then_settling_clears_quietly(self):
        ds = DriftState()
        for d in (45, 50, 55):
            update_drift(ds, StepEvent(dwell_s=d, switch_gap_s=8, local_sim=0.4, goal_sim=0.2, provenance="direct"))
        final = update_drift(ds, StepEvent(dwell_s=1200, switch_gap_s=5, local_sim=0.8, goal_sim=0.2, same_domain=True, provenance="vidura"))
        self.assertEqual(final.state, "settled_rest")

    # 14. Autoplay spiral -> queued during typing (sterile cockpit) -> flushes at video_end -> bucket blocks flood
    def test_14_spiral_respects_sterile_cockpit_seam_and_token_bucket(self):
        g = BreakpointGate(BreakpointConfig(refill_s=1500, dismiss_cooldown_s=900, tray_ttl_s=600))
        g.queue(FrozenPrompt("p1", "e1", "l1", "drift_sprt", 3.1, "resting or drifting?", queued_at=100), 100)
        self.assertIsNone(g.try_flush(120, seam="tab_switch", typing_active=True))       # sterile veto
        self.assertIsNone(g.try_flush(130, seam="input_pause", pause_s=8))               # too brief
        flushed = g.try_flush(180, seam="video_end")
        self.assertIsNotNone(flushed)
        # Immediate second prompt blocked by 25-min token bucket
        g.queue(FrozenPrompt("p2", "e2", "l1", "drift_sprt", 3.2, "again?", queued_at=200), 200)
        self.assertIsNone(g.try_flush(210, seam="video_end"))

    # 15. Calibration deadband + hysteresis resists 3 noisy clicks and moves only 1 step when proven
    def test_15_calibration_resists_noise_and_uses_cross_inhibition(self):
        st = KnobState(CalibConfig())
        for _ in range(3):
            record_feedback(st, 0.60, False, at_days=1.0)
        self.assertFalse(evaluate_knob(st, 1.0).moved)
        for _ in range(8):
            record_feedback(st, 0.59, False, at_days=2.0)
        for _ in range(4):
            record_feedback(st, 0.65, True, at_days=2.0)
        cross_inhibit(st, 0.58, at_days=2.0)
        evaluate_knob(st, 2.0)
        r2 = evaluate_knob(st, 2.0)
        self.assertTrue(r2.moved)
        self.assertEqual(r2.value, 0.61)  # max 1 grid notch

    # 16. FSRS batch Watch Later dump staggers stability & ignores twice-skipped videos
    def test_16_fsrs_batch_stagger_and_mute_on_double_ignore(self):
        stabs = [stagger_batch_stability(3.0, i, watch_rate=0.35) for i in range(12)]
        self.assertEqual(stabs[0], 3.0)
        self.assertGreater(stabs[-1], stabs[0] * 2.0)
        self.assertAlmostEqual(retrievability(3.0, 3.0), 0.90, places=5)
        items = [
            VideoMemory("v1", "coding", "ch1", 0, 3, context_score=0.9, vec=(1, 0)),
            VideoMemory("v2", "music", "ch2", 0, 3, context_score=0.05, vec=(0, 1)),
            VideoMemory("v3", "coding", "ch1", 0, 3, context_score=0.85, vec=(1, 0)),
        ]
        picked = pick_slots(items, now_days=15.0, cfg=ResurfaceConfig(context_slots=1, gem_slots=1), rng=random.Random(7))
        self.assertEqual([p.item_id for p in picked], ["v1", "v2"])
        update_memory(items[0], "ignored", 15.0)
        update_memory(items[0], "ignored", 30.0)
        self.assertTrue(items[0].muted)

    # 17. Echo guard rejects "." / "Prompted" / giant-reply-contains-common-words
    def test_17_echo_guard_rejects_punctuation_and_boilerplate(self):
        pipe = IntelligencePipeline()
        pipe.process(IncomingEvent("p1", 0.0, ".", tab_id="gemini", vec=V_JAVA, dwell_s=30))
        out1 = pipe.process(IncomingEvent("p2", 90 * 60.0, ".", tab_id="gemini", vec=V_JAVA, dwell_s=30))
        self.assertFalse(out1.link.is_echo)
        # Giant AI reply mentioning "back" and "future" must NOT echo "back to the future scientist"
        giant = "I understand completely. Looking back to the future solution we want a clean architecture with database migrations and tests."
        pipe.process(IncomingEvent("g1", 200 * 60.0, giant, tab_id="gemini", vec=V_UI, dwell_s=120))
        out2 = pipe.process(IncomingEvent("s1", 290 * 60.0, "back to the future scientist", tab_id="search", vec=V_FILM, dwell_s=30))
        self.assertFalse(out2.link.is_echo)

    # 18. All 12 English Butler manners exist, are pure English, respect struck lines & address form
    def test_18_all_english_butler_dialogues_and_struck_guard(self):
        with tempfile.TemporaryDirectory() as td:
            b = Butler(Path(td))
            b.choose("sir")
            expected = ("reminder", "deadline", "postponed", "unclear", "done", "rest",
                        "holding", "wander", "meta_avoidance", "circling", "late_night", "passive_watching")
            for kind in expected:
                line = b.next_line(kind, {"what": "SQL prep", "day": "Friday", "days": 2, "later": 3,
                                          "outstanding": ["joins", "subqueries"], "a": "DSA", "b": "Dhriti",
                                          "area": "Phase 1", "promise": "no autoplay", "hops": 5,
                                          "count": 4, "time": "2:10 AM", "minutes": 75})
                self.assertIsNotNone(line, kind)
                # Pure English ASCII-printable (allowing curly quotes/em-dash)
                non_english = [ch for ch in line["text"] if ord(ch) > 0x0500 and ch not in "“”—₹"]
                self.assertEqual(non_english, [], f"non-English chars in {kind}: {line['text']}")
            # Striking line 0 returns line 1 automatically
            first = b.next_line("meta_avoidance", {"count": 4})
            b.verdict(first["name"], keep=False)
            second = b.next_line("meta_avoidance", {"count": 4})
            self.assertNotEqual(first["name"], second["name"])
            # Rejecting a link via pipeline helper blocks future echo
            r_no = rank_candidates([CandidateNode("cobbler", 180 * 60, 0.72)], rejected_ids={"cobbler"})
            self.assertFalse(r_no.is_echo)


if __name__ == "__main__":
    unittest.main()
