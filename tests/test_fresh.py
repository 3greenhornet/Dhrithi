"""New every day (fresh.py): made-up answers, no network. And the painting behind the page never costs contrast."""
import datetime as dt
import json
import re
import sys
import tempfile
import unittest
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dhriti.fresh import Fresh, calm, quotes_of, stanzas  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
WIKI = """== Quotes ==
* Whoever keeps a garden learns to wait for things. [[File:x.jpg]]
** [[w:Someone|Someone]], ''A Book'' (1900)
* A [[garden]] is a '''slow''' conversation with the weather, and nobody wins it.
** [[Ada Example]], ''Letters from a Garden'' (1901), p. 4
* This one has no source at all, so nobody can say who it was.
* Short.
** [[Ada Example]]
== Misattributed ==
* This sentence was never said by the person it is given to here.
** [[Ada Example]], ''Nowhere''
"""


def thing(i, **more):
    return {"objectID": i, "isPublicDomain": True, "classification": "Paintings", "title": f"A Quiet River {i}", "artistDisplayName": "A Painter", "objectDate": "ca. 1850", "tags": [{"term": "Rivers"}],
            "primaryImageSmall": f"https://images.metmuseum.org/{i}.jpg", **more}


class Net:
    """Answers like the three sources, and remembers what was asked."""
    def __init__(self, things=None, down=()):
        self.asked, self.down, self.things = [], down, things or {i: thing(i) for i in range(1, 60)}

    def __call__(self, url, most=0):
        self.asked.append(url)
        if any(d in url for d in self.down):
            raise OSError("no network")
        if "wikiquote" in url:
            n = len(self.asked)
            return json.dumps({"query": {"pages": [{"title": t, "revisions": [{"slots": {"main": {"content": WIKI.replace("nobody wins it", f"nobody wins it {t} {n}")}}}]} for t in "abcdef"]}}).encode()
        if "poetrydb" in url:
            return json.dumps([{"title": f"Song {len(self.asked)} {k}", "author": "A Poet", "lines": ["a bird in the morning", "and one more", "a third of them", "the fourth", "", "again a line", "the last of all"]} for k in range(5)]).encode()
        if "/search?" in url:
            return json.dumps({"objectIDs": list(self.things)}).encode()
        if "/objects/" in url:
            return json.dumps(self.things[int(url.rsplit("/", 1)[-1])]).encode()
        return b"\xff\xd8\xff" + b"0" * 50_000


class TestFresh(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home, self.t = tmp.name, dt.datetime(2026, 11, 2, 9).timestamp()

    def fresh(self, net, **more):
        return Fresh(self.home, get=net, now=lambda: self.t, **more)

    def test_three_of_each_and_another_one_for_each_part_of_the_day(self):
        f = self.fresh(Net())
        self.assertEqual(f.fetch()["new"], 9)
        self.assertEqual(f.missing(), [])
        shown = []
        for h in (9, 14, 21):
            self.t = dt.datetime(2026, 11, 2, h).timestamp()
            n = f.view()["now"]
            shown.append((n["painting"]["id"], n["poem"]["title"], n["saying"]["text"]))
            self.assertTrue(f.picture(n["painting"]["url"].rsplit("/", 1)[-1]))
        for k in range(3):
            self.assertEqual(len({s[k] for s in shown}), 3)

    def test_the_next_day_is_new_and_old_days_go(self):
        f, seen = self.fresh(Net()), set()
        for _ in range(9):
            self.assertEqual(f.missing(), ["saying", "poem", "painting"])
            f.fetch()
            p = f.view()["now"]["painting"]["id"]
            self.assertNotIn(p, seen)
            seen.add(p)
            self.t += 86400
        self.assertEqual(len(f.load()["days"]), 7)
        self.assertEqual(len(list(f.dir.glob("*.jpg"))), 21)

    def test_without_a_network_yesterdays_stay_and_one_dead_source_does_not_stop_the_others(self):
        f = self.fresh(Net())
        f.fetch()
        self.t += 86400
        self.assertEqual(self.fresh(Net(down=("http",))).fetch()["new"], 0)
        self.assertIsNotNone(f.view()["now"]["painting"])
        r = self.fresh(Net(down=("metmuseum",))).fetch()
        self.assertEqual((r["new"], [k for k, _ in r["failed"]], f.missing()), (6, ["painting"], ["painting"]))

    def test_nudity_listed_words_and_what_the_picture_model_refuses_are_left_out(self):
        f = self.fresh(Net())
        self.assertTrue(f.fits(thing(1)))
        for bad in (thing(1, title="Venus at the River"), thing(1, tags=[{"term": "Rivers"}, {"term": "Female Nudes"}]), thing(1, title="Bathers by a River"), thing(1, tags=[{"term": "Men"}]), thing(1, isPublicDomain=False),
                    thing(1, primaryImageSmall="https://elsewhere.example/1.jpg")):
            self.assertFalse(f.fits(bad), bad)
        self.assertFalse(self.fresh(Net(), listed=lambda t: "River" in t).fits(thing(1)))
        g = self.fresh(Net(), clean=lambda b: False)
        g.fetch()
        self.assertEqual((g.view()["all"]["painting"], list(g.dir.glob("*.jpg"))), ([], []))
        h = self.fresh(Net(), listed=lambda t: True)
        self.assertEqual(h.fetch()["new"], 0)

    def test_nothing_but_general_words_is_asked(self):
        net = Net()
        self.fresh(net).fetch()
        from dhriti import fresh
        for u in net.asked:
            q = urllib.parse.parse_qs(urllib.parse.urlparse(u).query)
            self.assertTrue(set("|".join(q.get("titles", [])).split("|")) - {""} <= set(fresh.THEMES))
            self.assertTrue(set(q.get("q", [])) <= set(fresh.SUBJECTS))

    def test_only_sentences_with_a_source(self):
        self.assertEqual(quotes_of(WIKI), [{"text": "A garden is a slow conversation with the weather, and nobody wins it.", "by": "Ada Example, Letters from a Garden"}])

    def test_a_poem_fits_on_the_cloth_or_is_not_taken(self):
        self.assertEqual([len(s) for s in stanzas(["a line"] * 8)], [4, 4])
        self.assertNotIn(1, [len(s) for s in stanzas(["a line"] * 9)])
        self.assertIsNone(stanzas(["x" * 41] * 8))
        self.assertIsNone(stanzas(["a line"] * 40))

    def test_a_poem_of_nature_not_of_death_or_heavy_dialect(self):
        self.assertTrue(calm("The bird sang in the morning wood"))
        for bad in ("The bird sang on the grave in the morning", "A line of nothing at all", "O' the bird an' the morn wi' the sun an' moon"):
            self.assertFalse(calm(bad), bad)

    def test_only_its_own_pictures_are_served(self):
        f = self.fresh(Net())
        f.fetch()
        for bad in ("fresh.json", "../tester.json", "1.png", "..%2f1.jpg"):
            self.assertIsNone(f.picture(bad))


def lum(rgb):
    return sum(w * (c / 12.92 if c <= .03928 else ((c + .055) / 1.055) ** 2.4) for w, c in zip((.2126, .7152, .0722), (v / 255 for v in rgb)))


def ratio(a, b):
    a, b = sorted((lum(a), lum(b)), reverse=True)
    return (a + .05) / (b + .05)


class TestContrast(unittest.TestCase):
    """4.5 to 1 for every colour that carries text, on every ground, in every look."""
    def looks(self):
        css = (ROOT / "dashboard/base.css").read_text(encoding="utf-8")
        read = lambda sel: {k: v for part in re.findall(re.escape(sel) + r" \{([^}]*)\}", css) for k, v in re.findall(r"--(\w+):([^;]+);", part)}
        night = read(":root")
        return css, night, {**night, **read(":root[data-look=paper]")}, {**night, **read(":root[data-look=painting]")}

    @staticmethod
    def over(colour, ground):
        if colour.startswith("#"):
            return tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5))
        *c, a = map(float, re.findall(r"[\d.]+", colour))
        return tuple(x * a + g * (1 - a) for x, g in zip(c, ground))

    def test_text_can_be_read(self):
        css, night, paper, painting = self.looks()
        bright = float(re.search(r"brightness\(var\(--lift, ([.\d]+)\)\)", css)[1])
        self.assertIn(f"{round(255 * bright)} / top", (ROOT / "dashboard/nav.js").read_text(encoding="utf-8"))       # a lifted dark painting stays under the same limit
        veil = re.search(r"body::after \{[^}]*background:(rgba\([^)]+\))", css)[1]
        grounds = [("night", night, None), ("paper", paper, None)] + [(f"painting {g}", painting, self.over(veil, tuple(v * bright for v in g))) for g in ((255, 255, 255), (255, 240, 200), (0, 0, 0))]
        for name, look, behind in grounds:
            bg = behind or self.over(look["bg"], None)
            for g in (bg, self.over(look["panel"], bg), self.over(look["deep"], bg)):
                for c in ("ink", "soft", "mut", "acc", "on", "off", "amb"):
                    self.assertGreaterEqual(ratio(self.over(look[c], g), g), 4.5, f"{name}: {c} on {g}")


if __name__ == "__main__":
    unittest.main()
