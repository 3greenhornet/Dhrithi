/* vidura_library.js: the Vidura page's library (search, filter, triage).
 *
 * Every saved video and bookmark, with:
 * - search and facet filters that show their counts;
 * - status you control: unopened → in progress → done, or archived;
 * - "Add to today" (a plan target, instant after sealing);
 * - category correction: your label is stored as assigned_by=operator,
 *   never overwritten by the keyword rule, and is the training data for
 *   a real classifier later.
 */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const el = (tag, attrs = {}, ...kids) => {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (v == null || v === false) continue;
      if (k === "class") n.className = v;
      else if (k === "text") n.textContent = v;
      else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
      else n.setAttribute(k, v === true ? "" : v);
    }
    for (const c of kids.flat()) if (c != null) n.append(c);
    return n;
  };
  const toast = (m, k = "info") => (window.DhritiToast && window.DhritiToast[k] ? window.DhritiToast[k](m) : console.log(m));

  const FACETS = [
    ["status", "Status", { unopened: "unopened", in_progress: "in progress", completed: "done", archived: "archived" }],
    ["domain", "Category", null],
    ["form", "Form", null],
    ["effort", "Length", { "5min": "under 10 min", "30min": "10–45 min", deep: "45 min +" }],
    ["source", "From", { youtube_watch_later: "YouTube Watch Later", youtube_liked: "YouTube Liked", chrome_bookmarks: "Bookmarks" }],
  ];
  const STATUS_LABEL = { unopened: "unopened", in_progress: "in progress", completed: "done", archived: "archived" };

  const S = { q: "", sort: "recent", filters: {}, offset: 0, total: 0, counts: null, loaded: false,
    mode: localStorage.getItem("dhriti.vlib.mode") || "meaning", indexReady: false, suggestions: {} };

  const ytId = (it) => {
    if (it.source && it.source.startsWith("youtube") && it.external_id) return it.external_id;
    const m = /[?&]v=([\w-]{11})|youtu\.be\/([\w-]{11})/.exec(it.url || "");
    return m ? (m[1] || m[2]) : null;
  };
  const thumb = (it, cls) => {
    const id = ytId(it);
    if (!id) return el("div", { class: cls + " vthumb-none" });
    return el("img", { class: cls, loading: "lazy", alt: "", src: `https://i.ytimg.com/vi/${id}/mqdefault.jpg` });
  };

  async function api(path, body) {
    const res = await fetch(path, body === undefined ? { cache: "no-store" } : {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    let d = {};
    try { d = await res.json(); } catch (_) { /* empty */ }
    if (!res.ok || d.ok === false) { const e = new Error(d.error || `HTTP ${res.status}`); e.status = res.status; throw e; }
    return d;
  }

  const ago = (iso) => {
    if (!iso) return "";
    const days = Math.floor((Date.now() - new Date(iso)) / 86400000);
    if (!isFinite(days)) return "";
    if (days < 1) return "imported today";
    if (days < 60) return `imported ${days} d ago`;
    if (days < 730) return `imported ${Math.round(days / 30)} mo ago`;
    return `imported ${Math.round(days / 365)} y ago`;
  };
  const dur = (s) => {
    if (!s) return "";
    const m = Math.round(s / 60);
    return m >= 60 ? `${Math.floor(m / 60)}h ${m % 60}m` : `${m} min`;
  };

  // -------------------------------------------------------------- facets
  function renderFacets() {
    const c = S.counts || {};
    const box = $("vlib-facets");
    box.replaceChildren(...FACETS.map(([key, title, names]) => {
      const values = c[key] || {};
      const entries = Object.entries(values);
      if (!entries.length) return null;
      return el("div", { class: "vlib-facet-row" },
        el("span", { class: "vlib-facet-title", text: title }),
        el("div", { class: "vlib-chips" }, ...entries.map(([v, n]) => {
          const on = S.filters[key] === v;
          return el("button", {
            type: "button", class: "vchip" + (on ? " on" : ""), "aria-pressed": String(on),
            onclick: () => { if (on) delete S.filters[key]; else S.filters[key] = v; S.offset = 0; load(); },
          }, el("span", { text: (names && names[v]) || v }), el("span", { class: "vchip-n", text: n }));
        })));
    }).filter(Boolean));
    const mine = (c.labelled_by_you && c.labelled_by_you.domain) || 0;
    const total = Object.values(c.status || {}).reduce((a, b) => a + b, 0);
    const unopened = (c.status || {}).unopened || 0;
    $("vidura-subtitle").textContent = `${total} saved · ${unopened} never opened · ${mine} categorised by you`;
    const teaser = $("desk-vidura-count");
    if (teaser) teaser.textContent = `${total} saved`;
    const tt = $("desk-vidura-teaser-text");
    if (tt) tt.textContent = `${unopened} of ${total} saved items have never been opened. Today's recall card, search and triage are on the Vidura page.`;
  }

  // ------------------------------------------------------------- results
  function domainControl(it) {
    const by = it.domain_by === "operator" ? "yours" : it.domain_by === "model" ? "model" : "guessed";
    const btn = el("button", { type: "button", class: "chip chip-domain " + (by === "yours" ? "is-yours" : "is-guess"),
      title: by === "yours" ? "You set this category" : by === "model" ? "Sorted by the local model by meaning: click to correct" : "Guessed by a keyword rule: click to correct" },
      el("span", { text: it.facet_domain || "no category" }), el("small", { text: by }));
    btn.addEventListener("click", () => {
      const known = Object.keys((S.counts && S.counts.domain) || {}).filter((d) => d !== "unlabelled");
      const input = el("input", { type: "text", class: "form-input vlib-domain-input", list: "vlib-domain-list", value: it.facet_domain || "", placeholder: "category" });
      const list = el("datalist", { id: "vlib-domain-list" }, ...known.map((d) => el("option", { value: d })));
      const save = async () => {
        const v = input.value.trim().toLowerCase();
        if (!v) { form.replaceWith(btn); return; }
        try {
          await api("/api/vidura/item", { item_id: it.id, domain: v });
          it.facet_domain = v; it.domain_by = "operator";
          form.replaceWith(domainControl(it));
          S.counts = (await api("/api/vidura/counts")).counts; renderFacets();
        } catch (e) { toast(e.message, "warn"); }
      };
      input.addEventListener("keydown", (e) => { if (e.key === "Enter") save(); if (e.key === "Escape") form.replaceWith(btn); });
      const form = el("span", { class: "vlib-domain-form" }, input, list,
        el("button", { type: "button", class: "btn-sec btn-sm", text: "Save", onclick: save }));
      btn.replaceWith(form);
      input.focus(); input.select();
    });
    return btn;
  }

  async function setStatus(it, status, card) {
    try {
      await api("/api/vidura/item", { item_id: it.id, status });
      it.status = status;
      card.replaceWith(itemCard(it));
      S.counts = (await api("/api/vidura/counts")).counts; renderFacets();
    } catch (e) { toast(e.message, "warn"); }
  }

  async function addToToday(it, btn) {
    try {
      await api("/ritual/target/add", { label: it.title, url: it.url, source: "vidura",
        minutes: it.duration_s ? Math.max(1, Math.round(it.duration_s / 60)) : undefined });
      btn.textContent = "In today's plan"; btn.disabled = true;
      if (window.DhritiPlan) window.DhritiPlan.refresh();
    } catch (e) {
      if (e.status === 409) {
        toast("No plan sealed today. Open the plan panel and use 'Add from your Vidura library'.", "info");
        if (window.DhritiPlan) window.DhritiPlan.open();
      } else toast(e.message, "warn");
    }
  }

  function itemCard(it) {
    const card = el("article", { class: "vitem status-" + (it.status || "unopened") });
    const title = el("a", { class: "vitem-title", href: it.url, target: "_blank", rel: "noopener", text: it.title || it.url });
    title.addEventListener("click", () => { if (it.status === "unopened") setStatus(it, "in_progress", card); });
    const meta = [it.facet_form, dur(it.duration_s), (it.source || "").replace(/_/g, " "), ago(it.saved_at)].filter(Boolean).join(" · ");
    const st = it.status || "unopened";
    const actions = el("div", { class: "vitem-actions" },
      el("button", { type: "button", class: "btn-ghost", text: "Add to today", onclick: (e) => addToToday(it, e.currentTarget) }),
      st !== "completed" ? el("button", { type: "button", class: "btn-ghost", text: "Done", onclick: () => setStatus(it, "completed", card) }) : null,
      st !== "archived" ? el("button", { type: "button", class: "btn-ghost", text: "Archive", title: "Not going to watch it: hide from the queue", onclick: () => setStatus(it, "archived", card) }) : null,
      st !== "unopened" ? el("button", { type: "button", class: "btn-ghost", text: "Reset", title: "Back to unopened", onclick: () => setStatus(it, "unopened", card) }) : null);
    const sug = S.suggestions[it.id];
    const sugBtn = sug && it.domain_by !== "operator" && sug.domain !== it.facet_domain
      ? el("button", { type: "button", class: "chip chip-suggest", title: `Learned from your labels (confidence ${sug.confidence}). Click to accept.`,
          onclick: async () => {
            try { await api("/api/vidura/item", { item_id: it.id, domain: sug.domain }); it.facet_domain = sug.domain; it.domain_by = "operator"; card.replaceWith(itemCard(it)); }
            catch (e) { toast(e.message, "warn"); }
          } }, el("span", { text: "suggest: " + sug.domain }))
      : null;
    card.append(
      thumb(it, "vitem-thumb"),
      el("div", { class: "vitem-main" }, title, el("div", { class: "vitem-meta" }, meta,
        it.score != null ? el("span", { class: "vitem-score", text: `match ${Math.round(it.score * 100)}` }) : null)),
      el("div", { class: "vitem-side" }, el("span", { class: "chip status-chip", text: STATUS_LABEL[st] || st }), domainControl(it), sugBtn),
      actions);
    return card;
  }

  async function loadSuggestions(items) {
    const ids = items.filter((i) => i.domain_by !== "operator").map((i) => i.id);
    if (!ids.length || !S.indexReady) return;
    try {
      const d = await api("/api/vidura/suggest?ids=" + encodeURIComponent(ids.join(",")));
      Object.assign(S.suggestions, d.suggestions || {});
    } catch (_) { /* no labels yet or sidecar down: show nothing */ }
  }

  async function load(append = false) {
    if (S.q && S.mode === "meaning" && S.indexReady) {
      const box = $("vlib-results");
      box.replaceChildren(el("div", { class: "plan-sub", text: "Searching by meaning…" }));
      try {
        const d = await api("/api/vidura/semantic/search?k=40&q=" + encodeURIComponent(S.q));
        let items = d.items;
        for (const [k, v] of Object.entries(S.filters)) {
          const col = { status: "status", source: "source", domain: "facet_domain", form: "facet_form", effort: "facet_effort" }[k];
          items = items.filter((i) => String(i[col]) === v);
        }
        await loadSuggestions(items);
        box.replaceChildren(...(items.length ? items.map(itemCard) : [el("div", { class: "honest-empty", text: "Nothing close in meaning under these filters." })]));
        $("vlib-total").textContent = `top ${items.length} by meaning`;
        $("vlib-more").hidden = true;
      } catch (e) {
        box.replaceChildren(el("div", { class: "honest-empty", text: "Meaning search unavailable (" + e.message + "). Switch to Words." }));
      }
      return;
    }
    const p = new URLSearchParams({ q: S.q, sort: S.sort, limit: "40", offset: String(S.offset), ...S.filters });
    const box = $("vlib-results");
    if (!append) box.replaceChildren(el("div", { class: "plan-sub", text: "Loading…" }));
    try {
      const d = await api("/api/vidura/browse?" + p.toString());
      S.total = d.total;
      await loadSuggestions(d.items);
      const cards = d.items.map(itemCard);
      if (append) box.append(...cards); else box.replaceChildren(...(cards.length ? cards : [el("div", { class: "honest-empty", text: "Nothing matches these filters." })]));
      $("vlib-total").textContent = `${d.total} match${d.total === 1 ? "" : "es"}`;
      $("vlib-more").hidden = S.offset + d.items.length >= d.total;
      renderFacets();
    } catch (e) {
      box.replaceChildren(el("div", { class: "honest-empty", text: "Library unavailable: " + e.message }));
    }
  }

  async function renderForPlan() {
    const box = $("vfor-groups");
    if (!box) return;
    if (!S.indexReady) { box.replaceChildren(el("div", { class: "honest-empty", text: "Needs the meaning index (below)." })); return; }
    box.replaceChildren(el("div", { class: "plan-sub", text: "Matching…" }));
    try {
      const d = await api("/api/vidura/for_plan");
      if (!d.sealed) {
        box.replaceChildren(el("div", { class: "honest-empty" }, "No plan sealed today. ",
          el("button", { type: "button", class: "btn-ghost btn-sm", text: "Write today's plan", onclick: () => window.DhritiPlan && window.DhritiPlan.open() })));
        return;
      }
      if (!d.groups.length) { box.replaceChildren(el("div", { class: "honest-empty", text: "All plan targets are done, dropped, or already links." })); return; }
      box.replaceChildren(...d.groups.map((g) => el("div", { class: "vfor-group" },
        el("div", { class: "vfor-target", text: g.target }),
        ...(g.items.length ? g.items.map((it) => el("div", { class: "vfor-item" },
          thumb(it, ""),
          el("div", {}, el("a", { href: it.url, target: "_blank", rel: "noopener", text: it.title }),
            el("small", { text: [dur(it.duration_s), `match ${Math.round(it.score * 100)}`].filter(Boolean).join(" · ") })),
          el("button", { type: "button", class: "btn-ghost btn-sm", text: "Add", onclick: (e) => addToToday(it, e.currentTarget) })))
          : [el("small", { class: "plan-sub", text: "Nothing saved is close to this." })]))));
    } catch (e) { box.replaceChildren(el("div", { class: "honest-empty", text: "Unavailable: " + e.message })); }
  }

  let pollT = 0;
  async function indexStatus() {
    clearTimeout(pollT);
    let d;
    try { d = await api("/api/vidura/semantic/status"); } catch (e) { $("vsem-text").textContent = "Daemon unreachable."; return; }
    const pct = d.library ? Math.round((d.indexed / d.library) * 100) : 0;
    $("vsem-fill").style.width = (d.running && d.total ? Math.round((d.done / d.total) * 100) : pct) + "%";
    const was = S.indexReady;
    S.indexReady = d.indexed > 0 && !d.running;
    $("vsem-badge").textContent = d.running ? "building" : S.indexReady ? `${d.indexed}/${d.library}` : "not built";
    $("vsem-build").hidden = d.running || (d.indexed >= d.library && !d.error);
    $("vsem-build").textContent = d.indexed ? "Index new items" : "Build index";
    $("vsem-text").textContent = d.running
      ? `Embedding your library with ${d.backend || "the local model"}: ${d.done}/${d.total}.`
      : d.error ? `Last build failed: ${d.error}`
      : S.indexReady ? `${d.indexed} items embedded locally (${d.model}). Search, plan picks and category suggestions use it.`
      : "Not built. Needs the sidecar running (it starts with the Dhriti app).";
    if (d.running) pollT = setTimeout(indexStatus, 2500);
    if (S.indexReady && !was) { renderForPlan(); if (S.q) load(); }
  }

  async function open() {
    indexStatus();
    if (!S.loaded) {
      S.loaded = true;
      try { S.counts = (await api("/api/vidura/counts")).counts; } catch (_) { S.counts = {}; }
    }
    load();
  }

  function wire() {
    if (!$("vlib-results")) return;
    let t = 0;
    $("vlib-q").addEventListener("input", () => {
      clearTimeout(t);
      t = setTimeout(() => { S.q = $("vlib-q").value.trim(); S.offset = 0; if (S.q && S.sort === "recent") { S.sort = "relevance"; $("vlib-sort").value = "relevance"; } load(); }, 220);
    });
    $("vlib-sort").addEventListener("change", () => { S.sort = $("vlib-sort").value; S.offset = 0; load(); });
    $("vlib-more").addEventListener("click", () => { S.offset += 40; load(true); });
    const setMode = (m) => {
      S.mode = m; localStorage.setItem("dhriti.vlib.mode", m);
      $("vlib-mode-meaning").classList.toggle("on", m === "meaning");
      $("vlib-mode-words").classList.toggle("on", m === "words");
      $("vlib-q").placeholder = m === "meaning" ? 'Search by meaning: e.g. "graph shortest path", "placement aptitude"' : "Exact words in titles, channels, links";
      S.offset = 0; if (S.q) load();
    };
    $("vlib-mode-meaning").addEventListener("click", () => setMode("meaning"));
    $("vlib-mode-words").addEventListener("click", () => setMode("words"));
    setMode(S.mode);
    $("vsem-build").addEventListener("click", async () => {
      try { await api("/api/vidura/semantic/index", {}); } catch (e) { toast(e.message, "warn"); }
      indexStatus();
    });
    $("vfor-refresh").addEventListener("click", renderForPlan);
    // desk teaser numbers without opening the page
    api("/api/vidura/counts").then((d) => { S.counts = d.counts; renderFacets(); }).catch(() => {});
  }

  window.DhritiVidura = { open };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", wire); else wire();
})();
