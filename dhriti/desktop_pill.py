"""OS-level always-on-top floating pill for Dhriti (Windows / cross-platform tkinter).

Unlike a browser content script, this tiny frameless topmost window sits above
every browser tab (including chrome://, brave://, 127.0.0.1/vidura, Gemini,
YouTube, YT Music) AND above desktop apps like Antigravity IDE, VS Code, and Terminal.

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
BORDER = "#56526f"
TEXT = "#f3f1f8"
MUTED = "#a8a5b8"
LAVENDER = "#c5b8f8"
GREEN = "#8fd8b6"
AMBER = "#ecbd80"


def _post_json(path: str, payload: dict | None = None, timeout: float = 3.0) -> Optional[dict]:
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


def _format_timer(timer: Optional[dict]) -> tuple[str, str]:
    if not timer or not timer.get("end"):
        return "", ""
    left = int((timer["end"] / 1000.0) - time.time())
    if left <= 0:
        return "", ""
    mm, ss = divmod(left, 60)
    phase = str(timer.get("phase") or "work")
    return (f"Break {mm}:{ss:02d}" if phase == "break" else f"{mm}:{ss:02d}"), phase


class DesktopPill:
    def __init__(self) -> None:
        import tkinter as tk

        self.tk = tk
        self.root = tk.Tk()
        self.root.title("Dhriti Pill")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        try:
            self.root.attributes("-alpha", 0.96)
        except Exception:
            pass
        self.root.configure(bg=BORDER)

        self.expanded = False
        self.goals: list[str] = []
        self.daemon_ok = False
        self.timer_state: Optional[dict] = None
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
            self.header,
            text="Focus…",
            fg=TEXT,
            bg=BG,
            font=("Segoe UI", 10, "bold"),
            anchor="w",
        )
        self.label.pack(side="left", padx=(0, 8))

        self.timer_lbl = tk.Label(
            self.header,
            text="",
            fg=LAVENDER,
            bg=BG,
            font=("Consolas", 10, "bold"),
        )
        self.timer_lbl.pack(side="left", padx=(0, 6))

        self.grip = tk.Label(self.header, text="⋮", fg=MUTED, bg=BG, font=("Segoe UI", 10))
        self.grip.pack(side="right")

        # Expandable panel (hidden by default)
        self.panel = tk.Frame(self.card, bg=BG_PANEL)

        self.goals_box = tk.Label(
            self.panel,
            text="",
            fg=TEXT,
            bg=BG_PANEL,
            font=("Segoe UI", 9),
            justify="left",
            anchor="w",
            wraplength=280,
        )
        self.goals_box.pack(fill="x", padx=10, pady=(8, 6))

        btn_row = tk.Frame(self.panel, bg=BG_PANEL)
        btn_row.pack(fill="x", padx=8, pady=(2, 8))
        for text, route in (
            ("Today", "/day"),
            ("Goals", "/goals"),
            ("Trail", "/trail"),
            ("Vidura", "/vidura"),
            ("Butler", "/butler"),
        ):
            b = tk.Button(
                btn_row,
                text=text,
                command=lambda r=route: webbrowser.open(BASE_URL + r),
                bg="#2a2c3b",
                fg=LAVENDER,
                activebackground="#3a3d52",
                activeforeground=TEXT,
                relief="flat",
                bd=0,
                padx=7,
                pady=3,
                font=("Segoe UI", 8),
                cursor="hand2",
            )
            b.pack(side="left", padx=2)

        close_row = tk.Frame(self.panel, bg=BG_PANEL)
        close_row.pack(fill="x", padx=10, pady=(0, 6))
        status_hint = tk.Label(
            close_row,
            text="Always on top · drag to move",
            fg=MUTED,
            bg=BG_PANEL,
            font=("Segoe UI", 7),
        )
        status_hint.pack(side="left")
        quit_btn = tk.Button(
            close_row,
            text="Close",
            command=self.close,
            bg=BG_PANEL,
            fg=MUTED,
            activebackground=BG_PANEL,
            activeforeground=TEXT,
            relief="flat",
            bd=0,
            font=("Segoe UI", 7),
            cursor="hand2",
        )
        quit_btn.pack(side="right")

        # Bind drag + click-to-expand on the header widgets
        for w in (self.header, self.dot, self.label, self.timer_lbl, self.grip):
            w.bind("<ButtonPress-1>", self._on_press)
            w.bind("<B1-Motion>", self._on_drag)
            w.bind("<ButtonRelease-1>", self._on_release)

        # Position on screen (bottom-right by default, or last saved position)
        self.root.update_idletasks()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        saved = _load_pos()
        if saved:
            x = max(8, min(saved["x"], sw - 160))
            y = max(8, min(saved["y"], sh - 80))
        else:
            x = max(8, sw - 260)
            y = max(8, sh - 92)
        self.root.geometry(f"+{x}+{y}")

        # Background polling thread so UI never blocks
        self._poll_thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._poll_thread.start()

        # Re-assert topmost periodically (some fullscreen/IDE windows try to steal Z-order)
        self.root.after(1000, self._tick_ui)
        self.root.after(5000, self._keep_topmost)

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
        else:
            self.panel.pack_forget()
        self._refresh_text()

    def _poll_loop(self) -> None:
        while self._alive:
            fg = _post_json("/api/focus/get")
            tm = _post_json("/api/timer/state")
            if fg and fg.get("ok"):
                self.daemon_ok = True
                goals = [str(g.get("text") or "").strip() for g in (fg.get("goals") or []) if g.get("text")]
                for a in (fg.get("anchors") or []):
                    s = str(a or "").strip()
                    if s and s not in goals:
                        goals.append(s)
                self.goals = goals
            else:
                self.daemon_ok = False
            if tm and tm.get("ok"):
                self.timer_state = tm.get("timer")
            time.sleep(5.0)

    def _refresh_text(self) -> None:
        t_txt, _phase = _format_timer(self.timer_state)
        if not self.daemon_ok:
            self.dot.config(fg=AMBER)
            self.label.config(text="Dhriti offline")
        elif self.goals:
            self.dot.config(fg=GREEN)
            extra = f" +{len(self.goals) - 1}" if len(self.goals) > 1 else ""
            shown = self.goals[0][:28] + ("…" if len(self.goals[0]) > 28 else "")
            self.label.config(text=f"Focus: {shown}{extra}")
        else:
            self.dot.config(fg=AMBER)
            self.label.config(text="No goal today")
        self.timer_lbl.config(text=t_txt)
        if self.expanded:
            if self.goals:
                lines = ["Goals today:"] + [f"• {g}" for g in self.goals[:6]]
            else:
                lines = ["No active goal today." if self.daemon_ok else "Cannot reach Dhriti daemon on 127.0.0.1:7311."]
            self.goals_box.config(text="\n".join(lines))

    def _tick_ui(self) -> None:
        if not self._alive:
            return
        self._refresh_text()
        self.root.after(1000, self._tick_ui)

    def _keep_topmost(self) -> None:
        if not self._alive:
            return
        try:
            self.root.attributes("-topmost", True)
            self.root.lift()
        except Exception:
            pass
        self.root.after(5000, self._keep_topmost)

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
