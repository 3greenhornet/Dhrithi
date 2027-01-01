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
  function look() { const now = document.documentElement.dataset.look; $("look").replaceChildren(...[["painting", "The painting, blurred behind"], ["night", "Plain dark"], ["paper", "Light, like paper"]].map(([v, t]) => press(t, now === v, () => { try { localStorage.setItem("dhriti_look", v); } catch (_) { /* no storage */ } window.DhritiLook(); look(); icons(); }))); }
  const LOGO_LIST = [
    ["bird-d", "Bird \"d\""],
    ["wing-d", "Wing \"D\""],
    ["monogram-d", "Monogram \"D\""],
    ["ribbon-d", "Ribbon \"D\""],
  ];
  const COLOR_LIST = [
    ["lavender", "Lavender", "#c5b8f8"],
    ["ivory", "Ivory / Ink", "#f3efe7"],
    ["mint", "Sage mint", "#8fd8b6"],
  ];
  function icons() {
    const grid = $("logo-grid"), colors = $("logo-colors");
    if (!grid || !colors || !window.DhritiIcon) return;
    const cur = window.DhritiIcon();
    const isPaper = document.documentElement.dataset.look === "paper";
    const apply = (logo, color) => {
      try {
        localStorage.setItem("dhriti_icon", logo);
        localStorage.setItem("dhriti_icon_color", color);
      } catch (_) { /* no storage */ }
      window.DhritiIcon();
      window.dispatchEvent(new Event("dhriti-icon"));
      try { window.postMessage({ source: "dhriti-tester", type: "icon", logo, color }, window.location.origin); } catch (_) { /* ignore */ }
      icons();
    };
    grid.replaceChildren(...LOGO_LIST.map(([id, label]) => {
      const markSrc = `/icons/${id}-${cur.color}${isPaper ? "-paper" : ""}.png`;
      const tileSrc = `/icons/${id}-${cur.color}-tile.png`;
      return el("button", { type: "button", className: "logo-opt", aria: { pressed: String(cur.logo === id) }, onclick: () => apply(id, cur.color) },
        el("span", { className: "logo-opt-preview" },
          el("img", { src: markSrc, alt: "" }),
          el("img", { className: "logo-tile-mini", src: tileSrc, alt: "", title: "Extension toolbar preview" })
        ),
        el("span", { textContent: label })
      );
    }));
    colors.replaceChildren(...COLOR_LIST.map(([id, label, hex]) => {
      const b = el("button", { type: "button", className: "chip color-sw", aria: { pressed: String(cur.color === id) }, onclick: () => apply(cur.logo, id) },
        el("i", { style: `background:${hex}` }),
        el("span", { textContent: label })
      );
      return b;
    }));
  }
  const TIME_ORDER = ["morning", "day", "evening", "night"];
  const TIME_LABELS = { morning: "Morning", day: "Day", evening: "Evening / sunset", night: "Night" };
  let artFilter = "all";
  async function arts() {
    const all = await art(), pick = store("dhriti_art") || {}, from = pick.from || (all.timed && all.timed.length ? "time" : "all");
    const hidden = Array.isArray(store("dhriti_art_hidden")) ? store("dhriti_art_hidden") : [];
    const times = store("dhriti_art_times") || {};
    const save = (x) => { store("dhriti_art", { ...pick, ...x }); try { sessionStorage.removeItem("dhriti_time_pick"); } catch (_) { /* ignore */ } window.dispatchEvent(new Event("dhriti-look")); arts(); };
    const nowLabel = TIME_LABELS[all.timeNow] || "now";
    $("from").replaceChildren(...[
      ...(all.timed && all.timed.length ? [["time", `By time of day (${nowLabel})`]] : []),
      ["all", "New ones every day"],
      ["ours", "The six classics"],
      ...(all.own.length ? [["mine", "My own pictures"]] : []),
    ].map(([v, t]) => press(t, from === v && !pick.keep, () => { artFilter = "all"; save({ from: v, keep: "" }); })));

    const restoreBtn = $("restore-hidden");
    if (restoreBtn) {
      restoreBtn.hidden = hidden.length === 0;
      restoreBtn.textContent = `Restore removed (${hidden.length})`;
      restoreBtn.onclick = () => { store("dhriti_art_hidden", []); note("Restored all removed pictures."); arts(); };
    }

    const baseList = from === "mine" ? all.own : from === "ours" ? all.kept : from === "time" ? [...(all.timed || []), ...(all.own || [])] : [...all.daily, ...all.own];
    const counts = { morning: 0, day: 0, evening: 0, night: 0 };
    for (const x of baseList) if (x.time && counts[x.time] !== undefined) counts[x.time]++;

    const filterBar = $("art-filter");
    if (filterBar) {
      if (from === "time" || from === "mine") {
        filterBar.hidden = false;
        filterBar.replaceChildren(
          press(`All (${baseList.length})`, artFilter === "all", () => { artFilter = "all"; arts(); }),
          ...TIME_ORDER.map((t) => press(`${TIME_LABELS[t]} (${counts[t]})`, artFilter === t, () => { artFilter = t; arts(); }))
        );
      } else {
        filterBar.hidden = true;
        filterBar.replaceChildren();
      }
    }

    const card = (x) => {
      const title = [x.title, x.by].filter(Boolean).join(", ");
      const controls = el("div", { className: "art-controls" });
      if (from === "time" || from === "mine") {
        const sel = el("select", { className: "art-time-sel", aria: { label: `Time of day for ${title}` } },
          ...TIME_ORDER.map((t) => el("option", { value: t, textContent: TIME_LABELS[t], selected: (x.time || "day") === t }))
        );
        sel.onchange = () => {
          const next = { ...times, [x.id]: sel.value };
          store("dhriti_art_times", next);
          try { sessionStorage.removeItem("dhriti_time_pick"); } catch (_) { /* ignore */ }
          note(`Moved to ${TIME_LABELS[sel.value]}.`);
          arts();
        };
        controls.append(sel);
      }
      const rmBtn = el("button", {
        type: "button",
        className: "link",
        textContent: x.file ? "Delete" : "Remove",
        onclick: safe(async (e) => {
          if (x.file) {
            if (!e.target.dataset.sure) { e.target.dataset.sure = 1; e.target.textContent = "Confirm?"; return; }
            await post("/api/gallery/delete", { filename: x.file });
            note("Picture deleted.");
          } else {
            const next = hidden.includes(x.id) ? hidden : [...hidden, x.id];
            store("dhriti_art_hidden", next);
            if (pick.keep === x.id) store("dhriti_art", { ...pick, keep: "" });
            try { sessionStorage.removeItem("dhriti_time_pick"); } catch (_) { /* ignore */ }
            note("Removed from rotation.", () => { store("dhriti_art_hidden", hidden); arts(); });
          }
          arts();
        }),
      });
      controls.append(rmBtn);
      return el("figure", {},
        el("button", { type: "button", className: "pic", aria: { pressed: String(pick.keep === x.id), label: `Always show ${title}` }, onclick: () => save({ keep: pick.keep === x.id ? "" : x.id }) },
          el("img", { src: x.small || x.url, alt: "", loading: "lazy" })
        ),
        el("figcaption", {}, title),
        controls
      );
    };

    const container = $("arts");
    if (from === "time" && artFilter === "all") {
      const groups = TIME_ORDER.map((t) => {
        const items = baseList.filter((x) => (x.time || "day") === t);
        if (!items.length) return null;
        return el("div", { className: "art-group" },
          el("h4", { className: "art-group-head" }, TIME_LABELS[t], el("span", { textContent: `${items.length} paintings` })),
          el("div", { className: "arts" }, ...items.map(card))
        );
      }).filter(Boolean);
      container.replaceChildren(...groups);
    } else {
      const shown = (from === "time" || from === "mine") && artFilter !== "all"
        ? baseList.filter((x) => (x.time || "day") === artFilter)
        : baseList;
      container.replaceChildren(el("div", { className: "arts" }, ...shown.map(card)));
    }
    quotes();
  }
  $("up").onchange = safe(async (e) => {
    const f = e.target.files[0];
    if (!f) return;
    const tagTime = ($("up-time") && $("up-time").value) || "day";
    const image_data = await new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = no; r.readAsDataURL(f); });
    const res = await post("/api/gallery/upload", { filename: f.name, data: image_data });
    const savedName = (res && (res.filename || (res.image && res.image.filename))) || f.name;
    const times = store("dhriti_art_times") || {};
    store("dhriti_art_times", { ...times, ["mine:" + savedName]: tagTime });
    note(`Picture added to ${TIME_LABELS[tagTime]}.`);
    arts();
    e.target.value = "";
  });
  function quotes() {
    const own = store("dhriti_quotes_own") || [], off = store("dhriti_quote_off") === true; $("quotehint").textContent = `Now: "${(sentences().now || {}).text || ""}" ` + (own.length ? "Yours take turns with the new ones." : "Add your own and they take turns with the new ones."); $("qoff").textContent = off ? "Show the sentence again" : "Show no sentence";
    $("quotes").replaceChildren(...own.map((q, i) => el("div", { className: "q" }, el("span", { textContent: q.text }), q.author ? el("span", { className: "w", textContent: q.author }) : "", el("button", { type: "button", className: "link", textContent: "Remove", onclick: () => { store("dhriti_quotes_own", own.filter((_, n) => n !== i)); quotes(); note("Removed.", () => { store("dhriti_quotes_own", own); quotes(); }); } })))); $("qoff").onclick = () => { store("dhriti_quote_off", !off); quotes(); };
  }
  $("qadd").onsubmit = (e) => { e.preventDefault(); const text = $("qtext").value.trim(); if (!text) return; store("dhriti_quotes_own", [...(store("dhriti_quotes_own") || []), { text, author: $("qby").value.trim() }]); $("qtext").value = $("qby").value = ""; quotes(); };
  look(); icons(); arts(); window.Dhriti.onChange(["fresh"], arts);

  // ------------------------------------------------------------- recipes
  let armedRecipe = "";
  const recipes = safe(async () => {
    const listEl = $("recipes-list"), undoEl = $("recipes-undo");
    if (!listEl) return;
    const r = await get("/api/tester/recipes");
    const items = r.recipes || [], undo = r.undo;
    if (undoEl) {
      const saveBtn = el("button", {
        type: "button", className: "chip",
        textContent: "Save current setup as recipe",
        onclick: safe(async () => {
          const title = (prompt("Name for this custom recipe:") || "").trim();
          if (!title) return;
          await post("/api/tester/recipe", { action: "save", title });
          note(`Saved custom recipe “${title}”.`);
          await recipes();
        }),
      });
      const combineBtn = items.length >= 2 ? el("button", {
        type: "button", className: "chip",
        textContent: "Combine two recipes",
        onclick: safe(async () => {
          const names = items.map((x, idx) => `${idx + 1}. ${x.title} (${x.id})`).join("\n");
          const a = parseInt(prompt(`First recipe number to combine:\n${names}`) || "", 10) - 1;
          const b = parseInt(prompt(`Second recipe number to combine:\n${names}`) || "", 10) - 1;
          if (!items[a] || !items[b] || a === b) return;
          const title = (prompt("Name for combined recipe:", `${items[a].title} + ${items[b].title}`) || "").trim();
          if (!title) return;
          await post("/api/tester/recipe", { action: "save", title, combine_ids: [items[a].id, items[b].id] });
          note(`Saved combined recipe “${title}”.`);
          await recipes();
        }),
      }) : null;
      undoEl.replaceChildren(
        saveBtn,
        combineBtn,
        undo
          ? el("button", {
              type: "button", className: "chip",
              textContent: `Undo “${undo.label}”`,
              onclick: safe(async () => {
                const res = await post("/api/tester/recipe", { undo: true });
                note(`Restored ${(res.restored || []).length} switch(es).`);
                await recipes();
              }),
            })
          : el("span", { className: "hint", textContent: "Undo appears here after you apply a recipe." })
      );
    }
    listEl.replaceChildren(...items.map((rec) => {
      const changes = Object.entries(rec.set || {}).map(([k, v]) => `${k}: ${(rec.current || {})[k] || "off"} → ${v}`).join(" · ");
      const applies = rec.applies || "immediate";
      const armed = armedRecipe === rec.id;
      const warn = (rec.conflicts || []).map((msg) => el("p", { className: "hint", style: "color:var(--warn, #e3b341)", textContent: "Conflict: " + msg }));
      return el("div", { className: "g-rcard" + (rec.active ? " on" : "") },
        el("h3", { textContent: rec.title + (rec.active ? " · active" : "") + (rec.custom ? " · custom" : "") }),
        el("p", { textContent: rec.desc }),
        el("p", { className: "hint", textContent: `Applies: ${applies} · ${changes}` }),
        ...warn,
        el("div", { className: "chips" },
          el("button", {
            type: "button",
            className: "chip" + (rec.active ? "" : " main"),
            textContent: rec.active ? "Already active" : armed ? "Press again to turn blocking ON" : "Apply",
            disabled: rec.active,
            onclick: safe(async () => {
              if (rec.confirm && armedRecipe !== rec.id) {
                armedRecipe = rec.id;
                await recipes();
                return;
              }
              armedRecipe = "";
              const res = await post("/api/tester/recipe", { id: rec.id });
              const skip = res.skipped && res.skipped.length ? ` (${res.skipped.join(", ")} kept locked)` : "";
              note(`Applied “${rec.title}”${skip}.`);
              await recipes();
            }),
          }),
          rec.custom ? el("button", {
            type: "button", className: "chip",
            textContent: "Delete",
            onclick: safe(async () => {
              await post("/api/tester/recipe", { action: "delete", id: rec.id });
              note(`Deleted custom recipe “${rec.title}”.`);
              await recipes();
            }),
          }) : null
        )
      );
    }));
  });
  addEventListener("dhriti-part", (e) => { if (e.detail === "recipes") recipes(); });
  recipes();

  // ---------------------------------------------------------------- help
  $("keys").onclick = () => window.Dhriti.keys();
  $("restart").onclick = safe(async () => { const r = await post("/api/tester/restart", { force: true }); note(r.restarting ? "Dhriti starts again. That takes about a minute." : "Not now: a work session is running."); });
  // Two presses, like the popup's own Stop: the first only asks again. The stop is
  // the daemon's own clean route, so this page goes with it — the note below may
  // never be seen, and that is the honest way of it.
  let stopArmed = null;
  $("stop-all").onclick = safe(async () => {
    const b = $("stop-all");
    if (stopArmed) {
      clearTimeout(stopArmed); stopArmed = null; b.disabled = true; b.textContent = "Stopping…";
      try { window.postMessage({ source: "dhriti-tester", type: "stop_all" }, window.location.origin); } catch (_) { /* ignore */ }
      try { await post("/api/daemon/stop", {}); } catch (_) { /* it went, and took this page with it */ }
      return;
    }
    b.textContent = "Press again to stop";
    stopArmed = setTimeout(() => { stopArmed = null; b.textContent = "Stop Dhriti"; }, 4000);
  });
  $("glass").onsubmit = safe(async (e) => { e.preventDefault(); await post("/break-glass/emergency", { reason: $("glasswhy").value }); $("glasswhy").value = ""; note("Open for 30 minutes."); });
  $("log").ontoggle = safe(async () => { if (!$("log").open) return; const d = await get("/ledger/recent?limit=50"); $("logtable").replaceChildren(...d.events.map((x) => el("tr", {}, el("td", { className: "w", textContent: new Date(x.occurred_at_utc).toLocaleString([], { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) }), el("td", { textContent: x.event_type.replace(/_/g, " ") }), el("td", { textContent: x.action_taken || "" })))); });
})();
