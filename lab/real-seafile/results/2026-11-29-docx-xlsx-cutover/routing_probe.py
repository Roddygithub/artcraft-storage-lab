#!/usr/bin/env python3
"""Production routing probe for the DOCX/XLSX widening (pve01, LXC 108 + 116).

Question: with the deployed configuration

    OFFICE_WEB_APP_FILE_EXTENSION = ()
    OFFICE_WEB_APP_EDIT_FILE_EXTENSION = ('pptx', 'docx', 'xlsx')

does the owner get the bridge edit route for all three formats, and does a
read-only share recipient still get no WOPI route and no token for any of them?

This is the counterpart of the PPTX-only probe in
``2026-11-29-production-cutover/routing_probe.py``; the widening is only safe
while every read-only view stays unrouted.

The accounts are created separately (Seahub's admin user API needs admin
rights) and passed in through the environment.

Usage:
    SEAFILE_URL=... BRIDGE_URL=... ADMIN_EMAIL=... ADMIN_PASSWORD=... \\
    READER_EMAIL=... READER_PASSWORD=... RESULTS_DIR=... \\
      python3 lab/real-seafile/results/2026-11-29-docx-xlsx-cutover/routing_probe.py
"""
from __future__ import annotations

import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
LAB = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, LAB)

import run_slice as rs  # noqa: E402
import wopi_routing_probe as wrp  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

RESULTS = os.environ.get("RESULTS_DIR", HERE)
READER = os.environ["READER_EMAIL"]
READER_PW = os.environ["READER_PASSWORD"]
# Only needed when the reader was created through the admin API and therefore
# logs in under a virtual id instead of its contact email.
READER_SHARE_ID = os.environ.get("READER_SHARE_ID", READER)

FILES = {
    "pptx": ("routing.pptx", rs.minimal_pptx()),
    "docx": ("routing.docx", rs.minimal_docx("routing probe")),
    "xlsx": ("routing.xlsx", rs.minimal_xlsx()),
}

checks = []


def check(name, ok, detail=""):
    checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:1500]})
    print(("PASS " if ok else "FAIL ") + name + (f"  -- {detail}" if detail else ""), flush=True)
    return bool(ok)


def main() -> int:
    os.makedirs(RESULTS, exist_ok=True)
    owner = rs.api_token(rs.ADMIN, rs.ADMIN_PW)
    st, repo = rs.api(owner, "POST", "/api2/repos/", {"name": f"routing-{int(time.time())}"})
    repo_id = repo["repo_id"]
    ids = {fname: rs.upload(owner, repo_id, fname, body) for fname, body in FILES.values()}
    check("probe_files_uploaded", all(ids.values()), f"{sorted(ids)}")

    st, body = rs.api(owner, "PUT",
                      f"/api2/shared-repos/{repo_id}/?share_type=personal&user={READER_SHARE_ID}&permission=r")
    check("share_readonly_accepted", st == 200, f"status={st} body={str(body)[:120]}")

    reader_tok = rs.api_token(READER, READER_PW)
    st, _ = rs.api(reader_tok, "GET", f"/api2/repos/{repo_id}/")
    check("reader_can_read_shared_repo", st == 200, f"status={st}")

    outcome = {"repo_id": repo_id, "reader": READER, "reader_login_id": READER_SHARE_ID, "checks": checks}

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--disable-dev-shm-usage"])
        ctx = browser.new_context(viewport={"width": 1400, "height": 867})
        page = ctx.new_page()
        wrp.login(page, rs.ADMIN, rs.ADMIN_PW)

        for ext, (name, _) in FILES.items():
            page.goto(f"{rs.SEAFILE}/lib/{repo_id}/file/{name}", wait_until="domcontentloaded")
            frames = wrp.bridge_frames(page, 30)
            check(f"owner_{ext}_gets_wopi_edit_route", any("/edit/" in u for u in frames), json.dumps(frames)[:400])
            check(f"owner_{ext}_page_carries_wopi_token", wrp.page_has_wopi_token(page))
            page.screenshot(path=os.path.join(RESULTS, f"routing-owner-{ext}.png"))

        rctx = browser.new_context(viewport={"width": 1400, "height": 867})
        rpage = rctx.new_page()
        wrp.login(rpage, READER, READER_PW)
        for ext, (name, _) in FILES.items():
            rpage.goto(f"{rs.SEAFILE}/lib/{repo_id}/file/{name}", wait_until="domcontentloaded")
            page_frames = wrp.bridge_frames(rpage, 30)
            check(f"reader_{ext}_gets_no_wopi_route", not page_frames, json.dumps(page_frames)[:400])
            check(f"reader_{ext}_page_has_no_wopi_token", not wrp.page_has_wopi_token(rpage))
            text = rpage.inner_text("body")
            check(f"reader_{ext}_shows_fallback_page",
                  ("not applicable" in text.lower()) or ("download" in text.lower()),
                  text[:200].replace("\n", " | "))
            rpage.screenshot(path=os.path.join(RESULTS, f"routing-reader-{ext}.png"))
        browser.close()

    failed = [c["name"] for c in checks if not c["ok"]]
    outcome["failed"] = failed
    outcome["passed"] = len(checks) - len(failed)
    with open(os.path.join(RESULTS, "routing.json"), "w") as fh:
        json.dump(outcome, fh, indent=2, sort_keys=True)
    print(f"\n{outcome['passed']} passed, {len(failed)} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
