"""Multi-perspective investigative cycle (no psychoanalysing, L-15).

Implements the six investigative passes over observed browsing/trail events and
DiscoveryGraph edges without claiming hidden motives:
- Historian: chronological sequence & origins.
- Connector: recurring entities/tags across sessions.
- Explorer: unexpected cross-domain / convergent links.
- Sceptic: challenges weak links (common tags, site-generated detours).
- Storyteller: builds concise provisional narrative from surviving evidence.
- Adjudicator: ranks rival accounts, keeps uncertainty, states what would change it.

Explicitly allows: "There are several connections, but no single story explains them."
Pure stdlib, deterministic, zero external calls.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List

from .discovery import DiscoveryGraph


@dataclass
class Account:
    theory: str
    supporting: List[str] = field(default_factory=list)
    against: List[str] = field(default_factory=list)
    assumptions: List[str] = field(default_factory=list)
    confidence: float = 0.0
    what_would_change_it: str = ""


def investigate(graph: DiscoveryGraph) -> Dict[str, object]:
    """Run all six deterministic investigative passes over a DiscoveryGraph."""
    nodes = list(graph.nodes.values())
    obs_edges = [e for e in graph.edges if e.layer == "observed"]
    inf_edges = [e for e in graph.edges if e.layer == "inferred"]

    # 1. Historian
    directed = [n.label for n in nodes if n.independent_searches > 0]
    site_hits = [n for n in nodes if n.site_origin_hits > 0]
    historian = {
        "nodes": len(nodes),
        "independent_searches": len(directed),
        "observed_navigations": len(obs_edges),
        "site_origin_nodes": len(site_hits),
    }

    # 2. Connector
    convergent = [e for e in inf_edges if e.relation == "convergent"]
    recurring_nodes = [n.label for n in nodes if len(n.sessions) >= 2]
    connector = {
        "inferred_links": len(inf_edges),
        "convergent_links": len(convergent),
        "cross_session_nodes": recurring_nodes[:12],
    }

    # 3. Explorer
    explorer_notes = [
        f"{graph.nodes[e.src].label} <-> {graph.nodes[e.dst].label} ({e.provenance})"
        for e in sorted(inf_edges, key=lambda x: x.weight, reverse=True)[:5]
    ]

    # 4. Sceptic
    sceptic_flags: List[str] = []
    if site_hits:
        sceptic_flags.append(f"{len(site_hits)} node(s) came from recommendations/site-generated navigation, not independent search.")
    if not inf_edges:
        sceptic_flags.append("No rare shared metadata connected separate nodes beyond commonplace terms.")
    if len(nodes) < 3:
        sceptic_flags.append("Too few observations to rule out coincidence.")

    # Rival accounts
    accounts: List[Account] = []
    if convergent:
        accounts.append(Account(
            theory="Separate independent explorations converged on shared rare concepts across days.",
            supporting=[f"{graph.nodes[e.src].label} <-> {graph.nodes[e.dst].label}: {e.provenance}" for e in convergent[:3]],
            against=sceptic_flags[:1] if site_hits else [],
            assumptions=["Shared rare tags reflect related subject matter rather than naming accident."],
            confidence=min(0.85, 0.45 + 0.1 * len(convergent)),
            what_would_change_it="Subsequent searches failing to revisit these shared terms.",
        ))
    if obs_edges:
        accounts.append(Account(
            theory="Direct navigational exploration along one chain of links.",
            supporting=[f"{len(obs_edges)} observed non-ad navigational transitions."],
            against=["Does not by itself explain cross-session independent returns."] if recurring_nodes else [],
            assumptions=["Recorded opener/parent links reflect deliberate follows."],
            confidence=min(0.80, 0.35 + 0.05 * len(obs_edges)),
            what_would_change_it="Evidence that transitions came from site popups or redirects.",
        ))
    if site_hits:
        accounts.append(Account(
            theory="Apparent clustering may partly reflect what sites offered or redirected.",
            supporting=[f"{len(site_hits)} node(s) carried site_offered/site_generated origin."],
            against=[f"{len(directed)} node(s) were independently searched."] if directed else [],
            assumptions=["Site recommendation feeds repeat similar tags."],
            confidence=min(0.75, 0.30 + 0.1 * len(site_hits)),
            what_would_change_it="Direct independent searches matching the same tags outside recommendations.",
        ))
    accounts.append(Account(
        theory="Unrelated coincidence: no single story explains all entries.",
        supporting=["Few rare links." if not inf_edges else "Multiple distinct sessions."],
        against=[f"{len(convergent)} convergent link(s) found."] if convergent else [],
        assumptions=["Coincidental word overlap can occur in short browsing notes."],
        confidence=0.65 if not inf_edges else 0.25,
        what_would_change_it="Recurring cross-session return with independent searches.",
    ))

    # 5. Adjudicator + 6. Storyteller
    accounts.sort(key=lambda a: a.confidence, reverse=True)
    best = accounts[0]
    summary = (
        best.theory if best.confidence >= 0.50
        else "There are several interesting connections, but no single story explains them."
    )
    return {
        "historian": historian,
        "connector": connector,
        "explorer": explorer_notes,
        "sceptic": sceptic_flags,
        "story": summary,
        "adjudicator": {
            "best_theory": best.theory,
            "confidence": round(best.confidence, 3),
            "what_would_change_it": best.what_would_change_it,
        },
        "accounts": [
            {
                "theory": a.theory,
                "supporting": a.supporting,
                "against": a.against,
                "assumptions": a.assumptions,
                "confidence": round(a.confidence, 3),
                "what_would_change_it": a.what_would_change_it,
            }
            for a in accounts
        ],
    }
