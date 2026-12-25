"""New every day, without a click: a painting, a poem and a sentence for the morning, the afternoon and the evening.

The operator asked for it on 2026-12-25: what stood on the opening page never changed by itself.
Sources, all without a key: paintings of the Metropolitan Museum (public domain), PoetryDB (old poems, by chosen poets), and Wikiquote's
pages on calm subjects such as Attention or Patience, only sentences with a source. (Its quote of the day was tried: mostly politics.)
A request holds such a general word, never anything of the person's.
Fetched once a day into <home>/fresh/, shown from there, kept seven days. Without a network the last ones stay.

Only calm subjects are asked for; a picture whose tags or title speak of nudity is left out, and the picture model of this
laptop looks at it too when it answers. Texts with a listed word are left out.
"""
from __future__ import annotations

import datetime as _dt
import html
import json
import os
import random
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable, List, Optional

PARTS, KEEP, AGAIN = 3, 7, 3600          # three of each a day; days kept; seconds until the next try after a failure
MET = "https://collectionapi.metmuseum.org/public/collection/"
SUBJECTS = ("Landscapes", "Flowers", "Ships", "Winter", "Trees", "Rivers", "Boats", "Mountains", "Gardens", "Harbors", "Seascapes", "Autumn", "Still Life", "Bridges", "Villages", "Clouds", "Summer", "Forests")
DEPARTMENTS = (11, 21, 1)                # European paintings, modern art, the American Wing
CALM = {s.lower() for s in SUBJECTS} | {"houses", "streams", "lakes", "beaches", "fruit", "waterfalls", "roads", "birds", "cows", "sheep", "horses", "sunsets", "cities", "canals", "fields", "hills", "roses", "bodies of water", "sailboats", "coastlines"}
NOT = re.compile(r"\b(nudes?|naked|bath(er|ers|ing)?|venus|nymphs?|leda|susanna|bacch\w+|odalisque|danae|diana|satyrs?|adam|eve|rape|martyr\w*|crucifi\w+|execution|slaves?|dead|death|hunt\w*|slaughter\w*)\b", re.I)
THEMES = ("Attention", "Patience", "Learning", "Work", "Courage", "Curiosity", "Perseverance", "Habit", "Simplicity", "Silence", "Effort", "Reading", "Time", "Practice", "Mistakes", "Creativity", "Solitude")
# at random it brought a crude song on the first try, so: poets of nature and thought, a poem that speaks of it, none of death, blood or God's wrath
POETS = ("John Keats", "Christina Rossetti", "Percy Bysshe Shelley", "William Blake", "Robert Louis Stevenson", "Paul Laurence Dunbar", "Edward Thomas", "Emily Bronte", "Amy Levy", "John Clare")          # and Emily Dickinson, who has as many fitting poems as all of them
BRIGHT = re.compile(r"\b(birds?|bees?|sea|seas|sky|skies|stars?|rivers?|brooks?|winds?|rain|snow|spring|summer|autumn|winter|morning|dawn|evening|sunset|sun|moon|trees?|leaf|leaves|flowers?|rose|meadows?|hills?|woods?|garden|clouds?|books?|dreams?|music|song|light|butterfl\w+)\b", re.I)
DARK = re.compile(r"\b(dead|die[ds]?|dying|death\w*|graves?|tombs?|coffins?|corpses?|bur(?:y|ied|ial)|funerals?|blood\w*|kill\w*|murder\w*|slain|slaves?|hell|damn\w*|devils?|satan|curs\w+|whips?|sword|wars?|hate\w*|despair\w*|agony|weep\w*|wept|corse|shroud|suicide|wretch\w*|lust\w*|naked|breasts?|bosoms?|whore\w*|negro\w*|darky|savages?|jews?|sins?|sinners?|sexton)\b", re.I)


def calm(words: str) -> bool:
    return len(BRIGHT.findall(words)) >= 2 and not DARK.search(words) and len(re.findall(r"\w['\u2019](?=\s|$)", words)) < 3


SEEN_MOST = 600


def _get(url: str, most: int = 6_000_000) -> bytes:
    from .focus import open_online
    with open_online(urllib.request.Request(url, headers={"User-Agent": "daily-page/1.0"}), timeout=20) as r:
        b = r.read(most + 1)
    if len(b) > most:
        raise ValueError("the answer was too large")
    return b


def plain_wiki(t: str) -> str:
    """The words of a piece of wiki text."""
    t = re.sub(r"<!--.*?-->|<ref.*?</ref>|<ref[^>]*/>", "", t, flags=re.S)
    t = re.sub(r"<br\s*/?>", " ", t)
    t = re.sub(r"<[^>]+>", "", t)
    for _ in range(3):
        t = re.sub(r"\[\[(?:[^\]|\[]*\|)?([^\]\[]*)\]\]", r"\1", t)
        t = re.sub(r"\{\{(?:w|lang)\|(?:[^{}|]*\|)*([^{}|]*)\}\}", r"\1", t)
    t = re.sub(r"\[https?://\S+ ([^\]]*)\]", r"\1", t).replace("'''", "").replace("''", "")
    return re.sub(r"\s+", " ", html.unescape(t)).strip(" ~\u2014-\n")


def quotes_of(wikitext: str) -> List[dict]:
    """A page of Wikiquote about one subject: "* the words", under it "** [[who]], where". Only with a source, and short enough to read in passing."""
    out, lines = [], re.split(r"\n==\s*(?:Misattributed|Disputed|See also|External links)", wikitext, flags=re.I)[0].split("\n")
    for a, b in zip(lines, lines[1:]):
        if not (re.match(r"\*[^*:]", a) and re.match(r"\*\*[^*]", b)) or re.search(r"File:|Image:|<br", a, re.I):
            continue
        who = re.match(r"\*\*\s*'*\[\[(?:w:)?([^\]|]+)(?:\|([^\]]+))?\]\]'*\s*[,(]?\s*(.*)", b)
        if not who:
            continue
        text, by = plain_wiki(a[1:]).strip('"\u201c\u201d '), plain_wiki(who[2] or who[1])
        m = re.search(r"''+([^']{3,60})''+", who[3])
        by += f", {plain_wiki(m[1])}" if m else ""
        if 40 <= len(text) <= 190 and not DARK.search(text) and text[:1].isupper() and text[-1:] in ".!?" and 3 <= len(by) <= 90 and not re.search(r"[{}\[\]|<>=]|\.\.\.|https?:", text + by):
            out.append({"text": text, "by": by})
    return out


def stanzas(lines: List[str]) -> Optional[List[List[str]]]:
    """At most six cards of at most five short lines: that is what the cloth of the poem page carries."""
    out: List[List[str]] = [[]]
    for x in (re.sub(r"\s+", " ", s).strip().strip("_") for s in lines):
        if not x:
            out.append([])
        elif len(x) > 40:
            return None
        else:
            out[-1].append(x)
    cut = []
    for s in (s for s in out if s):
        size = 4 if len(s) % 4 != 1 else 3
        cut += [s] if len(s) <= 5 else [s[i:i + size] for i in range(0, len(s), size)]
    return cut if 2 <= len(cut) <= 6 and sum(map(len, cut)) >= 6 else None


class Fresh:
    def __init__(self, home, get: Callable = _get, listed: Callable[[str], bool] = lambda t: False, clean: Callable[[bytes], bool] = lambda b: True, now: Callable[[], float] = time.time):
        self.dir, self.get, self.listed, self.clean, self.now = Path(home) / "fresh", get, listed, clean, now
        self.file = self.dir / "fresh.json"

    def load(self) -> dict:
        try:
            d = json.loads(self.file.read_text(encoding="utf-8"))
            return d if isinstance(d, dict) and isinstance(d.get("days"), dict) else {"days": {}, "seen": []}
        except (OSError, ValueError):
            return {"days": {}, "seen": []}

    def _save(self, d: dict) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = self.file.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.file)

    def _today(self) -> _dt.date:
        return _dt.datetime.fromtimestamp(self.now()).date()

    def missing(self) -> List[str]:
        got = self.load()["days"].get(self._today().isoformat(), {})
        return [k for k in ("saying", "poem", "painting") if len(got.get(k, [])) < PARTS]

    # --------------------------------------------------------- the three sources
    def _sayings(self, dice: random.Random, want: int, seen: set) -> List[dict]:
        out: List[dict] = []
        d = json.loads(self.get("https://en.wikiquote.org/w/api.php?" + urllib.parse.urlencode({"action": "query", "titles": "|".join(dice.sample(THEMES, 6)), "prop": "revisions", "rvprop": "content", "rvslots": "main", "format": "json", "formatversion": 2, "redirects": 1})))
        pages = [quotes_of(x["revisions"][0]["slots"]["main"]["content"]) for x in (d.get("query") or {}).get("pages", []) if x.get("revisions")]      # one request: many small ones are refused
        dice.shuffle(pages)
        for i in range(len(pages) * 3):         # one from each subject in turn
            page = pages[i % len(pages)]
            for q in dice.sample(page, len(page)):
                if len(out) < want and q["text"] not in seen and not self.listed(q["text"] + " " + q["by"]):
                    seen.add(q["text"])
                    out.append(q)
                    break
        return out

    def _poems(self, dice: random.Random, want: int, seen: set) -> List[dict]:
        out: List[dict] = []
        shown = {f"{p['title']}|{p['author']}" for g in self.load()["days"].values() for p in g.get("poem", [])}
        for who, again in [(w, False) for w in ["Emily Dickinson", *dice.sample(POETS, 5)]] + [("Emily Dickinson", True)] * want:        # after some months all were shown: then one of longer ago
            if len(out) >= want:
                break
            d = json.loads(self.get("https://poetrydb.org/author/" + urllib.parse.quote(who) + "/title,author,lines"))
            for p in dice.sample(d, len(d)) if isinstance(d, list) else []:
                key, st, words = f"{p['title']}|{p['author']}", stanzas(p.get("lines") or []), " ".join([p["title"], *p.get("lines", [])])
                if st and key not in (shown if again else seen) and len(p["title"]) <= 70 and calm(words) and not self.listed(words):
                    seen.add(key)
                    shown.add(key)
                    out.append({"title": p["title"], "author": p["author"], "stanzas": st})
                    break                    # one of each poet
        return out

    def _paintings(self, dice: random.Random, want: int, seen: set) -> List[dict]:
        out: List[dict] = []
        for subject in dice.sample(SUBJECTS, 9):
            if len(out) >= want:
                break
            ids = json.loads(self.get(MET + "v1.1/search?" + urllib.parse.urlencode({"departmentId": dice.choice(DEPARTMENTS[:1] * 3 + DEPARTMENTS[1:]), "hasImages": "true", "isPublicDomain": "true", "medium": "Paintings", "tags": "true", "q": subject, "limit": 80}))).get("objectIDs") or []
            dice.shuffle(ids)
            for i in ids[:8]:
                if str(i) in seen:
                    continue
                seen.add(str(i))
                x = json.loads(self.get(f"{MET}v1/objects/{int(i)}"))
                if not self.fits(x):
                    continue
                pic = self.get(x["primaryImageSmall"])
                if pic[:3] != b"\xff\xd8\xff" or len(pic) < 40_000 or not self.clean(pic):
                    continue
                self.dir.mkdir(parents=True, exist_ok=True)
                (self.dir / f"{int(i)}.jpg").write_bytes(pic)
                out.append({"id": f"day:{int(i)}", "url": f"/fresh/{int(i)}.jpg", "title": x["title"][:120], "by": x["artistDisplayName"][:80], "year": (x.get("objectDate") or "").replace("ca. ", "about ")[:40], "where": "The Metropolitan Museum of Art"})
                break                    # one of a kind, then another subject
        return out

    def fits(self, x: dict) -> bool:
        tags = [str(t.get("term", "")).lower() for t in x.get("tags") or []]
        said = " ".join([x.get("title") or "", *tags])
        url = x.get("primaryImageSmall") or ""
        return bool(x.get("isPublicDomain") and x.get("classification") == "Paintings" and x.get("title") and x.get("artistDisplayName") and url.startswith("https://images.metmuseum.org/") and url.lower().endswith(".jpg")
                    and any(t in CALM for t in tags) and not NOT.search(said) and not self.listed(said))

    # -------------------------------------------------------------- once a day
    def fetch(self) -> dict:
        """What is still missing for today. One source that fails does not stop the others."""
        d, day = self.load(), self._today().isoformat()
        got, seen, failed, new = dict(d["days"].get(day, {})), set(d.get("seen", [])), [], 0
        dice = random.Random()
        for kind, ask in (("saying", self._sayings), ("poem", self._poems), ("painting", self._paintings)):
            want = PARTS - len(got.get(kind, []))
            if want <= 0:
                continue
            try:
                more = ask(dice, want, seen)
            except Exception as e:
                failed.append((kind, e))
                continue
            got[kind] = got.get(kind, []) + more
            new += len(more)
            if not more:
                failed.append((kind, ValueError("nothing suitable was found")))
        old = [x for x in d.get("seen", []) if x in seen]
        d["seen"] = (old + sorted(seen - set(old)))[-SEEN_MOST:]
        if got:
            d["days"][day] = got
        for k in sorted(d["days"])[:-KEEP]:
            del d["days"][k]
        self._save(d)
        used = {p["url"].rsplit("/", 1)[-1] for g in d["days"].values() for p in g.get("painting", [])}
        for f in self.dir.glob("*.jpg"):
            if f.name not in used:
                f.unlink(missing_ok=True)
        return {"new": new, "failed": failed}

    def view(self) -> dict:
        """What to show this part of the day, then everything of the last days, newest first."""
        d, t = self.load(), _dt.datetime.fromtimestamp(self.now())
        part = 0 if 4 <= t.hour < 12 else 1 if 12 <= t.hour < 18 else 2
        out: dict = {"now": {}, "all": {}, "day": t.date().isoformat(), "part": part}
        for kind in ("saying", "poem", "painting"):
            days = [d["days"][k].get(kind, []) for k in sorted(d["days"], reverse=True)]
            rows = [x for x in days if x]
            out["now"][kind] = rows[0][part % len(rows[0])] if rows else None
            out["all"][kind] = [x for r in rows for x in r]
        return out

    def picture(self, name: str) -> Optional[Path]:
        p = self.dir / name
        return p if re.fullmatch(r"\d{1,9}\.jpg", name) and p.is_file() else None


def _looked_at(home) -> Callable[[bytes], bool]:
    """The picture model of this laptop. When it does not answer, the tags alone decide."""
    import base64

    def clean(pic: bytes) -> bool:
        try:
            tok = (Path(home) / "bridge_token").read_text(encoding="utf-8").strip()
            req = urllib.request.Request(f"http://127.0.0.1:{os.environ.get('DHRITI_SIDECAR_PORT', '8765')}/image_check", method="POST", headers={"Content-Type": "application/json", "X-Dhriti-Token": tok},
                                         data=json.dumps({"urls": ["data:image/jpeg;base64," + base64.b64encode(pic).decode()]}).encode())
            with urllib.request.urlopen(req, timeout=40) as r:
                d = json.loads(r.read())
            return not any((x.get("score") or 0) >= min(0.3, d.get("blur_at", 0.5)) for x in d.get("results", []))
        except Exception:
            return True
    return clean


def start(home, db) -> None:
    import threading

    def go():
        from .intent import IntentService
        from .tester import TesterStore
        from .works import job
        time.sleep(25)
        rest = 0.0
        while True:
            try:
                f = Fresh(home, listed=IntentService(db, None, home=home).on_list, clean=_looked_at(home))
                if time.time() > rest and TesterStore(home).load()["features"].get("daily_new", "on") == "on" and f.missing():
                    rest = time.time() + AGAIN
                    with job(home, "fresh") as j:
                        r = f.fetch()
                        j.said, j.n = f"{r['new']} new pieces for today" if r["new"] else "", r["new"]
                        if r["failed"] and not r["new"]:
                            raise r["failed"][0][1]
            except Exception as e:
                print(f"nothing new fetched: {type(e).__name__}", flush=True)
            time.sleep(60)
    threading.Thread(target=go, daemon=True, name="dhriti-fresh").start()
