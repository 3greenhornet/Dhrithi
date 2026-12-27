"""The observer (steps.py, links.py, interests.py, observer.py) on invented people. No model: vectors are made by hand."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dhriti import observer as ob  # noqa: E402
from dhriti.interests import Interests  # noqa: E402
from dhriti.links import Links, alike  # noqa: E402
from dhriti.record import Record  # noqa: E402
from dhriti.semantic import SidecarUnavailable, normalize  # noqa: E402
from dhriti.steps import read, steps  # noqa: E402

T0 = 1793600000.0
SUBJECTS = {"beekeeping": "bee hive honey apiary swarm queen", "trains": "train railway locomotive steam station", "bread": "bread sourdough flour oven dough", "chess": "chess gambit opening endgame bishop"}


def vec(text):
    """A made-up meaning: one direction for each subject, and a little of everything."""
    t = text.lower()
    return normalize([1.0 + 6.0 * sum(w in t for w in ws.split()) for ws in SUBJECTS.values()] + [1.5] * 4)


class Model:
    def __init__(self, on=True):
        self.on = on

    def embed(self, texts, kind="plain"):
        if not self.on:
            raise SidecarUnavailable("asleep")
        return [vec(t) for t in texts]


def st(n, text, at=None, kind="search", surface="Google", **more):
    return {"id": f"s{n}", "at": T0 + (n * 60 if at is None else at), "kind": kind, "surface": surface, "text": text, "vec": vec(text), **more}


class LinkTests(unittest.TestCase):
    def walk(self, *ss):
        k = Links()
        return k, [k.read(s) for s in ss]

    def test_the_first_step_is_a_start_and_nothing_is_asked(self):
        _, r = self.walk(st(0, "how do bees make honey"))
        self.assertEqual((r[0]["parent"], r[0]["move"]), ("", "start"))
        self.assertNotIn("why", r[0])

    def test_same_subject_goes_on(self):
        _, r = self.walk(st(0, "bee hive in winter", kind="video", surface="YouTube"), st(1, "how much honey does a hive give"))
        self.assertEqual((r[1]["parent"], r[1]["move"]), ("s0", "on"))
        self.assertEqual(r[1]["line"], "s0")
        self.assertEqual(r[1]["bridge"], "question")

    def test_something_unrelated_is_simply_new(self):
        _, r = self.walk(st(0, "bee hive in winter"), st(1, "honey from the hive"), st(2, "sicilian opening gambit", at=2400))
        self.assertEqual(r[2]["parent"], "")
        self.assertEqual(r[2]["line"], "s2")

    def test_a_click_is_a_fact(self):
        _, r = self.walk(st(0, "bee hive in winter"), st(1, "the old steam locomotive", kind="video", led="s0"))
        self.assertEqual((r[1]["parent"], r[1]["sure"], r[1]["bridge"]), ("s0", "fact", "found"))
        _, r = self.walk(st(0, "bee hive in winter", kind="video"), st(1, "the old steam locomotive", kind="video", led="s0"))
        self.assertEqual(r[1]["bridge"], "offered")

    def test_the_word_of_the_person_stands_above_a_click(self):
        _, r = self.walk(st(0, "bee hive in winter"), st(1, "the old steam locomotive", led="s0", hand=""))
        self.assertEqual((r[1]["parent"], r[1]["sure"]), ("", "you"))

    def test_a_misspelled_name_is_the_same_name(self):
        self.assertGreater(alike("karjakin", "karyakin"), 0.8)
        self.assertEqual(alike("train", "brain"), 0)
        self.assertEqual(alike("1984", "1985"), 0)
        k = Links()
        a, b = k.prepare(st(0, "Sergey Karjakin")), k.prepare(st(1, "karyakin story"))
        self.assertGreater(k.common(a, b)[0], 0.3)

    def test_back_to_an_earlier_line_is_a_return(self):
        _, r = self.walk(st(0, "bee hive in winter"), st(1, "sourdough bread oven", at=3000), st(2, "flour for sourdough bread", at=3060), st(3, "honey from the bee hive in winter", at=3120))
        self.assertEqual((r[3]["parent"], r[3]["move"], r[3]["line"]), ("s0", "return", "s0"))

    def test_private_and_ordinary_never_meet(self):
        _, r = self.walk(st(0, "bee hive in winter", private=True), st(1, "bee hive in winter"))
        self.assertEqual(r[1]["parent"], "")

    def test_shares_add_up_and_none_is_always_among_them(self):
        k, _ = self.walk(st(0, "bee hive"), st(1, "steam train"))
        got = k.shares(k.prepare(st(2, "honey")))
        self.assertAlmostEqual(sum(x[0] for x in got), 1.0)
        self.assertEqual(sum(x[1] is None for x in got), 1)

    def test_works_without_the_model(self):
        k = Links()
        k.read({**st(0, "Karjakin against Caruana"), "vec": None})
        self.assertEqual(k.read({**st(1, "karjakin caruana game explained"), "vec": None})["parent"], "s0")


    def test_a_long_line_does_not_win_by_its_length(self):
        got = [(0.3, None, None)] + [(0.05, {"id": str(i), "line": "long"}, None) for i in range(14)]
        self.assertEqual(Links.weigh(got)["parent"], "")
        self.assertEqual(Links.weigh([(0.3, None, None)] + [(0.14, {"id": str(i), "line": "x"}, None) for i in range(5)])["parent"], "0")


class InterestTests(unittest.TestCase):
    def grow(self, days):
        """days: {day number: [texts]}"""
        k, i, n = Links(), Interests(), 0
        for d, texts in days.items():
            for t in texts:
                s = k.prepare(st(n, t, at=d * 86400 + n))
                i.add({**s, "day": d})
                n += 1
        return i

    def only(self, i, today):
        got = i.seen(today)
        self.assertEqual(len(got), 1, got)
        return got[0]

    def test_one_look_is_no_interest(self):
        self.assertEqual(self.grow({1: ["bee hive"]}).seen(1), [])

    def test_going_further_in(self):
        x = self.only(self.grow({1: ["bee hive honey"], 2: ["bee hive queen marking"], 4: ["bee hive swarm varroa treatment"]}), 4)
        self.assertEqual((x["stage"], x["days"]), ("deepening", 3))

    def test_going_back_for_what_it_is(self):
        self.assertEqual(self.only(self.grow({d: ["steam train station"] for d in (1, 3, 5, 7)}), 8)["stage"], "shelf")

    def test_asleep_only_when_its_rhythm_is_known(self):
        self.assertNotEqual(self.only(self.grow({1: ["bee hive"], 2: ["bee hive honey"]}), 60)["stage"], "asleep")
        four = {d: ["bee hive honey"] for d in (1, 3, 5, 7)}
        self.assertEqual(self.only(self.grow(four), 40)["stage"], "asleep")
        self.assertEqual(self.only(self.grow({**four, 40: ["bee hive honey"]}), 41)["stage"], "awake again")

    def test_two_subjects_stay_two(self):
        i = self.grow({1: ["bee hive honey", "chess opening gambit"], 2: ["bee hive queen", "chess endgame bishop"]})
        self.assertEqual(len(i.seen(2)), 2)


class NotebookTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.home, self.t = Path(self.tmp.name), T0
        self.rec = Record(self.home, lambda: self.t)
        self.ob = ob.Observer(self.home, lambda: self.t, Model())
        self.n = 0
        self.ob.born()

    def tearDown(self):
        self.tmp.cleanup()

    def go(self, url, title, how="link", came="", private=False, wait=60):
        self.n += 1
        self.t += wait
        self.rec.move({"id": f"m{self.n}", "how": how, "url": url, "title": title, "came": came, "tab": "1", "browser": "b"}, private)
        self.rec.move({"id": f"m{self.n}", "title": title, "url": url}, private)
        return f"m{self.n}"

    def test_starts_empty_and_says_so(self):
        self.assertEqual(self.ob.tick(), 0)
        self.assertEqual(self.ob.knows()["stage"], "new")
        self.assertEqual((self.ob.lines(), self.ob.interests()), ([], []))

    def test_what_was_there_before_it_came_is_not_looked_at(self):
        self.ob.run("DELETE FROM mark")
        self.go("https://www.google.com/search?q=bee+hive", "x")
        self.t += 100
        self.assertEqual(self.ob.tick(), 0)
        self.go("https://www.google.com/search?q=bee+hive+honey", "x")
        self.t += 100
        self.assertEqual(self.ob.tick(), 1)

    def test_what_is_too_old_goes(self):
        self.go("https://www.google.com/search?q=bee+hive", "x")
        self.t += 100
        self.ob.tick()
        self.t += 91 * 86400
        self.ob.tick()
        self.assertEqual(self.ob.run("SELECT COUNT(*) AS n FROM step")[0]["n"], 0)

    def weeks(self, private=False, word="hive"):
        for n in range(4):
            self.go(f"https://www.google.com/search?q=bee+{word}+honey+question{n}", "x", private=private, wait=2 * 86400)
            self.t += 100
            self.ob.tick()

    def test_an_interest_outlives_its_steps_without_their_words(self):
        self.weeks()
        before = self.ob.interests()[0]
        self.t += 91 * 86400
        self.ob.tick()
        self.assertEqual(self.ob.run("SELECT COUNT(*) AS n FROM step")[0]["n"], 0)
        after = self.ob.interests()[0]
        self.assertEqual([(x["id"], x["days"], x["steps"], x["name"]) for x in (before, after)], [(before["id"], 4, 4, before["name"])] * 2)
        self.assertEqual(after["stage"], "asleep")
        self.assertNotIn("question", str(self.ob.run("SELECT what FROM kept")))         # what was typed once is gone
        self.go("https://www.google.com/search?q=bee+hive+honey", "x")
        self.t += 100
        self.ob.tick()
        now = self.ob.interests()
        self.assertEqual([(x["id"], x["days"], x["stage"]) for x in now], [(before["id"], 5, "awake again")])
        ob._mind.clear()
        self.assertEqual(self.ob.interests(), now)

    def test_an_interest_that_is_half_old_is_counted_once(self):
        self.weeks()
        self.t += 87 * 86400            # the first two are over 90 days, the others not
        self.ob.tick()
        self.ob.tick()
        self.assertEqual(self.ob.run("SELECT COUNT(*) AS n FROM step")[0]["n"], 2)
        self.assertEqual([(x["days"], x["steps"]) for x in self.ob.interests()], [(4, 4)])
        self.t += 10 * 86400
        self.ob.tick()
        self.assertEqual([(x["days"], x["steps"]) for x in self.ob.interests()], [(4, 4)])

    def test_steps_that_go_one_by_one_leave_the_same_interest(self):
        for n, q in enumerate(("bee hive honey", "bee hive wax", "bee hive smoker", "bee hive queen", "bee hive queen cells", "bee hive queen sale")):
            self.go("https://www.google.com/search?q=" + q.replace(" ", "+"), "x", wait=86400)
            self.t += 100
            self.ob.tick()
        before = self.ob.interests()[0]
        self.t += 83 * 86400
        for _ in range(9):
            self.t += 86400
            self.ob.tick()
            self.assertEqual([(x["id"], x["days"], x["steps"]) for x in self.ob.interests()], [(before["id"], 6, 6)])
        self.assertEqual(self.ob.run("SELECT COUNT(*) AS n FROM step")[0]["n"], 0)
        self.assertEqual(self.ob.interests()[0]["name"], before["name"])
        words = json.loads(self.ob.run("SELECT what FROM kept")[0]["what"])["words"]
        self.assertEqual(sorted(words), ["bee", "hive", "queen"])           # what was typed once is gone

    def test_never_kept_private_or_listed(self):
        (self.home / "blocklist.txt").write_text("[words]\nquibblewort\n", encoding="utf-8")
        self.weeks(private=True)
        self.weeks(word="quibblewort")
        self.t += 91 * 86400
        self.ob.tick()
        self.assertEqual(self.ob.run("SELECT * FROM kept"), [])

    def test_deleting_the_record_deletes_what_was_kept(self):
        self.weeks()
        self.t += 91 * 86400
        self.ob.tick()
        self.assertEqual(len(self.ob.run("SELECT * FROM kept")), 1)
        self.rec.finish()
        self.assertEqual((self.ob.run("SELECT * FROM kept"), self.ob.interests()), ([], []))

    def test_a_day_becomes_lines(self):
        a = "https://www.google.com/search?q=bee+hive+in+winter"
        self.go(a, "x", "search in the address bar")
        self.go("https://hives.example/winter", "Bee hive care in winter", came=a)
        self.go("https://www.youtube.com/results?search_query=sicilian+opening+gambit", "x", "form", wait=2400)
        self.t += 100
        self.assertEqual(self.ob.tick(), 3)
        self.assertEqual(self.ob.tick(), 0)
        ls = self.ob.lines()
        self.assertEqual([len(x["steps"]) for x in ls], [1, 2])
        self.assertEqual(ls[1]["steps"][1]["sure"], "fact")
        self.assertEqual(ls[1]["steps"][1]["from"], "bee hive in winter")

    def test_a_jump_is_a_line_of_its_own_with_where_it_came_from(self):
        a, b = "https://www.google.com/search?q=bee+hive", "https://rail.example/x"
        self.go(a, "x")
        self.go(b, "Steam locomotive at the station", came=a)
        self.go("https://rail.example/y", "Steam train through the station", came=b)
        self.t += 100
        self.ob.tick()
        ls = self.ob.lines()
        self.assertEqual([len(x["steps"]) for x in ls], [2, 1])
        self.assertEqual((ls[0]["steps"][0]["move"], ls[0]["steps"][0]["from"]), ("jump", "bee hive"))

    def test_the_notebook_is_the_memory(self):
        self.go("https://www.google.com/search?q=bee+hive", "x")
        self.go("https://www.google.com/search?q=bee+hive+honey", "x")
        self.t += 100
        self.ob.tick()
        before = self.ob.interests()
        ob._mind.clear()                        # the daemon was started again
        self.assertEqual(self.ob.interests(), before)
        self.assertEqual(len(before), 1 if before else 0)

    def test_after_a_break_it_goes_on_in_order_without_doubles(self):
        q = "https://www.google.com/search?q="
        self.go(q + "bee+hive", "x")
        self.t += 100
        self.ob.tick()
        self.go(q + "bee+hive+honey", "x")      # happens while the daemon is down
        self.t += 5 * 3600
        ob._mind.clear()
        self.go(q + "sicilian+opening+gambit", "x")
        self.t += 100
        self.assertEqual((self.ob.tick(), self.ob.tick()), (2, 0))
        got = [r["text"] for r in self.ob.run("SELECT text FROM step ORDER BY at")]
        self.assertEqual(got, ["bee hive", "bee hive honey", "sicilian opening gambit"])

    def test_a_correction_stays_and_what_follows_is_read_again(self):
        self.go("https://www.google.com/search?q=bee+hive", "x")
        b = self.go("https://www.google.com/search?q=bee+hive+honey", "x")
        c = self.go("https://www.google.com/search?q=bee+hive+honey+queen", "x")
        self.t += 100
        self.ob.tick()
        self.ob.correct(b, "")
        got = {s["id"]: s for x in self.ob.lines() for s in x["steps"]}
        self.assertEqual((got[b]["sure"], got[b]["line"]), ("you", b))
        self.assertEqual(got[c]["line"], b)
        with self.assertRaises(ValueError):
            self.ob.correct(b, c)

    def test_waits_for_the_model_but_not_for_ever(self):
        self.ob.client = Model(False)
        self.go("https://www.google.com/search?q=bee+hive", "x")
        self.t += 100
        self.assertEqual(self.ob.tick(), 0)
        self.t += ob.PATIENCE
        self.assertEqual(self.ob.tick(), 1)

    def test_private_is_apart_and_goes_with_its_record(self):
        self.go("https://www.google.com/search?q=bee+hive", "x", private=True)
        self.go("https://www.google.com/search?q=bee+hive", "x")
        self.t += 100
        self.ob.tick()
        self.assertEqual(sum(len(x["steps"]) for x in self.ob.lines()), 1)
        self.assertEqual(self.ob.run("SELECT url FROM step WHERE private=1")[0]["url"], "")
        self.rec.forget(private=True)
        self.assertEqual((len(self.ob.lines(private=True)), len(self.ob.lines())), (0, 1))
        self.rec.forget(all_=True)
        self.assertEqual(self.ob.run("SELECT COUNT(*) AS n FROM step")[0]["n"], 0)

    def test_what_is_a_step(self):
        self.assertIsNone(read("https://accounts.google.com/x", "Sign in"))
        self.assertIsNone(read("https://mail.google.com/mail/u/0/x", "Inbox"))
        self.assertEqual(read("https://www.google.com/search?q=bees&udm=50", ""), ("ask", "Google AI", "bees"))
        self.assertEqual(read("https://www.youtube.com/watch?v=1", "(3) Hives - YouTube"), ("video", "YouTube", "Hives"))

    def test_a_reload_is_one_step_and_a_word_seen_is_a_link(self):
        u = "https://hives.example/a"
        self.go(u, "Bee hive")
        self.go(u, "Bee hive", "back or forward")
        self.go(u, "Bee hive")
        self.assertEqual(len(steps(self.rec)), 1)
        self.assertEqual(len(steps(self.rec)[0]["again"]), 2)

    def test_referrer_with_stripped_share_params_keeps_the_chain(self):
        portal = "https://ct3.gitam.edu/placement/preview/abc"
        form_full = "https://docs.google.com/forms/d/e/1FAIpQLSdTest/viewform?usp=send_form"
        form_ref = "https://docs.google.com/forms/d/e/1FAIpQLSdTest/viewform"
        jd_full = "https://drive.google.com/file/d/1pYtq2Test/view?usp=sharing"
        self.go(portal, "Asraya |Career Details")
        f = self.go(form_full, "Career Opportunity With Gayatri Aero Systems", how="new tab from a link", came=portal)
        self.go(form_full, "Career Opportunity With Gayatri Aero Systems", how="came back to the browser", wait=71 * 60)
        self.go(jd_full, "JD_Software_Development_Engineer.pdf - Google Drive", how="new tab from a link", came=form_ref, wait=4)
        self.t += 100
        self.ob.tick()
        by_url = {s["url"]: s for x in self.ob.lines() for s in x["steps"]}
        self.assertEqual(by_url[jd_full]["led"], f)
        self.assertEqual(by_url[jd_full]["parent"], f)
        self.assertEqual(by_url[jd_full]["sure"], "fact")

    def test_search_queries_with_different_q_do_not_collide(self):
        qa = "https://www.google.com/search?q=bees&utm_source=test"
        qb = "https://www.google.com/search?q=trains&utm_source=test"
        self.go(qa, "bees", how="search in the address bar")
        self.go(qb, "trains", how="search in the address bar")
        self.go("https://rail.example/steam", "Steam locomotive", came="https://www.google.com/search?q=trains")
        ss = steps(self.rec)
        self.assertEqual(ss[2]["led"], ss[1]["id"])

    def test_cross_day_tab_referrer_stays_connected(self):
        profile = "https://github.com/3greenhornet"
        repo = "https://github.com/3greenhornet/Dhrithi"
        p = self.go(profile, "3greenhornet (Bharath Kumar Nersu)", how="link")
        self.t += 100
        self.ob.tick()
        self.t += 26 * 3600
        # Switching back to an overnight tab (AGAIN) must not crash with KeyError: 'last'.
        self.go(profile, "3greenhornet (Bharath Kumar Nersu)", how="came back to the browser")
        r = self.go(repo, "3greenhornet/Dhrithi", how="new tab from a link", came=profile)
        self.t += 100
        self.ob.tick()
        row = self.ob.run("SELECT led, parent, sure FROM step WHERE id=?", (r,))[0]
        self.assertEqual((row["led"], row["parent"], row["sure"]), (p, p, "fact"))

    def test_hl_param_and_google_lens_and_chat_led_link(self):
        lens = "https://www.google.com/search?source=lns.web.gsbubu&lns_surface=26&vsdim=310%2C475"
        font = "https://fonts.google.com/specimen/Lora"
        l_id = self.go(lens, "Google Lens", how="link")
        self.go(font, "Lora - Google Fonts", how="new tab from a link", came=lens)
        gem_full = "https://gemini.google.com/app/674bf96a01e60521?hl=en-IN"
        gem_ref = "https://gemini.google.com/app/674bf96a01e60521"
        g_id = self.go(gem_full, "SQL Placement Preparation - Google Gemini", how="link")
        self.go("https://chatgpt.com/c/abc123456", "Repository review", how="link", came=gem_ref)
        ss = {s["url"]: s for s in steps(self.rec)}
        self.assertEqual(ss[font]["led"], l_id)
        self.assertEqual(ss["https://chatgpt.com/c/abc123456"]["led"], g_id)

    def test_junk_redirect_and_notification_titles_are_dropped(self):
        for bad in ("Redirect", "Redirecting...", "Loading your content.", "Just a moment...", "1 notification", "https://example.com/click?key=abc"):
            self.assertIsNone(read("https://spam.example/go", bad), bad)
        self.assertIsNotNone(read("https://docs.google.com/forms/d/e/abc/viewform", "Career Opportunity With Example Co"))

    def test_boilerplate_trailer_words_do_not_falsely_link_unrelated_videos(self):
        k = Links()
        a = k.read(st(0, "The Take | Official Teaser | Netflix", kind="video", surface="YouTube"))
        b = k.read(st(1, "Voltron - Official Teaser Trailer | Prime Video India", kind="video", surface="YouTube", vec=None))
        # Ensure we test without vec overlap as well: Voltron trailer must NOT link onto The Take purely on "Official Teaser".
        k2 = Links()
        k2.read({**st(0, "The Take | Official Teaser | Netflix", kind="video", surface="YouTube"), "vec": None})
        r = k2.read({**st(1, "Voltron - Official Teaser Trailer | Prime Video India", kind="video", surface="YouTube"), "vec": None})
        self.assertEqual(r["parent"], "")

    def test_llm_tiebreak_links_domain_alias_respects_privacy_and_never_reasks(self):
        pg = self.go("https://gemini.google.com/app/pg1", "Start-Service postgresql-x64-18 failed", how="link")
        pv = self.go("https://www.google.com/search?q=how+much+storage+does+pgvector+take", "how much storage does pgvector take", how="search in the address bar", wait=600)
        siri = self.go("https://www.google.com/search?q=build+better+siri+nivi", "can i build a better siri nivi", how="search in the address bar", wait=700)
        priv = self.go("https://www.google.com/search?q=private+topic", "private topic", how="search in the address bar", private=True, wait=60)
        self.t += 100
        self.ob.tick()
        # Force pgvector and siri to be orphaned so tiebreak exercises both linking and abstaining.
        self.ob.run("UPDATE step SET parent='', sure='maybe', line=id WHERE id IN (?,?)", (pv, siri))
        seen_prompts = []

        def fake_llm(prompt):
            seen_prompts.append(prompt)
            new_line = prompt.split("NEW STEP:", 1)[1].split("RECENT STEPS:", 1)[0]
            if "pgvector" in new_line:
                return json.dumps({"parent_id": pg, "bridge": "domain", "confidence": 0.91, "why": "pgvector is a PostgreSQL extension"})
            if "siri" in new_line:
                return json.dumps({"parent_id": "", "bridge": "none", "confidence": 0.2, "why": "unrelated new idea"})
            return json.dumps({"parent_id": "nonexistent_id", "bridge": "alias", "confidence": 0.95})

        n = self.ob.tiebreak(fake_llm, lambda t: False)
        self.assertEqual(n, 1)
        # Private step must never be sent to the LLM.
        self.assertTrue(all("private topic" not in p for p in seen_prompts))
        row_pv = self.ob.run("SELECT parent, sure, bridge FROM step WHERE id=?", (pv,))[0]
        self.assertEqual((row_pv["parent"], row_pv["sure"], row_pv["bridge"]), (pg, "maybe", "domain"))
        # Second run must not re-ask already checked steps.
        calls_before = len(seen_prompts)
        self.assertEqual(self.ob.tiebreak(fake_llm, lambda t: False), 0)
        self.assertEqual(len(seen_prompts), calls_before)
        # Previous state is preserved in `was` with by='llm'.
        w = self.ob.run("SELECT by FROM was WHERE step=?", (pv,))
        self.assertEqual(w[0]["by"], "llm")

    def test_llm_tiebreak_rejects_hallucinated_id_and_low_confidence_and_hand_corrections(self):
        a = self.go("https://www.google.com/search?q=alpha+topic", "alpha topic", how="search in the address bar")
        b = self.go("https://www.google.com/search?q=beta+topic", "beta topic", how="search in the address bar", wait=300)
        c = self.go("https://www.google.com/search?q=gamma+topic", "gamma topic", how="search in the address bar", wait=300)
        self.t += 100
        self.ob.tick()
        self.ob.correct(b, "")  # manual user correction: never touch
        self.ob.run("UPDATE step SET parent='', sure='maybe', line=id WHERE id=?", (c,))
        calls = []

        def bad_llm(prompt):
            calls.append(prompt)
            return json.dumps({"parent_id": "hallucinated-id", "bridge": "alias", "confidence": 0.99})

        self.assertEqual(self.ob.tiebreak(bad_llm, lambda t: False), 0)
        self.assertEqual(len(calls), 1)  # b skipped because hand is set; only c asked
        self.assertEqual(self.ob.run("SELECT parent FROM step WHERE id=?", (c,))[0]["parent"], "")

    def test_the_page_never_shows_a_listed_word(self):
        import urllib.request
        from dhriti.bridge import BridgeServer, BridgeState
        from dhriti.db import Database
        from dhriti.ledger import Ledger
        (self.home / "blocklist.txt").write_text("[words]\nquibblewort\n", encoding="utf-8")
        self.go("https://www.google.com/search?q=quibblewort+garden", "x")
        self.go("https://www.google.com/search?q=bee+hive", "x")
        self.t += 100
        self.ob.tick()
        db = Database(self.home / "dhriti.sqlite3")
        srv = BridgeServer("127.0.0.1", 0, "t" * 20, BridgeState(), ledger=Ledger(db), home=self.home)
        srv.start()
        try:
            url = f"http://127.0.0.1:{srv.port_bound}"
            import datetime
            body = json.dumps({"day": datetime.date.fromtimestamp(self.t).isoformat()}).encode()
            raw = urllib.request.urlopen(urllib.request.Request(url + "/api/observer/view", body, {"Content-Type": "application/json"})).read().decode()
            self.assertNotIn("quibblewort", raw)
            d = json.loads(raw)
            self.assertEqual(sorted(s.get("hidden", False) for x in d["lines"] for s in x["steps"]), [False, True])
            self.assertIn(b"noticed.js", urllib.request.urlopen(url + "/noticed").read())
        finally:
            srv.stop()
            db.close()

    def test_not_in_the_daily_copy(self):
        from dhriti.daily_copy import SKIP
        self.assertIn(self.ob.path.name, SKIP)


if __name__ == "__main__":
    unittest.main()
