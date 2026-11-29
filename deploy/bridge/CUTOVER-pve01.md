# Production cutover runbook — pve01 homelab (EXECUTED 2026-11-29)

Status: **EXECUTED 2026-11-29 with explicit owner authorization.** The sections
below are kept as written when the runbook was prepared (2026-11-17); the
[execution record](#execution-record-2026-11-29) at the end states what actually
ran, what deviated, and the two incidents that occurred. `UPSTREAM_STATUS=LOCKED`
— the GPT final gate is still pending, so this is a scoped production rollout,
not a final green light.

## Discovered production facts (read-only inspection)

| Item | Value | Evidence |
| --- | --- | --- |
| Proxmox host | pve01, pve-manager 9.2.26, 4 cores, 7.6G RAM (3.1G avail), thin pool 155G @ 68.7% | `pveversion`, `free`, `lvs` 2026-11-16 |
| Production Seafile | LXC 108, unprivileged Debian, **native** Seafile 12.0.14 at `/opt/seafile`, nginx + tailscaled inside CT | `pct config 108`, processes, `SEAFILE_VERSION` |
| Public origin | `https://svc-seafile-host.tailb64fb1.ts.net` (tailscale, valid cert) | `seahub_settings.py` (read-only) |
| Data location | everything inside rootfs `/dev/mapper/pve-vm--108--disk--0` (20G, 14G used); **no bind mounts** | `pct config 108`, `df` |
| Backups | vzdump daily 03:00, mode snapshot, all guests → `/mnt/backup-ssd`, keep 3/2/2; snapshot covers the **entire** CT (rootfs-only, no external volumes) | `/etc/pve/jobs.cfg`, `storage.cfg` |
| Backup verified | `vzdump-lxc-108-2026_11_17-03_12_13.tar.zst` (12G), `zstd -t` → INTEGRITY_OK | read-only check 2026-11-17 |
| WOPI state | **disabled** (no `ENABLE_OFFICE_WEB_APP` in seahub_settings.py) | read-only grep |
| Legacy ArtCraft route | custom Seahub settings: `ARTCRAFT_REPO_IDS` (one synthetic library), `ARTCRAFT_ACTION_URL=https://omarchydesktop-1.tailb64fb1.ts.net/open/`, docx/xlsx/pdf/svg/pptx extensions | read-only grep |
| Legacy gateway | LXC 114 (running) + desktop user services `artcraft-gateway.service`, `artcraft-tunnels.service` (tunnels 18000/18082/18777 via pve01) + desktop `tailscale serve` 443→127.0.0.1:8777 | running processes, `tailscale serve status` |
| Reverse proxy | NPM LXC 103 routes `seafile.home.arpa` (LAN name); prod public route is the CT's own nginx + tailscale | NPM config (read-only) |

## Validated isolated deployment (candidate `aec8e95` / bridge `123d2a0`, 2026-11-16/17)

Isolated clone of the production shape on LXC 115 `craft-test` (disposable):
Seafile CE 12.0.14 (pinned image digest `sha256:7bbe7043…`, same as lab evidence)
+ the bridge built from `deploy/bridge/Dockerfile` at candidate
`aec8e95` (bridge `123d2a0`) + the three verified editor bundles (wordcraft
v0.13.2, gridcraft v0.14.2, deckcraft v0.16.0; SHA-256 manifest matches the
2026-11-16 byteproof run). HTTPS via `tailscale serve` on omarchydesktop-1
(ports 8443/8444, valid certs; production 443 route untouched).

Result: **66/66 automated real-browser assertions** (WordCraft 24, GridCraft 27,
DeckCraft 15): open → edit → save → new version attributed to the opener →
fresh-browser-context reopen with bytes identical (relay==readback), second edit
persisted, `downloads=0`. Evidence: private run `deploy-proxmox/e2e/results/`,
sanitized copies under `lab/real-seafile/results/2026-11-17-proxmox-isolated/`.

Hardware acceptance (headed Chromium on real Omarchy/Wayland, GTX 1060):
- GPU/WebGPU identity confirmed (ANGLE NVIDIA, WebGPU vendor=nvidia pascal, isFallback=null)
- Clipboard OS→editor: **PASS** — the pasted marker IS persisted in the saved DOCX and
  survives a fresh-context reopen (`clipboard_probe.py`, 2026-11-18). The earlier
  "NOT persisted" result was a probe defect: it searched *raw* DOCX bytes, and every
  DOCX part is DEFLATE-compressed, so that check could never match.
- Clipboard editor→OS (copy): **FAIL — cause proven**. WordCraft's copy path uses the
  async Clipboard API, and the frame chain denies `clipboard-write` by Permissions
  Policy. The blocking delegation is Seahub's own WOPI iframe
  (`frontend/src/view-file-collabora-online.js`, built into `viewFileCollaboraOnline`),
  which carries no `allow` attribute; the bridge iframe is *not* the blocker (it is
  already denied, so it has nothing to delegate). A plain `allow` does not fix it:
  the iframe is form-POST-targeted with no `src`, so the `'src'` allowlist resolves to
  the wrong origin. An **origin-qualified** `allow` changes the error from
  "blocked by a permissions policy" to "Write permission denied", i.e. the policy is
  then correct and Chromium only needs the usual user-activation grant.
  Fixing it therefore requires a Seahub front-end patch (forbidden by the project's
  no-patch rule) or serving the bridge same-origin with Seahub (a security regression:
  the editor bundle would share Seahub's origin and session). Left as a documented
  limitation; paste is unaffected.
- Dirty close: beforeunload prompted, unsaved edit discarded, saved version intact — PASS
- Read-only user save refused via bridge relay — PASS (bridge-side refusal verified)
- Network outage (container stop/start): save fails dirty kept, recovery succeeds — PASS
- Session expiry (TTL 120s): expired save REJECTED (token TTL enforced); download fallback works; reopen works, new save creates version — PASS

Evidence retained: `lab/real-seafile/results/2026-11-17-proxmox-isolated/` (sanitized JSON, byte-proof artifacts, screenshots, provenance.json, SHA256SUMS, verify.py).

## Prepared change scope (as executed on 2026-11-29 — see deviations below)

1. `pct snapshot 108 pre-artcraft-wopi-20261117` (rollback anchor; seconds).
2. Create production bridge LXC 116 `craft-bridge` (1 core, 1G RAM, 8G rootfs):
   same `deploy/bridge` image + verified bundles; `BRIDGE_PUBLIC_URL=https://pve01.tailb64fb1.ts.net:8445`,
   `BRIDGE_SEAHUB_ORIGIN=https://svc-seafile-host.tailb64fb1.ts.net`;
   `tailscale serve --bg --https=8445 http://192.168.1.116:8778` on pve01
   (valid cert, tailnet-only); relay leg `socat TCP-LISTEN:443,bind=192.168.1.10,fork TCP:100.96.244.20:443`
   on pve01 + `extra_hosts: svc-seafile-host…→192.168.1.10` (same split-horizon
   pattern proven on the isolated deployment).
3. Append to LXC 108 `seahub_settings.py` (the **only** production file change):
   ```python
   ENABLE_OFFICE_WEB_APP = True
   OFFICE_WEB_APP_BASE_URL = 'http://192.168.1.116:8778/wopi/discovery.xml'
   # View tokens must stay disabled. Seahub 12 PutFile ignores the token's
   # can_edit (docs/security/HOST_PERMISSION_BOUNDARY.md), and ALL five
   # get_wopi_dict() call sites are gated on OFFICE_WEB_APP_FILE_EXTENSION
   # (views/file.py:964,1089,1410,1653; api2/views.py:2890), so an empty
   # tuple closes every view-token path for read-only users.
   OFFICE_WEB_APP_FILE_EXTENSION = ()
   ENABLE_OFFICE_WEB_APP_EDIT = True
   # Roll out ONE format at a time; pptx first. WOPI routing is extension-wide,
   # so a format is the smallest safe unit (there is no per-library canary).
   OFFICE_WEB_APP_EDIT_FILE_EXTENSION = ('pptx',)
   ```
   **Verified, not assumed** (isolated LXC 115, 2026-11-18, 8/8 checks): with this
   configuration the owner still gets the bridge edit route, and a real read-only
   share recipient gets **no WOPI route and no token** — Seahub renders
   "Online view is not applicable to this file format" with a Download link.
   Evidence: `lab/real-seafile/results/2026-11-18-wopi-edit-only-routing/`.
   Do **not** enable view-only legacy routes (odt/ods/csv/ppsx): Seahub PutFile
   ignores the token's `can_edit` (see `docs/security/HOST_PERMISSION_BOUNDARY.md`),
   so view tokens are unsafe for any untrusted viewer.
   **Check before widening**: confirm `ONLYOFFICE_FILE_EXTENSION` still covers the
   formats being held back, so read-only users keep a viewer (WOPI outranks
   ONLYOFFICE, so this only matters for formats NOT in the edit list).
4. Restart Seahub (~30–60 s interruption; Seafile file service keeps running).
5. Create a dedicated synthetic test account + synthetic library (never the
   owner's account), then run the browser suite against production (executed as
   the DeckCraft-only 15-assertion slice; see deviations).
   **The test library must be OUTSIDE the `ARTCRAFT_REPO_IDS` allowlist** — for a
   repo inside the allowlist the legacy ARTCRAFT route wins (1st priority) and the
   suite would validate the old gateway, not the WOPI bridge.

## Coexistence findings that gate the cutover

**Routing precedence (verified in Seahub 12.0.14 source):**

| Route | Priority | Scope |
| --- | --- | --- |
| **ARTCRAFT** (legacy gateway) | 1st | Only repo `d2f6e03c-b171-46b4-b7f3-255c6b9eeee9` for docx/xlsx/pptx/pdf/svg/designcraft/fcproj/pcraft |
| **THIRDPARTY_EDITOR** | 2nd | Any repo with matching extension in `THIRDPARTY_EDITOR_ACTION_URL_DICT` |
| **WOPI** (new bridge) | 3rd | ALL repos for extensions in `OFFICE_WEB_APP_FILE_EXTENSION` / `OFFICE_WEB_APP_EDIT_FILE_EXTENSION` |
| **ONLYOFFICE** | 4th | ALL repos for extensions in `ONLYOFFICE_FILE_EXTENSION` |

- The legacy `ARTCRAFT_*` Seahub patch routes docx/xlsx/pptx clicks to the old gateway for **one allowlisted repo**. With WOPI enabled for those extensions, **ARTCRAFT wins for that repo** (checked first in `seahub/views/file.py`). WOPI handles all other repos.
- Stock Seahub 12 WOPI routing is **extension-wide**: enabling docx/xlsx/pptx WOPI affects **every** library, not only a canary library. Verify affected users with the owner first.
- The old gateway must keep running until the new route is verified; removal is a separate, later, explicitly authorized change.
- **No canary possible** for WOPI on docx/xlsx/pptx without also affecting the ARTCRAFT repo (which would change its behavior).

## Health checks and rollback criteria

| Check | Command | Pass |
| --- | --- | --- |
| Bridge alive | `curl -f https://pve01.tailb64fb1.ts.net:8445/healthz` | `ok` |
| Seahub alive | `curl -f https://svc-seafile-host…/api2/ping/` | `pong` |
| Discovery reachable from Seahub | inside CT 108: `curl -sf http://192.168.1.116:8778/wopi/discovery.xml` | XML |
| E2E | synthetic account browser suite | 66/66 |

Rollback (any failed check): remove the appended settings block from
`seahub_settings.py`, restart Seahub, verify `/api2/ping/` and a manual file
open; optionally `pct rollback 108 pre-artcraft-wopi-20261117` (destroys the
post-snapshot delta — use only if the settings edit is lost). The bridge LXC is
deleted with `pct destroy 116`; tailscale serve / socat entries on pve01 are
removed with `tailscale serve --https=8445 off` + `systemctl disable --now`.
Never roll back by deleting the old gateway or production containers.

**Rollback warning**: `pct rollback` destroys all changes since the snapshot.
Only use if the settings edit is lost and cannot be reverted by editing the file.

## Restore verification status

| Test | Status | Evidence |
| --- | --- | --- |
| Isolated LXC 115 snapshot → clone → restore | **VERIFIED** | `pct snapshot 115 restore-test-snap` → `pct clone 115 116 --snapname restore-test-snap --full` → all 4 services healthy, HTTPS connectivity confirmed |
| Isolated vzdump restore | NOT TESTED | Would require separate storage; not performed |
| Production LXC 108 vzdump restore | NOT TESTED | Would require production downtime; archive integrity verified via `zstd -t` only |

**ROLLBACK_VERIFIED**: Only for isolated LXC 115 snapshot-based restore. Production restore NOT verified.

## Security gates that still bind

1. `can_edit` host boundary: fine for the owner's trusted single-user scope;
   any untrusted viewer of an edit-routed library must be treated as able to
   overwrite files via direct Seahub `PutFile` until Seafile fixes it.
   (See `docs/security/HOST_PERMISSION_BOUNDARY.md`)
2. Concurrency: documented non-atomic preflight; sequential saves verified
   (stale-version rejection), concurrent safety NOT claimed.
3. Reverse proxy: tailscale serve imposes no body-size limit; the bridge caps
   request bodies at `max_bytes` (256 MB default) and rejects oversize with 413.
   Set a smaller cap if untrusted clients appear.
4. Token TTL: bridge validates token format; Seahub controls expiration via
   `WOPI_ACCESS_TOKEN_EXPIRATION` (default 30 min). Verified expiry flow works.

## Hardware acceptance limitations (honestly recorded)

| Check | Status | Reason (verified 2026-11-18) |
| --- | --- | --- |
| Paste system → editor → saved DOCX | **PASS** | Marker present in the decompressed saved DOCX and after reopen. Earlier FAIL was a probe defect (raw-byte search on a DEFLATE ZIP). |
| Copy editor → OS | **FAIL** | Permissions-Policy denial originating at Seahub's WOPI iframe (no `allow`, and `src`-relative delegation cannot name the bridge). Not fixable from the bridge. See above. |
| Read-only user access (edit-only config) | **CONDITIONAL PASS** | With `OFFICE_WEB_APP_FILE_EXTENSION = ()` a real read-only share recipient gets no WOPI route/token and a clean fallback page (8/8, `2026-11-18-wopi-edit-only-routing`). The earlier "CE 12.0.14 limitation" attribution is withdrawn: the earlier probe's reader had no working share. Broad read-only viewing of every format is still NOT VERIFIED. |

These are **editor/Seafile limitations**, not bridge failures. Documented for transparency.

---

## Execution record (2026-11-29)

Authorization: the owner reviewed this runbook and answered "oui vas y" before
any production change. Snapshot taken first, all other guests untouched.

### What was deployed

| Item | Actual value |
| --- | --- |
| Rollback anchor | `pct snapshot 108 pre-artcraft-wopi-20261129` (2026-11-29 14:17:28); thin pool at 71.9 % before the snapshot, ~43.7 GiB free |
| Bridge guest | LXC 116 `craft-bridge`, unprivileged Debian, 1 vCPU, 1024 MB RAM, 512 MB swap, 20 G rootfs, `192.168.1.116`, `onboot 0` on creation |
| Bridge image | `craft-bridge:local` `sha256:7e3e72d3bc6cb0a843d5553f0f1d40c7d010fd92ec3004d167cb9a49f0767f87` — the exact image validated on LXC 115 |
| Editor bundles in CT 116 | wordcraft v0.13.2, gridcraft v0.14.2, deckcraft v0.16.0 (54 files, manifest `be35299d…`); only deckcraft is routed |
| Relay | `artcraft-bridge-relay.service` on pve01: `socat TCP-LISTEN:443,bind=192.168.1.10,fork TCP:100.96.244.20:443`, `User=nobody` + `CAP_NET_BIND_SERVICE` |
| Ingress | `tailscale serve --bg --https=8445 http://192.168.1.116:8778` on pve01 (valid cert, tailnet-only) |
| Production edit | one appended WOPI block in `/opt/seafile/conf/seahub_settings.py` (now 3055 bytes, `seafile:seafile 640`), backup `seahub_settings.py.pre-artcraft-wopi-20261129` |
| Settings | `ENABLE_OFFICE_WEB_APP=True`, `OFFICE_WEB_APP_BASE_URL=http://192.168.1.116:8778/wopi/discovery.xml`, `OFFICE_WEB_APP_FILE_EXTENSION=()`, `ENABLE_OFFICE_WEB_APP_EDIT=True`, `OFFICE_WEB_APP_EDIT_FILE_EXTENSION=('pptx',)` |

Verified after the change: container→`svc-seafile-host` chain returns `200 pong`,
`/healthz` returns `ok`, discovery returns XML from inside LXC 108 (sha256
`a7e372c0…`), `seahub` active, `/api2/ping/` = `pong`, `seafile` untouched.

### Results

| Campaign | Result | Evidence |
| --- | --- | --- |
| Browser suite, `BROWSER_ONLY_EDITOR=deckcraft` | **15/15 PASS** | open from file list → edit → save → version 2 attributed to the opener → readback byte-equal to relay → fresh-context reopen keeps the edit, `downloads=0` |
| Routing probe (owner/reader, pptx/docx) | **10/10 PASS** | owner pptx = edit route + token; owner docx = no route, no token; read-only recipient pptx = no route, no token, "Online view is not applicable to this file format" + Download |

Package: `lab/real-seafile/results/2026-11-29-production-cutover/`
(`browser.json`, `routing.json`, `routing_probe.py`, seven screenshots, the three
PPTX stages, `provenance.json`, `README.md`, `SHA256SUMS`, `verify.py`).
`sha256sum -c SHA256SUMS` and `python3 verify.py` both pass locally.

### Deviations from the prepared runbook

1. **CT 116 was cloned from the validated LXC 115, not built fresh.** A rebuild
   could not be proven identical to the image that passed the isolated suite, so
   the clone guarantees byte-identical bridge code. The Seafile test containers
   were removed from the clone; only compose + editors + bundles remain.
2. **Rootfs 20 G instead of 8 G**, inherited from the clone. No functional
   impact, ~1 G used.
3. **15 assertions instead of 66.** DOCX and XLSX are not in the edit list, so
   their browser fixtures cannot run against this configuration. Format
   *security* is covered by the routing probe instead, and is the reason the
   suite was narrowed rather than expanded.
4. **Snapshot name uses the execution date** (`pre-artcraft-wopi-20261129`).
5. `run_browser.py` gained `BROWSER_STATIC_DIR` so the suite can run outside the
   podman image; the default path is unchanged.

### Incidents (both fixed before the campaigns)

1. **502 loop after the first Seahub restart.** `seahub_settings.py` was
   `root:root 600` while `seahub.service` runs as `User=seafile`, so Seahub could
   not read its own settings and systemd restarted it in a loop. Fixed with
   `chown seafile:seafile` + `chmod 640`, `pkill` of the root gunicorn started by
   hand during diagnosis, then a clean systemd start (pidfile written).
2. **500 `PermissionError` on the following start.** Ad-hoc Django commands had
   left root-owned files in `/tmp/seahub_cache`. Fixed with
   `chown -R seafile:seafile /tmp/seahub_cache`.

Lesson for the next format: run ad-hoc `seahub.sh python-env` commands as
`seafile`, and always verify the settings file ownership before restarting.

### Post-run hygiene

Synthetic libraries deleted, then both `@lab.test` accounts removed
(`ccnet_api.remove_emailuser`) and their profile rows cleaned. Deactivation was
tried first but `ccnet_api.update_emailuser` returned 0 while leaving
`is_active=True`, so removal was used instead — do not trust that call's return
code for deactivation. Test files under `/tmp` in LXC 108 and on pve01 were
removed, and `pct set 116 --onboot 1` was set so the bridge returns with the host
(the compose service already uses `restart: unless-stopped`). After the cleanup
Seahub was `active`, `/api2/ping/` returned `pong`, the bridge `/healthz`
returned `ok`, discovery returned 200 and the container stayed healthy. The old
ARTCRAFT gateway and its allowlisted repo were **not** touched; for that repo
ARTCRAFT still wins over WOPI, as expected.

## Widening to DOCX and XLSX (2026-11-29, same day)

Owner authorization: asked for during the same session. One settings edit, no
bridge image change at that point:

```python
OFFICE_WEB_APP_EDIT_FILE_EXTENSION = ("pptx", "docx", "xlsx")
```

Observed routing: DOCX → WordCraft v0.13.2, XLSX → GridCraft v0.14.2, PPTX →
DeckCraft v0.16.0. View tokens stayed disabled (`OFFICE_WEB_APP_FILE_EXTENSION =
()`), so read-only recipients still get no route and no token for any of the
three formats.

| Check | Result |
| --- | --- |
| Browser suite DOCX | **24/24** |
| Browser suite XLSX | **27/27** |
| Three-format routing probe (owner + read-only recipient) | **18/18** |

Backup before the edit: `/opt/seafile/conf/seahub_settings.py.pre-docx-xlsx-20261129`
(sha256 `6b080df1…`, the PPTX-only state). No new snapshot: the thin pool was at
~75 % and the only change was this block plus its backup; the existing
`pre-artcraft-wopi-20261129` snapshot remains as a deeper anchor. The restart
was clean this time (ownership checked first — the 2026-11-29 incident lesson
was applied).

Evidence: `lab/real-seafile/results/2026-11-29-docx-xlsx-cutover/`.

## Detached editing window for clipboard copy (2026-11-29)

Copy from the editor to the OS clipboard had never worked under Seahub. Cause
re-measured: Seahub's WOPI iframe has no `allow` attribute, so `clipboard-write`
is `denied` in the bridge frame and everything under it, and a permission grant
cannot lift an inherited denial.

Fix shipped **without patching Seahub and without same-origin hosting**: a
"separate window" button opens `/detached` on the bridge origin, top-level and
`frame-ancestors 'none'`. The opener hands its config (including the token) over
`postMessage` after checking `origin` and `source`; nothing is stored
server-side, so the token never appears in a URL and the scheme is correct with
two gunicorn workers. The framed page releases its lock, reports the hand-off
and blanks its iframe.

| Check | Result |
| --- | --- |
| Detached-window probe (denial, window permissions, clipboard round-trip, typed edit + save + version) | **17/17** |
| Framed editing regression after the image change (PPTX) | **15/15** |
| `tests/bridge/test_bridge.py` | 35/35 |

Image: `craft-bridge:local` `sha256:51d5dcf1a3d4…`, previous image kept as
`craft-bridge:2026-11-29-pptx` (`sha256:7e3e72d3bc6c…`). Rollback: re-tag the
old image and `docker compose up -d`; `compose.yml` unchanged.

**Not proven**: a human clicking Copy in a desktop browser (the automation
grants the permission; on a real desktop the state is `prompt` and Chrome grants
it on user activation). Copy inside the Seahub-framed editor remains impossible
without a Seahub front-end patch. Evidence:
`lab/real-seafile/results/2026-11-29-bridge-popout/`.

---

**PRODUCTION_CUTOVER: EXECUTED 2026-11-29 (pptx, docx, xlsx edit)**  
**PRODUCTION_APPROVAL: GIVEN (owner, 2026-11-29)**  
**GPT_FINAL_GATE: PENDING**  
**UPSTREAM_STATUS: LOCKED**