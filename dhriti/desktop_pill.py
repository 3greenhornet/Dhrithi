"""OS-level always-on-top floating pill for Dhriti (Windows / cross-platform tkinter).

Styled to match Dhriti's signature aesthetic (obsidian night + warm ivory serif +
subtle lavender accent + hairline dividers) while combining OS-level reliability
with live trail, spinner, goal add/done, park thought, and one-click focus correction.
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

# Dhriti exact palette (matches extension/popup.css & dashboard/base.css)
BG = "#14151d"
BG_HEADER = "#0f1017"
BG_PANEL = "#14151d"
BG_INPUT = "#1e202c"
BG_BTN = "#222433"
BG_BTN_HOVER = "#2e3145"
BORDER = "#4a4663"
HAIRLINE = "#282a3b"
INK = "#f3efe7"       # warm ivory
SOFT = "#d3cedb"      # soft lavender-grey
MUTED = "#9d98b0"     # muted caption
LAVENDER = "#c5b8f8"  # signature accent
GREEN = "#8fd8b6"     # sage on-goal
AMBER = "#ecbd80"     # warm amber unclear/offline
CORAL = "#f3a79d"     # muted coral off-goal

SERIF = "Georgia"     # matches Lora fallback cleanly on every Windows install
SANS = "Segoe UI"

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
    return f"Break · {mm}:{ss:02d}" if phase == "break" else f"{mm}:{ss:02d}"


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
        self.in_private = False
        self.status_msg = ""
        self._status_until = 0.0
        self._last_goals_sig = ""
        self._spin_i = 0
        self._drag_dx = 0
        self._drag_dy = 0
        self._drag_moved = False
        self._alive = True

        # Outer card with 1px lavender-slate border + top accent line
        self.card = tk.Frame(self.root, bg=BG, bd=0, highlightthickness=0)
        self.card.pack(fill="both", expand=True, padx=1, pady=1)

        tk.Frame(self.card, bg=LAVENDER, height=2).pack(fill="x")

        # Compact header bar
        self.header = tk.Frame(self.card, bg=BG_HEADER, cursor="fleur")
        self.header.pack(fill="x", padx=0, pady=0)

        h_in = tk.Frame(self.header, bg=BG_HEADER)
        h_in.pack(fill="x", padx=12, pady=9)

        self.dot = tk.Label(h_in, text="●", fg=AMBER, bg=BG_HEADER, font=(SANS, 9))
        self.dot.pack(side="left", padx=(0, 8))

        self.label = tk.Label(
            h_in, text="Focus…", fg=INK, bg=BG_HEADER,
            font=(SERIF, 11), anchor="w",
        )
        self.label.pack(side="left", padx=(0, 8))

        self.timer_lbl = tk.Label(
            h_in, text="", fg=LAVENDER, bg=BG_HEADER,
            font=("Consolas", 10, "bold"),
        )
        self.timer_lbl.pack(side="left", padx=(0, 8))

        self.cur_lbl = tk.Label(
            h_in, text="", fg=SOFT, bg=BG_HEADER,
            font=(SERIF, 9, "italic"), anchor="w",
        )
        self.cur_lbl.pack(side="left", padx=(0, 3))

        self.cur_mark = tk.Label(
            h_in, text="", fg=LAVENDER, bg=BG_HEADER,
            font=(SANS, 9, "bold"),
        )
        self.cur_mark.pack(side="left", padx=(0, 8))

        self.grip = tk.Label(h_in, text="⋮", fg=MUTED, bg=BG_HEADER, font=(SANS, 10))
        self.grip.pack(side="right")

        # Expandable panel
        self.panel = tk.Frame(self.card, bg=BG_PANEL)

        # Hairline under header
        tk.Frame(self.panel, bg=HAIRLINE, height=1).pack(fill="x")

        # Live Trail section
        trail_sec = tk.Frame(self.panel, bg=BG_PANEL)
        trail_sec.pack(fill="x", padx=14, pady=(12, 10))

        self.branch_hdr = tk.Label(
            trail_sec, text="WHERE YOUR THOUGHTS WENT", fg=MUTED, bg=BG_PANEL,
            font=(SANS, 7, "bold"), anchor="w",
        )
        self.branch_hdr.pack(fill="x", pady=(0, 4))

        self.branch_lbl = tk.Label(
            trail_sec, text="Waiting for activity…", fg=INK, bg=BG_PANEL,
            font=(SERIF, 10), justify="left", anchor="w", wraplength=340,
        )
        self.branch_lbl.pack(fill="x", pady=(0, 3))

        self.branch_meta = tk.Label(
            trail_sec, text="", fg=MUTED, bg=BG_PANEL,
            font=(SERIF, 8, "italic"), justify="left", anchor="w", wraplength=340,
        )
        self.branch_meta.pack(fill="x")

        self.fix_btn = tk.Button(
            trail_sec, text="", command=self._toggle_latest_mark,
            bg=BG_BTN, fg=SOFT, activebackground=BG_BTN_HOVER, activeforeground=INK,
            relief="flat", bd=0, padx=10, pady=4, font=(SANS, 8), cursor="hand2",
            highlightthickness=1, highlightbackground=HAIRLINE,
        )

        # Hairline
        tk.Frame(self.panel, bg=HAIRLINE, height=1).pack(fill="x", padx=14)

        # Goals section
        goals_sec = tk.Frame(self.panel, bg=BG_PANEL)
        goals_sec.pack(fill="x", padx=14, pady=(10, 8))

        tk.Label(
            goals_sec, text="GOALS TODAY", fg=MUTED, bg=BG_PANEL,
            font=(SANS, 7, "bold"), anchor="w",
        ).pack(fill="x", pady=(0, 4))

        self.goals_frame = tk.Frame(goals_sec, bg=BG_PANEL)
        self.goals_frame.pack(fill="x", pady=(0, 6))

        self.goal_entry = tk.Entry(
            goals_sec, bg=BG_INPUT, fg=INK, insertbackground=LAVENDER,
            relief="flat", bd=0, highlightthickness=1, highlightbackground=HAIRLINE,
            highlightcolor=LAVENDER, font=(SERIF, 9),
        )
        self.goal_entry.insert(0, "Add a goal, then Enter")
        self.goal_entry.config(fg=MUTED)
        self.goal_entry.pack(fill="x", pady=(0, 2), ipady=5)
        self.goal_entry.bind("<FocusIn>", lambda _e: self._clear_placeholder(self.goal_entry, "Add a goal, then Enter"))
        self.goal_entry.bind("<FocusOut>", lambda _e: self._restore_placeholder(self.goal_entry, "Add a goal, then Enter"))
        self.goal_entry.bind("<Return>", self._submit_goal)

        # Park section
        park_sec = tk.Frame(self.panel, bg=BG_PANEL)
        park_sec.pack(fill="x", padx=14, pady=(2, 8))

        tk.Label(
            park_sec, text="PARK A THOUGHT", fg=MUTED, bg=BG_PANEL,
            font=(SANS, 7, "bold"), anchor="w",
        ).pack(fill="x", pady=(0, 4))

        self.park_entry = tk.Entry(
            park_sec, bg=BG_INPUT, fg=INK, insertbackground=LAVENDER,
            relief="flat", bd=0, highlightthickness=1, highlightbackground=HAIRLINE,
            highlightcolor=LAVENDER, font=(SERIF, 9),
        )
        self.park_entry.insert(0, "Write it down for later, then Enter")
        self.park_entry.config(fg=MUTED)
        self.park_entry.pack(fill="x", ipady=5)
        self.park_entry.bind("<FocusIn>", lambda _e: self._clear_placeholder(self.park_entry, "Write it down for later, then Enter"))
        self.park_entry.bind("<FocusOut>", lambda _e: self._restore_placeholder(self.park_entry, "Write it down for later, then Enter"))
        self.park_entry.bind("<Return>", self._submit_park)

        self.msg_lbl = tk.Label(
            self.panel, text="", fg=GREEN, bg=BG_PANEL,
            font=(SERIF, 8, "italic"), anchor="w", wraplength=340,
        )
        self.msg_lbl.pack(fill="x", padx=14, pady=(0, 4))

        # Hairline above nav footer
        tk.Frame(self.panel, bg=HAIRLINE, height=1).pack(fill="x")

        # Footer quick links
        btn_row = tk.Frame(self.panel, bg=BG_HEADER)
        btn_row.pack(fill="x", padx=10, pady=(8, 4))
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
                bg=BG_HEADER, fg=LAVENDER, activebackground=BG_BTN, activeforeground=INK,
                relief="flat", bd=0, padx=8, pady=3, font=(SANS, 8), cursor="hand2",
            )
            b.pack(side="left", padx=2)

        foot = tk.Frame(self.panel, bg=BG_HEADER)
        foot.pack(fill="x", padx=14, pady=(0, 8))
        tk.Label(
            foot, text="Dhriti · always on top",
            fg=MUTED, bg=BG_HEADER, font=(SERIF, 8, "italic"),
        ).pack(side="left")
        tk.Button(
            foot, text="Close", command=self.close,
            bg=BG_HEADER, fg=MUTED, activebackground=BG_HEADER, activeforeground=INK,
            relief="flat", bd=0, font=(SANS, 8), cursor="hand2",
        ).pack(side="right")

        # Bind drag + click-to-expand on header widgets
        for w in (self.header, h_in, self.dot, self.label, self.timer_lbl, self.cur_lbl, self.cur_mark, self.grip):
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
            x = max(8, sw - 360)
            y = max(8, sh - 92)
        self.root.geometry(f"+{x}+{y}")

        self._poll_thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._poll_thread.start()

        self.root.after(400, self._tick_ui)
        self.root.after(1500, self._keep_topmost)

    def _clear_placeholder(self, entry, ph: str) -> None:
        if entry.get() == ph:
            entry.delete(0, "end")
            entry.config(fg=INK)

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
            self._flash(f"Parked — {r.get('open', '')} waiting.")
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
            self._flash("Updated — fits your goal." if want_on else "Updated — not on your goals.")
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
            dp = _post_json("/api/pill/desktop", {"action": "status"})
            if dp and dp.get("ok"):
                self.in_private = bool(dp.get("private"))
            tr = None if self.in_private else _post_json("/api/focus/trail")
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
                fg=MUTED, bg=BG_PANEL, font=(SERIF, 9, "italic"), anchor="w",
            ).pack(fill="x")
            return
        for g in self.goals[:6]:
            row = self.tk.Frame(self.goals_frame, bg=BG_PANEL)
            row.pack(fill="x", pady=2)
            self.tk.Label(
                row, text=str(g.get("text") or ""), fg=INK, bg=BG_PANEL,
                font=(SERIF, 10), anchor="w", wraplength=255, justify="left",
            ).pack(side="left", fill="x", expand=True)
            gid = str(g.get("id") or "")
            if gid:
                self.tk.Button(
                    row, text="Done", command=lambda i=gid: self._finish_goal(i),
                    bg=BG_BTN, fg=GREEN, activebackground=BG_BTN_HOVER, activeforeground=INK,
                    relief="flat", bd=0, padx=10, pady=2, font=(SANS, 8), cursor="hand2",
                    highlightthickness=1, highlightbackground=HAIRLINE,
                ).pack(side="right", padx=(8, 0))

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
                extra = f"  +{len(self.goals) - 1}" if len(self.goals) > 1 else ""
                shown = g0[:24] + ("…" if len(g0) > 24 else "")
                self.label.config(text=f"Focus: {shown}{extra}")
            else:
                self.label.config(text="No goal today")

        self.timer_lbl.config(text=t_txt)

        if self.in_private:
            self.cur_lbl.config(text="│  Private window")
            self.cur_mark.config(text="◉", fg=LAVENDER)
        elif latest and (time.time() - float(latest.get("at") or 0) < 1800):
            cname = str(latest.get("name") or latest.get("topic") or "")
            if len(cname) > 20:
                cname = cname[:19] + "…"
            sym, color, _desc = MARK_UI.get(str(latest.get("mark") or ""), ("", MUTED, ""))
            self.cur_lbl.config(text=f"│  {cname}" if cname else "")
            self.cur_mark.config(text=sym, fg=color)
        else:
            self.cur_lbl.config(text="")
            self.cur_mark.config(text="")

        if not self.expanded:
            return

        if self.in_private:
            self.branch_lbl.config(text="Private window active")
            self.branch_meta.config(text="Private topics stay off the desktop pill. Chat guard still runs inside the tab.")
            self.fix_btn.pack_forget()
            self._refresh_goals_ui()
            self.msg_lbl.config(text=self.status_msg if time.time() < self._status_until else "")
            return

        here = self.trail.get("here") or {}
        path = here.get("path") or []
        if path:
            chain = "  →  ".join(str(p.get("name") or "") for p in path[-4:])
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
            _sym, _c, desc = MARK_UI.get(str(latest.get("mark") or ""), ("", MUTED, ""))
            self.branch_lbl.config(text=str(latest.get("name") or latest.get("topic") or "—"))
            self.branch_meta.config(text=desc or "")
        else:
            self.branch_lbl.config(text="No recent trail activity.")
            self.branch_meta.config(text="")

        if latest and latest.get("h") and self.goals and latest.get("mark") not in ("none", "pending", ""):
            self.fix_btn.config(
                text="Not about my goal" if latest.get("mark") == "on" else "It fits my goal"
            )
            self.fix_btn.pack(anchor="w", pady=(8, 0))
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
