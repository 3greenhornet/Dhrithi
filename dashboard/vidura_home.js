/* vidura_home.js: the saved videos as a home feed, arranged around today's goals.
 * Only what the operator saved is listed. Videos play here, but a plan that blocks
 * YouTube also blocks them here, and off-focus watching counts towards the same
 * minutes as on YouTube. Every section respects the chosen length. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const mk = (tag, props, ...kids) => {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(props || {})) {
      if (v == null) continue;
      if (k in e && k !== "list") e[k] = v; else e.setAttribute(k, v);
    }
    e.append(...kids.flat().filter((x) => x != null)); return e;
  };
  const api = async (path, body) => {
    const r = await fetch(path, body === undefined ? { cache: "no-store" } : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j.error || "HTTP " + r.status);
    return j;
  };
  const store = { get: (k, d) => { try { const v = localStorage.getItem("vidura." + k); return v === null ? d : JSON.parse(v); } catch (_) { return d; } }, set: (k, v) => { try { localStorage.setItem("vidura." + k, JSON.stringify(v)); } catch (_) {} } };

  // [label, from minutes, to minutes]; to = 0 means no limit
  const LENGTHS = [["Any length", 0, 0], ["Up to 10 min", 0, 10], ["Up to 20", 0, 20], ["Up to 45", 0, 45], ["Up to 1 hour", 0, 60], ["1 to 3 hours", 60, 180], ["Over 3 hours", 180, 0]];
  const WORK = ["coding", "ai", "study", "languages", "career", "science"];
  let shelves = [], sections = [], rotation = [];
  const NONE = "unsorted", topicOf = (v) => v.topic || NONE, shelfName = (t) => shelves.find((s) => s.toLowerCase() === t) || t.replace(/^\w/, (c) => c.toUpperCase());
  const PAGE = 8;
  let info = "", videos = [], byId = new Map(), goals = [], len = store.get("len", [0, 60]), shorts = store.get("shorts", false), turn = 0;
  let shuffleOn = false, shuffleSeed = 0;   // random order is off by default
  const groupsOf = new Map();   // goal -> promise of groups
  function mix(list) {
    if (!shuffleOn || list.length < 2) return list;
    const out = list.slice();
    let s = (shuffleSeed || 1) >>> 0;
    const rnd = () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; };
    for (let i = out.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [out[i], out[j]] = [out[j], out[i]]; }
    return out;
  }

  const live = (v) => v && !v.gone && v.status !== "completed" && v.status !== "archived";
  const started = (v) => v.pos >= 30;   // a video opened by accident is not "in progress"
  const isShort = (v) => v.s > 0 && v.s <= 60;
  const fits = (v) => (shorts || !isShort(v)) && (len[0] || len[1] ? v.s > 0 && v.s >= len[0] * 60 && (!len[1] || v.s <= len[1] * 60) : true);
  const clock = (s) => { const h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60, x = String(Math.floor(s) % 60).padStart(2, "0"); return h ? `${h}:${String(m).padStart(2, "0")}:${x}` : `${m}:${x}`; };
  const goHash = (k, v) => { location.hash = k ? k + "=" + encodeURIComponent(v) : ""; };

  let toastT = 0;
  function toast(text, undo) {
    const t = $("toast"); clearTimeout(toastT);
    t.replaceChildren(mk("span", { textContent: text }), undo ? mk("button", { type: "button", textContent: "Undo", onclick: () => { t.hidden = true; undo(); } }) : null || "");
    t.hidden = false; toastT = setTimeout(() => { t.hidden = true; }, 6000);
  }
  const failed = (e) => toast("Not saved: " + e.message);
  async function setStatus(v, status, said) {
    const old = v.status;
    try { await api("/api/vidura/item", { item_id: v.id, status }); } catch (e) { return failed(e); }
    v.status = status; render();
    if (said) toast(said, () => setStatus(v, old));
  }

  // ---------------------------------------------------------------- cards
  function card(v, goal) {
    const img = mk("img", { loading: "lazy", alt: "", src: `https://i.ytimg.com/vi/${v.yt}/mqdefault.jpg` });
    const box = mk("article", { className: "card" });
    // YouTube answers with a 120 px grey picture when a video no longer exists
    img.onload = () => { if (img.naturalWidth === 120) { v.gone = true; box.remove(); } };
    const label = `${v.title}${v.s ? ", " + clock(v.s) : ""}`;
    // where the video really lives: Liked, Watch Later, a named playlist —
    // said on the card, never guessed
    const from = (v.colls && v.colls.length) ? mk("span", { className: "from-list", textContent: v.colls.join(" · "), title: "In your " + v.colls.join(", ") }) : null;
    box.append(
      mk("button", { type: "button", className: "shot", "aria-label": "Play " + label, onclick: () => play(v, goal) }, img,
        mk("span", { className: "len", textContent: started(v) && v.s ? `${clock(v.pos)} of ${clock(v.s)}` : v.s ? clock(v.s) : "length unknown" }),
        started(v) && v.s ? mk("span", { className: "done", style: `width:${Math.min(100, (v.pos / v.s) * 100)}%` }) : null),
      mk("h3", {}, mk("a", { href: "https://www.youtube.com/watch?v=" + v.yt, textContent: v.title, title: v.title, onclick: (e) => { if (e.ctrlKey || e.metaKey || e.shiftKey) return; e.preventDefault(); play(v, goal); } })),
      v.channel ? mk("button", { type: "button", className: "who", textContent: v.channel, title: "All saved videos from " + v.channel, onclick: () => goHash("channel", v.channel) }) : "",
      from,
      mk("div", { className: "acts" },
        mk("button", { type: "button", className: "link", textContent: "Watched", onclick: () => setStatus(v, "completed", "Marked as watched.") }),
        goal ? mk("button", { type: "button", className: "link", textContent: "Not for this goal", onclick: () => reject(v, goal) })
          : mk("button", { type: "button", className: "link", textContent: "Hide", onclick: () => setStatus(v, "archived", "Hidden from the feed.") }), shelfOf(v)));
    return box;
  }
  // The shelf of a video: slanted while it is a guess, and changed on the spot. What you choose stays, and others of its kind follow.
  const guessed = (v) => v.by !== "groq" && v.by !== "you" && topicOf(v) !== NONE;
  function shelfOf(v) {
    const b = mk("button", { type: "button", className: "link shelf" + (guessed(v) ? " guess" : ""), textContent: shelfName(topicOf(v)) + (guessed(v) ? "?" : ""), title: v.by === "you" ? "You put it here. Press to move it." : guessed(v) ? "A guess from the title. Press to move it." : "Press to move it." });
    b.onclick = () => {
      const s = mk("select", { "aria-label": "Shelf for " + v.title }, ...[...new Set([...shelves, shelfName(topicOf(v))])].map((x) => mk("option", { value: x.toLowerCase(), textContent: x, selected: x.toLowerCase() === topicOf(v) })));
      s.onchange = async () => {
        const was = topicOf(v);
        const put = async (to) => { try { await api("/api/vidura/item", { item_id: v.id, domain: to }); } catch (e) { failed(e); return false; } v.topic = to; v.by = "you"; v.second = ""; return true; };
        if (await put(s.value)) { s.replaceWith(shelfOf(v)); toast("Moved to " + shelfName(v.topic) + ".", async () => { if (await put(was)) render(); }); }
      };
      s.onblur = () => { if (s.isConnected && topicOf(v) === s.value) s.replaceWith(shelfOf(v)); };
      b.replaceWith(s); s.focus();
    };
    return b;
  }
  async function reject(v, goal, undo) {
    try { await api("/api/vidura/home/reject", { goal, item_id: v.id, undo: !!undo }); } catch (e) { return failed(e); }
    groupsOf.delete(goal); render();
    if (!undo) toast("Removed from this goal.", () => reject(v, goal, true));
  }
  function grid(list, goal, first = PAGE) {
    const g = mk("div", { className: "grid" }), wrap = mk("div", {}, g);
    let n = 0;
    const more = mk("button", { type: "button", className: "btn more", onclick: () => add(24) });
    const add = (k) => { g.append(...list.slice(n, n + k).map((v) => card(v, goal))); n += k; more.textContent = `Show more (${list.length - n} left)`; more.hidden = n >= list.length; };
    add(first); wrap.append(more); return wrap;
  }
  const head = (title, note) => mk("div", { className: "sec-head" }, mk("h2", { textContent: title }), note ? mk("p", { className: "note", textContent: note }) : null);
  const setLen = (l) => { len = l; store.set("len", l); render(); };
  function lengthNote(all, shown) {   // never hide something without saying so
    const n = all.length - shown.length;
    return n > 0 ? mk("button", { type: "button", className: "link", textContent: `${n} more of another length: show all`, onclick: () => { if (all.some(isShort)) { shorts = true; store.set("shorts", true); } setLen([0, 0]); } }) : null;
  }
  const ytSearch = (goal) => mk("a", { className: "btn", target: "_blank", rel: "noopener", href: "https://www.youtube.com/results?search_query=" + encodeURIComponent(goal), textContent: "Search YouTube for " + goal });

  // ---------------------------------------------------------------- goals
  const goalData = (goal) => { if (!groupsOf.has(goal)) groupsOf.set(goal, api("/api/vidura/home/goal", { goal }).catch((e) => ({ error: e.message, groups: [] }))); return groupsOf.get(goal); };
  const picked = new Map();   // goal -> chosen sub-topic
  function goalSection(goal) {
    const sec = mk("section", { className: "sec" }, head(goal, "Sorting your saved videos…"), mk("div", { className: "grid" }, ...Array.from({ length: 4 }, () => mk("div", { className: "ghost" }))));
    const mine = turn;
    goalData(goal).then((d) => {
      if (mine !== turn) return;
      if (d.error) {
        groupsOf.delete(goal);
        return sec.replaceChildren(head(goal), mk("div", { className: "empty" }, mk("p", { textContent: /not indexed/.test(d.error) ? "No videos are saved yet, so there is nothing to sort. How to add some stands below." : "Could not sort this goal: " + d.error }), mk("button", { type: "button", className: "btn", textContent: "Try again", onclick: render })));
      }
      const groups = d.groups.map((g) => ({ name: g.name, all: g.ids.map((i) => byId.get(i)).filter((v) => live(v) && !started(v)) })).filter((g) => g.all.length);
      const all = groups.flatMap((g) => g.all), shown = all.filter(fits);
      if (!all.length) return sec.replaceChildren(head(goal), mk("div", { className: "empty" }, mk("p", { textContent: groups.length || !d.groups.length ? "No saved videos fit this goal." : "Everything that fits this goal is watched or under Continue." }), ytSearch(goal)));
      const parts = [head(goal, `${shown.length} of ${all.length} saved videos` + (d.by === "local" ? " · closest matches only, the online check did not answer" : ""))];
      const open = groups.map((g) => ({ ...g, fit: g.all.filter(fits) })).filter((g) => g.fit.length);
      const cur = open.find((g) => g.name === picked.get(goal));
      if (open.length > 1 && shown.length > 6) {
        const pill = (name, n, on) => mk("button", { type: "button", className: "chip", "aria-pressed": String(on), onclick: () => { picked.set(goal, name); render(true); } }, name || "All", " ", mk("small", { textContent: n }));
        parts.push(mk("div", { className: "chips subs", role: "group", "aria-label": "Parts of " + goal }, pill("", shown.length, !cur), ...open.map((g) => pill(g.name, g.fit.length, g === cur))));
      }
      if (shown.length) parts.push(grid(mix(cur ? cur.fit : shown), goal));
      else parts.push(mk("div", { className: "empty" }, mk("p", { textContent: "None of them have this length." })));
      const foot = mk("div", { className: "acts more" }, lengthNote(all, shown), all.length < 6 ? ytSearch(goal) : null);
      if (foot.childNodes.length) parts.push(foot);
      sec.replaceChildren(...parts);
    });
    return sec;
  }

  // ---------------------------------------------------------------- views
  // A different handful each day, the same all day: no endless reshuffling.
  function home() {
    const out = [];
    const cont = mix(videos.filter((v) => live(v) && started(v)).sort((a, b) => b.seen_at - a.seen_at));
    if (cont.length) out.push(mk("section", { className: "sec" }, head("Continue"), grid(cont, "", 4)));
    if (!goals.length) out.push(mk("div", { className: "empty sec" }, mk("p", { textContent: "No goals today. Add one above, for example “percentages for aptitude”, and your saved videos are sorted for it." })));
    for (const g of goals) out.push(goalSection(g.text));
    // Picked from your interests: every shelf with unstarted material gets
    // a section — art, music, entertainment and the rest, not only the
    // study ones; a different handful each day, chosen to differ from each
    // other (no five near-identical videos).
    for (const s of sections) {
      const list = mix((s.ids || []).map((i) => byId.get(i)).filter((v) => v && live(v) && fits(v)));
      if (list.length >= 3) out.push(mk("section", { className: "sec" }, head(shelfName(s.topic), shuffleOn ? "Shuffled from what you saved" : "From what you saved, picked to differ"), grid(list, "")));
    }
    // Worth returning to: the oldest unstarted item of each collection,
    // round-robin — the relaxation video buried under two hundred newer
    // likes, without scrolling for it.
    const back = mix((rotation || []).map((r) => byId.get(r.id)).filter((v) => v && live(v) && fits(v)));
    if (back.length) out.push(mk("section", { className: "sec" }, head("Worth returning to", "The oldest thing waiting in each of your lists"), grid(back, "")));
    const n = new Map(); for (const v of videos) if (live(v) && fits(v)) n.set(topicOf(v), (n.get(topicOf(v)) || 0) + 1);
    const chip = (t) => mk("button", { type: "button", className: "chip", onclick: () => goHash("topic", t) }, shelfName(t) + " ", mk("small", { textContent: n.get(t) }));
    const names = [...n.keys()].sort((a, b) => n.get(b) - n.get(a));
    if (!videos.length) { out.push(mk("section", { className: "sec" }, head("No videos saved yet"), mk("div", { className: "empty" }, mk("p", { textContent: "What you put in Watch Later or like on YouTube comes here: press Sync videos below." }), mk("button", { type: "button", className: "btn", textContent: "Sync videos", onclick: async (e) => { const b = e.target; b.disabled = true; b.textContent = "Syncing…"; try { await api("/api/vidura/sync", {}); toast("Looking for newly saved videos. Check At work now for progress."); } catch (err) { failed(err); } finally { b.disabled = false; b.textContent = "Sync videos"; } } })))); return out; }
    const syncBtn = mk("button", {
      type: "button", className: "chip", textContent: "Sync videos",
      title: "Look for newly saved YouTube Watch Later & liked videos",
      onclick: async (e) => {
        const b = e.target;
        b.disabled = true;
        b.textContent = "Syncing…";
        try {
          await api("/api/vidura/sync", {});
          toast("Sync started — newly saved videos will appear here when finished.");
        } catch (err) {
          failed(err);
        } finally {
          b.disabled = false;
          b.textContent = "Sync videos";
        }
      },
    });
    const shelfHead = head("Browse by shelf", info);
    shelfHead.append(syncBtn);
    out.unshift(mk("section", { className: "sec" }, shelfHead,
      mk("div", { className: "chips subs" }, ...names.filter((t) => WORK.includes(t)).map(chip)), mk("div", { className: "chips" }, ...names.filter((t) => !WORK.includes(t) && t !== NONE).map(chip), ...names.filter((t) => t === NONE).map(chip))));
    // Combined home feed: every live unstarted video across all tags and collections in one stream.
    // Shuffle (off by default) mixes the entire combined feed; Reshuffle draws a fresh order.
    const allLive = mix(videos.filter((v) => live(v) && !started(v) && fits(v)));
    if (allLive.length) {
      out.push(mk("section", { className: "sec" },
        head("All saved", shuffleOn ? `${allLive.length} videos · shuffled across all tags` : `${allLive.length} videos · all tags combined`),
        grid(allLive, "", 12)));
    }
    return out;
  }
  // One shelf: the groups in it are the subjects its own videos share, so they grow and go with what is saved.
  function shelfView(t, sub) {
    const all = videos.filter((x) => live(x) && (topicOf(x) === t || x.second === t)).sort((a, b) => (topicOf(b) === t) - (topicOf(a) === t)), n = new Map();
    for (const v of all.filter(fits)) for (const s of new Set(v.subjects.map((x) => x.toLowerCase()))) if (s !== t) n.set(s, (n.get(s) || 0) + 1);
    const names = [...n].filter(([, k]) => k >= 3 && k < all.length * 0.9).sort((a, b) => b[1] - a[1]).slice(0, 24), said = new Map(all.flatMap((v) => v.subjects.map((s) => [s.toLowerCase(), s])));
    const sure = all.filter((v) => !guessed(v)), maybe = all.filter(guessed);
    const view = listView(shelfName(t) + (sub ? ": " + (said.get(sub) || sub) : ""), sub ? all.filter((v) => v.subjects.some((s) => s.toLowerCase() === sub)) : t === NONE ? all : sure);
    // a guess from the title alone never stands between the sorted ones
    if (!sub && t !== NONE && maybe.some(fits)) view[0].append(mk("div", { className: "sec" }, head("Perhaps here too", "Not read yet: guessed from the title"), grid(maybe.filter(fits), "", PAGE)));
    if (names.length) view[0].querySelector(".sec-head").after(mk("div", { className: "chips subs", role: "group", "aria-label": "Groups in " + shelfName(t) },
      mk("button", { type: "button", className: "chip", "aria-pressed": String(!sub), textContent: "All", onclick: () => goHash("topic", t) }),
      ...names.map(([s, k]) => mk("button", { type: "button", className: "chip", "aria-pressed": String(s === sub), onclick: () => goHash("topic", t + "|" + s) }, said.get(s) + " ", mk("small", { textContent: k })))));
    return view;
  }
  function listView(title, all) {
    const shown = mix(all.filter(fits));
    const h = head(title, `${shown.length} videos`);
    const shuf = mk("button", {
      type: "button", className: "chip tool-btn", "aria-pressed": String(shuffleOn),
      textContent: shuffleOn ? "⇄ Shuffle mode: on" : "⇄ Shuffle mode: off",
      title: "Turn random order mode on or off inside this shelf",
      onclick: () => {
        shuffleOn = !shuffleOn;
        if (shuffleOn) shuffleSeed = Math.floor(Math.random() * 0xffffffff) || 1;
        render(true);
        toast(shuffleOn ? "Shuffle mode on — press Reshuffle for a new order." : "Shuffle mode off — back to usual order.");
      },
    });
    const reshuf = mk("button", {
      type: "button", className: "chip tool-btn",
      textContent: shuffleOn ? "↻ Reshuffle" : "↻ Shuffle now",
      title: "Pick a fresh random order inside this shelf",
      onclick: () => {
        shuffleOn = true;
        shuffleSeed = Math.floor(Math.random() * 0xffffffff) || 1;
        render(true);
        toast("Reshuffled.");
      },
    });
    h.append(mk("div", { className: "feed-tools" }, shuf, reshuf));
    return [mk("section", { className: "sec" }, mk("a", { className: "plain", href: "#", textContent: "Back to the feed" }), h,
      shown.length ? grid(shown, "", 24) : mk("div", { className: "empty" }, mk("p", { textContent: "Nothing of this length." })), mk("div", { className: "acts more" }, lengthNote(all, shown)))];
  }
  async function searchView(q) {
    const low = q.toLowerCase(), words = videos.filter((v) => live(v) && (v.title + " " + v.channel + " " + v.subjects.join(" ")).toLowerCase().includes(low));
    let near = [], note = "";
    try { near = (await api("/api/vidura/semantic/search?k=60&q=" + encodeURIComponent(q))).items.filter((i) => i.score >= 0.55).map((i) => byId.get(i.id)).filter(live); }
    catch (_) { note = " (exact words only: the local model is not running)"; }
    return listView(`Results for “${q}”${note}`, [...new Set([...words, ...near])]);
  }
  // Pure YouTube-style mixed home feed (#all): one clean 4-column grid mixing every video
  // across Liked, Watch Later, and all named playlists — zero sections, zero recommendations.
  function allFeedView() {
    const n = new Map();
    for (const v of videos) if (live(v) && fits(v)) n.set(topicOf(v), (n.get(topicOf(v)) || 0) + 1);
    const names = [...n.keys()].sort((a, b) => n.get(b) - n.get(a));
    const chip = (label, href, on) => mk("a", { className: "chip", href, "aria-pressed": String(!!on), textContent: label });
    const bar = mk("div", { className: "chips subs", role: "navigation", "aria-label": "Filter your saved feed" },
      chip("All", "#all", true),
      ...names.map((t) => chip(shelfName(t), "#topic=" + encodeURIComponent(t), false)),
      chip("Shelves view", "#", false),
    );
    const pool = videos.filter((v) => live(v) && fits(v));
    // Always shuffle inside the #all Mix feed so it feels like a fresh real home feed
    const out = pool.slice();
    let s = (shuffleSeed || Math.floor(Date.now() / 60000) || 1) >>> 0;
    const rnd = () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; };
    for (let i = out.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [out[i], out[j]] = [out[j], out[i]]; }
    return [mk("section", { className: "sec" }, bar,
      head("Your saved feed", `${out.length} videos mixed across Liked, Watch Later & playlists · press Reshuffle for a new mix`),
      out.length ? grid(out, "", 24) : mk("div", { className: "empty" }, mk("p", { textContent: "Nothing of this length." })))];
  }
  async function render(keepScroll) {
    const mine = ++turn, y = scrollY;
    $("lengths").replaceChildren(...LENGTHS.map(([t, a, b]) => mk("button", { type: "button", className: "chip", "aria-pressed": String(len[0] === a && len[1] === b), textContent: t, onclick: () => { $("mins").value = ""; setLen([a, b]); } })));
    $("shorts").checked = shorts;
    $("shuffle").setAttribute("aria-pressed", String(shuffleOn));
    $("shuffle").textContent = shuffleOn ? "⇄ Shuffle mode: on" : "⇄ Shuffle mode: off";
    const [k, raw] = location.hash.slice(1).split(/=(.*)/s); let v = ""; try { v = decodeURIComponent(raw || ""); } catch (_) {}
    const onAll = k === "all";
    $("reload").textContent = (shuffleOn || onAll) ? "↻ Reshuffle" : "↻ Reload";
    if ($("mixfeed")) {
      $("mixfeed").setAttribute("aria-pressed", String(onAll));
      $("mixfeed").href = onAll ? "#" : "#all";
      $("mixfeed").textContent = onAll ? "Back to shelves" : "All feed";
    }
    if (!LENGTHS.some(([, a, b]) => len[0] === a && len[1] === b)) $("mins").value = len[1];
    $("goals").replaceChildren(...goals.map((g) => mk("span", { className: "goal" }, mk("button", { type: "button", textContent: g.text, title: "Go to this goal", onclick: () => { if (location.hash) goHash(); setTimeout(() => [...document.querySelectorAll(".sec h2")].find((h) => h.textContent === g.text)?.scrollIntoView({ block: "center" }), 50); } }),
      g.id ? mk("button", { type: "button", textContent: "✕", "aria-label": "Remove goal " + g.text, onclick: async () => { try { await api("/api/focus/remove", { id: g.id, source: "vidura" }); await loadGoals(); } catch (e) { failed(e); } } }) : null)));
    if (k !== "q") $("q").value = "";
    const view = onAll ? allFeedView()
      : k === "topic" ? shelfView(...v.split("|"))
      : k === "channel" ? listView(v, videos.filter((x) => live(x) && x.channel === v))
      : k === "q" && v ? ($("q").value = v, await searchView(v)) : home();
    if (mine !== turn) return;
    $("feed").replaceChildren(...view);
    if (keepScroll !== false) scrollTo(0, y);
  }

  // --------------------------------------------------------------- player
  let now = null;   // { v, t, saved, frame }
  let asked = 0;
  async function play(v, goal) {
    const mine = ++asked;
    const may = await api("/api/vidura/home/may_play", {}).catch(() => ({}));
    if (mine !== asked) return;
    if (may.blocked) {
      const till = may.until ? " until " + new Date(may.until).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }) : "";
      return toast(`Not played: today's sealed plan blocks YouTube${till}. Change it in today's plan, or pause Dhriti.`);
    }
    // Emit one clean provenance event so Trail/Discovery/drift_sprt know this was deliberately
    // chosen from Vidura (never tracks /settings, /goals, or browsing the feed itself).
    const hKey = location.hash.slice(1).split("=")[0];
    const fromView = hKey === "all" ? "all_feed" : hKey === "topic" ? "shelf" : hKey === "q" ? "search" : goal ? "goal" : "home";
    api("/api/vidura/play", {
      yt: v.yt, title: v.title || "", channel: v.channel || "",
      shelf: topicOf(v), from_view: fromView, goal: goal || "",
      url: `https://www.youtube.com/watch?v=${v.yt}`,
    }).catch(() => {});
    const start = started(v) && (!v.s || v.pos < v.s - 20) ? v.pos : 0;
    const frame = mk("iframe", { allow: "autoplay; encrypted-media; fullscreen; picture-in-picture", allowFullscreen: true, title: v.title, referrerPolicy: "strict-origin-when-cross-origin",
      src: `https://www.youtube-nocookie.com/embed/${v.yt}?autoplay=1&rel=0&enablejsapi=1&start=${start}&origin=${encodeURIComponent(location.origin)}` });
    now = { v, goal, t: start, saved: start, frame, played: 0, check: may.watch_check };
    frame.onload = () => frame.contentWindow.postMessage(JSON.stringify({ event: "listening", id: 1, channel: "widget" }), "*");
    $("p-frame").replaceChildren(frame);
    $("p-title").textContent = v.title;
    $("p-meta").textContent = [v.channel, v.s ? clock(v.s) : ""].filter(Boolean).join(" · ");
    $("p-msg").textContent = start ? `Continues from ${clock(start)}.` : "";
    const shut = () => $("player").close();
    $("p-acts").replaceChildren(
      mk("button", { type: "button", className: "btn", textContent: "Watched", onclick: () => { now = null; shut(); setStatus(v, "completed", "Marked as watched."); } }),
      goal ? mk("button", { type: "button", className: "btn", textContent: "Not for this goal", onclick: () => { shut(); reject(v, goal); } }) : "",
      mk("a", { className: "btn", target: "_blank", rel: "noopener", href: `https://www.youtube.com/watch?v=${v.yt}${start ? "&t=" + start + "s" : ""}`, textContent: "Open on YouTube", onclick: () => setTimeout(shut, 0) }),
      mk("button", { type: "button", className: "btn", textContent: "Close", onclick: shut }));
    if (!$("player").open) $("player").showModal();
  }
  function save() {
    if (!now || Math.abs(now.t - now.saved) < 5) return;
    const { v } = now, s = Math.floor(now.t); now.saved = now.t; v.pos = s; v.seen_at = Date.now() / 1000;
    api("/api/vidura/home/progress", { item_id: v.id, seconds: s }).catch(() => { $("p-msg").textContent = "Your place is not being saved: Dhriti did not answer."; });
  }
  // Videos opened from a goal are on focus. The rest is judged like watching on YouTube.
  async function count() {
    if (!now || now.goal || now.played < 20 || !now.check || now.check === "off") return;
    const me = now, seconds = Math.round(me.played); me.played = 0;
    const r = await api("/api/focus/judge", { text: me.v.title + (me.v.channel ? " — channel: " + me.v.channel : ""), title: me.v.title, kind: "youtube", surface: "youtube", seconds, source: "vidura", in_vidura: true, origin: "vidura" }).catch(() => null);
    if (now !== me || !r || r.action !== "remind" || !["on", "always"].includes(me.check)) return;
    me.frame.contentWindow.postMessage(JSON.stringify({ event: "command", func: "pauseVideo", args: [] }), "*");
    const again = () => me.frame.contentWindow.postMessage(JSON.stringify({ event: "command", func: "playVideo", args: [] }), "*");
    const act = (label, path, body) => mk("button", { type: "button", className: "btn", textContent: label, onclick: async (e) => {
      try { await api(path, body); } catch (err) { $("p-msg").textContent = err.message; return; }
      e.target.parentNode.remove(); $("p-msg").textContent = ""; again();
    } });
    $("p-msg").textContent = `Paused: ${r.tracker.off_since_grant_min} minutes of videos outside today's goals (your limit is ${r.tracker.limit_min}). ${r.why || ""}`;
    if (!$("p-acts").querySelector(".offf")) $("p-acts").prepend(mk("div", { className: "acts offf" },
      act("10 more minutes", "/api/focus/grant", { surface: "youtube", minutes: 10, source: "vidura" }),
      act("This is on focus", "/api/focus/correct", { text_sha256: r.text_sha256, on_focus: true, source: "vidura" })));
  }
  addEventListener("message", (e) => {
    if (!now || e.source !== now.frame.contentWindow || !/^https:\/\/www\.youtube(-nocookie)?\.com$/.test(e.origin)) return;
    let d; try { d = JSON.parse(e.data); } catch (_) { return; }
    if (d.event === "onError") {
      const code = d.info;
      const why = (code === 101 || code === 150)
        ? `Embedding is disabled by the uploader/label (YouTube error ${code}).`
        : code === 153
        ? "YouTube rejected the embed configuration (error 153 — often referrer/Shields blocking localhost)."
        : code === 100
        ? "This video was removed or made private (YouTube error 100)."
        : code != null
        ? `YouTube returned error ${code}.`
        : "YouTube does not let this video play here.";
      $("p-msg").textContent = `${why} Use Open on YouTube.`;
      return;
    }
    if (d.info && typeof d.info.currentTime === "number") { const step = d.info.currentTime - now.t; if (step > 0 && step < 5) now.played += step; now.t = d.info.currentTime; count(); if (now.t - now.saved >= 15) save(); }
    if (d.info && d.info.playerState === 0) $("p-msg").textContent = "The video has ended.";
  });
  $("player").addEventListener("close", () => { const was = now; save(); now = null; $("p-frame").replaceChildren(); if (was) render(); });
  $("player").addEventListener("click", (e) => { if (e.target === $("player")) $("player").close(); });
  addEventListener("pagehide", save);

  // --------------------------------------------------------------- wiring
  async function loadGoals() { goals = (await api("/api/vidura/home")).goals; render(); }
  $("search").addEventListener("submit", (e) => { e.preventDefault(); const q = $("q").value.trim(); goHash(q ? "q" : "", q); });
  $("q").addEventListener("search", () => { if (!$("q").value && location.hash.startsWith("#q=")) goHash(); });
  $("have").addEventListener("submit", (e) => { e.preventDefault(); const m = Number($("mins").value); if (m >= 1) setLen([0, Math.round(m)]); });
  $("mins").addEventListener("change", () => { const m = Number($("mins").value); if (m >= 1 && m !== len[1]) setLen([0, Math.round(m)]); });
  $("shorts").addEventListener("change", (e) => { shorts = e.target.checked; store.set("shorts", shorts); render(); });
  $("shuffle").addEventListener("click", () => {
    shuffleOn = !shuffleOn;
    if (shuffleOn) shuffleSeed = Math.floor(Math.random() * 0xffffffff) || 1;
    render(false);
    toast(shuffleOn ? "Shuffle on. Press Reshuffle for a new order." : "Shuffle off. Back to the usual order.");
  });
  $("reload").addEventListener("click", async () => {
    if (shuffleOn || location.hash === "#all") shuffleSeed = Math.floor(Math.random() * 0xffffffff) || 1;
    groupsOf.clear();
    try {
      const d = await api("/api/vidura/home");
      info = [d.last_saved ? "Last synced " + new Date(d.last_saved).toLocaleDateString([], { day: "numeric", month: "long" }) : "", d.hidden ? d.hidden + " hidden by your block list" : "", sorting(d.videos)].filter(Boolean).join(" · ");
      shelves = d.shelves; videos = d.videos; byId = new Map(videos.map((v) => [v.id, v])); goals = d.goals;
      sections = d.sections || sections; rotation = d.rotation || rotation;
      render(false);
      toast(shuffleOn ? "Reshuffled." : "Feed reloaded.");
    } catch (e) { failed(e); }
  });
  $("add-goal").addEventListener("submit", async (e) => {
    e.preventDefault(); const t = $("goal").value.trim(); if (!t) return;
    try { await api("/api/focus/add", { text: t, source: "vidura" }); $("goal").value = ""; if (location.hash) goHash(); await loadGoals(); } catch (err) { failed(err); }
  });
  addEventListener("hashchange", () => { render(false); scrollTo(0, 0); });
  // goals changed in the popup or on the tester page show up when you come back
  const again = async () => {
    if (now) return;
    try { const g = (await api("/api/vidura/home")).goals; if (JSON.stringify(g) !== JSON.stringify(goals)) { goals = g; render(); } } catch (_) {}
  };
  document.addEventListener("visibilitychange", () => { if (!document.hidden) again(); }); window.Dhriti.onChange(["goals", "plan"], again);
  function sorting(all) {      // how far it is, and what is only a guess: said where the shelves stand
    const done = all.filter((v) => v.by === "groq" || v.by === "you").length;
    return !all.length ? "" : done >= all.length * 0.98 ? "sorted by what the makers say about them" : `${done} of ${all.length} sorted so far; the others are read one after the other`;
  }
  api("/api/vidura/home").then((d) => {
    info = [d.last_saved ? "Last synced " + new Date(d.last_saved).toLocaleDateString([], { day: "numeric", month: "long" }) : "", d.hidden ? d.hidden + " hidden by your block list" : "", sorting(d.videos)].filter(Boolean).join(" · ");
    shelves = d.shelves; videos = d.videos; byId = new Map(videos.map((v) => [v.id, v])); goals = d.goals;
    sections = d.sections || []; rotation = d.rotation || [];
    return render(); })
    .catch((e) => $("feed").replaceChildren(mk("div", { className: "empty" }, mk("p", { textContent: "Your library could not be loaded: " + e.message }), mk("button", { type: "button", className: "btn", textContent: "Try again", onclick: () => location.reload() }))));
})();
