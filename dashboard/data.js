/* data.js: one local search and deletion surface for Dhrithi's retained activity. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const mk = (tag, props, ...kids) => { const e = Object.assign(document.createElement(tag), props || {}); e.append(...kids.filter((x) => x !== null && x !== undefined)); return e; };
  const api = async (body, action = "search") => {
    const r = await fetch("/api/data-hub/" + action, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
    const d = await r.json().catch(() => ({}));
    if (!r.ok || d.ok === false) throw new Error(d.error || "Dhriti did not answer (" + r.status + ")");
    return d;
  };
  const when = (at) => at ? new Date(at * 1000).toLocaleString([], { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }) : "Time not recorded";
  const state = { results: [], busy: false };
  function message(text, bad = false) { $("status").textContent = text; $("status").classList.toggle("bad", bad); }
  function body() { return { query: $("query").value.trim(), day: $("day").value, include_private: $("private").checked, limit: 250 }; }
  async function load() {
    if (state.busy) return;
    state.busy = true; message("Searching the retained local stores…");
    $("results").setAttribute("aria-busy", "true");
    try {
      const d = await api(body());
      state.results = d.results || [];
      const cap = state.results.length >= 250 ? " Showing the 250 most recent matches; refine the words or choose a day to narrow the list." : "";
      message((state.results.length ? state.results.length + " retained item(s) shown." : "No matching retained activity was found.") + cap);
      $("delete-day").hidden = !$("day").value;
      draw(d);
    } catch (e) { message(e.message, true); $("results").replaceChildren(); }
    finally { state.busy = false; $("results").setAttribute("aria-busy", "false"); }
  }
  function draw(d) {
    const rows = (d.results || []).map((r) => {
      const windowLabel = r.window_status === "unknown" ? "Window type not recorded"
        : r.window_status === "private" || r.private ? "Private window" : "Ordinary window";
      const info = [when(r.at), (r.sources || []).join(", "), windowLabel, r.kind.replaceAll("_", " ")].filter(Boolean).join(" · ");
      const title = mk("h2", { textContent: r.label || "Activity" });
      const details = mk("p", { className: "data-meta", textContent: r.detail || "" });
      const meta = mk("p", { className: "data-meta", textContent: info });
      if (r.private) meta.classList.add("data-private");
      const remove = mk("button", { type: "button", className: "link", textContent: "Delete this item", "aria-label": "Delete " + (r.label || r.kind), onclick: async () => {
        const what = r.private ? "private-window " : "";
        if (!confirm("Delete this " + what + "item from Dhrithi and its linked local records and derived copies? This cannot be undone.")) return;
        remove.disabled = true; message("Removing the item and linked local copies…");
        try { const out = await api({ kind: r.kind, id: r.id, private: !!r.private }, "delete"); const receipt = "Deleted " + (out.deleted ?? 1) + " item(s) from " + (out.removed_from || []).join(", ") + "."; await load(); message(receipt); }
        catch (e) { remove.disabled = false; message(e.message, true); }
      }});
      return mk("article", { className: "data-row" }, mk("div", {}, title, details, meta), remove);
    });
    $("results").replaceChildren(...(rows.length ? rows : [mk("p", { className: "data-empty", textContent: "Nothing matched. Try fewer words, a different day, or include private-window activity." })]));
  }
  $("search-form").addEventListener("submit", (e) => { e.preventDefault(); load(); });
  $("private").addEventListener("change", load);
  $("day").addEventListener("change", load);
  $("delete-day").addEventListener("click", async () => {
    const day = $("day").value; if (!day) return;
    const scope = $("private").checked
      ? "ordinary, private-window and older unclassified activity"
      : "ordinary-window and older unclassified activity (private-window activity is excluded)";
    if (!confirm("Delete all retained " + scope + " for " + day + ", including linked AI-chat, Trail and Observer records, hidden guard-cache content and derived daily copies? Items with no recorded window type may also be included because their provenance cannot be recovered. This cannot be undone.")) return;
    message("Removing every matching entry for " + day + "…");
    try { const d = await api({ kind: "day", id: day, private: $("private").checked, confirm: true }, "delete"); await load(); message("Deleted " + d.deleted + " retained item(s) for " + day + "."); }
    catch (e) { message(e.message, true); }
  });
  $("delete-private").addEventListener("click", async () => {
    if (!confirm("Delete all private-window data from Dhrithi, including raw records, chat copies, Trail and Observer entries, cached readings and backup archives? Ordinary-window data will remain. This cannot be undone.")) return;
    message("Removing private-window data and derived copies…");
    try {
      const d = await api({ kind: "private", id: "private", confirm: true }, "delete");
      await load();
      const unknownParts = [];
      if (d.unclassified_parking) unknownParts.push(d.unclassified_parking + " older parked thought(s)");
      if (d.unclassified_content_cache) unknownParts.push(d.unclassified_content_cache + " hidden guard-cache item(s)");
      const unknown = unknownParts.length ? " " + unknownParts.join(" and ") + " have no private-window marker, so they were left untouched; find and delete them individually if needed." : "";
      message("Deleted " + (d.deleted || 0) + " private-window record(s) from " + (d.removed_from || []).join(", ") + "." + unknown);
    }
    catch (e) { message(e.message, true); }
  });
  $("delete-all").addEventListener("click", async () => {
    if (!confirm("Delete all retained activity managed by Dhrithi, including ordinary and private raw records, imported browser-history copies, screen time, parked thoughts, saved AI chats, Trail, Observer, Butler dialogue, hidden guard-cache content and daily activity copies, and turn off the related recording switches? Your goals, promised commitments, saved Vidura library items, the browser's own history, external accounts, system settings and the integrity/event ledger remain. Backups stored outside Dhrithi are not touched. This cannot be undone.")) return;
    message("Deleting retained activity and disabling the related recording switches…");
    try {
      const d = await api({ kind: "all", id: "all", confirm: true }, "delete");
      await load();
      const parts = Object.entries(d.finish || {}).filter(([k,v]) => typeof v === "number" && k !== "copies").map(([k,v]) => k.replaceAll("_", " ") + ": " + v).join(", ");
      const extra = [d.parking_deleted ? d.parking_deleted + " parked" : "", d.screen_time_deleted ? d.screen_time_deleted + " screen-time" : "", d.trail_memory_deleted ? d.trail_memory_deleted + " Trail entries/caches" : ""].filter(Boolean).join(", ");
      message("Deleted " + (d.deleted || 0) + " retained item(s). " + [parts, extra, (d.finish && d.finish.copies ? d.finish.copies + " daily copies" : "")].filter(Boolean).join("; ") + ". Recording switches were turned off where permitted.");
    }
    catch (e) { message(e.message, true); }
  });
  load();
})();