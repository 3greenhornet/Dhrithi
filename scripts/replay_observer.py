"""Give an empty observer the days of a browser's own history, one step after another, and measure what it says.

For designing and testing only: nothing it reads is put into anybody's Dhriti, and nothing is printed unless asked for.
Two kinds of answers to compare with:
  clicks   the browser knows which page opened which. That is hidden from the observer, which has to find it.
  labels   a reader said for typed steps where they came from (<home>/observer_labels.json: numbers only, no text)

    python scripts/replay_observer.py                      the measures, next to the simple methods
    python scripts/replay_observer.py --show 2026-11-02    the steps of a day (only for a review the operator asked for)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dhriti.steps import read  # noqa: E402

EPOCH = 11644473600


def load(base=None, since: float = 0.0) -> list:
    """The steps of all profiles, oldest first. `led` is the step whose page was open when this one was opened by a click."""
    base = Path(base or os.environ.get("LOCALAPPDATA", ""))
    out = []
    for name in ("BraveSoftware/Brave-Browser", "Google/Chrome", "Microsoft/Edge"):
        for f in sorted((base / name / "User Data").glob("*/History")):
            try:
                c = sqlite3.connect(f"file:{f.as_posix()}?mode=ro&immutable=1", uri=True)
                rows = c.execute("SELECT v.id, v.visit_time/1000000.0-?, u.url, u.title, v.from_visit, v.opener_visit, v.transition FROM visits v JOIN urls u ON u.id=v.url ORDER BY v.visit_time, v.id", (EPOCH,)).fetchall()
            except sqlite3.Error:
                continue
            of, seen, back, who = {}, {}, {}, f"{name[:5]}{f.parent.name}"
            for vid, at, url, title, came, opener, tr in rows:
                back[vid] = came or opener
                got = read(url, title)
                if not got or len(got[2]) < 2 or at < since:
                    continue
                k = (got[0], got[1], got[2].lower())
                led, n = back[vid], 0
                while led and led not in of and n < 8:         # over redirects and pages that are no step
                    led, n = back.get(led), n + 1
                led = of.get(led) if led else None
                if k in seen and at - seen[k]["at"] < 86400 / 2:       # looked at again: the same step
                    of[vid] = seen[k]
                    seen[k]["again"].append(at)
                    continue
                s = {"id": f"{who}/{vid}", "at": at, "kind": got[0], "surface": got[1], "text": got[2][:600], "tab": led["id"] if led else "",
                     "led": led["id"] if led and got[0] in ("video", "page") and tr & 0xFF in (0, 3, 4, 7) else "", "again": [], "says": ""}
                of[vid] = seen[k] = s
                out.append(s)
    return sorted(out, key=lambda s: s["at"])


def fast() -> None:
    """Months in a minute: the same sums with numpy, for this script only."""
    import numpy as np
    from dhriti import interests, links
    links.dot = interests.dot = lambda a, b: float(np.dot(a, b))
    interests.normalize = lambda v: np.array(v, dtype="float32") / (float(np.linalg.norm(v)) or 1.0)


def replay(st: list, vec: dict, weights=None, hide=frozenset(), shares=False, know=None):
    """Every step in its order, given to an observer that knows nothing yet."""
    from dhriti.links import Links
    fast()
    k, out, todo = Links(weights, know), {}, []
    for s in st:
        todo += [(s["at"], 0, s)] + [(a, 1, s) for a in s["again"]]
    for at, again, s in sorted(todo, key=lambda x: (x[0], x[1])):
        if again:
            k.again(s["id"], at)
            continue
        step = {**s, "vec": vec.get(s["text"][:300]), "led": "" if s["id"] in hide else s["led"]}
        if shares and s["id"] in shares:
            out.setdefault("shares", {})[s["id"]] = k.shares(k.prepare(step))
        out[s["id"]] = k.read(step)
    return out


def simple(st: list, vec: dict) -> dict:
    """The simple methods it has to beat."""
    from dhriti.links import words
    from dhriti.semantic import dot
    out = {n: {} for n in ("the step before", "a pause of 30 min", "a word in common", "meaning alone")}
    for j, s in enumerate(st):
        if s["kind"] not in ("search", "ask"):
            continue
        last = st[max(0, j - 40):j][::-1]
        if not last:
            continue
        w, v = set(words(s["text"])), vec.get(s["text"][:300])
        near = max(((dot(v, vec[c["text"][:300]]), c["id"]) for c in last if c["text"][:300] in vec), default=(0, "")) if v is not None else (0, "")
        out["the step before"][s["id"]] = last[0]["id"]
        out["a pause of 30 min"][s["id"]] = last[0]["id"] if s["at"] - last[0]["at"] < 1800 else ""
        out["a word in common"][s["id"]] = next((c["id"] for c in last if w & set(words(c["text"]))), "")
        out["meaning alone"][s["id"]] = near[1] if near[0] >= 0.65 else ""
    return out


def score(said: dict, labels: dict, text: dict) -> str:
    """said: id -> parent id or "". Right: one of the steps the reader named, or none where the reader said new.
    The reader saw one day at a time: the very same words found on an earlier day are right too."""
    ok = {i: said.get(i, "") in (p or [""]) or bool(said.get(i)) and text[said[i]] == text[i] for i, p in labels.items()}
    new = [ok[i] for i, p in labels.items() if not p]
    old = [ok[i] for i, p in labels.items() if p]
    pc = lambda x: f"{sum(x)}/{len(x)} ({100 * sum(x) / max(1, len(x)):.0f}%)"
    return f"all {pc(list(ok.values()))}   came from something {pc(old)}   new {pc(new)}"


def vectors(texts: set, home: Path) -> dict:
    """Their meanings from the local model, kept under a fingerprint (no text) so that a second run is quick."""
    import hashlib
    import pickle
    import tempfile
    import numpy as np
    from dhriti.semantic import SidecarClient, normalize
    f = Path(tempfile.gettempdir()) / "dhriti_replay_vectors.pkl"
    have = pickle.loads(f.read_bytes()) if f.exists() else {}
    key = lambda t: hashlib.sha1(t.encode()).hexdigest()
    todo, c = sorted(t for t in texts if key(t) not in have), SidecarClient(home, timeout=240)
    for i in range(0, len(todo), 64):
        have.update((key(t), np.array(normalize(v), dtype="float32")) for t, v in zip(todo[i:i + 64], c.embed(todo[i:i + 64])))
        f.write_bytes(pickle.dumps(have))
    return {t: have[key(t)] for t in texts}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--show", default="", help="a day: its steps, one per line")
    ap.add_argument("--part", default="tune", choices=("tune", "judge"), help="judge only once per change: it is the exam")
    ap.add_argument("--home", default=str(Path.home() / ".dhriti"))
    ap.add_argument("--know", default="", help="folder with knowledge.sqlite3, if not the home")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    st, day = load(), lambda s: dt.date.fromtimestamp(s["at"])
    if a.show:
        for i, s in enumerate(x for x in st if day(x).isoformat() == a.show):
            print(i, dt.datetime.fromtimestamp(s["at"]).strftime("%H:%M"), s["kind"], s["text"][:90])
        return
    labels = json.loads((Path(a.home) / "observer_labels.json").read_text())[a.part]
    labels = {i: p for i, p in labels.items() if i in {s["id"] for s in st}}
    want = {day(s) - dt.timedelta(days=n) for s in st if s["id"] in labels for n in (0, 1)}
    st = [s for s in st if day(s) in want]              # the labelled days, each with the day before it
    vec, text = vectors({s["text"][:300] for s in st}, Path(a.home)), {s["id"]: s["text"].lower() for s in st}
    print(f"{len(st)} steps, {len(labels)} of them labelled ({a.part})")
    for n, said in simple(st, vec).items():
        print(f"{n:20}", score(said, labels, text))
    got = replay(st, vec)
    print(f"{'the observer':20}", score({i: got[i]["parent"] for i in labels}, labels, text))
    from dhriti.knowledge import load as encyclopedia
    know = encyclopedia(a.know or a.home)
    if know:
        got = replay(st, vec, know=know)
        print(f"{'and an encyclopedia':20}", score({i: got[i]["parent"] for i in labels}, labels, text), f"  asked it for {sum(got[i]['bridge'] == 'known' for i in labels)}")
    sure = {i: p for i, p in labels.items() if got[i]["sure"] != "maybe"}
    print(f"{'when it commits':20}", score({i: got[i]["parent"] for i in sure}, sure, text))


if __name__ == "__main__":
    main()
