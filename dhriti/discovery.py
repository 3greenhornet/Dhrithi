"""Open-ended Curiosity & Discovery graph (no CV, no psychoanalysing — L-15).

Works on ANY browsing metadata (tags, artists, subjects, repos, terms, pages),
never restricted to a single site or fixed 90-label taxonomy. Keeps two things
strictly separate:
1. Observed exploration edges (what the person actually navigated, clicked, or
   independently searched).
2. Inferred shared-metadata connections (distinct items sharing rare tags or
   concepts — clearly labelled `inferred`, never rewritten as deliberate jumps).

Distinguishes site-wide commonness (tags appearing everywhere) from personal
recurrence (rare tags connecting multiple independently explored entities).
Pure stdlib, deterministic, zero external calls.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Set, Tuple


@dataclass
class DiscoveryNode:
    node_id: str
    kind: str            # entity | page | search | tag | concept
    label: str
    tags: Set[str] = field(default_factory=set)
    independent_searches: int = 0
    exposures: int = 0
    clicks: int = 0
    site_origin_hits: int = 0   # hits attributed to site_offered / site_generated
    sessions: Set[str] = field(default_factory=set)


@dataclass
class DiscoveryEdge:
    src: str
    dst: str
    relation: str        # navigational | semantic | shared_metadata | recurrent | convergent
    layer: str           # observed | inferred
    weight: float
    provenance: str


class DiscoveryGraph:
    """Builds separate observed vs. inferred cross-session discovery connections."""

    def __init__(self) -> None:
        self.nodes: Dict[str, DiscoveryNode] = {}
        self.edges: List[DiscoveryEdge] = []

    def add_observation(
        self,
        node_id: str,
        label: str,
        *,
        kind: str = "entity",
        tags: Iterable[str] = (),
        origin: str = "unknown",
        session_id: str = "",
        from_node: str = "",
    ) -> DiscoveryNode:
        norm_tags = {str(t).strip().lower() for t in tags if str(t).strip()}
        node = self.nodes.get(node_id)
        if node is None:
            node = DiscoveryNode(node_id=node_id, kind=kind, label=label, tags=set(norm_tags))
            self.nodes[node_id] = node
        else:
            node.tags.update(norm_tags)
        if session_id:
            node.sessions.add(session_id)

        # Keep evidence types distinct (exposure vs. deliberate click vs. independent search).
        if origin == "user_directed":
            node.independent_searches += 1
        elif origin == "user_followed":
            node.clicks += 1
        elif origin in ("site_offered", "site_generated"):
            node.site_origin_hits += 1
        else:
            node.exposures += 1

        if from_node and from_node in self.nodes and from_node != node_id and origin != "site_generated":
            self.edges.append(DiscoveryEdge(
                src=from_node,
                dst=node_id,
                relation="navigational",
                layer="observed",
                weight=1.0,
                provenance=f"observed {origin} navigation",
            ))
        return node

    def infer_shared_connections(self, *, min_idf_score: float = 0.75, max_edges: int = 50) -> List[DiscoveryEdge]:
        """Connect distinct nodes that share *rare* tags/concepts (IDF-weighted).

        Popular site-wide tags (low IDF) contribute little; rare tags linking
        two independently explored nodes across sessions surface as `inferred`
        connections without rewriting the person's observed navigation history.
        """
        tag_df: Counter = Counter()
        for n in self.nodes.values():
            for t in n.tags:
                tag_df[t] += 1
        total = max(1, len(self.nodes))
        idf: Dict[str, float] = {t: math.log((total + 1) / (df + 1)) + 0.5 for t, df in tag_df.items()}

        tag_to_nodes: Dict[str, List[str]] = defaultdict(list)
        for nid, n in self.nodes.items():
            for t in n.tags:
                tag_to_nodes[t].append(nid)

        pair_tags: Dict[Tuple[str, str], Set[str]] = defaultdict(set)
        for t, nids in tag_to_nodes.items():
            if len(nids) < 2:
                continue
            for i in range(len(nids)):
                for j in range(i + 1, len(nids)):
                    a, b = sorted((nids[i], nids[j]))
                    pair_tags[(a, b)].add(t)

        inferred: List[DiscoveryEdge] = []
        for (a, b), shared in pair_tags.items():
            score = sum(idf[t] for t in shared)
            if score < min_idf_score:
                continue
            na, nb = self.nodes[a], self.nodes[b]
            cross_session = bool(na.sessions and nb.sessions and na.sessions != nb.sessions)
            both_independent = na.independent_searches > 0 and nb.independent_searches > 0
            rel = "convergent" if (cross_session and both_independent) else "shared_metadata"
            shown = ", ".join(sorted(shared)[:4])
            inferred.append(DiscoveryEdge(
                src=a,
                dst=b,
                relation=rel,
                layer="inferred",
                weight=round(score, 3),
                provenance=f"shared rare metadata: {shown}",
            ))

        inferred.sort(key=lambda e: e.weight, reverse=True)
        kept = inferred[:max_edges]
        # Replace previous inferred layer cleanly without touching observed edges
        self.edges = [e for e in self.edges if e.layer == "observed"] + kept
        return kept


def build_discovery_from_home(home, *, days: int = 14, max_edges: int = 40) -> dict:
    """Build a privacy-safe DiscoveryGraph from real `record.sqlite3` & `trail.sqlite3`.

    Strictly skips `private=1`, `hidden=1`, and redacted entries. Uses only
    text/tag/host metadata — zero CV, zero psychoanalysing (L-15).
    """
    import re
    import sqlite3
    import time
    from pathlib import Path
    from urllib.parse import urlsplit

    home = Path(home)
    cutoff = time.time() - max(1, int(days)) * 86400
    g = DiscoveryGraph()
    redacted = set()
    try:
        from .redact import Redactions
        redacted = set(Redactions(home).ids())
    except Exception:
        pass

    stop = {"the", "and", "for", "with", "that", "this", "from", "what", "how", "why", "you", "your", "are", "was", "not", "but", "have", "has", "can", "will", "about", "into", "more", "some", "one", "all", "its", "out", "new", "day", "google", "search", "youtube", "chatgpt", "com", "http", "https", "www"}

    def _extract_tags(text: str, host: str = "") -> List[str]:
        toks = re.findall(r"[a-zA-Z][a-zA-Z0-9_-]{2,24}", str(text or "").lower())
        out = [t for t in toks if t not in stop and not t.isdigit()]
        if host:
            h = host.replace("www.", "", 1).split(":")[0]
            if h:
                out.append(h)
        return list(dict.fromkeys(out))[:12]

    # 1. Read non-private, non-hidden steps from record.sqlite3 via steps.py
    #    (gives REAL `says` descriptions/tags, `led` links, and `origin` classification from L-14).
    rp = home / "record.sqlite3"
    seen_days = set()
    if rp.exists():
        try:
            from .record import Record
            from .steps import steps as build_steps
            rec = Record(home)
            # Row-level privacy boundary: collect hidden/private URLs & text fingerprints
            # so a hidden item on the same day as a visible search can NEVER enter the graph.
            hidden_urls = set()
            hidden_texts = set()
            for hr in rec.run("SELECT url, text FROM item WHERE COALESCE(private,0)=1 OR COALESCE(hidden,0)=1"):
                hu = str(hr.get("url") or "").strip().lower()
                ht = " ".join(str(hr.get("text") or "").lower().split())[:120]
                if hu:
                    hidden_urls.add(hu)
                if ht and len(ht) >= 3:
                    hidden_texts.add(ht)
            day_rows = rec.run(
                "SELECT DISTINCT date(at,'unixepoch','localtime') AS d FROM item "
                "WHERE at>=? AND COALESCE(private,0)=0 AND COALESCE(hidden,0)=0 ORDER BY d",
                (cutoff,),
            )
            for dr in day_rows:
                day_k = str(dr["d"] or "")
                if not day_k:
                    continue
                seen_days.add(day_k)
                try:
                    day_steps = build_steps(rec, day_k)
                except Exception:
                    continue
                for s in day_steps:
                    if s.get("private"):
                        continue
                    sid = str(s.get("id") or "")
                    if not sid or sid in redacted:
                        continue
                    s_url = str(s.get("url") or "").strip().lower()
                    s_txt = " ".join(str(s.get("text") or "").lower().split())[:120]
                    if (s_url and s_url in hidden_urls) or (s_txt and s_txt in hidden_texts):
                        continue
                    lbl = " ".join(str(s.get("text") or s.get("surface") or "").split())[:60]
                    if not lbl:
                        continue
                    # Preserve explicit page tags FIRST so a long description never crowds them out.
                    explicit_tags = [str(t).strip().lower() for t in (s.get("tags") or []) if str(t).strip() and str(t).strip().lower() not in stop]
                    desc = str(s.get("description") or s.get("says") or "")
                    host = (urlsplit(str(s.get("url") or "")).hostname or "")
                    text_tags = _extract_tags(f"{lbl} {desc}", host)
                    tags = list(dict.fromkeys(explicit_tags[:16] + text_tags))[:24]
                    origin = str(s.get("origin") or "unknown")
                    led = str(s.get("led") or "")
                    g.add_observation(
                        sid, lbl,
                        kind=str(s.get("kind") or "page"),
                        tags=tags,
                        origin=origin,
                        session_id=day_k,
                        from_node=led if led in g.nodes else "",
                    )
        except Exception:
            pass

    # 2. Add non-private, non-redacted trail nodes (resolved domain/project/label)
    tp = home / "trail.sqlite3"
    if tp.exists():
        c = sqlite3.connect(f"file:{tp}?mode=ro", uri=True, timeout=5)
        try:
            c.row_factory = sqlite3.Row
            have = {r[1] for r in c.execute("PRAGMA table_info(trail)")}
            sel_dom = "COALESCE(domain,'')" if "domain" in have else "''"
            sel_prj = "COALESCE(project,'')" if "project" in have else "''"
            for r in c.execute(
                f"SELECT id, at, surface, place, topic, label, parent, sure, {sel_dom} AS domain, {sel_prj} AS project "
                "FROM trail WHERE at>=? ORDER BY at ASC",
                (cutoff,),
            ):
                eid = str(r["id"])
                if eid in redacted or eid in g.nodes:
                    continue
                lbl = str(r["label"] or r["topic"] or "").strip()
                if not lbl or lbl == "Other topic":
                    continue
                day_k = time.strftime("%Y-%m-%d", time.localtime(r["at"] or 0))
                tags = _extract_tags(f"{lbl} {r['topic']} {r['project']}", str(r["place"] or ""))
                # Do NOT assume every trail row was user_directed — respect unknown when provenance is absent.
                origin = "user_directed" if r["surface"] == "search" else ("user_followed" if r["sure"] in ("fact", "you") else "unknown")
                parent = str(r["parent"] or "") if str(r["parent"] or "") in g.nodes else ""
                g.add_observation(
                    eid, lbl,
                    kind="search" if r["surface"] == "search" else "page",
                    tags=tags,
                    origin=origin,
                    session_id=day_k,
                    from_node=parent,
                )
        finally:
            c.close()

    inferred = g.infer_shared_connections(min_idf_score=1.2, max_edges=max_edges)
    obs = [e for e in g.edges if e.layer == "observed"]
    from .concepts import discover_concepts
    from .investigation import investigate
    concepts = discover_concepts(g, min_members=2, max_concepts=15)
    inv = investigate(g)
    return {
        "ok": True,
        "days": int(days),
        "node_count": len(g.nodes),
        "observed_count": len(obs),
        "inferred_count": len(inferred),
        "story": inv["story"],
        "investigation": inv,
        "concepts": [
            {
                "id": c.concept_id,
                "name": c.name,
                "members": c.member_labels,
                "shared_tags": c.shared_tags,
                "sessions": c.sessions,
                "strength": c.strength,
                "state": c.state,
            }
            for c in concepts
        ],
        "inferred_edges": [
            {
                "src": e.src,
                "src_label": g.nodes[e.src].label,
                "dst": e.dst,
                "dst_label": g.nodes[e.dst].label,
                "relation": e.relation,
                "layer": e.layer,
                "weight": e.weight,
                "provenance": e.provenance,
            }
            for e in inferred
        ],
    }
