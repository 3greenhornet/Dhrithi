"""Beta tester kit: per-feature switches, a blocklist you edit, and notes.

The operator is the tester. Every enforcing feature gets a level that can
be changed at any moment from the tester page, the extension popup or the
CLI:

    off     the feature does nothing
    watch   the feature only shows/records what it WOULD do (simulation)
    on      the feature acts as designed (window-bound features act only
            while the day window / wall is up)
    always  the feature acts now, regardless of the day window (for testing)

Settings live in <home>/tester.json and survive restarts. Notes live in
<home>/tester_notes.jsonl. Watch-mode observations live in
<home>/tester_watch.jsonl. Every setting change and note is also recorded
on the hash-chained ledger, so the experiment stays auditable.

See docs/OPERATOR_OVERHAUL.md (OD-1, OD-2). Pure stdlib.
"""

from __future__ import annotations

import datetime as _dt
import json
import re
import sys
import threading
import uuid
from pathlib import Path
from typing import Optional

LEVELS = ("off", "watch", "on", "always")

# The registry. `levels` lists what the feature supports; `default` is the
# safe beta default. Keep extension/features.js DEFAULTS in sync (a test
# checks it).
FEATURES = [
    {
        "id": "site_blocking",
        "name": "Site blocking (the wall)",
        "surface": "extension · every tab",
        "what": "Redirects blocked sites to the wall page. Sites come from the day "
                "contract's profile and from your own blocklist below.",
        "levels": ["off", "watch", "on", "always"],
        "default": "watch",
        "level_help": {
            "watch": "Nothing is blocked. A small notice appears on pages that would be blocked, and they are logged.",
            "on": "Blocks only while the day window is open (sealed contract).",
            "always": "Blocks your blocklist right now, contract or not.",
        },
    },
    {
        "id": "images_exile",
        "name": "Google Images exile",
        "surface": "extension · google.* pages",
        "what": "Removes the Images tab, image strips and 'similar images' from Google, "
                "and replaces the Images vertical (udm=2 / tbm=isch / imghp / imgres) "
                "with a plain stop card, whatever you searched. For private windows, "
                "use the browser-policy layer further down this page.",
        "levels": ["off", "watch", "on"],
        "default": "on",
        "level_help": {
            "watch": "Image entry points get a dashed orange outline; nothing is removed.",
            "on": "Image entry points are removed and the Images vertical is replaced.",
        },
    },
    {
        "id": "adult_query_filter",
        "name": "Adult query filter (word list)",
        "surface": "extension · google.* pages",
        "what": "Old keyword-based filter: hides images when the query matches an explicit "
                "word list. Misses character and artist names (known weakness; the smart "
                "check is planned, see OPERATOR_OVERHAUL §5.2).",
        "levels": ["off", "watch", "on"],
        "default": "watch",
        "level_help": {
            "watch": "Shows a notice when the word list matches; hides nothing.",
            "on": "Hides image sections on matching queries and blurs borderline thumbnails.",
        },
    },
    {
        "id": "surface_suppression",
        "name": "Feed and recommendation hiding",
        "surface": "extension · YouTube, Reddit, X, Google, AI chats",
        "what": "Hides home feeds, Shorts, sidebars and 'related' blocks, plus the "
                "follow-up suggestions AI chats append to answers.",
        "levels": ["off", "watch", "on", "always"],
        "default": "watch",
        "level_help": {
            "watch": "What would be hidden gets a dashed orange outline instead.",
            "on": "Hidden only while the day window is open.",
            "always": "Hidden now, contract or not.",
        },
    },
    {
        "id": "search_escape",
        "name": "Search escape (saved items)",
        "surface": "extension · Google and YouTube search",
        "what": "On a search, shows matching items you already saved in Vidura, so you can open your own copy. "
                "It no longer judges searches: that is 'Search drift (today's focus)'.",
        "levels": ["off", "watch", "on"],
        "default": "watch",
        "level_help": {
            "watch": "Shows the saved-items banner.",
            "on": "Shows the saved-items banner.",
        },
    },
    {
        "id": "checklist_overlay",
        "name": "Focus bar (and checklist overlay)",
        "surface": "extension · every page",
        "what": "The pill at the bottom right of every page: today's goals, park a thought, and the trail. Each search, "
                "AI chat message and video gets a two-word topic, its distance from the last one and whether it fits a goal; "
                "several jumps in a row are pointed out. Off = no pill and nothing added to the trail. Also the older draggable checklist, which only shows once a plan is sealed.",
        "levels": ["off", "on"],
        "default": "on",
        "level_help": {"on": "Shown when the daemon is reachable."},
    },
    {
        "id": "close_blocked_tabs",
        "name": "Close already-open blocked tabs",
        "surface": "extension · background",
        "what": "When the wall goes up, closes tabs that are already on blocked sites.",
        "levels": ["off", "watch", "on"],
        "default": "off",
        "level_help": {
            "watch": "Logs which tabs would have been closed.",
            "on": "Closes them.",
        },
    },
    {
        "id": "incognito_close",
        "name": "Close private windows",
        "surface": "extension · background (needs 'Allow in Private')",
        "what": "Closes private/incognito windows as soon as they open.",
        "levels": ["off", "watch", "on", "always"],
        "default": "off",
        "level_help": {
            "watch": "Logs private windows that would have been closed.",
            "on": "Closes them while the day window is open.",
            "always": "Closes them at any time.",
        },
    },
    {
        "id": "chat_guard",
        "name": "AI-chat watcher (focus)",
        "surface": "extension · ChatGPT, Claude, Gemini, DeepSeek",
        "what": "Measures each prompt you send against today's plan and the start of the "
                "conversation, and whether you are learning or delegating, using the local "
                "embedding model. Never blocks, redirects or edits the chat or its input.",
        "levels": ["off", "watch", "on"],
        "default": "watch",
        "level_help": {
            "watch": "A small corner readout per prompt, with buttons to correct it (your corrections train it).",
            "on": "After several off-focus replies (prompt + the AI's answer judged together), folds the answer and shows a banner; the chat is never blocked.",
        },
    },
    {
        "id": "image_search_block",
        "name": "Image search: hard block",
        "surface": "extension · network rule, every window incl. private",
        "what": "The browser refuses Google Images (udm=2, tbm=isch, imghp, imgres, images./lens.google) "
                "and the image tabs of Bing, DuckDuckGo, Brave Search, Yahoo and Yandex before the page loads. "
                "Separate from 'Google Images exile', which tidies image strips on normal results.",
        "levels": ["off", "on"],
        "default": "on",
        "level_help": {"on": "Image search pages go to the wall; their background requests are dropped."},
    },
    {
        "id": "adult_intent",
        "name": "Search intent check (model)",
        "surface": "extension · searches on Google, Bing, DuckDuckGo, Brave, YouTube",
        "what": "Each search query is compared by the local embedding model with explicit-content intents "
                "and with your own distraction topics (listed below). No word lists. Your corrections in "
                "the popup override the model for similar queries.",
        "levels": ["off", "watch", "on"],
        "default": "watch",
        "level_help": {
            "watch": "Logs what it would have blocked (watch log); the popup shows the last check with correct/wrong buttons.",
            "on": "Sends the tab to the wall when the query matches.",
        },
    },
    {
        "id": "block_list",
        "name": "Your block list (sites)",
        "surface": "extension · every tab, private windows included",
        "what": "Sites in your private list file (blocklist.txt in the Dhriti folder) are stopped before they load. "
                "The words, risky words and ideas in the same file feed the search check. The list itself is "
                "never shown here; only counts. Locked: the pause does not lift it, turning it off needs the "
                "typing lock here, and a line deleted from the file stays in force for 24 hours.",
        "levels": ["off", "watch", "on"],
        "default": "on",
        "level_help": {
            "watch": "Logs a visit to a listed site without stopping it.",
            "on": "Walls listed sites before the page loads.",
        },
    },
    {
        "id": "page_check",
        "name": "Page check after you land (model)",
        "surface": "extension · every page you open, private windows included",
        "what": "When a page opens, its title, description, headings and image captions are judged by the same "
                "local model as searches. A match blurs the page at once, replaces it with the wall (Back skips it) "
                "and remembers the site, so the next visit is stopped before it loads. Big general sites "
                "(Google, YouTube, Reddit, X) are never remembered whole, only the page is walled.",
        "levels": ["off", "watch", "on"],
        "default": "on",
        "level_help": {
            "watch": "Draws a red outline and logs what it would have blocked.",
            "on": "Blurs, walls the page and remembers the site.",
        },
    },
    {
        "id": "image_blur",
        "name": "Explicit image blur (image model)",
        "surface": "extension · images on every page, private windows included",
        "what": "Images that scroll into view are judged on this laptop by two image models, one of them made for this job; "
                "both must agree before anything is blurred (no word lists, no cloud). "
                "Explicit ones are blurred where they sit; three or more on one page wall the page and remember "
                "the site (big general sites: only blurred). Of 475 harmless test pictures, 4 were flagged; "
                "museum nudes are mostly left alone.",
        "levels": ["off", "watch", "on"],
        "default": "on",
        "level_help": {
            "watch": "Outlines what it would blur in red and logs it.",
            "on": "Blurs explicit images; walls pages full of them.",
        },
    },
    {
        "id": "youtube_rabbit_hole",
        "name": "YouTube watch time vs focus",
        "surface": "extension · youtube.com",
        "what": "Every 30 s of playback, the title and channel are judged against today's focus goals. "
                "Off-focus minutes add up; videos in a playlist you marked as focus always count as on.",
        "levels": ["off", "watch", "on"],
        "default": "watch",
        "level_help": {
            "watch": "A pill on YouTube: this video's verdict, off-focus minutes today, limit.",
            "on": "At the off-focus minute limit the video pauses behind the focus prompt.",
        },
    },
    {
        "id": "focus_search",
        "name": "Search drift (today's focus)",
        "surface": "extension · Google, Bing, DuckDuckGo, Brave, YouTube search",
        "what": "Every search is judged against today's focus goals. Several off-focus searches in a row "
                "(limit in Settings) trigger a prompt: add it as a goal, take a few minutes, or go back.",
        "levels": ["off", "watch", "on"],
        "default": "watch",
        "level_help": {"watch": "Counts and logs; the readouts show how many in a row.",
                       "on": "At the limit in a row, a prompt covers the page until you choose."},
    },
    {
        "id": "llm_judge",
        "name": "LLM second opinion",
        "surface": "daemon · borderline judgements only",
        "what": "When the local model is unsure whether something serves today's focus, the search, title or question and your goals "
                "go to an LLM with your own key (Groq, then OpenRouter, then OpenAI, from the env file named in "
                "Settings). Not sent: AI answers (only the names of their topics), private windows, listed words. The reply also picks the two-word topic for the trail. Answers are cached. Off = local model only.",
        "levels": ["off", "on"],
        "default": "on",
        "level_help": {"on": "Borderline cases are sent to your LLM provider."},
    },
    {
        "id": "trail_links",
        "name": "Trail: what led to what",
        "surface": "daemon · every search and AI question",
        "what": "Your searches and AI-chat questions go to Groq (your own key) with the recent ones before them, to find which one "
                "led to which, to name each branch, and to say what a line of thought seems to be about. Not sent: blocked searches, private windows, AI answers, video titles. "
                "Email addresses, links and long numbers are cut out first. Off = nothing is sent; only entries on the same subject are linked.",
        "levels": ["off", "on"],
        "default": "off",
        "level_help": {"on": "Searches and AI questions are sent to Groq."},
    },
    {
        "id": "self_check",
        "name": "Daily self-check",
        "surface": "daemon and extension · once a day",
        "what": "Once a day Dhriti tries its own blocks, models, trail, saved files, Windows lock and Groq key with fixed test inputs. "
                "When something is broken twice in a row, the popup and the pill say what; when all works they say nothing.",
        "levels": ["off", "on"],
        "default": "on",
        "level_help": {"on": "Checks once a day and after every update."},
    },
    {
        "id": "evening_summary",
        "name": "Evening trail summary",
        "surface": "the pill, once per evening",
        "what": "After the hour set on the trail page, the pill shows once where today's time went and which change of subject took the most. "
                "The same summary stands on top of the trail page. Off = only on the trail page.",
        "levels": ["off", "on"],
        "default": "on",
        "level_help": {"on": "Shown once per evening."},
    },
    {
        "id": "parked_return",
        "name": "Parked thoughts come back",
        "surface": "the pill, after a search, AI question or video",
        "what": "When you reach a subject close to something you parked, the pill shows it, each one at most once a day. "
                "Compared on this laptop only; not in private windows.",
        "levels": ["off", "on"],
        "default": "on",
        "level_help": {"on": "Shows a parked thought when its subject comes up."},
    },
    {
        "id": "springboard",
        "name": "Springboard watch",
        "surface": "the pill · searches, AI chats, videos",
        "what": "Follows where your searches, AI questions and videos lead, with or without a goal: the turning gear, the trail and the question after several jumps. "
                "In ChatGPT, Claude, Gemini and DeepSeek it reads the last four answers on the page to tell going deeper from going away. "
                "The answers stay on this laptop; whether they are kept there is the switch \"AI chats kept for checking\". Never blocks; a pause of the blocking does not stop it.",
        "levels": ["off", "on"],
        "default": "on",
        "level_help": {"on": "Watching. Also switched in the pill and the popup."},
    },
    {
        "id": "guidance",
        "name": "Notices from your own words",
        "surface": "the pill, or a Windows notification when the pill cannot be seen",
        "what": "After a long stretch as audience (videos, feeds, reading) with next to nothing made: the numbers, your goal or a sentence from Your word, and one small thing to make. "
                "With goals at most three a day, without goals one. Never blocks.",
        "levels": ["off", "watch", "on"],
        "default": "on",
        "level_help": {"watch": "Noticed but not shown.", "on": "Shown. Each notice can be closed for two hours or for the day."},
    },
    {
        "id": "chat_record",
        "name": "AI chats kept for checking",
        "surface": "the page Chats",
        "what": "Testing stage: keeps each question with its answer (the first 6000 characters) on this laptop, with how it was read, why and what it was compared with, so you can check and correct it. "
                "Answers never leave this laptop. Private chats are included when \"Private windows in the full record\" is on; they are read on this laptop only. Listed words and explicit text are not shown there. Off = only the reading is kept, not the words.",
        "levels": ["off", "on"],
        "default": "off",
        "level_help": {"on": "Each chat, or all of them, can be deleted on the page Chats."},
    },
    {
        "id": "full_record",
        "name": "Full record for testing",
        "surface": "searches, AI chats, videos and pages, all sites",
        "what": "Testing stage: keeps every text you type and send, in any box on any site, exactly as it is (never passwords, card numbers or codes, and nothing on sign-in, bank and payment pages), each link you click and how each page was opened, what an AI answers, and the title and first lines of pages that stand in front of you, "
                "next to what Dhriti made of each. Stays on this laptop, is never sent to Groq from here, and goes after 90 days at the latest, or when you finish the teaching on the page Record. "
                "Of the pages of mail, bank, payment, message and sign-in sites only the site's name is kept. Blocked words are kept but not shown on any page.",
        "levels": ["off", "on"],
        "default": "off",
        "level_help": {"on": "See and delete it on the page Record."},
    },
    {
        "id": "mark_only",
        "name": "Testing: mark, do not block",
        "surface": "every block of the browser part, private windows and pause included",
        "what": "Nothing goes to the wall. Where Dhriti would have blocked, the page opens with a frame and one line that says why, "
                "with the buttons Right and Wrong, and the full record notes it. The checks also run while paused, or there would be nothing to compare. "
                "It lifts everything: your locked list, image search, the day plan, the question of timed sites, blurring, folding and closing. Only a promise you tied yourself still holds. "
                "Sites that Windows itself refuses stay closed until the Windows part is updated.",
        "levels": ["off", "on"],
        "default": "off",
        "level_help": {"off": "Blocks work as usual.", "on": "Marks only. Back to blocking at once with Off."},
    },
    {
        "id": "record_history",
        "name": "Browser history in the full record",
        "surface": "Brave, Chrome and Edge, all profiles on this laptop",
        "what": "Copies the last 30 days of the browsers' own history into the full record every ten minutes, to find searches the recorder missed. "
                "Stays on this laptop. Private windows leave no history. Sign-in, bank and payment sites are left out.",
        "levels": ["off", "on"],
        "default": "off",
        "level_help": {"on": "What was cleared in the browser stays in the record until you delete the whole record."},
    },
    {
        "id": "observer",
        "name": "The observer",
        "surface": "the page Noticed",
        "what": "Follows what led to what: which search, video or page came from which, where a new line of thought starts, and over the days what you come back to. With a copy of the Simple English Wikipedia on this laptop it also joins a film and the car in it, and a step that fitted nowhere waits up to six hours for one that explains it. "
                "It started with nothing and knows only what it has seen since. Works from the full record on this laptop. Only the sentence about a line comes from Groq, under the switch Trail: what led to what. Blocks and suggests nothing.",
        "levels": ["off", "on"],
        "default": "on",
        "level_help": {"off": "Notes nothing new. What it has stays until the record is deleted.", "on": "Steps go after 90 days. Names of what you come back to stay until you delete the whole record; never from private windows."},
    },
    {
        "id": "record_private",
        "name": "Private windows in the full record",
        "surface": "private windows",
        "what": "Also keeps what you do in private windows, marked as private, on this laptop only. Nothing from a private window goes online. Off = private windows leave nothing behind.",
        "levels": ["off", "on"],
        "default": "off",
        "level_help": {"on": "Can be deleted separately on the page Record."},
    },
    {
        "id": "screen_time",
        "name": "Screen time by subject",
        "surface": "daemon · the window in front (Windows)",
        "what": "Which program or site was in front, for how long, on what subject and what led there, on the page Today. "
                "Window titles and addresses are never kept, private windows are not recorded, nothing leaves this laptop. A pause of the blocking does not stop it.",
        "levels": ["off", "on"],
        "default": "on",
        "level_help": {"on": "Looks every 5 seconds while you are at the laptop."},
    },
    {
        "id": "pack_curious",
        "name": "Curiosities are packed",
        "surface": "the pill and Today",
        "what": "When a goal is finished, and in the evening, a line of searches, chats and videos that was not for a goal (three or more, or five minutes) is parked as one piece. "
                "It is shown then and when its subject comes up again. Off = nothing is parked by itself.",
        "levels": ["off", "on"],
        "default": "on",
        "level_help": {"on": "Only on days with a goal. Lines marked as exploring on purpose are left alone."},
    },
    {
        "id": "goal_return",
        "name": "Finished goals come back",
        "surface": "the pill, at most once a day",
        "what": "A finished goal you studied for ten minutes or more, or wrote a line about, is asked about after 3, 10 and 30 days: what do you still remember. "
                "Every question can be closed or stopped for good.",
        "levels": ["off", "on"],
        "default": "on",
        "level_help": {"on": "One question a day at most."},
    },
    {
        "id": "daily_new",
        "name": "New every day",
        "surface": "the opening page, the page A poem, and behind every page",
        "what": "Once a day Dhriti fetches three paintings (The Metropolitan Museum of Art), three poems (PoetryDB) and three sentences (Wikiquote), for the morning, the afternoon and the evening. "
                "It asks only for general words such as Landscapes or Patience; nothing about you is sent. Only calm subjects, looked at by the picture model of this laptop too. Without a network the last ones stay.",
        "levels": ["off", "on"],
        "default": "on",
        "level_help": {"on": "Fetched once a day.", "off": "Nothing is fetched. The paintings and sentences that came with Dhriti take turns."},
    },
    {
        "id": "library_sort",
        "name": "Sort the saved videos",
        "surface": "Vidura and the library",
        "what": "Dhriti opens the public page of each saved video once, slowly and without your account, and reads its channel, category, hidden tags and description. Groq then says which shelf it belongs on. "
                "Sent are only these words of the maker, never who saved it or when. A video with a word of your block list anywhere in it is never sent. The rows for a goal use the same agreement.",
        "levels": ["off", "on"],
        "default": "off",
        "level_help": {"on": "Read from YouTube, sorted by Groq.", "off": "Nothing is fetched or sent. This laptop guesses alone."},
    },
    {
        "id": "online_analysis",
        "name": "Cloud analysis of what was recorded",
        "surface": "Today's lines, project stories, the butler's words",
        "what": "One switch for every cloud analysis of your own activity: whether a line was learning, work or curiosity, the day's project stories, and the butler's check-ins. "
                "Off = each of those happens on this laptop alone, coarser and said so. On = a few of your searches, AI questions and video titles from your library — never private windows, hidden or listed words — "
                "go to Groq, Gemini or OpenRouter (the keys in your env file) to be classified or told as a story. The env file alone was never permission; this switch is.",
        "levels": ["off", "on"],
        "default": "off",
        "level_help": {"on": "What each page sends is written under it. Turn it off any time; the local way takes over at once.", "off": "Nothing about your activity leaves this laptop."},
    },
]

# Watching, not blocking: a pause leaves these running (same list in features.js and background.js).
THROUGH_PAUSE = ("checklist_overlay", "trail_links", "evening_summary", "parked_return", "springboard", "guidance", "chat_record", "full_record", "record_private", "observer", "screen_time", "pack_curious", "goal_return", "daily_new", "library_sort")

FEATURE_IDS = [f["id"] for f in FEATURES]


def online_ok(home) -> bool:
    """The one consent gate for every cloud analysis of recorded activity."""
    try:
        settings = TesterStore(Path(home)).load()
        return (settings.get("master", "on") == "on"
                and settings["features"].get("online_analysis", "off") == "on")
    except Exception:
        return False
NOTE_KINDS = ("bug", "annoying", "idea", "works", "question")
NOTE_STATUSES = ("open", "fixed", "wontfix", "duplicate")

# Never redirected, whatever the lists say: you must always be able to
# continue an AI chat (OPERATOR_OVERHAUL safety invariant 3).
DEFAULT_NEVER_BLOCK = [
    "chatgpt.com", "chat.openai.com", "claude.ai", "gemini.google.com",
    "chat.deepseek.com", "127.0.0.1", "localhost",
]

# One-click suggestions on the tester page. Empty on purpose: explicit site
# names are never shown on any page; they live in <home>/blocklist.txt.
SUGGESTED_DOMAINS: list = []

_LOCK = threading.Lock()


def _now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat()


def default_settings() -> dict:
    return {
        "version": 1,
        "master": "on",                      # on | paused
        "features": {f["id"]: f["default"] for f in FEATURES},
        "blocklist": {"categories": [], "domains": [],
                      "never": list(DEFAULT_NEVER_BLOCK)},
        "bad_topics": [],
        "youtube_offplan_limit": 3,
        "updated_at": None,
    }


def normalize_domain(raw: str) -> str:
    d = (raw or "").strip().lower()
    for prefix in ("https://", "http://"):
        if d.startswith(prefix):
            d = d[len(prefix):]
    d = d.split("/")[0].split("?")[0].split("#")[0]
    if d.startswith("www."):
        d = d[4:]
    if d.startswith("*."):
        d = d[2:]
    return d


class TesterError(ValueError):
    pass


def _place(url: str) -> str:
    """Site and page, never what was searched for."""
    return re.split(r"[?#]", str(url or ""), maxsplit=1)[0][:200]


class TesterStore:
    def __init__(self, home: Path, ledger=None):
        self.home = Path(home)
        self.ledger = ledger
        self.settings_path = self.home / "tester.json"
        self.notes_path = self.home / "tester_notes.jsonl"
        self.watch_path = self.home / "tester_watch.jsonl"
        self.ext_path = self.home / "tester_extension.json"

    # ------------------------------------------------------------ settings
    def load(self) -> dict:
        base = default_settings()
        try:
            data = json.loads(self.settings_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return base
        if data.get("master") in ("on", "paused"):
            base["master"] = data["master"]
        for fid, lvl in (data.get("features") or {}).items():
            feat = self._feature(fid, missing_ok=True)
            if feat and lvl in feat["levels"]:
                base["features"][fid] = lvl
        bl = data.get("blocklist") or {}
        base["blocklist"]["categories"] = [c for c in bl.get("categories", []) if isinstance(c, str)]
        base["blocklist"]["domains"] = [d for d in bl.get("domains", []) if isinstance(d, str)]
        if isinstance(bl.get("never"), list):
            base["blocklist"]["never"] = [d for d in bl["never"] if isinstance(d, str)]
        if isinstance(data.get("bad_topics"), list):
            base["bad_topics"] = [str(t)[:120] for t in data["bad_topics"] if str(t).strip()][:50]
        if isinstance(data.get("youtube_offplan_limit"), int):
            base["youtube_offplan_limit"] = max(1, min(20, data["youtube_offplan_limit"]))
        base["updated_at"] = data.get("updated_at")
        return base

    def _save(self, settings: dict):
        settings["updated_at"] = _now()
        self.home.mkdir(parents=True, exist_ok=True)
        tmp = self.settings_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(settings, indent=2), encoding="utf-8")
        tmp.replace(self.settings_path)

    def _record(self, event_type: str, observed: dict, action: str):
        if self.ledger is None:
            return
        try:
            self.ledger.record(event_type, source_adapter="tester",
                               observed=observed, action_taken=action,
                               telemetry_quality="OK")
        except Exception:
            pass  # the tester kit must never break because the ledger is busy

    def _feature(self, fid: str, missing_ok: bool = False) -> Optional[dict]:
        for f in FEATURES:
            if f["id"] == fid:
                return f
        if missing_ok:
            return None
        raise TesterError(f"unknown feature: {fid}")

    def state(self) -> dict:
        from .profiles import CATEGORY_DOMAINS
        s = self.load()
        cats = s["blocklist"]["categories"]
        effective = sorted({d for c in cats for d in CATEGORY_DOMAINS.get(c, [])}
                           | set(s["blocklist"]["domains"]))
        never = s["blocklist"]["never"]
        effective = [d for d in effective
                     if not any(d == n or d.endswith("." + n) for n in never)]
        return {
            "ok": True,
            "settings": s,
            "registry": FEATURES,
            "levels": LEVELS,
            "categories": {k: v for k, v in CATEGORY_DOMAINS.items()},
            "suggested_domains": [d for d in SUGGESTED_DOMAINS
                                  if d not in s["blocklist"]["domains"]],
            "effective_blocklist": effective,
            "note_kinds": NOTE_KINDS,
            "note_statuses": NOTE_STATUSES,
            "extension": self._read_json(self.ext_path),
        }

    def set_level(self, fid: str, level: str, source: str = "unknown") -> dict:
        feat = self._feature(fid)
        if level not in feat["levels"]:
            raise TesterError(f"{fid} supports {feat['levels']}, not {level!r}")
        with _LOCK:
            s = self.load()
            old = s["features"].get(fid)
            s["features"][fid] = level
            self._save(s)
        self._record("tester_setting_changed",
                     {"feature": fid, "old": old, "new": level, "source": source},
                     f"{fid}: {old} -> {level}")
        return self.state()

    def set_master(self, master: str, source: str = "unknown") -> dict:
        if master not in ("on", "paused"):
            raise TesterError("master must be 'on' or 'paused'")
        with _LOCK:
            s = self.load()
            old = s["master"]
            s["master"] = master
            self._save(s)
        self._record("tester_setting_changed",
                     {"feature": "master", "old": old, "new": master, "source": source},
                     f"master: {old} -> {master}")
        return self.state()

    def set_extra(self, bad_topics=None, youtube_offplan_limit=None, source: str = "unknown") -> dict:
        """Operator's distraction topics (model anchors) and the YouTube limit."""
        with _LOCK:
            s = self.load()
            if bad_topics is not None:
                s["bad_topics"] = [str(t).strip()[:120] for t in bad_topics if str(t).strip()][:50]
            if youtube_offplan_limit is not None:
                s["youtube_offplan_limit"] = max(1, min(20, int(youtube_offplan_limit)))
            self._save(s)
        self._record("tester_setting_changed",
                     {"feature": "extra", "bad_topics": len(s["bad_topics"]),
                      "youtube_offplan_limit": s["youtube_offplan_limit"], "source": source},
                     "extra settings changed")
        return self.state()

    def set_blocklist(self, categories=None, domains=None, never=None,
                      source: str = "unknown") -> dict:
        from .profiles import CATEGORY_DOMAINS
        with _LOCK:
            s = self.load()
            old = json.loads(json.dumps(s["blocklist"]))
            if categories is not None:
                s["blocklist"]["categories"] = sorted(
                    {c for c in categories if c in CATEGORY_DOMAINS})
            if domains is not None:
                s["blocklist"]["domains"] = sorted(
                    {normalize_domain(d) for d in domains if normalize_domain(d)})
            if never is not None:
                s["blocklist"]["never"] = sorted(
                    {normalize_domain(d) for d in never if normalize_domain(d)})
            self._save(s)
        self._record("tester_setting_changed",
                     {"feature": "blocklist", "old": old, "new": s["blocklist"],
                      "source": source},
                     "blocklist edited")
        return self.state()

    def reset(self, fid: Optional[str] = None, source: str = "unknown") -> dict:
        with _LOCK:
            s = self.load()
            d = default_settings()
            if fid is None:
                s = d
                what = "all settings"
            elif fid == "blocklist":
                s["blocklist"] = d["blocklist"]
                what = "blocklist"
            else:
                feat = self._feature(fid)
                s["features"][fid] = feat["default"]
                what = fid
            self._save(s)
        self._record("tester_setting_reset", {"what": what, "source": source},
                     f"reset {what} to defaults")
        return self.state()

    # --------------------------------------------------------------- notes
    def add_note(self, text: str, kind: str = "bug", feature: str = "",
                 url: str = "", context: Optional[dict] = None,
                 source: str = "unknown") -> dict:
        text = (text or "").strip()
        if not text:
            raise TesterError("note text is empty")
        if kind not in NOTE_KINDS:
            kind = "bug"
        if feature and feature not in FEATURE_IDS and feature not in ("general", "dashboard", "popup"):
            feature = "general"
        note = {
            "id": uuid.uuid4().hex[:10],
            "ts": _now(),
            "kind": kind,
            "feature": feature or "general",
            "text": text[:5000],
            "url": (url or "")[:1000],
            "source": source,
            "status": "open",
            "context": {"settings": self.load()["features"], **(context or {})},
        }
        with _LOCK:
            self.home.mkdir(parents=True, exist_ok=True)
            with self.notes_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(note) + "\n")
        self._record("tester_note", {"id": note["id"], "kind": kind,
                                     "feature": note["feature"], "source": source},
                     "tester note saved")
        return note

    def notes(self) -> list:
        rows = self._read_jsonl(self.notes_path)
        latest = {}
        for r in rows:                      # later lines are status updates
            if r.get("_update"):
                if r["id"] in latest:
                    latest[r["id"]]["status"] = r["status"]
            else:
                latest[r["id"]] = r
        return sorted(latest.values(), key=lambda n: n["ts"], reverse=True)

    def update_note(self, note_id: str, status: str) -> dict:
        if status not in NOTE_STATUSES:
            raise TesterError(f"status must be one of {NOTE_STATUSES}")
        if note_id not in {n["id"] for n in self.notes()}:
            raise TesterError("no such note")
        with _LOCK:
            with self.notes_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"_update": True, "id": note_id,
                                     "status": status, "ts": _now()}) + "\n")
        return {"ok": True, "id": note_id, "status": status}

    def export_markdown(self, include_closed: bool = False) -> str:
        notes = [n for n in self.notes() if include_closed or n["status"] == "open"]
        s = self.load()
        lines = [
            "# Dhriti tester notes",
            "",
            f"Exported {_now()} · {len(notes)} note(s)"
            + ("" if include_closed else " (open only)"),
            "",
            "Current switches: " + ", ".join(f"{k}={v}" for k, v in s["features"].items()),
            "",
            "Context for an AI fixing these: read CLAUDE.md and docs/OPERATOR_OVERHAUL.md first. "
            "Each note names the feature it is about; the feature ids map to dhriti/tester.py FEATURES.",
            "",
        ]
        by_feature = {}
        for n in notes:
            by_feature.setdefault(n["feature"], []).append(n)
        for feat, items in sorted(by_feature.items()):
            lines.append(f"## {feat}")
            lines.append("")
            for n in items:
                lines.append(f"- **[{n['kind']}]** {n['text']}")
                meta = [n["ts"], f"status: {n['status']}", f"from: {n['source']}"]
                if n.get("url"):
                    meta.append(n["url"])
                lines.append(f"  - {' · '.join(meta)}")
            lines.append("")
        return "\n".join(lines)

    # ---------------------------------------------------------- watch log
    def add_watch(self, feature: str, what: str, url: str = "") -> dict:
        row = {"ts": _now(), "feature": feature if feature in FEATURE_IDS else "general",
               "what": (what or "")[:300], "url": _place(url)}
        with _LOCK:
            self.home.mkdir(parents=True, exist_ok=True)
            with self.watch_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row) + "\n")
        return row

    def watch_log(self, limit: int = 200) -> list:
        with _LOCK:         # rows from before 2026-12-24 hold whole addresses, searches included: cut them once
            try:
                rows = self._read_jsonl(self.watch_path)
                if any(r.get("url", "") != _place(r.get("url", "")) for r in rows):
                    tmp = self.watch_path.with_suffix(".tmp")
                    tmp.write_text("".join(json.dumps({**r, "url": _place(r.get("url", ""))}) + "\n" for r in rows), encoding="utf-8")
                    tmp.replace(self.watch_path)
            except OSError:
                pass
        return list(reversed(self._read_jsonl(self.watch_path)[-limit:]))

    def set_extension_status(self, status: dict) -> dict:
        status = {k: status.get(k) for k in
                  ("version", "incognito_allowed", "synced_at", "browser", "paused_locally")}
        status["reported_at"] = _now()
        self.home.mkdir(parents=True, exist_ok=True)
        self.ext_path.write_text(json.dumps(status), encoding="utf-8")
        return status

    # -------------------------------------------------------------- helpers
    @staticmethod
    def _read_jsonl(path: Path) -> list:
        rows = []
        try:
            with path.open(encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if line:
                        try:
                            rows.append(json.loads(line))
                        except ValueError:
                            continue
        except OSError:
            pass
        return rows

    @staticmethod
    def _read_json(path: Path):
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None


# ------------------------------------------------------- images policy layer
POLICY_KEYS = {
    "Brave": r"SOFTWARE\Policies\BraveSoftware\Brave",
    "Chrome": r"SOFTWARE\Policies\Google\Chrome",
    "Edge": r"SOFTWARE\Policies\Microsoft\Edge",
}


def images_policy_status() -> dict:
    """Read-only view of what integrations/windows/images-block.ps1 set."""
    if sys.platform != "win32":
        return {"available": False, "reason": "Windows only"}
    import winreg
    out = {"available": True, "browsers": {}}
    for name, key in POLICY_KEYS.items():
        info = {"images_blocked": False, "strict": False, "private_windows": "allowed",
                "rules": 0}
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key + r"\URLBlocklist") as k:
                i = 0
                values = []
                while True:
                    try:
                        values.append(str(winreg.EnumValue(k, i)[1]))
                        i += 1
                    except OSError:
                        break
                info["rules"] = len(values)
                info["images_blocked"] = "google.com/search?udm=2" in values
                info["strict"] = "encrypted-tbn0.gstatic.com" in values
        except OSError:
            pass
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as k:
                name_ = "InPrivateModeAvailability" if name == "Edge" else "IncognitoModeAvailability"
                val, _ = winreg.QueryValueEx(k, name_)
                if int(val) == 1:
                    info["private_windows"] = "disabled"
        except OSError:
            pass
        out["browsers"][name] = info
    out["guard"] = guard_status()
    return out


def guard_status() -> dict:
    """Dhriti Guard (integrations/windows/dhriti-guard.ps1): numbers only, never names."""
    import os
    import time
    p = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Dhriti Guard" / "status.json"
    if not p.parent.exists():
        return {"installed": False}
    out = {"installed": True, "running": False}
    try:
        st = json.loads(p.read_text(encoding="utf-8"))
        age = int(time.time() - int(st["last_run"]))
    except (OSError, ValueError, KeyError, TypeError):
        return out
    out.update({k: st.get(k) for k in ("live", "list_on", "images_on", "sites", "cooling", "errors")})
    out["age_seconds"] = age
    out["running"] = age < 600 and not st.get("errors")
    return out


def launch_guard_install() -> dict:
    """Start the installer; Windows shows its own approval prompt."""
    if sys.platform != "win32":
        return {"ok": False, "error": "Windows only"}
    import subprocess
    script = images_policy_script().with_name("install-guard.ps1")
    if not script.exists():
        return {"ok": False, "error": f"missing {script}"}
    try:
        subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)],
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError as exc:
        return {"ok": False, "error": str(exc)}
    return {"ok": True, "message": "Windows will ask for administrator approval."}


def images_policy_script() -> Path:
    return Path(__file__).resolve().parents[1] / "integrations" / "windows" / "images-block.ps1"


def launch_images_policy(action: str, level: str = "Images") -> dict:
    """Start the policy script elevated. Windows shows its own UAC prompt;
    nothing changes unless the operator approves it there."""
    if sys.platform != "win32":
        return {"ok": False, "error": "Windows only"}
    if action not in ("Apply", "Remove") or level not in ("Images", "Strict"):
        return {"ok": False, "error": "bad action or level"}
    import subprocess
    script = images_policy_script()
    if not script.exists():
        return {"ok": False, "error": f"missing {script}"}
    # The elevated window stays open so the operator can read the result.
    ps = ("Start-Process powershell -Verb RunAs -ArgumentList "
          f"'-NoProfile','-ExecutionPolicy','Bypass','-Command',"
          f"'& \"{script}\" -Action {action} -Level {level}; Read-Host \"Press Enter to close\"'")
    try:
        subprocess.Popen(["powershell", "-NoProfile", "-Command", ps],
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError as exc:
        return {"ok": False, "error": str(exc)}
    return {"ok": True, "message": "Windows will ask for administrator approval."}


# ---- Typing lock: turning these OFF needs ~250 random words typed exactly, on the tester page only.
LOCKED_OFF = {"image_search_block", "block_list"}
_WORDS = ("beer safety definition language priority article perspective buyer network error director "
          "bonus software meaning attention expression quality location estate weather city breath issue "
          "ratio championship personality reception experience matter reality variation market poet bird "
          "drama design value student philosophy organization setting performance river oven harbor lamp "
          "cabinet orbit mineral ladder pocket fabric census ribbon glacier tunnel compass verdict lantern "
          "anchor thunder velvet monument harvest saddle meadow canvas bracket pillow quarry ember").split()
_CHALLENGES = {}


def new_challenge(feature: str, length: int = 250) -> dict:
    import secrets
    words = []
    while len(" ".join(words)) < length:
        words.append(secrets.choice(_WORDS))
    cid = secrets.token_hex(8)
    import time as _t
    _CHALLENGES[cid] = (feature, " ".join(words), _t.time())
    return {"ok": True, "id": cid, "text": " ".join(words)}


def check_challenge(cid: str, feature: str, typed: str) -> bool:
    import time as _t
    item = _CHALLENGES.pop(cid or "", None)
    if not item or item[0] != feature or _t.time() - item[2] > 900:
        return False
    return " ".join((typed or "").split()) == item[1]
