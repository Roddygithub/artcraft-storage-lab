#!/usr/bin/env python3
"""Measure the detached-window clipboard path on production (2026-11-29).

What it establishes, in one run against the real pve01 deployment:

1. Inside Seahub's WOPI iframe, ``clipboard-write`` is **denied** by permissions
   policy and no permission grant can change that.
2. The "separate window" button hands the session to a top-level page on the
   bridge origin, where the same query is **not denied** - for the window and
   for the editor iframe under it.
3. With the permission granted, the editor frame can write and read back a
   marker through ``navigator.clipboard``, i.e. the policy no longer blocks the
   editor's copy path.

Caveat kept explicit: granting the permission through the automation harness is
not the same as a human clicking Copy in a desktop browser. That last step is
hardware acceptance and is recorded as NOT PERFORMED here.

Usage:
    SEAFILE_URL=... BRIDGE_URL=... ADMIN_EMAIL=... ADMIN_PASSWORD=... \\
    RESULTS_DIR=... python3 .../popout_probe.py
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
BRIDGE = rs.BRIDGE
MARKER = "artcraftclipmarker" + str(int(time.time()))[-5:]

checks = []


def check(name, ok, detail=""):
    checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:1500]})
    print(("PASS " if ok else "FAIL ") + name + (f"  -- {detail}" if detail else ""), flush=True)
    return bool(ok)


def permission(frame_or_page):
    try:
        return frame_or_page.evaluate(
            "navigator.permissions.query({name:'clipboard-write'}).then(r => r.state)"
        )
    except Exception as exc:  # pragma: no cover - diagnostic path
        return "error:" + str(exc)


def main() -> int:
    os.makedirs(RESULTS, exist_ok=True)
    owner = rs.api_token(rs.ADMIN, rs.ADMIN_PW)
    st, repo = rs.api(owner, "POST", "/api2/repos/", {"name": f"popout-{int(time.time())}"})
    repo_id = repo["repo_id"]
    name = "popout.docx"
    fid = rs.upload(owner, repo_id, name, rs.minimal_docx("popout probe"))
    check("probe_file_uploaded", bool(fid), name)

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--disable-dev-shm-usage"])
        ctx = browser.new_context(viewport={"width": 1400, "height": 867}, ignore_https_errors=True)
        page = ctx.new_page()
        wrp.login(page, rs.ADMIN, rs.ADMIN_PW)
        page.goto(f"{rs.SEAFILE}/lib/{repo_id}/file/{name}", wait_until="domcontentloaded")
        frames = wrp.bridge_frames(page, 30)
        check("framed_editor_page_loaded", any("/edit/wordcraft" in u for u in frames), json.dumps(frames)[:300])

        host = next((f for f in page.frames if "/edit/wordcraft" in f.url), None)
        editor = next((f for f in page.frames if "/editors/wordcraft" in f.url), None)
        if host is None or editor is None:
            check("framed_frames_present", False, "host or editor frame missing")
            browser.close()
            return 1

        framed_state = permission(host)
        editor_framed_state = permission(editor)
        check("framed_host_clipboard_is_denied", framed_state == "denied", framed_state)
        check("framed_editor_clipboard_is_denied", editor_framed_state == "denied", editor_framed_state)

        # The grant cannot rescue a policy-denied document: this is the control.
        ctx.grant_permissions(["clipboard-write", "clipboard-read"], origin=BRIDGE)
        still_denied = permission(host)
        check("grant_does_not_lift_a_policy_denial", still_denied == "denied", still_denied)
        page.screenshot(path=os.path.join(RESULTS, "framed-before-handoff.png"))

        with ctx.expect_page() as popup_info:
            host.click("#popout")
        popup = popup_info.value
        popup.wait_for_load_state()
        check("separate_window_opened_on_the_bridge_origin", popup.url.rstrip("/") == BRIDGE + "/detached", popup.url)

        popup.wait_for_function(
            "() => document.getElementById('status') && /ready|read-only/.test(document.getElementById('status').textContent)",
            timeout=60000,
        )
        check("separate_window_loaded_the_document", True,
              popup.locator("#status").inner_text()[:120])

        popup_state = permission(popup)
        check("separate_window_clipboard_is_not_denied", popup_state in ("prompt", "granted"), popup_state)

        popup_editor = None
        deadline = time.time() + 30
        while time.time() < deadline and popup_editor is None:
            popup_editor = next((f for f in popup.frames if "/editors/wordcraft" in f.url), None)
            if popup_editor is None:
                popup.wait_for_timeout(500)
        if popup_editor is None:
            check("separate_window_editor_frame_present", False, "no editor frame")
        else:
            state = permission(popup_editor)
            check("separate_window_editor_clipboard_is_not_denied", state in ("prompt", "granted"), state)
            wrote = popup_editor.evaluate(
                "async (m) => { try { await navigator.clipboard.writeText(m); return 'ok'; }"
                " catch (e) { return 'fail:' + e.name; } }", MARKER)
            check("editor_frame_can_write_the_clipboard", wrote == "ok", wrote)
            read_back = popup_editor.evaluate(
                "async () => { try { return await navigator.clipboard.readText(); }"
                " catch (e) { return 'fail:' + e.name; } }")
            check("clipboard_read_back_matches_the_marker", read_back == MARKER,
                  f"{read_back!r} vs {MARKER!r}")
            popup.screenshot(path=os.path.join(RESULTS, "separate-window-editor.png"))

            # A window that cannot save would be worse than no window at all.
            before = rs.history(owner, repo_id, name)
            marker2 = "detachedsave" + str(int(time.time()))[-5:]
            box = popup.locator("#frame").bounding_box()
            popup.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
            popup.wait_for_timeout(800)
            popup.keyboard.press("Control+End")
            popup.keyboard.type(f" Typed in the separate window {marker2}. ", delay=30)

            def status_text():
                return popup.locator("#status").inner_text()

            deadline = time.time() + 20
            while time.time() < deadline and "unsaved" not in status_text().lower():
                popup.wait_for_timeout(400)
            check("separate_window_typed_edit_is_unsaved", "unsaved" in status_text().lower(), status_text()[:120])

            popup.keyboard.press("Control+s")
            deadline = time.time() + 90
            saved = False
            while time.time() < deadline:
                if "saved to seafile" in status_text().lower():
                    saved = True
                    break
                popup.wait_for_timeout(500)
            check("separate_window_save_confirmed", saved, status_text()[:160])

            after = before
            deadline = time.time() + 60
            while time.time() < deadline:
                after = rs.history(owner, repo_id, name)
                if len(after) > len(before):
                    break
                time.sleep(1)
            check("separate_window_save_creates_a_version",
                  len(after) > len(before) and after[0]["creator"] == rs.ADMIN,
                  f"history {len(before)}->{len(after)} creator={after[0]['creator'] if after else None}")
            got, _ = rs.download(owner, repo_id, name)
            check("separate_window_saved_bytes_contain_the_marker",
                  marker2 in rs.docx_text(got).lower(), f"len={len(got)}")
            popup.screenshot(path=os.path.join(RESULTS, "separate-window-saved.png"))

        parent_status = host.evaluate("document.getElementById('status').textContent")
        check("framed_page_reports_the_handoff", "separate window" in parent_status, parent_status[:160])
        blanked = host.evaluate("document.getElementById('frame').getAttribute('src') === null")
        check("framed_page_stopped_editing", blanked, "iframe src removed")
        page.screenshot(path=os.path.join(RESULTS, "framed-after-handoff.png"))
        browser.close()

    failed = [c["name"] for c in checks if not c["ok"]]
    outcome = {
        "ran_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "repo_id": repo_id,
        "bridge": BRIDGE,
        "marker": MARKER,
        "hardware_acceptance": "NOT PERFORMED (a human clicking Copy in a desktop browser is required)",
        "checks": checks,
        "failed": failed,
        "passed": len(checks) - len(failed),
    }
    with open(os.path.join(RESULTS, "popout.json"), "w") as fh:
        json.dump(outcome, fh, indent=1, sort_keys=True)
    print(f"\n{outcome['passed']} passed, {len(failed)} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
