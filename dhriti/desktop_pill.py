"""OS-level always-on-top floating pill for Dhriti (Windows / cross-platform tkinter).

Combines OS-level reliability (stays above Brave, brave://, /vidura, Gemini,
YouTube, YT Music, Antigravity IDE, VS Code, Terminal) with the live intelligence
from the browser pill:
  - Live active goal + countdown timer (work/break)
  - Live trail topic & focus mark (✓ on goal, ✕ off goal, ? unclear, ⟳ linking)
  - Expanded branch chain ("A → B → C") with link reason
  - Quick Done button on each goal
  - Add a goal directly inside the pill
  - Park a thought directly inside the pill
  - One-click focus correction ("It fits my goal" / "Not on goal") on latest entry
  - Quick buttons for Today, Goals, Trail, Vidura, Butler, and Close

Zero extra dependencies — uses Python's standard-library tkinter.
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path
from typing import Optional

BASE_URL = "http://127.0.0.1:7311"
HOME = Path.home() / ".dhriti"
STATE_FILE = HOME / "desktop_pill.json"
PID_FILE = HOME / "desktop_pill.pid"

BG = "#14151d"
BG_PANEL = "#1a1c28"
BG_INPUT = "#1e202c"
BORDER = "#56526f"
TEXT = "#f3f1f8"
MUTED = "#a8a5b8"
LAVENDER = "#c5b8f8"
GREEN = "#8fd8b6"
AMBER = "#ecbd80"
CORAL = "#f3a79d"

MARK_UI = {
    "on": ("✓", GREEN, "fits a goal"),
    "off": ("✕", CORAL, "not on your goals"),
    "unsure": ("?", AMBER, "unclear"),
    "pending": ("⟳", LAVENDER, "checking…"),
}


def _post_json(path: str, payload: dict | None = None, timeout: float = 3.5) -> Optional[dict]:
    data = json.dumps(payload or {}).encode("utf-8")
    req = urllib.request.Request(
        BASE_URL + path,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return None


def _load_pos() -> dict:
    try:
        d = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        if isinstance(d, dict) and isinstance(d.get("x"), int) and isinstance(d.get("y"), int):
            return d
    except (OSError, ValueError):
        pass
    return {}


def _save_pos(x: int, y: int) -> None:
    try:
        HOME.mkdir(parents=True, exist_ok=True)
        STATE_FILE.write_text(json.dumps({"x": int(x), "y": int(y)}), encoding="utf-8")
    except OSError:
        pass


def _write_pid() -> None:
    try:
        HOME.mkdir(parents=True, exist_ok=True)
        PID_FILE.write_text(str(os.getpid()), encoding="utf-8")
    except OSError:
        pass


def _format_timer(timer: Optional[dict]) -> str:
    if not timer or not timer.get("end"):
        return ""
    left = int((timer["end"] / 1000.0) - time.time())
    if left <= 0:
        return ""
    mm, ss = divmod(left, 60)
    phase = str(timer.get("phase") or "work")
    return f"Break {mm}:{ss:02d}" if phase == "break" else f"{mm}:{ss:02d}"


class DesktopPill:
    def __init__(self) -> None:
        import tkinter as tk

        self.tk = tk
        self.root = tk.Tk()
        self.root.title("Dhriti Pill")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        try:
            self.root.attributes("-alpha", 0.97)
        except Exception:
            pass
        self.root.configure(bg=BORDER)

        self.expanded = False
        self.goals: list[dict] = []
        self.daemon_ok = False
        self.timer_state: Optional[dict] = None
        self.trail: dict = {}
        self.linking = False
        self.status_msg = ""
        self._status_until = 0.0
        self._last_goals_sig = ""
        self._spin_i = 0
        self._drag_dx = 0
        self._drag_dy = 0
        self._drag_moved = False
        self._alive = True

        # Outer 1px border frame
        self.card = tk.Frame(self.root, bg=BG, bd=0, highlightthickness=0)
        self.card.pack(fill="both", expand=True, padx=1, pady=1)

        # Compact header bar
        self.header = tk.Frame(self.card, bg=BG, cursor="fleur")
        self.header.pack(fill="x", padx=10, pady=7)

        self.dot = tk.Label(self.header, text="●", fg=AMBER, bg=BG, font=("Segoe UI", 9))
        self.dot.pack(side="left", padx=(0, 6))

        self.label = tk.Label(
            self.header, text="Focus…", fg=TEXT, bg=BG,
            font=("Segoe UI", 9, "bold"), anchor="w",
        )
        self.label.pack(side="left", padx=(0, 6))

        self.timer_lbl = tk.Label(
            self.header, text="", fg=LAVENDER, bg=BG,
            font=("Consolas", 9, "bold"),
        )
        self.timer_lbl.pack(side="left", padx=(0, 6))

        self.cur_lbl = tk.Label(
            self.header, text="", fg=MUTED, bg=BG,
            font=("Segoe UI", 8), anchor="w",
        )
        self.cur_lbl.pack(side="left", padx=(0, 2))

        self.cur_mark = tk.Label(
            self.header, text="", fg=LAVENDER, bg=BG,
            font=("Segoe UI", 9, "bold"),
        )
        self.cur_mark.pack(side="left", padx=(0, 6))

        self.grip = tk.Label(self.header, text="⋮", fg=MUTED, bg=BG, font=("Segoe UI", 10))
        self.grip.pack(side="right")

        # Expandable panel (hidden by default)
        self.panel = tk.Frame(self.card, bg=BG_PANEL)

        # Live branch chain
        self.branch_hdr = tk.Label(
            self.panel, text="LIVE TRAIL", fg=MUTED, bg=BG_PANEL,
            font=("Segoe UI", 7, "bold"), anchor="w",
        )
        self.branch_hdr.pack(fill="x", padx=10, pady=(8, 1))

        self.branch_lbl = tk.Label(
            self.panel, text="Waiting for activity…", fg=TEXT, bg=BG_PANEL,
            font=("Segoe UI", 8), justify="left", anchor="w", wraplength=330,
        )
        self.branch_lbl.pack(fill="x", padx=10, pady=(0, 2))

        self.branch_meta = tk.Label(
            self.panel, text="", fg=MUTED, bg=BG_PANEL,
            font=("Segoe UI", 7), justify="left", anchor="w", wraplength=330,
        )
        self.branch_meta.pack(fill="x", padx=10, pady=(0, 4))

        # One-click focus correction for latest entry
        self.fix_btn = tk.Button(
            self.panel, text="", command=self._toggle_latest_mark,
            bg="#2a2c3b", fg=TEXT, activebackground="#3a3d52", activeforeground=TEXT,
            relief="flat", bd=0, padx=8, pady=3, font=("Segoe UI", 8), cursor="hand2",
        )

        # Goals list with Done buttons
        tk.Label(
            self.panel, text="GOALS TODAY", fg=MUTED, bg=BG_PANEL,
            font=("Segoe UI", 7, "bold"), anchor="w",
        ).pack(fill="x", padx=10, pady=(8, 2))

        self.goals_frame = tk.Frame(self.panel, bg=BG_PANEL)
        self.goals_frame.pack(fill="x", padx=10, pady=(0, 4))

        # Add goal input
        self.goal_entry = tk.Entry(
            self.panel, bg=BG_INPUT, fg=TEXT, insertbackground=LAVENDER,
            relief="flat", bd=0, highlightthickness=1, highlightbackground=BORDER,
            highlightcolor=LAVENDER, font=("Segoe UI", 8),
        )
        self.goal_entry.insert(0, "Add a goal, then Enter")
        self.goal_entry.config(fg=MUTED)
        self.goal_entry.pack(fill="x", padx=10, pady=(2, 6), ipady=4)
        self.goal_entry.bind("<FocusIn>", lambda _e: self._clear_placeholder(self.goal_entry, "Add a goal, then Enter"))
        self.goal_entry.bind("<FocusOut>", lambda _e: self._restore_placeholder(self.goal_entry, "Add a goal, then Enter"))
        self.goal_entry.bind("<Return>", self._submit_goal)

        # Park thought input
        tk.Label(
            self.panel, text="PARK A THOUGHT", fg=MUTED, bg=BG_PANEL,
            font=("Segoe UI", 7, "bold"), anchor="w",
        ).pack(fill="x", padx=10, pady=(2, 2))

        self.park_entry = tk.Entry(
            self.panel, bg=BG_INPUT, fg=TEXT, insertbackground=LAVENDER,
            relief="flat", bd=0, highlightthickness=1, highlightbackground=BORDER,
            highlightcolor=LAVENDER, font=("Segoe UI", 8),
        )
        self.park_entry.insert(0, "Write it down for later, then Enter")
        self.park_entry.config(fg=MUTED)
        self.park_entry.pack(fill="x", padx=10, pady=(0, 4), ipady=4)
        self.park_entry.bind("<FocusIn>", lambda _e: self._clear_placeholder(self.park_entry, "Write it down for later, then Enter"))
        self.park_entry.bind("<FocusOut>", lambda _e: self._restore_placeholder(self.park_entry, "Write it down for later, then Enter"))
        self.park_entry.bind("<Return>", self._submit_park)

        self.msg_lbl = tk.Label(
            self.panel, text="", fg=GREEN, bg=BG_PANEL,
            font=("Segoe UI", 8), anchor="w", wraplength=330,
        )
        self.msg_lbl.pack(fill="x", padx=10, pady=(0, 4))

        # Quick links
        btn_row = tk.Frame(self.panel, bg=BG_PANEL)
        btn_row.pack(fill="x", padx=8, pady=(2, 6))
        for text, route in (
            ("Today", "/day"),
            ("Goals", "/goals"),
            ("Trail", "/trail"),
            ("Vidura", "/vidura"),
            ("Butler", "/butler"),
        ):
            b = tk.Button(
                btn_row, text=text,
                command=lambda r=route: webbrowser.open(BASE_URL + r),
                bg="#2a2c3b", fg=LAVENDER, activebackground="#3a3d52", activeforeground=TEXT,
                relief="flat", bd=0, padx=8, pady=3, font=("Segoe UI", 8), cursor="hand2",
            )
            b.pack(side="left", padx=2)

        foot = tk.Frame(self.panel, bg=BG_PANEL)
        foot.pack(fill="x", padx=10, pady=(0, 7))
        tk.Label(
            foot, text="Always on top · drag to move",
            fg=MUTED, bg=BG_PANEL, font=("Segoe UI", 7),
        ).pack(side="left")
        tk.Button(
            foot, text="Close", command=self.close,
            bg=BG_PANEL, fg=MUTED, activebackground=BG_PANEL, activeforeground=TEXT,
            relief="flat", bd=0, font=("Segoe UI", 7), cursor="hand2",
        ).pack(side="right")

        # Bind drag + click-to-expand on compact header widgets
        for w in (self.header, self.dot, self.label, self.timer_lbl, self.cur_lbl, self.cur_mark, self.grip):
            w.bind("<ButtonPress-1>", self._on_press)
            w.bind("<B1-Motion>", self._on_drag)
            w.bind("<ButtonRelease-1>", self._on_release)

        # Position on screen
        self.root.update_idletasks()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        saved = _load_pos()
        if saved:
            x = max(8, min(saved["x"], sw - 200))
            y = max(8, min(saved["y"], sh - 80))
        else:
            x = max(8, sw - 340)
            y = max(8, sh - 92)
        self.root.geometry(f"+{x}+{y}")

        self._poll_thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._poll_thread.start()

        self.root.after(400, self._tick_ui)
        self.root.after(1500, self._keep_topmost)

    def _clear_placeholder(self, entry, ph: str) -> None:
        if entry.get() == ph:
            entry.delete(0, "end")
            entry.config(fg=TEXT)

    def _restore_placeholder(self, entry, ph: str) -> None:
        if not entry.get().strip():
            entry.delete(0, "end")
            entry.insert(0, ph)
            entry.config(fg=MUTED)

    def _flash(self, msg: str, secs: float = 4.0) -> None:
        self.status_msg = msg
        self._status_until = time.time() + secs

    def _submit_goal(self, _e=None) -> None:
        val = self.goal_entry.get().strip()
        if not val or val == "Add a goal, then Enter":
            return
        r = _post_json("/api/focus/add", {"text": val, "source": "desktop_pill"})
        if r and r.get("ok"):
            self.goal_entry.delete(0, "end")
            self.goals = r.get("goals") or self.goals
            self._flash("Goal added.")
            self._last_goals_sig = ""
            self._refresh_text()
        else:
            self._flash("Could not add goal (daemon offline?).")

    def _submit_park(self, _e=None) -> None:
        val = self.park_entry.get().strip()
        if not val or val == "Write it down for later, then Enter":
            return
        r = _post_json("/api/focus/park", {"text": val, "source": "desktop_pill"})
        if r and r.get("ok"):
            self.park_entry.delete(0, "end")
            self._flash(f"Parked. {r.get('open', '')} waiting.")
            self._refresh_text()
        else:
            self._flash("Could not park thought.")

    def _finish_goal(self, gid: str) -> None:
        r = _post_json("/api/focus/done", {"id": gid, "source": "desktop_pill"})
        if r and r.get("ok"):
            self.goals = r.get("goals") or []
            self._flash("Marked done.")
            self._last_goals_sig = ""
            self._refresh_text()
        else:
            self._flash("Could not mark done.")

    def _latest(self) -> Optional[dict]:
        recent = self.trail.get("recent") or []
        return recent[-1] if recent else None

    def _toggle_latest_mark(self) -> None:
        t = self._latest()
        if not t or not t.get("h"):
            return
        want_on = t.get("mark") != "on"
        r = _post_json("/api/focus/correct", {
            "text_sha256": t.get("h"),
            "on_focus": want_on,
            "trail_id": t.get("id"),
            "source": "desktop_pill",
        })
        if r and r.get("ok"):
            t["mark"] = "on" if want_on else "off"
            self._flash("Updated: fits your goal." if want_on else "Updated: not on your goals.")
            self._refresh_text()
        else:
            self._flash("Could not update mark.")

    def _on_press(self, event) -> None:
        self._drag_dx = event.x_root - self.root.winfo_x()
        self._drag_dy = event.y_root - self.root.winfo_y()
        self._drag_moved = False

    def _on_drag(self, event) -> None:
        nx = event.x_root - self._drag_dx
        ny = event.y_root - self._drag_dy
        if abs(nx - self.root.winfo_x()) + abs(ny - self.root.winfo_y()) > 3:
            self._drag_moved = True
        self.root.geometry(f"+{nx}+{ny}")

    def _on_release(self, _event) -> None:
        if self._drag_moved:
            _save_pos(self.root.winfo_x(), self.root.winfo_y())
        else:
            self.toggle()

    def toggle(self) -> None:
        self.expanded = not self.expanded
        if self.expanded:
            self.panel.pack(fill="both", expand=True)
            self._last_goals_sig = ""
        else:
            self.panel.pack_forget()
        self._refresh_text()

    def _poll_loop(self) -> None:
        while self._alive:
            fg = _post_json("/api/focus/get")
            tm = _post_json("/api/timer/state")
            tr = _post_json("/api/focus/trail")
            if fg and fg.get("ok"):
                self.daemon_ok = True
                self.goals = [g for g in (fg.get("goals") or []) if g.get("text")]
            else:
                self.daemon_ok = False
            if tm and tm.get("ok"):
                self.timer_state = tm.get("timer")
            if tr and tr.get("ok"):
                self.trail = tr
                self.linking = bool(tr.get("linking"))
            time.sleep(3.0)

    def _refresh_goals_ui(self) -> None:
        sig = json.dumps([(g.get("id"), g.get("text")) for g in self.goals[:6]])
        if sig == self._last_goals_sig:
            return
        self._last_goals_sig = sig
        for child in list(self.goals_frame.winfo_children()):
            child.destroy()
        if not self.goals:
            self.tk.Label(
                self.goals_frame,
                text="No active goal today." if self.daemon_ok else "Cannot reach Dhriti on 127.0.0.1:7311.",
                fg=MUTED, bg=BG_PANEL, font=("Segoe UI", 8), anchor="w",
            ).pack(fill="x")
            return
        for g in self.goals[:6]:
            row = self.tk.Frame(self.goals_frame, bg=BG_PANEL)
            row.pack(fill="x", pady=1)
            self.tk.Label(
                row, text=str(g.get("text") or ""), fg=TEXT, bg=BG_PANEL,
                font=("Segoe UI", 8), anchor="w", wraplength=245, justify="left",
            ).pack(side="left", fill="x", expand=True)
            gid = str(g.get("id") or "")
            if gid:
                self.tk.Button(
                    row, text="Done", command=lambda i=gid: self._finish_goal(i),
                    bg="#2a2c3b", fg=GREEN, activebackground="#3a3d52", activeforeground=TEXT,
                    relief="flat", bd=0, padx=7, pady=1, font=("Segoe UI", 7), cursor="hand2",
                ).pack(side="right", padx=(6, 0))

    def _refresh_text(self) -> None:
        t_txt = _format_timer(self.timer_state)
        latest = self._latest()
        frames = ["◐", "◓", "◑", "◒"]
        self._spin_i = (self._spin_i + 1) % len(frames)
        is_busy = self.linking or (latest and latest.get("mark") == "pending")

        if not self.daemon_ok:
            self.dot.config(text="●", fg=AMBER)
            self.label.config(text="Dhriti offline")
        elif is_busy:
            self.dot.config(text=frames[self._spin_i], fg=LAVENDER)
        elif self.goals:
            self.dot.config(text="●", fg=GREEN)
        else:
            self.dot.config(text="●", fg=AMBER)

        if self.daemon_ok:
            if self.goals:
                g0 = str(self.goals[0].get("text") or "")
                extra = f" +{len(self.goals) - 1}" if len(self.goals) > 1 else ""
                shown = g0[:24] + ("…" if len(g0) > 24 else "")
                self.label.config(text=f"Focus: {shown}{extra}")
            else:
                self.label.config(text="No goal today")

        self.timer_lbl.config(text=t_txt)

        if latest and (time.time() - float(latest.get("at") or 0) < 1800):
            cname = str(latest.get("name") or latest.get("topic") or "")
            if len(cname) > 22:
                cname = cname[:21] + "…"
            sym, color, _desc = MARK_UI.get(str(latest.get("mark") or ""), ("", MUTED, ""))
            self.cur_lbl.config(text=f"│ {cname}" if cname else "")
            self.cur_mark.config(text=sym, fg=color)
        else:
            self.cur_lbl.config(text="")
            self.cur_mark.config(text="")

        if not self.expanded:
            return

        # Branch chain
        here = self.trail.get("here") or {}
        path = here.get("path") or []
        if path:
            chain = " → ".join(str(p.get("name") or "") for p in path[-4:])
            self.branch_lbl.config(text=chain)
            meta_parts = []
            if here.get("link"):
                meta_parts.append(str(here["link"]))
            if here.get("count", 0) > 1:
                meta_parts.append(f"{here['count']} entries")
            secs = int(here.get("secs") or 0)
            if secs >= 60:
                meta_parts.append(f"{round(secs / 60)} min")
            if is_busy:
                meta_parts.append("linking…")
            if here.get("guess"):
                meta_parts.append(str(here["guess"])[:100])
            self.branch_meta.config(text=" · ".join(meta_parts))
        elif latest:
            sym, _c, desc = MARK_UI.get(str(latest.get("mark") or ""), ("", MUTED, ""))
            self.branch_lbl.config(text=str(latest.get("name") or latest.get("topic") or "—"))
            self.branch_meta.config(text=desc or "")
        else:
            self.branch_lbl.config(text="No recent trail activity.")
            self.branch_meta.config(text="")

        if latest and latest.get("h") and self.goals and latest.get("mark") not in ("none", "pending", ""):
            self.fix_btn.config(
                text="Not about my goal" if latest.get("mark") == "on" else "It fits my goal"
            )
            self.fix_btn.pack(anchor="w", padx=10, pady=(2, 2))
        else:
            self.fix_btn.pack_forget()

        self._refresh_goals_ui()
        self.msg_lbl.config(text=self.status_msg if time.time() < self._status_until else "")

    def _tick_ui(self) -> None:
        if not self._alive:
            return
        self._refresh_text()
        self.root.after(450 if self.linking else 1000, self._tick_ui)

    def _keep_topmost(self) -> None:
        if not self._alive:
            return
        try:
            self.root.attributes("-topmost", True)
            self.root.lift()
        except Exception:
            pass
        self.root.after(1500, self._keep_topmost)

    def close(self) -> None:
        self._alive = False
        try:
            if PID_FILE.exists() and PID_FILE.read_text(encoding="utf-8").strip() == str(os.getpid()):
                PID_FILE.unlink()
        except OSError:
            pass
        self.root.destroy()

    def run(self) -> None:
        _write_pid()
        self.root.mainloop()


def main() -> int:
    if "--help" in sys.argv or "-h" in sys.argv:
        print("Usage: python -m dhriti.desktop_pill")
        return 0
    DesktopPill().run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
