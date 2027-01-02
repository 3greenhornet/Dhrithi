/* butler.js: visible, user-started conversation with explicit loading and consent feedback. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const log = $("log"), form = $("form"), input = $("message"), send = $("send");
  const privateWindow = document.documentElement.dataset.dhritiPrivate === "true";
  let busy = false;
  const time = (at) => at ? new Date(at * 1000).toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }) : "";
  function status(text, bad = false) {
    $("status").textContent = text;
    $("status").classList.toggle("bad", !!bad);
  }
  function add(message) {
    const article = document.createElement("article");
    article.className = "butler-msg " + (message.role === "user" ? "user" : "assistant");
    const meta = document.createElement("span");
    meta.className = "butler-meta";
    meta.textContent = (message.role === "user" ? "You" : "Butler") + (message.at ? " · " + time(message.at) : "");
    const words = document.createElement("div");
    words.textContent = message.text || "";
    article.append(meta, words);
    log.append(article);
  }
  function scroll() { log.scrollTop = log.scrollHeight; }
  async function history() {
    if (privateWindow) {
      log.replaceChildren();
      status("Butler conversations are unavailable in private windows. Nothing was loaded or sent.", true);
      form.hidden = true;
      return;
    }
    try {
      const r = await fetch("/api/butler/messages", { cache: "no-store" });
      const d = await r.json().catch(() => ({}));
      if (!r.ok || d.ok === false) throw new Error(d.error || "Conversation history could not be loaded.");
      log.replaceChildren();
      (d.messages || []).forEach(add);
      if (!d.messages?.length) {
        const p = document.createElement("p"); p.className = "butler-status";
        p.textContent = "No conversation yet. Start with what is on your mind.";
        log.append(p);
      }
      scroll();
      status("");
    } catch (e) { status(e.message, true); }
  }
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const message = input.value.trim();
    if (busy || !message || privateWindow) return;
    busy = true; send.disabled = true; input.disabled = true;
    status("Butler is considering your message against the context Dhriti has retained…");
    const loading = document.createElement("p");
    loading.className = "butler-status";
    loading.textContent = "Butler is thinking…";
    log.append(loading); scroll();
    try {
      const r = await fetch("/api/butler/chat", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message, private: false }),
      });
      const d = await r.json().catch(() => ({}));
      loading.remove();
      if (!r.ok || d.ok === false) throw new Error(d.error || "Butler could not answer.");
      add({ role: "user", text: message, at: d.at });
      add({ role: "assistant", text: d.text, at: d.at });
      const source = document.createElement("p");
      source.className = "butler-notice";
      source.textContent = "Context considered: " + (d.context_sources || []).join(", ") + ".";
      log.append(source); scroll();
      input.value = ""; status("Reply received · " + (d.by || "configured model"));
    } catch (e) {
      loading.remove(); status(e.message, true);
    } finally {
      busy = false; send.disabled = false; input.disabled = false; input.focus();
    }
  });
  async function loadJournal() {
    const el = $("journal");
    if (!el || privateWindow) return;
    try {
      const r = await fetch("/api/butler/journal", { cache: "no-store" });
      const d = await r.json().catch(() => ({}));
      const items = (d && d.entries) || [];
      if (!items.length) {
        el.textContent = "No Butler activity logged yet. Pulse remarks and quiet decisions will appear here automatically.";
        return;
      }
      el.textContent = items.map((x) => {
        const tag = x.delivered ? "SPOKE" : "QUIET";
        const head = `${x.day || ""} ${x.time || ""} · ${tag} · ${x.kind || ""}${x.surface ? " (" + x.surface + ")" : ""}`;
        const body = x.text ? `\n  ${x.text}` : "";
        const why = x.why ? `\n  reason: ${x.why}` : "";
        return head + body + why;
      }).join("\n\n");
    } catch (e) {
      el.textContent = "Could not load Butler journal.";
    }
  }
  async function checkCloud() {
    const b = $("cloud-banner");
    if (!b || privateWindow) return;
    try {
      const r = await fetch("/api/tester/state", { cache: "no-store" });
      const d = await r.json().catch(() => ({}));
      const f = (d && d.settings && d.settings.features) || (d && d.features) || {};
      b.hidden = f.online_analysis === "on";
    } catch (_) {}
  }
  const jBox = $("journal-box");
  if (jBox) jBox.addEventListener("toggle", () => { if (jBox.open) loadJournal(); });
  checkCloud();
  history();
  loadJournal();
})();