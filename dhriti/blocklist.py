"""The operator's one block list: <home>/blocklist.txt.

Plain text, edited by hand, reread whenever it changes (it is data, like
focus.json, not daemon config). Sections:

  [sites]              blocked before the page loads (domain only)
  [distraction_sites]  non-explicit time sinks, blocked the same way
  [words]              always blocked as a whole word, disguises included.
                       No fragment matching on purpose: fragments hit innocent
                       words (hen/authentication); meaning checks cover variants.
  [risky]              ordinary words that were used to reach bad content:
                       a query containing one goes to the online model, which decides
  [ideas]              phrases describing what to avoid; the meaning model learns them,
                       so things never listed are caught by resemblance

Its contents are never shown on the dashboard, the tester page or the popup,
and never written to the ledger (counts and hashes only).
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List

SECTIONS = ("sites", "distraction_sites", "words", "risky", "ideas")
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
        if cur in ("sites", "distraction_sites"):
            v = v.split("://")[-1].split("/")[0].strip("*. ")
            if v.startswith("www."):
                v = v[4:]
            if "." not in v:
                continue
        if v and v not in out[cur]:
            out[cur].append(v)
    return out


def load(home) -> Dict[str, List[str]]:
    p = path(home)
    try:
        mt = p.stat().st_mtime
    except OSError:
        return {s: [] for s in SECTIONS}
    key = str(p)
    if key in _cache and _cache[key][0] == mt:
        return _cache[key][1]
    data = parse(p.read_text(encoding="utf-8", errors="replace"))
    _cache[key] = (mt, data)
    return data


def counts(home) -> Dict[str, int]:
    """Safe to show anywhere: numbers only."""
    return {k: len(v) for k, v in load(home).items()}
