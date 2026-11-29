#!/usr/bin/env python3
"""Recompute the CE12 fidelity verdicts from the retained 2026-11-27 bytes.

This does not re-run the lab. It reads the original and saved packages that the
2026-11-27 replay already committed, recovers the typed marker from the saved
package, and applies the corrected comparator from `lab/real-seafile/`.

Usage (from the repository root):
    python3 lab/real-seafile/results/2026-11-29-fidelity-comparator-correction/recompare.py

Exit status is 1 if any of the three formats still reports a regression.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import sys
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
SOURCE = ROOT / "lab/real-seafile/results/2026-11-27-ce12-fidelity-probe/fidelity"
sys.path.insert(0, str(ROOT / "lab/real-seafile"))
import fidelity_compare  # noqa: E402

FORMATS = ("docx", "xlsx", "pptx")


def marker_for(path: Path, kind: str) -> str:
    with zipfile.ZipFile(path) as archive:
        text = "".join(archive.read(name).decode("utf-8", "replace")
                       for name in archive.namelist() if name.endswith(".xml"))
    matches = set(re.findall(rf"fid{kind}[0-9a-f]{{6}}", text))
    if len(matches) != 1:
        raise SystemExit(f"{path}: expected exactly one typed marker, found {sorted(matches)}")
    return matches.pop()


def main() -> int:
    summary = {"source": "2026-11-27-ce12-fidelity-probe", "formats": {}}
    failed = False
    for kind in FORMATS:
        directory = SOURCE / kind
        original = (directory / f"{kind}-original.{kind}").read_bytes()
        saved_path = directory / f"{kind}-after-save.{kind}"
        saved = saved_path.read_bytes()
        result = fidelity_compare.compare(original, saved, marker=marker_for(saved_path, kind))
        (HERE / f"{kind}-comparison.json").write_text(
            json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        counts = result["counts"]
        summary["formats"][kind] = {"counts": counts, "regressions": result["regressions"]}
        print(f"{kind}: {counts} regressions={result['regressions']}")
        failed = failed or bool(result["regressions"])
    (HERE / "summary.json").write_text(
        json.dumps(summary, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"regressions": failed}, ensure_ascii=False))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
