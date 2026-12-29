/*
 * images_exile.js: content-blind Google Images exile (D-082, tester
 * switch `images_exile`).
 *
 * Whatever the query, Google's image surfaces are an entry point to
 * arbitrary sites and to reading straight from thumbnails. This script:
 *   - replaces the Images vertical (udm=2, tbm=isch, /imghp, /imgres,
 *     images.google.*, lens.google.*) with a plain stop card;
 *   - on normal results, removes the Images tab, image packs and image
 *     carousels, and blocks clicks into the image viewer;
 *   - follows Google's in-page navigation (pushState), which a plain
 *     page-load check would miss.
 * In watch mode it only outlines those elements and says what it would do.
 *
 * Private windows: this runs there only if the extension is allowed in
 * private windows. The browser-policy layer (images-block.ps1) covers
 * private windows regardless.
 */
(() => {
  "use strict";
  const D = self.__dhriti;
  if (!D) return;

  const IMG_HOST = /^(?:images|lens)\.google\./i;
  const GOOGLE_HOST = /(?:^|\.)google\.[a-z]{2,3}(?:\.[a-z]{2,3})?$/i;
  const IMG_PATH = /^\/(?:imghp|imgres)(?:$|[/?#])/;

  // Image entry points on a normal results page.
  const ENTRY_SELECTORS = [
    'a[href*="udm=2"]', 'a[href*="tbm=isch"]', 'a[href*="/imgres"]', 'a[href*="/imghp"]',
    'a[href*="lens.google"]',
    '[data-attrid="images universal"]', '#iur', '#islrg', '#imagebox_bigimages',
    'g-scrolling-carousel:has(a[href*="imgres"])', 'g-scrolling-carousel:has(a[href*="udm=2"])',
    'g-section-with-header:has(a[href*="udm=2"])',
    'div[jsname="N5160b"]',
  ];

  let level = "off";
  let styleEl = null;
  let lastHref = "";

  function isImagesVertical(loc = location) {
    if (IMG_HOST.test(loc.hostname)) return true;
    if (!GOOGLE_HOST.test(loc.hostname)) return false;
    if (IMG_PATH.test(loc.pathname)) return true;
    if (loc.pathname === "/search") {
      const p = new URLSearchParams(loc.search);
      return p.get("udm") === "2" || p.get("tbm") === "isch";
    }
    return false;
  }

  function plainSearchUrl() {
    try {
      const q = new URLSearchParams(location.search).get("q") || "";
      return q ? "https://www.google.com/search?q=" + encodeURIComponent(q) : "https://www.google.com/";
    } catch (_) { return "https://www.google.com/"; }
  }

  function setStyle(css) {
    if (!styleEl) {
      styleEl = document.createElement("style");
      styleEl.id = "dhriti-images-exile";
      (document.head || document.documentElement).appendChild(styleEl);
    }
    styleEl.textContent = css;
  }

  function stopCard() {
    if (window.top !== window) return;         // frames: the top page handles it
    try { window.stop(); } catch (_) { /* already stopped */ }
    const render = () => {
      const html = document.documentElement;
      while (html.firstChild) html.removeChild(html.firstChild);
      const body = document.createElement("body");
      body.style.cssText = "margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;" +
        "background:#f4f0e6;color:#21392f;font:16px/1.65 Lora,Georgia,serif";
      const box = document.createElement("div");
      box.style.cssText = "max-width:460px;padding:32px 34px;border:1px solid #cbbd9f;border-left:3px solid #a47b3f;border-radius:4px;background:#ebe4d4";
      const h = document.createElement("div");
      h.style.cssText = "font:400 27px/1.2 'Poiret One',Georgia,serif;color:#244b3d;margin-bottom:9px";
      h.textContent = "I have held the image-search page, Sir.";
      const p = document.createElement("div");
      p.style.cssText = "color:#45564a;font-size:15px;line-height:1.65";
      p.textContent = "Your image-search restriction is active. I have replaced this image-results page only; ordinary text search remains available. You can review the Images Exile setting in Dhriti Settings.";
      const a = document.createElement("a");
      a.href = plainSearchUrl();
      a.textContent = "Back to text results";
      a.style.cssText = "display:inline-block;margin-top:16px;color:#244b3d;font:600 11px/1.4 Montserrat,sans-serif";
      box.append(h, p, a);
      body.appendChild(box);
      html.appendChild(body);
      document.title = "Dhriti — image search held";
    };
    if (document.documentElement) render();
    else document.addEventListener("DOMContentLoaded", render, { once: true });
    D.watch("images_exile", "replaced Google Images", { tag: false });
  }

  function onClickCapture(e) {
    if (level !== "on") return;
    const a = e.target && e.target.closest && e.target.closest("a[href]");
    if (!a) return;
    let u;
    try { u = new URL(a.href, location.href); } catch (_) { return; }
    if (isImagesVertical(u)) {
      e.preventDefault();
      e.stopImmediatePropagation();
    }
  }

  function apply() {
    lastHref = location.href;
    if (level === "off") { setStyle(""); return; }
    const vertical = isImagesVertical();
    if (level === "watch") {
      setStyle(ENTRY_SELECTORS.map((s) => `${s} { ${D.WATCH_OUTLINE} }`).join("\n"));
      if (vertical) D.watch("images_exile", "would replace this Google Images page");
      else if (document.querySelector(ENTRY_SELECTORS.join(","))) {
        D.watch("images_exile", "would remove the outlined image entry points");
      }
      return;
    }
    // on
    if (vertical) { stopCard(); return; }
    setStyle(ENTRY_SELECTORS.map((s) => `${s} { display: none !important; }`).join("\n"));
  }

  async function decide() {
    level = await D.level("images_exile");
    apply();
  }

  document.addEventListener("click", onClickCapture, true);
  // Google changes the URL without reloading (tabs, image viewer).
  setInterval(() => { if (location.href !== lastHref) apply(); }, 400);
  window.addEventListener("popstate", apply);
  D.onChange(decide);
  decide();
})();
