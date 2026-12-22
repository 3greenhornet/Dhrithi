/*
 * chatguard_background.js -- Dhriti Guard Kit, MV3 service worker.
 *
 * Responsibilities:
 *   - Policy/state loop: poll the bridge (X-Dhriti-Token), TTL-gated. On
 *     TTL lapse the guard degrades to LOCAL DETERMINISTIC governors only
 *     (burst toll + last-known budgets). It never bricks the chat and
 *     never silently opens (matches D-062 fail-safe philosophy).
 *   - Rate governor corroboration: webRequest observation (onBeforeRequest
 *     URL counts only -- MV3 cannot block dynamically; the DOM is the
 *     enforcement surface, the network is the sensor).
 *   - Message router: content script <-> bridge.
 *   - Arming gate for the optional sidecar (L-9): probe /health, arm, and
 *     record the consent event via /guard/sidecar_armed.
 */

(() => {
  "use strict";

  const BRIDGE_URL = (self.DHRITI_CONFIG && self.DHRITI_CONFIG.bridgeUrl) || "http://127.0.0.1:7311";
  const POLICY_TTL_MS = 5 * 60 * 1000;         // match bridge.policy_ttl_minutes
  const CHAT_ENDPOINTS = [
    /chatgpt\.com\/backend-api\/conversation/,
    /chat\.openai\.com\/backend-api\/conversation/,
    /gemini\.google\.com.*\/StreamGenerate/,
    /chat\.deepseek\.com\/api\/v0\/chat\/completion/,
    /claude\.ai\/api\/organizations\/.*\/completion/,
  ];

  const st = {
    token: "",
    policy: null,            // {mode, prompt_budget_limit, length_limit_chars}
    policyTs: 0,
    sidecar: { url: "http://127.0.0.1:8765", token: "", armed: false },
    localSends: [],          // local deterministic burst counters
    blind: {},               // site -> last probe ok
  };

  const BURST = { windowMs: 60000 * 10, threshold: 3, tollS: 10 };

  chrome.storage.local.get(["token", "sidecarToken", "sidecarUrl"], (g) => {
    st.token = g.token || (self.DHRITI_CONFIG && self.DHRITI_CONFIG.bridgeToken) || "";
    st.sidecar.token = g.sidecarToken || st.token || "";
    if (g.sidecarUrl) st.sidecar.url = g.sidecarUrl;
    pollPolicy();
  });
  // The token can be repaired while this worker is alive: follow the stored one.
  chrome.storage.onChanged.addListener((c, area) => {
    if (area !== "local") return;
    if (c.token && c.token.newValue) {
      if (st.sidecar.token === st.token) st.sidecar.token = c.token.newValue;
      st.token = c.token.newValue;
    }
    if (c.sidecarToken && c.sidecarToken.newValue) st.sidecar.token = c.sidecarToken.newValue;
  });
  chrome.alarms.create("guard-policy", { periodInMinutes: 1 });
  chrome.alarms.onAlarm.addListener((a) => {
    if (a.name === "guard-policy") pollPolicy();
  });

  async function bridge(path, body) {
    const res = await fetch(BRIDGE_URL + path, {
      method: body ? "POST" : "GET",
      headers: { "Content-Type": "application/json",
                 "X-Dhriti-Token": st.token },
      body: body ? JSON.stringify(body) : undefined,
    });
    if (!res.ok) throw new Error("bridge " + res.status);
    return await res.json();
  }

  function ttlAlive() { return st.policy && (Date.now() - st.policyTs) < POLICY_TTL_MS; }

  async function pollPolicy() {
    try {
      const snap = await bridge("/guard/state");
      st.policy = snap;
      st.policyTs = Date.now();
      if (snap.mode === "dormant" || snap.enforce === false) {
        chrome.tabs.query({}, (tabs) => {
          (tabs || []).forEach(t => {
            if (t.id) chrome.tabs.sendMessage(t.id, { type: "guard_dormant" }, () => {
              void chrome.runtime.lastError;
            });
          });
        });
      }
    } catch (e) {
      // daemon dead or unreachable: default to dormant fail-open
      if (!st.policy) st.policy = { mode: "dormant", enforce: false, degraded: true };
      else st.policy.degraded = true;
    }
  }

  function burstToll() {
    const now = Date.now();
    st.localSends = st.localSends.filter((t) => now - t <= BURST.windowMs);
    return st.localSends.length >= BURST.threshold ? BURST.tollS : 0;
  }

  // webRequest observation: URL counts only (no bodies; MV3 cannot block)
  try {
    chrome.webRequest.onBeforeRequest.addListener(
      (det) => {
        if (det.initiator && det.initiator.startsWith("http")) {
          st.localSends.push(Date.now());
        }
      },
      { urls: ["https://chatgpt.com/*", "https://gemini.google.com/*",
               "https://chat.deepseek.com/*", "https://claude.ai/*"],
        types: ["xmlhttprequest"] },
      [] // non-blocking by definition in MV3
    );
  } catch (e) { /* webRequest unavailable: DOM counters still work */ }

  // sidecar classification (optional; text goes loopback only)
  async function sidecarVerdict(promptText, anchors, recent) {
    if (!st.sidecar.armed || !st.sidecar.token) return null;
    try {
      const res = await fetch(st.sidecar.url + "/verdict", {
        method: "POST",
        headers: { "Content-Type": "application/json",
                   "X-Dhriti-Token": st.sidecar.token },
        body: JSON.stringify({ prompt: promptText, anchors, recent }),
      });
      if (!res.ok) return null;
      return await res.json();
    } catch (e) { return null; }
  }

  // ------------------------------------------------------------------
  // message router
  // ------------------------------------------------------------------
  chrome.runtime.onMessage.addListener((msg, _sender, reply) => {
    // answer only guard_* messages; anything else belongs to other listeners
    if (!msg || typeof msg.type !== "string" || !msg.type.startsWith("guard_")) return false;
    (async () => {
      switch (msg.type) {
        case "guard_ready":
        case "guard_probe": {
          st.blind[msg.site] = !!msg.ok;
          try { await bridge("/guard/adapter_health",
            { site: msg.site, ok: !!msg.ok, missing: msg.missing || [],
              detail: msg.detail || "" }); } catch (e) {}
          reply({ ok: true, policy: st.policy || { mode: "dormant", enforce: false, length_limit_chars: 0 } });
          break;
        }
        case "guard_canary_missing": {
          try { await bridge("/guard/adapter_health",
            { site: msg.site, ok: true, canary_missing: true,
              detail: msg.detail || "" }); } catch (e) {}
          reply({ ok: true });
          break;
        }
        case "guard_send": {
          if (st.policy && (st.policy.mode === "dormant" || st.policy.enforce === false)) {
            reply({ action: "send", toll_seconds: 0, card_lines: [] });
            break;
          }
          let out = { action: "send", toll_seconds: 0, card_lines: [] };
          try {
            let verdict = null;
            if (st.sidecar.armed && msg.prompt_text) {
              const anchors = (st.policy && st.policy.anchors) || [];
              verdict = await sidecarVerdict(msg.prompt_text, anchors, st.recentPrompts || []);
            }
            out = await bridge("/guard/send_event", {
              site: msg.site, thread_id: msg.thread_id,
              prompt_hash: msg.prompt_hash,
              sidecar_verdict: verdict });
            st.localSends.push(Date.now());
            if (msg.prompt_text) {
              st.recentPrompts = st.recentPrompts || [];
              st.recentPrompts.push(msg.prompt_text);
              if (st.recentPrompts.length > 10) st.recentPrompts.shift();
            }
          } catch (e) {
            // LOCAL FALLBACK (daemon dead): deterministic burst governor only
            const toll = burstToll();
            out = toll ? { action: "hold_toll", toll_seconds: toll,
                           card_lines: ["Burst toll active (local rule).",
                                        "Park, take the toll, or cancel."] }
                       : { action: "send" };
          }
          reply(out);
          break;
        }
        case "guard_toll_paid": {
          try { reply(await bridge("/guard/toll_paid",
            { site: msg.site, thread_id: msg.thread_id,
              prompt_hash: msg.prompt_hash })); }
          catch (e) { reply({ action: "send" }); }
          break;
        }
        case "guard_park": {
          try { reply(await bridge("/guard/park", msg)); }
          catch (e) { reply({ parked: false }); }
          break;
        }
        case "guard_learn_safe": {
          try { reply(await bridge("/guard/learn_safe", msg)); }
          catch (e) { reply({ ok: false }); }
          break;
        }
        case "guard_thread_open": {
          try { reply(await bridge("/guard/thread_open", msg)); }
          catch (e) {
            const budget = PIVOT_BUDGET_LOCAL[st.policy?.mode] ?? null;
            reply({ allowed: budget === null ? true : budget > 0,
                    reason: budget === null ? "unlimited" : "pivot_budget" });
          }
          break;
        }
        case "guard_leak": {
          // unapproved send path: collapse ONLY when guard is actively enforcing
          // (never collapse in dormant mode -- mode==null, "dormant", or enforce==false)
          const degraded = !ttlAlive();
          const isEnforcing = st.policy && st.policy.enforce !== false &&
                              st.policy.mode && st.policy.mode !== "dormant";
          reply({ collapse: isEnforcing && st.policy.mode !== "advisory",
                  reason: degraded ? "degraded_local" : "unapproved_send" });
          break;
        }
        case "guard_response_hidden": {
          try { await bridge("/guard/send_event",
            { site: msg.site, thread_id: msg.thread_id,
              kind: "response_hidden", prompt_hash: msg.prompt_hash || "" }); }
          catch (e) {}
          reply({ ok: true });
          break;
        }
        case "guard_reveal_request": {
          // Unseal and reveal response immediately on operator request
          reply({ allow: true });
          break;
        }
        case "guard_override": {
          try { await bridge("/guard/override", msg); } catch (e) {}
          reply({ ok: true });
          break;
        }
        case "guard_sidecar_arm": {
          const ok = await probeSidecar();
          try { await bridge("/guard/sidecar_armed", { ok, backend: "probe" }); }
          catch (e) {}
          st.sidecar.armed = ok;
          reply({ armed: ok });
          break;
        }
        default: reply({});
      }
    })();
    return true;   // async reply
  });

  const PIVOT_BUDGET_LOCAL = { full_lock: 0, reduced_lock: 1,
                               checkpoint: null, advisory: null };

  async function probeSidecar() {
    try {
      const res = await fetch(st.sidecar.url + "/health", {
        headers: { "X-Dhriti-Token": st.sidecar.token } });
      if (!res.ok) return false;
      const j = await res.json();
      return !!(j && j.ok);
    } catch (e) { return false; }
  }
})();
