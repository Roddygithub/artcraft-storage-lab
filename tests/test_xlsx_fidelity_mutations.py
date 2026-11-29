#!/usr/bin/env python3
"""XLSX fidelity comparator must reject same-count content/style mutations."""
from io import BytesIO
from pathlib import Path
import re
import sys
import zipfile
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lab/real-seafile"))
import fidelity_compare  # noqa: E402
import fidelity_corpus  # noqa: E402

S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
FIXTURE = fidelity_corpus.corpus()["fidelity-workbook.xlsx"]
assert fidelity_compare.xlsx_features(FIXTURE)["formulas"]["Data!C2"] == "Source!B2"


def mutate(part, change):
    source = zipfile.ZipFile(BytesIO(FIXTURE))
    output = BytesIO()
    with source, zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as target:
        for info in source.infolist():
            data = source.read(info.filename)
            if info.filename == part:
                root = ET.fromstring(data)
                change(root)
                data = ET.tostring(root, encoding="utf-8", xml_declaration=True)
            target.writestr(info, data)
    return output.getvalue()


def set_formula(cell, text):
    cell.find(f"{S}f").text = text


def assert_regression(body, feature):
    result = fidelity_compare.compare(FIXTURE, body)
    assert result["verdicts"][feature] in ("ALTERED", "LOST"), result["verdicts"]
    assert feature in result["regressions"], result["regressions"]
    return result


assert not fidelity_compare.compare(FIXTURE, FIXTURE)["regressions"]

formula_mutation = mutate("xl/worksheets/sheet1.xml", lambda root: set_formula(
    root.find(f".//{S}c[@r='B5']"), "SUM(B2:B3)"))
formula_result = assert_regression(formula_mutation, "formulas")
assert formula_result["before"]["formula_count"] == formula_result["after"]["formula_count"]

reference_mutation = mutate("xl/worksheets/sheet1.xml", lambda root: set_formula(
    root.find(f".//{S}c[@r='C2']"), "Source!B1"))
assert_regression(reference_mutation, "formulas")

value_mutation = mutate("xl/worksheets/sheet1.xml", lambda root: root.find(
    f".//{S}c[@r='B2']/{S}v").__setattr__("text", "11"))
assert_regression(value_mutation, "cell_values")
intentional = fidelity_compare.compare(FIXTURE, value_mutation, marker="11")
assert intentional["verdicts"]["cell_values"] == "PRESERVED"

def extra_value_mutation(root):
    root.find(f".//{S}c[@r='B2']/{S}v").text = "11"
    root.find(f".//{S}c[@r='B3']/{S}v").text = "99"

assert_regression(mutate("xl/worksheets/sheet1.xml", extra_value_mutation), "cell_values")

def date_format(root):
    root.find(f"{S}cellXfs/{S}xf[@numFmtId='14']").set("numFmtId", "0")

assert_regression(mutate("xl/styles.xml", date_format), "number_formats")


def fill(root):
    root.find(f".//{S}fill/{S}patternFill/{S}fgColor").set("rgb", "FFFF0000")

assert_regression(mutate("xl/styles.xml", fill), "fills")


def border(root):
    root.find(f"{S}borders/{S}border[2]/{S}left").set("style", "medium")

assert_regression(mutate("xl/styles.xml", border), "borders")


def ce12_marker(path):
    with zipfile.ZipFile(path) as archive:
        text = "".join(archive.read(name).decode("utf-8", "replace")
                       for name in archive.namelist() if name.endswith(".xml"))
    match = re.search(r"fidxlsx[0-9a-f]{6}", text)
    assert match, "the saved workbook must retain the typed marker"
    return match.group(0)


# The 2026-11-27 CE12 save writes the default font (theme 1, minor scheme,
# family 2) and the automatic border colour (indexed 64) explicitly on every
# styled cell. Those are not feature changes, and the new marker cell's own
# default style is part of the intentional edit.
ce12 = ROOT / "lab/real-seafile/results/2026-11-27-ce12-fidelity-probe/fidelity/xlsx"
if ce12.exists():
    saved = (ce12 / "xlsx-after-save.xlsx").read_bytes()
    ce12_result = fidelity_compare.compare(
        (ce12 / "xlsx-original.xlsx").read_bytes(), saved, marker=ce12_marker(ce12 / "xlsx-after-save.xlsx"))
    assert ce12_result["regressions"] == [], ce12_result["verdicts"]


def default_font_rewrite(root):
    for font in root.findall(f"{S}fonts/{S}font"):
        color = ET.SubElement(font, f"{S}color")
        color.set("theme", "1")
        family = ET.SubElement(font, f"{S}family")
        family.set("val", "2")
        scheme = ET.SubElement(font, f"{S}scheme")
        scheme.set("val", "minor")


def default_border_rewrite(root):
    for side in root.findall(f"{S}borders/{S}border/{S}left") + \
                root.findall(f"{S}borders/{S}border/{S}right") + \
                root.findall(f"{S}borders/{S}border/{S}top") + \
                root.findall(f"{S}borders/{S}border/{S}bottom"):
        color = ET.SubElement(side, f"{S}color")
        color.set("indexed", "64")


rewritten_font = mutate("xl/styles.xml", default_font_rewrite)
assert fidelity_compare.compare(FIXTURE, rewritten_font)["regressions"] == [], \
    fidelity_compare.compare(FIXTURE, rewritten_font)["verdicts"]
rewritten_border = mutate("xl/styles.xml", default_border_rewrite)
assert fidelity_compare.compare(FIXTURE, rewritten_border)["regressions"] == [], \
    fidelity_compare.compare(FIXTURE, rewritten_border)["verdicts"]
assert_regression(mutate("xl/styles.xml", lambda root: root.find(
    f"{S}fonts/{S}font/{S}sz").set("val", "12")), "fonts")
assert_regression(mutate("xl/styles.xml", lambda root: ET.SubElement(
    root.find(f"{S}fonts/{S}font"), f"{S}color").set("rgb", "FFFF0000")), "fonts")

print("PASS: intact workbook preserved; CE12 save and default-style rewrites accepted; "
      "8 XLSX mutations detected")
