"""The pattern notebook: what repeats, said with its evidence — and the three kept apart.

The law this file is built on: what happened, what it may mean, and what may be done about it are
three different things, and they never blur.

    Observation    what a day actually shows: steps, switches, hours, sites — recorded, with their day.
    Interpretation    a candidate reading of a repeat, with its sureness and its counts. It is a maybe,
                   never a diagnosis, never a label attached to the person; under three times it
                   carries the words "it may be chance" by law.
    Authority     what Dhriti may DO about it. Nothing repeats itself into permission: only a promise
                   the person tied, a belief they kept, or an ask they answered grants an act.

Kinds of repeats (each a different question):
    topic          returned to, with or without an end
    sequence       the same order again: begun, then left for the same place
    interruption   the same thing that keeps cutting in
    unfinished     matters that stay half-done, questions never answered to the end
    conflict       days that keep going against a sentence the person kept
    changing       a repeat that is growing, shrinking or changing form

New behaviour is its own pattern, never forced into an old one (the detective's second law: when
the new event fits nothing, it gets its own page — the case is open, not closed by force).
"""
from __future__ import annotations

import json
import threading
import time
import uuid
from pathlib import Path
from typing import Dict, List, Optional

KINDS = ("topic", "sequence", "interruption", "unfinished", "conflict", "changing")
# the words that say a site is a leaving-place (kept in one place, plain)
LEAVING = ("youtube", "instagram", "facebook", "netflix", "reddit", "x.com", "twitter", "tiktok", "hotstar", "primevideo")
# minutes between beginning and leaving that still count as "left it soon after it began"
SOON = 15

_lock = threading.RLock()


_TLD_EXT = None


def _get_tld_ext():
    global _TLD_EXT
    if _TLD_EXT is None:
        import tldextract
        _TLD_EXT = tldextract.TLDExtract(suffix_list_urls=())
    return _TLD_EXT


def _is_leaving(site: str, extra: tuple = ()) -> bool:
    s = site.strip().lower()
    pool = (*LEAVING, *(x.strip().lower() for x in extra if x))
    try:
        ext = _get_tld_ext()(s)
        reg = f"{ext.domain}.{ext.suffix}" if ext.domain and ext.suffix else (ext.domain or s)
        dom = ext.domain or s
        for x in pool:
            if s == x or reg == x or dom == x:
                return True
            if x.endswith((".com", ".in", ".org", ".net", ".io", ".example")) and reg == x:
                return True
        return False
    except Exception:
        return any(s == x or s.endswith("." + x) or s.startswith(x + ".") or ("." + x + ".") in s for x in pool)


def _promise_sites(home: Path) -> tuple:
    """Extend the leaving-site list dynamically with domains the person tied in promises.py."""
    try:
        from .promises import Promises
        sites = {s.removeprefix("www.") for p in Promises(home).all() for s in p.get("sites") or []}
        return tuple(sorted(sites))
    except Exception:
        return ()


class Patterns:
    def __init__(self, home, now=None):
        self.home, self.now_fn = Path(home), now or (lambda: time.strftime("%Y-%m-%d"))
        self.file = self.home / "patterns.json"

    # ------------------------------------------------------------ the store
    def load(self) -> dict:
        try:
            d = json.loads(self.file.read_text(encoding="utf-8"))
            return d if isinstance(d, dict) and isinstance(d.get("patterns"), list) else {"patterns": []}
        except (OSError, ValueError):
            return {"patterns": []}

    def _save(self, d: dict) -> None:
        self.home.mkdir(parents=True, exist_ok=True)
        tmp = self.file.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.file)

    # ------------------------------------------------------------ the notebook
    def see(self, kind: str, what: str, where: str = "", day: Optional[str] = None, words: Optional[List[str]] = None) -> dict:
        """One observation, written into the pattern it belongs to — or into its own new page.
        Match: same kind and enough shared words. No match: a new pattern (the second law)."""
        if kind not in KINDS:
            raise ValueError(f"kind must be one of {KINDS}")
        day = day or self.now_fn()
        what, where, words = str(what or "")[:160], str(where or "")[:80], [str(w).lower()[:40] for w in (words or []) if w]
        with _lock:
            d = self.load()
            best, best_n = None, 0
            for p in d["patterns"]:
                if p["kind"] != kind or p["state"] != "open":
                    continue
                shared = len(set(words) & set(p["words"]))
                if shared > best_n and shared >= max(1, min(2, len(p["words"]))):
                    best, best_n = p, shared
            if best:
                best["observations"].append({"day": day, "what": what, "where": where})
                best["last"] = day
                best["times"] += 1
                best["words"] = sorted({*best["words"], *words})[:24]
                p = best
            else:
                p = {"id": uuid.uuid4().hex[:8], "kind": kind, "words": words[:12], "reading": "",
                     "observations": [{"day": day, "what": what, "where": where}],
                     "times": 1, "since": day, "last": day, "state": "open", "authority": ""}
                d["patterns"].append(p)
            self._save(d)
        return self.plain(p)

    def plain(self, p: dict) -> dict:
        """One pattern as it may be shown: the reading (if any), the counts, the evidence, and the
        coincidence line the law demands while the count is under three."""
        return {"id": p["id"], "kind": p["kind"], "words": p["words"], "reading": p["reading"],
                "times": p["times"], "since": p["since"], "last": p["last"], "state": p["state"],
                "may_be_chance": p["times"] < 3,
                "evidence": p["observations"][-12:],
                "authority": p.get("authority", "") or "nothing — noted only"}

    def read(self, pid: str, reading: str) -> dict:
        """Write the candidate reading of a repeat — in plain words, as a maybe. It never becomes
        a label: it sits beside the evidence, and the person may strike it."""
        with _lock:
            d = self.load()
            p = next((x for x in d["patterns"] if x["id"] == pid), None)
            if not p:
                raise ValueError("no such pattern")
            p["reading"] = " ".join(str(reading or "").split())[:200]
            self._save(d)
        return self.plain(p)

    def strike(self, pid: str) -> dict:
        """A pattern struck by the person: it is never said again, but the observations stay."""
        with _lock:
            d = self.load()
            p = next((x for x in d["patterns"] if x["id"] == pid), None)
            if not p:
                raise ValueError("no such pattern")
            p["state"] = "struck"
            self._save(d)
        return self.plain(p)

    # ------------------------------------------------------------ authority (the third part)
    def authority_for(self, pid: str, grants: List[dict]) -> dict:
        """What may be DONE about a pattern. grants: [{text, kind}] — promises tied and beliefs kept,
        each in the person's own words. A pattern only gains authority by standing under one; a
        reading alone grants nothing, ever."""
        with _lock:
            d = self.load()
            p = next((x for x in d["patterns"] if x["id"] == pid), None)
            if not p:
                raise ValueError("no such pattern")
            under = [g for g in grants if any(w in str(g.get("text", "")).lower() for w in p["words"])]
            p["authority"] = under[0]["text"][:160] if under else ""
            self._save(d)
        return {"id": pid, "may_do": bool(under), "under": p["authority"] or None,
                "said_as": "you tied this yourself: \u201c" + p["authority"] + "\u201d" if p["authority"] else
                           "nothing was granted — it stays a note in the cold book"}

    # ------------------------------------------------------------ the detective
    def common(self, observations: List[dict]) -> dict:
        """What do these have in common? Given observations with words, the shared ones come back as
        the candidate thread — no more than the words themselves say, and 'it may be chance' while
        fewer than three stand under it."""
        if not observations:
            return {"shared": [], "times": 0, "may_be_chance": True, "reading": ""}
        sets = [set(str(w).lower()[:40] for w in (o.get("words") or []) if w) for o in observations]
        common = set.intersection(*sets) if sets else set()
        shared = sorted(common)
        # the reading says the words in the order they were first seen, not alphabetically —
        # the thread is what the person followed, and they followed it in that order
        seen_first = []
        for o in observations:
            for w in (o.get("words") or []):
                wl = str(w).lower()[:40]
                if wl in common and wl not in seen_first:
                    seen_first.append(wl)
        times = len(observations)
        reading = ("returns to " + ", ".join(seen_first[:4])) if common and times >= 3 else ""
        return {"shared": shared[:12], "times": times, "may_be_chance": times < 3,
                "reading": reading or ("a thread, not yet said — too few times" if common else "nothing shared")}

    # ------------------------------------------------------------ avoidance candidates (a sequence, never a motive)
    def avoidance(self, days: List[dict]) -> Optional[dict]:
        """days: [{day, goal_words: [..], begun bool (a step matched the goal), left_for site,
        minutes_before_leaving, came_back bool}]. The signal: work began, and within a quarter
        hour it was left for a known leaving-place, and it did not come back that hour. Twice or
        more and it is a candidate — worded as what happened, never as why. Under three times it
        carries the chance line. Never a label; the person may strike the whole page."""
        pool = _promise_sites(self.home)
        lefts = [d for d in days or [] if d.get("begun") and d.get("left_for")
                 and _is_leaving(str(d.get("left_for", "")), pool)
                 and float(d.get("minutes_before_leaving", 0)) <= SOON and not d.get("came_back")]
        if len(lefts) < 2:
            return None
        places = sorted({str(d["left_for"]).lower() for d in lefts})
        what = f"begun, then left for {', '.join(places)} within {SOON} minutes"
        have_days = {o["day"] for p in self.load()["patterns"]
                     if p["kind"] == "sequence" and p["state"] == "open"
                     for o in p["observations"] if o.get("what") == what}
        out = None
        for d in lefts:                       # each leaving is one observation of its own day
            if d["day"] in have_days:
                continue
            out = self.see("sequence", what, "the day's record", day=d["day"],
                           words=[w for w in (d.get("goal_words") or [])][:12] or places)
        if out is None:
            return next((self.plain(p) for p in self.load()["patterns"]
                         if p["kind"] == "sequence" and p["state"] == "open"
                         and any(o.get("what") == what for o in p["observations"])), None)
        if not out["reading"]:
            self.read(out["id"], f"begun, then left for {', '.join(places)} — {len(lefts)} times, said as counting, not as why")
            out = self.plain(next(x for x in self.load()["patterns"] if x["id"] == out["id"]))
        return out

    # ------------------------------------------------------------ general sequence mining (PrefixSpan)

    @staticmethod
    def _is_subsequence(needle, haystack) -> bool:
        it = iter(haystack)
        return all(any(value == candidate for candidate in it) for value in needle)


    @staticmethod
    def mine_sequences(sequences: List[List[str]], min_support: int = 2, min_len: int = 2,
                       limit: int = 10, closed: bool = True) -> List[dict]:
        """Mine recurring ordered subsequences with a small local PrefixSpan-style search.

        Support counts distinct sessions. Closed mode removes a sequence only
        when a longer sequence has exactly the same supporting sessions.
        """
        clean = []
        for seq in sequences or []:
            row = [str(x).strip().lower() for x in (seq or []) if str(x).strip()]
            if row:
                clean.append(row[:100])
        if len(clean) < min_support:
            return []

        patterns = {}
        def grow(prefix, projected):
            if len(prefix) >= 12 or len(patterns) >= 5000:
                return
            positions = {}
            for session_id, suffix in projected:
                seen = set()
                for pos, token in enumerate(suffix):
                    if token not in seen:
                        positions.setdefault(token, []).append((session_id, suffix[pos + 1:]))
                        seen.add(token)
            for token in sorted(positions):
                if len(patterns) >= 5000:
                    break
                rows = positions[token]
                support_ids = frozenset(session_id for session_id, _ in rows)
                if len(support_ids) < min_support:
                    continue
                pat = prefix + (token,)
                patterns[pat] = support_ids
                grow(pat, rows)

        grow((), list(enumerate(clean)))
        candidates = {pat: ids for pat, ids in patterns.items() if len(pat) >= min_len}
        if closed:
            candidates = {
                pat: ids for pat, ids in candidates.items()
                if not any(len(other) > len(pat) and other_ids == ids
                           and Patterns._is_subsequence(pat, other)
                           for other, other_ids in candidates.items())
            }
        rows = sorted(candidates.items(), key=lambda item: (-len(item[1]), -len(item[0]), item[0]))
        return [{"steps": list(pat), "times": len(ids), "may_be_chance": len(ids) < 3}
                for pat, ids in rows[:max(0, limit)]]

    @classmethod
    def discovery_cards(cls, sessions: List[dict], min_support: int = 2, min_len: int = 2, limit: int = 8) -> List[dict]:
        """Turn BIDE closed sequences into inspectable habit/workflow cards (synthesized from
        Screenpipe's discovery report shape: trigger -> handoffs -> frequency/active time ->
        exceptions -> explicit evidence gaps). Zero motive guessing, never auto-acts.

        Each session: {"day": str, "steps": [str, ...], "minutes": float (optional), "returned": bool (optional)}.
        """
        valid = [s for s in (sessions or []) if isinstance(s, dict) and len(s.get("steps") or []) >= min_len]
        seqs = [[str(x).strip().lower() for x in s["steps"] if x] for s in valid]
        mined = cls.mine_sequences(seqs, min_support=min_support, min_len=min_len, limit=limit, closed=True)
        cards: List[dict] = []
        for m in mined:
            pat = m["steps"]
            matched = []
            exceptions = []
            for s, norm_steps in zip(valid, seqs):
                it = iter(norm_steps)
                if all(tok in it for tok in pat):
                    matched.append(s)
                elif pat[0] in norm_steps:
                    exceptions.append(s.get("day", ""))
            has_mins = any(s.get("minutes") is not None for s in matched)
            active_mins = round(sum(float(s.get("minutes") or 0.0) for s in matched), 1) if has_mins else None
            has_return_info = any("returned" in s for s in matched)
            gaps: List[str] = []
            if m["may_be_chance"]:
                gaps.append("fewer than 3 observations — may be chance")
            if not has_mins:
                gaps.append("no active-time spans recorded yet")
            if not has_return_info:
                gaps.append("no return-to-goal observation recorded")
            cards.append({
                "trigger": pat[0],
                "steps": pat,
                "handoffs": [f"{a} -> {b}" for a, b in zip(pat, pat[1:])],
                "times": m["times"],
                "may_be_chance": m["may_be_chance"],
                "days": sorted({str(s.get("day") or "") for s in matched if s.get("day")}),
                "active_minutes": active_mins,
                "exceptions": len(exceptions),
                "evidence_gaps": gaps,
            })
        return cards

    # ------------------------------------------------------------ local topic shifts (ruptures)
    @staticmethod
    def topic_shifts(vectors: List[List[float]], pen: float = 1.0) -> List[int]:
        """Find sharp adjacent embedding changes locally, without optional dependencies.

        The penalty is a cosine-distance threshold. No model or network call is made.
        """
        if not vectors or len(vectors) < 4:
            return []
        import math
        shifts = []
        for i in range(1, len(vectors)):
            left, right = vectors[i - 1], vectors[i]
            if not left or len(left) != len(right):
                continue
            try:
                dot = sum(float(a) * float(b) for a, b in zip(left, right))
                nl = math.sqrt(sum(float(a) ** 2 for a in left))
                nr = math.sqrt(sum(float(b) ** 2 for b in right))
                if not nl or not nr:
                    continue
                distance = 1.0 - max(-1.0, min(1.0, dot / (nl * nr)))
                if distance >= max(0.0, min(2.0, float(pen))):
                    shifts.append(i)
            except (TypeError, ValueError, OverflowError):
                continue
        return shifts

    # ------------------------------------------------------------ the page
    def page(self, kinds: Optional[List[str]] = None) -> List[dict]:
        """The notebook as it may be shown: every open pattern, its evidence, its reading with its
        hedges, and what was granted — provenance on demand, no raw log unless asked."""
        out = [self.plain(p) for p in self.load()["patterns"]
               if p["state"] == "open" and (not kinds or p["kind"] in kinds)]
        out.sort(key=lambda p: (-p["times"], p["last"]))
        return out
