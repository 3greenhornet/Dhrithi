"""Deep, fast, local 4-stream replay over Google Takeout My Activity JSON.

Handles Gemini Apps (32 MB+), AI Mode (11 MB+), YouTube (3 MB+), and Search
in ~1-2 seconds locally. Writes normalized private data to
scratch/replay/takeout_unified.json and a diagnostic review report to
scratch/replay/takeout_report.md (both gitignored).
"""
from __future__ import annotations

import collections
import datetime as dt
import html
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dhriti.entry_focus import content_tokens, partition_entry
from dhriti.pipeline import IncomingEvent, IntelligencePipeline

OUT_DIR = ROOT / "scratch" / "replay"
REPORT_FILE = OUT_DIR / "takeout_report.md"
UNIFIED_FILE = OUT_DIR / "takeout_unified.json"

_TAG = re.compile(r"<[^>]+>")
_PREFIXES = (
    "Prompted ", "Searched for ", "Watched ", "Visited ", "Used ",
    "Created ", "Asked ", "Liked ", "Disliked ", "Dismissed ",
    "Answered ", "Subscribed to ", "Removed ", "Saved ",
)
_NOISE_EXACT = frozenset({
    "google", "google search", "youtube", "gemini", "search",
    "1 notification", "notifications", "home", "new tab", "chatgpt", "claude",
})
_NOISE_WORDS = frozenset({
    "liked", "disliked", "dismissed", "prompted", "watched", "searched",
    "google", "youtube", "search", "watch", "video", "shorts", "https",
    "http", "www", "com", "like", "have", "need", "more", "right", "things",
    "best", "good", "just", "from", "with", "that", "this", "what", "when",
})


def _strip_html(s: str) -> str:
    return " ".join(html.unescape(_TAG.sub(" ", s or "")).split())


def _parse_iso(ts: str) -> Optional[float]:
    try:
        return dt.datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


def _clean_title(title: str) -> str:
    # Preserve paragraph breaks (\n\n) so partition_entry() can detect seams!
    t = (title or "").replace("\r\n", "\n").strip()
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    for p in _PREFIXES:
        if t.startswith(p):
            t = t[len(p):].strip()
            break
    return t


def _hash_vec(tokens: List[str], dim: int = 24) -> List[float]:
    v = [0.0] * dim
    for tok in tokens:
        v[hash(tok) % dim] += 1.0
    return v


def ingest_takeout(takeout_root: Path) -> List[dict]:
    my_act = takeout_root / "Takeout" / "My Activity"
    streams = [
        ("gemini", my_act / "Gemini Apps" / "MyActivity.json"),
        ("ai_mode", my_act / "AI Mode" / "MyActivity.json"),
        ("youtube", my_act / "YouTube" / "MyActivity.json"),
        ("search", my_act / "Search" / "MyActivity.json"),
    ]
    rows: List[dict] = []
    skipped_ads = 0
    skipped_noise = 0
    for stream, path in streams:
        if not path.exists():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        for item in data:
            # Skip pre-roll YouTube ads / promoted activity!
            details = item.get("details") or []
            if any(isinstance(d, dict) and "google ads" in str(d.get("name", "")).lower() for d in details):
                skipped_ads += 1
                continue
            ts_str = item.get("time", "")
            at_s = _parse_iso(ts_str)
            if at_s is None:
                continue
            raw_title = item.get("title", "")
            text = _clean_title(raw_title)
            if not text or text.lower() in _NOISE_EXACT or text.startswith("http"):
                skipped_noise += 1
                continue
            resp_parts = []
            for si in (item.get("safeHtmlItem") or []):
                if isinstance(si, dict) and si.get("html"):
                    resp_parts.append(_strip_html(si["html"]))
            resp_text = " ".join(resp_parts)
            rows.append({
                "stream": stream,
                "at": ts_str[:16].replace("T", " "),
                "at_s": at_s,
                "text": text[:2000],
                "text_len": len(text),
                "has_resp": bool(resp_text),
                "resp_len": len(resp_text),
                "url": item.get("titleUrl", ""),
                "action": "search" if raw_title.startswith("Searched") else (
                    "watch" if raw_title.startswith("Watched") else (
                        "prompt" if raw_title.startswith("Prompted") or stream in ("gemini", "ai_mode") else "other"
                    )
                ),
            })
    rows.sort(key=lambda r: r["at_s"])
    print(f"[clean] skipped_ads={skipped_ads}, skipped_noise={skipped_noise}, kept={len(rows)}", file=sys.stderr)
    return rows


def analyze_and_replay(rows: List[dict], days: int = 30) -> dict:
    if not rows:
        return {"error": "no rows found"}

    # Global stats across ALL history
    by_stream: collections.Counter = collections.Counter()
    span: Dict[str, List[str]] = {}
    long_prompts = 0
    with_resp = 0
    topic_words: collections.Counter = collections.Counter()
    for r in rows:
        st = r["stream"]
        by_stream[st] += 1
        span.setdefault(st, [r["at"], r["at"]])
        span[st][1] = r["at"]
        if r["has_resp"]:
            with_resp += 1
        if r["text_len"] >= 300:
            long_prompts += 1
        for tok in content_tokens(r["text"])[:12]:
            if len(tok) >= 4 and tok not in _NOISE_WORDS:
                topic_words[tok] += 1

    # Replay the most recent N days through IntelligencePipeline
    cutoff = rows[-1]["at_s"] - days * 86400
    recent = [r for r in rows if r["at_s"] >= cutoff]

    pipe = IntelligencePipeline()
    mode_counts: collections.Counter = collections.Counter()
    lane_counts: collections.Counter = collections.Counter()
    link_counts: collections.Counter = collections.Counter()
    drift_counts: collections.Counter = collections.Counter()
    cross_stream: collections.Counter = collections.Counter()
    short_abstained = 0
    echoes: List[dict] = []
    long_splits: List[dict] = []
    spirals: List[dict] = []
    long_gaps: List[dict] = []
    recent_texts: List[str] = []
    prev = None

    for idx, r in enumerate(recent):
        gap_s = max(0.0, r["at_s"] - prev["at_s"]) if prev else 0.0
        dwell_est = min(900.0, max(0.0, gap_s)) if (prev and gap_s <= 1800) else 60.0
        if prev and prev["stream"] != r["stream"] and gap_s <= 1800:
            cross_stream[f"{prev['stream']}->{r['stream']}"] += 1

        part = partition_entry(r["text"], prior_text=prev["text"] if prev else "")
        toks = content_tokens(part.live_ask)
        local_sim = 0.0
        if prev:
            pt = set(content_tokens(prev["text"]))
            ct = set(toks)
            if pt and ct:
                local_sim = len(pt & ct) / len(pt | ct)

        ev = IncomingEvent(
            event_id=f"t-{idx}",
            at=r["at_s"],
            text=r["text"],
            tab_id=r["stream"],
            domain=r["stream"],
            vec=_hash_vec(toks),
            dwell_s=dwell_est,
            provenance="search" if r["action"] == "search" else "direct",
            fresh_search=(r["action"] in ("search", "prompt") and gap_s > 60.0),
            local_sim=local_sim,
            goal_sim=0.35,
            seam="tab_switch" if (prev and prev["stream"] != r["stream"]) else None,
        )
        out = pipe.process(ev, context_docs=recent_texts[-15:], prior_text=prev["text"] if prev else "")
        mode_counts[out.partition.mode] += 1
        lane_counts[out.route.action] += 1
        link_counts[out.link.action] += 1
        drift_counts[out.drift.state] += 1

        if out.partition.mode == "short" and (out.short_query is None or out.short_query.abstain):
            short_abstained += 1
        if out.partition.mode == "long" and out.partition.reference_blocks:
            long_splits.append({
                "at": r["at"],
                "stream": r["stream"],
                "refs": len(out.partition.reference_blocks),
                "ask": out.partition.live_ask[:90],
            })
        if out.link.is_echo:
            src = pipe.nodes.get(out.link.also_id or "", {})
            echoes.append({
                "at": r["at"],
                "stream": r["stream"],
                "now": part.live_ask[:75],
                "echo_of": (src.get("live_ask") or "")[:75],
                "reason": out.link.reason,
            })
        if out.drift.state == "spiral":
            spirals.append({"at": r["at"], "stream": r["stream"], "mirror": out.drift.mirror})
        if prev and gap_s >= 3 * 3600:
            long_gaps.append({
                "at": r["at"],
                "gap_h": round(gap_s / 3600, 1),
                "from": f"[{prev['stream']}] {prev['text'][:50]}",
                "to": f"[{r['stream']}] {part.live_ask[:50]}",
                "action": out.link.action,
                "echo": out.link.is_echo,
            })

        recent_texts.append(part.live_ask[:200])
        prev = r

    lines = [
        f"# 4-Stream Takeout Deep Replay (Full stats + last {days} days)",
        "",
        f"Generated locally at {dt.datetime.now().strftime('%Y-%m-%d %H:%M')} — **never committed to Git**.",
        "",
        "## Full Archive Overview",
        f"- **Total events:** {len(rows):,}",
        f"- **By stream:** `{dict(by_stream)}`",
        f"- **Date spans:** " + " · ".join(f"**{k}**: `{v[0]}` → `{v[1]}`" for k, v in span.items()),
        f"- **Entries with full AI response attached:** {with_resp:,}",
        f"- **Long pasted prompts (>=300 chars):** {long_prompts:,}",
        f"- **Top recurring words (potential real goals):** `{[w for w, _ in topic_words.most_common(25)]}`",
        "",
        f"## Last {days} Days Through Unified Pipeline ({len(recent):,} events)",
        f"- **Entry modes:** `{dict(mode_counts)}` (short abstained: **{short_abstained}**)",
        f"- **Long prompts split (quote vs. live ask):** {len(long_splits)}",
        f"- **Lane actions:** `{dict(lane_counts)}`",
        f"- **Trail links:** `{dict(link_counts)}`",
        f"- **Drift states:** `{dict(drift_counts)}`",
        f"- **Top cross-stream jumps (<=30 min):** `{cross_stream.most_common(10)}`",
        f"- **Echo bridges:** {len(echoes)} | **Spirals:** {len(spirals)} | **3h+ gaps:** {len(long_gaps)}",
        "",
        "## Sample Echo Bridges (Cross-Stream & Same-Stream)",
    ]
    for e in echoes[:15]:
        lines.append(f"- `{e['at']}` [{e['stream']}] **{e['now']}** ← echo of **{e['echo_of']}** ({e['reason']})")
    if not echoes:
        lines.append("- *(none)*")

    lines += ["", "## Sample Long Pasted Prompts Split (Quote vs. Live Ask)"]
    for s in long_splits[:10]:
        lines.append(f"- `{s['at']}` [{s['stream']}] ({s['refs']} ref blocks stripped) → live ask: **{s['ask']}**")

    lines += ["", "## Sample 3h+ Gaps (Teach: new sitting, echo, or unrelated?)"]
    for g in long_gaps[:12]:
        lines.append(f"- `{g['at']}` ({g['gap_h']}h) {g['from']} → {g['to']} (`{g['action']}`, echo={g['echo']})")

    REPORT_FILE.parent.mkdir(parents=True, exist_ok=True)
    REPORT_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")

    return {
        "total_events": len(rows),
        "by_stream": dict(by_stream),
        "with_response": with_resp,
        "long_prompts_total": long_prompts,
        "recent_events": len(recent),
        "modes": dict(mode_counts),
        "short_abstained": short_abstained,
        "long_splits": len(long_splits),
        "lanes": dict(lane_counts),
        "links": dict(link_counts),
        "drift": dict(drift_counts),
        "cross_stream_top": cross_stream.most_common(8),
        "echoes": len(echoes),
        "spirals": len(spirals),
        "long_gaps": len(long_gaps),
        "report": str(REPORT_FILE),
    }


if __name__ == "__main__":
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "takeout-20261226T142017Z-1-001"
    days = int(sys.argv[2]) if len(sys.argv) > 2 else 30
    rows = ingest_takeout(root)
    UNIFIED_FILE.parent.mkdir(parents=True, exist_ok=True)
    UNIFIED_FILE.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    summary = analyze_and_replay(rows, days=days)
    print(json.dumps(summary, indent=2))
