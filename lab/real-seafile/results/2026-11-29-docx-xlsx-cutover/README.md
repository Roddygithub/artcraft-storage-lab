# DOCX/XLSX production widening — 2026-11-29

Same day as the PPTX-only cutover, the production edit list on the real pve01
homelab was widened to the other two office formats:

```python
OFFICE_WEB_APP_FILE_EXTENSION = ()                     # unchanged: no view tokens
OFFICE_WEB_APP_EDIT_FILE_EXTENSION = ("pptx", "docx", "xlsx")
```

DOCX now opens in WordCraft v0.13.2, XLSX in GridCraft v0.14.2, PPTX in
DeckCraft v0.16.0. Nothing else changed: no bridge image change, no new
snapshot (the thin pool was near 75 %), one settings edit plus its backup.

## Why this is safe to widen

Two properties, both measured here rather than assumed:

1. **Read-only viewers still get nothing.** `OFFICE_WEB_APP_FILE_EXTENSION = ()`
   keeps every `get_wopi_dict()` call site closed, so a read-only share
   recipient receives no WOPI route and no token for **any** of the three
   formats — only "Online view is not applicable to this file format" and a
   Download link. That is what keeps Seahub 12 `PutFile` (which ignores the
   token's `can_edit`) out of untrusted hands.
2. **The owner's route picks the right editor per extension.** Verified from
   the frames Seahub actually rendered, not from the discovery document.

The widening is extension-wide — there is no per-library canary — so this probe
is the gate: if a reader ever acquired a route, the format would have to come
back out.

## Results

| Campaign | Result |
| --- | --- |
| `run_browser.py`, `BROWSER_ONLY_EDITOR=wordcraft` | **24/24** (`browser-wordcraft.json`) |
| `run_browser.py`, `BROWSER_ONLY_EDITOR=gridcraft` | **27/27** (`browser-gridcraft.json`) |
| `routing_probe.py`, three formats | **18/18** (`routing.json`) |

Each browser run covers: open from the Seafile file list → typed edit → save →
new version attributed to the opener → saved bytes contain the marker → fresh
browser context reopens with byte-identical content → a second edit saved as a
further version → both markers still present, `downloads=0`.

## Retained proof

- `browser-wordcraft.json`, `browser-gridcraft.json` — sanitized assertions with
  `detail` kept.
- `routing.json` — 18/18, sanitized.
- The saved artifacts for both formats (`*-original`, `*-first-relay`,
  `*-first-readback`, `*-second-readback`), so the relay/readback equality is
  checkable from the bytes.
- Screenshots: opened, typed, saved, reopened, reopened-saved for both editors;
  owner and reader views for all three formats.
- `routing_probe.py` — the probe as run; credentials come from the environment.
- `provenance.json`, `SHA256SUMS`, `verify.py`.

## Verify

```sh
cd lab/real-seafile/results/2026-11-29-docx-xlsx-cutover
sha256sum -c SHA256SUMS
python3 verify.py
```

## What is still open

- **GPT final gate**: pending; `UPSTREAM_STATUS` stays `LOCKED`.
- **Fidelity**: the corrected comparator covers one synthetic fixture per format
  (DOCX 18/18, XLSX 12/12 with charts `NOT_SUPPORTED`, PPTX 10/10). Broad
  arbitrary-document fidelity is not claimed; WordCraft saves the typed marker as
  a new first paragraph and GridCraft rewrites default style attributes.
- **Clipboard copy editor→OS** is still blocked inside Seahub's WOPI iframe; see
  the bridge window work in `lab/real-seafile/results/2026-11-29-bridge-popout/`.
- The ARTCRAFT allowlisted repo keeps its legacy route for these extensions
  (ARTCRAFT outranks WOPI); that behaviour is unchanged and untested here.
