/* Everything saved: search by meaning or words, narrow down, put on today's list, correct the category (yours stays). */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id), { el, get, post, note, say, store } = window.Dhriti;
  const STATUS = { unopened: "Not opened", in_progress: "Begun", completed: "Done", archived: "Put away" }, NAMES = { status: STATUS, effort: { "5min": "Under 10 minutes", "30min": "10 to 45 minutes", deep: "Longer" }, source: { youtube_watch_later: "Watch Later", youtube_liked: "Liked videos", chrome_bookmarks: "Bookmarks" } }, FACETS = [["status", "State", "status"], ["effort", "Length", "facet_effort"], ["domain", "Category", "facet_domain"], ["form", "Form", "facet_form"], ["collection", "From", "collections"]];
  let q = "", sort = "recent", mode = store("dhriti_lib_mode") || "meaning", f = {}, off = 0, counts = {}, ready = false, hints = {}, turn = 0, all = {};
  const chip = (t, fn, c = "link") => el("button", { type: "button", className: c, textContent: t, onclick: fn }), tell = (e) => { $("msg").textContent = say(e); }, safe = (fn) => async (...a) => { try { $("msg").textContent = ""; await fn(...a); } catch (e) { tell(e); } };
  const dur = (s) => { const m = Math.round(s / 60); return !s ? "" : m >= 60 ? `${Math.floor(m / 60)} h ${m % 60} min` : `${Math.max(1, m)} min`; }, yt = (x) => (x.source || "").startsWith("youtube") && x.external_id ? x.external_id : (/[?&]v=([\w-]{11})|youtu\.be\/([\w-]{11})/.exec(x.url || "") || []).slice(1).find(Boolean);
  const plain = (k, v) => (NAMES[k] || {})[v] || (v === "unlabelled" ? "No category" : v === "ai" ? "AI" : v.replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase()));
  function facets() {
    $("facets").replaceChildren(...FACETS.map(([k, name]) => { const v = Object.entries(counts[k] || {}); if (!v.length) return ""; const long = v.length > 9 && !all[k] ? v.slice(0, 8) : v; return el("div", {}, el("h3", { textContent: name }), ...long.map(([x, n]) => el("button", { type: "button", aria: { pressed: String(f[k] === x) }, onclick: () => { if (f[k] === x) delete f[k]; else f[k] = x; off = 0; facets(); load(); } }, el("span", { textContent: plain(k, x) }), el("span", { className: "w", textContent: n }))), long.length < v.length ? chip(`${v.length - long.length} more`, () => { all[k] = true; facets(); }) : ""); }));
    const n = Object.values(counts.status || {}).reduce((a, b) => a + b, 0), un = (counts.status || {}).unopened || 0;
    $("sum").textContent = n ? `${n.toLocaleString()} things saved. ${un.toLocaleString()} of them were never opened.` : "Nothing is saved here yet.";
  }
  const recount = async () => { counts = (await get("/api/vidura/counts")).counts; facets(); };
  function cat(x) {
    const mine = x.domain_by === "operator", hint = hints[x.id], b = el("button", { type: "button", className: "cat" + (mine ? "" : " guess"), title: mine ? "Your category. Press to change it." : "A guess. Press to correct it.", textContent: plain("domain", x.facet_domain || "unlabelled") });
    const set = async (v) => { await post("/api/vidura/item", { item_id: x.id, domain: v }); x.facet_domain = v; x.domain_by = "operator"; };
    b.onclick = () => { const i = el("input", { value: x.facet_domain || "", maxLength: 40, aria: { label: "Category" } }), l = el("datalist", { id: "cats" }, ...Object.keys(counts.domain || {}).filter((d) => d !== "unlabelled").map((value) => el("option", { value }))), form = el("form", { className: "does", onsubmit: safe(async (e) => { e.preventDefault(); const v = i.value.trim().toLowerCase(); if (v) { await set(v); await recount(); } form.replaceWith(cat(x)); }) }, i, l, el("button", { className: "chip", textContent: "Save" }), chip("Cancel", () => form.replaceWith(cat(x)))); i.setAttribute("list", "cats"); b.replaceWith(form); i.focus(); i.select(); };
    if (mine || !hint || hint.domain === x.facet_domain) return b;
    const s = el("span", {}, b, " ", chip(`or ${plain("domain", hint.domain)}?`, safe(async () => { await set(hint.domain); s.replaceWith(cat(x)); recount(); }))); return s;
  }
  function item(x) {
    const st = x.status || "unopened", id = yt(x), box = el("article", { className: "v" + (st === "completed" || st === "archived" ? " over" : "") }), move = (to, words) => safe(async () => { const was = x.status || "unopened"; await post("/api/vidura/item", { item_id: x.id, status: to }); x.status = to; const n = item(x); box.replaceWith(n); if (words) note(words, async () => { await post("/api/vidura/item", { item_id: x.id, status: was }); x.status = was; n.replaceWith(item(x)); recount(); }); recount(); });
    let site = ""; try { site = new URL(x.url).hostname.replace(/^www\./, ""); } catch (_) { /* no address */ }
    box.append(id ? el("img", { className: "im", loading: "lazy", alt: "", src: `https://i.ytimg.com/vi/${id}/mqdefault.jpg` }) : el("span", { className: "im w", textContent: site }), el("h4", {}, el("a", { href: x.url, target: "_blank", rel: "noopener", textContent: x.title || x.url, onclick: () => { if (st === "unopened") move("in_progress")(); } })),
      el("p", { className: "does" }, cat(x), el("span", { className: "w", textContent: [dur(x.duration_s), STATUS[st]].filter(Boolean).join(", ") })),
      x.collections && x.collections.length ? el("p", { className: "does" }, el("span", { className: "cat", title: "The lists this one belongs to", textContent: x.collections.join(" · ") })) : "",
      el("div", { className: "does" }, chip("Do it today", safe(async (e) => { const b = e.target; try { await post("/ritual/target/add", { label: x.title, url: x.url, source: "vidura", ...(x.duration_s ? { minutes: Math.max(1, Math.round(x.duration_s / 60)) } : {}) }); note("Added to today's plan."); } catch (er) { if (er.status !== 409) throw er; await post("/api/focus/add", { text: String(x.title).slice(0, 200), source: "library" }); note("Added to today's goals."); } b.textContent = "On today's list"; b.disabled = true; })),
        st !== "completed" ? chip("Done", move("completed", "Marked as done.")) : "", st !== "archived" ? chip("Put away", move("archived", "Put away.")) : "", st !== "unopened" ? chip("Back to not opened", move("unopened")) : ""));
    return box;
  }
  async function suggest(items) { const ids = items.filter((x) => x.domain_by !== "operator").map((x) => x.id); if (!ids.length || !ready) return; try { Object.assign(hints, (await get("/api/vidura/suggest?ids=" + encodeURIComponent(ids.join(",")))).suggestions || {}); } catch (_) { /* nothing learned yet */ } }
  async function load(add) {
    const n = ++turn, deep = q && mode === "meaning" && ready; let d;
    try {
      if (deep) { d = await get("/api/vidura/semantic/search?k=40&q=" + encodeURIComponent(q)); d.items = d.items.filter((x) => Object.entries(f).every(([k, v]) => { const col = FACETS.find((y) => y[0] === k)[2]; return Array.isArray(x[col]) ? x[col].includes(v) : String(x[col]) === v; })); } else d = await get("/api/vidura/browse?" + new URLSearchParams({ q, sort, limit: "40", offset: String(off), ...f }));
      await suggest(d.items); if (n !== turn) return; $("msg").textContent = "";
      const cards = d.items.map(item); if (add) $("list").append(...cards); else $("list").replaceChildren(...cards);
      $("n").textContent = deep ? `The ${d.items.length} closest in meaning.` : d.total ? `${d.total.toLocaleString()} here.` : "Nothing fits. Fewer words or fewer limits find more."; $("more").hidden = deep || off + d.items.length >= d.total;
    } catch (e) { if (n === turn) tell(e); }
  }
  const modes = () => { for (const b of document.querySelectorAll("[data-m]")) b.setAttribute("aria-pressed", String(b.dataset.m === mode)); $("q").placeholder = mode === "meaning" ? "What is it about?" : "Words in the title"; };
  for (const b of document.querySelectorAll("[data-m]")) b.onclick = () => { mode = b.dataset.m; store("dhriti_lib_mode", mode); modes(); off = 0; load(); };
  let t = 0; $("q").oninput = () => { clearTimeout(t); t = setTimeout(() => { q = $("q").value.trim(); off = 0; if (q && sort === "recent") sort = $("sort").value = "relevance"; else if (!q && sort === "relevance") sort = $("sort").value = "recent"; load(); }, 250); }; $("ask").onsubmit = (e) => e.preventDefault();
  $("sort").onchange = () => { sort = $("sort").value; off = 0; load(); }; $("more").onclick = () => { off += 40; load(true); };
  async function index() {
    const d = await get("/api/vidura/semantic/status").catch(() => null); if (!d) return; const was = ready; ready = d.indexed > 0 && !d.running;
    $("index").textContent = d.running ? `Learning by meaning: ${d.done} of ${d.total}.` : d.error ? `Learning stopped: ${d.error}` : `${d.indexed.toLocaleString()} of ${d.library.toLocaleString()} can be searched by meaning. It is worked out on this laptop.`; $("build").hidden = d.running || d.indexed >= d.library;
    if (d.running) setTimeout(index, 2500); if (ready && !was && q) load();
  }
  $("build").onclick = safe(async () => { await post("/api/vidura/semantic/index"); index(); }); $("sync").onclick = safe(async (e) => { const b = e.target; b.disabled = true; b.textContent = "Looking…"; try { await post("/api/vidura/sync"); note("Looking for newly saved videos. That can take a few minutes; At work now shows it."); } finally { b.disabled = false; b.textContent = "Look for newly saved videos"; } });
  modes(); safe(recount)(); index().then(() => load());
})();
