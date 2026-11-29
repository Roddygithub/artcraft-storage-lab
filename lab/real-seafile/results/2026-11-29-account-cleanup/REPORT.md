# Seafile account cleanup — 2026-11-29

Scope: remove the script-created test accounts on the production Seafile host (LXC 108) so the
instance stays inside the free three-seat Professional tier, without touching the WOPI bridge or
the data the owner keeps.

Status: **EXECUTED** — two accounts deleted, then (same day, owner authorisation) the third account's
libraries were transferred to the remaining account and that account was deleted too. One account left.

## What was found

Seahub authenticates against **ccnet**, not `auth_user`:
`AUTHENTICATION_BACKENDS = ('seahub.base.accounts.AuthBackend',)` →
`seahub/base/accounts.py` → `ccnet_api.get_emailuser`. `seahub_db.auth_user` therefore says nothing
about who can log in; `ccnet_db.EmailUser` is the source of truth.

Before the cleanup, `ccnet_db.EmailUser` held **4** rows, all `is_staff=1` (admin):

| Email | Created (ctime) | Owned libraries |
|---|---|---|
| `admin@seafile.local` | 2026-07-28 07:24 | none (System template only) |
| `e08f3d95…@auth.local` | 2026-07-28 08:40 | 4 |
| `93e57787…@auth.local` | 2026-07-28 09:16 | none |
| `93a863df…@auth.local` | 2026-07-28 09:34 | none |

The three `…@auth.local` accounts are UUID-login accounts of the kind `UserManager.create_ldap_user`
generates, created within 54 minutes of each other, all promoted to admin. `e08f3d95…` has contact
email set and logged in on 2026-11-12, so it is the human working account; `admin@seafile.local`
last logged in 2026-08-21.

## What was executed

1. **Backup, off-LXC.** `mysqldump --single-transaction --quick --routines --events --databases
   ccnet_db seafile_db seahub_db | gzip -9`, 12 MB, 168 tables. Copied to PVE 01.
2. **Export of every library owned by the test account**, via `seaf-fsck.sh -E <dir> <repo_id>`
   (read-only, server left running): 3 of 4 libraries exported, 25 files, ~2.9 MB. The fourth
   ("Ma bibliothèque") has no commits and exports nothing, which matches its 0-byte size.
3. **Deletion of the two accounts that own nothing**, through the same code path the admin UI uses
   (`User.objects.get(email=…).delete()`), not by raw SQL.
4. **Purge of 4 orphan `base_userlastlogin` rows** (usernames no longer in `ccnet_db.EmailUser`,
   including two `@lab.test` accounts created and deleted by today's bridge tests).

Not executed in this step: **deleting `e08f3d95…`**. Its "Google Drive" library holds the owner's
personal documents (administrative paperwork, a thesis contract, medical certificates, a GitHub
recovery-code file) plus the lab's synthetic WOPI fixtures in two other libraries. `User.delete()`
deletes every owned repository (`seafile_api.remove_repo` in `seahub/base/accounts.py`), so this is
a data-loss operation, not a cleanup. Left untouched and reported instead — the owner then
authorised the merge described below.

## Verification after the change

| Check | Result |
|---|---|
| `ccnet_db.EmailUser` rows | 2 (`admin@seafile.local`, `e08f3d95…`), both active |
| `seahub_db.base_userlastlogin` rows | 2, matching the two accounts |
| Repository ownership | unchanged: 4 libraries on `e08f3d95…`, 1 System template |
| `api2/ping` (loopback + public HTTPS) | 200 / 200 |
| Bridge `/healthz` | 200 |
| Bridge `/wopi/discovery.xml` | 200 |
| Seahub restarted | no |

The bridge holds no Seafile credentials: it forwards the WOPI `access_token` to `WOPISrc`
(`bridge/app.py`), so removing user accounts cannot break its authentication.

## Merge of the last two accounts (owner authorised 2026-11-29, "occupe toi de tout" → "oui fusionne")

Goal: one account, `admin@seafile.local`, keeping every library and file. Order matters — the data
had to move **before** the account was deleted, because `User.delete()` removes owned repositories.

1. **Transfer, not copy.** `transfer_repo(repo_id, 'admin@seafile.local', is_share=True)`
   (`seahub/utils/__init__.py`, the same function the admin panel's "transfer" action calls). With
   `is_share=True` it goes through `SeafileDB.set_repo_owner` plus `update_repo_user_shares`, so
   shares and the old owner's repo token are handled; `is_share=False` would leave stale shares.
2. **Ownership re-read from Seafile** after the transfer: all four repos answered
   `get_repo_owner == admin@seafile.local`, and `get_owned_repo_list(e08f3d95…)` was empty.
3. **Content checked, not assumed.** Root listing of each transferred library:

| Library | Root entries after transfer |
|---|---|
| Google Drive | 6 (5 files/dirs incl. the recovery-code file, directories intact) |
| OnlyOffice | 1 (`artcraft-lab`) |
| ArtCraft GPT Review Synthetic | 11 fixture files |
| Ma bibliothèque | 0 (empty by design) |

4. **Account deleted** through `User.objects.get(email=…).delete()`; the `User.DoesNotExist` probe
   after it printed `DELETED`.
5. **One orphan `base_userlastlogin` row purged**; `1` row removed, only `admin@seafile.local` left.
6. **Personal GitHub recovery codes** (15 lines, still in the "Google Drive" library as
   `github-recovery-codes.txt`) extracted from the library archive and stored in the owner's
   Vaultwarden at the owner's request: a secure note "GitHub — codes de récupération"
   (id `9d463a94-8ab3-4adc-a5b2-79ad45d134e8`) on `https://vaultwarden.home.arpa:8000`
   (LXC 102), created through the `bw` CLI as `r.salardon@gmail.com`.
   - Unlock used the owner's master password passed only as an environment variable to
     `bw unlock --passwordenv`; no session token or password was written to disk, and the vault was
     re-locked (`bw lock`) at the end of the same command — `bw status` reads `locked`.
   - **Verified by reading the item back**: `bw get item <id> | jq -r .notes` compared equal to the
     extracted file (191 characters, 15 codes). The local copy and the in-library archive extract on
     the LXC were deleted afterwards; the original file in the library is still there, and deleting
     it is the owner's call.
   - The certificate at `~/.config/qs-bitwarden-cli/vaultwarden.home.arpa.pem` is needed
     (`NODE_EXTRA_CA_CERTS`), otherwise `bw` and `curl` fail with a TLS error on the self-signed cert.

## Verification after the change

| Check | Result |
|---|---|
| `ccnet_db.EmailUser` rows | **1** (`admin@seafile.local`, `is_staff=1`, `is_active=1`) |
| `seahub_db.base_userlastlogin` rows | 1, matching that account |
| `RepoOwner` rows | 4 on `admin@seafile.local`, 1 `System` template; nothing on the deleted account |
| Share rows (`share_*`, `repo_share_invitation`) | 0 — the old `e08f3d95… → admin` share collapsed with the transfer, no self-share left |
| `api2/ping` (loopback, then public HTTPS `…/api2/ping/`) | 301 → 200 (trailing-slash redirect only) / **200** |
| Bridge `/healthz` (inside LXC 116, port 8778) | **200** |
| Bridge `/wopi/discovery.xml` | **200** |
| Seahub restarted | no |
| Library ownership | unchanged content, new owner |
| Vaultwarden entry | created, notes read back identical, vault re-locked |

## Artifacts

Off-repository, root-owned, **not** committed (the dump contains password hashes):

- PVE 01 `/root/artcraft-seafile-cleanup-20261129/dbs-20261129.sql.gz`
  sha256 `3c8776980ca5bb4ae06ae51e1159b6f77222aa26a9808d23b828ffd268aca456`
- PVE 01 `/root/artcraft-seafile-cleanup-20261129/libraries-20261129.tar.gz`
  sha256 `2f7689c8f168f7f214b073ffa23cf1d497a74f85e01728d9fdbe5bfea3a7453d`
- LXC 108 keeps the same two files under `/root/artcraft-seafile-cleanup-20261129/`.

Both directories are `700` and both files `600`. They were created with the default umask, i.e.
world-readable (`644`), and were tightened on 2026-11-29 21:40 after this was noticed — the dump
contains password hashes. The library archive was also copied to PVE 01 at that point: only the dump
had been copied before, although the earlier draft of this report claimed both.

## Rollback

Restore the dump (it recreates `EmailUser` rows and the deleted `base_userlastlogin` entries):

```
gunzip -c dbs-20261129.sql.gz | mysql
```

The libraries were never deleted, so no storage restore is needed for the merge. If the UUID account
itself must come back, the dump recreates its `EmailUser` row — but the libraries would still be
owned by `admin@seafile.local`, so ownership would have to be transferred back.

## Decision taken

Consolidated on `admin@seafile.local`: the owner answered "oui fusionne les deux comptes".
Consequence to keep in mind — that account is now the only login **and** the bootstrap admin, so it
is a single point of failure; a second empty admin seat can be re-created in a minute if wanted
(and there is room for two more inside the three-user free tier).

## Limitations

- The transfer used the Seahub Python API, not the admin panel's browser action; both call the same
  `transfer_repo`, but the panel itself was not clicked.
- No login was attempted with `admin@seafile.local` after the merge (its password is not known to
  this session), so "the account still works" rests on the DB rows and the unauthenticated
  `api2/ping`, not on a real login.
- HTTPS `/api2/ping` without the trailing slash answers **301** to `/api2/ping/`, which answers 200;
  the earlier draft's "200 / 200" glossed over that redirect.
- The WOPI round-trip (open → edit → save) was not replayed after the change; only the bridge's
  health and discovery endpoints were probed. Nothing in the removed rows was referenced by the
  bridge configuration.
