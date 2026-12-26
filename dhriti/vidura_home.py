"""The Vidura home feed: the operator's saved videos, arranged around today's goals.

- catalogue(): every saved video once, small enough for the page to filter by
  length and topic without asking again.
- goal_groups(): saved videos for one goal in sub-topics. Embeddings pick the
  candidates; embeddings alone also bring look-alikes (a game video for "spring
  boot"), so the online model named on the tester page drops those and names the
  groups. It is sent the goal and the candidates' titles, nothing else. The answer
  is kept, so a goal costs one call. Without it: the closest matches, ungrouped.
- progress and "not for this goal" are the operator's own marks.
"""
from __future__ import annotations

import json
import re
import sqlite3
import time
import urllib.request
from pathlib import Path
from typing import Callable, Dict, List, Optional

from . import vidura_semantic as vs

CANDIDATES = 70
LOCAL_FLOOR = 0.62       # without the online model: weaker matches are mostly look-alikes
GOAL_TTL = 14 * 86400


def _conn(db_path: Path) -> sqlite3.Connection:
    c = sqlite3.connect(str(db_path), timeout=10)
    c.row_factory = sqlite3.Row
    c.executescript(
        "CREATE TABLE IF NOT EXISTS item_progress (item_id TEXT PRIMARY KEY, pos_s INTEGER, updated_at REAL);"
        "CREATE TABLE IF NOT EXISTS goal_pick (goal TEXT PRIMARY KEY, library INTEGER, by TEXT, groups_json TEXT, created_at REAL);"
        "CREATE TABLE IF NOT EXISTS goal_reject (goal TEXT, item_id TEXT, PRIMARY KEY (goal, item_id));")
    return c


def _key(goal: str) -> str:
    return " ".join(str(goal or "").lower().split())[:200]


def catalogue(db_path: Path) -> List[dict]:
    with _conn(db_path) as c:
        facts = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        gone = {r[0] for r in c.execute("SELECT yt FROM video_fact WHERE gone=1")} if "video_fact" in facts else set()
        more = {r["yt"]: r for r in c.execute("SELECT * FROM video_shelf")} if "video_shelf" in facts else {}
        mine = {r[0] for r in c.execute("SELECT item_id FROM item_facet WHERE facet_type='domain' AND assigned_by='operator'")} if "item_facet" in facts else set()
        colls = {r[0]: r[1] for r in c.execute(
            "SELECT ic.item_id, group_concat(c.label, '|') FROM item_collection ic "
            "JOIN collection c ON c.id = ic.collection_id GROUP BY ic.item_id")} if "item_collection" in facts else {}
        sorted_yet = "facet_domain" in {r[1] for r in c.execute("PRAGMA table_info(content_item)")}   # the column comes with the first sorting
        rows = c.execute(
            f"SELECT i.id, i.external_id AS yt, i.title, i.description, i.duration_s, {'i.facet_domain' if sorted_yet else 'NULL AS facet_domain'}, i.status, i.saved_at, p.pos_s, p.updated_at "
            "FROM content_item i LEFT JOIN item_progress p ON p.item_id = i.id "
            "WHERE i.source LIKE 'youtube%' AND length(i.external_id) = 11 "
            "ORDER BY (i.source = 'youtube_watch_later') DESC, i.rowid").fetchall()
    out, seen = [], set()
    for r in rows:
        if r["yt"] in seen or r["yt"] in gone or r["title"] in ("[Private video]", "[Deleted video]", "Private video", "Deleted video"):
            continue
        seen.add(r["yt"])
        # the channel ends at the first period of the channel line: the rest
        # of that line is the description's first line, not the channel name
        ch = re.match(r"channel: ([^.]+)", (r["description"] or "").split("\n")[0])
        s = more.get(r["yt"])
        by = "you" if r["id"] in mine else s["by"] if s else ""
        out.append({"by": by, "second": (s["second"] or "").lower() if s and by == "groq" else "", "subjects": json.loads(s["subjects"] or "[]") if s else [],
                    "id": r["id"], "yt": r["yt"], "title": r["title"], "channel": ch.group(1) if ch else "",
                    "s": int(r["duration_s"] or 0), "topic": r["facet_domain"] or "", "status": r["status"] or "unopened",
                    "saved_at": str(r["saved_at"] or ""),
                    "pos": int(r["pos_s"] or 0), "seen_at": r["updated_at"] or 0,
                    "colls": [x for x in (colls.get(r["id"]) or "").split("|") if x]})
    return out


_hidden_cache: Dict[tuple, set] = {}


def drop_listed(videos: List[dict], words: List[str]) -> List[dict]:
    """Without the videos whose title or channel holds a listed word (whole words)."""
    from .intent import _squeeze, clean_query
    if not words or not videos:
        return videos
    key = (hash(tuple(words)), hash(tuple(v["yt"] for v in videos)))
    if key not in _hidden_cache:
        ks = [" " + " ".join(_squeeze(x) for x in clean_query(w).split()) + " " for w in words]
        ks = [k for k in ks if k.strip()]
        bad = set()
        for v in videos:
            t = " " + " ".join(_squeeze(x) for x in clean_query(v["title"] + " " + v["channel"]).replace("?", "").split()) + " "
            if any(k in t for k in ks):
                bad.add(v["yt"])
        _hidden_cache.clear()
        _hidden_cache[key] = bad
    return [v for v in videos if v["yt"] not in _hidden_cache[key]]


def last_saved(db_path: Path) -> str:
    with _conn(db_path) as c:
        return c.execute("SELECT max(saved_at) FROM content_item WHERE source LIKE 'youtube%'").fetchone()[0] or ""


def resurface_order(videos: List[dict], *, now_days: Optional[float] = None, max_items: int = 4) -> List[dict]:
    """Optional FSRS + Thompson + MMR resurfacing order for quiet 'Worth returning to' slots."""
    if not videos:
        return []
    from .resurface import ResurfaceConfig, VideoMemory, pick_slots
    now_d = (time.time() / 86400.0) if now_days is None else float(now_days)
    mems: List[VideoMemory] = []
    by_id: Dict[str, dict] = {}
    for v in videos:
        vid = str(v.get("id") or "")
        if not vid:
            continue
        by_id[vid] = v
        seen_s = float(v.get("seen_at") or 0.0)
        # Fresh/unstarted items without seen_at default to 10 days ago so they sit inside Goldilocks R band
        last_d = (seen_s / 86400.0) if seen_s > 0 else (now_d - 10.0)
        mems.append(VideoMemory(
            item_id=vid,
            shelf=str(v.get("topic") or "unsorted"),
            channel=str(v.get("channel") or vid),
            last_seen_days=last_d,
            stability_days=3.0 if "Watch Later" in (v.get("colls") or []) else 7.0,
            context_score=0.5 if v.get("topic") else 0.1,
        ))
    picked = pick_slots(mems, now_d, cfg=ResurfaceConfig(context_slots=max(1, max_items - 1), gem_slots=1))
    return [by_id[p.item_id] for p in picked if p.item_id in by_id]


def save_progress(db_path: Path, item_id: str, seconds: int) -> None:
    with _conn(db_path) as c:
        if not c.execute("SELECT 1 FROM content_item WHERE id=?", (item_id,)).fetchone():
            raise KeyError(item_id)
        c.execute("INSERT OR REPLACE INTO item_progress VALUES (?,?,?)", (item_id, max(0, int(seconds)), time.time()))
        c.execute("UPDATE content_item SET status='in_progress' WHERE id=? AND status='unopened'", (item_id,))


def reject(db_path: Path, goal: str, item_id: str, undo: bool = False) -> None:
    with _conn(db_path) as c:
        if undo:
            c.execute("DELETE FROM goal_reject WHERE goal=? AND item_id=?", (_key(goal), item_id))
        else:
            c.execute("INSERT OR IGNORE INTO goal_reject VALUES (?,?)", (_key(goal), item_id))


def _parse_groups(text: str, n: int) -> Optional[List[dict]]:
    """The model's answer as [{name, idx}], numbers checked and used once. None = unusable."""
    try:
        d = json.loads(text[text.index("{"):text.rindex("}") + 1])
        raw = d["groups"]
    except (ValueError, KeyError, TypeError):
        return None
    if not isinstance(raw, list):
        return None
    out, used = [], set()
    for g in raw[:8]:
        if not isinstance(g, dict):
            continue
        idx = []
        for i in g.get("videos") or []:
            if isinstance(i, int) and 1 <= i <= n and i not in used:
                used.add(i); idx.append(i - 1)
        name = " ".join(str(g.get("name") or "").split())[:40]
        if idx and name:
            out.append({"name": name, "idx": idx})
    return out


def ask_groups(env_file: str, goal: str, videos: List[dict], timeout: float = 25.0) -> Optional[dict]:
    from .focus import PROVIDERS, _env_keys, open_online
    keys = _env_keys(env_file)
    lines = "\n".join(f"{i}. {v['title'][:110]} | {v['channel'][:30]} | {max(1, round(v['s'] / 60))} min{' | ' + ', '.join(v['subjects']) if v.get('subjects') else ''}" for i, v in enumerate(videos, 1))
    prompt = (
        f"Someone's goal today: {goal}\n\nVideos they saved:\n{lines}\n\n"
        "Pick only the videos that genuinely help with this goal: they teach it, a part of it, or a direct prerequisite. "
        "Leave out jokes, memes, music, gaming, motivation and anything that merely shares a word. Picking few or none is fine.\n"
        "Put the picked ones in 1 to 6 sub-topics with short plain names (2-4 words), most useful first, "
        "and within each the best starting point first. Each number at most once.\n"
        'Reply with JSON only: {"groups": [{"name": "...", "videos": [3, 1]}]}')
    for k, url, model in PROVIDERS:
        if k != "GROQ_API_KEY" or not keys.get(k):          # titles go to Groq only
            continue
        payload = {"model": model, "temperature": 0, "max_tokens": 3000, "messages": [{"role": "user", "content": prompt}]}
        if "gpt-oss" in model:
            payload["reasoning_effort"] = "low"
        req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), method="POST", headers={
            "Content-Type": "application/json", "Authorization": f"Bearer {keys[k]}", "User-Agent": "dhriti/0.7"})
        try:
            with open_online(req, timeout) as r:
                groups = _parse_groups(json.loads(r.read())["choices"][0]["message"]["content"], len(videos))
        except Exception:
            continue
        if groups is not None:
            return {"by": k.split("_")[0].lower(), "groups": groups}
    return None


_sections_cache: Dict[tuple, List[dict]] = {}


def interest_sections(db_path: Path, videos: List[dict], per_section: int = 6,
                     max_sections: int = 6) -> List[dict]:
    """'Picked from your interests': one section per shelf that has
    unstarted material — art, music, entertainment and the rest, not only
    the study shelves. Within a section the picks are chosen by MMR over
    the embeddings (different makers, styles and materials), seeded by a
    stable daily rotation so the handful changes every day but stays the
    same all day. Nothing is invented here: only saved, live, unstarted
    videos from the operator's own library."""
    from . import vidura_semantic as vs

    today = time.strftime("%Y-%m-%d")
    cache_key = (str(db_path), today, len(videos), per_section, max_sections)
    if cache_key in _sections_cache:
        return _sections_cache[cache_key]

    def daily(v: dict) -> float:
        h = 7
        for ch_ in today + v["yt"]:
            h = (h * 31 + ord(ch_)) & 0xFFFFFFFF
        return (h % 1000) / 1000.0

    live = [v for v in videos if v.get("status") in ("unopened", "in_progress")
            and not v.get("pos")]
    by_topic: Dict[str, List[dict]] = {}
    for v in live:
        if v.get("topic"):
            by_topic.setdefault(v["topic"], []).append(v)
    topics = sorted(by_topic, key=lambda t: -len(by_topic[t]))[:max_sections]
    out = []
    for t in topics:
        cand = by_topic[t]
        if len(cand) < 3:
            continue
        rel = {v["id"]: daily(v) for v in cand}
        try:
            ids = vs.mmr_select(db_path, [v["id"] for v in cand], rel, n=per_section)
        except Exception:
            ids = [i for i, _ in sorted(rel.items(), key=lambda kv: -kv[1])][:per_section]
        out.append({"topic": t, "ids": ids})
    _sections_cache.clear()
    _sections_cache[cache_key] = out
    return out


def collection_rotation(videos: List[dict], n: int = 8) -> List[dict]:
    """'Worth returning to': round-robin across the operator's
    collections (Liked videos, Watch Later, the named playlists), taking
    the OLDEST unstarted item each time — the relaxation video buried
    under two hundred newer likes, without scrolling for it. A video in
    several collections is offered once, under its first."""
    def _oldest_key(v: dict):
        # True original save date first (missing dates sort last), then seen_at
        sv = str(v.get("saved_at") or "").strip()
        if sv:
            return (0, sv, float(v.get("seen_at") or 0))
        return (1, "9999", float(v.get("seen_at") or 0))

    pools: Dict[str, List[dict]] = {}
    for v in sorted(videos, key=_oldest_key):
        if v.get("status") not in ("unopened", "in_progress") or v.get("pos"):
            continue
        for label in v.get("colls") or []:
            pools.setdefault(label, []).append(v)
    order = [k for k in ("Liked videos", "Watch Later") if k in pools] + \
            [k for k in sorted(pools) if k not in ("Liked videos", "Watch Later")]
    out, taken = [], set()
    i = 0
    while len(out) < n and any(pools[k] for k in order):
        k = order[i % len(order)]
        i += 1
        while pools.get(k):
            v = pools[k].pop(0)
            if v["id"] not in taken:
                taken.add(v["id"])
                out.append({"collection": k, "id": v["id"]})
                break
        if not pools.get(k):
            order = [x for x in order if pools.get(x)] or order
    return out[:n]


def goal_groups(db_path: Path, client, goal: str, ask: Optional[Callable] = None, words: Optional[List[str]] = None) -> Dict:
    """Groups of item ids for one goal. `ask(goal, videos)` is the online model, or None."""
    key = _key(goal)
    if not key:
        raise ValueError("goal is empty")
    videos = {v["id"]: v for v in drop_listed(catalogue(db_path), words or [])}
    with _conn(db_path) as c:
        rejected = {r[0] for r in c.execute("SELECT item_id FROM goal_reject WHERE goal=?", (key,))}
        kept = c.execute("SELECT * FROM goal_pick WHERE goal=?", (key,)).fetchone()
    if kept and kept["library"] == len(videos) and time.time() - kept["created_at"] < GOAL_TTL:
        by, groups = kept["by"], json.loads(kept["groups_json"])
    else:
        m = vs._matrix(db_path)
        if not len(m):
            raise vs.SidecarUnavailable("library not indexed yet")
        hits = m.topk(client.embed([goal], kind="query")[0], CANDIDATES, set(videos))
        cand = [videos[i] for i, _ in hits]
        res = ask(goal, cand) if ask and cand else None
        if res:
            by = res["by"]
            groups = [{"name": g["name"], "ids": [cand[i]["id"] for i in g["idx"]]} for g in res["groups"]]
            with _conn(db_path) as c:
                c.execute("INSERT OR REPLACE INTO goal_pick VALUES (?,?,?,?,?)", (key, len(videos), by, json.dumps(groups), time.time()))
        else:
            by = "local"
            ids = [i for i, s in hits if s >= LOCAL_FLOOR]
            groups = [{"name": "Closest matches", "ids": ids}] if ids else []
    groups = [{"name": g["name"], "ids": [i for i in g["ids"] if i in videos and i not in rejected]} for g in groups]
    return {"ok": True, "goal": goal, "by": by, "groups": [g for g in groups if g["ids"]]}
