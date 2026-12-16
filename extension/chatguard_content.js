/*
 * chatguard_content.js: AI-chat watcher (tester feature "chat_guard").
 *
 * Never blocks, redirects, or edits the chat or its input box.
 *  - watch: each prompt you send is measured by the daemon (local
 *    embedding model): closeness to today's plan, drift from how this
 *    conversation started, learning vs delegating. A corner readout
 *    shows the numbers with buttons to correct them; corrections are
 *    stored as training examples (vectors only, no text).
 *  - on: additionally, an answer to an off-plan prompt is folded once it
 *    has stopped changing for ~2 s. One click shows it again.
 * Prompt text goes to the loopback daemon only; the ledger stores a hash.
 */
(() => {
  "use strict";
  if (window.__dhritiChatWatch) return;
  window.__dhritiChatWatch = true;

  // Remove anything left by the pre-2026-12 guard.
  document.querySelectorAll(".dhriti-sealed").forEach((n) => n.classList.remove("dhriti-sealed"));
  document.querySelectorAll(".dhriti-card").forEach((n) => n.remove());

  const host = location.hostname;
  const SITE = {
    "chatgpt.com": { user: '[data-message-author-role="user"]', bot: '[data-message-author-role="assistant"]' },
    "chat.openai.com": { user: '[data-message-author-role="user"]', bot: '[data-message-author-role="assistant"]' },
    "claude.ai": { user: '[data-testid="user-message"]', bot: '.font-claude-response, .font-claude-message, [data-is-streaming]' },
    "gemini.google.com": { user: "user-query", bot: "model-response" },
    "chat.deepseek.com": { user: null, bot: ".ds-markdown" },
  }[host] || { user: null, bot: null };

  const level = () => (self.__dhriti ? self.__dhriti.level("chat_guard") : Promise.resolve("watch"));
  const ask = (type, body) => new Promise((res) => {
    try { chrome.runtime.sendMessage({ type, body }, (r) => res(r || { ok: false, error: chrome.runtime.lastError && chrome.runtime.lastError.message })); }
    catch (e) { res({ ok: false, error: String(e) }); }
  });
  const thread = () => location.pathname.replace(/\/+$/, "") || "/";

  // ------------------------------------------------------------ readout
  let box = null;
  function ensureBox() {
    if (box && document.documentElement.contains(box)) return box;
    box = document.createElement("div");
    box.id = "dhriti-chatwatch";
    box.attachShadow({ mode: "open" }).innerHTML = `
      <style>
        :host { all: initial; position: fixed; right: 14px; bottom: 86px; z-index: 2147483000; font: 12px/1.35 system-ui, sans-serif; }
        .b { background: rgba(14,16,28,.92); color: #e6e8f2; border: 1px solid rgba(139,120,246,.45); border-radius: 12px;
             padding: 8px 10px; max-width: 270px; box-shadow: 0 6px 20px rgba(0,0,0,.35); }
        .h { display: flex; justify-content: space-between; gap: 8px; align-items: center; font-weight: 600; letter-spacing: .02em; }
        .x { cursor: pointer; opacity: .6; background: none; border: 0; color: inherit; font-size: 13px; }
        .r { margin-top: 4px; color: #b9bdd3; }
        .v-on_plan { color: #6ee7b7; } .v-off_plan { color: #fca5a5; } .v-unsure, .v-no_plan { color: #fcd34d; }
        .l { margin-top: 6px; display: flex; flex-wrap: wrap; gap: 4px; }
        .l button { font: inherit; font-size: 11px; background: rgba(255,255,255,.06); color: #cfd3e6; border: 1px solid rgba(255,255,255,.12);
                    border-radius: 999px; padding: 2px 8px; cursor: pointer; }
        .l button:disabled { opacity: .45; cursor: default; }
        .min .r, .min .l { display: none; }
      </style><div class="b"><div class="h"><span class="t">Dhriti · chat watcher</span><button class="x" title="Collapse">–</button></div>
      <div class="r"></div><div class="l"></div></div>`;
    const root = box.shadowRoot;
    root.querySelector(".x").onclick = () => root.querySelector(".b").classList.toggle("min");
    document.documentElement.appendChild(box);
    return box;
  }
  const pct = (x) => (x == null ? "–" : Math.round(x * 100));
  const VERDICT = { on_plan: "on plan", off_plan: "off plan", unsure: "unclear", no_plan: "no plan sealed today" };

  // Results now go to the one Dhriti chip (focus_bar.js); this script draws no box of its own.
  document.querySelectorAll("#dhriti-chatwatch").forEach((n) => n.remove());
  function show(res) {
    if (window.__dhritiFocus) {
      if (!res || !res.ok) window.__dhritiFocus.report({ title: "Chat check: not measured", why: (res && res.error) || "no reply", short: "chat: not measured" });
      else window.__dhritiFocus.report({ title: "Chat: message seen, judging the reply…", why: "", short: "chat: judging" });
      return;
    }
    const root = ensureBox().shadowRoot;
    root.querySelector(".b").classList.remove("min");
    const r = root.querySelector(".r"), l = root.querySelector(".l");
    if (!res.ok) { r.textContent = "Not measured: " + (res.error || "unknown"); l.replaceChildren(); return; }
    r.innerHTML = "";
    const line = (txt, cls) => { const d = document.createElement("div"); d.textContent = txt; if (cls) d.className = cls; r.append(d); };
    line(`Plan match ${pct(res.plan_sim)} → ${VERDICT[res.verdict] || res.verdict}`, "v-" + res.verdict);
    if (res.thread_sim != null) line(`Same topic as this chat's start: ${pct(res.thread_sim)}`);
    line(`Mode: ${res.mode}${res.mode !== "unclear" ? ` (margin ${pct(Math.abs(res.mode_margin))})` : ""}`);
    if (res.thresholds && res.thresholds.learned_from) line(`Thresholds learned from ${res.thresholds.learned_from} of your labels`);
    l.replaceChildren(...[["on_plan", "it is on plan"], ["off_plan", "it is off plan"], ["learning", "I'm learning"], ["delegating", "I'm delegating"]]
      .map(([lab, txt]) => {
        const b = document.createElement("button"); b.textContent = txt;
        b.onclick = async () => {
          b.disabled = true;
          const a = await ask("CHAT_LABEL", { check_id: res.check_id, label: lab });
          b.textContent = a.ok ? "saved" : "failed";
        };
        return b;
      }));
    clearTimeout(show.t);
    show.t = setTimeout(() => root.querySelector(".b").classList.add("min"), 15000);
  }

  // ------------------------------------------------------ fold an answer
  function lastBot() {
    if (!SITE.bot) return null;
    const all = document.querySelectorAll(SITE.bot);
    let n = all[all.length - 1] || null;
    if (n && host === "chat.deepseek.com") n = n.parentElement || n;
    return n;
  }
  // Resolves with the new assistant node once its text stops changing (~2 s).
  function waitReply(before) {
    return new Promise((resolve) => {
      const t0 = Date.now();
      let last = -1, stable = 0;
      const iv = setInterval(() => {
        const n = lastBot();
        if (Date.now() - t0 > 180000) { clearInterval(iv); resolve(null); return; }
        if (!n || n === before) return;
        const len = (n.textContent || "").length;
        const streaming = n.getAttribute && n.getAttribute("data-is-streaming") === "true";
        stable = len > 0 && len === last && !streaming ? stable + 1 : 0;
        last = len;
        if (stable >= 3) { clearInterval(iv); resolve(n); }
      }, 700);
    });
  }
  function fold(n, res) {
    if (n.dataset.dhritiFolded) return;
    n.dataset.dhritiFolded = "1";
    const card = document.createElement("div");
    card.style.cssText = "margin:8px 0;padding:10px 14px;border:1px dashed rgba(139,120,246,.6);border-radius:10px;" +
      "font:13px system-ui,sans-serif;color:inherit;display:flex;gap:12px;align-items:center;justify-content:space-between";
    const txt = document.createElement("span");
    txt.textContent = `Answer folded: ${res.tracker ? res.tracker.off_in_a_row : "several"} replies in a row off today's focus (${res.why || "off focus"}).`;
    const btn = document.createElement("button");
    btn.textContent = "Show answer";
    btn.style.cssText = "font:inherit;cursor:pointer;padding:4px 10px;border-radius:8px;border:1px solid currentColor;background:transparent;color:inherit";
    const prev = n.style.display;
    btn.onclick = () => { n.style.display = prev; card.remove(); };
    n.style.display = "none";
    n.parentNode.insertBefore(card, n);
  }

  // -------------------------------------------------- detect prompts sent
  const recent = new Map();
  async function onPrompt(text) {
    try { if (!chrome.runtime.id) return; } catch (_) { return; }   // cut off by an extension update
    text = (text || "").trim();
    if (text.length < 3) return;
    const key = text.slice(0, 200);
    if (recent.has(key) && Date.now() - recent.get(key) < 15000) return;
    recent.set(key, Date.now());
    const lv = await level();
    if (lv === "off") return;
    const before = lastBot();
    const res = await ask("CHAT_CHECK", { prompt: text, host, thread: thread() });
    show(res);
    // Judge the exchange, not the prompt: a short "I don't understand" is
    // on focus when the answer is about the goal. One reply never acts;
    // only several off-focus replies does (limit on the tester page).
    const node = await waitReply(before);
    const reply = node ? (node.innerText || node.textContent || "").slice(0, 1500) : "";
    const j = await new Promise((res) => chrome.runtime.sendMessage({ type: "DAEMON_CALL", path: "/api/focus/judge", body: { text: `User: ${text}\nAssistant: ${reply}`, kind: "chat", surface: "chat", key: host + thread() } }, (r) => res(r || { ok: false })));
    showFocus(j);
    if (!j || !j.ok || j.action !== "remind") return;
    const F = window.__dhritiFocus;
    if (lv === "on" && node) fold(node, j);
    if (F) F.prompt({ mode: "banner", surface: "chat", title: `${j.tracker.off_in_a_row} replies in a row off today's focus`,
      why: `Last one: ${j.why}. The chat is not blocked.`, onFocusHash: j.text_sha256, grantMinutes: 20, backLabel: "Dismiss" });
  }

  function showFocus(j) {
    if (window.__dhritiFocus) {
      if (!j || !j.ok) return window.__dhritiFocus.report({ title: "Chat reply: not judged", why: (j && j.error) || "no reply", short: "chat: not judged" });
      if (j.verdict === "no_focus") return window.__dhritiFocus.report({ title: "Chat reply: not judged", why: "No focus goal today. Add one above.", short: "no goal" });
      const v = j.verdict === "on" ? "on" : j.verdict === "off" ? "off" : "unsure";
      const n = j.tracker ? j.tracker.off_in_a_row : 0;
      return window.__dhritiFocus.report({ verdict: v, surface: "chat", hash: j.text_sha256,
        title: `Chat reply: ${v === "on" ? "on focus" : v === "off" ? "off focus" : "unclear"}${j.score != null ? " (" + pct(j.score) + "%)" : ""} · judged by ${String(j.by || "").replace("llm:", "online model ")}`,
        why: (j.why ? j.why + ". " : "") + `Off-focus replies in a row: ${n}` + (j.limits && j.limits.chat_in_a_row ? ` (a reminder comes at ${j.limits.chat_in_a_row}).` : "."),
        short: `chat ${v === "on" ? "on" : v === "off" ? "off" : "?"} focus` });
    }
    const root = ensureBox().shadowRoot;
    const r = root.querySelector(".r");
    const d = document.createElement("div");
    if (!j || !j.ok) d.textContent = "Focus: not judged (" + ((j && j.error) || "daemon") + ")";
    else if (j.verdict === "no_focus") { d.textContent = "Focus: no goals set today, so nothing is judged. Add one in the focus chip."; d.className = "v-no_plan"; }
    else {
      d.textContent = `Reply vs focus: ${j.verdict}${j.score != null ? " " + pct(j.score) : ""} (${j.by}) · off in a row ${j.tracker ? j.tracker.off_in_a_row : 0}`;
      d.className = j.verdict === "on" ? "v-on_plan" : j.verdict === "off" ? "v-off_plan" : "v-unsure";
    }
    r.append(d);
  }

  // 1) Rendered user messages (most reliable where selectors are known).
  if (SITE.user) {
    const seen = new WeakSet();
    document.querySelectorAll(SITE.user).forEach((n) => seen.add(n)); // history already on the page
    new MutationObserver(() => {
      document.querySelectorAll(SITE.user).forEach((n) => {
        if (seen.has(n)) return;
        seen.add(n);
        setTimeout(() => onPrompt(n.innerText || n.textContent), 300);
      });
    }).observe(document.documentElement, { childList: true, subtree: true });
  }
  {
    // 2) Always also: read the composer when Enter is pressed or a send button is clicked.
    // Sites rename their message elements without notice (Gemini did); this keeps
    // prompts detected either way. onPrompt drops duplicates within 15 s.
    const composerText = () => {
      const a = document.activeElement;
      const c = a && (a.tagName === "TEXTAREA" || a.isContentEditable) ? a : document.querySelector("textarea, [contenteditable='true']");
      return c ? (c.value != null ? c.value : c.innerText) : "";
    };
    document.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey && !e.isComposing) onPrompt(composerText());
    }, true);
    document.addEventListener("click", (e) => {
      const b = e.target && e.target.closest && e.target.closest("button, [role='button']");
      if (b && /send|submit/i.test((b.getAttribute("aria-label") || "") + (b.getAttribute("data-testid") || "") + (b.className || ""))) onPrompt(composerText());
    }, true);
  }

  if (self.__dhriti && self.__dhriti.onChange) {
    self.__dhriti.onChange(async () => { if ((await level()) === "off" && box) { box.remove(); box = null; } });
  }
})();
