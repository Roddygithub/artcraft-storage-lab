# Detached editing window — copy to the system clipboard (2026-11-29)

## The problem, measured

Copy from an editor to the OS clipboard has never worked in the Seahub-hosted
deployment. The cause was re-measured here rather than cited:

- The editor lives in `office_frame`, an iframe Seahub creates with
  `allowFullScreen` and **no `allow` attribute**.
- With no delegation, `clipboard-write` is `denied` in that frame and in every
  descendant, and **granting the permission changes nothing** — a document
  cannot lift a denial inherited from an ancestor. The probe asserts exactly
  that as its control.

So the framed editor can never copy. Patching Seahub's front end is forbidden by
this project, and serving the bridge same-origin with Seahub would be a real
security regression (the editor bundle would share Seahub's origin and session).

## What was built instead

A **separate window** on the bridge origin:

1. The framed host page shows a "⧉ separate window" button.
2. Clicking it opens `/detached` top-level. That document is not framed by
   Seahub, so the policy inheritance does not apply: `clipboard-write` is
   available (state `prompt`, granted by the browser on the Copy click).
3. The opener hands its page config — including the WOPI token — to the window
   over `postMessage`, after checking `event.origin` and `event.source`.
   The token never appears in a URL and **nothing is stored server-side**, which
   also keeps the scheme correct with two gunicorn workers.
4. The window releases nothing and the framed page releases its WOPI lock,
   reports the hand-off and blanks its iframe, so only one place edits the file.
5. Saving, versioning and reopening work in the window exactly as before.

Hardening kept from the existing design: `/detached` is served with
`frame-ancestors 'none'` (it must never be framable), `default-src 'none'`,
same-origin scripts/frames only, and an explicit
`Permissions-Policy: clipboard-write=(self), clipboard-read=(self)`. No new
endpoint accepts a token.

## Result

| Campaign | Result |
| --- | --- |
| `popout_probe.py` on production | **17/17** (`popout.json`) |
| Framed editing regression (`BROWSER_ONLY_EDITOR=deckcraft`) | **15/15** (`browser-pptx-regression.json`) |
| `tests/bridge/test_bridge.py` | 35/35 (2 new detached-window tests) |
| Node host/shim tests | pass |

The probe covers: framed clipboard denied → grant cannot lift it → window opens
on the bridge origin → document loads → clipboard not denied in the window and
in its editor frame → marker written and read back → typed edit, `Ctrl+S`, new
Seafile version attributed to the opener, marker present in the saved bytes →
framed page reports the hand-off and stops editing.

## What is NOT proven

- A human clicking **Copy** in a real desktop browser. The automation grants
  `clipboard-write`/`clipboard-read` to make the round-trip deterministic; in a
  desktop browser the state is `prompt` and Chrome grants it on user activation.
  This is the remaining hardware-acceptance step.
- That a specific editor menu item is wired to that path. The probe proves the
  editor frame *may* use `navigator.clipboard`; the editor's own Copy command is
  its code, not ours.
- Copy inside the Seahub-framed editor. That stays impossible without a Seahub
  patch.

## Deployment and rollback

Image `craft-bridge:local`
`sha256:51d5dcf1a3d4…` replaced `sha256:7e3e72d3bc6c…`; the old image is kept
locally as `craft-bridge:2026-11-29-pptx`. Rollback:

```sh
pct exec 116 -- bash -lc 'docker tag craft-bridge:2026-11-29-pptx craft-bridge:local'
pct exec 116 -- bash -lc 'cd /opt/craft-bridge && docker compose up -d'
```

`compose.yml` did not change.

## Verify

```sh
cd lab/real-seafile/results/2026-11-29-bridge-popout
sha256sum -c SHA256SUMS
python3 verify.py
```
