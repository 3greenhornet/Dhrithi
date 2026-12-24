"""AI chats put together from the raw log (dhriti/record.py): one question with its answer is one unit, and what was said
in one chat stays in one chat.

Until 2026-12-25 the chats were read off the page by the marks of its parts. ChatGPT renamed them: no answer arrived, and
its passing address for a new chat (/c/local-...) cut chats in two. The raw log had every question and what came back
all along, whatever a site calls its parts. Private windows are included when `record_private` is on; they are read on this
laptop only and never sent anywhere. What holds a listed word or explicit text is placed, but its words are not shown.
"""
from __future__ import annotations

import hashlib
import re
import time
from typing import Dict, List
from urllib.parse import parse_qs, urlsplit

PLACES = {"chatgpt.com": "ChatGPT", "chat.openai.com": "ChatGPT", "claude.ai": "Claude", "gemini.google.com": "Gemini", "chat.deepseek.com": "DeepSeek", "copilot.microsoft.com": "Copilot",
          "grok.com": "Grok", "meta.ai": "Meta AI", "chat.mistral.ai": "Mistral", "poe.com": "Poe", "duck.ai": "Duck.ai", "perplexity.ai": "Perplexity"}
WAIT = 180                      # a new chat has its address by then
_NEW = re.compile(r"^/?(new|app|chat)?/?$|/local-|/new-", re.I)
_BEFORE = re.compile(r"^(?:Worked(?: for [\dhms ]+)?|Thought for [\w ]+|Memory updated|Thinking|Skip|Stopped thinking)?\s*(?:Memory updated\s*)?(?:ChatGPT|Claude|Gemini|DeepSeek|Copilot|Grok) said:\s*", re.I)
_AFTER = re.compile(r"\s*(?:You said:.*|Get responses tailored to you.*|Get smarter responses.*|You.re using our basic model.*|Latest response\b.*|ChatGPT (?:is AI and )?can make mistakes.*|Log in to get answers.*|(?:Skip\s*)?(?:Think(?:ing)?\s*)+(?:Text\s*)?)$", re.I | re.S)
flat = lambda s: " ".join(str(s or "").split())
mark = lambda q: hashlib.sha256(re.sub(r"\W+", "", str(q).lower())[:300].encode()).hexdigest()[:16]         # as chats.Chats._h


def host(url: str) -> str:
    return (urlsplit(str(url or "")).hostname or "").replace("www.", "", 1)


def chat_of(url: str) -> str:
    """The chat an address belongs to: "" for no chat, "?" for a new one that has no address of its own yet."""
    u, h = urlsplit(str(url or "")), host(url)
    if h in PLACES:
        return "?" if _NEW.search(u.path.replace("%3A", ":")) else h + u.path.rstrip("/")
    if re.match(r"google\.", h) and u.path == "/search":
        q = parse_qs(u.query)
        if (q.get("udm") or [""])[0] == "50":           # Google keeps the first question in the address for the whole chat
            return "google/" + mark(flat((q.get("q") or [""])[0]))
    return ""


def clean(answer: str, question: str = "") -> str:
    """What came back without the page around it."""
    a = _BEFORE.sub("", flat(answer))
    for _ in range(3):
        a = _AFTER.sub("", a).strip()
    return a


def gather(rec, since: float = 0.0) -> List[dict]:
    """[{"key", "place", "private", "units": [{"q", "a", "at", "hidden", "entry"}]}], every chat of the raw log."""
    typed = rec.run("SELECT * FROM typed WHERE at>? AND how<>'address' ORDER BY at", (since,))
    opened = [(r["at"], r["private"], r["browser"], chat_of(r["url"])) for r in rec.run("SELECT at, private, browser, url FROM moves WHERE at>? ORDER BY at", (since,))]
    opened = [o for o in opened if o[3] not in ("", "?")]
    chats: Dict[tuple, dict] = {}

    def put(key, place, private, q, a, at, hidden=0, entry=""):
        q = flat(q)
        if len(q) < 2:
            return
        us = chats.setdefault((key, int(private)), {"key": key, "place": place, "private": bool(private), "units": []})["units"]
        same = next((u for u in us if mark(u["q"]) == mark(q)), None)            # one message, reported by the page, the text box and the trail
        if same is None:
            us.append({"q": q, "a": a, "at": at, "hidden": int(hidden), "entry": entry})
        else:
            same.update(at=min(at, same["at"]), hidden=max(int(hidden), same["hidden"]), entry=same["entry"] or entry, a=a if len(a) > len(same["a"]) else same["a"])

    where = {}
    for r in typed:
        h, key = host(r["url"]), chat_of(r["url"])
        if not key and r["how"] != "seen in the chat":
            continue
        if key == "?":
            key = next((k for at, p, b, k in opened if p == r["private"] and b == r["browser"] and k.startswith(h) and 0 <= at - r["at"] <= WAIT), "")
            key = key or f"{h}/new-{r['id']}"
        if key:
            where[(r["private"], mark(r["text"]))] = key
            put(key, PLACES.get(h, "Google AI"), r["private"], r["text"], clean(r["after"]) if h in PLACES else "", r["at"])
    for r in rec.run("SELECT * FROM item WHERE at>? AND (surface='chat' OR answer<>'') AND text<>'' ORDER BY at", (since,)):
        h, key = host(r["url"]), chat_of(r["url"])
        if key in ("", "?"):
            key = where.get((r["private"], mark(r["text"])), "")
        if key and (h in PLACES or key.startswith("google/")):
            put(key, PLACES.get(h, "Google AI"), r["private"], r["text"], clean(r["answer"]), r["at"], r["hidden"], r["entry"])
    for c in chats.values():
        c["units"].sort(key=lambda u: u["at"])
    return sorted(chats.values(), key=lambda c: c["units"][0]["at"])


def follow(home, client=None, hidden=lambda t, answer=False: False, now=time.time, private: bool = False) -> int:
    """Bring the kept chats in step with the raw log. Says how many changed."""
    from .chats import Chats
    from .record import Record
    rec, n = Record(home), 0
    ch = Chats(home, client, now)
    for c in gather(rec, now() - 14 * 86400):
        if private or not c["private"]:
            n += ch.sync(c, hidden)
    return n
