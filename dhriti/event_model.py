"""Canonical ActivityEvent contract & environmental origin classification (L-14).

Separates raw browser observations from inferred interpretations:
- An observation (`origin`, `trigger_event_id`, `outcome`) is never rewritten
  into a psychological claim.
- Popups, ad tabs, and automatic redirects that the user dismisses and returns
  from are classified as `site_generated` (low/medium confidence), never as
  deliberate topic drift.
- Pure stdlib, zero external calls, deterministic.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple

VALID_ORIGINS = (
    "user_directed",      # Explicitly searched or typed
    "user_followed",      # Clicked a link or tag directly
    "site_offered",       # Clicked from a site recommendation surface
    "site_generated",     # Popup, ad tab, or automatic redirect
    "browser_generated",  # Browser/extension internal navigation
    "unknown",
)

VALID_OUTCOMES = (
    "continued",
    "dismissed",
    "returned",
    "explored",
    "unknown",
)


@dataclass
class ActivityEvent:
    event_id: str
    timestamp_utc: str
    work_date: str
    source: str
    event_type: str
    provenance: str = ""
    origin: str = "unknown"
    trigger_event_id: str = ""
    parent_event_id: str = ""
    outcome: str = "unknown"
    confidence: float = 0.0
    privacy_scope: str = "ordinary"   # ordinary | private | redacted
    evidence: Dict[str, object] = field(default_factory=dict)

    def as_dict(self) -> Dict[str, object]:
        return {
            "event_id": self.event_id,
            "timestamp_utc": self.timestamp_utc,
            "work_date": self.work_date,
            "source": self.source,
            "event_type": self.event_type,
            "provenance": self.provenance,
            "origin": self.origin,
            "trigger_event_id": self.trigger_event_id,
            "parent_event_id": self.parent_event_id,
            "outcome": self.outcome,
            "confidence": round(float(self.confidence), 3),
            "privacy_scope": self.privacy_scope,
            "evidence": dict(self.evidence),
        }


def classify_origin(
    *,
    typed_query: bool = False,
    clicked_link: bool = False,
    user_clicked: bool = False,
    from_recommendation: bool = False,
    from_ad_element: bool = False,
    opener_tab_id: Optional[int] = None,
    auto_redirect: bool = False,
    closed_quickly_and_returned: bool = False,
    dwell_secs: float = 0.0,
) -> Tuple[str, str, float]:
    """Correlate browser signals into `(origin, outcome, confidence)`.

    Separates automatic popups/redirects (`site_generated`) from deliberate
    clicks on site-supplied ads or recommendations (`site_offered`).
    """
    if typed_query:
        return ("user_directed", "explored" if dwell_secs >= 15 else "continued", 0.90)
    if from_ad_element:
        if user_clicked:
            outcome = "explored" if dwell_secs >= 20 else ("dismissed" if closed_quickly_and_returned else "continued")
            return ("site_offered", outcome, 0.80)
        outcome = "dismissed" if closed_quickly_and_returned else ("explored" if dwell_secs >= 30 else "unknown")
        conf = 0.88 if closed_quickly_and_returned else 0.72
        return ("site_generated", outcome, conf)
    if auto_redirect:
        outcome = "returned" if closed_quickly_and_returned else ("continued" if dwell_secs >= 10 else "unknown")
        conf = 0.82 if closed_quickly_and_returned else 0.65
        return ("site_generated", outcome, conf)
    if from_recommendation:
        outcome = "explored" if dwell_secs >= 20 else ("dismissed" if closed_quickly_and_returned else "continued")
        return ("site_offered", outcome, 0.78)
    if clicked_link:
        outcome = "explored" if dwell_secs >= 20 else ("returned" if closed_quickly_and_returned else "continued")
        return ("user_followed", outcome, 0.80)
    if opener_tab_id is not None and closed_quickly_and_returned and dwell_secs < 10:
        return ("site_generated", "dismissed", 0.58)
    return ("unknown", "unknown", 0.0)
