"""Which code is running, and is there newer code on disk?

The version is the last commit, read straight from .git: half-finished edits
in the folder never count as an update. Without git nothing is ever "stale".
"""
from __future__ import annotations

import hashlib
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def on_disk(repo: Path = REPO) -> str:
    try:
        git = repo / ".git"
        if git.is_file():                                   # a worktree
            git = Path(git.read_text(encoding="utf-8").split(":", 1)[1].strip())
        head = (git / "HEAD").read_text(encoding="utf-8").strip()
        if not head.startswith("ref: "):
            return head[:40]
        ref, common = head[5:], git
        if (git / "commondir").exists():
            common = (git / (git / "commondir").read_text(encoding="utf-8").strip()).resolve()
        if (common / ref).exists():
            return (common / ref).read_text(encoding="utf-8").strip()[:40]
        for line in (common / "packed-refs").read_text(encoding="utf-8").splitlines():
            if line.endswith(" " + ref):
                return line.split(" ")[0]
    except (OSError, IndexError, ValueError):
        pass
    return ""


def extension_files(repo: Path = REPO) -> str:
    h = hashlib.sha256()
    for f in sorted((repo / "extension").glob("*")):
        if f.is_file() and f.suffix in (".js", ".html", ".css", ".json"):
            h.update(f.name.encode() + f.read_bytes())
    return h.hexdigest()[:16]


# Fixed when the program starts. The extension compares EXTENSION, so it reloads only
# after the program was restarted: the two halves are always from the same update.
RUNNING, EXTENSION = on_disk(), extension_files()


def state(busy: bool = False) -> dict:
    now = on_disk()
    return {"running": RUNNING[:10], "disk": now[:10], "stale": bool(RUNNING and now and now != RUNNING), "busy": busy}
