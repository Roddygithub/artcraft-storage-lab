# Seafile account cleanup — 2026-11-29

Scope: remove the script-created test accounts on the production Seafile host (LXC 108) so the
instance stays inside the free three-seat Professional tier, without touching the WOPI bridge or
the data the owner keeps.

Status: **EXECUTED** for two accounts, **STOPPED** for the third (it holds personal documents).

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

Not executed: **deleting `e08f3d95…`**. Its "Google Drive" library holds the owner's personal
documents (administrative paperwork, a thesis contract, medical certificates, a GitHub recovery-code
file) plus the lab's synthetic WOPI fixtures in two other libraries. `User.delete()` deletes every
owned repository (`seafile_api.remove_repo` in `seahub/base/accounts.py`), so this is a data-loss
operation, not a cleanup. Left untouched and reported instead.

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

## Artifacts

Off-repository, root-owned, **not** committed (the dump contains password hashes):

- PVE 01 `/root/artcraft-seafile-cleanup-20261129/dbs-20261129.sql.gz`
  sha256 `3c8776980ca5bb4ae06ae51e1159b6f77222aa26a9808d23b828ffd268aca456`
- PVE 01 `/root/artcraft-seafile-cleanup-20261129/libraries-20261129.tar.gz`
  sha256 `2f7689c8f168f7f214b073ffa23cf1d497a74f85e01728d9fdbe5bfea3a7453d`
- LXC 108 keeps the same two files under `/root/artcraft-seafile-cleanup-20261129/`.

## Rollback

Restore the dump (it recreates `EmailUser` rows and the deleted `base_userlastlogin` entries):

```
gunzip -c dbs-20261129.sql.gz | mysql
```

The libraries were never deleted, so no storage restore is needed for this change.

## Open decision

Whether to consolidate the two remaining accounts into one: transfer `e08f3d95…`'s four libraries to
`admin@seafile.local`, then delete the UUID account — or keep the split (bootstrap admin + human
account) as it stands. Ownership of personal documents should not be moved without the owner saying so.

## Limitations

- The deletion used the Django/Seahub code path, not a browser session in the admin panel; both call
  `User.objects.get(email=…).delete()`, but the panel itself was not clicked.
- No login was attempted with any of the removed accounts before or after deletion (no passwords
  known), so "they can no longer log in" follows from the row being gone, not from a login test.
- The WOPI round-trip (open → edit → save) was not replayed after the change; only the bridge's
  health and discovery endpoints were probed. Nothing in the removed rows was referenced by the
  bridge configuration.
