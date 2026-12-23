/**
 * Dhriti: explicit image blur (tester switch image_blur).
 * Images that come into view (>= 80 px) are sent, by URL, through the
 * service worker to the local CLIP image model. Explicit ones get blurred in
 * place ("on") or outlined ("watch"). Three or more on one page: the worker
 * walls the page. Skips AI-chat sites and Dhriti's own pages.
 * Also looked at: video covers and pictures set as an element's background.
 * When the model does not answer, the batch is tried again; what stays
 * unchecked is counted (dhriti/image_stats.py), never passed over in silence.
 * IMG_PICK (popup, "Mark a wrong picture"): the next click on a picture
 * reverses its verdict, and Dhriti remembers that picture.
 */
(() => {
  if (window.__dhritiImgBlur) return;
  window.__dhritiImgBlur = true;
  const SKIP = /(^|\.)(chatgpt\.com|openai\.com|claude\.ai|gemini\.google\.com|chat\.deepseek\.com|localhost)$|^127\.0\.0\.1$/;
  if (SKIP.test(location.hostname) || location.protocol.indexOf("http") !== 0) return;

  const seen = new WeakSet();
  let queue = [], timer = null, level = "on", explicitCount = 0, reported = false;

  const style = document.createElement("style");
  style.textContent = `[data-dhriti-img="blur"]{filter:blur(32px) grayscale(1)!important;clip-path:inset(0)!important}
    [data-dhriti-img="watch"]{outline:4px solid #ef4444!important;outline-offset:-4px}`;
  (document.head || document.documentElement).appendChild(style);

  const BACK = '[style*="background"]';
  function srcOf(el) {
    const u = el.tagName === "IMG" ? el.currentSrc || el.src || "" : el.tagName === "VIDEO" ? el.poster || ""
      : ((el.style.backgroundImage || "").match(/url\(["']?(.*?)["']?\)/) || [])[1] || "";
    if (!u || u.length > 150000) return "";
    if (u.startsWith("data:image")) return u;
    try { const a = new URL(u, document.baseURI).href; return /^https?:/.test(a) ? a : ""; } catch (_) { return ""; }
  }
  function enqueue(el) {
    if (seen.has(el)) return;
    const r = el.getBoundingClientRect();
    if (r.width < 80 || r.height < 80) return;
    if (el.tagName !== "IMG" && el.tagName !== "VIDEO" && r.width * r.height > innerWidth * innerHeight * 0.6) return;   // the page's own backdrop: a blur would hide the text on it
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
    const n = (batch[0].tries || 0) + 1;
    try { r = await chrome.runtime.sendMessage({ type: "IMG_CHECK", urls: batch.map((b) => b.u), host: location.hostname, level, last: n >= 4 }); } catch (_) { return; }
    if (!(r && r.ok) && n < 4) {      // the model is starting or busy: 3 s, 9 s, 27 s
      batch.forEach((b) => { b.tries = n; });
      setTimeout(() => { queue.unshift(...batch.filter((b) => b.el.isConnected)); if (!timer) timer = setTimeout(flush, 0); }, 1000 * 3 ** n);
    }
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
    if (queue.length && !timer) timer = setTimeout(flush, 100);
  }

  // ------------------------------------------------- "this one is wrong"
  let bar = null, stopPick = null;
  function say(text, ms) {
    if (!bar) {
      bar = document.createElement("div");
      bar.setAttribute("role", "status");
      bar.style.cssText = "all:initial;position:fixed;left:50%;top:14px;transform:translateX(-50%);z-index:2147483647;background:#141726;color:#fff;border:1px solid #b4a8fb;border-radius:999px;padding:9px 20px;font:15px/1.4 system-ui,sans-serif;pointer-events:none";
      document.documentElement.appendChild(bar);
    }
    bar.textContent = text;
    if (ms) { const b = bar; setTimeout(() => { b.remove(); if (bar === b) bar = null; }, ms); }
  }
  function pick() {
    if (stopPick) return;
    say("Click the picture that was judged wrongly. Esc cancels.");
    const swallow = (e) => { e.preventDefault(); e.stopImmediatePropagation(); };
    const click = async (e) => {
      if (!e.isTrusted) return;
      swallow(e);
      const el = document.elementsFromPoint(e.clientX, e.clientY).find((x) => (x.tagName === "IMG" || x.tagName === "VIDEO" || x.matches(BACK)) && srcOf(x));
      if (!el) return say("That is not a picture. Click a picture, or press Esc.");
      stopPick();
      const bad = !el.hasAttribute("data-dhriti-img"), url = srcOf(el);
      say("Saving…");
      const r = await new Promise((res) => chrome.runtime.sendMessage({ type: "IMG_MARK", url, bad }, (a) => { void chrome.runtime.lastError; res(a || { ok: false, error: "the extension did not answer" }); }));
      if (!r.ok) return say("Not saved: " + r.error, 6000);
      for (const x of document.querySelectorAll("img, video[poster], " + BACK)) {
        if (srcOf(x) !== url) continue;
        if (bad) x.setAttribute("data-dhriti-img", level === "on" ? "blur" : "watch"); else x.removeAttribute("data-dhriti-img");
      }
      explicitCount = Math.max(0, explicitCount + (bad ? 1 : -1));
      say(bad ? "Saved. This picture is blurred from now on." : "Saved. This picture is shown from now on.", 4000);
    };
    const key = (e) => { if (e.key === "Escape") { swallow(e); stopPick(); say("Nothing changed.", 1500); } };
    const block = ["pointerdown", "mousedown", "pointerup", "mouseup"];
    stopPick = () => { removeEventListener("click", click, true); removeEventListener("keydown", key, true); block.forEach((k) => removeEventListener(k, swallow, true)); document.documentElement.style.cursor = ""; stopPick = null; };
    addEventListener("click", click, true); addEventListener("keydown", key, true); block.forEach((k) => addEventListener(k, swallow, true));
    document.documentElement.style.cursor = "crosshair";
  }
  chrome.runtime.onMessage.addListener((m, _s, reply) => {
    if (!m || m.type !== "IMG_PICK" || window.top !== window) return false;
    if (level === "off") reply({ ok: false, error: "the picture check is off" }); else { pick(); reply({ ok: true }); }
    return false;
  });

  const io = new IntersectionObserver((entries) => {
    for (const e of entries) if (e.isIntersecting) { enqueue(e.target); io.unobserve(e.target); }
  }, { rootMargin: "400px" });
  const watchImg = (img) => { if (!seen.has(img)) io.observe(img); };

  (async () => {
    level = self.__dhriti ? await self.__dhriti.level("image_blur") : "on";
    if (level === "off") return;
    const ALL = "img, video[poster], " + BACK;
    document.querySelectorAll(ALL).forEach(watchImg);
    new MutationObserver((muts) => {
      for (const m of muts) {
        for (const n of m.addedNodes) {
          if (n.nodeType !== 1) continue;
          if (n.matches(ALL)) watchImg(n);
          n.querySelectorAll(ALL).forEach(watchImg);
        }
        if (m.type === "attributes" && (m.target.tagName === "IMG" || m.target.tagName === "VIDEO")) {
          // Pinterest and others reuse one <img> for many pictures: an old blur must not stay on the new one
          m.target.removeAttribute("data-dhriti-img");
          seen.delete(m.target); io.unobserve(m.target); watchImg(m.target);
        }
      }
    }).observe(document.documentElement, { childList: true, subtree: true, attributes: true, attributeFilter: ["src", "srcset", "poster"] });
  })();
})();
