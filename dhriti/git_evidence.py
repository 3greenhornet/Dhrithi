"""Commits as evidence (`dhriti/git_evidence.py`).

The first native adapter: the day's own commits, read from local repositories
the operator names. Git records two things no window title can show — that a
piece of work reached a finished state, and, in a `Co-Authored-By` line, the
commit's own words that an AI was at hand. What this never does is guess who
typed what: a co-author line is actor evidence because the commit itself says
so, nothing more, and "the AI wrote it" is a sentence nobody here may say.

Off unless turned on: without the file below, no repository is read and nothing
changes anywhere. The operator names repositories in `<home>/git_repos.txt`,
one path per line, `#` starts a comment. Author names and addresses are never
kept — the subject, the co-authors the commit names, and how large the change
was, that is all.

Everything stays local: the rows feed the day's story evidence, which goes to
a provider only under the operator's own switch (`online_analysis`), exactly
like every other recorded thing.
"""
from __future__ import annotations

import datetime as _dt
import re
import subprocess
from pathlib import Path
from typing import List

_MAX_REPOS = 8
_MAX_COMMITS = 10
_SEP = "\x1f"          # between the fields of one commit
_REC = "\x1e"          # between commits
_CO_AUTHOR = re.compile(r"^\s*Co-Authored-By:\s*([^<\n]+?)\s*(?:<[^>]*>)?\s*$", re.I)
_FILES = re.compile(r"(\d+) files? changed")
_INS = re.compile(r"(\d+) insertions?\(\+\)")
_DELS = re.compile(r"(\d+) deletions?\(-\)")


def repos_file(home: Path) -> Path:
    """Where the operator names the repositories. Absent file: no git evidence."""
    return Path(home) / "git_repos.txt"


def named_repos(home: Path) -> List[Path]:
    """The repositories the operator named, in their order, existing ones only."""
    f = repos_file(home)
    if not f.exists():
        return []
    out: List[Path] = []
    for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        p = Path(line).expanduser()
        if p.is_dir() and p not in out:
            out.append(p)
        if len(out) >= _MAX_REPOS:
            break
    return out


def _co_authors(body: str) -> List[str]:
    """The names a commit's own body names as co-authors. No addresses are kept."""
    out: List[str] = []
    for line in body.splitlines():
        m = _CO_AUTHOR.match(line)
        if m:
            name = " ".join(str(m.group(1)).split())[:40]
            if name and name not in out:
                out.append(name)
    return out[:3]


def _shortstat(blob: str) -> str:
    """How large the change was, in git's own words, compact. Empty when git said nothing."""
    m = _FILES.search(blob)
    if not m:
        return ""
    files = m.group(1)
    ins_m, dels_m = _INS.search(blob), _DELS.search(blob)
    ins = ins_m.group(1) if ins_m else "0"
    dels = dels_m.group(1) if dels_m else "0"
    s = f"{files} file" + ("s" if files != "1" else "")
    if ins != "0" or dels != "0":
        s += f" (+{ins} \u2212{dels})"
    return s


def day_commits(home: Path, day: str) -> List[dict]:
    """The day's commits from the named repositories, oldest first, at most ten.

    Never raises: a repository that cannot be read is skipped, the way a missing
    span is. Each row: repo name, time, subject, the co-authors the commit names,
    and the size of the change.
    """
    repos = named_repos(home)
    if not repos:
        return []
    try:
        d0 = _dt.datetime.strptime(day, "%Y-%m-%d")
    except ValueError:
        return []
    since = d0.strftime("%Y-%m-%dT00:00:00")
    until = (d0 + _dt.timedelta(days=1)).strftime("%Y-%m-%dT00:00:00")
    out: List[dict] = []
    for repo in repos:
        try:
            got = subprocess.run(  # read-only: log only, nothing is touched
                ["git", "-C", str(repo), "log", f"--since={since}", f"--until={until}",
                 "--no-merges", "--shortstat", f"-n{_MAX_COMMITS}",
                 f"--pretty=format:{_REC}%H{_SEP}%aI{_SEP}%s{_SEP}%b{_SEP}"],
                capture_output=True, text=True, timeout=10, check=True,
            ).stdout
        except Exception:
            continue
        for rec in got.split(_REC):
            parts = rec.split(_SEP, 4)
            if len(parts) != 5:
                continue
            _h, when, subject, body, tail = (p.strip("\n") for p in parts)
            # git prints the shortstat after the format's last field, so the size
            # of the change lands in the tail, never in the body
            stat_blob = body + "\n" + tail
            subject = " ".join(subject.split())[:120]
            if not subject:
                continue
            try:
                t = _dt.datetime.fromisoformat(when)
            except ValueError:
                continue
            out.append({
                "repo": repo.name[:40],
                "time": t.strftime("%H:%M"),
                "subject": subject,
                "with": _co_authors(body),
                "change": _shortstat(stat_blob),
            })
    out.sort(key=lambda c: c["time"])
    return out[:_MAX_COMMITS]
