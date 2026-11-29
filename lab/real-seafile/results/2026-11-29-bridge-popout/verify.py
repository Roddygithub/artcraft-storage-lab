#!/usr/bin/env python3
"""Verify the retained detached-window evidence (2026-11-29).

Does not contact production. Checks the assertion counts, the specific claims
the README makes (framed denial, grant cannot lift it, clipboard not denied in
the detached window, save + version from that window), the framed regression,
screenshot presence, the open-review fields and sanitizer cleanliness.

Usage:
    python3 lab/real-seafile/results/2026-11-29-bridge-popout/verify.py
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[3]

EXPECTED = {"popout.json": (17, 0), "browser-pptx-regression.json": (15, 0)}

REQUIRED = {
    "popout.json": (
        "framed_host_clipboard_is_denied",
        "framed_editor_clipboard_is_denied",
        "grant_does_not_lift_a_policy_denial",
        "separate_window_opened_on_the_bridge_origin",
        "separate_window_loaded_the_document",
        "separate_window_clipboard_is_not_denied",
        "separate_window_editor_clipboard_is_not_denied",
        "editor_frame_can_write_the_clipboard",
        "clipboard_read_back_matches_the_marker",
        "separate_window_save_confirmed",
        "separate_window_save_creates_a_version",
        "separate_window_saved_bytes_contain_the_marker",
        "framed_page_stopped_editing",
    ),
    "browser-pptx-regression.json": (
        "pptx_opened_from_seafile_file_list",
        "pptx_save_confirmed_by_host",
        "pptx_new_version_attributed_to_user",
        "pptx_fresh_editor_loaded_persisted_edit",
        "pptx_save_did_not_download",
    ),
}

SCREENSHOTS = (
    "framed-before-handoff.png",
    "framed-after-handoff.png",
    "separate-window-editor.png",
    "separate-window-saved.png",
    "pptx-before-edit.png",
    "pptx-typed.png",
    "pptx-saved.png",
    "pptx-reopened.png",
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
    for required in REQUIRED[name]:
        check(f"{name}_has_{required}", required in checks)
    with_detail = [c["name"] for c in payload["checks"] if c["detail"]]
    check(f"{name}_retains_detail", bool(with_detail), f"{len(with_detail)} checks with detail")

relay = HERE / "pptx-first-relay.pptx"
readback = HERE / "pptx-readback.pptx"
check("framed_regression_readback_equals_relay", sha256(relay) == sha256(readback),
      f"{sha256(readback)[:16]}…")

for shot in SCREENSHOTS:
    check(f"screenshot_{shot}", (HERE / shot).is_file() and (HERE / shot).stat().st_size > 0)

provenance = json.loads((HERE / "provenance.json").read_text(encoding="utf-8"))
check("provenance_declares_production_touched", provenance.get("production_touched") is True)
check("provenance_keeps_rollback_image", "2026-11-29-pptx" in provenance["deployment"]["previous_image"])
check("provenance_records_hardware_acceptance_as_not_performed",
      any("Hardware acceptance: NOT PERFORMED" in item for item in provenance["limitations"]))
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
