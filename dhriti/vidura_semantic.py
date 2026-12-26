"""Vidura by meaning: an embedding index over the saved library.

- index:     every item embedded once by the sidecar — title, channel,
             AND the subjects/shelves the sorter learned — stored in
             vidura.sqlite3 (item_vec), rebuilt only for new items, for
             a changed text (kept honest by a text hash), or when the
             model changes.
- search:    a query finds items by meaning ("trees" finds "inorder
             traversal" even without the word).
- hybrid:    lexical (FTS5), semantic (vectors) and structured (shelf /
             subject words) rankings fused by Reciprocal Rank Fusion —
             the pattern proven in the operator's ICE project — so a video
             can rank high through its subject labels even when its title
             says nothing. Falls back to lexical + structured alone when
             the sidecar is not running; never raises for that reason.
- mmr:       greedy MMR for feed picks: relevance first, then keep the
             picks different from each other; diversity never buys
             irrelevance.
- for_plan:  today's plan targets matched against unfinished items.
- suggest:   category suggestions learned from the operator's own
             labels (nearest labelled neighbours); the label names alone
             are only a weak fallback. Suggestions are shown, never
             written, until the operator accepts one.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from .semantic import Matrix, SidecarClient, SidecarUnavailable, dot, from_blob, to_blob

_status: Dict = {"running": False, "done": 0, "total": 0, "error": None, "backend": None,
                 "started_at": None, "finished_at": None}
_lock = threading.Lock()
_cache: Dict = {}


def _conn(db_path: Path) -> sqlite3.Connection:
    c = sqlite3.connect(str(db_path), timeout=10)
    c.row_factory = sqlite3.Row
    c.execute("CREATE TABLE IF NOT EXISTS item_vec (item_id TEXT PRIMARY KEY, model TEXT, vec BLOB)")
    # text hash: an embedding is reused only while the text it stood for
    # is unchanged (adding subjects to the indexed text must re-embed)
    have = {r[1] for r in c.execute("PRAGMA table_info(item_vec)")}
    if "text_hash" not in have:
        c.execute("ALTER TABLE item_vec ADD COLUMN text_hash TEXT")
    return c


def _row_text(row) -> str:
    """What an item's embedding stands for: title, channel line, the
    sorter's subjects and shelves, then the start of the description."""
    desc = (row["description"] or "")[:300]
    parts = [row["title"] or ""]
    for extra in ("subjects", "shelf", "second"):
        try:
            v = row[extra]
        except (IndexError, KeyError):
            v = None
        if v:
            parts.append(v if isinstance(v, str) else json.dumps(v, ensure_ascii=False))
    parts.append(desc)
    return ". ".join(p.strip(" .") for p in parts if p and p.strip(" ."))[:600]


# kept for compatibility: the text of a plain content_item row
def _text_of(row) -> str:
    return _row_text(row)


def status(db_path: Path) -> Dict:
    with _conn(db_path) as c:
        total = c.execute("SELECT count(*) FROM content_item").fetchone()[0]
        done = c.execute("SELECT count(*) FROM item_vec").fetchone()[0]
        model = c.execute("SELECT model FROM item_vec LIMIT 1").fetchone()
    return {**_status, "indexed": done, "library": total, "model": model[0] if model else None}


def build_index(db_path: Path, client: SidecarClient, batch: int = 64) -> Dict:
    """Embed items that have no vector, whose text changed (hash
    differs), or whose vector came from another model."""
    with _lock:
        if _status["running"]:
            return dict(_status)
        _status.update(running=True, error=None, done=0, started_at=time.time(), finished_at=None)
    try:
        probe = client.embed(["probe"], kind="passage")
        model = getattr(client, "backend", "unknown")
        _status["backend"] = model
        with _conn(db_path) as c:
            # subjects and shelves join the indexed text (LEFT JOIN: items
            # the sorter has not read yet still index on title + channel)
            has_shelf = c.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='video_shelf'").fetchone()
            join = " LEFT JOIN video_shelf s ON s.yt = i.external_id" if has_shelf else ""
            sel = ("i.id, i.title, i.description, s.subjects, s.shelf, s.second" if has_shelf
                   else "i.id, i.title, i.description, NULL AS subjects, NULL AS shelf, NULL AS second")
            rows = c.execute(f"SELECT {sel} FROM content_item i{join}").fetchall()
            hashes = {r["id"]: hashlib.sha1(_row_text(r).encode("utf-8")).hexdigest() for r in rows}
            indexed = {r["item_id"]: (r["model"], r["text_hash"]) for r in c.execute(
                "SELECT item_id, model, text_hash FROM item_vec")}
            rows = [r for r in rows
                    if r["id"] not in indexed
                    or indexed[r["id"]][0] != model
                    or indexed[r["id"]][1] != hashes.get(r["id"])]
            c.execute("DELETE FROM item_vec WHERE model IS NOT ?", (model,))
        _status["total"] = len(rows)
        for i in range(0, len(rows), batch):
            chunk = rows[i:i + batch]
            vecs = client.embed([_row_text(r) for r in chunk], kind="passage")
            with _conn(db_path) as c:
                c.executemany(
                    "INSERT OR REPLACE INTO item_vec (item_id, model, vec, text_hash) VALUES (?,?,?,?)",
                    [(r["id"], model, to_blob(v), hashes[r["id"]]) for r, v in zip(chunk, vecs)])
            _status["done"] = i + len(chunk)
        _cache.clear()
        del probe
    except SidecarUnavailable as e:
        _status["error"] = str(e)
    except Exception as e:  # keep the daemon alive whatever happens
        _status["error"] = f"{type(e).__name__}: {e}"
    finally:
        _status.update(running=False, finished_at=time.time())
    return dict(_status)


def start_background_index(db_path: Path, client: SidecarClient) -> Dict:
    if not _status["running"]:
        threading.Thread(target=build_index, args=(db_path, client), daemon=True,
                         name="vidura-semantic-index").start()
        time.sleep(0.05)
    return status(db_path)


def _matrix(db_path: Path) -> Matrix:
    with _conn(db_path) as c:
        n = c.execute("SELECT count(*) FROM item_vec").fetchone()[0]
        if _cache.get("n") == n and "m" in _cache:
            return _cache["m"]
        rows = c.execute("SELECT item_id, vec FROM item_vec").fetchall()
    m = Matrix([r["item_id"] for r in rows], [from_blob(r["vec"]) for r in rows])
    _cache.update(n=n, m=m)
    return m


def _items(db_path: Path, ids: List[str]) -> Dict[str, dict]:
    if not ids:
        return {}
    with _conn(db_path) as c:
        q = ",".join("?" * len(ids))
        has_facet = c.execute("SELECT 1 FROM sqlite_master WHERE name='item_facet'").fetchone()
        by = ("(SELECT assigned_by FROM item_facet x WHERE x.item_id=c.id AND x.facet_type='domain')"
              if has_facet else "NULL")
        rows = c.execute(f"SELECT c.*, {by} AS domain_by FROM content_item c WHERE c.id IN ({q})", ids).fetchall()
    return {r["id"]: dict(r) for r in rows}


def _allowed(db_path: Path, statuses=("unopened", "in_progress")) -> set:
    with _conn(db_path) as c:
        q = ",".join("?" * len(statuses))
        return {r[0] for r in c.execute(f"SELECT id FROM content_item WHERE status IN ({q})", statuses)}


def search(db_path: Path, client: SidecarClient, query: str, k: int = 30,
           include_done: bool = True) -> List[dict]:
    m = _matrix(db_path)
    if not len(m):
        raise SidecarUnavailable("library not indexed yet")
    qv = client.embed([query], kind="query")[0]
    allow = None if include_done else _allowed(db_path)
    hits = m.topk(qv, k, allow)
    items = _items(db_path, [i for i, _ in hits])
    return [{**items[i], "score": round(s, 3)} for i, s in hits if i in items]


# --------------------------------------------------------------- hybrid

RRF_K = 60      # the ICE constant: 1/(k + rank); k=60 dampens rank noise


def _lexical_ranking(db_path: Path, tokens: List[str]) -> List[str]:
    """The FTS5 BM25 ranking over the whole text (strong and weak fields
    both count here: hybrid search is a person asking, not a banner
    claiming). Tokens are joined with OR — a query word the text never
    saw must not silence the words it did."""
    try:
        with _conn(db_path) as c:
            rows = c.execute(
                """SELECT c.id FROM content_item c JOIN content_fts f ON c.rowid = f.rowid
                   WHERE content_fts MATCH ? ORDER BY bm25(content_fts) LIMIT 200""",
                (" OR ".join(t + "*" for t in tokens),)).fetchall()
        return [r["id"] for r in rows]
    except sqlite3.OperationalError:
        return []


def _structured_ranking(db_path: Path, tokens: List[str]) -> List[str]:
    """Items whose shelf, subjects, second shelf or the operator's own
    domain label carry a query word — ranked by BM25Okapi (Apache-2.0)
    so rare subjects outweigh ubiquitous shelves like 'study' or 'coding'.
    Falls back to hit-count only if rank_bm25 is unavailable."""
    try:
        with _conn(db_path) as c:
            has_shelf = c.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='video_shelf'").fetchone()
            cols = {r[1] for r in c.execute("PRAGMA table_info(content_item)")}
            join = " LEFT JOIN video_shelf s ON s.yt = i.external_id" if has_shelf else ""
            sel = (", s.shelf, s.subjects, s.second" if has_shelf else ", NULL AS shelf, NULL AS subjects, NULL AS second")
            sel += ", facet_domain" if "facet_domain" in cols else ", NULL AS facet_domain"
            rows = c.execute(f"SELECT i.id{sel} FROM content_item i{join}").fetchall()
    except sqlite3.OperationalError:
        return []
    if not rows:
        return []
    import re as _re
    docs: List[List[str]] = []
    ids: List[str] = []
    hays: List[str] = []
    for r in rows:
        hay = " ".join((r["shelf"] or "", r["subjects"] or "", r["second"] or "", r["facet_domain"] or "")).lower()
        ids.append(r["id"])
        hays.append(hay)
        docs.append(_re.findall(r"[a-z0-9]+", hay))
    try:
        from rank_bm25 import BM25Okapi
        bm = BM25Okapi(docs)
        scores = bm.get_scores(tokens)
        scored = [(ids[i], float(scores[i])) for i in range(len(ids)) if scores[i] > 0.0 and any(t in hays[i] for t in tokens)]
        if scored:
            scored.sort(key=lambda x: -x[1])
            return [i for i, _ in scored[:200]]
    except Exception:
        pass
    scored = []
    for rid, hay in zip(ids, hays):
        hits = sum(1 for t in tokens if t in hay)
        if hits:
            scored.append((rid, hits))
    scored.sort(key=lambda x: -x[1])
    return [i for i, _ in scored[:200]]


def hybrid_search(db_path: Path, client: Optional[SidecarClient], query: str,
                  k: int = 30) -> List[dict]:
    """Lexical + semantic + structured, fused by Reciprocal Rank Fusion.

    An item found by two channels outranks an item found by one; the
    semantic channel is optional — without the sidecar the search still
    works, lexically and structurally (never raises for that reason).
    Returns items with the fused score and which channels found them."""
    from .vidura_corpus import meaningful_tokens
    tokens = meaningful_tokens(query)
    if not tokens:
        return []
    rankings: List[Tuple[str, List[str]]] = [("lex", _lexical_ranking(db_path, tokens)),
                                             ("struct", _structured_ranking(db_path, tokens))]
    if client is not None:
        try:
            m = _matrix(db_path)
            if len(m):
                qv = client.embed([query], kind="query")[0]
                rankings.append(("sem", [i for i, _ in m.topk(qv, 100)]))
        except SidecarUnavailable:
            pass  # hybrid keeps working without the sidecar
    fused: Dict[str, float] = {}
    channels: Dict[str, set] = {}
    for name, ranking in rankings:
        for rank, item_id in enumerate(ranking, start=1):
            fused[item_id] = fused.get(item_id, 0.0) + 1.0 / (RRF_K + rank)
            channels.setdefault(item_id, set()).add(name)
    order = sorted(fused, key=lambda i: -fused[i])[:k]
    items = _items(db_path, order)
    return [{**items[i], "score": round(fused[i], 4),
             "channels": sorted(channels.get(i, []))} for i in order if i in items]


# ------------------------------------------------------------------ MMR

def _row_dot(a, b) -> float:
    s = 0.0
    for x, y in zip(a, b):
        s += float(x) * float(y)
    return s


def mmr_select(db_path: Path, cand_ids: Sequence[str], rel: Dict[str, float],
               lam: float = 0.72, n: int = 6) -> List[str]:
    """Greedy MMR over the item vectors: start with the most relevant,
    then each next pick maximises relevance minus similarity to what is
    already chosen. Relevance keeps the lead (lam); diversity refines,
    never replaces it. Without vectors, plain relevance order."""
    cand = [i for i in cand_ids if i in rel]
    if not cand:
        return []
    try:
        m = _matrix(db_path)
    except SidecarUnavailable:
        m = None
    if not m or not len(m):
        return sorted(cand, key=lambda i: -rel[i])[:n]
    pos = {iid: j for j, iid in enumerate(m.ids)}
    vecs = m.m
    pool = [i for i in cand if i in pos]
    if not pool:
        return sorted(cand, key=lambda i: -rel[i])[:n]
    chosen: List[str] = []
    while pool and len(chosen) < n:
        def mmr(i):
            if not chosen:
                return rel[i]
            worst = max(abs(_row_dot(vecs[pos[i]], vecs[pos[c]])) for c in chosen)
            return lam * rel[i] - (1 - lam) * worst
        best = max(pool, key=mmr)
        pool.remove(best)
        chosen.append(best)
    return chosen


def for_plan(db_path: Path, client: SidecarClient, targets: List[str], per_target: int = 4) -> List[dict]:
    """For each plan target, the unfinished saved items closest to it."""
    m = _matrix(db_path)
    targets = [t for t in targets if t and t.strip()]
    if not len(m) or not targets:
        return []
    allow = _allowed(db_path)
    qvs = client.embed(targets, kind="query")
    out, seen = [], set()
    for t, qv in zip(targets, qvs):
        hits = [(i, s) for i, s in m.topk(qv, per_target * 3, allow) if i not in seen][:per_target]
        items = _items(db_path, [i for i, _ in hits])
        picks = [{**items[i], "score": round(s, 3)} for i, s in hits if i in items]
        seen.update(i for i, _ in hits)
        out.append({"target": t, "items": picks})
    return out


def suggest_domains(db_path: Path, client: Optional[SidecarClient], item_ids: List[str],
                    k: int = 7) -> Dict[str, dict]:
    """Category suggestions from the operator's own labels: vote of the
    k nearest operator-labelled items, weighted by similarity. Needs at
    least 3 labels; returns {} until then (no guessing from nothing)."""
    m = _matrix(db_path)
    with _conn(db_path) as c:
        try:
            labelled = {r[0]: r[1] for r in c.execute(
                "SELECT item_id, facet_value FROM item_facet WHERE facet_type='domain' AND assigned_by='operator'")}
        except sqlite3.OperationalError:
            labelled = {}
    if len(labelled) < 3 or not len(m):
        return {}
    pos = {iid: n for n, iid in enumerate(m.ids)}
    lab_ids = [i for i in labelled if i in pos]
    out = {}
    for iid in item_ids:
        if iid not in pos or iid in labelled:
            continue
        v = list(m.m[pos[iid]]) if not hasattr(m.m, "shape") else m.m[pos[iid]].tolist()
        hits = m.topk(v, k + 1, set(lab_ids))
        votes: Dict[str, float] = {}
        for hid, s in hits:
            if hid != iid:
                votes[labelled[hid]] = votes.get(labelled[hid], 0.0) + max(0.0, s)
        if votes:
            best = max(votes, key=votes.get)
            share = votes[best] / (sum(votes.values()) or 1.0)
            top_sim = max((s for hid, s in hits if labelled.get(hid) == best), default=0.0)
            out[iid] = {"domain": best, "confidence": round(share * top_sim, 3), "neighbours": len(hits)}
    return out
