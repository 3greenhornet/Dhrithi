/* Settings, the parts that are not switches: which part is open, the look, the painting, the sentence, help. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id), { el, get, post, note, say, store } = window.Dhriti, PARTS = [...document.querySelectorAll(".part")].map((p) => p.id);
  const safe = (f) => async (...a) => { try { await f(...a); } catch (e) { note(say(e)); } };
  function open(id) { for (const p of PARTS) $(p).classList.toggle("open", p === id); for (const a of $("toc").children) if (a.hash === "#" + id) a.setAttribute("aria-current", "true"); else a.removeAttribute("aria-current"); }
  function where() { const h = location.hash.slice(1), x = h && document.getElementById(h); if (PARTS.includes(h)) { open(h); scrollTo(0, 0); } else if (x && x.closest(".part")) { open(x.closest(".part").id); x.scrollIntoView({ block: "start" }); } else if (!document.querySelector(".part.open")) open("looks"); }
  addEventListener("dhriti-part", (e) => { open(e.detail); if (e.detail === "testing") setTimeout(() => $("note-text").focus(), 0); }); addEventListener("hashchange", where); where(); addEventListener("load", () => { if (PARTS.includes(location.hash.slice(1))) scrollTo(0, 0); });

  // ------------------------------------------------------------- the look
  const press = (t, on, f) => el("button", { type: "button", className: "chip", aria: { pressed: String(on) }, textContent: t, onclick: f });
  function look() { const paper = document.documentElement.dataset.look === "paper", set = (v) => () => { if (v === "paper") document.documentElement.dataset.look = v; else delete document.documentElement.dataset.look; try { localStorage.setItem("dhriti_look", v); } catch (_) { /* no storage */ } look(); }; $("look").replaceChildren(press("Night", !paper, set("night")), press("Paper", paper, set("paper"))); }
  async function arts() {
    const ours = await fetch("/art/paintings.json").then((r) => r.json()).catch(() => []), mine = ((await get("/api/gallery/images").catch(() => ({}))).images || []), pick = store("dhriti_art") || {}, from = pick.from || "all";
    const save = (x) => { store("dhriti_art", { ...pick, ...x }); arts(); };
    $("from").replaceChildren(...[["all", "All of them"], ["ours", "The paintings"], ...(mine.length ? [["mine", "My own pictures"]] : [])].map(([v, t]) => press(t, from === v && !pick.keep, () => save({ from: v, keep: "" }))));
    const card = (id, src, title, own) => el("figure", {}, el("button", { type: "button", className: "pic", aria: { pressed: String(pick.keep === id), label: `Always show ${title}` }, onclick: () => save({ from: "all", keep: pick.keep === id ? "" : id }) }, el("img", { src, alt: "", loading: "lazy" })), el("figcaption", {}, title + " ", own ? el("button", { type: "button", className: "link", textContent: "Remove", onclick: safe(async (e) => { if (!e.target.dataset.sure) { e.target.dataset.sure = 1; e.target.textContent = "Really delete the file?"; return; } await post("/api/gallery/delete", { filename: own }); arts(); }) }) : ""));
    $("arts").replaceChildren(...(from !== "mine" ? ours.map((x) => card(x.id, `/art/${x.id}-s.jpg`, `${x.title}, ${x.by}`)) : []), ...(from !== "ours" ? mine.map((x) => card("mine:" + x.filename, x.url, (x.title || x.filename).replace(/\s*\d{9,}\s*$/, ""), x.filename)) : []));
  }
  $("up").onchange = safe(async (e) => { const f = e.target.files[0]; if (!f) return; const image_data = await new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = no; r.readAsDataURL(f); }); await post("/api/gallery/upload", { filename: f.name, data: image_data }); note("The picture is added."); arts(); e.target.value = ""; });
  function quotes() {
    const own = store("dhriti_quotes_own") || [], off = store("dhriti_quote_off") === true; $("quotehint").textContent = own.length ? "One of yours each day." : "One of six, each day. As soon as you add your own, only yours are shown."; $("qoff").textContent = off ? "Show the sentence again" : "Show no sentence";
    $("quotes").replaceChildren(...own.map((q, i) => el("div", { className: "q" }, el("span", { textContent: q.text }), q.author ? el("span", { className: "w", textContent: q.author }) : "", el("button", { type: "button", className: "link", textContent: "Remove", onclick: () => { store("dhriti_quotes_own", own.filter((_, n) => n !== i)); quotes(); note("Removed.", () => { store("dhriti_quotes_own", own); quotes(); }); } })))); $("qoff").onclick = () => { store("dhriti_quote_off", !off); quotes(); };
  }
  $("qadd").onsubmit = (e) => { e.preventDefault(); const text = $("qtext").value.trim(); if (!text) return; store("dhriti_quotes_own", [...(store("dhriti_quotes_own") || []), { text, author: $("qby").value.trim() }]); $("qtext").value = $("qby").value = ""; quotes(); };
  look(); arts(); quotes();

  // ---------------------------------------------------------------- help
  $("restart").onclick = safe(async () => { const r = await post("/api/tester/restart", { force: true }); note(r.restarting ? "Dhriti starts again. That takes about a minute." : "Not now: a work session is running."); });
  $("glass").onsubmit = safe(async (e) => { e.preventDefault(); await post("/break-glass/emergency", { reason: $("glasswhy").value }); $("glasswhy").value = ""; note("Open for 30 minutes."); });
  $("log").ontoggle = safe(async () => { if (!$("log").open) return; const d = await get("/ledger/recent?limit=50"); $("logtable").replaceChildren(...d.events.map((x) => el("tr", {}, el("td", { className: "w", textContent: new Date(x.occurred_at_utc).toLocaleString([], { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) }), el("td", { textContent: x.event_type.replace(/_/g, " ") }), el("td", { textContent: x.action_taken || "" })))); });
})();
