/* Settings, the parts that are not switches: which part is open, the look, the painting, the sentence, help. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id), { el, get, post, note, say, store, art, sentences } = window.Dhriti, PARTS = [...document.querySelectorAll(".part")].map((p) => p.id);
  const safe = (f) => async (...a) => { try { await f(...a); } catch (e) { note(say(e)); } };
  function open(id) { for (const p of PARTS) $(p).classList.toggle("open", p === id); for (const a of $("toc").children) if (a.hash === "#" + id) a.setAttribute("aria-current", "true"); else a.removeAttribute("aria-current"); }
  function where() { const h = location.hash.slice(1), x = h && document.getElementById(h); if (PARTS.includes(h)) { open(h); scrollTo(0, 0); } else if (x && x.closest(".part")) { open(x.closest(".part").id); x.scrollIntoView({ block: "start" }); } else if (!document.querySelector(".part.open")) open("looks"); }
  addEventListener("dhriti-part", (e) => { open(e.detail); if (e.detail === "testing") setTimeout(() => $("note-text").focus(), 0); }); addEventListener("hashchange", where); where(); addEventListener("load", () => { if (PARTS.includes(location.hash.slice(1))) scrollTo(0, 0); });

  // ------------------------------------------------------------- the look
  const press = (t, on, f) => el("button", { type: "button", className: "chip", aria: { pressed: String(on) }, textContent: t, onclick: f });
  function look() { const now = document.documentElement.dataset.look; $("look").replaceChildren(...[["painting", "The painting, blurred behind"], ["night", "Plain dark"], ["paper", "Light, like paper"]].map(([v, t]) => press(t, now === v, () => { try { localStorage.setItem("dhriti_look", v); } catch (_) { /* no storage */ } window.DhritiLook(); look(); }))); }
  async function arts() {
    const all = await art(), pick = store("dhriti_art") || {}, from = pick.from || "all", save = (x) => { store("dhriti_art", { ...pick, ...x }); window.dispatchEvent(new Event("dhriti-look")); arts(); };
    $("from").replaceChildren(...[["all", "New ones every day"], ["ours", "The six that came with Dhriti"], ...(all.own.length ? [["mine", "My own pictures"]] : [])].map(([v, t]) => press(t, from === v && !pick.keep, () => save({ from: v, keep: "" }))));
    const card = (x) => { const title = [x.title, x.by].filter(Boolean).join(", "); return el("figure", {}, el("button", { type: "button", className: "pic", aria: { pressed: String(pick.keep === x.id), label: `Always show ${title}` }, onclick: () => save({ keep: pick.keep === x.id ? "" : x.id }) }, el("img", { src: x.small || x.url, alt: "", loading: "lazy" })), el("figcaption", {}, title + " ", x.file ? el("button", { type: "button", className: "link", textContent: "Remove", onclick: safe(async (e) => { if (!e.target.dataset.sure) { e.target.dataset.sure = 1; e.target.textContent = "Really delete the file?"; return; } await post("/api/gallery/delete", { filename: x.file }); arts(); }) }) : "")); };
    $("arts").replaceChildren(...(from === "mine" ? all.own : from === "ours" ? all.kept : [...all.daily, ...all.own]).map(card));
    quotes();
  }
  $("up").onchange = safe(async (e) => { const f = e.target.files[0]; if (!f) return; const image_data = await new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = no; r.readAsDataURL(f); }); await post("/api/gallery/upload", { filename: f.name, data: image_data }); note("The picture is added."); arts(); e.target.value = ""; });
  function quotes() {
    const own = store("dhriti_quotes_own") || [], off = store("dhriti_quote_off") === true; $("quotehint").textContent = `Now: "${(sentences().now || {}).text || ""}" ` + (own.length ? "Yours take turns with the new ones." : "Add your own and they take turns with the new ones."); $("qoff").textContent = off ? "Show the sentence again" : "Show no sentence";
    $("quotes").replaceChildren(...own.map((q, i) => el("div", { className: "q" }, el("span", { textContent: q.text }), q.author ? el("span", { className: "w", textContent: q.author }) : "", el("button", { type: "button", className: "link", textContent: "Remove", onclick: () => { store("dhriti_quotes_own", own.filter((_, n) => n !== i)); quotes(); note("Removed.", () => { store("dhriti_quotes_own", own); quotes(); }); } })))); $("qoff").onclick = () => { store("dhriti_quote_off", !off); quotes(); };
  }
  $("qadd").onsubmit = (e) => { e.preventDefault(); const text = $("qtext").value.trim(); if (!text) return; store("dhriti_quotes_own", [...(store("dhriti_quotes_own") || []), { text, author: $("qby").value.trim() }]); $("qtext").value = $("qby").value = ""; quotes(); };
  look(); arts(); window.Dhriti.onChange(["fresh"], arts);

  // ---------------------------------------------------------------- help
  $("keys").onclick = () => window.Dhriti.keys();
  $("restart").onclick = safe(async () => { const r = await post("/api/tester/restart", { force: true }); note(r.restarting ? "Dhriti starts again. That takes about a minute." : "Not now: a work session is running."); });
  // Two presses, like the popup's own Stop: the first only asks again. The stop is
  // the daemon's own clean route, so this page goes with it — the note below may
  // never be seen, and that is the honest way of it.
  let stopArmed = null;
  $("stop-all").onclick = safe(async () => {
    const b = $("stop-all");
    if (stopArmed) { clearTimeout(stopArmed); stopArmed = null; b.disabled = true; b.textContent = "Stopping…"; try { await post("/api/daemon/stop", {}); } catch (_) { /* it went, and took this page with it */ } return; }
    b.textContent = "Press again to stop";
    stopArmed = setTimeout(() => { stopArmed = null; b.textContent = "Stop Dhriti"; }, 4000);
  });
  $("glass").onsubmit = safe(async (e) => { e.preventDefault(); await post("/break-glass/emergency", { reason: $("glasswhy").value }); $("glasswhy").value = ""; note("Open for 30 minutes."); });
  $("log").ontoggle = safe(async () => { if (!$("log").open) return; const d = await get("/ledger/recent?limit=50"); $("logtable").replaceChildren(...d.events.map((x) => el("tr", {}, el("td", { className: "w", textContent: new Date(x.occurred_at_utc).toLocaleString([], { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) }), el("td", { textContent: x.event_type.replace(/_/g, " ") }), el("td", { textContent: x.action_taken || "" })))); });
})();
