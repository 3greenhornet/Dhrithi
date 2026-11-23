/*
 * chatguard_content.js -- COMPLETELY DISABLED / UNSEAL ONLY.
 * Removes all seals and never blocks any chat under any circumstance.
 */
(() => {
  "use strict";

  function unsealAll() {
    document.querySelectorAll(".dhriti-sealed").forEach(el => el.classList.remove("dhriti-sealed"));
    document.querySelectorAll(".dhriti-card").forEach(el => el.remove());
  }

  // Immediately unseal on load and keep unsealing
  unsealAll();
  const observer = new MutationObserver(() => unsealAll());
  try {
    observer.observe(document.documentElement || document.body, { childList: true, subtree: true });
  } catch (_) {}

  // Stop observing after 5 seconds once page settles
  setTimeout(() => {
    unsealAll();
    try { observer.disconnect(); } catch (_) {}
  }, 5000);
})();
