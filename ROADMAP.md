# ROADMAP

Reset on 2026-10-31 by the re-foundation (`docs/REFOUNDATION-REPORT.md`). The previous 14-phase
plan (gateway + Seahub/fileserver patches + per-app engine patches) is retired; its artifacts stay
under `docs/reviews/` and `integration/` as evidence.

## Done

| What | Evidence |
| --- | --- |
| Decision: zero-patch WOPI editor bridge; owner later authorized ONLYOFFICE retirement and selected ArtCraft as the target suite | report §5; `docs/ONLYOFFICE-RETIREMENT-20261108.md` |
| Bridge prototype + fake-host tests | `bridge/`, `tests/bridge/` (33) |
| Historical Seafile CE 13.0.28 + ONLYOFFICE 9.4 lab, HTTP slice | `lab/real-seafile/results/slice.json` (45/45); not the active candidate |
| Real browser path: 4 unpatched upstream bundles, VectorCraft via shim, DeckCraft/SoundCraft/PhotoCraft/DesignCraft via local ports built in the lab | `results/browser.json` (50/50), screenshots |
| Independent review R2 of the bridge, all HIGH/MEDIUM fixed | report §7, historical suite at review time (30); current suite has 33 |
| Deployment kit | `deploy/bridge/` |
| Upstream drafts (unpublished) | `docs/upstream-drafts/` |

## Active status — production cutover done, updated 2026-11-29

Compact validation/continuation entry point: `docs/VALIDATION-STATE.md`.

ONLYOFFICE is retired by owner instruction (`docs/ONLYOFFICE-RETIREMENT-20261108.md`).
Do not run the historical ONLYOFFICE campaigns below.

**Production cutover ran on 2026-11-29 with explicit owner authorization, and
was widened to all three office formats the same day.** The real pve01 homelab
serves PPTX, DOCX and XLSX editing through the bridge (LXC 116) with
`OFFICE_WEB_APP_FILE_EXTENSION = ()` and
`OFFICE_WEB_APP_EDIT_FILE_EXTENSION = ('pptx', 'docx', 'xlsx')` — WordCraft for
DOCX, GridCraft for XLSX, DeckCraft for PPTX. Production results: PPTX browser
**15/15**, routing probe **10/10** then **18/18** after the widening (read-only
recipients get no route and no token for any format), DOCX **24/24**, XLSX
**27/27**. Rollback anchor `pct snapshot 108 pre-artcraft-wopi-20261129`, plus
`seahub_settings.py.pre-docx-xlsx-20261129` before the widening. Evidence:
`lab/real-seafile/results/2026-11-29-{production-cutover,docx-xlsx-cutover}/`;
runbook, deviations and the two fixed restart incidents:
`deploy/bridge/CUTOVER-pve01.md`.

The same day, a **detached editing window** restored editor→OS clipboard copy
without patching Seahub or sharing its origin (17/17 on production, framed
regression 15/15). Copy inside the Seahub frame is still impossible; a human
Copy click in a desktop browser is the remaining hardware step.

`UPSTREAM_STATUS` stays LOCKED and the GPT gate is still open, so this is a
scoped rollout, not a final green light.

Seafile host platform: the 13.0 arbitration is settled in
`docs/SEAFILE-13.0-UPGRADE-IMPACT.md` §7 — patch 12.0.14 → 12.0.27 first, then
migrate to Docker 13.0.30 on a new LXC with its own volume; the binary 12→13 hop
is rejected. Nothing of it is executed yet.

The latest isolated rootless Seafile CE 12.0.14 replay passes the standard
browser workflow **66/66** and the OCR-gated edit/save/new-version/fresh-reopen
chain for DOCX, XLSX and PPTX. The run recorded **67/83** because the fidelity
comparator counted two comparison defects as feature loss: WordCraft saved the
typed marker as a new first paragraph (shifting every following paragraph) and
GridCraft rewrote default font/border attributes plus the new cell's default
style. A corrected offline re-comparison of the retained bytes finds no
regressions: DOCX 18/18, XLSX 12/12 plus `NOT_SUPPORTED` charts, PPTX 10/10,
i.e. **83/83 accepted checks**. The 2026-11-27 evidence keeps its recorded
verdict; the correction is
`lab/real-seafile/results/2026-11-29-fidelity-comparator-correction/`. This
proves the bounded synthetic save/reopen path; it does not establish broad
document fidelity.

1. Automated isolated candidate: 22/22 offline command groups PASS at
   `0d9ca0cbc0ae70640056c61a8347a30d0f7e82e7` (includes the five evidence
   sanitizer tests). The fresh Seafile CE 13.0.28 lab still has its retained
   HTTP 56/56 and browser 58/58 evidence at source `be51c3b`; isolated CE
   12.0.14 adds 66/66 browser assertions for DOCX, XLSX and PPTX. See the
   dated evidence directories below.
2. Opt-in read-only legacy routes: ODT→WordCraft, ODS/CSV→GridCraft and
   PPSX→DeckCraft have exact-byte, visible-marker and read-only-state checks.
   DOC/XLS are unrouted; their standalone fixture render works, but retained
   Seafile-host behavior is NOT VERIFIED. FODS displays raw XML; FODT/FODP/PPT/
   ODP/PPS remain unrouted. No legacy edit/save or conversion is claimed.
3. Isolated stock Seafile CE 12.0.14 browser edit/save/reopen passes for
   DOCX, XLSX and PPTX (66/66 assertions with retained proof details and
   byte-level relay==readback artifacts for all three formats); the current
   evidence is `lab/real-seafile/results/2026-11-16-seafile12-byteproof/`
   (supersedes the 2026-11-15 replay; the launcher's initial bridge
   startup-order defect was corrected). A host write boundary is documented:
   Seahub PutFile ignores the WOPI token's `can_edit` (CE 12 and 13;
   `docs/security/HOST_PERMISSION_BOUNDARY.md`), so read-only view routes
   need a trusted deployment or a one-line host patch.
   Owner-server access is still unauthenticated: the supplied credentials were
   rejected at login. Read-only inspection found a
   pre-existing patched, repository-scoped ArtCraft route that allowlists the
   synthetic library, plus a separate active legacy gateway service; the
   service's relation to the configured action URL is unverified. Current WOPI
   is disabled. Stock WOPI routing is
   extension-wide, so a test limited to one library requires an isolated
   Seafile 12 instance. GR-059 contains historical legacy-route edit/save
   evidence, not evidence for the current candidate. The route wording was
   corrected and reviewed at `230a47c`; live WOPI behavior remains NOT VERIFIED.
   See
   `docs/reviews/PROJECT-CLOSURE-20261115/OWNER-SERVER-ACCESS-20261115.md`.
4. Remaining: broad document-feature fidelity (the corrected probe covers one
   representative synthetic fixture per format), human HTTPS/WebGPU/clipboard/
   fonts/unload acceptance, and the GPT final gate. Production cutover is done
   for PPTX edit (see above); authenticated owner-server validation of the
   bridge remains open because the supplied owner credentials were rejected. GPT-6 Sol reviewed the evidence/log repair at `98c6bba` and
   returned PROVISIONAL PASS; this was not owner-server WOPI validation or the
   project-wide gate. The comparator correction and the 2026-11-27 replay have
   not received independent GPT review. No converter or LibreOffice product
   path is planned.

## Historical next steps (superseded where they require ONLYOFFICE)

| # | Step | Done when |
| --- | --- | --- |
| 1 | Retain experimental host ports | Historical Rust ports and evidence retained outside the zero-patch candidate. |
| 2 | VectorCraft/FigCraft lab shims | Private earlier-source results: 20/20 VC, 21/21 FC; sanitized retained evidence and final-source review/replay pending. |
| 3 | Real edits and semantic reopen for the zero-patch candidate | Six Craft private runs recorded passing assertions. ONLYOFFICE needs corrected semantic predicates and final fresh reopen. Exact-source retained evidence remains pending. |
| 4 | Media scope | FilmCraft, EffectCraft and LightCraft are explicitly excluded from the candidate; no media route is shipped. |
| 5 | Human pass on HTTPS in a desktop browser (WebGPU, clipboard, fonts, unload guard) | checklist in `lab/real-seafile/README.md`, run by the owner |
| 6 | Bounded ONLYOFFICE vs WordCraft DOCX open/readback comparison | Corrected corpus opened in both editors (3 fixtures each), readback hashes unchanged, no downloads; limited screenshots retained. R2 source review passed; R3 archive findings were repaired and R4 returned a bounded PASS. No edit/save/version or full fidelity claim. Two WordCraft aborted requests remain unexplained; initial ONLYOFFICE 502 cause remains unverified ([GR-083](docs/GR-083-WORDCRAFT-ONLYOFFICE-DOCX-COMPARISON.md)) |
| 7 | Second independent review (R2) of the report and the bridge | findings incorporated |
| 8 | Candidate freeze → forensic review → project-level GPT gate | PENDING; previous PASS wording was incorrect |

## Owner-controlled actions — separate authorization required

* If historical GR-015 Seahub/`seaf-server` patches remain deployed, assess a rollback plan separately; do not change production in this validation task.
* For a live ArtCraft test, use an isolated Seafile CE 13+ test instance or obtain separate authorization for any production compatibility change and bridge deployment.
* Consider upstream drafts only after the project GPT gate passes and the owner explicitly authorizes publication.

## Out of scope

SeaDrive workflows. WebDAV clients. Nextcloud/ownCloud adapters (dropped by the report: WOPI
already exists there; the bridge is reusable as is). Re-implementing Seafile. Thirteen per-app
Seafile plugins.
