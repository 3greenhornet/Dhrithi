/**
 * Dhriti: Google AI Mode / AI Overview watcher (tester switch adult_intent).
 * Google AI answers follow-up questions without a new search URL, so the
 * search check never sees them. This reads what you type into Google's boxes
 * and, in AI Mode or under an AI Overview, what the answer says, and asks the
 * daemon (disguise cleaner + local model + online model). On "on" the tab is
 * walled; on "watch" it is logged.
 */
(() => {
  if (window.__dhritiGoogleAi) return;
  window.__dhritiGoogleAi = true;
  // chat sites are never walled (OPERATOR_OVERHAUL safety invariant); Gemini has its own watcher
  if (location.hostname === "gemini.google.com" || location.hostname.endsWith(".gemini.google.com")) return;
  const alive = () => { try { return !!chrome.runtime.id; } catch (_) { return false; } };
  const send = (text, kind, q) => {
    if (!alive() || !text || text.trim().length < 3) return;
    if (kind === "google-ai-prompt") typed.set(flat(text), Date.now());
    chrome.runtime.sendMessage({ type: "GOOGLE_AI_CHECK", text: text.slice(0, 1800), kind, q: q || "", url: location.href }, () => void chrome.runtime.lastError);
  };

  /** The messages of an AI Mode chat with their answers. Google keeps the first question in the address
   *  (seen 2026-12-24), so follow-ups exist on the page only. A question is a level-2 heading with its own
   *  copy/edit button; its reply starts at an h3 that repeats it. */
  const flat = (s) => String(s || "").replace(/\s+/g, " ").trim();
  window.__dhritiTurns = () => {
    if (!/[?&]udm=50(&|$)/.test(location.search)) return [];
    const root = document.querySelector("[role=main]") || document.body, out = [];
    const names = [...root.querySelectorAll("button,[role=button]")].map((b) => flat(b.getAttribute("aria-label") || b.textContent));
    for (const h of root.querySelectorAll('[role=heading][aria-level="2"],h3')) {
      const t = flat(h.textContent), now = out[out.length - 1];
      if (!t) continue;
      if (h.tagName !== "H3") { if (names.some((n) => n.length > t.length && n.endsWith(t))) out.push({ q: t, a: "" }); continue; }
      if (!now || now.a || !t.includes(now.q.slice(0, 60))) continue;
      const box = h.closest('[data-scope-id="turn"]') || h.parentElement, a = flat(box && box.innerText), i = a.indexOf(t);
      now.a = (i >= 0 ? a.slice(i + t.length) : a).trim().slice(0, 20000);
    }
    return out.map((x, i) => ({ i, ...x }));
  };
  // follow-ups, however they were sent (Enter, the arrow, a suggestion): checked, and told to the trail
  const typed = new Map();
  let first = null, known = 0;
  setInterval(() => {
    if (!alive()) return;
    const all = window.__dhritiTurns();
    if (!all.length) return;
    if (all[0].q !== first) { first = all[0].q; known = all.length; return; }      // a chat as it stands
    for (const x of all.slice(known)) {
      if (Date.now() - (typed.get(x.q) || 0) > 60000) send(x.q, "google-ai-prompt");
      chrome.runtime.sendMessage({ type: "AI_TURN", q: x.q.slice(0, 1000), url: location.href }, () => void chrome.runtime.lastError);
    }
    known = Math.max(known, all.length);
  }, 1000);

  // 1. what you type: Enter in any text box, or a form submit
  const typedOf = (el) => (el && (el.value !== undefined ? el.value : el.innerText)) || "";
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Enter" || e.shiftKey) return;
    const el = e.target;
    if (el && (el.tagName === "TEXTAREA" || el.tagName === "INPUT" || el.isContentEditable)) send(typedOf(el), "google-ai-prompt");
  }, true);
  document.addEventListener("submit", (e) => {
    const box = e.target && e.target.querySelector("textarea,input[type=text],input[name=q]");
    if (box) send(typedOf(box), "google-ai-prompt");
  }, true);

  // 2. what the AI answers (AI Mode, or a page showing an AI Overview)
  let lastSent = "";
  setInterval(() => {
    if (!alive() || document.hidden) return;
    const aiMode = /[?&]udm=50(&|$)/.test(location.search);
    const body = document.body ? document.body.innerText : "";
    if (!aiMode && !/AI Overview|AI Mode/.test(body.slice(0, 6000))) return;
    const main = document.querySelector("[role=main]") || document.querySelector("#rcnt") || document.body;
    const turns = window.__dhritiTurns(), now = turns[turns.length - 1];       // the newest answer alone: the page above it belongs to earlier questions
    if (now && !now.a) return;
    const t = now ? now.a : (main.innerText || "").replace(/\s+/g, " ").trim();
    const sample = t.slice(0, 600) + " … " + t.slice(-1100);
    if (t.length < 40 || sample === lastSent) return;
    // only re-ask when the answer grew noticeably (streaming)
    if (lastSent && Math.abs(sample.length - lastSent.length) < 120 && sample.slice(-200) === lastSent.slice(-200)) return;
    lastSent = sample;
    send(sample, "google-ai-answer", now && now.q);
  }, 4000);
})();
