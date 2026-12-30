/* tester_relay.js: runs only on the local tester page and dashboard.
 * When a switch changes there, the page posts {source:"dhriti-tester"};
 * this forwards it so the service worker re-syncs at once instead of
 * waiting for its 30-second poll. */
(() => {
  "use strict";
  // This relay runs at document_start on localhost, before /butler.js.
  // Mark private pages before their own scripts can send a message to Butler.
  try {
    if (chrome.extension.inIncognitoContext) {
      const mark = () => {
        if (!document.documentElement) return false;
        document.documentElement.dataset.dhritiPrivate = "true";
        return true;
      };
      if (!mark()) {
        const observer = new MutationObserver(() => { if (mark()) observer.disconnect(); });
        observer.observe(document, { childList: true, subtree: true });
      }
    }
  } catch (_) { /* the private-window marker is best effort */ }
  window.addEventListener("message", (e) => {
    if (e.source !== window || e.origin !== window.location.origin) return;
    const d = e.data;
    if (!d || d.source !== "dhriti-tester") return;
    if (d.type === "sync") {
      try {
        chrome.runtime.sendMessage({ type: "TESTER_SYNC_NOW" }, () => void chrome.runtime.lastError);
      } catch (_) { /* extension reloaded */ }
    } else if (d.type === "icon" && d.logo && d.color) {
      try {
        chrome.runtime.sendMessage({ type: "SET_ICON", logo: d.logo, color: d.color }, () => void chrome.runtime.lastError);
      } catch (_) { /* extension reloaded */ }
    } else if (d.type === "stop_all") {
      try {
        chrome.runtime.sendMessage({ type: "STOP_ALL" }, () => void chrome.runtime.lastError);
      } catch (_) { /* extension reloaded */ }
    }
  });
  window.addEventListener("message", (e) => {
    if (e.source !== window || e.origin !== window.location.origin) return;
    const d = e.data;
    if (!d || d.source !== "dhriti-audio" || !d.type) return;
    const reply = (ok) => {
      try {
        window.postMessage({ source: "dhriti-audio-reply", id: d.id, ok }, window.location.origin);
      } catch (_) { /* page went away */ }
    };
    try {
      chrome.runtime.sendMessage(
        { type: "DH_AUDIO", cmd: d.cmd, value: d.value, vol: d.vol, end: d.end, why: d.why },
        (r) => { void chrome.runtime.lastError; reply(!!(r && r.ok)); });
    } catch (_) { reply(false); }
  });
})();
