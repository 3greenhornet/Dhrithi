"""Emergent concept/category discovery from connected DiscoveryGraph nodes.

Does not rely on a closed 90/180-label list: finds connected components in the
`inferred` DiscoveryGraph layer, names each cluster from its highest-signal
shared tags, and supports proposing, merging, and retiring emergent categories
as new evidence arrives (no psychological labels, L-15).

Pure stdlib, deterministic, zero external calls.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Set

from .discovery import DiscoveryGraph


@dataclass
class EmergentConcept:
    concept_id: str
    name: str
    members: List[str]
    member_labels: List[str]
    shared_tags: List[str]
    sessions: List[str]
    strength: float
    state: str = "proposed"   # proposed | merged | retired
    evidence: List[str] = field(default_factory=list)


def discover_concepts(graph: DiscoveryGraph, *, min_members: int = 2, max_concepts: int = 20) -> List[EmergentConcept]:
    """Discover emergent topic clusters from inferred graph edges (connected components)."""
    adj: Dict[str, Set[str]] = defaultdict(set)
    edge_by_pair: Dict[tuple, float] = {}
    for e in graph.edges:
        if e.layer != "inferred":
            continue
        adj[e.src].add(e.dst)
        adj[e.dst].add(e.src)
        pair = tuple(sorted((e.src, e.dst)))
        edge_by_pair[pair] = max(edge_by_pair.get(pair, 0.0), e.weight)

    visited: Set[str] = set()
    concepts: List[EmergentConcept] = []
    for nid in sorted(adj):
        if nid in visited:
            continue
        stack = [nid]
        comp: List[str] = []
        while stack:
            cur = stack.pop()
            if cur in visited:
                continue
            visited.add(cur)
            comp.append(cur)
            stack.extend(adj[cur] - visited)
        if len(comp) < min_members:
            continue

        tag_counts: Counter = Counter()
        sessions: Set[str] = set()
        for m in comp:
            n = graph.nodes[m]
            tag_counts.update(n.tags)
            sessions.update(n.sessions)
        shared = [t for t, c in tag_counts.most_common(6) if c >= 2]
        if not shared:
            shared = [t for t, _ in tag_counts.most_common(3)]
        name = " · ".join(t.title() for t in shared[:3]) if shared else "Connected cluster"
        w_sum = sum(
            edge_by_pair.get(tuple(sorted((comp[i], comp[j]))), 0.0)
            for i in range(len(comp))
            for j in range(i + 1, len(comp))
        )
        concepts.append(EmergentConcept(
            concept_id=f"c-{sorted(comp)[0][:8]}",
            name=name,
            members=sorted(comp),
            member_labels=[graph.nodes[m].label for m in sorted(comp)[:8]],
            shared_tags=shared,
            sessions=sorted(sessions),
            strength=round(w_sum, 3),
            evidence=[f"{len(comp)} linked nodes across {len(sessions)} session(s)"],
        ))

    concepts.sort(key=lambda c: (len(c.sessions), c.strength), reverse=True)
    return concepts[:max_concepts]


def merge_concepts(a: EmergentConcept, b: EmergentConcept, name: str = "") -> EmergentConcept:
    """Combine two overlapping emergent concepts without losing provenance."""
    members = sorted(set(a.members) | set(b.members))
    labels = list(dict.fromkeys(a.member_labels + b.member_labels))[:12]
    tags = list(dict.fromkeys(a.shared_tags + b.shared_tags))[:8]
    sessions = sorted(set(a.sessions) | set(b.sessions))
    return EmergentConcept(
        concept_id=f"m-{a.concept_id}-{b.concept_id}"[:24],
        name=name.strip() or f"{a.name} / {b.name}",
        members=members,
        member_labels=labels,
        shared_tags=tags,
        sessions=sessions,
        strength=round(a.strength + b.strength, 3),
        state="merged",
        evidence=a.evidence + b.evidence,
    )
