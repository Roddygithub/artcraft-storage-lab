# Seafile 12.0.14 → 13.0 — impact note

**Status: DECIDED 2026-11-29 — arbitrations in §7; nothing executed.** The owner asked for the open
questions to be settled, and they are (D1–D7): patch 12.0 first, target Docker 13.0 on a new host, no
binary 12→13 hop. This remains a scope-and-risk note, not a runbook to execute as-is, and not a green
light: **no production change was made for 13.0**, and the GPT gate plus the human acceptance step
stay open (`docs/VALIDATION-STATE.md`).

Purpose: answer "what does moving the Seafile host to 13.0 cost, and does it endanger the
zero-patch WOPI bridge?" for the production instance that already runs the Craft bridge.

## 1. What runs today (measured 2026-11-29, `pct exec 108`)

| Item | Value | How measured |
|---|---|---|
| OS | Debian GNU/Linux 13 (trixie) | `/etc/os-release` |
| Seafile | Pro **12.0.14** (2025-05-29), binary package | `/opt/seafile/seafile-server-12.0.14` + `pro-data/`; Pro modules present (`pro/`, `institutions`, `organizations`, `role_permissions`) |
| Licence | **none installed** — no `seafile-license*` file anywhere under `/opt/seafile` | `find /opt/seafile -iname '*licen*'` (only Python package licences) |
| Accounts | **1** after the 2026-11-29 cleanup and merge: `admin@seafile.local` (`is_staff=1`) owns all four user libraries (transferred from the UUID account, which was then deleted); the fifth `RepoOwner` row is the `System` "My Library Template". It was **4** that morning; two script-created accounts owning nothing were removed, then the UUID account's four libraries were transferred and that account was removed too. Seahub authenticates against **ccnet**, not `auth_user` (`seahub/base/accounts.py` → `ccnet_api.get_emailuser`), and `seahub_db.auth_user` is **not** the login source of truth | `select`, `grep -n AuthBackend -A30`, `lab/real-seafile/results/2026-11-29-account-cleanup/REPORT.md` |
| Python | venv `/opt/seafile/python-venv`, CPython **3.13.5** | `python-venv/bin/python -V` |
| Django actually used by Seahub | **4.2.21**, bundled in `seafile-server-latest/seahub/thirdpart` | `thirdpart/django/__init__.py` |
| Django in venv | **6.0.7** (drift; not the one Seahub loads) | `pip list` |
| Cache | **memcached 1.6.38**, active; `pylibmc` 1.6.3 | `dpkg -l`, `systemctl is-active` |
| Redis | **not installed** (no package, `redis-server` inactive) | `dpkg -l`, `systemctl is-active` |
| Database | **MariaDB 11.8.6**, `ccnet_db` / `seafile_db` / `seahub_db`, 229 MB in `/var/lib/mysql` | `mysql --version`, `show databases` |
| Docker | **absent** in LXC 108 | `docker ps` → `NO_DOCKER` |
| `conf/.env` | **3 keys only**: `JWT_PRIVATE_KEY`, `SEAFILE_SERVER_PROTOCOL`, `SEAFILE_SERVER_HOSTNAME` | keys only, values redacted |
| `conf/seahub_settings.py` | `DATABASES = {` at line 6; WOPI block lines 54–63 (`ENABLE_OFFICE_WEB_APP`, `OFFICE_WEB_APP_BASE_URL = http://192.168.1.116:8778/wopi/discovery.xml`, `OFFICE_WEB_APP_FILE_EXTENSION = ()`, `ENABLE_OFFICE_WEB_APP_EDIT = True`, `OFFICE_WEB_APP_EDIT_FILE_EXTENSION = ("pptx","docx","xlsx")`) | `grep -n` |
| `conf/seafile.conf` | sections `[fileserver]`, `[database]` | `grep -n '^\['` |
| Old file tags | `seahub_db.tags_filetag` → **0 rows** | `select count(*)` |
| Disk | 20 G total, **4.6 G free (76 % used)** | `df -h /` |
| Data footprint | **6.1 G** resolved, of which **5.4 G** of object storage; DB 229 MB. `/opt/seafile/seafile-data` is a **symlink to `/srv/seafile/data`**, so a plain `du -sh /opt/seafile` reports 685 MB and understates it | `ls -ld`, `readlink -f`, `du -shL` |

Consequence: this is a **binary Pro install on Debian 13, with memcached and no Docker** — the
configuration shape 13.0 targets least (13.0 is written around Docker and `.env`), and the exact
shape in which the bridge's WOPI chain was validated.

## 2. What 13.0 changes upstream

Source: <https://manual.seafile.com/13.0/upgrade/upgrade_notes_for_13.0.x/> (read 2026-11-29).

| Change | Detail | Hits this host? |
|---|---|---|
| Config moves to `conf/.env` | `SEAFILE_MYSQL_DB_{HOST,PORT,USER,PASSWORD,CCNET_DB_NAME,SEAFILE_DB_NAME,SEAHUB_DB_NAME}`; `DATABASES`/`CACHES` blocks to be **removed** from `seahub_settings.py`; `[database]`, `[memcached]`, storage/notification sections removed from `seafile.conf` | **Yes** — `DATABASES` at line 6 and `[database]` are in use |
| Cache | Redis recommended; memcached still supported via `CACHE_PROVIDER=memcached` + `pylibmc` | Optional, but new features assume Redis |
| Python libs | Pinned set incl. **`django==5.2.*`**, `pillow==11.3.*`, `djangosaml2==1.11.*`, `pysaml2==7.5.*`, `cairosvg`, `scikit-learn`, `psd-tools` | **Yes** — venv currently carries Django 6.0.7 / pillow 12.3.0; must be re-pinned |
| System libs | Debian 13 variant: `libmariadb-dev-compat`, `libsasl2-dev`, `python3.13-venv` | Partly present (MariaDB client already there) |
| Django/Python baseline | Django 4.2 → **5.2**; Python 3.13 venv is fine | Yes |
| Binary packages | **CE binary no longer supported**; Pro binary still published (`upgrade/upgrade_12.0_13.0.sh`), with migration to Docker recommended. Notification server / SeaDoc / metadata / thumbnail servers are **Docker-only** in practice | **Yes** — no Docker here, so those new components stay unavailable |
| File tags | Old file-tags data can no longer be used; UI offers a migration notice | **No** — 0 rows |
| WebDAV + LDAP | LDAP logins must use a WebDAV token | **No** — no LDAP/WebDAV in this deployment |
| Elasticsearch | Version unchanged; separate `elasticsearch.yml` (Docker) | **No** — not deployed |
| WOPI / Office Online | `ENABLE_OFFICE_WEB_APP*`, `OFFICE_WEB_APP_BASE_URL`, `OFFICE_WEB_APP_FILE_EXTENSION`, `OFFICE_WEB_APP_EDIT_FILE_EXTENSION`, `WOPI_ACCESS_TOKEN_EXPIRATION` **unchanged** in the 13.0 manual (<https://manual.seafile.com/13.0/extension/office_web_app/>) | Settings survive, but see §3 |

Version landscape, re-checked upstream on 2026-11-29 (`forum.seafile.com` announcement and the
changelog wiki; the vendor **download** portal was still unreachable from the dev host):

- Security advisory of **2026-11-24** names **12.0.27**, **13.0.30** and sdoc-server 2.0.14 as the
  fixed builds and asks every install to move to the latest stable
  (<https://forum.seafile.com/t/security-security-advisory-upgrade-seafile-to-the-latest-stable-version/25351>).
- The same post states **12.0 Pro is no longer maintained at the end of the year**, i.e. about four
  weeks after this note.
- 13.0 binary installs must bump **`pyjwt` to 2.15.**\*** and **`pillow` to 13.0.\*** by hand; the
  Docker images carry those pins.
- 14.0 exists as a beta (14.0.10, 2026-11-10) and is not a candidate.

Pin the exact build at execution time and record its sha256; do not hardcode a version in scripts.

## 3. Impact on the WOPI bridge

The bridge itself is untouched: it is a separate container on LXC 116, it reads
`editors.json` and serves `/wopi/*`, and nothing in 13.0 changes the WOPI protocol paths the
bridge implements. What 13.0 *does* re-open is the **Seafile half of the chain** that was
validated on 12.0.14:

| Risk | Why | Check after upgrade |
|---|---|---|
| Iframe generation + token minting | `ENABLE_OFFICE_WEB_APP` on 12.0.14 was widened to DOCX/XLSX by us; 13.0 ships a new Seahub front end | Open one PPTX, DOCX, XLSX from the real UI; confirm the `wopi` iframe URL and `access_token` shape |
| Detached-copy handshake | Our top-level `/detached` window relies on Seahub's CSP/sandbox framing and on `postMessage` from the bridge origin | Replay the 17 popout probes and the human "Copier" click |
| Session/Cookie contract | Seahub 13.0 auth/session handling changed (Django 5.2) | Confirm the WOPI token still authorises `GetFile`/`PutFile` for the bridge container without a browser cookie |
| Save → new version | Version creation is Seafile-side | Real edit + save + reopen on the 3 formats, then check the file history |
| `seahub_settings.py` rewrite | The 13.0 procedure edits this file (removes `DATABASES`), and the WOPI block lives in it | Diff before/after; WOPI block must be byte-identical apart from what 13.0 requires |

Known, previously recorded limitation that 13.0 does not fix: the human acceptance of the copy
button inside the detached window cannot be performed in headless Chromium here.

## 4. Options

| # | Path | Effort | Risk | Notes |
|---|---|---|---|---|
| A | **Patch 12.0.14 → 12.0.27 now**, 13.0 later | Low (minor upgrade script) | Low | Closes the security gap inside the validated line; keeps the current evidence package valid; buys time to plan the Docker migration |
| B | **Direct 12.0.14 → 13.0, stay binary** | Medium | Medium-high | Officially a deprecated deployment shape; `upgrade_12.0_13.0.sh` + `.env` + settings rewrite + lib re-pin, no Docker components, full re-validation of WOPI |
| C | **Migrate to Docker 13.0** (`seafile-pro-mc:13.0-latest` + `sdoc-server:2.0` + notification server) | High | High | The supported long-term shape, but it is a migration project: data volume move, MySQL, reverse proxy (`https://svc-seafile-host.tailb64fb1.ts.net`), bridge base URL unchanged, plus a full re-validation |

**Recommendation:** A first (security), then C as the real target, with B only as an intermediate
if 12.0 support truly stops before the Docker migration is ready. Doing B and then C means paying
the re-validation twice.

Prerequisites to settle **before** any of these:

1. **Licence — nothing to buy at this size, and no licence change is implied by 13.0.** Seafile PE
   runs without a paid licence for **up to three users**
   (<https://manual.seafile.com/13.0/setup_binary/installation/>), and this host has **no**
   licence file installed: it already runs in that free tier, and 13.0 Pro inherits it. The install had **four** accounts
   (three 2026-07-28 `@auth.local` test accounts, all admins), one above the free tier. All three were
   removed on 2026-11-29 — two owned nothing; the third was kept until the owner authorised
   consolidating its libraries onto `admin@seafile.local`, then deleted. **One** account remains,
   well inside the tier, with less headroom than before for any future service account.
   Two consequences to keep in mind:
   - WOPI is a **Pro-only** feature (“Office Online Server Integration (Pro)”,
     <https://manual.seafile.com/13.0/extension/office_web_app/>). Moving to Community Edition to
     avoid licensing would remove the feature the bridge depends on — CE is not a fallback here.
   - The only event that creates a paid obligation is exceeding three accounts.
   The package download needs a **free** Customer Center account (not verified from here: the
   portal was unreachable from the dev host).
2. **Disk** — 4.6 G free on a 20 G volume, but the data is **5.4 G** (not 685 MB: `seafile-data`
   is a symlink to `/srv/seafile/data`). A rollback copy therefore **cannot be made on the LXC**;
   the backup has to land on PVE 01 or elsewhere before the upgrade starts. No new LXC snapshot
   either (thin pool ~75 %).
3. **`conf/.env` ownership** — currently holds 3 keys; 13.0 needs the DB block and cache block
   added, which means the DB password leaves `seahub_settings.py` and lands in `.env`. Handle it
   without printing values, and keep the file mode tight (`600`, `seafile:seafile`).
4. **Venv hygiene** — decide whether to re-create `/opt/seafile/python-venv` from the 13.0 pin list
   rather than patching a venv that currently holds Django 6.0.7.

## 5. Execution outline for the binary 12→13 path — **superseded by D2/D3**

Kept as a sizing reference only: D2 rejects this path, D1 replaces it with a 12.0.27 patch, and D3
replaces the whole install with a Docker host. Nothing below should be executed on LXC 108.

1. Freeze writes; record current `PING`/`/healthz` and the 3-format route probe as the baseline.
2. `mysqldump` of `ccnet_db`, `seafile_db`, `seahub_db`; tar of `/opt/seafile/conf` and
   `/srv/seafile/data` (5.4 G — off-host, the LXC has no room); copy both off the LXC. Keep the existing
   `seahub_settings.py.pre-docx-xlsx-20261129` and `.pre-artcraft-wopi-20261129`.
3. `./seahub.sh stop && ./seafile.sh stop`.
4. Unpack `seafile-pro-server-13.0.x`, run `upgrade/upgrade_12.0_13.0.sh` (this mutates the DB;
   it is the point of no easy return).
5. Write `conf/.env` (DB + cache), remove `DATABASES` from `seahub_settings.py` and `[database]`
   from `seafile.conf`, keeping the WOPI block intact.
6. Re-pin Python libs per the 13.0 list; optionally install Redis and switch `CACHE_PROVIDER`.
7. `./seafile.sh start && ./seahub.sh start`; verify `api2/ping` and a login.
8. Re-run the routing probe, then the 3-format real round-trip, then the popout probe set.

**Rollback:** stop 13.0, restore `seafile-server-12.0.14` symlink, restore `conf/` from backup and
the DB dump (the DB schema is migrated by the upgrade script, so **the DB dump is the real
rollback**, not the directory rename alone). Re-verify `api2/ping` and one WOPI open.

## 6. Evidence required before calling it done

- Baseline + post-upgrade route probe for PPTX/DOCX/XLSX, stored under
  `lab/real-seafile/results/<date>-seafile-13/` with `verify.py`.
- One real open → edit → save → reopen per format, with the version visible in Seafile history.
- Popout probe set replayed (17 checks) plus the human "Copier" click.
- A diff of `seahub_settings.py` proving the WOPI block is unchanged.
- `docker images` / package versions on both LXCs recorded, so the freshness question of
  2026-11-29 has a written answer next time.

## 7. Arbitrations (owner asked for the calls, 2026-11-29)

Each decision states the call, the evidence behind it, and what would reverse it. D1–D5 are mine to
make and are settled; D6 is a process rule; D7 is a production change that is *decided* but **not
executed**.

**D1 — Patch 12.0.14 → 12.0.27 first (option A), before any 13.0 work.**
The host is 13 patch levels behind on a line that stops being maintained in about four weeks, while a
2026-11-24 advisory asks for the latest stable. A is the only upgrade that leaves the validated shape
alone (binary, memcached, `DATABASES` in `seahub_settings.py`, WOPI block untouched), so the
2026-11-29 production evidence keeps its value, and a within-minor upgrade script does not rewrite
configuration. Cost: one maintenance window, one light re-check of the 3-format route, and a full
off-host copy in case the upgrade does not start — a binary 12.0.19→12.0.25 startup failure is
reported on the vendor forum for one install, so the copy is mandatory, not prudent.
Rollback stays: DB dump + `conf/` tar + `rsync` of `/srv/seafile/data` staged on PVE 01 root
(**22 G free**, measured 2026-11-29) — never on the LXC, which has 4.5 G free.
*Reversed if:* the 12.0.27 Pro package cannot be downloaded (portal unreachable here — NOT VERIFIED).
In that case go straight to the D3 target rather than stay on 12.0.14.

**D2 — 13.0 stays the target; the binary 12→13 hop (option B) is rejected.**
Binary deployment is deprecated upstream and "probably no longer supported" in 13.0; the 13.0 binary
path additionally needs hand-pinned `pyjwt`/`pillow`, and every *new* 13.0 component (notification,
metadata, thumbnail, SeaDoc server) ships Docker-only. A binary 13 would therefore be a dead end that
forces a second migration — and a second full WOPI re-validation — within the same year. B buys
nothing that A does not, at a higher price.

**D3 — Option C, but on a new LXC with its own volume; no Docker inside 108 and no in-place migration.**
Measured: LXC 108 is a 20 G unprivileged volume with **4.5 G free** and 15 G used; the `pve` volume
group has **1.89 G free** and the thin pool sits at **75 %**; a 20 G snapshot of 108 already exists. A
Seafile Docker stack (seafile-pro-mc + sdoc-server + notification + metadata + thumbnail) plus a
rollback copy cannot fit beside 5.4 G of objects on that volume, and the free space is not there to
grow it. So the target is a **new LXC with a dedicated 40–60 G volume**: copy the data while 108 stays
live and read-only (`rsync` of `/srv/seafile/data` + `mysqldump`), then cut over by moving the address
(or the reverse-proxy target). The bridge is unaffected by construction: Seahub reaches it at
`http://192.168.1.116:8778/wopi/discovery.xml`, an address of LXC 116 that does not move with Seafile.
Nothing to buy: one user, free tier is three.

**D4 — Pin the build, do not chase "latest".** 12.0.27 for D1, 13.0.30 for D3, each with its sha256
recorded in the run's evidence directory. The numbers come from the 2026-11-24 advisory; the packages
need a free Customer Center account, which is **NOT VERIFIED** from this host.

**D5 — Rebuild the Python venv from the pinned list instead of patching it.** The current venv carries
Django 6.0.7 and pillow 12.3.0 while Seahub actually loads its bundled Django 4.2.21; 13.0 pins Django
5.2.*, `pyjwt` 2.15.*, pillow 13.0.*. A fresh venv from the pin list is reproducible, a patched drifting
one is not. On the Docker target the image owns this, so the decision only binds a binary 13 install —
which D2 rules out — and is recorded so the question is not re-opened.

**D6 — The human acceptance click is a gate, performed by the owner in a scheduled window.**
Headless Chromium cannot do it (measured, §3). The runbook therefore stops at that step: no upgrade is
accepted, and no "done" is reported, until the owner has opened a DOCX from Seahub and clicked
"Copier" in the detached window on a desktop browser. Budget ~10 minutes of the owner's time inside
the cutover window; D1 needs it once, D3 once.

**D7 — Re-create a spare admin seat before D1 runs. Decided, not executed.**
The merge left one account that is both bootstrap admin and only human login. If its password is lost
or an auth change breaks during the upgrade, no one gets in, and there is no recovery path short of
SQL. Free tier allows three users, so one empty admin account with credentials in Vaultwarden restores
the safety margin. Not done here: it needs a password chosen by the owner, and it is a production
write that was not part of the merge.

### Previously open questions

1. ~~Is C (Docker) acceptable as the target, or must the install stay binary?~~ **Answered: C, on a new
   host (D3); binary 12→13 rejected (D2).**
2. ~~Consolidate to a single account?~~ **Answered on 2026-11-29: consolidated.** The owner chose one
   account. The four libraries of `e08f3d95…@auth.local` (personal documents, lab fixtures, an empty
   one) were transferred to `admin@seafile.local` with `transfer_repo(…, is_share=True)`, ownership
   was re-read from Seafile and the file listings checked, then the UUID account was deleted. See
   `lab/real-seafile/results/2026-11-29-account-cleanup/REPORT.md`. Remaining consequence: the single
   account is now both the bootstrap admin and the only human login, so its password is a single
   point of failure — a second (empty) admin seat may be wanted again before the upgrade.
3. ~~Is it acceptable to do A now (12.0.27) and treat 13.0 as a separate, later change?~~ **Answered:
   yes, A now (D1), 13.0 as the separate Docker migration (D3).**
4. ~~Who performs the human acceptance click after the upgrade?~~ **Answered: the owner, and it gates
   the run (D6).**

### Execution order implied by these decisions

1. D7 — spare admin seat created, credentials in Vaultwarden (needs an owner-chosen password).
2. D1 — 12.0.27 in a maintenance window, after the off-host copy to PVE 01 and a recorded baseline;
   D6 click in the same window; CI-style evidence under `lab/real-seafile/results/<date>-seafile-12.0.27/`.
3. D3 — new LXC + volume, Docker 13.0.30 stack, dry run against the bridge from the new host, then
   cutover; D6 click again.
4. Only after both: rewrite §1 of this note with the new measured facts and retire the 12.0 numbers.

Dependencies worth stating: step 2 does not depend on step 3 and should not wait for it, because the
security gap is open today and 12.0 support ends in about four weeks; step 3 is the only path that
13.0 keeps supported, and it is a migration, not an upgrade.
