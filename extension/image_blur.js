/**
 * Dhriti: explicit image blur (tester switch image_blur).
 * Images that come into view (>= 80 px) are sent, by URL, through the
 * service worker to the local CLIP image model. Explicit ones get blurred in
 * place ("on") or outlined ("watch"). Three or more on one page: the worker
 * walls the page. Skips AI-chat sites and Dhriti's own pages.
 */
(() => {
  if (window.__dhritiImgBlur) return;
  window.__dhritiImgBlur = true;
  const SKIP = /(^|\.)(chatgpt\.com|openai\.com|claude\.ai|gemini\.google\.com|chat\.deepseek\.com|localhost)$|^127\.0\.0\.1$/;
  if (SKIP.test(location.hostname) || location.protocol.indexOf("http") !== 0) return;

  const seen = new WeakSet();
  let queue = [], timer = null, level = "on", explicitCount = 0, reported = false;

  const style = document.createElement("style");
  style.textContent = `[data-dhriti-img="blur"]{filter:blur(32px) grayscale(1)!important}
    [data-dhriti-img="watch"]{outline:4px solid #ef4444!important;outline-offset:-4px}`;
  (document.head || document.documentElement).appendChild(style);

  function srcOf(el) {
    const u = el.currentSrc || el.src || "";
    if (!u || u.length > 150000) return "";
    return u.startsWith("data:image") || /^https?:/.test(u) ? u : "";
  }
  function enqueue(el) {
    if (seen.has(el)) return;
    const r = el.getBoundingClientRect();
    if (r.width < 80 || r.height < 80) return;
    const u = srcOf(el);
    if (!u) return;
    seen.add(el);
    queue.push({ el, u });
    if (!timer) timer = setTimeout(flush, 400);
  }
  async function flush() {
    timer = null;
    const batch = queue.splice(0, 12);
    if (!batch.length) return;
    let r;
    try { r = await chrome.runtime.sendMessage({ type: "IMG_CHECK", urls: batch.map((b) => b.u), host: location.hostname, level }); } catch (_) { return; }
    if (r && r.ok) {
      for (const x of r.results || []) {
        if (x.score == null || x.score < r.blur_at) continue;
        const { el, u } = batch[x.i];
        if (srcOf(el) !== u) continue;   // the page put another picture here meanwhile
        el.setAttribute("data-dhriti-img", level === "on" ? "blur" : "watch");
        explicitCount++;
      }
      if (explicitCount >= 3 && !reported) {
        reported = true;
        chrome.runtime.sendMessage({ type: "IMG_PAGE_BAD", url: location.href, count: explicitCount, level }).catch(() => {});
      }
    }
    if (queue.length) timer = setTimeout(flush, 100);
  }

  const io = new IntersectionObserver((entries) => {
    for (const e of entries) if (e.isIntersecting) { enqueue(e.target); io.unobserve(e.target); }
  }, { rootMargin: "400px" });
  const watchImg = (img) => { if (!seen.has(img)) io.observe(img); };

  (async () => {
    level = self.__dhriti ? await self.__dhriti.level("image_blur") : "on";
    if (level === "off") return;
    document.querySelectorAll("img").forEach(watchImg);
    new MutationObserver((muts) => {
      for (const m of muts) {
        for (const n of m.addedNodes) {
          if (n.nodeType !== 1) continue;
          if (n.tagName === "IMG") watchImg(n);
          else n.querySelectorAll && n.querySelectorAll("img").forEach(watchImg);
        }
        if (m.type === "attributes" && m.target.tagName === "IMG") {
          // Pinterest and others reuse one <img> for many pictures: an old blur must not stay on the new one
          m.target.removeAttribute("data-dhriti-img");
          seen.delete(m.target); io.unobserve(m.target); watchImg(m.target);
        }
      }
    }).observe(document.documentElement, { childList: true, subtree: true, attributes: true, attributeFilter: ["src", "srcset"] });
  })();
})();
