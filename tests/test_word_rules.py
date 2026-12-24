"""Listed words hold wherever they are written: typed, glued, in site names, in any address, also while paused.
On 2026-12-24 a listed word opened a site ("wordcity") and passed as a search with one letter in front."""
import re
import unittest
from pathlib import Path

from dhriti import word_rules as R

ROOT = Path(__file__).resolve().parents[1]
W = ["zebrafish", "newt", "red panda", "qz77"]      # stand-ins: the real list is never in the repo


class TestWords(unittest.TestCase):
    def stopped(self, url):
        return any(re.search(p, url, re.I) for p in R.url_rules(W) + R.page_rules(W))

    def test_every_way_of_typing_it(self):
        for t in ("zebrafish", "ZEBRAFISH recent", "ezebrafish", "zebrafishcity", "thezebrafish", "zebrafishes", "bestzebrafishtube", "www.zebrafishcity.com",
                  "my-zebrafish-list", "newt", "newts", "freenewt", "newttube.com", "red panda pics", "red-panda", "qz77 clips", "z\u00e9brafish"):
            self.assertTrue(R.in_text(t, W), t)

    def test_with_digits_two_in_one_and_phrases_in_one(self):
        """2026-12-24: a listed word with digits opened a site once "video" was joined to it, and two listed words in one passed."""
        ws = W + ["fern42", "yak"]
        for t in ("fern42video", "bestfern42", "fern42 clips", "yaknewt", "newtyak", "redpanda", "redpandavideos", "qz77video"):
            self.assertTrue(R.in_text(t, ws), t)
            self.assertTrue(any(re.search(p, "https://www.youtube.com/results?search_query=" + t.replace(" ", "+"), re.I) for p in R.url_rules(ws)), t)
        self.assertTrue(R.in_site("fern42video.com", ws))
        for t in ("fern 42", "fern4", "yakima", "kayaknewton", "42 ferns"):
            self.assertFalse(R.in_text(t, ws), t)
        self.assertTrue([u for u in R.samples(["fern42"]) if "fern42video" in u])       # the self-check left these words out

    def test_five_letters_behind_an_unknown_word(self):
        """A 5-letter word counts at either end of a longer one when no ordinary word begins or ends with it."""
        ws = ["zyqqa", "table"]
        self.assertTrue(R.in_text("mountainzyqqa", ws)); self.assertTrue(R.in_site("zyqqaforest.com", ws))
        self.assertTrue(any(re.search(p, "https://www.youtube.com/results?search_query=mountainzyqqa", re.I) for p in R.url_rules(ws)))
        for t in ("comfortable", "tablecloth", "vegetable soup"):
            self.assertFalse(R.in_text(t, ws), t)

    def test_no_fragments(self):
        for t in ("myzebrafishery", "newton physics", "knewt", "redpandaemonium", "red apple panda", "qz771", "java collections"):
            self.assertFalse(R.in_text(t, W), t)

    def test_addresses(self):
        for u in ("https://www.zebrafishcity.com/videos/straight/x-recent.html", "https://zebrafish.com", "https://a.b/x/zebrafish-recent.html", "https://search.brave.com/search?q=ezebrafish&source=desktop",
                  "https://www.google.com/search?q=cute%20newt", "https://www.reddit.com/r/newts/", "https://x.com/search?q=red%20panda&src=t", "https://duckduckgo.com/?q=red+panda", "https://bestnewttube.net/", "https://any.xxx/a"):
            self.assertTrue(self.stopped(u), u)
        for u in R.HARMLESS + ["https://en.wikipedia.org/wiki/Isaac_Newton", "https://sussex.ac.uk/", "https://essex.gov.uk", "https://myzebrafishery.org/", "https://a.b/?id=aGqz77kk"]:
            self.assertFalse(self.stopped(u), u)
        # the self-check's addresses must be stopped by the browser's rules alone
        self.assertEqual([u for u in R.samples(W) if not any(re.search(p, u, re.I) for p in R.url_rules(W))], [])
        for p in R.url_rules(W):        # the browser silently refuses big rules (found 2026-12-24)
            self.assertLessEqual(p.count("|"), 12, p)

    def test_sites(self):
        for h in ("zebrafishcity.com", "roku-zebrafish.net", "newt.tumblr.com", "anything.porn"):
            self.assertTrue(R.in_site(h, W), h)
        for h in ("newton.com", "myzebrafishery.org", "example.com"):
            self.assertFalse(R.in_site(h, W), h)


class TestExtension(unittest.TestCase):
    bg = (ROOT / "extension" / "background.js").read_text(encoding="utf-8")

    def test_the_wall_does_not_wait_for_the_page(self):
        part = self.bg[self.bg.index("async function wallTab"):][:1300]
        self.assertIn("injectImmediately: true", part)
        self.assertIn("chrome.tabs.update(tabId, { url })", part)

    def test_pause_never_takes_the_locked_rules_out(self):
        part = self.bg[self.bg.index('msg.type === "TOGGLE_PAUSE"'):][:2000]
        self.assertIn("id < 20000", part)
        self.assertIn("applyWordRules(t, on)", self.bg)
        self.assertIn('on = stops(t, "block_list")', self.bg)
        self.assertIn('const stops = (t, id) => lockedOn(t, id) && !t.mark;', self.bg)       # testing mode only; a pause is not in it

    def test_no_answer_is_not_remembered_as_clean(self):
        self.assertLess(self.bg.index("if (hit === null) return;"), self.bg.index("cleanHosts.set("))

    def test_private_windows_and_searches_stay_out_of_the_event_log(self):
        part = self.bg[self.bg.index("chrome.tabs.onUpdated.addListener((tabId, changeInfo, tab)"):][:700]
        self.assertIn("!tab.incognito", part)
        self.assertIn('search ? "" : changeInfo.title', part)


if __name__ == "__main__":
    unittest.main()
