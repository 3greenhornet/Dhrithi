/* tester_relay.js: runs only on the local tester page and dashboard.
 * When a switch changes there, the page posts {source:"dhriti-tester"};
 * this forwards it so the service worker re-syncs at once instead of
 * waiting for its 30-second poll. */
(() => {
  "use strict";
  window.addEventListener("message", (e) => {
    if (e.source !== window || e.origin !== window.location.origin) return;
    const d = e.data;
    if (!d || d.source !== "dhriti-tester" || d.type !== "sync") return;
    try {
      chrome.runtime.sendMessage({ type: "TESTER_SYNC_NOW" }, () => void chrome.runtime.lastError);
    } catch (_) { /* extension reloaded */ }
  });
})();
