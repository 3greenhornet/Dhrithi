# False positives and the honest library

Written 2026-12-26, after the hardening pass. State: **the fixes are built
and under regression tests** (`tests/test_false_positives.py`,
`tests/test_hypotheses.py`; the whole suite 1041 passed, 8 skipped).

What happened: Dhriti began interrupting with claims it could not stand behind.

- A Google search for "hello" showed a banner claiming *"You already saved
  5 items on this: Inter 1st Year Maths I (B), 3. The Straight Line"*.
- The ChatGPT sidebar of previous chats was outlined in watch mode as
  something Dhriti "would have blocked".
- Every non-bookmark item in the recall card said "Watch Later Queue",
  including liked videos.
- Videos liked for the creator's effort were relabelled as imports from
  somewhere else, and the operator's own named playlists (Music,
  Entertainment) were not imported at all.

The operator's law for this pass, kept as the section's rule: **Dhriti needs
to earn the right to interrupt before it is given more ways to interrupt.**
No new interrupting feature is to be added while a false positive stands.

## 1. The four reported cases, each with its cause and fix

| # | What the operator saw | Real cause (in the code) | The fix |
|---|---|---|---|
| 1 | "hello" claims a Class 11 Maths video | `ViduraCorpus.search()` matches descriptions too, and the banner fired on ANY non-empty result. The teacher's "hello students" sat in the description. | A **strong-match gate** (`vidura_corpus.py`): the banner asks with `strong=1`, and an item qualifies only when a meaningful query word appears in a **strong field** — the title, the channel, a shelf/subject the sorter learned, or the operator's own domain label. A word found only in a description body is a *maybe*, and a manual search still shows it, marked `match: "weak"`. The banner wording changed from "You already saved N items on this" to **"You saved N related items"**, with the source in brackets and a "+N more" expander. |
| 2 | Punctuation and filler searches behave like subject searches | `search()` fell back to **the newest saved items** whenever the cleaned query was empty. | `meaningful_tokens()` (`vidura_corpus.py`): a query must carry at least one word of 3+ characters that is not a stop-word. `"!!"`, `"???"`, `"the a of to"` return **nothing**, always. |
| 3 | A greeting can reach the blocking judgement | `intent.py check_query()` embedded the query, scored it against the adult/neutral seeds and could ask the online referee — with no notion of "this query has no subject". | **The greeting abstains** (`intent.py`): after the exact paths (block list, the operator's own earlier corrections) decide, a pure greeting or filler ("hello", "hey there hello", "ok") returns *allow* with the reason *"a greeting or filler word, nothing to judge"* — one embed for the query alone, the 43 seed anchors and the referee are never asked. A listed word or a correction still blocks a greeting if the operator says so. |
| 4 | ChatGPT's chat history outlined as "would hide" | `extension/suppress.js` had a rule `ai-sidebar-history` for `nav[aria-label='Chat history']` — a deliberate rule, not a misjudgement. | **The rule is removed**, not made optional: a conversation history is the operator's own work and context, not a recommendation feed. The suggested-follow-ups rule stays (that one *is* a springboard). A test holds the removal (`test_no_sidebar_history_rule_and_the_reason_is_recorded`). |

Two latent bugs found during the pass, fixed with them:

- **The channel line ate the description.** `re.match(r"channel: (.+?)\.?\s*$", …)`
  captured to the end of the line, so a channel parsed as
  "Sri Sir. hello students, welcome back to the class" — the channel shown
  on cards was wrong for every import whose description had no newline
  after the first sentence, and the channel text carried description words
  into the strong fields. Now the channel ends at its first period
  (`vidura_corpus.py _strong_hays`, `vidura_home.py catalogue`).
- **One missing word silenced the whole lexical channel.** The FTS query
  joined tokens with AND; one token the text never saw returned nothing.
  Hybrid search now joins with OR (`vidura_semantic.py _lexical_ranking`).

## 2. The laws this pass wrote down

1. **Unknown is not off-focus, and off-focus is not harmful.** Three
   different judgements, never blurred. A search can be unfamiliar without
   being unsafe; a page can be unrelated to today's work without being a
   distraction; a sidebar can hold old conversations without being a
   springboard.
2. **A description word is not a subject.** Strong claims need strong
   fields; weak matches are shown as maybes to a person who asks, and are
   never announced by an automatic banner.
3. **The source is part of the claim.** "You saved this" without saying
   *where* (Liked videos, Watch Later, Music) is half a claim. Every
   surface now shows the collection.
4. **Exact paths outrank fuzzy ones.** The word list and the operator's
   own corrections decide before any model, and an abstain never overrides
   them.
5. **Fuzzy judgements stay advisory until they earn precision.** The
   model paths keep their watch-mode defaults.

## 3. One video, many collections

Liking something to appreciate the creator, saving it to return later,
and placing it in a named playlist are three different signals, and the
old data model destroyed two of them: `add_item()` deduplicated and
returned the existing record without recording the second membership, and
`backfill_from_playlist_json()` **relabelled** `youtube_watch_later` to
`youtube_liked` — the test even expected it.

The new model (`dhriti/vidura_corpus.py`):

```
collection (id, kind, label)          -- 'Watch Later', 'Liked videos', 'Music', 'Entertainment', ...
item_collection (item_id, collection_id, added_at)
```

- One video, once, with every membership kept: `collections: ["Liked
  videos", "Entertainment"]` on the card, in the browse listing, in the
  search results and in the recall card (`vidura_surface.py` — no more
  blanket "Watch Later Queue").
- `source` keeps the origin of the **first** import and is never rewritten;
  a later import **joins** its collection instead of relabelling.
- A first-run migration turns the old source column into the first
  membership; nothing is lost on upgrade.
- The Library page's From filter filters by **collection**, and a card
  shows every collection the item belongs to (`dashboard/library.js`).
- The counts endpoint reports per-collection numbers; `/api/vidura/search`
  and the semantic search attach `collections` to every item.

## 4. The operator's own playlists, imported

The sync imported only Watch Later (WL) and Liked (LL). `sync_playlist.py`
now also brings in the operator's **named playlists**, each as its own
collection, labelled with the playlist's own title:

- yt-dlp cannot list an account's feed pages, but a **channel's
  `/playlists` tab** works with cookies. The script tries to learn the
  account's channel from the Liked dump; when yt-dlp does not expose it,
  one run with `--channel @yourhandle` teaches it (remembered in
  `sync_state.json`).
- `--playlist URL --name Music` imports one playlist by hand;
  `--playlists-only`, `--no-playlists`, `--liked-only`,
  `--watch-later-only` for the rest. The dashboard's Sync button runs the
  default: WL + Liked + the named playlists when the channel is known.
- Every import prints the collection overview, so the operator can see
  what was joined.

## 5. Retrieval that knows what the sorter learned

Vidura's classifier learns shelves, secondary shelves and subjects
(sumi-e, wood carving, joinery), but the semantic index embedded only
title + 300 characters of description — so a library could *know* a video
was about sumi-e while its search had never heard the word.

- **The index text now includes the sorter's subjects and shelves**
  (`vidura_semantic.py _row_text`), with a **text hash** per embedding so
  an item re-embeds only when its text actually changed.
- **Hybrid search** (`hybrid_search`): lexical (FTS5, OR-joined), structured
  (shelf/subject/domain words) and semantic (vectors) rankings fused by
  **Reciprocal Rank Fusion** — `sum 1/(60 + rank)` — the pattern proven in
  the operator's ICE project. An item found by two channels outranks one
  found by a single channel. Without the sidecar the search still works,
  lexically and structurally; it never raises for that reason. The Vidura
  home search uses it (`/api/vidura/search?mode=hybrid`).
- **MMR for the feed picks** (`mmr_select`): greedy Maximal Marginal
  Relevance over the item vectors — relevance leads, then the picks are
  kept different from each other (materials, styles, makers), and
  diversity never buys irrelevance.

## 6. The home feed is the whole person's library, not four study shelves

The old home feed offered Continue + goals + four random work videos. Now
(`vidura_home.py interest_sections`, `collection_rotation`;
`dashboard/vidura_home.js`):

- **Picked from your interests**: a section per shelf with unstarted
  material — art, music, entertainment, craft, the rest, not only the
  study ones — each section's picks chosen by MMR so a section is not
  five near-identical videos, rotating by a stable daily seed (a different
  handful each day, the same handful all day).
- **Worth returning to**: round-robin across the collections (Liked videos,
  Watch Later, the named playlists), taking the **oldest** unstarted item
  each time — the relaxation video buried under two hundred newer likes,
  found without scrolling.
- Every card shows its collections. Nothing in the feed is offered that
  was not saved by the operator; any future outside suggestion would carry
  its own labelled section and never be presented as saved.

## 7. The regression set

`tests/test_false_positives.py` holds every case above as a test that can
never quietly return:

| Test | What it keeps true |
|---|---|
| `hello` does not claim the Maths video; a manual search keeps both, marked honestly | the strong gate and the weak label |
| `!!`, `???`, `---`, `"the a of to"` return nothing | the meaningful-token gate |
| the greeting list; a greeting abstains without asking the seeds; a meaningful query still gets the full judgement | the abstain and its order (exact paths first) |
| no `ai-sidebar-history` rule, and the reason is written in the code | the sidebar removal |
| two imports make one item with two memberships; Music is its own collection; the source label tells the truth | the collections model |
| `art` finds all four materials through subjects; `sumi-e` by its learned subject; a two-channel hit ranks first; MMR prefers different videos | hybrid retrieval and MMR |
| interest sections cover art, music, entertainment; the oldest liked relaxation video surfaces; the catalogue carries collections and the true channel | the break-time feed |

The bridge routes are tested too (`test_day_plan_and_library.py`):
`/api/vidura/search?strong=1`, the empty punctuation answer, and
`/api/hypotheses` GET/POST.

## 8. What is still open in this direction

- [ ] A run of the real sync on the operator's machine to confirm the
  channel is learned and the named playlists arrive (cannot be tested
  from here: needs the operator's cookies).
- [ ] The semantic index will re-embed once after this change (the text it
  stands for grew); the Library page's "Learning by meaning" line shows
  the progress.
- [ ] Relevance numbers for the banner (how strong is strong) are
  word-level today; a measured threshold on real days can replace them.
- [ ] The Vidura home feed's interest sections have not yet been looked at
  on a real library with real shelves; the three-item minimum per section
  is a first guess.
