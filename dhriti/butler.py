"""The butler's draft: it knows the situation, and can say it in several wordings.

The situation from the days: what grew this week, what came back, what waits half-done, how sure the readings are. The wordings
are drafts — `VOICE.md` has not been gone through — so every one can be struck, kept or changed by hand, and a struck one is never
said again. The form of address is the person's own choice, never guessed: "you" until they choose otherwise. Nothing here is
sent anywhere or said anywhere else; it is a draft shown as a draft.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import List, Optional

FORMS = ("you", "sir", "madam", "the name they gave")     # the last one: the form they wrote themselves


class Butler:
    def __init__(self, home, now=time.time):
        self.home, self.now = Path(home), now
        self.file = self.home / "butler.json"

    def _mind(self) -> dict:
        try:
            d = json.loads(self.file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            d = {}
        return {"form": "you", "own": "", "struck": [], "kept": [], **(d if isinstance(d, dict) else {})}

    def _write(self, d: dict) -> None:
        self.home.mkdir(parents=True, exist_ok=True)
        tmp = self.file.with_suffix(".tmp")
        tmp.write_text(json.dumps(d), encoding="utf-8")
        tmp.replace(self.file)

    # ------------------------------------------------------------ the situation
    def situation(self, note: dict) -> dict:
        """note: what WeekNote.of() says. The facts a butler may speak, and none other."""
        grew, off, came = note.get("grew") or [], note.get("put_off") or [], note.get("came_back") or []
        return {"grew": [g["name"] for g in grew if g["name"]][:3], "grew_hours": sum(g["hours"] for g in grew),
                "came_back": [c["name"] for c in came if c["name"]][:3], "waiting": [o["name"] for o in off if o["name"]][:3],
                "quiet_days": max((o["quiet"] for o in off), default=0), "sure": note.get("sure")}

    @staticmethod
    def _wordings(s: dict) -> List[str]:
        grew = ", ".join(s["grew"]) or "nothing yet"
        came = ", ".join(s["came_back"]) or "nothing that left and returned"
        waiting = ", ".join(s["waiting"]) or "nothing stands half-done"
        sure = "not sure enough to say" if s["sure"] is None else f"{round(s['sure'] * 100)} sure of its readings"
        return [
            f"This week {grew} grew the most; {came}. {sure}.",
            f"Where the work stands: {grew} took the most time this week. Waiting quietly: {waiting}.",
            f"A short word: {grew} grew, {waiting} wait" + (f" (the longest for {s['quiet_days']} days)" if s["quiet_days"] else "") + f", and the readings are {sure}.",
        ]

    def drafts(self, note: dict) -> dict:
        d, s = self._mind(), self.situation(note)
        words = [{"n": n, "text": w, "kept": n in d["kept"], "struck": n in d["struck"]} for n, w in enumerate(self._wordings(s))]
        return {"form": self.form_of(d), "own": d["own"], "wordings": words, "forms": FORMS, "sure": s["sure"]}

    # ------------------------------------------------------------ the person's word
    def form_of(self, d: Optional[dict] = None) -> str:
        d = d or self._mind()
        return d["own"] if d["form"] == "the name they gave" else d["form"]

    def choose(self, form: str, own: str = "") -> str:
        """The form of address, the person's own words or one of the offered ones. Says what it was."""
        d, was = self._mind(), self.form_of()
        d["form"] = "the name they gave" if form == "the name they gave" and own else (form if form in FORMS else "you")
        d["own"] = own if d["form"] == "the name they gave" else ""
        self._write(d)
        return was

    def verdict(self, which: int, keep: bool) -> bool:
        """Keep or strike a wording. Struck ones are never said again."""
        d = self._mind()
        if keep:
            d["kept"] = sorted({*d["kept"], which})
            d["struck"] = [w for w in d["struck"] if w != which]
        else:
            d["struck"] = sorted({*d["struck"], which})
            d["kept"] = [w for w in d["kept"] if w != which]
        self._write(d)
        return True
