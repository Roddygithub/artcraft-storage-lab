#!/usr/bin/env python3
"""Verify the retained DOCX/XLSX production widening evidence (2026-11-29).

Does not contact production. Checks the counts the README claims, the required
assertion names, byte equality between each relay and readback pair, screenshot
presence, the open-review fields and that the sanitizer still reports the JSON
files clean.

Usage:
    python3 lab/real-seafile/results/2026-11-29-docx-xlsx-cutover/verify.py
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[3]

EXPECTED = {
    "browser-wordcraft.json": (24, 0),
    "browser-gridcraft.json": (27, 0),
    "routing.json": (18, 0),
}

REQUIRED = {
    "browser-wordcraft.json": (
        "wordcraft_opened_from_seafile_file_list",
        "wordcraft_save_confirmed_by_host_page",
        "wordcraft_save_creates_seafile_version_by_user",
        "wordcraft_reopen_bytes_identical_to_the_saved_version",
        "wordcraft_reopen_second_save_creates_seafile_version_by_user",
        "wordcraft_saves_did_not_download",
    ),
    "browser-gridcraft.json": (
        "gridcraft_opened_from_seafile_file_list",
        "gridcraft_save_confirmed_by_host_page",
        "gridcraft_save_creates_seafile_version_by_user",
        "gridcraft_reopen_bytes_identical_to_the_saved_version",
        "gridcraft_reopen_second_save_creates_seafile_version_by_user",
        "gridcraft_saves_did_not_download",
    ),
    "routing.json": (
        "owner_docx_gets_wopi_edit_route",
        "owner_xlsx_gets_wopi_edit_route",
        "owner_pptx_gets_wopi_edit_route",
        "reader_docx_gets_no_wopi_route",
        "reader_xlsx_gets_no_wopi_route",
        "reader_pptx_gets_no_wopi_route",
        "reader_docx_page_has_no_wopi_token",
        "reader_xlsx_page_has_no_wopi_token",
        "reader_pptx_page_has_no_wopi_token",
    ),
}

BYTE_PAIRS = (
    ("wordcraft-first-relay.docx", "wordcraft-first-readback.docx"),
    ("gridcraft-first-relay.xlsx", "gridcraft-first-readback.xlsx"),
)

SCREENSHOTS = (
    "wordcraft-opened.png", "wordcraft-typed.png", "wordcraft-saved.png",
    "wordcraft-reopened.png", "wordcraft-reopened-saved.png",
    "gridcraft-opened.png", "gridcraft-typed.png", "gridcraft-saved.png",
    "gridcraft-reopened.png", "gridcraft-reopened-saved.png",
    "routing-owner-pptx.png", "routing-owner-docx.png", "routing-owner-xlsx.png",
    "routing-reader-pptx.png", "routing-reader-docx.png", "routing-reader-xlsx.png",
)

failures: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(("PASS " if ok else "FAIL ") + name + (f"  -- {detail}" if detail else ""))
    if not ok:
        failures.append(name)


def sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


for name, (passed, failed) in EXPECTED.items():
    payload = json.loads((HERE / name).read_text(encoding="utf-8"))
    checks = {c["name"]: c for c in payload["checks"]}
    check(f"{name}_counts", payload["passed"] == passed and payload["failed"] == failed,
          f"passed={payload['passed']} failed={payload['failed']}")
    check(f"{name}_no_failed_check", not [c for c in payload["checks"] if not c["ok"]])
    for required in REQUIRED[name]:
        check(f"{name}_has_{required}", required in checks)
    with_detail = [c["name"] for c in payload["checks"] if c["detail"]]
    check(f"{name}_retains_detail", bool(with_detail), f"{len(with_detail)} checks with detail")

for relay_name, readback_name in BYTE_PAIRS:
    relay, readback = HERE / relay_name, HERE / readback_name
    check(f"{relay_name}_readback_equals_relay", sha256(relay) == sha256(readback),
          f"{sha256(readback)[:16]}…")

for original, readback in (("wordcraft-original.docx", "wordcraft-first-readback.docx"),
                           ("gridcraft-original.xlsx", "gridcraft-first-readback.xlsx")):
    check(f"{original}_changed_by_the_edit",
          sha256(HERE / original) != sha256(HERE / readback))

for shot in SCREENSHOTS:
    check(f"screenshot_{shot}", (HERE / shot).is_file() and (HERE / shot).stat().st_size > 0)

provenance = json.loads((HERE / "provenance.json").read_text(encoding="utf-8"))
check("provenance_declares_production_touched", provenance.get("production_touched") is True)
check("provenance_lists_three_extensions",
      provenance["production"]["wopi_settings"]["OFFICE_WEB_APP_EDIT_FILE_EXTENSION"]
      == ["pptx", "docx", "xlsx"])
check("provenance_keeps_view_tokens_disabled",
      provenance["production"]["wopi_settings"]["OFFICE_WEB_APP_FILE_EXTENSION"] == [])
check("provenance_keeps_review_open",
      provenance["review"]["independent_review"] == "NOT PERFORMED"
      and provenance["review"]["gpt_final_gate"] == "PENDING")

sanitizer = REPO / "scripts" / "sanitize-browser-evidence.py"
if sanitizer.is_file():
    import subprocess

    for name in EXPECTED:
        proc = subprocess.run([sys.executable, str(sanitizer), "--check", str(HERE / name)],
                              capture_output=True, text=True)
        check(f"{name}_is_sanitized", proc.returncode == 0, (proc.stdout + proc.stderr).strip())
else:
    check("sanitizer_available", False, f"missing {sanitizer}")

print()
if failures:
    print(f"{len(failures)} check(s) FAILED: {failures}")
    sys.exit(1)
print("all checks passed")
