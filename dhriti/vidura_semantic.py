"""Vidura by meaning: an embedding index over the saved library.

- index:     every item (title + channel/description) embedded once by
             the sidecar, stored in vidura.sqlite3 (item_vec), rebuilt
             only for new items or when the model changes.
- search:    a query finds items by meaning ("trees" finds "inorder
             traversal" even without the word).
- for_plan:  today's plan targets matched against unfinished items.
- suggest:   category suggestions learned from the operator's own
             labels (nearest labelled neighbours); the label names alone
             are only a weak fallback. Suggestions are shown, never
             written, until the operator accepts one.
"""
from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path
from typing import Dict, List, Optional

from .semantic import Matrix, SidecarClient, SidecarUnavailable, from_blob, to_blob

_status: Dict = {"running": False, "done": 0, "total": 0, "error": None, "backend": None,
                 "started_at": None, "finished_at": None}
_lock = threading.Lock()
_cache: Dict = {}


def _conn(db_path: Path) -> sqlite3.Connection:
    c = sqlite3.connect(str(db_path), timeout=10)
    c.row_factory = sqlite3.Row
    c.execute("CREATE TABLE IF NOT EXISTS item_vec (item_id TEXT PRIMARY KEY, model TEXT, vec BLOB)")
    return c


def _text_of(row) -> str:
    desc = (row["description"] or "")[:300]
    return f"{row['title']}. {desc}".strip()


def status(db_path: Path) -> Dict:
    with _conn(db_path) as c:
        total = c.execute("SELECT count(*) FROM content_item").fetchone()[0]
        done = c.execute("SELECT count(*) FROM item_vec").fetchone()[0]
        model = c.execute("SELECT model FROM item_vec LIMIT 1").fetchone()
    return {**_status, "indexed": done, "library": total, "model": model[0] if model else None}


def build_index(db_path: Path, client: SidecarClient, batch: int = 64) -> Dict:
    """Embed items that have no vector (or a vector from another model)."""
    with _lock:
        if _status["running"]:
            return dict(_status)
        _status.update(running=True, error=None, done=0, started_at=time.time(), finished_at=None)
    try:
        probe = client.embed(["probe"], kind="passage")
        model = getattr(client, "backend", "unknown")
        _status["backend"] = model
        with _conn(db_path) as c:
            c.execute("DELETE FROM item_vec WHERE model IS NOT ? ", (model,))
            rows = c.execute(
                "SELECT id, title, description FROM content_item "
                "WHERE id NOT IN (SELECT item_id FROM item_vec)").fetchall()
        _status["total"] = len(rows)
        for i in range(0, len(rows), batch):
            chunk = rows[i:i + batch]
            vecs = client.embed([_text_of(r) for r in chunk], kind="passage")
            with _conn(db_path) as c:
                c.executemany("INSERT OR REPLACE INTO item_vec (item_id, model, vec) VALUES (?,?,?)",
                              [(r["id"], model, to_blob(v)) for r, v in zip(chunk, vecs)])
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
