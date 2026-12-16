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
  const send = (text, kind) => {
    if (!alive() || !text || text.trim().length < 3) return;
    chrome.runtime.sendMessage({ type: "GOOGLE_AI_CHECK", text: text.slice(0, 1800), kind, url: location.href }, () => void chrome.runtime.lastError);
  };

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
    const t = (main.innerText || "").replace(/\s+/g, " ").trim();
    const sample = t.slice(0, 600) + " … " + t.slice(-1100);
    if (t.length < 40 || sample === lastSent) return;
    // only re-ask when the answer grew noticeably (streaming)
    if (lastSent && Math.abs(sample.length - lastSent.length) < 120 && sample.slice(-200) === lastSent.slice(-200)) return;
    lastSent = sample;
    send(sample, "google-ai-answer");
  }, 4000);
})();
