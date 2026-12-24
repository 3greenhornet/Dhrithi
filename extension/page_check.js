/**
 * Dhriti: page check after you land (tester switch page_check).
 * Reads what a page says about itself (title, description, headings, image
 * captions) and asks the local model, via the service worker, whether it is
 * explicit or one of your distraction topics. On "on": blur at once, then the
 * worker walls the tab (history entry replaced) and remembers the site.
 * Never runs on AI-chat sites or on Dhriti's own pages.
 */
(() => {
  if (window.__dhritiPageCheck) return;
  window.__dhritiPageCheck = true;
  const host = location.hostname;
  const SKIP = /(^|\.)(chatgpt\.com|openai\.com|claude\.ai|gemini\.google\.com|chat\.deepseek\.com|localhost)$|^127\.0\.0\.1$/;
  const GENERAL = /(^|\.)(google\.[a-z.]+|youtube\.com|reddit\.com|x\.com|twitter\.com|facebook\.com|instagram\.com|wikipedia\.org|bing\.com|duckduckgo\.com|yahoo\.com|github\.com|medium\.com|pinterest\.[a-z.]+)$/;
  if (SKIP.test(host) || GENERAL.test(host) || location.protocol.indexOf("http") !== 0) return;
  // a search results page is judged by its query elsewhere; the page itself still is, below

  function sample() {
    const meta = (n) => (document.querySelector(`meta[name="${n}"],meta[property="${n}"]`) || {}).content || "";
    const parts = [document.title, meta("description"), meta("og:title"), meta("og:description"), meta("keywords")];
    document.querySelectorAll("h1,h2").forEach((h, i) => { if (i < 6) parts.push(h.innerText); });
    const alts = [];
    document.querySelectorAll("img[alt]").forEach((im) => { if (alts.length < 12 && im.alt.length > 3) alts.push(im.alt); });
    parts.push(alts.join(". "));
    return parts.filter(Boolean).map((x) => String(x).replace(/\s+/g, " ").trim()).join(" | ").slice(0, 500);
  }

  let blur = null;
  function shield(level) {
    if (blur) return;
    blur = document.createElement("style");
    blur.textContent = level === "on"
      ? "html{filter:blur(28px) grayscale(1)!important;pointer-events:none!important}"
      : "html{outline:6px solid #ef4444!important;outline-offset:-6px}";
    document.documentElement.appendChild(blur);
  }

  let lastSent = "";
  async function check() {
    const lv = self.__dhriti ? await self.__dhriti.level("page_check") : "on";
    const paused = self.__dhriti ? await self.__dhriti.paused() : false;
    if (lv === "off" && !paused) return;   // paused: the worker looks for your listed words only
    const text = sample();
    if (text.length < 8 || text === lastSent) return;
    lastSent = text;
    let r;
    try { r = await chrome.runtime.sendMessage({ type: "PAGE_CHECK", text, url: location.href, level: lv }); } catch (_) { return; }
    if (r && r.verdict === "block" && !r.mark) shield(paused ? "on" : lv);
  }
  check();
  setTimeout(check, 2500);                 // late titles on single-page sites
  let href = location.href;
  setInterval(() => { if (location.href !== href) { href = location.href; setTimeout(check, 1200); } }, 1500);
})();
