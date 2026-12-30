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
