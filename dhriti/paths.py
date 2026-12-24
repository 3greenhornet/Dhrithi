"""Paths: steps that belong together, and what is carried from one to the next.

People often do not move by subject. Someone goes from one thing to another because the second has what they
liked in the first. So a path is not named by its topics but by two things that can be pointed at:
  shared    words and names that stand on more than one of its pages (a maker, a place, a type)
  quality   what these pages say about the thing, in one of the plain words of QUALITIES
Both come from what the pages, tags and AI answers said (record.py, table "moves"). No model and nothing online.

Why someone follows it cannot be seen from outside: the same clicks can be curiosity, a memory or a wish. So a reason is only ever asked about, and the answer is kept in lessons.json:
qualities and the reason, never a search, a page or a name. Those lessons stay when the record is deleted.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re
import time
from collections import Counter
from pathlib import Path
from typing import List

from .ideas import BUTTON, LINKS, STOP, ideas_on, norm
from .record import Record, cut
from urllib.parse import urlsplit

GAP = 30 * 60               # a longer rest starts a new path
BACK = 5                    # how many steps of a path the next one is compared with
QUALITIES = {               # beginnings of words; four letters and less only as whole words ("pain" is not "painting")
    "caring": "nurse nursing healer cleric mother maternal nurtur caring gentle kind-hearted kindness tender comfort doting nun maid wife caretak motherly soothing affectionate hug hugging consoling",
    "leading": "assertive dominan commanding confiden powerful queen leader boss fearless strong-willed authorit headstrong charisma",
    "mature": "mature older elder veteran widow middle-aged grown experienced",
    "devout": "pious devout faith church priest nun saint prayer cleric goddess temple devotion holy",
    "suffering": "suffer defeat beaten chok wounded pain torment captured helpless humiliat victim injur weeping",
    "rescue": "rescue saviour savior protect knight guardian shelter saves",
    "duty": "duty honor honour sacrific principle mission hardworking dedicated justice selfless integrity obligation patriot cause",
    "love": "love romance romantic marri couple relationship embrace sweetheart husband wedding longing",
    "danger": "deadly dangerous siren lure seduc fatale predator villain sadistic menac lethal temptress",
    "contest": "versus vs challenge duel battle rival contest showdown compete opponent tournament",
    "loss": "tragedy tragic death grief funeral farewell betray doomed mourning heartbreak ending",
    "dark side": "noir corrupt conspiracy crime murder detective gangster scandal underworld",
    "forbidden": "taboo forbidden gore corpse affair illicit banned",
    "how it works": "biology anatomy evolution mechanism origins explained species physics reproduc theory",
    "learning": "tutorial course interview exercise beginner lesson practice syllabus learn exam",
    "drive": "motivat inspiration inspiring triumph discipline comeback anthem perseveranc determin goosebumps",
    "beauty": "elegant beautiful aesthetic graceful portrait costume gown scenery landscape",
    "humour": "funny comedy meme joke humor humour hilarious parody",
    "making": "diy handmade recipe assemble woodwork prototype homemade",
    "money": "price salary cheap discount invest budget profit loan",
}
ASK = {                     # possible reasons, offered side by side; none is claimed
    "suffering": ["wanting to save someone", "the struggle itself", "curiosity"],
    "caring": ["wishing to be cared for", "liking this kind of character", "curiosity"],
    "leading": ["admiring strength", "wanting someone else to lead", "curiosity"],
    "forbidden": ["curiosity about what is forbidden", "boredom", "a real interest"],
    "duty": ["wanting to deserve something", "admiring people like that", "needing a push"],
    "love": ["missing closeness", "enjoying the story", "curiosity"],
    "loss": ["something it reminds me of", "enjoying a sad story", "curiosity"],
    "contest": ["excitement", "settling a question", "admiring strength"],
    "drive": ["needing a push", "enjoying the music or scene", "avoiding something else"],
    "learning": ["I need it", "I am curious", "avoiding something else"],
    "how it works": ["I am curious", "I need it", "it started as a joke"],
}
PLAIN = ["I am curious", "I need it", "passing time"]
COMMON = STOP | set("youtube google brave wikipedia reddit chatgpt com www https http home search page image images picture pictures photo gallery free online watch best view views comments share likes artist posts account english india years year today week part official full high site content more items results channel subscribe trailer clip clips title minutes minute seconds second hours hour anime manga character characters women woman girl girls".split())
_STEMS = {q: re.compile(r"\b(?:" + "|".join(re.escape(w) + (r"s?" if len(w) < 5 else r"\w*") for w in s.split()) + r")\b") for q, s in QUALITIES.items()}


class Lessons:
    """What the operator taught: reasons for mixes of qualities, and words that carry a quality."""

    def __init__(self, home):
        self.path = Path(home) / "lessons.json"
        try:
            self.d = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.d = {}
        self.d.setdefault("reasons", []); self.d.setdefault("words", {})

    def save(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.d, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, self.path)

    def learn(self, quals: List[str], reason: str, test: bool = False, back: bool = False) -> None:
        """test: acted out. It still teaches what such a path can mean, it does not say it of the operator."""
        key = sorted(quals[:3])
        old = next((x for x in self.d["reasons"] if x["qualities"] == key and x["reason"] == reason), None)
        if back:
            if old:
                old["n"] -= 1
                self.d["reasons"] = [x for x in self.d["reasons"] if x["n"] > 0]
        elif old:
            old["n"] += 1
        else:
            self.d["reasons"].append({"qualities": key, "reason": reason, "n": 1, "acted": test})
        self.save()

    def reasons(self, quals: List[str]) -> List[str]:
        """The reasons given before for a similar mix, the closest first."""
        q, got = set(quals[:3]), Counter()
        for x in self.d["reasons"]:
            both = len(q & set(x["qualities"]))
            if both and both * 2 >= len(set(x["qualities"])):
                got[x["reason"]] += both * 10 + x["n"]
        return [r for r, _ in got.most_common(3)]


def qualities_of(text: str, words=None) -> Counter:
    """quality -> how many different words of the text carry it."""
    t, out = re.sub(r"mature content|older versions?|nature of", " ", text.lower()), Counter()
    for q, rx in _STEMS.items():
        n = {m.group(0)[:6] for m in rx.finditer(t)}
        n |= {w for w, k in (words or {}).items() if k == q and re.search(r"(?<!\w)" + re.escape(w) + r"(?!\w)", t)}
        if n:
            out[q] = len(n)
    return out


def _host(u: str) -> str:
    return (urlsplit(u).hostname or "").replace("www.", "", 1)


def _marks(texts: List[str]) -> set:
    """Names and words a page gives a thing: single longer words, and tags of two or three words whole."""
    out = set()
    for t in texts:
        w = norm(t).split()
        out |= {x for x in w if len(x) > 4 and x not in COMMON and not x.isdigit() and (len(x) < 16 or not re.search(r"\d", x))}
        if 2 <= len(w) <= 3 and not set(w) <= COMMON:
            out.add(" ".join(w))
    return out


def nodes(rec: Record, day: str = "") -> List[dict]:
    """What was asked for or picked, in order, each with what its page and answer said about it."""
    typed, moves, got = [t for t in rec.typed_on(day) if t["how"] != "address"], rec.steps_on(day), ideas_on(rec, day)
    pages = [m for m in moves if m["how"] not in ("clicked", "copied") and m["url"] and m["how"] not in ("left the browser", "closed the tab", "switched to this tab", "came back to the browser", "back or forward")]
    urls = {m["id"]: m["url"] for m in moves} | {t["id"]: t["url"] for t in typed} | {i["id"]: i["url"] for i in rec.day(day)}
    site, often = Counter(), Counter()              # what a site puts on most of its pages is its menu, not about the thing
    for p in pages:
        h = _host(p["url"]); site[h] += 1
        often.update({(h, t.lower()) for t in p["detail"].get("tags", [])} | {(h, p["detail"].get(k, "")) for k in ("description", "headline")})
    own = lambda h, t: bool(t) and not (site[h] >= 4 and often[(h, t)] > site[h] * 0.35)
    out = []
    picks = [(t, t["text"], "typed") for t in typed] + [(m, m["label"], "clicked") for m in moves if m["how"] == "clicked" and str(m["detail"].get("kind", "")).startswith(LINKS) and re.search(r"[^\W\d_]{3}", m["label"]) and not BUTTON.match(m["label"])]
    picks.sort(key=lambda p: p[0]["at"])
    for i, (x, label, how) in enumerate(picks):
        until = min(x["at"] + 25, picks[i + 1][0]["at"] + 3 if i + 1 < len(picks) else x["at"] + 25)
        page = next((p for p in pages if x["at"] - 1.5 <= p["at"] <= until and p["private"] == x["private"] and p["browser"] == x["browser"]), None)
        h, d = _host((page or {}).get("url", "")), dict(page["detail"]) if page else {}
        d.update({k: d.get(k, "") if own(h, d.get(k, "")) else "" for k in ("description", "headline")}, tags=[t for t in d.get("tags", []) if own(h, t.lower())])
        listing = how == "typed" or str(x.get("detail", {}).get("kind", "")).startswith("tag")       # a page of results: its tags belong to many things
        tags = [] if listing else d.get("tags", [])
        facts = d.get("facts", [])
        about = [label[:600], d.get("headline", "")[:200], (page or {}).get("title", "")[:300], d.get("description", "")[:500], " , ".join(tags[:80]), " , ".join(facts[:40])]
        out.append({"id": x["id"], "at": x["at"], "private": x["private"], "how": how, "label": label, "about": " \n ".join(about), "answer": str(x.get("after", ""))[:1500],
                    "marks": _marks([label[:200], d.get("headline", "")[:120], *tags[:80], *[f.split(": ", 1)[-1] for f in facts[:40]]]), "facts": facts, "named": {norm(f.split(": ", 1)[-1]).strip() for f in facts}, "where": (page or x).get("url", ""),
                    "came": [{**o, "host": _host(urls.get(o["source"], ""))} for o in got.get(x["id"], []) if o["last"] and (" " in o["term"] or how == "clicked" or len(o["term"]) > 7)]})
    return out


def join(ns: List[dict], words=None) -> List[dict]:
    """Steps into paths. A step belongs to a path when its words stood there, or it shares a rare mark or qualities with one of its last steps."""
    seen = Counter(m for n in ns for m in n["marks"])
    many = max(4, len(ns) * 0.4)
    for n in ns:
        n["marks"] = {m for m in n["marks"] if seen[m] <= many}
        n["q"] = qualities_of(n["about"], words)
        for q, k in qualities_of(n["answer"], words).items():
            if k >= 2 and q not in n["q"]:              # a long answer mentions everything once
                n["q"][q] = 1
    paths: List[dict] = []
    for n in ns:
        best, how = None, ""
        newest = next((p for p in reversed(paths) if p["private"] == n["private"]), None)
        for p in reversed(paths[-6:]):
            last = p["nodes"][-BACK:]
            if n["private"] != p["private"] or n["at"] - last[-1]["at"] > GAP:
                continue
            src = [o for o in n["came"] if last[0]["at"] - 1 <= o["last"] <= n["at"] and o["host"] in {_host(x["where"]) for x in last}]
            marks = n["marks"] & set().union(*(x["marks"] for x in last))
            quals = set(n["q"]) & set().union(*(set(x["q"]) for x in last[-3:]))
            if marks or (src and p is newest) or len(quals) >= 2 or (quals and n["at"] - last[-1]["at"] < 300 and p is newest):
                best, how = p, "its words" if src else "a shared name or word" if marks else "a shared quality"
                break
        if best is None:
            best = {"private": n["private"], "nodes": []}
            paths.append(best)
        n["join"] = how
        best["nodes"].append(n)
        if best is not paths[-1]:
            paths.remove(best); paths.append(best)
    return paths


def summary(p: dict, base: Counter, total: int) -> dict:
    ns, k = p["nodes"], len(p["nodes"])
    share, words = Counter(q for n in ns for q in n["q"]), Counter()
    for n in ns:
        words.update(n["q"])
    carried = [(q, c) for q, c in share.items() if c >= 2 and c >= k * 0.25]
    lift = lambda q, c: (c / k) * (1 + words[q] / k) / (0.35 + base[q] / max(total, 1))         # what is everywhere that day says little about this path
    carried.sort(key=lambda x: -lift(*x))
    named = set().union(*(n.get("named", set()) for n in ns))         # a site said itself: this is a character, an actor, a film
    marks = Counter(m for n in ns for m in n["marks"])
    shared = [m for m, c in sorted(marks.items(), key=lambda x: (x[0] not in named, -x[1], -len(x[0]))) if c >= 2]
    shared = [m for m in shared if not any(m != o and f" {m} " in f" {o} " and marks[o] >= marks[m] * 0.6 for o in shared)][:6]
    ways = Counter("clicked" if n["how"] == "clicked" else "seen, then typed" if any(o["how"] == "seen" for o in n["came"]) else "typed without having seen it that day" for n in ns)
    return {"id": ns[0]["id"], "start": ns[0]["at"], "end": ns[-1]["at"], "private": p["private"], "n": k, "qualities": [q for q, _ in carried[:3]], "shared": shared, "ways": dict(ways),
            "steps": [{"id": n["id"], "at": n["at"], "label": cut(n["label"], 160), "how": n["how"], "q": [q for q, _ in n["q"].most_common(4)], "join": n["join"]} for n in ns]}


def _table(rec: Record) -> None:
    rec.run("CREATE TABLE IF NOT EXISTS path (id TEXT PRIMARY KEY, day TEXT, private INTEGER, qualities TEXT, n INTEGER, reason TEXT DEFAULT '', test INTEGER DEFAULT 0)")


def paths_on(rec: Record, day: str = "", least: int = 3) -> List[dict]:
    """The paths of a day with a question each, and what was answered."""
    _table(rec)
    les = Lessons(rec.home)
    ns = nodes(rec, day)
    ps = join(ns, les.d["words"])
    base = Counter(q for n in ns for q in n["q"])
    said = {x["id"]: x for x in rec.run("SELECT * FROM path")}
    out = []
    for p in ps:
        if len(p["nodes"]) < least:
            continue
        s = summary(p, base, len(ns))
        was = said.get(s["id"], {})
        mine = les.reasons(s["qualities"])
        offer = mine + [a for q in s["qualities"][:2] for a in ASK.get(q, [])] or PLAIN
        out.append({**s, "taught": len(mine), "offer": list(dict.fromkeys(offer))[:5], "reason": was.get("reason", ""), "test": bool(was.get("test"))})
    return sorted(out, key=lambda s: s["start"])


def keep(rec: Record, day: str = "") -> None:
    """The finished paths of a day, as qualities only, so that what comes back over days can be seen."""
    d = day or _dt.date.fromtimestamp(rec.now()).isoformat()
    for s in paths_on(rec, day):
        if s["end"] < rec.now() - 60:
            rec.run("INSERT INTO path (id, day, private, qualities, n) VALUES (?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET qualities=excluded.qualities, n=excluded.n", (s["id"], d, int(s["private"]), json.dumps(s["qualities"]), s["n"]))


def answer(rec: Record, pid: str, day: str = "", reason=None, test=None) -> None:
    """The operator's word on a path: why, or that it was only acted out."""
    _table(rec)
    s = next((x for x in paths_on(rec, day) if x["id"] == pid), None)
    if s is None:
        raise ValueError("that path is gone")
    d = day or _dt.date.fromtimestamp(rec.now()).isoformat()
    rec.run("INSERT OR IGNORE INTO path (id, day, private, qualities, n) VALUES (?,?,?,?,?)", (pid, d, int(s["private"]), json.dumps(s["qualities"]), s["n"]))
    les = Lessons(rec.home)
    if test is not None:
        rec.run("UPDATE path SET test=? WHERE id=?", (int(bool(test)), pid))
    if reason is not None:
        reason = " ".join(str(reason).split())[:200]
        if s["reason"]:
            les.learn(s["qualities"], s["reason"], back=True)
        rec.run("UPDATE path SET reason=? WHERE id=?", (reason, pid))
        if reason and s["qualities"]:
            les.learn(s["qualities"], reason, bool(test if test is not None else s["test"]))


def returning(rec: Record, days: int = 3) -> List[dict]:
    """Qualities that came back on several days, without what was only a test."""
    _table(rec)
    got: dict = {}
    for x in rec.run("SELECT * FROM path WHERE test=0"):
        for q in json.loads(x["qualities"] or "[]"):
            got.setdefault(q, set()).add(x["day"])
    return sorted(({"quality": q, "days": len(d)} for q, d in got.items() if len(d) >= days), key=lambda x: -x["days"])
