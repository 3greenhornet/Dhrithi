# Dhriti browser extension — install and verify

The Manifest V3 extension for Chrome, Edge and Brave works with the local
Dhriti daemon. It includes the quiet wall, goal-aware Focus Bar, Butler
event notices, an intervention explanation page, and a popup delivery
self-test. The wall is quiet by default; when a rule intervenes, the
receipt explains the decision rather than hiding the reason.

## 1. Start the local app

On Windows, use the repository's Dhriti launcher if it is already set up.
The command-line route is documented in the root README under **Start**.
The local bridge listens on `http://127.0.0.1:7311`.

If the native host has not been installed yet, install it once from the
repository root:

```powershell
python -m dhriti.native_host --install
```

## 2. Configure the local bridge

The daemon creates a token at `~/.dhriti/bridge_token` (or under
`$DHRITI_HOME/bridge_token`). Configure the extension with that local
token as described in `extension/config.js`. Do not share or publish it.

## 3. Load the extension

Chrome / Edge / Brave → `chrome://extensions` → enable **Developer mode** →
**Load unpacked** → select this repository's `extension/` folder.

The extension badge indicates its current state; a dormant badge is not
a judgement about the current page.

## 4. Verify notification delivery

Open the Dhriti extension popup and choose **Test notification**. The
popup reports whether the browser accepted or refused the request,
shows the latest result, and keeps the ten most recent Butler delivery
attempts for inspection. Browser acceptance is not proof
that Windows displayed a toast; Focus Assist, notification settings, and
Windows policy may still affect visibility.

Butler event notices are gated by Butler's on-duty setting and their
specific event conditions. Audience nudges have their own frequency
limits. A notification attempt is recorded as accepted or failed; it is
never reported as seen unless that is actually known.

## What an intervention page explains

When Dhriti's browser rule redirects a page, the receipt identifies the
affected item, the check or rule, the reason supplied, the decision
source, available evidence, and the action time (or says when no time was
supplied). It also names the relevant setting and review or recovery path.
If Windows or the browser refused the page, Dhriti says that it detected
the refusal rather than claiming to have created the external policy.

A report records a possible mistake. It does not silently remove a
user-owned list entry or change a promise.

## Boundaries

- No OS-wide keylogging.
- Browser capture is limited to enabled surfaces and follows the
  selective-capture and privacy rules documented in the root README.
- The extension cannot override Windows administrator policy, Focus
  Assist, or browser-managed policy.
- A missing goal is not, by itself, a reason to block or label activity
  off-focus.

