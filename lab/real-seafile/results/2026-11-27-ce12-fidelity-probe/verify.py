"""Verify both the standard CE12 edit replay and the OCR-gated fidelity run."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent
FIDELITY = HERE / "fidelity"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


subprocess.run([sys.executable, "verify.py"], cwd=HERE / "standard", check=True)
report = json.loads((FIDELITY / "fidelity.json").read_text())
assert (report["passed"], report["failed"], len(report["checks"])) == (67, 16, 83)
checks = {check["name"]: check for check in report["checks"]}

gate_suffixes = (
    "editor_opened", "edit_registered", "save_confirmed",
    "save_payload_matches_seafile_readback", "saved_file_contains_typed_marker",
    "save_created_seafile_version", "reopen_login", "reopen_ready",
    "reopened_marker_visible", "reopen_editor_received_saved_bytes",
    "editor_reopen_verified", "fidelity_stable_across_editor_reopen",
    "post_reopen_api_bytes_unchanged",
)
for kind, extension in (("docx", ".docx"), ("xlsx", ".xlsx"), ("pptx", ".pptx")):
    case = report["cases"][kind]
    assert case["reopen"]["verified"] is True
    for suffix in gate_suffixes:
        check = checks[f"{kind}_{suffix}"]
        assert check["ok"] is True, (check["name"], check["detail"])
    directory = FIDELITY / kind
    saved = (directory / f"{kind}-after-save{extension}").read_bytes()
    assert saved == (directory / f"{kind}-save-payload{extension}").read_bytes()
    assert saved == (directory / f"{kind}-reopen-relay{extension}").read_bytes()
    assert saved == (directory / f"{kind}-post-reopen-readback{extension}").read_bytes()
    assert digest(directory / f"{kind}-after-save{extension}") == case["saved_readback_sha256"]
    assert digest(directory / f"{kind}-save-payload{extension}") == case["save_payload_sha256"]
    assert digest(directory / f"{kind}-reopen-relay{extension}") == case["reopen"]["relay_sha256"]
    assert digest(directory / f"{kind}-post-reopen-readback{extension}") == case["post_reopen_api_sha256"]

failed = [check for check in report["checks"] if not check["ok"]]
assert len(failed) == 16
assert all("_fidelity_" in check["name"] and check["detail"] == "ALTERED" for check in failed)
assert sum(check["name"].startswith("docx_fidelity_") for check in failed) == 12
assert sum(check["name"].startswith("xlsx_fidelity_") for check in failed) == 4
assert not any(check["name"].startswith("pptx_fidelity_") for check in failed)
assert checks["xlsx_fidelity_charts"]["detail"] == "NOT_SUPPORTED"

source_hashes = report["provenance"]["scripts_sha256"]
for name, expected in source_hashes.items():
    assert digest(ROOT / "lab/real-seafile" / name) == expected, name

standard_reports = [json.loads(path.read_text())
                    for path in sorted((HERE / "standard").glob("*-browser.json"))]
for name, body in (("standard", json.dumps(standard_reports)),
                   ("fidelity", (FIDELITY / "fidelity.json").read_text())):
    assert not re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+", body), name
    assert not re.search(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", body), name

print("PASS: standard 66/66; fidelity end-to-end gates pass for DOCX/XLSX/PPTX; "
      "16 bounded feature alterations are retained; source hashes match")
