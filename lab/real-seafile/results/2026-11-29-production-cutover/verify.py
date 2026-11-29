#!/usr/bin/env python3
"""Verify the retained 2026-11-29 production cutover evidence.

This does not re-run anything against production. It checks that the retained
files still say what the README claims: the browser suite is 15/15, the routing
probe is 10/10, the saved PPTX readback is byte-identical to the relay bytes it
was compared against, the screenshots exist, and no sanitizer-forbidden
identifier reappeared in the published JSON.

Usage:
    python3 lab/real-seafile/results/2026-11-29-production-cutover/verify.py
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[3]

SCREENSHOTS = (
    "pptx-before-edit.png",
    "pptx-typed.png",
    "pptx-saved.png",
    "pptx-reopened.png",
    "routing-owner-pptx.png",
    "routing-owner-docx.png",
    "routing-reader-pptx.png",
)

REQUIRED_CHECKS = {
    "browser.json": (
        "pptx_opened_from_seafile_file_list",
        "pptx_save_confirmed_by_host",
        "pptx_new_version_attributed_to_user",
        "pptx_same_file_readback_equals_relay",
        "pptx_fresh_editor_loaded_persisted_edit",
        "pptx_save_did_not_download",
    ),
    "routing.json": (
        "owner_pptx_gets_wopi_edit_route",
        "owner_pptx_page_carries_wopi_token",
        "owner_docx_gets_no_wopi_route",
        "reader_pptx_gets_no_wopi_route",
        "reader_pptx_page_has_no_wopi_token",
        "reader_pptx_shows_fallback_page",
    ),
}

EXPECTED = {"browser.json": (15, 0), "routing.json": (10, 0)}

failures: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(("PASS " if ok else "FAIL ") + name + (f"  -- {detail}" if detail else ""))
    if not ok:
        failures.append(name)


def sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


for name in ("browser.json", "routing.json"):
    payload = json.loads((HERE / name).read_text(encoding="utf-8"))
    checks = {c["name"]: c for c in payload["checks"]}
    passed, failed = EXPECTED[name]
    check(
        f"{name}_counts",
        payload["passed"] == passed and payload["failed"] == failed,
        f"passed={payload['passed']} failed={payload['failed']}",
    )
    check(f"{name}_no_failed_check", not [c for c in payload["checks"] if not c["ok"]])
    for required in REQUIRED_CHECKS[name]:
        check(f"{name}_has_{required}", required in checks, "" if required in checks else "missing")
    detail_kept = [c["name"] for c in payload["checks"] if c["detail"]]
    check(f"{name}_retains_detail", bool(detail_kept), f"{len(detail_kept)} checks with detail")

relay = HERE / "pptx-first-relay.pptx"
readback = HERE / "pptx-readback.pptx"
check(
    "readback_equals_relay_bytes",
    sha256(relay) == sha256(readback),
    f"{sha256(readback)[:16]}…",
)
check(
    "saved_edit_changed_the_file",
    sha256(HERE / "pptx-original.pptx") != sha256(readback),
    "readback differs from the uploaded original",
)

for shot in SCREENSHOTS:
    check(f"screenshot_{shot}", (HERE / shot).is_file() and (HERE / shot).stat().st_size > 0)

provenance = json.loads((HERE / "provenance.json").read_text(encoding="utf-8"))
check(
    "provenance_declares_production_touched",
    provenance.get("production_touched") is True,
)
check(
    "provenance_keeps_review_open",
    provenance["review"]["independent_review"] == "NOT PERFORMED"
    and provenance["review"]["gpt_final_gate"] == "PENDING",
)

sanitizer = REPO / "scripts" / "sanitize-browser-evidence.py"
if sanitizer.is_file():
    import subprocess

    for name in ("browser.json", "routing.json"):
        proc = subprocess.run(
            [sys.executable, str(sanitizer), "--check", str(HERE / name)],
            capture_output=True,
            text=True,
        )
        check(f"{name}_is_sanitized", proc.returncode == 0, (proc.stdout + proc.stderr).strip())
else:
    check("sanitizer_available", False, f"missing {sanitizer}")

print()
if failures:
    print(f"{len(failures)} check(s) FAILED: {failures}")
    sys.exit(1)
print("all checks passed")
