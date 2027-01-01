"""One clean list of steps out of the raw record: what was searched, asked, watched or opened, in its order.

It only reads. A reload, a way back or a look at a tab that was open already is the same step once more, not a new
one. Something a site started by itself is marked: it was not chosen. Sign-in, bank and mail pages are no steps.
"""
from __future__ import annotations

import re
from typing import Dict, List, Optional
from urllib.parse import parse_qs, parse_qsl, urlencode, urlsplit, urlunsplit

from .record import PERSONAL, Record
from .talks import WAIT, chat_of

SAME = 43200            # the same thing within half a day is one step
SKIP = re.compile(r"(^|\.)(accounts|mail|myaccount|myactivity|payments|pay)\.|(^|\.)localhost$|^127\.", re.I)
AI = re.compile(r"chatgpt\.com|claude\.ai|gemini\.google|chat\.deepseek|chat\.z\.ai|chat\.qwen|perplexity\.ai|copilot\.microsoft", re.I)
EMPTY = {"chatgpt", "claude", "google gemini", "deepseek", "new chat", "new tab", "qwen", "youtube", "youtube music", "google", "blocked by cold turkey", "google keep", "google docs", "dhriti", "redirect", "redirecting", "loading", "just a moment", "please wait", "loading your content"}
_JUNK_TITLE = re.compile(
    r"^(redirect(ing)?\.{0,3}|loading( your content)?\.{0,3}|please wait\.{0,3}|just a moment\.{0,3}|\d+\s+notifications?|https?://\S+)$",
    re.I,
)
OPENED = ("link", "form", "inside the site", "new tab from a link", "redirect", "search in the address bar", "bookmark", "address bar", "other")
AGAIN = ("back or forward", "switched to this tab", "came back to the browser", "reload")
# Share/tracking/UI query params that sites or browsers routinely strip or rewrite in Referer headers.
_NOISE_PARAM = re.compile(
    r"^(usp|utm_\w+|fbclid|gclid|si|feature|ref|ref_src|mc_cid|mc_eid|igshid|hl|authuser|pli|source|ved|ei|oq|gs_lcrp|sclient|sca_esv|sa|rct|ust|usg|uact)$",
    re.I,
)


def _clean_url(url: str) -> str:
    """URL with fragment, trailing slash, and share/tracking params removed so Referer headers still match."""
    if not url:
        return ""
    try:
        u = urlsplit(url)
    except ValueError:
        return ""
    if not u.scheme.startswith("http") or not u.hostname:
        return ""
    keep = [(k, v) for k, v in parse_qsl(u.query, keep_blank_values=False) if not _NOISE_PARAM.match(k)]
    return urlunsplit((u.scheme.lower(), u.netloc.lower(), u.path.rstrip("/") or "/", urlencode(sorted(keep)), ""))


def read(url: str, title: str) -> Optional[tuple]:
    """An address as a step: (kind, surface, text), or None for what is no step."""
    try:
        u = urlsplit(url)
    except ValueError:
        return None
    h, q = (u.hostname or "").replace("www.", "", 1), parse_qs(u.query)
    t = " ".join(re.sub(r"^\(\d+\) ", "", title or "").split())
    if not h or not u.scheme.startswith("http") or SKIP.search(h) or PERSONAL.search(h):
        return None
    said = lambda k: " ".join((q.get(k) or [""])[0].split())
    if h.endswith("youtube.com"):
        if u.path == "/results":
            return ("search", "YouTube", said("search_query")) if said("search_query") else None
        if u.path.startswith(("/watch", "/shorts")):
            t = re.sub(r" - YouTube$", "", t)
            music = h.startswith("music.") or t.endswith("| YouTube Music")
            t = re.sub(r" \| YouTube Music$", "", t)
            return None if t.lower() in EMPTY or not t else ("music" if music else "video", "YouTube", t)
        return None
    if re.match(r"google\.", h) and u.path == "/search":
        m = (q.get("udm") or q.get("tbm") or [""])[0]
        if said("q"):
            return ("ask" if m == "50" else "search", "Google AI" if m == "50" else "Google Images" if m in ("2", "isch") else "Google", said("q"))
        if (q.get("lns_surface") or [""])[0] or (q.get("source") or [""])[0].startswith("lns."):
            return ("search", "Google Lens", t or "Google Lens search")
        return None
    if h in ("bing.com", "duckduckgo.com", "search.brave.com") and said("q"):
        return "search", h, said("q")
    if AI.search(h):
        return ("chat", h, t) if len(u.path) > 6 and t.lower() not in EMPTY else None
    if re.match(r"google\.", h) or t.lower() in EMPTY or _JUNK_TITLE.match(t):
        return None
    return ("page", h, t) if t and len(u.path) > 1 else None


def steps(rec: Record, day: str = "", prior_urls: Optional[Dict[tuple, str]] = None) -> List[dict]:
    """The steps of a day from the raw log, oldest first, each with the times it was looked at again."""
    out: List[dict] = []
    seen: Dict[tuple, dict] = {}
    at_url: Dict[tuple, dict] = {}          # the step an address belongs to (exact and cleaned)
    of_row: Dict[str, dict] = {}            # the step a raw row belongs to

    def find_url(private, url: str, allow_prior: bool = True) -> Optional[dict]:
        if not url:
            return None
        hit = at_url.get((private, url))
        if hit is not None:
            return hit
        c = _clean_url(url)
        if c:
            hit = at_url.get((private, c))
            if hit is not None:
                return hit
        if allow_prior and prior_urls:
            pid = prior_urls.get((bool(private), url)) or (prior_urls.get((bool(private), c)) if c else None)
            if pid:
                return {"id": pid}
        return None

    def remember_url(private, url: str, s: dict) -> None:
        if not url:
            return
        at_url[(private, url)] = s
        c = _clean_url(url)
        if c:
            at_url[(private, c)] = s

    def put(row, got, by="", came="", **more):
        kind, surface, text = got
        k = (row["private"], kind, surface, text.lower()[:300])
        s = seen.get(k)
        if s and row["at"] - s["last"] < SAME:
            if row["at"] - s["last"] > 20:
                s["again"].append(row["at"])
            s["last"] = max(s["last"], row["at"])
        else:
            led = find_url(row["private"], came) if came and kind in ("video", "music", "page", "chat", "ask", "search") else None
            s = seen[k] = {"id": row["id"], "at": row["at"], "last": row["at"], "private": bool(row["private"]), "kind": kind, "surface": surface, "text": text[:600], "says": "", "again": [], "url": row["url"],
                           "led": led["id"] if led and led is not s and led["id"] != row["id"] and not by.startswith("typed") else "", "saw": [], "self": False, **more}
            out.append(s)
        of_row[row["id"]] = s
        return s

    rows = [(x["at"], 1, x) for x in rec.steps_on(day)] + [(x["at"], 0, x) for x in rec.typed_on(day) if x["how"] != "address"]
    for _, typed, x in sorted(rows, key=lambda r: (r[0], r[1])):
        if not typed:
            h = (urlsplit(x["url"]).hostname or "").replace("www.", "", 1)
            if not h or SKIP.search(h) or PERSONAL.search(h) or len(x["text"].strip()) < 2:
                continue
            got = read(x["url"], "")
            text = " ".join(x["text"].split())
            if AI.search(h) or (got and got[0] == "ask") or x["how"] == "seen in the chat":
                got = ("ask", "Google AI" if h.startswith("google.") else h, text)
            elif h.startswith("google."):
                got = ("search", got[1] if got else "Google", text)
            else:
                got = ("search", "YouTube" if h.endswith("youtube.com") else h, text)
            s = put(x, got)
            u = urlsplit(x["url"])
            if len(u.path) > 6 or u.query:          # keep chat/search URLs (incl. local-chatgpt: temp IDs), never bare homepages
                remember_url(x["private"], x["url"], s)
            continue
        if x["how"] in AGAIN:
            s = find_url(x["private"], x["url"], allow_prior=False)
            if s and x["at"] - s["last"] > 20:
                s["again"].append(x["at"])
                s["last"] = x["at"]
            continue
        got = read(x["url"], x["title"]) if x["how"] in OPENED else None
        if got:
            by = x["by"]
            s = put(x, got, by, x["came"], self=x["how"] == "inside the site" and got[0] in ("video", "music") and by.startswith("no click"))
            s["how"] = s.get("how") or x["how"]
            s["by"] = s.get("by") or by
            d = x["detail"]
            s["description"] = s.get("description") or str(d.get("description", ""))[:300]
            raw_tags = [str(t).strip().lower() for t in (d.get("tags") or [])[:30] if str(t).strip()]
            if raw_tags:
                s["tags"] = list(dict.fromkeys((s.get("tags") or []) + raw_tags))[:30]
            if d.get("auto_redirect"):
                s["auto_redirect"] = True
            if d.get("from_opener"):
                s["from_opener"] = True
            s["says"] = s["says"] or " , ".join([str(d.get("description", ""))[:300], *[str(t) for t in (d.get("tags") or [])[:30]]]).strip(" ,")
            remember_url(x["private"], x["url"], s)
        elif x["how"] == "clicked" and x["id"] not in of_row:
            of_row[x["id"]] = find_url(x["private"], x["came"] or x["url"], allow_prior=False)
    for s in out:                           # classify environmental vs. deliberate origin (L-14)
        from .event_model import classify_origin
        dwell = max(0.0, float(s.get("last", s["at"]) - s["at"]))
        by_s = str(s.get("by") or "").lower()
        is_click = by_s.startswith("clicked")
        click_kind = by_s.split(":", 1)[1].strip() if ":" in by_s else by_s
        is_ad = "advertisement" in click_kind or "advertisement" in by_s
        is_rec = "recommended" in click_kind or "recommended" in by_s
        is_autoplay = bool(s.get("self"))
        is_redirect = bool(s.get("auto_redirect")) or str(s.get("how") or "") == "redirect"
        origin, outcome, conf = classify_origin(
            typed_query=s["kind"] in ("search", "ask") and not is_autoplay and not is_redirect and not is_ad,
            clicked_link=bool(s.get("led")) and not is_autoplay and not is_redirect and not is_ad and not is_rec,
            user_clicked=is_click,
            from_recommendation=is_rec,
            from_ad_element=is_ad,
            auto_redirect=is_autoplay or is_redirect,
            closed_quickly_and_returned=dwell < 10.0 and not s.get("again") and (is_autoplay or is_redirect or is_ad),
            dwell_secs=dwell,
        )
        s["origin"], s["outcome"], s["origin_confidence"] = origin, outcome, conf
    for s in out:                           # what was said in one chat belongs to one chat; a new one gets its address a little later
        if s["kind"] in ("ask", "chat"):
            k = chat_of(s["url"])
            if k == "?":
                h = (urlsplit(s["url"]).hostname or "").replace("www.", "", 1)
                k = next((c for at, typed, x in rows if typed and bool(x["private"]) == s["private"] and 0 <= at - s["at"] <= WAIT and (c := chat_of(x["url"])) not in ("", "?") and c.startswith(h)), "")
            s["chat"] = k
    # where the words stood before (dhriti/ideas.py worked it out from the pages themselves)
    if rec.run("SELECT 1 FROM sqlite_master WHERE name='idea'"):
        ids = {i: s for i, s in of_row.items() if s and s["kind"] in ("search", "ask")}
        src = {x["id"]: x for x in rec.day(day)}
        for i, s in ids.items():
            for o in rec.run("SELECT source, term FROM idea WHERE row=? AND how='seen' AND source<>''", (i,)):
                p = of_row.get(o["source"])
                if p is None and o["source"] in src:            # an AI answer: kept with the question
                    it = src[o["source"]]
                    p = next((z for z in reversed(out) if z["private"] == bool(it["private"]) and z["text"].lower() == " ".join(it["text"].split()).lower()[:600]), None)
                if p is not None and p is not s and p["at"] < s["at"] and (" " in o["term"] or len(o["term"]) > 5):
                    s["saw"].append(p["id"])
    return out
