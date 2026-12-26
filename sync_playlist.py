"""Dhriti Vidura YouTube Playlist / Watch Later Synchronizer.

Extracts your YouTube Watch Later, Liked Videos, and your OWN named
playlists (Music, Entertainment, …) using yt-dlp, saves the raw JSON
dumps, and automatically ingests every video into the Vidura local
corpus (`vidura.sqlite3`).

One video, many collections: being in Watch Later, Liked and a named
playlist are three facts about the same video, and Vidura keeps all of
them — the video appears once, with every membership.

Usage:
  python sync_playlist.py                      # Watch Later + Liked (+ your playlists when the channel is known)
  python sync_playlist.py --browser chrome
  python sync_playlist.py --channel @myhandle  # remember your channel once: playlists sync from then on
  python sync_playlist.py --playlist "https://www.youtube.com/playlist?list=PLxxxx" --name Music
  python sync_playlist.py --no-playlists      # only Watch Later + Liked
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

# Fix Windows console encoding for terminal outputs
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

STATE_FILE = Path("sync_state.json")


def _load_state() -> dict:
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save_state(d: dict) -> None:
    try:
        STATE_FILE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        pass


def get_ytdlp_cmd(browser: str = "brave", playlist_url: str = "https://www.youtube.com/playlist?list=WL", no_cookies: bool = False) -> list[str]:
    """Build the yt-dlp command line arguments."""
    base = [sys.executable, "-m", "yt_dlp"]

    if no_cookies:
        print("[+] Running without cookies (public playlist mode)...")
        cookie_args = []
    else:
        # Check for local Netscape cookies file first (zero lock contention)
        candidate_cookies = [
            Path("www.youtube.com_cookies.txt"),
            Path("cookies.txt"),
            Path("youtube.com_cookies.txt")
        ]
        found_cookie_file = None
        for cand in candidate_cookies:
            if cand.exists():
                found_cookie_file = cand
                break
        if not found_cookie_file:
            for cand in Path(".").glob("*cookie*.txt"):
                found_cookie_file = cand
                break

        if found_cookie_file:
            print(f"[+] Found cookie file '{found_cookie_file.name}'. Using it directly (zero browser lock contention)...")
            cookie_args = ["--cookies", str(found_cookie_file.resolve())]
        else:
            print(f"[+] Attempting to extract session cookies from {browser.capitalize()} browser...")
            cookie_args = ["--cookies-from-browser", browser]

    return base + cookie_args + [
        "--flat-playlist",
        "-J",
        "--no-warnings",
        playlist_url
    ]


def run_ytdlp_json(url: str, browser: str, no_cookies: bool) -> dict | None:
    """Run yt-dlp on one URL and parse its JSON; None on failure."""
    cmd = get_ytdlp_cmd(browser=browser, playlist_url=url, no_cookies=no_cookies)
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        err = (result.stderr or "").strip()
        print(f"\n[-] yt-dlp could not read {url}:")
        print(err[:800])
        if "Could not copy Chrome cookie database" in err or "used by another process" in err or "WinError 32" in err:
            print("\n[!] The browser cookie database is locked. Close the browser, or export"
                  " 'cookies.txt' (Get cookies.txt LOCALLY) into this folder and run again.")
        return None
    try:
        return json.loads(result.stdout)
    except ValueError:
        print(f"[-] yt-dlp returned no readable JSON for {url}")
        return None


def guess_channel(data: dict) -> str | None:
    """The account's own channel id from a Watch Later / Liked dump, when
    yt-dlp exposes it (UC… ids only — a flat dump may name uploaders of
    videos, which are not the account)."""
    for key in ("channel_id", "uploader_id"):
        v = data.get(key) or ""
        if isinstance(v, str) and v.startswith("UC") and len(v) >= 20:
            return v
    return None


def discover_own_playlists(browser: str, no_cookies: bool, channel: str | None) -> list[tuple[str, str, str]]:
    """The account's own playlists from its channel's playlists tab.

    Returns [(playlist_url, playlist_title, playlist_id), ...]. yt-dlp
    cannot list the 'feed' pages of an account, but a channel's
    /playlists tab works with cookies — your playlists, each by name."""
    state = _load_state()
    if channel:
        if channel.startswith("http"):
            base = channel.rstrip("/")
        else:
            handle = channel if channel.startswith("@") else ("@" + channel)
            base = f"https://www.youtube.com/{handle}"
    elif state.get("channel_id"):
        base = f"https://www.youtube.com/channel/{state['channel_id']}"
    else:
        return []
    url = base + "/playlists"
    print(f"\n[*] Looking for your playlists at {url} ...")
    data = run_ytdlp_json(url, browser, no_cookies)
    if not data:
        print("[!] Could not read the playlists tab. Pass --channel @yourhandle once to teach me.")
        return []
    out = []
    for e in data.get("entries", []) or []:
        plid = e.get("id")
        title = (e.get("title") or "Untitled playlist").strip()
        if not plid or plid in ("WL", "LL"):
            continue
        out.append((f"https://www.youtube.com/playlist?list={plid}", title, str(plid)))
    # remember a channel URL form for next time
    if not channel and state.get("channel_id"):
        _save_state({**state, "playlists_seen": [p[2] for p in out]})
    return out


def sync_single_playlist(url: str, output_path: Path, source_name: str, browser: str,
                         no_cookies: bool, collection: str | None = None,
                         collection_id: str | None = None, dump: dict | None = None) -> bool:
    """Fetch one playlist and ingest into Vidura under its collection."""
    print("=" * 60)
    print(f"  DHRITI VIDURA - SYNCING: {source_name.upper()}")
    print(f"  Target:     {url}")
    print(f"  Browser:    {browser if not no_cookies else 'none (public)'}")
    print(f"  Collection: {collection or '-'}")
    print(f"  Output:     {output_path.resolve()}")
    print("=" * 60)

    try:
        if dump is None:
            print("\n[*] Fetching metadata via yt-dlp (this may take a moment for large playlists)...")
            dump = run_ytdlp_json(url, browser, no_cookies)
        if dump is None:
            return False

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(dump, f, indent=2, ensure_ascii=False)

        entries = dump.get("entries", [])
        print(f"[+] Successfully saved {len(entries)} videos to {output_path.name}!")

        # Automatic ingestion into Vidura SQLite database
        try:
            from dhriti.constants import DB_VIDURA_PATH
            from dhriti.vidura_corpus import ViduraCorpus

            corpus = ViduraCorpus(DB_VIDURA_PATH)
            ingested_count = corpus.ingest_youtube_playlist_json(
                dump, source=source_name, collection=collection, collection_id=collection_id)
            # Reconcile removed items safely (only when fetch succeeded with >= 1 entries)
            live_ids = [e.get("id") for e in entries if isinstance(e, dict) and e.get("id")]
            removed = corpus.reconcile_collection(collection_id, live_ids) if (collection_id and live_ids) else 0
            # Items imported by older versions: add channel names, join the collection.
            repaired = corpus.backfill_from_playlist_json(
                dump, source=source_name if source_name != "youtube_watch_later" else None)
            print(f"[+] Repaired older items: {repaired} | Removed stale memberships: {removed}")
            print(f"[+] Ingested {ingested_count} videos into Vidura Corpus ({DB_VIDURA_PATH.name})")
            for coll in corpus.collections_overview():
                print(f"    - {coll['label']}: {coll['items']} items")
            stats = corpus.stats()
            print(f"[+] Total Vidura Corpus items now: {stats['total_items']} ({stats['total_topics']} topic nodes)\n")
        except Exception as ingest_err:
            print(f"[!] Note: JSON saved, but Vidura corpus auto-ingest had a notice: {ingest_err}\n")

        return True

    except Exception as e:
        print(f"\n[-] Unexpected error during sync: {e}")
        return False


def sync_playlist():
    parser = argparse.ArgumentParser(description="Dhriti Vidura YouTube Sync Engine")
    parser.add_argument("--browser", default="brave", choices=["brave", "chrome", "edge", "firefox"], help="Browser to extract cookies from (default: brave)")
    parser.add_argument("--url", default=None, help="YouTube playlist URL (deprecated: use --playlist)")
    parser.add_argument("--playlist", default=None, help="A single playlist URL to sync as its own collection")
    parser.add_argument("--name", default=None, help="Name for the collection a --playlist import goes into")
    parser.add_argument("--channel", default=None, help="Your channel (@handle or URL); teaches the sync where your playlists live")
    parser.add_argument("--output", default=None, help="Output JSON path (optional)")
    parser.add_argument("--liked-only", action="store_true", help="Sync only Liked Videos")
    parser.add_argument("--watch-later-only", action="store_true", help="Sync only Watch Later")
    parser.add_argument("--no-playlists", action="store_true", help="Do not look for your named playlists")
    parser.add_argument("--playlists-only", action="store_true", help="Only sync your named playlists")
    parser.add_argument("--no-cookies", action="store_true", help="Fetch without cookies (for public playlists)")
    args = parser.parse_args()

    # remember a channel the operator taught us
    if args.channel:
        state = _load_state()
        if args.channel.startswith("http"):
            m = re.search(r"/(?:channel/|@)([^/]+)", args.channel)
            v = m.group(1) if m else args.channel
            state["channel_id"] = v if v.startswith("UC") else state.get("channel_id")
            state["channel_handle"] = None if v.startswith("UC") else ("@" + v)
        else:
            state["channel_handle"] = args.channel if args.channel.startswith("@") else ("@" + args.channel)
        _save_state(state)

    targets: list[tuple[str, Path, str, str | None, str | None]] = []
    if args.url and not args.playlist:
        args.playlist = args.url
    if args.playlist:
        targets.append((args.playlist, Path(args.output or "custom_playlist.json"),
                        "youtube_custom", args.name or "Custom playlist", None))
    elif args.playlists_only:
        pass
    elif args.liked_only:
        targets.append(("https://www.youtube.com/playlist?list=LL", Path(args.output or "liked_videos.json"),
                        "youtube_liked", "Liked videos", "youtube_liked"))
    elif args.watch_later_only:
        targets.append(("https://www.youtube.com/playlist?list=WL", Path(args.output or "watch_later.json"),
                        "youtube_watch_later", "Watch Later", "youtube_watch_later"))
    else:
        # Default: Watch Later + Liked videos
        targets.append(("https://www.youtube.com/playlist?list=WL", Path("watch_later.json"),
                        "youtube_watch_later", "Watch Later", "youtube_watch_later"))
        targets.append(("https://www.youtube.com/playlist?list=LL", Path("liked_videos.json"),
                        "youtube_liked", "Liked videos", "youtube_liked"))

    overall_success = True

    # the Liked dump doubles as the place the account's channel may reveal itself
    liked_dump = None
    for url, out_path, source, collection, coll_id in targets:
        ok = sync_single_playlist(url=url, output_path=out_path, source_name=source,
                                   browser=args.browser, no_cookies=args.no_cookies,
                                   collection=collection, collection_id=coll_id)
        if not ok:
            overall_success = False
        if source == "youtube_liked" and out_path.exists():
            try:
                liked_dump = json.loads(out_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                liked_dump = None

    if not args.no_playlists:
        if liked_dump is None and not args.playlists_only:
            for p in (Path("liked_videos.json"), Path("watch_later.json")):
                if p.exists():
                    try:
                        d = json.loads(p.read_text(encoding="utf-8"))
                        liked_dump = d if liked_dump is None else liked_dump
                        if guess_channel(d):
                            liked_dump = d
                            break
                    except (OSError, ValueError):
                        pass
        if liked_dump:
            cid = guess_channel(liked_dump)
            if cid and not _load_state().get("channel_id"):
                _save_state({**_load_state(), "channel_id": cid})
                print(f"[+] Remembered your channel ({cid}); your named playlists can sync from now on.")
        discovered = discover_own_playlists(args.browser, args.no_cookies, args.channel)
        if not discovered:
            print("[i] No named playlists found yet. Pass --channel @yourhandle once to enable it.")
        for url, title, plid in discovered:
            safe = re.sub(r"[^a-zA-Z0-9_-]+", "_", title)[:40] or "playlist"
            ok = sync_single_playlist(url=url, output_path=Path(f"playlist_{safe}.json"),
                                      source_name="youtube_playlist", browser=args.browser,
                                      no_cookies=args.no_cookies, collection=title,
                                      collection_id=f"playlist:{plid}")
            if not ok:
                overall_success = False

    return overall_success


if __name__ == "__main__":
    success = sync_playlist()
    if not success:
        sys.exit(1)
