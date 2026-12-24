"""One search over what Dhriti kept: searches and questions, AI chats, lines of thought, the trail, parked thoughts, goals, videos.

Plain words, all of them must occur (a beginning of a word is enough). No model, nothing online, reads only.
Private windows, blocked and listed things are never shown here, only counted: their place is the page Record.
"""
from __future__ import annotations

import datetime as _dt
import re
import sqlite3
from pathlib import Path
from typing import Callable, List

MOST = 12           # of one kind


def rows(db: Path, sql: str, args=()) -> List[dict]:
    if not db.exists():
        return []
    try:
        c = sqlite3.connect(db.as_uri() + "?mode=ro", uri=True, timeout=5)
        try:
            c.row_factory = sqlite3.Row
            return [dict(r) for r in c.execute(sql, args).fetchall()]
        finally:
            c.close()
    except sqlite3.Error:
        return []               # that part was never used here


def near(text: str, words: List[str], size: int = 170) -> str:
    """The piece of a long text where the first word stands."""
    text = " ".join((text or "").split())
    m = re.search(r"\b" + re.escape(words[0]), text, re.I)
    i = max(0, (m.start() if m else 0) - 50)
    return ("… " if i else "") + text[i:i + size] + (" …" if i + size < len(text) else "")


def find(home: Path, q: str, listed: Callable[[str], bool] = lambda t: False, db=None) -> dict:
    home, words = Path(home), re.findall(r"\w+", (q or "").lower())[:8]
    if not words or max(map(len, words)) < 2:
        raise ValueError("write a word of two letters or more")
    if listed(q):
        raise ValueError("words on your block list are not searched")
    pats = [re.compile(r"\b" + re.escape(w), re.I) for w in words]
    out, kept_back = [], 0

    def take(name: str, page: str, got: List[dict], texts: Callable, line: Callable, href: Callable, shut: Callable = lambda r: False):
        nonlocal kept_back
        hits, seen = [], set()
        for r in got:
            whole = " \n".join(x or "" for x in texts(r))
            if not all(p.search(whole) for p in pats):
                continue
            if shut(r) or listed(whole):
                kept_back += 1
                continue
            text, sub = line(r)
            if (text.lower(), sub) in seen:
                continue
            seen.add((text.lower(), sub))
            hits.append({"text": text, "sub": sub, "at": r.get("at"), "href": href(r)})
        if hits:
            out.append({"name": name, "page": page, "n": len(hits), "hits": hits[:MOST]})

    day = lambda at: _dt.date.fromtimestamp(at).isoformat()
    take("Lines of thought", "Noticed", rows(home / "observer.sqlite3", "SELECT t.*, s.at AS began FROM thought t JOIN step s ON s.id=t.line WHERE s.private=0 ORDER BY t.at DESC"),
         lambda r: [r["seems"]], lambda r: (r["seems"], "what a line of thought seems to be about"), lambda r: "/noticed#" + day(r["began"]))
    take("AI chats", "Chats", rows(home / "chats.sqlite3", "SELECT u.*, c.place, c.private FROM unit u JOIN conv c ON c.id=u.conv ORDER BY u.at DESC"),
         lambda r: [r["q"], r["a"]], lambda r: (near(r["q"], words) if any(p.search(r["q"] or "") for p in pats) else near(r["a"], words), (r["place"] or "AI chat") + (", you asked" if any(p.search(r["q"] or "") for p in pats) else ", in the answer")),
         lambda r: "/chats#" + r["conv"], lambda r: r["private"] or r["hidden"])
    take("What you searched, typed and opened", "Record", rows(home / "record.sqlite3", "SELECT id, at, private, hidden, surface, place, text, title FROM item ORDER BY at DESC LIMIT 20000"),
         lambda r: [r["text"], r["title"]], lambda r: (near(r["text"] or r["title"], words), f"{r['place'] or r['surface']}"), lambda r: "/record#" + day(r["at"]), lambda r: r["private"] or r["hidden"])
    take("The trail", "Trail", rows(home / "trail.sqlite3", "SELECT * FROM trail ORDER BY at DESC"),
         lambda r: [r["topic"], r["label"], r.get("ask"), r["guess"]], lambda r: (r["label"] or r["topic"], r["place"] or ""), lambda r: "/trail#" + day(r["at"]))
    if db is not None:
        try:
            parked = [dict(r) for r in db.query("SELECT question AS text, created_at, disposition FROM parking_lot ORDER BY created_at DESC")]
        except Exception:
            parked = []
        take("Parked thoughts", "Dashboard", parked, lambda r: [r["text"]], lambda r: (r["text"], "done" if r["disposition"] else "waiting"), lambda r: "/dashboard#parking")
    from .focus import FocusStore
    f = FocusStore(home)
    take("Goals", "Your day", f.day()["goals"] + f.finished(), lambda r: [r["text"], r.get("note")], lambda r: (r["text"], "finished" if r.get("at") and "covered" in r else "goal"), lambda r: "/day")
    take("Saved videos", "Videos", rows(home / "vidura.sqlite3", "SELECT title, url, source FROM content_item"), lambda r: [r["title"]], lambda r: (r["title"], (r["source"] or "").replace("_", " ")), lambda r: "/vidura")
    return {"q": " ".join(words), "groups": out, "kept_back": kept_back}
