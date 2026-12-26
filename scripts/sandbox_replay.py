"""Read-only fast-forward sandbox replay over local browser/Takeout exports.

Reads ONLY local JSON files in scratch/replay/ (gitignored) and writes a
compact, human-reviewable diagnostic report to scratch/replay/replay_report.md.
Never modifies any live ~/.dhriti database and never sends data online.
"""
from __future__ import annotations

import collections
import datetime as dt
import json
import sys
import urllib.parse
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dhriti.entry_focus import content_tokens
from dhriti.pipeline import IncomingEvent, IntelligencePipeline

OUT_DIR = ROOT / "scratch" / "replay"
HIST_FILE = OUT_DIR / "history_120d.json"
REPORT_FILE = OUT_DIR / "replay_report.md"

RELEVANT_DOMAINS = (
    "google.com", "google.co.in", "youtube.com", "gemini.google.com",
    "chatgpt.com", "claude.ai", "chat.deepseek.com", "github.com",
    "reddit.com", "stackoverflow.com", "archive.org",
)

# Bare site-shell / launcher titles that carry zero topic signal (caught by real 30-day replay!)
SHELL_TITLES = frozenset({
    "google", "youtube", "youtube music", "chatgpt", "claude", "new chat",
    "new chat - claude", "gemini", "google gemini", "github", "reddit",
    "new tab", "deepseek", "home", "search", "sign in", "google accounts",
})


def _surface(url: str, domain: str) -> str:
    if "google." in domain and "/search" in url:
        if "udm=50" in url:
            return "google_ai_mode"
        if "udm=2" in url or "tbm=isch" in url:
            return "google_images"
        return "google_search"
    if "gemini.google.com" in domain:
        return "gemini"
    if "youtube.com" in domain and "music." not in domain:
        return "youtube_watch" if "/watch" in url else "youtube_other"
    if any(k in domain for k in ("chatgpt.com", "claude.ai", "chat.deepseek.com")):
        return "ai_chat"
    return "other"


def _query_or_title(row: dict) -> str:
    u = row.get("url", "")
    qs = urllib.parse.parse_qs(urllib.parse.urlparse(u).query)
    if "q" in qs and qs["q"]:
        return qs["q"][0].strip()
    t = (row.get("title") or "").strip()
    # Strip trailing browser/site suffixes for cleaner matching
    for suf in (" - Google Search", " - YouTube", " — DeepSeek"):
        if t.endswith(suf):
            t = t[: -len(suf)].strip()
    return t


def _hash_vec(tokens: List[str], dim: int = 24) -> List[float]:
    v = [0.0] * dim
    for tok in tokens:
        v[hash(tok) % dim] += 1.0
    return v


def _load_events(limit_days: int = 14) -> List[dict]:
    if not HIST_FILE.exists():
        return []
    raw = json.loads(HIST_FILE.read_text(encoding="utf-8"))
    if not raw:
        return []
    end_s = raw[-1]["at_s"]
    start_s = end_s - limit_days * 86400
    events = []
    seen_key = None
    for r in raw:
        if r["at_s"] < start_s:
            continue
        dom = r.get("domain", "")
        if not any(dom == d or dom.endswith("." + d) for d in RELEVANT_DOMAINS):
            continue
        text = _query_or_title(r)
        if not text:
            continue
        norm_t = " ".join(text.lower().split())
        if norm_t in SHELL_TITLES:
            continue
        # Collapse exact duplicate back-to-back reloads OR Search -> AI Mode transitions within 90 s
        if events and norm_t == " ".join(events[-1]["clean_text"].lower().split()) and (r["at_s"] - events[-1]["at_s"]) < 90.0:
            continue
        key = (dom, text[:80])
        if key == seen_key and events and (r["at_s"] - events[-1]["at_s"]) < 3.0:
            continue
        seen_key = key
        events.append({
            **r,
            "surface": _surface(r["url"], dom),
            "clean_text": text[:180],
        })
    return events


def run_replay(limit_days: int = 14) -> dict:
    events = _load_events(limit_days=limit_days)
    pipe = IntelligencePipeline()

    surf_counts: collections.Counter = collections.Counter()
    mode_counts: collections.Counter = collections.Counter()
    action_counts: collections.Counter = collections.Counter()
    link_counts: collections.Counter = collections.Counter()
    drift_counts: collections.Counter = collections.Counter()
    pinballs: List[dict] = []
    echoes: List[dict] = []
    long_gaps: List[dict] = []
    spirals: List[dict] = []
    short_no_ctx: int = 0
    recent_texts: List[str] = []

    prev = None
    for idx, r in enumerate(events):
        toks = content_tokens(r["clean_text"])
        surf = r["surface"]
        surf_counts[surf] += 1
        prov = "search" if surf in ("google_search", "google_ai_mode") else "direct"
        gap_s = (r["at_s"] - prev["at_s"]) if prev else 0.0
        seam = "tab_switch" if (prev and r["domain"] != prev["domain"]) else None
        local_sim = 0.0
        if prev:
            pt = set(content_tokens(prev["clean_text"]))
            ct = set(toks)
            if pt and ct:
                local_sim = len(pt & ct) / len(pt | ct)

        ev = IncomingEvent(
            event_id=f"r-{idx}",
            at=r["at_s"],
            text=r["clean_text"],
            tab_id=f"{r['domain']}:{surf}",
            domain=r["domain"],
            vec=_hash_vec(toks),
            dwell_s=float(r.get("dwell_s") or 0.0),
            provenance=prov,
            fresh_search=(surf in ("google_search", "google_ai_mode")),
            local_sim=local_sim,
            goal_sim=0.35,  # neutral baseline when no explicit goal is attached
            seam=seam,
        )
        out = pipe.process(ev, context_docs=recent_texts[-12:], prior_text=prev["clean_text"] if prev else "")
        mode_counts[out.partition.mode] += 1
        action_counts[out.route.action] += 1
        link_counts[out.link.action] += 1
        drift_counts[out.drift.state] += 1

        if out.partition.mode == "short" and (out.short_query is None or out.short_query.abstain):
            short_no_ctx += 1
        if out.route.pinball:
            pinballs.append({"at": r["at"][:16], "surface": surf, "text": r["clean_text"][:90], "lane": out.route.lane_id})
        if out.link.is_echo:
            src = pipe.nodes.get(out.link.also_id or "", {})
            echoes.append({
                "at": r["at"][:16],
                "now": r["clean_text"][:80],
                "echo_of": (src.get("live_ask") or "")[:80],
                "reason": out.link.reason,
            })
        if out.drift.state == "spiral":
            spirals.append({"at": r["at"][:16], "text": r["clean_text"][:80], "mirror": out.drift.mirror})
        if gap_s >= 3 * 3600 and prev:
            long_gaps.append({
                "at": r["at"][:16],
                "gap_h": round(gap_s / 3600, 1),
                "before": prev["clean_text"][:65],
                "after": r["clean_text"][:65],
                "action": out.link.action,
                "echo": out.link.is_echo,
            })

        recent_texts.append(r["clean_text"])
        prev = r

    lines = [
        f"# Sandbox Fast-Forward Replay ({limit_days} days)",
        "",
        f"Generated locally at {dt.datetime.now().strftime('%Y-%m-%d %H:%M')} — **never committed to Git**.",
        "",
        f"- **Events replayed:** {len(events)}",
        f"- **Surfaces:** `{dict(surf_counts)}`",
        f"- **Entry modes:** `{dict(mode_counts)}` (`short` abstained due to ambiguous/cold context: **{short_no_ctx}**)",
        f"- **Lane actions:** `{dict(action_counts)}`",
        f"- **Trail-link decisions:** `{dict(link_counts)}`",
        f"- **Drift states:** `{dict(drift_counts)}`",
        f"- **Pinball alerts:** {len(pinballs)} | **Echo bridges:** {len(echoes)} | **Spirals:** {len(spirals)} | **3h+ gaps:** {len(long_gaps)}",
        "",
        "## Sample 3h+ Gaps (Teach: new sitting, echo, or unrelated?)",
    ]
    for g in long_gaps[:12]:
        lines.append(f"- `{g['at']}` ({g['gap_h']}h gap) **{g['before']}** → **{g['after']}** (`{g['action']}`, echo={g['echo']})")
    lines += ["", "## Echo Bridges Proposed"]
    if echoes:
        for e in echoes[:12]:
            lines.append(f"- `{e['at']}` **{e['now']}** ← echo of **{e['echo_of']}** ({e['reason']})")
    else:
        lines.append("- *(none in this window — conservative without semantic embeddings)*")
    lines += ["", "## Rapid Pinball Moments (3+ lanes in 3 min)"]
    for p in pinballs[:12]:
        lines.append(f"- `{p['at']}` [{p['surface']}] ({p['lane']}) **{p['text']}**")

    REPORT_FILE.parent.mkdir(parents=True, exist_ok=True)
    REPORT_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {
        "events": len(events),
        "surfaces": dict(surf_counts),
        "modes": dict(mode_counts),
        "short_abstained": short_no_ctx,
        "lanes": dict(action_counts),
        "links": dict(link_counts),
        "drift": dict(drift_counts),
        "pinballs": len(pinballs),
        "echoes": len(echoes),
        "spirals": len(spirals),
        "long_gaps": len(long_gaps),
        "report": str(REPORT_FILE),
    }


if __name__ == "__main__":
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 14
    summary = run_replay(limit_days=days)
    print(json.dumps(summary, indent=2))
