"""Native messaging host: lets the Dhriti extension start and repair Dhriti.

Brave/Chrome start this program when the extension calls
chrome.runtime.sendNativeMessage("com.dhriti.host", {...}); only the
extension IDs in the host manifest may do so. Protocol: 4-byte
little-endian length + UTF-8 JSON, one request, one reply.

Commands:
  status -> what is running, without starting anything
  start  -> start the daemon and the sidecar if they are not running,
            wait until they answer, return the bridge token
Install/refresh the registration with:  python -m dhriti.native_host --install
"""
from __future__ import annotations

import json
import os
import struct
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HOST_NAME = "com.dhriti.host"
REPO = Path(__file__).resolve().parent.parent
HOME = Path(os.environ.get("DHRITI_HOME", Path.home() / ".dhriti"))
REG_KEYS = [r"Software\BraveSoftware\Brave-Browser\NativeMessagingHosts",
            r"Software\Google\Chrome\NativeMessagingHosts",
            r"Software\Microsoft\Edge\NativeMessagingHosts"]


def _up(url: str, token: str = "") -> bool:
    try:
        req = urllib.request.Request(url, headers={"X-Dhriti-Token": token} if token else {})
        with urllib.request.urlopen(req, timeout=1.5) as r:
            return r.status == 200
    except Exception:
        return False


def _token() -> str:
    from .bridge import ensure_token
    return ensure_token(HOME)


def _spawn(args):
    flags = 0
    if sys.platform == "win32":
        # leave the browser's job object, so the process outlives this host
        flags = 0x08000000 | 0x00000008 | 0x01000000   # NO_WINDOW | DETACHED | BREAKAWAY_FROM_JOB
    py = sys.executable.replace("pythonw.exe", "python.exe")
    kw = dict(cwd=str(REPO), creationflags=flags, close_fds=True,
              stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        subprocess.Popen([py, "-m", "dhriti.cli"] + args, **kw)
    except OSError:
        kw["creationflags"] = flags & ~0x01000000
        subprocess.Popen([py, "-m", "dhriti.cli"] + args, **kw)


def status() -> dict:
    tok = _token()
    return {"ok": True, "daemon": _up("http://127.0.0.1:7311/healthz"),
            "sidecar": _up("http://127.0.0.1:8765/health", tok), "repo": str(REPO)}


def start() -> dict:
    tok = _token()
    started = []
    if not _up("http://127.0.0.1:7311/healthz"):
        _spawn(["daemon"]); started.append("daemon")
    if not _up("http://127.0.0.1:8765/health", tok):
        _spawn(["sidecar", "--port", "8765"]); started.append("sidecar")
    for _ in range(60):          # up to ~15 s (the model loads lazily, so the sidecar answers fast)
        st = status()
        if st["daemon"] and st["sidecar"]:
            break
        time.sleep(0.25)
    return {**status(), "started": started, "token": tok}


def handle(msg: dict) -> dict:
    cmd = (msg or {}).get("cmd")
    if cmd == "status":
        return status()
    if cmd == "start":
        return start()
    return {"ok": False, "error": f"unknown command {cmd!r}"}


def _read():
    raw = sys.stdin.buffer.read(4)
    if len(raw) < 4:
        return None
    n = struct.unpack("<I", raw)[0]
    return json.loads(sys.stdin.buffer.read(n).decode("utf-8"))


def _write(obj):
    data = json.dumps(obj).encode("utf-8")
    sys.stdout.buffer.write(struct.pack("<I", len(data)) + data)
    sys.stdout.buffer.flush()


def install(extension_ids) -> dict:
    """Write the launcher + host manifest and register it for Brave, Chrome, Edge (current user)."""
    d = HOME / "native"
    d.mkdir(parents=True, exist_ok=True)
    py = sys.executable.replace("pythonw.exe", "python.exe")
    bat = d / "dhriti_host.bat"
    bat.write_text(f'@echo off\r\ncd /d "{REPO}"\r\n"{py}" -u -m dhriti.native_host %*\r\n', encoding="ascii")
    man = d / f"{HOST_NAME}.json"
    man.write_text(json.dumps({"name": HOST_NAME, "description": "Dhriti launcher", "path": str(bat),
                               "type": "stdio",
                               "allowed_origins": [f"chrome-extension://{i}/" for i in extension_ids]}, indent=2),
                   encoding="utf-8")
    done = []
    if sys.platform == "win32":
        import winreg
        for k in REG_KEYS:
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, k + "\\" + HOST_NAME) as h:
                winreg.SetValueEx(h, "", 0, winreg.REG_SZ, str(man))
            done.append("HKCU\\" + k)
    return {"manifest": str(man), "registered": done}


def find_extension_ids() -> list:
    """IDs of unpacked extensions loaded from this repo, in every Brave/Chrome/Edge profile."""
    ids = set()
    roots = [os.path.expandvars(r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\User Data"),
             os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\User Data"),
             os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\Edge\User Data")]
    target = str(REPO / "extension").lower()
    for root in roots:
        for prof in Path(root).glob("*"):
            for name in ("Secure Preferences", "Preferences"):
                try:
                    data = json.loads((prof / name).read_text(encoding="utf-8"))
                except Exception:
                    continue
                for eid, v in (data.get("extensions", {}).get("settings", {}) or {}).items():
                    if str(v.get("path", "")).lower().rstrip("\\") == target:
                        ids.add(eid)
    return sorted(ids)


if __name__ == "__main__":
    if "--install" in sys.argv:
        ids = [a for a in sys.argv[1:] if not a.startswith("-")] or find_extension_ids()
        print(json.dumps({"extension_ids": ids, **install(ids)}, indent=2))
    else:
        try:
            msg = _read()
            _write(handle(msg) if msg is not None else {"ok": False, "error": "no message"})
        except Exception as e:  # never leave the browser waiting
            _write({"ok": False, "error": f"{type(e).__name__}: {e}"})
