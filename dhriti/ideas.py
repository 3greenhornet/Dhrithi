"""Where an idea came from: for each text that was typed and each name that was clicked, whether the words
had stood in front of the operator before, where, and how long ago. Worked out from the raw record, kept
beside it (table "idea"), never written into it.

seen   the words stood earlier on a saved page or in an AI answer
own    typed by the operator before they stood anywhere
new    on no saved page and in no answer: remembered, or seen where the recorder does not look

"new" is not proof of a memory, and "seen" is not proof that it was noticed. Only the order is certain.
"""
from __future__ import annotations

import re
import threading
import time
from typing import Dict, List

from .record import Record

STOP = set("""a about actually after again all also am an and any are as at be because been before being both but by can could did do does doing done
dont down each even every few for from get give go goes going good got had has have he her here hers him his how i if in into is it its just kind know
let like likes look made make many maybe me mean means more most much my need no not now of off ok on one only or other our out over own please really
right said same say says scene scenes see she should show so some someone something still such suggest sure than that the their them then there these
they thing things think this those though through to too try up us use very want was way we well were what when where which while who whole whom why
will with without would yes yet you your talking feel felt find first last long page next video videos movie movies song""".split())
LINKS = ("tag or category", "link on the page", "recommended", "search result", "suggestion", "link in the text")
BUTTON = re.compile(r"^\W*(next|prev|previous|back|first|last|home|my home|popular|watched|search|delete|remove|cancel|close|open|save|menu|settings|options|more|see more|show more|read more|less|show less|show all|view all|log ?in|log ?out|sign ?(in|up|out)|register|login|share|like|subscribe|download|reply|edit|submit|ok|yes|no)\W*$|^(show|delete|or click|click here)\b", re.I)
FAR = 700               # the newest sources of the day that are looked through


_WORD = re.compile(r"(?:[^\W_]|[\u0300-\u036f\u0900-\u0dff])+")        # the vowel signs of Telugu, Hindi and their neighbours belong to the word


def norm(s) -> str:
    return " " + " ".join(_WORD.findall(str(s or "").lower())) + " "


def sources(rec: Record, day: str = "") -> List[dict]:
    """Everything of a day that could have given an idea, oldest first."""
    out = []
    for x in rec.steps_on(day):
        if x["how"] == "clicked":
            continue
        d = x["detail"]
        for name, text in (("title of a page", x["title"]), ("suggestion under a search box", " , ".join(d.get("suggested", []))), ("title that passed on the screen", " , ".join(d.get("shown", []) + d.get("shown before", []))), ("tag on a page", " , ".join(d.get("tags", []))), ("description of a page", [d.get("description"), d.get("keywords")]),
                           ("offered on a page", " , ".join(d.get("offered", []))), ("text of a page", [d.get("headline"), " , ".join(d.get("headings", [])), d.get("text")])):
            text = norm(" , ".join(t for t in text if t) if isinstance(text, list) else text)
            if len(text) > 3:
                out.append({"at": x["at"], "id": x["id"], "what": name, "text": text, "private": x["private"]})
    out += [{"at": x["at"] + 2, "id": x["id"], "what": "AI answer", "text": norm(x["answer"]), "private": x["private"]} for x in rec.day(day) if x["answer"]]
    out += [{"at": x["at"], "id": x["id"], "what": "typed", "text": norm(x["text"]), "private": x["private"]} for x in rec.typed_on(day) if x["how"] != "address"]
    return sorted(out, key=lambda s: s["at"])


def origin(term: str, at: float, src: List[dict]) -> dict:
    k = norm(term)
    hits = [s for s in src if s["at"] < at - 0.5 and k in s["text"]]
    if not hits:
        return {"term": k.strip(), "how": "new", "what": "", "first": 0, "last": 0, "times": 0, "source": ""}
    seen = [s for s in hits if s["what"] != "typed"]
    how = "seen" if seen and seen[0]["at"] <= hits[0]["at"] else "own"
    near = (seen or hits)[-1]
    return {"term": k.strip(), "how": how, "what": near["what"], "first": hits[0]["at"], "last": near["at"], "times": len({s["id"] for s in hits}), "source": near["id"]}


def terms(text: str, at: float, src: List[dict]) -> List[dict]:
    """The longest pieces that stood somewhere before; what stood nowhere stays together as one piece."""
    if "_" in text and len(text) < 300:         # a tag search: each tag is one piece
        return [origin(t, at, src) for t in text.split() if len(norm(t)) > 3]
    words, out, i, fresh = norm(text).split()[:160], [], 0, []

    def flush():
        while fresh and fresh[0] in STOP:
            fresh.pop(0)
        while fresh and fresh[-1] in STOP:
            fresh.pop()
        if fresh:
            out.append(origin(" ".join(fresh), at, src))
        fresh.clear()

    known = {w: origin(w, at, src)["how"] != "new" for w in set(words) if w not in STOP}
    alone = lambda j: all(known.get(words[k], True) for k in (j - 1, j + 1) if 0 <= k < len(words))      # half of a name that is new is not the name
    while i < len(words):
        best = None
        for n in (4, 3, 2, 1):
            part = words[i:i + n]
            if len(part) < n or part[0] in STOP or part[-1] in STOP or (n == 1 and (len(part[0]) < 4 or not alone(i))):
                continue
            o = origin(" ".join(part), at, src)
            if o["how"] != "new":
                best = (n, o)
                break
        if best:
            flush()
            out.append(best[1])
            i += best[0]
        else:
            if words[i] in STOP:
                flush()
            else:
                fresh.append(words[i])
            i += 1
    flush()
    done, keep = set(), []
    for o in out:
        if o["term"] not in done:
            done.add(o["term"])
            keep.append(o)
    return keep


def _table(rec: Record) -> None:
    rec.run("CREATE TABLE IF NOT EXISTS idea (row TEXT, n INTEGER, at REAL, term TEXT, how TEXT, what TEXT, first REAL, last REAL, times INTEGER, source TEXT, PRIMARY KEY (row, n))")


def keep(rec: Record, day: str = "", settle: float = 45) -> int:
    """Work out what is new of a day. A minute late on purpose: pages and answers arrive after the step."""
    _table(rec)
    done = {x["row"] for x in rec.run("SELECT DISTINCT row FROM idea")}
    until = rec.now() - settle
    todo = [(x["id"], x["at"], x["text"], x["private"]) for x in rec.typed_on(day) if x["how"] != "address" and x["id"] not in done and x["at"] < until]
    clicks = [x for x in rec.steps_on(day) if x["how"] == "clicked" and x["id"] not in done and x["at"] < until and x["label"].count(",") < 3 and len(x["label"]) < 200
              and not BUTTON.match(x["label"]) and re.search(r"[^\W\d_]{3}", x["label"]) and str(x["detail"].get("kind", "")).startswith(LINKS)]
    if not todo and not clicks:
        return 0
    src, rows = sources(rec, day), []
    near = lambda at, private: [s for s in src if s["at"] < at and (private or not s["private"])][-FAR:]       # what a private window showed is not named beside a normal one
    for iid, at, text, private in todo:
        got = terms(text, at, near(at, private)) or [{"term": "", "how": "none", "what": "", "first": 0, "last": 0, "times": 0, "source": ""}]
        rows += [(iid, n, at, o["term"], o["how"], o["what"], o["first"], o["last"], o["times"], o["source"]) for n, o in enumerate(got[:40])]
    for x in clicks:
        o = origin(x["label"][:120], x["at"], near(x["at"], x["private"]))
        rows.append((x["id"], 0, x["at"], o["term"], "clicked", o["what"], o["first"], o["last"], o["times"], o["source"]))
    rec.many("INSERT OR REPLACE INTO idea VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
    return len(rows)


def ideas_on(rec: Record, day: str = "") -> Dict[str, List[dict]]:
    _table(rec)
    ids = [x["id"] for x in rec.typed_on(day)] + [x["id"] for x in rec.moves_on(day)]
    out: Dict[str, List[dict]] = {}
    for a in range(0, len(ids), 400):
        part = ids[a:a + 400]
        for x in rec.run(f"SELECT * FROM idea WHERE row IN ({','.join('?' * len(part))}) AND term<>'' ORDER BY row, n", part):
            out.setdefault(x["row"], []).append(x)
    return out


def ago(s: float) -> str:
    return f"{round(s)} s" if s < 90 else f"{round(s / 60)} min" if s < 5400 else f"{s / 3600:.1f} h"


def say(o: dict, at: float) -> str:
    """One origin in words, without the term itself."""
    if o["how"] == "clicked" and not o["last"]:
        return "first seen on the page where it was clicked"
    if o["how"] == "new" or not o["last"]:
        return "on no saved page before"
    where = f"{o['what']}, {ago(at - o['last'])} before"
    more = f", {o['times']} times since {ago(at - o['first'])} before" if o["times"] > 1 else ""
    return ("your own word earlier; last: " if o["how"] == "own" else "seen before: ") + where + more


def start(home) -> None:
    def go():
        time.sleep(60)
        while True:
            try:
                keep(Record(home))
                from . import paths
                paths.keep(Record(home))
            except Exception as e:
                print(f"ideas not worked out: {type(e).__name__}", flush=True)
            time.sleep(120)
    threading.Thread(target=go, daemon=True, name="dhriti-ideas").start()
