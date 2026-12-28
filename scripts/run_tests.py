#!/usr/bin/env python3
"""All tests, whichever of the two runners they are written for.

    python scripts/run_tests.py             both, several files at a time
    python scripts/run_tests.py unittest    only the first kind
    python scripts/run_tests.py pytest      only the second (needs: pip install pytest pillow)

`unittest discover` runs NOTHING of a file written for pytest and calls that OK; that hid a failing test for weeks.
On GitHub the names of failing tests are also written as annotations, which can be read without signing in.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AT_ONCE = max(4, (os.cpu_count() or 4) - 2)


def files() -> dict:
    out = {"unittest": [], "pytest": []}
    for f in sorted((ROOT / "tests").glob("test_*.py")):
        t = f.read_text(encoding="utf-8")
        if "def test_" in t:                # test_plumbing.py only helps the others
            out["pytest" if re.search(r"^import pytest|^def test_", t, re.M) else "unittest"].append(f.name)
    return out


def one(kind: str, name: str) -> tuple:
    cmd = [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", name] if kind == "unittest" else \
          [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"tests/{name}"]
    a = time.time()
    # an empty home of its own: a test that forgets to name one must not write into the Dhriti of whoever runs it (2026-12-25)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
        p = subprocess.run(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                           env={**os.environ, "PYTHONUTF8": "1", "HOME": home, "USERPROFILE": home, "DHRITI_HOME": os.path.join(home, ".dhriti")})
    n = re.search(r"Ran (\d+) test" if kind == "unittest" else r"(\d+) passed", p.stdout)
    ran = int(n[1]) if n else 0
    return name, p.returncode == 0 and ran > 0, ran, time.time() - a, p.stdout


def record_the_run(total: int, green: bool) -> None:
    """A finished test run is evidence too (agent_evidence): how many tests, and
    whether the run was green. Recorded only when the operator installed the
    agents' hooks — the event file is the switch, and a machine without it is
    never turned on by a test run. Best effort: a recording that cannot be
    written never fails the tests it just measured."""
    try:
        sys.path.insert(0, str(ROOT))
        from dhriti.agent_evidence import events_file, record_test_run
        home = Path(os.environ.get("DHRITI_HOME", Path.home() / ".dhriti"))
        if events_file(home).exists():
            record_test_run(home, total, green, ROOT.name)
    except Exception:
        pass


def main() -> int:
    want, bad, total = sys.argv[1:] or ["unittest", "pytest"], [], 0
    for kind in want:
        with ThreadPoolExecutor(AT_ONCE) as pool:
            for name, ok, ran, secs, said in pool.map(lambda f: one(kind, f), files()[kind]):
                total += ran
                print(f"{'ok  ' if ok else 'FAIL'} {name:44} {ran:4} tests {secs:6.1f} s", flush=True)
                if not ok:
                    bad.append(name)
                    print(said[-6000:], flush=True)
                    if os.environ.get("GITHUB_ACTIONS"):
                        which = re.findall(r"^(?:FAIL|ERROR|FAILED):? .*|^\w*(?:Error|Exception)\b.*", said, re.M)[:14]
                        print(f"::error title={name}::" + "%0A".join(x[:900].replace("%", "%25") for x in which or [said[-600:].replace(chr(10), "%0A")]), flush=True)
    print(f"{total} tests, {len(bad)} files with failures" + (": " + ", ".join(bad) if bad else ""))
    record_the_run(total, not bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
