/* The menu of every page: five places, the pages of the open one under it, a mark that says whether Dhriti works
   (/api/now/pulse), and Ctrl K to go anywhere, do the usual things or find something. Also window.Dhriti: note(), get(), post(). */
(() => {
  "use strict";
  const PLACES = [
    ["Today", [["/day", "Today"], ["/time", "Where the time went"], ["/timer", "Timer"]]],
    ["Thoughts", [["/thoughts", "The day's tree"], ["/map", "Map of weeks"], ["/noticed", "Step by step"], ["/chats", "AI chats"], ["/trail", "Trail"]]],
    ["Library", [["/vidura", "Videos"], ["/library", "Everything saved"], ["/parked", "Parked"]]],
    ["Goals", [["/goals", "Plan and goals"], ["/word", "Your word"]]],
    ["Settings", [["/tester", "Settings"], ["/now", "At work now"], ["/record", "Record"]]],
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
  const get = (p) => ask(p), post = (p, b) => ask(p, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(b || {}) });
  window.Dhriti = { note, say, get, post, el, store };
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
      if (d.trouble.length) mark("bad", d.trouble.length === 1 ? `${d.trouble[0].name}: not working` : `${d.trouble.length} parts are not working`, d.trouble.map((t) => `${t.name}: ${t.why}`).join("\n"));
      else if (d.paused) mark("", "Paused", "Dhriti is paused. Watching goes on.");
      else mark(d.busy.length ? "on busy" : "on", "Working", d.busy.length ? "This moment: " + d.busy.join(", ") : "Everything is working. Open to see what it does.");
      well = Date.now(); old.hidden = true;
    } catch (_) { old.hidden = false; old.textContent = `Dhriti does not answer. What stands on this page is from ${new Date(well).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })} and does not renew itself until it is back. After an update that takes about a minute; otherwise press the Dhriti icon in the browser, then Repair.`; mark("gone", "Does not answer", "Dhriti's background program does not answer. After an update it needs about a minute."); }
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
    ["Change between night and paper", () => { const p = document.documentElement.dataset.look === "paper"; if (p) delete document.documentElement.dataset.look; else document.documentElement.dataset.look = "paper"; try { localStorage.setItem("dhriti_look", p ? "night" : "paper"); } catch (_) { /* no storage */ } }]];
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
      box = el("dialog", { className: "go", aria: { label: "Go or find" } }, inp, list, el("p", { className: "w", textContent: "Arrow keys to choose, Enter to go, Esc to close." }));
      inp.oninput = sift; box.onclick = (e) => { if (e.target === box) box.close(); };
      inp.onkeydown = (e) => { if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); at = (at + (e.key === "ArrowDown" ? 1 : -1) + items.length) % (items.length || 1); paint(); } else if (e.key === "Enter" && !e.isComposing) { e.preventDefault(); run(at); } };
      document.body.append(box);
    }
    if (box.open) return box.close(); inp.value = ""; box.showModal(); sift(); inp.focus();
  }
  document.addEventListener("keydown", (e) => { if ((e.ctrlKey || e.metaKey) && !e.shiftKey && !e.altKey && e.key.toLowerCase() === "k") { e.preventDefault(); openGo(); } });

  // ----------------------------- the small print of a page: there, but folded
  const foot = document.querySelector("main > footer");
  if (foot && !foot.dataset.open) { const ps = [...foot.children].filter((x) => !x.querySelector("button") && x.tagName !== "BUTTON"); if (ps.length) { const d = el("details", { className: "about" }, el("summary", { textContent: "About this page" })); foot.prepend(d); d.append(...ps); } }
  nav.querySelector(".places [aria-current]")?.scrollIntoView({ block: "nearest", inline: "center" }); nav.querySelector(".row2 [aria-current]")?.scrollIntoView({ block: "nearest", inline: "center" });
})();
