"""The operator's one block list: <home>/blocklist.txt.

Plain text, edited by hand, reread whenever it changes (it is data, like
focus.json, not daemon config). Sections:

  [sites]              blocked before the page loads (domain only)
  [distraction_sites]  non-explicit time sinks, blocked the same way
  [timed_sites]        useful but distracting: asks for minutes on the page
                       (dhriti/timed_sites.py). These names ARE shown
                       in the popup, so nothing explicit belongs here.
  [words]              always blocked as a whole word, disguises included.
                       No fragment matching on purpose: fragments hit innocent
                       words (hen/authentication); meaning checks cover variants.
  [risky]              ordinary words that were used to reach bad content:
                       a query containing one goes to the online model, which decides
  [ideas]              phrases describing what to avoid; the meaning model learns them,
                       so things never listed are caught by resemblance

Apart from [timed_sites], its contents are never shown on the dashboard, the tester page or the popup,
and never written to the ledger (counts and hashes only).
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List

SECTIONS = ("sites", "distraction_sites", "timed_sites", "words", "risky", "ideas")
FILENAME = "blocklist.txt"
_cache: Dict[str, tuple] = {}


def path(home) -> Path:
    return Path(home) / FILENAME


def parse(text: str) -> Dict[str, List[str]]:
    out: Dict[str, List[str]] = {s: [] for s in SECTIONS}
    cur = None
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            cur = line[1:-1].strip().lower()
            cur = cur if cur in out else None
            continue
        if cur is None:
            continue
        v = line.lower().strip("*\" ")
        if cur in ("sites", "distraction_sites", "timed_sites"):
            v = v.split("://")[-1].split("/")[0].strip("*. ")
            if v.startswith("www."):
                v = v[4:]
            if "." not in v:
                continue
        if v and v not in out[cur]:
            out[cur].append(v)
    return out


COOL_OFF_HOURS = 24          # removals from the file take effect only after this long
COOLED = ("sites", "words")    # the explicit part only; time sinks change at once


def _cool_off(home, data: Dict[str, List[str]]) -> Dict[str, List[str]]:
    """Additions apply at once; an entry REMOVED from the file stays in force for
    COOL_OFF_HOURS, so deleting a line in a weak moment does not unblock anything.
    State (first-missing times) lives in <home>/blocklist_state.json."""
    import json
    import time
    sp = Path(home) / "blocklist_state.json"
    try:
        st = json.loads(sp.read_text(encoding="utf-8"))
    except Exception:
        st = {}
    now = time.time()
    changed = False
    out = {k: list(v) for k, v in data.items()}
    for sec in COOLED:
        seen = st.setdefault(sec, {})          # entry -> None (present) or removed_at
        present = set(data.get(sec, []))
        for e in present:
            if seen.get(e, "x") is not None:
                seen[e] = None; changed = True
        for e, removed in list(seen.items()):
            if e in present:
                continue
            if removed is None:
                seen[e] = now; changed = True
                removed = now
            if now - removed < COOL_OFF_HOURS * 3600:
                out[sec].append(e)              # still in force
            else:
                del seen[e]; changed = True
    if changed:
        try:
            sp.write_text(json.dumps(st), encoding="utf-8")
        except OSError:
            pass
    return out


def pending_removals(home) -> int:
    """How many removed entries are still cooling off (a count: safe to show)."""
    full = load(home)
    p = path(home)
    try:
        raw = parse(p.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return 0
    return sum(len(set(full[s]) - set(raw[s])) for s in COOLED)


def load(home) -> Dict[str, List[str]]:
    p = path(home)
    try:
        mt = p.stat().st_mtime
    except OSError:
        # no file: every remembered entry starts its cooling-off, same as deleting each line
        if not (Path(home) / "blocklist_state.json").exists():
            return {s: [] for s in SECTIONS}
        return _cool_off(home, {s: [] for s in SECTIONS})
    key = str(p)
    import time
    if key in _cache and _cache[key][0] == mt and time.time() - _cache[key][2] < 600:
        return _cache[key][1]
    data = _cool_off(home, parse(p.read_text(encoding="utf-8", errors="replace")))
    # cache only until the next cooling-off expiry could matter (re-evaluate every 10 min)
    import time
    _cache[key] = (mt, data, time.time())
    return data


def counts(home) -> Dict[str, int]:
    """Safe to show anywhere: numbers only."""
    return {k: len(v) for k, v in load(home).items()}
