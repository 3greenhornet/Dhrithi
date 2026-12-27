"""Tests for dhriti/prompt_stance.py (including multi-turn SQL study inheritance)."""
import unittest

from dhriti.prompt_stance import MetaStreakTracker, ThreadStanceTracker, classify_stance


class TestPromptStance(unittest.TestCase):
    def test_poster_special_guests_is_not_meta_validation(self):
        r = classify_stance("no need for photos or symbols just an artistic poster, and no need to highlight the special guests.")
        self.assertNotEqual(r.stance, "meta_validation")

    def test_detects_real_meta_validation_and_audit_seeking(self):
        self.assertEqual(classify_stance("Are these good or kind of unique ideas for my placements").stance, "meta_validation")
        self.assertEqual(classify_stance("are you taking shortcuts or lazy approaches in this project?").stance, "meta_validation")
        self.assertEqual(classify_stance("evaluate my github repo and find more gaps").stance, "meta_validation")

    def test_recognizes_studying_even_without_ide(self):
        self.assertEqual(classify_stance("Explain the principles of Scientific Management in easy way").stance, "participant_study")
        self.assertEqual(classify_stance("Find the time complexity of T(n) = T(n-5) + n^2 a. O(nlogn) b. O(n^3)").stance, "participant_study")
        self.assertEqual(classify_stance("Write a C program to read elements in a matrix and multiply them").stance, "participant_study")
        self.assertEqual(classify_stance("teach me this project, I don't understand how bridge.py works").stance, "participant_study")

    def test_sql_multi_turn_inherits_study_across_next_and_quiz_answers(self):
        tr = ThreadStanceTracker()
        t0 = 1000.0
        r1 = tr.observe(
            "sql-chat",
            "i am studying sql for online assessments and interviews, we'll go slow, ok?",
            t0,
            assistant_text="Phase 1, Step 1: When you've jotted that down, say 'next'.",
        )
        self.assertEqual(r1.stance, "participant_study")
        self.assertFalse(r1.inherited)

        # Turn 2: just "next ?"
        r2 = tr.observe("sql-chat", "next ?", t0 + 180, assistant_text="Quick Pattern Check: reply with your answers")
        self.assertEqual(r2.stance, "participant_study")
        self.assertTrue(r2.inherited)

        # Turn 3: short quiz answer with ZERO SQL keywords
        r3 = tr.observe("sql-chat", "1. allow both  2. c  3. option two", t0 + 360)
        self.assertEqual(r3.stance, "participant_study")
        self.assertTrue(r3.inherited)

        # 12 more short continuations ("ok", "next", "why?", "got it") stay participant_study!
        for i, msg in enumerate(["ok", "next", "why?", "got it", "continue", "done", "next", "yes", "ok", "next", "more", "got it"], 1):
            ri = tr.observe("sql-chat", msg, t0 + 360 + i * 90)
            self.assertEqual(ri.stance, "participant_study", msg)
            self.assertTrue(ri.inherited, msg)

        # Switching explicitly to meta-validation breaks out immediately
        rm = tr.observe("sql-chat", "evaluate my github repo and find gaps", t0 + 2000)
        self.assertEqual(rm.stance, "meta_validation")
        self.assertFalse(rm.inherited)

    def test_meta_streak_fires_including_inherited_continuations(self):
        tr = MetaStreakTracker()
        self.assertFalse(tr.observe("is my project unique?", 0, thread_id="c1").prompt_user)
        self.assertFalse(tr.observe("continue", 120, thread_id="c1").prompt_user)  # inherits meta_validation!
        m3 = tr.observe("go on", 240, thread_id="c1")                              # 3rd meta turn!
        self.assertTrue(m3.prompt_user)
        self.assertEqual(m3.streak, 3)
        # Real study turn resets streak immediately
        reset = tr.observe("explain how HashMap collision works in Core Java", 300, thread_id="c1")
        self.assertFalse(reset.prompt_user)
        self.assertEqual(reset.streak, 0)

    def test_idle_gap_expires_inherited_stance(self):
        tr = ThreadStanceTracker(idle_s=1800)
        tr.observe("c1", "teach me SQL joins", 0)
        after_gap = tr.observe("c1", "ok", 3600)  # 60 min later -> fresh start!
        self.assertEqual(after_gap.stance, "neutral_lookup")
        self.assertFalse(after_gap.inherited)

    def test_sept_26_meta_improvement_card_and_doing_roles(self):
        from dhriti.doing import HAND, MAKE, JOIN, role
        self.assertEqual(classify_stance("How can I improve this project overall?").stance, "meta_validation")
        self.assertEqual(classify_stance("Invite contributions").stance, "meta_validation")
        # Agentic AI coding tools count honestly as Delegated to AI (HAND), NOT Doing & studying (MAKE)
        self.assertEqual(role("Antigravity", "", ""), HAND)
        self.assertEqual(role("Antigravity Ide", "", "try"), HAND)
        self.assertEqual(role("Claude Code", "", ""), HAND)
        self.assertEqual(role("Brave", "chat.z.ai", "read"), HAND)
        # Hands-on editors and online compilers count as Doing & studying (MAKE)
        self.assertEqual(role("VS Code", "", ""), MAKE)
        self.assertEqual(role("", "onecompiler.com", ""), MAKE)
        self.assertEqual(role("", "sqliteonline.com", ""), MAKE)
        # Studying SQL/projects inside online AI counts as Doing & studying (MAKE)
        self.assertEqual(role("", "gemini.google.com", "read", stance="participant_study"), MAKE)
        self.assertEqual(role("Brave", "chat.qwen.ai", "read", stance="participant_study"), MAKE)
        # Meta-validation and Dhriti's own dashboard stay Asking & talking (JOIN)
        self.assertEqual(role("", "gemini.google.com", "", stance="meta_validation"), JOIN)
        self.assertEqual(role("Brave", "dhriti", "know"), JOIN)
        # Webpage-title compiler/playground detection (privacy-safe, any domain)
        from dhriti.doing import by_place, TRY
        self.assertEqual(by_place(site="geeksforgeeks.org", title="Online Java Compiler - GeeksforGeeks"), TRY)
        self.assertEqual(by_place(site="w3schools.com", title="W3Schools Tryit Editor - SQL"), TRY)
        self.assertEqual(by_place(site="programiz.com", title="Online Java Compiler"), TRY)
        self.assertEqual(by_place(site="unknownsite.dev", title="Interactive SQL Playground"), TRY)
        self.assertEqual(by_place(site="geeksforgeeks.org", title="What is Dynamic Programming?"), "")
        # Movie recap / #shorts entertainment never falsely triggers participant_study
        self.assertEqual(classify_stance("Spider-Man Suddenly Lost His All Powers! | Movie Explain | #shorts#usa#viral").stance, "neutral_lookup")
        # Real Dec 14-16 Java/Pragma Edge interview prep turns trigger participant_study on Turn 1
        self.assertEqual(classify_stance("Forget about java8 . Lets start revision one at a time").stance, "participant_study")
        self.assertEqual(classify_stance("Why oops in java?").stance, "participant_study")
        self.assertEqual(classify_stance("need help understanding and answering interview tomorrow").stance, "participant_study")
        self.assertEqual(classify_stance("give me a mock interview for backend java").stance, "participant_study")
        self.assertEqual(classify_stance("Tell me about one of your projects").stance, "participant_study")
        # Real Dec 25-27 ChatGPT meta_validation / reassurance / stranger-about-own-repo turns
        for m_txt in (
            "sigh , very ambitious or serious project eh?",
            "so maturing or proceeding quite nicely huh??",
            "https://github.com/3greenhornet/Dhrithi what is this project??? what do you think of it?? have you read its code or just read me?",
            "oh , so seems completly a new kind of project for a fresher yes??",
            "seems like if proven can become a real portfolio huh?",
            "did you search indpendently??? or skimmed through reade me?!",
        ):
            self.assertEqual(classify_stance(m_txt).stance, "meta_validation", m_txt)
        # Tier-2 LLM referee triggers on long/pasted/ambiguous turns and respects private=True
        from dhriti.prompt_stance import classify_stance_with_llm, needs_llm_referee
        self.assertTrue(needs_llm_referee('"""" pasted essay about learning """" what do you think?'))
        self.assertFalse(needs_llm_referee("teach me SQL joins"))
        self.assertEqual(classify_stance_with_llm("teach me SQL joins", private=True).stance, "participant_study")

        # Real 82-page self-analysis / meta-recursion / boundary-poking / grandiose-escapism avoidance arc
        for avoid_txt in (
            "i've always known this. the reason i am still having this conversation is making me feel like i am doing something... very meta.",
            "do you still want to have this conversation? i want to see if you are capable of not responding.",
            "no you analyse me and add something. to discussion no?",
            "now instead of coding and doing the palindrome, want to make a software or extension or app that resolves this problem",
            "how good am i (i think this is one other trick my mind wants to continue discussing and gain validation)",
            "so i am an addict? how sure do you rate me as an addict",
            "forget about coding. what shall we talk about.",
            "why not talk about java? is it good for me?",
            "so what kind of problem i have and patterns i am showing. write 10 points properly.",
        ):
            self.assertEqual(classify_stance(avoid_txt).stance, "meta_validation", avoid_txt)

        # English "having" must NEVER falsely trigger SQL participant_study!
        self.assertNotEqual(classify_stance("still having this conversation feels pointless").stance, "participant_study")
        self.assertEqual(classify_stance("SELECT dept, COUNT(*) FROM emp GROUP BY dept HAVING COUNT(*) > 5").stance, "participant_study")

        # Diverse connected springboard arc (Ex Machina -> tropes -> nice guy -> meta-loop):
        # inside one chat thread, Links keeps 0 orphans while still flagging topic jumps.
        from dhriti.links import Links
        arc = [
            "about ex machina and the Born Sexy Yesterday trope",
            "most animes follow this trope too no?",
            "even characters with trauma or different species",
            "stoic characters warming up to an accepting man",
            "yandere tropes warming up to an accepting man",
            "tropes feeding insecure men with no competency",
            "building competency reduces insecurity",
            "sigh i too am an audience 90% of the time. did you figure it out?",
            "still having this conversation... very meta.",
            "now instead of coding want to make a software or app",
        ]
        k = Links()
        for i, txt in enumerate(arc):
            out = k.read({"id": f"a{i}", "at": 1000.0 + i * 180, "last": 1000.0 + i * 180, "private": False, "kind": "ask", "surface": "Gemini", "text": txt, "vec": None, "led": "", "saw": [], "chat": "arc1"})
            if i > 0:
                self.assertTrue(out["parent"], f"orphan at {i}: {txt}")


if __name__ == "__main__":
    unittest.main()
