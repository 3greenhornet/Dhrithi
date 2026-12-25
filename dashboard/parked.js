/* Thoughts and branches that were put aside. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id), { el, get, post, note, say, store } = window.Dhriti;
  const chip = (t, f, c = "link") => el("button", { type: "button", className: c, textContent: t, onclick: f }), safe = (f) => async (...a) => { try { $("msg").textContent = ""; await f(...a); } catch (e) { $("msg").textContent = say(e); } }, since = (at) => { const d = new Date(at); return isNaN(d) ? "" : d.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "long" }); };
  let d;
  async function load(x) { d = x || (await get("/api/parked")); const n = d.items.length;
    $("sum").textContent = (n ? `${n === 1 ? "One thought waits" : n + " thoughts wait"} for you.` : "Nothing is waiting.") + (d.hidden ? ` ${d.hidden} more with a word of your list ${d.hidden === 1 ? "is" : "are"} not shown.` : "");
    const close = (r, words) => async () => { await load(await post("/api/parked/done", r)); note(words, async () => load(await post("/api/parked/undo", r))); };
    $("list").replaceChildren(...d.items.map((r) => el("div", { className: "p" }, el("div", {}, el("h4", { textContent: r.text }), el("p", { className: "w", textContent: [r.kind === "branch" ? "A line of thought" : "", since(r.at), r.held ? `waiting for "${r.held}" to be finished` : "", r.said].filter(Boolean).join(", ") })), chip("Make it a goal today", safe(async () => { await post("/api/focus/add", { text: r.text.slice(0, 200), source: "parked" }); await close(r, "Now one of today's goals.")(); }), "chip"), /^https?:/.test(r.url) ? el("a", { className: "link", href: r.url, target: "_blank", rel: "noopener", textContent: "Open" }) : "", chip("Done with it", safe(close(r, "Moved to the old ones."))))));
    $("old").hidden = !d.done.length; $("old").firstElementChild.textContent = `${d.done.length} you are done with`;
    $("done").replaceChildren(...d.done.map((r) => el("div", { className: "p" }, el("div", {}, el("h4", { textContent: r.text }), el("p", { className: "w", textContent: since(r.at) })), chip("Bring it back", safe(async () => load(await post("/api/parked/undo", r)))), chip("Delete for good", safe(async (e) => { if (e.target.dataset.sure) await load(await post("/api/parked/delete", { id: r.id })); else { e.target.dataset.sure = 1; e.target.textContent = "Really delete it?"; } })))));
  }
  window.Dhriti.onChange(["parked"], safe(() => load()));
  $("add").onsubmit = safe(async (e) => { e.preventDefault(); const text = $("new").value.trim(); if (!text) return; await post("/api/focus/park", { text, source: "page" }); $("new").value = ""; await load(); });
  // "for another day" of the old dashboard lived only in this browser: taken over once, each removed there when it arrived
  safe(async () => { let old = store("dhriti_backlog"); while (Array.isArray(old) && old.length) { const x = old[0], text = typeof x === "string" ? x : x && (x.label || x.text || x.title); if (text) await post("/api/focus/park", { text: String(text), source: "old list" }); old = old.slice(1); store("dhriti_backlog", old.length ? old : null); } await load(); })();
})();
