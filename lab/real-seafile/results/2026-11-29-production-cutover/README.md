# Production cutover — 2026-11-29

First cutover of the ArtCraft WOPI bridge on the real pve01 homelab. The
production Seafile (LXC 108, native Seafile 12.0.14) now routes **PPTX edit**
through the bridge (LXC 116). DOCX, XLSX and every other format are deliberately
outside the edit list, so their behaviour is unchanged.

This is a scoped rollout of one format, not a general enablement. `UPSTREAM_STATUS`
stays `LOCKED` and the GPT final gate is still pending: nothing here is a final
green light.

## What was run against production

Two independent campaigns, both from this machine over the tailnet:

| Campaign | Result | What it proves |
| --- | --- | --- |
| `run_browser.py`, `BROWSER_ONLY_EDITOR=deckcraft` | **15/15** (`browser.json`) | Open from the Seafile file list → edit in DeckCraft → save → new version attributed to the opener → same-file readback byte-equal to the relay bytes → reopen in a fresh browser context keeps the edit → `downloads=0` |
| `routing_probe.py` | **10/10** (`routing.json`) | Owner PPTX gets the WOPI edit route and token; owner DOCX gets neither; a real read-only share recipient gets neither and sees "Online view is not applicable to this file format" with a Download link |

The routing probe is the security-relevant half: with
`OFFICE_WEB_APP_FILE_EXTENSION = ()`, a read-only recipient cannot obtain a
view token at all. That is what keeps Seahub 12 `PutFile` (which ignores
`can_edit`) out of reach of untrusted viewers.

## Deployed configuration

| Item | Value |
| --- | --- |
| Seahub settings block | `ENABLE_OFFICE_WEB_APP=True`, `OFFICE_WEB_APP_BASE_URL=http://192.168.1.116:8778/wopi/discovery.xml`, `OFFICE_WEB_APP_FILE_EXTENSION=()`, `ENABLE_OFFICE_WEB_APP_EDIT=True`, `OFFICE_WEB_APP_EDIT_FILE_EXTENSION=('pptx',)` |
| Seahub origin | `https://svc-seafile-host.tailb64fb1.ts.net` |
| Bridge origin | `https://pve01.tailb64fb1.ts.net:8445` |
| Bridge image | `craft-bridge:local` `sha256:7e3e72d3bc6c…` — the image validated on LXC 115, not a rebuild (CT 116 was cloned from CT 115) |
| Rollback snapshot | `pct snapshot 108 pre-artcraft-wopi-20261129` (2026-11-29 14:17:28) |

Only one production file changed: the WOPI block appended to
`/opt/seafile/conf/seahub_settings.py` (backup kept as
`seahub_settings.py.pre-artcraft-wopi-20261129`).

## Incidents during the restart

Both were configuration/auth faults introduced by the change itself, both fixed
before the campaigns ran, and both are recorded because they could recur:

1. **502 loop after the first restart.** `seahub_settings.py` was `root:root 600`
   while `seahub.service` runs as `User=seafile`, so Seahub could not read its
   own settings. Fixed with `chown seafile:seafile` + `chmod 640`, then a clean
   systemd start.
2. **500 `PermissionError` on the next start.** Ad-hoc Django commands had left
   root-owned files in `/tmp/seahub_cache`. Fixed with
   `chown -R seafile:seafile /tmp/seahub_cache`.

`seafile` (the file service) stayed up; only Seahub was interrupted.

## Retained proof

- `browser.json` — 15/15 assertions, `detail` kept, sanitized (no accounts, ids
  or query strings).
- `routing.json` — 10/10 assertions, same sanitization.
- `pptx-original.pptx`, `pptx-first-relay.pptx`, `pptx-readback.pptx` — the
  uploaded original, the relay bytes and the same-file readback.
- Seven screenshots covered by `verify.py`: before edit, typed, saved, reopened,
  and the three routing views.
- `routing_probe.py` — the exact probe that produced `routing.json`; it takes
  credentials from the environment and stores none.
- `provenance.json` — commit, source hashes, image digest, settings hash,
  snapshot, incidents.
- `SHA256SUMS` — covers every retained file except itself.

## Verify

```sh
cd lab/real-seafile/results/2026-11-29-production-cutover
sha256sum -c SHA256SUMS
python3 verify.py
```

`verify.py` does not contact production. It re-checks the counts, the required
assertion names, the readback byte equality, screenshot presence, the
open-review fields and that the sanitizer still reports both JSON files clean.

## What is still open

- **GPT final gate**: pending. `UPSTREAM_STATUS=LOCKED` until it passes.
- **Hardware acceptance on the owner's real desktop** (headed Chromium, GTX
  1060): not part of this run.
- **Copy editor → OS** remains blocked by Seahub's own WOPI iframe Permissions
  Policy — a Seahub front-end issue that the no-patch rule leaves open. Paste
  works.
- **Widening to DOCX/XLSX** was a separate authorized change, done the same day;
  this package stays the PPTX-only record. See
  `../2026-11-29-docx-xlsx-cutover/`.
- The old ARTCRAFT gateway is untouched and still wins for its allowlisted repo.
