/* The menu of every page: five places, the pages of the open one under it, a mark that says whether Dhriti works
   (/api/now/pulse), and Ctrl K to go anywhere, do the usual things or find something. Also window.Dhriti: note(), get(), post(). */
(() => {
  "use strict";
  const PLACES = [
    ["Today", [["/day", "Today"], ["/time", "Where the time went"], ["/timer", "Timer"]]],
    ["Thoughts", [["/thoughts", "What you were on"], ["/map", "Map of weeks"], ["/noticed", "Step by step"], ["/chats", "AI chats"], ["/trail", "Trail"], ["/butler", "Talk to Butler"]]],
    ["Library", [["/vidura", "Videos"], ["/library", "Everything saved"], ["/parked", "Parked"]]],
    ["Goals", [["/goals", "Plan and goals"], ["/word", "Your word"]]],
    ["Settings", [["/tester", "Settings"], ["/now", "At work now"], ["/record", "Record"], ["/data", "Activity & deletion"], ["/guide", "Guide & FAQ"]]],
  ];
  const el = (tag, props, ...kids) => { const { aria = {}, ...p } = props || {}, e = Object.assign(document.createElement(tag), p); for (const k in aria) e.setAttribute("aria-" + k, aria[k]); e.append(...kids.filter((x) => x || x === 0)); return e; };
  const here = location.pathname.replace(/\/+$/, "") || "/dashboard", store = (k, v) => { try { if (v === undefined) return JSON.parse(localStorage.getItem(k)); if (v === null) localStorage.removeItem(k); else localStorage.setItem(k, JSON.stringify(v)); } catch (_) { /* no storage */ } return null; };

  // ---------------------------------------------------------- for every page
  let gone = 0;
  function note(text, undo) {      // a receipt at the bottom; with a way back where there is one
    document.querySelector(".toast.nt")?.remove(); clearTimeout(gone);
    const box = el("div", { className: "toast nt", role: "status" }, el("span", { textContent: text }), undo ? el("button", { type: "button", textContent: "Undo", onclick: async () => { box.remove(); try { await undo(); } catch (e) { note(say(e)); } } }) : null);
    document.body.append(box); gone = setTimeout(() => box.remove(), undo ? 12000 : 5000);
  }
  const say = (e) => (e.name === "TypeError" ? "Dhriti does not answer. Nothing was changed." : e.message[0].toUpperCase() + e.message.slice(1) + (/[.!?]$/.test(e.message) ? "" : "."));
  async function ask(path, opt) {
    const r = await fetch(path, { cache: "no-store", ...opt }), d = await r.json().catch(() => ({}));
    if (!r.ok || d.ok === false) throw Object.assign(new Error(d.error || `Dhriti did not answer (${r.status})`), { status: r.status });
    return d;
  }
  const line = window.BroadcastChannel ? new BroadcastChannel("dhriti") : null, reads = /\/(view|day|days|browse|search|suggest|find|get|pulse|fresh|trail)$/;
  const get = (p) => ask(p), post = async (p, b) => { const d = await ask(p, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(b || {}) }); if (!reads.test(p)) { line?.postMessage("changed"); setTimeout(look, 60); } return d; };

  // what several pages show renews itself wherever it is open: a page names the parts it shows and how to draw them again
  const parts = [], late = new Set(), typing = () => { const a = document.activeElement; return a && /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName) && a.type !== "checkbox" && (a.tagName === "SELECT" || a.value) || document.querySelector("dialog[open]:not(.go)"); };
  const renew = (f) => { if (typing()) late.add(f); else Promise.resolve().then(f).catch(() => {}); };       // never under somebody's typing: afterwards
  document.addEventListener("focusout", () => setTimeout(() => { if (typing()) return; for (const f of late) { late.delete(f); renew(f); } }, 200));
  let marks = null, code = "";
  function compare(m) { const was = marks; marks = m || {}; if (was) for (const [names, f] of parts) if (names.some((n) => was[n] !== marks[n])) renew(f); }
  const onChange = (names, f) => { parts.push([names, f]); };
  if (line) line.onmessage = () => look();

  // ------------------- the painting and the sentence of the hour: one choice, the same on every page
  let fresh = null, pool = [];
  const now = new Date(), nth = Math.floor((now - new Date(now.getFullYear(), 0, 0)) / 864e5), stamp = () => `${fresh ? fresh.day + fresh.part : nth}`;
  // a dark painting is lifted, a light one is not: its brightest patch never gets lighter than white does at .6 (tests/test_fresh.py)
  async function behind(url) {
    if (store("dhriti_behind") === url && store("dhriti_lift")) return;
    let lift = .6;
    try { const im = new Image(); im.src = url; await im.decode(); const c = document.createElement("canvas"); c.width = c.height = 12; const g = c.getContext("2d"); g.imageSmoothingQuality = "high"; g.drawImage(im, 0, 0, 12, 12); const top = Math.max(1, ...g.getImageData(0, 0, 12, 12).data.filter((_, i) => i % 4 !== 3)); lift = Math.round(Math.min(2.4, Math.max(.6, 153 / top)) * 100) / 100; } catch (_) { /* as a light one */ }
    store("dhriti_behind", url); store("dhriti_lift", lift); window.DhritiLook();
  }
  async function art() {          // { now, pool, keep }
    const [f, ours, mine] = await Promise.all([get("/api/fresh").catch(() => null), fetch("/art/paintings.json").then((r) => r.json()).catch(() => []), get("/api/gallery/images").then((d) => d.images || []).catch(() => [])]);
    fresh = f; const pick = store("dhriti_art") || {}, skip = store("dhriti_skip") || {};
    const own = mine.map((x) => ({ id: "mine:" + x.filename, url: x.url, file: x.filename, title: (x.title || x.filename || "").replace(/\.\w+$/, "").replace(/_?\s*\d{9,}\s*$/, "").replace(/_+/g, " ").trim(), by: "" })), kept = ours.map((x) => ({ ...x, url: `/art/${x.id}.jpg`, small: `/art/${x.id}-s.jpg` })), daily = (f && f.all.painting) || [];
    const every = [...daily, ...kept, ...own], turn = pick.from === "mine" && own.length ? own : pick.from === "ours" ? kept : daily.length ? daily : kept; pool = pick.from === "mine" ? turn : pick.from === "ours" ? kept : [...daily, ...own, ...kept];
    const at = turn === daily && f.now.painting ? f.now.painting : turn[(nth * 3 + (f ? f.part : 0)) % turn.length];
    const x = every.find((e) => e.id === pick.keep) || (skip.at === stamp() && every.find((e) => e.id === skip.art)) || at;
    if (x) await behind(x.small || x.url);
    return { now: x, pool, daily, kept, own, keep: pick.keep || "" };
  }
  const SAID = [["Our life is frittered away by detail.", "Henry David Thoreau, Walden"], ["My experience is what I agree to attend to.", "William James, The Principles of Psychology"], ["It is not that we have a short time to live, but that we waste a lot of it.", "Seneca, On the Shortness of Life"]].map(([text, by]) => ({ text, by }));
  function sentences() {          // the person's own take turns with the new ones
    const own = (store("dhriti_quotes_own") || []).map((q) => ({ text: q.text, by: q.author || "" })), daily = (fresh && fresh.all.saying) || [], news = daily.length ? daily : SAID, turn = nth * 3 + (fresh ? fresh.part : 0), skip = store("dhriti_skip") || {}, all = [...news, ...own];
    return { all, now: (skip.at === stamp() && all.find((q) => q.text === skip.said)) || (own.length && turn % 2 ? own[(turn >> 1) % own.length] : (fresh && fresh.now.saying) || news[turn % news.length]) };
  }
  const other = (what) => { const s = store("dhriti_skip") || {}; store("dhriti_skip", { ...(s.at === stamp() ? s : {}), at: stamp(), ...what }); window.dispatchEvent(new Event("dhriti-look")); };       // until the next part of the day
  window.addEventListener("storage", (e) => { if (/^dhriti_(look|art|skip|behind|lift|quote)/.test(e.key || "")) { window.DhritiLook(); if (!/behind|lift/.test(e.key)) window.dispatchEvent(new Event("dhriti-look")); } });
  window.Dhriti = { note, say, get, post, el, store, onChange, art, sentences, other };
  const was = store("dhriti_quotes");              // own sentences typed on the old dashboard are taken over once; its six ready-made ones are not
  if (Array.isArray(was) && !store("dhriti_quotes_own")) { const mine = was.filter((q) => q && q.text && !/^(You have power over|Simplicity is prereq|It is not that we|Deep work is|To work alone|One who has conq)/.test(q.text)); if (mine.length) store("dhriti_quotes_own", mine); store("dhriti_quotes", null); }

  // ------------------------------------------------------------- the menu
  const nav = el("nav", { className: "dn", aria: { label: "Dhriti's pages" } }), mine = PLACES.find(([, pages]) => pages.some(([to]) => to === here));
  const live = el("a", { href: "/now", className: "live" }), dot = el("i"), words = el("span", { textContent: "…" }), tm = el("a", { href: "/timer", className: "tm", hidden: true }); live.append(dot, words);
  nav.append(el("div", { className: "row1" }, el("a", { href: "/dashboard", className: "home", textContent: "Dhriti", title: "Back to the painting" }),
    el("div", { className: "places" }, ...PLACES.map(([name, pages]) => el("a", { href: pages[0][0], className: "place", textContent: name, aria: mine && mine[0] === name ? { current: "true" } : {} }))),
    el("div", { className: "right" }, tm, el("button", { type: "button", onclick: () => openGo(), title: "Go anywhere, or find something" }, "Find", el("kbd", { textContent: "Ctrl K" })), live)));
  if (mine) nav.append(el("div", { className: "row2" }, ...mine[1].map(([to, name]) => el("a", { href: to, textContent: name, aria: to === here ? { current: "page" } : {} }))));
  const bare = document.body.dataset.bare !== undefined;      // the painting and the poem stand alone
  if (!bare) document.body.prepend(nav);
  const old = el("p", { hidden: true, className: "gonebar", role: "status" }); if (bare) document.body.prepend(old); else nav.after(old);
  let well = Date.now();
  const mark = (cls, text, title) => { live.className = "live " + cls; words.textContent = text; live.title = title; };
  async function look() {
    try {
      const r = await fetch("/api/now/pulse", { cache: "no-store" }), d = await r.json();
      if (!r.ok) throw new Error();
      if (code && d.run && d.run !== code && !typing()) return location.reload();      // Dhriti was updated: a page left open never stays the old one
      code = code || d.run; compare(d.marks);
      if (d.trouble.length) mark("bad", d.trouble.length === 1 ? `${d.trouble[0].name}: not working` : `${d.trouble.length} parts are not working`, d.trouble.map((t) => `${t.name}: ${t.why}`).join("\n"));
      else if (d.paused) mark("", "Paused", "Dhriti is paused. Watching goes on.");
      else mark(d.busy.length ? "on busy" : "on", "Working", d.busy.length ? "This moment: " + d.busy.join(", ") : "Everything is working. Open to see what it does.");
      well = Date.now(); old.hidden = true;
    } catch (_) { old.hidden = false; old.textContent = `Dhriti's program is not running. This page stands from ${new Date(well).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })} and renews itself the moment Dhriti is back — it keeps asking every few seconds. To bring it back: the Dhriti icon in the browser's top-right corner — if it is not there, it is behind the puzzle-piece icon, and pinning it once keeps it there — then Repair, which starts the program by itself. No icon at all: double-click Dhriti.bat in the project folder. Nothing was lost.`; mark("gone", "Does not answer", "Dhriti's background program does not answer. Repair (the Dhriti icon in the browser, behind the puzzle piece when not pinned) starts it again by itself; Dhriti.bat does the same from the folder."); }
  }
  (async function again() { if (!document.hidden) await look(); setTimeout(again, 6000); })();
  document.addEventListener("visibilitychange", () => { if (!document.hidden) look(); });

  // ---------------------------------------- the timer runs on, whatever page is open
  const sound = () => (window.DhritiAudio ? Promise.resolve() : new Promise((r) => { const s = el("script", { src: "/audio_synth.js", onload: r, onerror: r }); document.head.append(s); }));
  async function tick() {
    const t = store("dhriti_timer"); tm.hidden = !t || !t.end || here === "/timer"; if (!t || !t.end) return;
    const left = Math.ceil((t.end - Date.now()) / 1000);
    if (left > 0) { tm.textContent = `${t.phase === "break" ? "Break " : ""}${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")}`; return; }
    const next = t.phase === "break" ? "focus" : "break"; store("dhriti_timer", { ...t, end: 0, left: 0, phase: next, over: Date.now() });     // whoever sees it first rings
    if (-left > 600) return;                        // it ran out while no page was open: no bell hours later
    note(t.phase === "break" ? "The break is over." : "The time is over. A break is next."); window.dispatchEvent(new Event("dhriti-timer"));
    await sound(); if (window.DhritiAudio && store("dhriti_bell") !== "silent") window.DhritiAudio.playProceduralAlarm(store("dhriti_bell") || "singing_bowl");
  }
  setInterval(tick, 500); tick();

  // -------------------------------------------------------------- Ctrl K
  const ACTS = [["Start the timer", () => { location.href = "/timer#go"; }], ["Read a poem", () => { location.href = "/poem"; }], ["Back to the painting", () => { location.href = "/dashboard"; }],
    ["Recipe: Observe silently (zero blocking)", async () => { await post("/api/tester/recipe", { id: "silent" }); note("Applied: Observe silently. Undo in Guide → Recipes."); }],
    ["Recipe: Hide floating pill (background keeps running)", async () => { await post("/api/tester/recipe", { id: "hide_pill" }); note("Floating pill hidden. Undo in Guide → Recipes."); }],
    ["Recipe: Maximum privacy (local only)", async () => { await post("/api/tester/recipe", { id: "max_privacy" }); note("Applied: Maximum privacy. Undo in Guide → Recipes."); }],
    ["Open One-Click Recipes", () => { location.href = "/guide#recipes"; }],
    ["Change the look: painting, night, paper", () => { const all = ["painting", "night", "paper"]; try { localStorage.setItem("dhriti_look", all[(all.indexOf(document.documentElement.dataset.look) + 1) % 3]); } catch (_) { /* no storage */ } window.DhritiLook(); }]];
  let box = null, inp, list, items = [], at = 0, turn = 0;
  function paint() { list.replaceChildren(...items.map((x, i) => el("li", { role: "option", id: "go" + i, aria: { selected: String(i === at) }, onclick: () => run(i) }, x.text, el("span", { className: "w", textContent: x.kind })))); inp.setAttribute("aria-activedescendant", items.length ? "go" + at : ""); list.children[at]?.scrollIntoView({ block: "nearest" }); }
  async function run(i) { const x = items[i]; if (!x) return; box.close(); try { await x.fn(); } catch (e) { note(say(e)); } }
  async function sift() {
    const q = inp.value.trim(), low = q.toLowerCase(), n = ++turn, go = (to) => () => { location.href = to; };
    const pages = PLACES.flatMap(([p, all]) => all.map(([to, name]) => ({ text: name === p ? name : `${p}: ${name}`, kind: "page", fn: go(to) }))), acts = ACTS.map(([text, fn]) => ({ text, kind: "do", fn }));
    items = [...pages, ...acts].filter((x) => low.split(/\s+/).every((w) => x.text.toLowerCase().includes(w)));
    if (q.length > 1) items.push({ text: `Find: ${q}`, kind: "everything kept", fn: () => { try { sessionStorage.setItem("dhriti_find", q); } catch (_) { /* no storage */ } location.href = "/find"; } }, { text: `Park: ${q}`, kind: "for later", fn: async () => { await post("/api/focus/park", { text: q, source: "page" }); note("Parked. It waits in Library, Parked."); } }, { text: `Make it a goal today: ${q}`, kind: "goal", fn: async () => { await post("/api/focus/add", { text: q, source: "page" }); note("Added to today's goals."); window.dispatchEvent(new Event("dhriti-goals")); } });
    at = 0; paint();
    if (q.length < 3) return;
    await new Promise((r) => setTimeout(r, 220)); if (n !== turn) return;
    try { const d = await post("/api/find", { q }); if (n !== turn) return; items.push(...d.groups.flatMap((g) => g.hits.slice(0, 3).map((h) => ({ text: h.text.slice(0, 90), kind: g.name, fn: go(h.href) })))); paint(); } catch (_) { /* the pages and actions stand */ }
  }
  function openGo() {
    if (!box) {
      inp = el("input", { type: "text", placeholder: "Where to, or what are you looking for?", autocomplete: "off", role: "combobox", aria: { label: "Go or find", expanded: "true", controls: "golist" } }); list = el("ul", { id: "golist", role: "listbox" });
      box = el("dialog", { className: "go", aria: { label: "Go or find" } }, inp, list, el("p", { className: "w", textContent: "Arrow keys to choose, Enter to go, Esc to close. Press ? on any page for all keys and gestures." }));
      inp.oninput = sift; box.onclick = (e) => { if (e.target === box) box.close(); };
      inp.onkeydown = (e) => { if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); at = (at + (e.key === "ArrowDown" ? 1 : -1) + items.length) % (items.length || 1); paint(); } else if (e.key === "Enter" && !e.isComposing) { e.preventDefault(); run(at); } };
      document.body.append(box);
    }
    if (box.open) return box.close(); inp.value = ""; box.showModal(); sift(); inp.focus();
  }
  document.addEventListener("keydown", (e) => { if ((e.ctrlKey || e.metaKey) && !e.shiftKey && !e.altKey && e.key.toLowerCase() === "k") { e.preventDefault(); openGo(); } });

  // ------------------------------------------ hands and keys, the same on every page
  const KEYS = [["Triple-click", "On the painting: another one, with another sentence. On an empty spot of any page: back to the painting"], ["Esc", "From the painting to Today, from any page back to the painting"], ["1 to 5", "Today, Thoughts, Library, Goals, Settings"], ["Left and right", "On the opening page: the picture before and after. Swiping sideways does the same"], ["Enter", "On the opening page: open Today"], ["Space", "On the timer: start and pause"], ["Ctrl K", "Go anywhere, find, do"], ["Ctrl P", "Park a thought"], ["?", "This list"]];
  let sheet = null;
  function keys() { if (!sheet) { sheet = el("dialog", { className: "go keys", aria: { label: "Keys and gestures" } }, el("h2", { textContent: "Keys and gestures" }), el("dl", {}, ...KEYS.flatMap(([k, t]) => [el("dt", { textContent: k }), el("dd", { textContent: t })])), el("p", { className: "w", textContent: "Esc to close." })); sheet.onclick = (e) => { if (e.target === sheet) sheet.close(); }; document.body.append(sheet); } if (!sheet.open) sheet.showModal(); }
  ACTS.push(["Keys and gestures", keys]); window.Dhriti.keys = keys;
  function park() { const i = el("input", { type: "text", maxLength: 300, placeholder: "What should wait for later?", aria: { label: "Park a thought" } }), d = el("dialog", { className: "go", aria: { label: "Park a thought" } }, i, el("p", { className: "w", textContent: "Enter to park it, Esc to close." })); i.onkeydown = async (e) => { if (e.key !== "Enter" || e.isComposing || !i.value.trim()) return; e.preventDefault(); try { await post("/api/focus/park", { text: i.value.trim(), source: "page" }); d.close(); note("Parked. It waits in Library, Parked."); } catch (x) { note(say(x)); } }; d.onclose = () => d.remove(); document.body.append(d); d.showModal(); i.focus(); }
  const inField = (t) => /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName) || t.isContentEditable;
  document.addEventListener("keydown", (e) => {
    const plain = !e.ctrlKey && !e.metaKey && !e.altKey; if (e.defaultPrevented || document.querySelector("dialog[open]")) return;
    if ((e.ctrlKey || e.metaKey) && !e.shiftKey && !e.altKey && e.key.toLowerCase() === "p") { e.preventDefault(); return park(); }
    if (!plain || inField(e.target)) return;
    if (e.key === "Escape") location.href = here === "/dashboard" ? "/day" : "/dashboard"; else if (e.key === "?") keys(); else if (/^[1-5]$/.test(e.key) && PLACES[e.key - 1]) location.href = PLACES[e.key - 1][1][0][0];
  });
  let taps = [];
  document.addEventListener("click", (e) => {
    const t = e.target, words = [...t.childNodes].some((n) => n.nodeType === 3 && n.data.trim());       // text stays text: three clicks there select it, as everywhere
    if (e.button || t.closest("a, button, input, textarea, select, label, summary, canvas, dialog, svg, [contenteditable]") || (here !== "/dashboard" && words)) { taps = []; return; }
    taps = [...taps, e.timeStamp].filter((x) => e.timeStamp - x <= 600); if (taps.length < 3) return; taps = []; getSelection()?.removeAllRanges();
    if (here === "/dashboard") window.dispatchEvent(new Event("dhriti-others")); else location.href = "/dashboard";
  });

  // ----------------------------- the small print of a page: there, but folded
  const foot = document.querySelector("main > footer");
  if (foot && !foot.dataset.open) { const ps = [...foot.children].filter((x) => !x.querySelector("button") && x.tagName !== "BUTTON"); if (ps.length) { const d = el("details", { className: "about" }, el("summary", { textContent: "About this page" })); foot.prepend(d); d.append(...ps); } }
  nav.querySelector(".places [aria-current]")?.scrollIntoView({ block: "nearest", inline: "center" }); nav.querySelector(".row2 [aria-current]")?.scrollIntoView({ block: "nearest", inline: "center" });

  // ------------------------------------------- what lies behind the page follows the hour
  if (here !== "/dashboard") { art(); window.addEventListener("dhriti-look", art); onChange(["fresh"], art); } setInterval(() => { if (!document.hidden) window.dispatchEvent(new Event("dhriti-look")); }, 600000);
})();
