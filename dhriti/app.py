"""Dhriti Desktop Application Launcher.

Launches the Dhriti Dashboard in a dedicated, native-framed desktop application
window using the system's local Chromium engine (Chrome/Edge in --app mode).
No Electron overhead, zero extra memory, native taskbar integration.
"""

import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path


BROWSERS = {
    "brave": [
        os.path.expandvars(r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\Application\brave.exe"),
        r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
        r"C:\Program Files (x86)\BraveSoftware\Brave-Browser\Application\brave.exe",
        "brave",
    ],
    "chrome": [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        "chrome",
    ],
    "edge": [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        "msedge",
    ],
}
# Brave first: it is where the Dhriti extension is installed.
DEFAULT_ORDER = ("brave", "chrome", "edge")


def find_browser_app_binary(preferred: str = "") -> str:
    """Path of a Chromium browser for app mode. `preferred` (or the
    DHRITI_APP_BROWSER variable) picks brave|chrome|edge."""
    want = (preferred or os.environ.get("DHRITI_APP_BROWSER", "")).strip().lower()
    order = ([want] if want in BROWSERS else []) + [b for b in DEFAULT_ORDER if b != want]
    for name in order:
        for c in BROWSERS[name]:
            path = shutil.which(c) if not os.path.isabs(c) else c
            if path and Path(path).is_file():
                return str(path)
    return ""


def ensure_daemon_running(home: Path) -> None:
    """Checks if the local bridge is responding on port 7311; starts it if offline."""
    url = "http://127.0.0.1:7311/healthz"
    try:
        with urllib.request.urlopen(url, timeout=1.0) as resp:
            if resp.status == 200:
                return
    except Exception:
        pass

    # Start the daemon as a detached background process
    print("Starting Dhriti daemon in background...")
    creation_flags = 0
    if sys.platform == "win32":
        creation_flags = subprocess.CREATE_NO_WINDOW | getattr(subprocess, "DETACHED_PROCESS", 0)

    repo_root = Path(__file__).parent.parent
    subprocess.Popen(
        [sys.executable, "-m", "dhriti.cli", "daemon"],
        cwd=str(repo_root),
        creationflags=creation_flags,
        close_fds=True
    )

    # Wait up to 5 seconds for healthz
    for _ in range(25):
        time.sleep(0.2)
        try:
            with urllib.request.urlopen(url, timeout=0.5) as resp:
                if resp.status == 200:
                    print("Dhriti daemon active.")
                    return
        except Exception:
            pass


def ensure_sidecar_running(home: Path, port: int = 8765) -> None:
    """Starts the classifier sidecar if not already running."""
    url = f"http://127.0.0.1:{port}/health"
    try:
        from .bridge import ensure_token
        tok = ensure_token(home)
        req = urllib.request.Request(url, headers={"X-Dhriti-Token": tok})
        with urllib.request.urlopen(req, timeout=1.0) as resp:
            if resp.status == 200:
                return
    except Exception:
        pass

    creation_flags = 0
    if sys.platform == "win32":
        creation_flags = subprocess.CREATE_NO_WINDOW | getattr(subprocess, "DETACHED_PROCESS", 0)

    repo_root = Path(__file__).parent.parent
    subprocess.Popen(
        [sys.executable, "-m", "dhriti.cli", "sidecar", "--port", str(port)],
        cwd=str(repo_root),
        creationflags=creation_flags,
        close_fds=True
    )
    time.sleep(0.5)


def launch_desktop_app(port: int = 7311, width: int = 1280, height: int = 860,
                       browser: str = "", isolated: bool = False) -> None:
    """Open the dashboard as an app window.

    Default: in your normal browser profile, with every extension you
    have (Dhriti's own, and any blocker such as Cold Turkey that closes
    the browser when its extension is missing or disabled).

    isolated=True uses a separate profile with only Dhriti's extension.
    That disables every other extension in that window, which blockers
    with tamper protection treat as tampering, so it is opt-in.
    """
    repo_root = Path(__file__).parent.parent
    home = Path(os.environ.get("DHRITI_HOME", Path.home() / ".dhriti"))
    ensure_daemon_running(home)
    ensure_sidecar_running(home)

    # Local bridge serves /dashboard directly on 127.0.0.1 without leaking token into URL
    target_url = f"http://127.0.0.1:{port}/dashboard"

    browser_bin = find_browser_app_binary(browser)
    if not browser_bin:
        import webbrowser
        print(f"Opening dashboard in default browser: {target_url}")
        webbrowser.open(target_url)
        return

    args = [browser_bin, f"--app={target_url}", f"--window-size={width},{height}"]
    if isolated:
        print("Isolated profile: other extensions are off in this window. Blockers with "
              "tamper protection (Cold Turkey, Freedom, etc.) may close the browser.")
        user_data_dir = home / "app_profile"
        user_data_dir.mkdir(parents=True, exist_ok=True)
        ext_dir = repo_root / "extension"
        args += [f"--user-data-dir={user_data_dir}", f"--load-extension={ext_dir}",
                 "--no-first-run", "--no-default-browser-check"]
    print(f"Launching Dhriti App Window ({Path(browser_bin).stem}"
          f"{', isolated profile' if isolated else ', your normal profile'})...")
    subprocess.Popen(args)


if __name__ == "__main__":
    launch_desktop_app()

