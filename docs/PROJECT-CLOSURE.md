# Current project closure ledger

**Current override (2026-11-08):** the owner authorized ONLYOFFICE retirement;
see [retirement evidence](ONLYOFFICE-RETIREMENT-20261108.md). Its regression
and coexistence requirements below are historical and no longer block closure.
The active lab now targets Craft only. Missing office-format coverage, HTTPS
acceptance, exact-source evidence and independent final review remain open.

## Detached window — clipboard copy restored — 2026-11-29

Copy from the editor to the OS clipboard had been blocked since the first
Seahub deployment. Re-measured on 2026-11-29: Seahub's WOPI iframe has no
`allow` attribute, so `clipboard-write` is `denied` in the bridge frame and
everything under it, and a programmatic grant cannot lift an inherited denial.

A **separate window** on the bridge origin fixes it without patching Seahub and
without sharing its origin: `/detached` is served top-level with
`frame-ancestors 'none'`, the opener hands its config over `postMessage` (origin
and source checked), nothing is stored server-side and the token never appears
in a URL. The framed page releases its lock, reports the hand-off and stops
editing. Production probe **17/17** (window permissions, clipboard round-trip,
typed edit + save + new version from the window), framed PPTX regression
**15/15** after the image change, bridge tests 35/35.

Still open: a human clicking Copy in a desktop browser (the automation grants
the permission; a desktop browser grants it on that click), and copy *inside*
the Seahub frame, which needs a Seahub front-end patch or same-origin hosting —
both refused. Evidence: `lab/real-seafile/results/2026-11-29-bridge-popout/`.

## Production cutover — 2026-11-29 (PPTX, then DOCX/XLSX)

With explicit owner authorization, the zero-patch WOPI bridge was deployed to
the real pve01 homelab, for **PPTX edit only**, and widened to **DOCX and XLSX**
the same day. This is the first time a change
was made to the production Seafile (LXC 108, native 12.0.14): one appended WOPI
block in `/opt/seafile/conf/seahub_settings.py`, backed up as
`seahub_settings.py.pre-artcraft-wopi-20261129`, with rollback anchor
`pct snapshot 108 pre-artcraft-wopi-20261129`. The bridge runs in LXC 116 with
the image already validated on LXC 115, served at
`https://pve01.tailb64fb1.ts.net:8445`.

Production evidence, both campaigns from outside the homelab over the tailnet:

| Campaign | Result |
| --- | --- |
| Browser suite (DeckCraft slice) | **15/15** — open → edit → save → new version attributed to the opener → byte-equal readback → fresh-context reopen, `downloads=0` |
| Browser suite DOCX / XLSX after the widening | **24/24** / **27/27**, same chain per format |
| Routing probe | **10/10** for PPTX, **18/18** for three formats — owner routed with token; read-only recipient gets neither route nor token, with the clean "Online view is not applicable to this file format" page |

The read-only result is the security-relevant one: `OFFICE_WEB_APP_FILE_EXTENSION
= ()` leaves no view-token path, which is what keeps the host's `can_edit`-blind
`PutFile` out of untrusted hands. Two restart incidents (settings file readable
only by `root`, `root`-owned `/tmp/seahub_cache`) were fixed during the change;
the file service stayed up throughout.

This does **not** close the ledger: broad document fidelity is still bounded,
human HTTPS/hardware acceptance was not part of this run, the independent review
has not run and the project GPT gate is pending. Copy editor→OS now works in the
detached window (previous section) but not inside the Seahub frame. Evidence:
`lab/real-seafile/results/2026-11-29-production-cutover/` and
`2026-11-29-docx-xlsx-cutover/`; runbook and deviations:
`deploy/bridge/CUTOVER-pve01.md`.

## Fresh CE12 runtime evidence — 2026-11-27

The isolated rootless Seafile CE 12.0.14 replay has a fresh standard 66/66
browser run and an OCR-gated fidelity-probe run. DOCX, XLSX and PPTX each
passed the edit → saved payload/readback equality → new Seafile version →
fresh authenticated editor → exact `/relay/file` bytes → visible OCR marker →
unchanged post-reopen readback chain. Saved package XML contains the typed
marker in all three formats.

The semantic feature comparison is **67/83 passed**. Sixteen supported feature
checks were `ALTERED` (12 DOCX, 4 XLSX); DeckCraft's ten checked features were
preserved, and XLSX charts are recorded `NOT_SUPPORTED`. The strict fidelity
launcher therefore exits nonzero; this is bounded format fidelity, not a full
fidelity pass. Details, sanitized assertions, fixture/save/readback bytes,
screenshots, exact asset manifest and verifier:
[`2026-11-27-ce12-fidelity-probe`](../lab/real-seafile/results/2026-11-27-ce12-fidelity-probe/).

The default desktop probe remains headed Wayland; the isolated launcher uses
headless Chromium inside its private browser container. This runtime is
synthetic CE12 only. The owner server and production LXC were not accessed.
HTTPS/hardware acceptance, production cutover, broad format coverage and the
project GPT gate remain open.

## Fidelity evidence correction — 2026-11-20

The archived 2026-11-18 `37/37` report is historical and not a reproducible
three-format pass: its exact producer scripts and fixture bytes are not
recorded. Recomparison found the retained XLSX has a dangling `Sheet2!B1`
formula rendered as `#REF!`; the fixture is corrected for future runs, while
the old artifact/report remain untouched. Saved DOCX/PPTX artifacts pass the
current semantic comparator with their recorded intentional markers, but
their post-reopen binaries are absent. Reopen fidelity for all three formats
is therefore **NOT_VERIFIED**. The probe now requires authenticated fresh-editor
`/relay/file` bytes, visible marker OCR, and a new Seafile history entry; an API
download cannot substitute. No new runtime replay has been performed.
Details: [`FIDELITY-EVIDENCE-RECONCILIATION-20261120.md`](reviews/FIDELITY-EVIDENCE-RECONCILIATION-20261120.md).

## Current candidate delta — 2026-11-15

ArtCraft is the intended office suite. No production deployment, configuration,
or document-content change was made; the authorized synthetic-library
permission was updated. Retirement authorization is not deployment
authorization. The current candidate retains
the tested core DOCX/XLSX/PPTX workflows and an opt-in **read-only** legacy route
for ODT, ODS, CSV and PPSX. Fresh stock Seafile CE 13.0.28 browser evidence
checks exact bytes, visible fixture semantics and the bridge `read-only` status.
DOC and XLS remain unrouted; standalone bundles render their fixtures, but
Seafile-host behavior is NOT VERIFIED by retained exact-source evidence. FODS
renders raw XML and is unrouted. FODT/FODP/PPT/ODP/PPS also remain unsupported.
Exact-source runnable evidence is in
`lab/real-seafile/results/2026-11-15-seafile-render-readonly/`; per-format states
are in `docs/ONLYOFFICE-REPLACEMENT-MATRIX.md`.

A separate synthetic, rootless Seafile CE 12.0.14 browser replay verified DOCX,
XLSX and PPTX edit → save → new version → fresh-session reopen: 66/66 browser
assertions passed. The replay used the checked-in CE12 launcher and pinned
image. Its screenshots, sanitized assertions, DOCX/PPTX source/readbacks,
static-asset manifest and SHA-256 list are retained in
`lab/real-seafile/results/2026-11-15-seafile12-replay/`. The first launcher
attempt exposed an ordering bug: the bridge started before the DeckCraft route
was added to its editor map. That attempt was not a pass; the corrected replay
passed all three workflows. This isolated evidence does not establish the
workflow on the owner's server.

**Security boundary:** the isolated CE 13.0.28 host accepts a direct `PutFile`
with a read-only WOPI token. The bridge's relay refuses writes when
`UserCanWrite=false`, and the browser shows `read-only`, but the access token is
present in the browser and can be extracted. This is not a host-side security
boundary. The legacy view routes are lab-only until owner decides how to handle
that host behavior; no production deployment or multi-user safety is claimed.

The owner's live Seafile was checked on 2026-11-15. The corrected owner account
is active. The existing synthetic library had no direct user share, so it was
shared read-write to that account under the owner's prior test-library
authorization. The share is confirmed in Seafile's RPC share listing. Its root
contains only synthetic fixtures. This changed library permissions only; no
file contents or server configuration were changed. The live server is Seafile
12.0.14, with the current stateless WOPI bridge disabled. Read-only inspection
found a pre-existing patched Seahub ArtCraft dispatcher with a one-repository
allowlist containing the synthetic library, plus an active legacy
`artcraft-gateway.service`. They belong to the retired third-party-editor
design and are not the current candidate; their connection and runtime behavior
were not tested. Browser authentication and current-bridge edit/save/reopen
remain NOT VERIFIED. Sanitized evidence:
`docs/reviews/PROJECT-CLOSURE-20261115/OWNER-SERVER-ACCESS-20261115.md`.

Independent GPT-6 Sol reviews at `d2379f0`, `9def0bb`, `ad638d1` and
`d263583` returned **PROVISIONAL PASS for the isolated MVP subset only**. The
documentation follow-up at `a8e7149` also received a PROVISIONAL PASS and found
three MINOR wording/link issues; those are corrected in the current follow-up.
The corrected documentation candidate at `546ce0d` received an exact-HEAD
PROVISIONAL PASS with no new MINOR findings. A later read-only owner-server
check found a pre-existing custom Seahub ArtCraft route and active legacy
gateway, scoped to the synthetic library; it was not part of that review. The
current zero-patch WOPI bridge remains disabled. The production-boundary MAJOR
remains disclosed. The follow-up correcting route/gateway wording at `230a47c`
received a separate exact-HEAD PROVISIONAL PASS; both prior MINOR findings were
closed, with none new. These documentation reviews do not verify the live WOPI
workflow. No production readiness or project-wide PASS is claimed.

The evidence follow-up at `98c6bba` received an independent GPT-6 Sol
PROVISIONAL PASS. The prior MAJOR for missing offline logs is closed: all 20
logs are committed, covered by SHA-256, and missing-file/corruption cases fail
the verifier. This bounded review does not change the project-wide gate.

Legacy routes are not edit/save claims. `--viewing` does not add them to
`OFFICE_WEB_APP_EDIT_FILE_EXTENSION`. The project has no LibreOffice product
runtime or conversion path. Reviewed candidate SHA:
`546ce0dd711eade0d9cb253a0fc4389c28ee2617`; its runtime source remains tested at
`be51c3b`. The current changes are documentation-only. Historical GR-059
records a real edit/save/version/reopen through the retired live route, not the
current WOPI candidate. Owner-server current-WOPI editing, hardware acceptance
and the project-wide gate remain open.

The owner requires replacement coverage for every currently configured
ONLYOFFICE format: 15 viewing routes and 3 editing routes. The six-Craft
candidate below is a verified subset, not the complete replacement scope.
See `docs/ONLYOFFICE-REPLACEMENT-MATRIX.md`.

## Historical candidate profile (pre-2026-11-15 revalidation)

The candidate follows AGENTS.md rule 6: no Seafile patch and no editor patch.
It includes the released WordCraft, GridCraft, PdfCraft and CADCraft bundles,
plus VectorCraft/FigCraft with the explicitly declared lab JavaScript shim.
The default lab advertises only DOCX, XLSX, PDF, DXF, SVG and FIGCRAFT.
This historical profile said PPTX remained on ONLYOFFICE. Current evidence
supersedes that statement: the DeckCraft PPTX route is opt-in and has a bounded
edit/save/version/reopen proof. Deployment still defaults to DXF.

DeckCraft, SoundCraft, PhotoCraft and DesignCraft require local Rust shell
ports. They remain experimental drafts and retained evidence, outside this
zero-patch candidate. Their former lab configuration is preserved in
`lab/real-seafile/editors.experimental.json` and
`seahub_settings.experimental.py`; it is not selected by the default launcher.
Media applications and the draw.io stub are also outside the candidate.
This is a scope correction required by rule 6, not validation of those ports.

## Evidence still required before freeze

The recovery audit of `2825f4c` invalidated the previous freeze/completion claim.
Private closure counts below are diagnostic until committed with exact source
identities and independently reviewed. See `FORENSIC-REVIEW-20261108.md`.

| Requirement | Current evidence/state |
| --- | --- |
| WordCraft real edits and semantic fresh reopen | GR-085; safety replay GR-086, HTTP 48/48 + browser 28/28 |
| GridCraft real edits and semantic fresh reopen | 2026-11-08 closure run, HTTP 46/46 + browser 27/27 |
| PdfCraft field edit/save/reopen | 2026-11-08 closure run, HTTP 46/46 + browser 18/18 |
| CADCraft circle edit/save/reopen | 2026-11-08 closure run, HTTP 46/46 + browser 20/20 |
| VectorCraft and FigCraft semantic edits/reopen | 2026-11-08 closure runs, HTTP 46/46 + browser 20/20 (VC), 21/21 (FC) |
| ONLYOFFICE browser edit/save/version regression | Earlier private run: 11 assertions, no final reopen after save two; corrected parser/reopen needs review and replay |
| Reproducible rootless launcher with exact asset identity | Implemented, five offline tests, bounded source review PASS; successful WordCraft real run retained in GR-086 |
| Human HTTPS desktop acceptance | Pending: `lab/real-seafile/README.md` checklist |
| Frozen clean candidate, exact SHA, forensic review | Pending |
| Fresh independent project GPT gate after forensic review | Pending |

GR-078 belongs to the retired `integration/` deployment and is not current
bridge runtime evidence. The historical results remain retained. Bounded
source/evidence reviews do not replace the final project gate.

## Accepted host limit and trust model

On 2026-11-08 the owner selected: **“Accepter cette limite documentée dans le
MVP zéro patch”** in response to the reproduced CheckFileInfo/PutFile race.
A version already changed at preflight is rejected, but a different writer
can commit after that check and before the unconditional host write. Readback
verification cannot reconstruct or prevent that intervening write. Atomic
protection requires a host-enforced conditional write; it is not guaranteed.
The regression in `tests/bridge/test_bridge.py` retains this counterexample.

Seahub also accepts writes with a directly extracted read-only WOPI token.
The bridge checks permissions on its own save path; it cannot fix the host's
direct endpoint. Same-origin editor bundles are trusted code with access to
the host frame, not a sandbox protecting that frame's token. These limits
must remain visible in the final verdict and deployment documentation.

Production upgrades, rollback and deployment remain separate owner-controlled
work; they are not required to close the isolated lab MVP. Upstream remains
LOCKED until a project GPT PASS and separate owner publication approval.
Direct parent work is not Aptarchy completion.

## Blocking coexistence defect found in packaged Seahub 13.0.28

The default mixed WOPI/ONLYOFFICE configuration can leave an Office Online
error in an otherwise generated ONLYOFFICE page. APIJS is present but React
renders the error instead of the editor. Previous HTTP route checks only
looked for APIJS and therefore missed this defect; they now require an empty
Seahub error field. The isolated `--without-wopi` test is diagnostic only and
cannot establish coexistence. Do not deploy the current split configuration.

Local packaged-source audit: `seahub/views/file.py:824–878` attempts WOPI even
for an extension absent from its tuples, sets `return_dict['err']`, and then
passes it to ONLYOFFICE. `frontend/src/view-file-onlyoffice.js:49–50` renders
an error instead of the editor. No standard per-extension configuration fix
was found. The multiple-suite API is Pro-gated and chooses per library rather
than per extension. A compatible unmodified host or another verified native
configuration is required before closure; no host patch or production change
is authorized by this finding.

## Replacement objective clarified by the owner

The owner intends to retire ONLYOFFICE if WordCraft meets the required needs.
It remains the fallback during validation; no removal has been performed.
Priority is now WordCraft durability and document fidelity, then a reviewable
migration/rollback plan. Mixed-suite coexistence is a limitation of the current
host configuration, not evidence that WordCraft's own edit/save chain fails.
It must remain disclosed while ONLYOFFICE is retained.

The new combined six-Craft recovery replay records 119/119 browser assertions
at source `664898f`. Its historical HTTP 46/46 includes two insufficient APIJS
checks; both generated ONLYOFFICE pages fail the subsequently corrected gate.
See `lab/real-seafile/results/2026-11-08-combined-core-recovery/`.

The corrected ONLYOFFICE-only diagnostic completed both real typed saves with
new attributed versions and current-body API readback. It then failed waiting
for the native Find input in the final fresh editor (hidden UI control).
Final fresh semantic reopen remains NOT VERIFIED; this is not a PASS.
The launcher exited 1 and removed its lab containers. No further ONLYOFFICE
replay is planned while priority shifts to WordCraft fidelity. Sanitized checks:
`docs/reviews/PROJECT-CLOSURE-20261108/ONLYOFFICE-DIAGNOSTIC.json`.

## WordCraft replacement readiness follow-up

The focused layout-fixture recovery run records browser **28/28** with actual
DOCX original, first relay/readback and second readback retained. The first
relay equals Seafile readback. Both readbacks preserve referenced header/footer
text, PAGE instructions, table-cell text, explicit page breaks, page geometry
and paragraph style references. The runnable structural verifier and three
parent-inspected screenshots are in
`lab/real-seafile/results/2026-11-08-wordcraft-structure-recovery/`.

This is one synthetic document, not full visual or general DOCX compatibility.
HTTP correctly reports 44 passes and 2 ONLYOFFICE failures; diagnostic collection
does not hide that failure and the runner exits 1 after cleanup. Replacement
readiness still requires the prose/list-format corpus, broader document features,
HTTPS desktop acceptance and final independent gate. No ONLYOFFICE removal or
production change has been performed.

The prose and list/table corpus recovery cases each passed **28/28** browser
assertions at captured source `9a71dff`, while retaining HTTP 44/2 and exit 1.
Both first relay/readback pairs are byte-identical. Their original direct
formatted runs and resolved bullet/decimal list semantics survive both saves,
alongside the earlier bounded structural invariants. Four parent-inspected
screenshots and synthetic DOCX payloads are retained with a runnable verifier:
`lab/real-seafile/results/2026-11-08-wordcraft-corpus-recovery/`.
This extends tested synthetic coverage; it does not prove arbitrary-document
fidelity or authorize retiring ONLYOFFICE. Required real-use formats are being
clarified before a replacement/migration plan is finalized.


## Craft-only recovery replay — 2026-11-08

At exact source `2fb30cd`, a fresh rootless lab passed HTTP **40/40** and
WordCraft Chromium **28/28**, exited 0 and removed its containers. The six
ONLYOFFICE HTTP checks were retired, not repaired or counted as passes.
Two typed saves created attributed Seafile versions; a fresh file-list reopen
between the saves loaded the first persisted bytes. Retained synthetic DOCX
payloads, sanitized checks, screenshots and exact-source hashes are in
[`2026-11-08-craft-only-wordcraft`](../lab/real-seafile/results/2026-11-08-craft-only-wordcraft/README.md).
The structural verifier passes for both saved DOCX files. This is automated
internal HTTP evidence, not HTTPS acceptance or an independent review.
Next implementation priority: upstream DeckCraft PPTX same-format persistence.
Project INCOMPLETE; upstream LOCKED.

## Full default-candidate replay — 2026-11-08

Exact source `8369e8f`: all six default editors passed **119/119** browser
assertions after **40/40** HTTP checks; launcher exit 0, project containers
removed. Compact offline validation passed **18/18 command groups**. Retained
sanitary summaries, synthetic payloads, provenance and integrity verifier:
`lab/real-seafile/results/2026-11-08-all-craft-validation/`. This closes the
combined current-source six-editor replay, not missing formats, HTTPS acceptance
or independent review. Continue from `docs/VALIDATION-STATE.md`.


## Official PPTX and HTTPS recovery — 2026-11-08

At application source `4f4b2dc`, official unmodified DeckCraft v0.16.0 passed
one synthetic title edit → same-file PPTX save → attributed new version →
close → fresh authenticated file-list reopen: **15/15** focused browser checks.
The opt-in `--pptx` combined seven-editor replay passed **132/132** browser
checks after **40/40** HTTP checks. Default routing remains the six-editor
candidate; experimental Rust ports are not involved. The title/marker payloads
and relay/readback equality are retained with provenance and an integrity check.
An Arial fallback warning remains visible; full PPTX fidelity is not claimed.

Current Craft-only WordCraft HTTPS passed HTTP **40/40** and browser **28/28**,
including two attributed saves with a fresh reopen between them. Temporary TLS
routes on desktop/Proxmox were restored by exact before/after comparison. No
production Seafile settings or user documents were changed. The saved screenshot
was inspected and the DOCX structural verifier passed. HTTPS automation does not
replace hardware WebGPU/clipboard/font/unload acceptance. No final reopen after
the second WordCraft save is claimed.

Retained evidence under `lab/real-seafile/results/`: `2026-11-08-pptx-official/`,
`2026-11-08-seven-craft-validation/`, `2026-11-08-wordcraft-https-current/`.
All three launchers exited 0; their project containers are absent. Offline
validation passed **19/19 command groups**. Earlier failed PPTX attempts remain
recorded as failures, with their filter/click-target corrections. Independent
review has not been performed. Continue from `docs/VALIDATION-STATE.md`.
Project INCOMPLETE; upstream LOCKED.

## Legacy/OpenDocument viewing fixtures — 2026-11-08

Deterministic synthetic fixtures now exist for every remaining viewing format
(DOC, ODT, FODT, XLS, ODS, FODS, CSV, PPT, ODP, FODP, PPS, PPSX), each
carrying the marker `GR-LEGACY-MARKER-20261108` in its real content. They were
produced offline with LibreOffice in a disposable rootless-Podman container and
committed with `PROVENANCE.txt`, `SHA256SUMS` and
`scripts/make-legacy-fixtures.sh`. The bridge's name-to-bytes signature guard
now also covers DOC/XLS/PPT/PPS (OLE), PPSX (OPC) and FODT/FODS/FODP (flat ODF);
an opt-in routing candidate (`lab/real-seafile/editors.viewing.json`) maps only
the formats with a documented upstream import (DOC/ODT to WordCraft, ODS/CSV to
GridCraft). All of this is covered offline by `tests/test_legacy_fixtures.py`
and the bridge suite.

This is fixture and routing evidence. A real browser replay later added the
Seafile file-list open, documented route, no-download and no-version-write
checks; the seven formats without a documented Craft import stay unrouted. The
default six/seven-editor candidate is unchanged. Offline checks now number 20
command groups.

## Final evidence freeze — 2026-11-10

Source: `main` at `40a2f1b`, fast-forwarded from `work/project-closure-20261108`
(previously 80 commits ahead of `ae903ac`). The frozen evidence commit is
`864fc77`; no runtime code changed after the `--viewing` replay source
`53c7e22`, and the later commits add the retained run, its verifier and this
documentation.

| Check (re-run 2026-11-10 at `864fc77`) | Result |
| --- | --- |
| `scripts/validate-candidate.py` (documented `uv` Playwright environment) | 20/20 command groups PASS |
| `tests/bridge/test_bridge.py` | 33 tests OK |
| `tests/test_legacy_fixtures.py` | 9 tests OK (1 skipped) |
| `tests/lab/test_local.py` | 13 tests OK |
| `results/2026-11-09-legacy-viewing-browser/verify.py` | PASS: HTTP 57/57, browser 140/140, 21 viewing checks |
| `scripts/probe-legacy-import.py` | 5/5 routed legacy fixtures imported |
| Default, `--pptx` and six-editor replays (earlier, retained) | 119/119; seven-editor 132/132; PPTX focused 15/15 |
| Independent free review at `265897f` | PROVISIONAL PASS, no blocker/major; two Playwright-dependency minors remediated |
| GR-088 undocumented-import probe | FODS→GridCraft and PPSX→DeckCraft import; PPT/PPS/ODP/FODP blank deck; FODT no save |
| GR-088 FODS/PPSX replay (2026-11-10) | HTTP 59/59, browser 173/173 (29 viewing checks); both routes open from Seafile, no download, no version write |

Scope frozen: the default six unmodified Craft bundles, the opt-in DeckCraft
PPTX candidate, and the opt-in documented-import legacy routes (DOC/ODT to
WordCraft, XLS/ODS/CSV to GridCraft).

Still NOT VERIFIED: rendered legacy content inside one combined host+browser
session, the five formats that remain unrouted, broad document fidelity, human
HTTPS/hardware acceptance, production behavior and the project-level GPT PASS.
The FODS and PPSX opt-in routes are browser-verified (HTTP 59/59, browser
173/173); rendered content is NOT VERIFIED.
The independent free review is PROVISIONAL only.

Verdict: implementation and evidence are **frozen** at `864fc77`, integrated on
`main` at `40a2f1b` and pushed as `265897f`. An independent free review of
`265897f` returned PROVISIONAL PASS with two Playwright-dependency minors,
remediated; the project GPT gate remains unavailable (provider quota). Project
**INCOMPLETE** until the owner-controlled gates close (project GPT gate, human
HTTPS desktop acceptance). Upstream publication remains **LOCKED**. This freeze
is not a global PASS and must not be presented as one.

## Routed legacy payload delivery and self-audit — 2026-11-10

The freeze above is extended by evidence added at `5aa134a`, with no runtime
change to the candidate itself:

* The opt-in `--viewing` probe now captures the bridge's `/relay/file` response
  and requires byte equality with the committed fixture plus the
  `GR-LEGACY-MARKER-20261108` marker. A focused replay on Seafile CE 13.0.28
  passed HTTP **59/59** and browser **67/67** with **43** viewing checks, so all
  seven routed formats (DOC, ODT, XLS, ODS, FODS, CSV, PPSX) delivered the exact
  fixture bytes to WordCraft/GridCraft/DeckCraft. Sanitized summaries, provenance
  and a runnable verifier: `lab/real-seafile/results/2026-11-10-viewing-relay-bytes/`.
* The earlier retained summaries were re-redacted (per-run accounts, `repo_id`,
  WOPISrc values, WOPI file ids) and their verifiers now reject those values.
* `docs/LEGACY-CONVERSION-FEASIBILITY.md` records that converting the five
  unrouted formats (FODT, FODP, PPT, ODP, PPS) only imports when a converted
  name/extension is presented too — an owner architecture decision, not a
  routing flag.
* `scripts/forensic-audit.py` mechanically re-hashes 17 evidence directories,
  runs their verifiers, checks provenance ancestry and scans for secrets; its
  result is a self-audit, **not** independent review.

An independent free review of this delta at `7d18afb` returned **PROVISIONAL
PASS** with three MINOR (placeholder naming, an over-broad date-token skip in the
self-audit, synthetic account defaults in the offline probe), all remediated; see
`docs/reviews/PROJECT-CLOSURE-20261108/FINAL-FREE-REVIEW-20261110-DELTA.md`.
Offline validation re-ran **20/20** at `5aa134a`. Still NOT VERIFIED: rendered
legacy pixels (a canvas non-blank test would also pass on an empty sheet, so it
cannot prove an import), legacy/OpenDocument saves, hardware acceptance and the
project GPT gate. Project remains **INCOMPLETE**; upstream **LOCKED**.

## Independent audit delta — 2026-11-15

A separate read-only audit at `cd4c8ba` returned **PROVISIONAL PASS** with no
BLOCKER/MAJOR and six MINOR. Remediation updated stale test counts and viewing
candidate labels, marked the gateway security/integration documentation as
legacy, sanitized the two loose root result JSON files, and expanded
`scripts/forensic-audit.py` to scan them. Re-running that audit passed all 17
evidence directories and both loose root JSON files. The remaining review notes
are that the original free-review transcripts are not retained and legacy
save-back for imported formats is untested; both remain disclosed limits.
This does not close the project GPT gate or human acceptance. INCOMPLETE;
upstream LOCKED.

## Fidelity comparator correction — 2026-11-29

The 2026-11-27 CE12 replay recorded **67/83** and 16 `ALTERED` feature checks.
Those verdicts were produced by two comparator defects rather than by editor
feature loss:

* WordCraft saved the typed marker as a **new first paragraph** with the Title
  style, so the positional comparison shifted every following paragraph and
  reported paragraphs, page break, lists, bold, italic, colour, styles, accents
  and CJK as altered. Removing that one paragraph reproduces the original
  paragraph list exactly.
* GridCraft rewrote the default font (`color theme=1`, `scheme=minor`,
  `family=2`) and the automatic border colour (`indexed=64`) on styled cells,
  and gave the new marker cell its own default style. None of those change the
  rendered workbook.

The comparator now accepts exactly one inserted paragraph only when removing it
reproduces the original list, it carries the single typed marker and it adds no
page break; paragraph count, page-break/style/list indices, runs and used
styles are shifted accordingly. XLSX comparisons exclude the marker cell and
normalise only the named default attributes; any non-default value still fails.
Regression tests cover the retained CE12 DOCX/XLSX saves, the synthetic
inserted paragraph, a rejected page-break insertion, an unrelated change next
to an insertion, accepted default-style rewrites and rejected font/border
changes.

An offline re-comparison of the **same committed bytes** (no lab or browser
re-run) now reports DOCX **18/18**, XLSX **12/12** (+ `NOT_SUPPORTED` charts)
and PPTX **10/10**, with no regressions: **83/83 accepted checks** once the 42
runtime checks that already passed are included. The strict probe would exit 0
on this fixture set. The 2026-11-27 directory keeps its recorded 67/83 verdict
and its verifier; the correction lives in
`lab/real-seafile/results/2026-11-29-fidelity-comparator-correction/` and is
reproducible with `recompare.py` plus `SHA256SUMS`.

This is bounded synthetic-fixture coverage. Broad arbitrary-document fidelity,
human HTTPS/hardware acceptance, an independent review and the project GPT gate
remain open; upstream stays LOCKED. (Production cutover is no longer open: it
ran on 2026-11-29 for PPTX edit only — see the section at the top of this file.)
