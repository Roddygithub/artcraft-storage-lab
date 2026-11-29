# Fidelity comparator correction — 2026-11-29

## Why this exists

The 2026-11-27 CE12 replay recorded **67/83** and 16 `ALTERED` feature checks.
Those verdicts came from two comparator defects, not from feature loss:

1. **DOCX paragraph insertion.** WordCraft materialised the typed marker as a
   new first paragraph (`Style=Title`) instead of appending it to an existing
   one. The comparator required equal paragraph counts, so it fell back to
   positional comparison and reported every following paragraph as altered
   (paragraphs, count, page break, lists, bold, italic, colour, styles,
   accents, CJK). Removing the inserted paragraph reproduces the original
   paragraph list exactly; the editor added no other change.
2. **XLSX explicit defaults and the new cell.** GridCraft rewrote default font
   attributes (`color theme=1`, `scheme=minor`, `family=2`) and the automatic
   border colour (`indexed=64`) on styled cells, and gave the new marker cell
   its own default style. These do not change the rendered workbook, and the
   marker cell is part of the intentional edit.

The 2026-11-27 directory is **not rewritten**. Its runtime evidence and its
recorded 67/83 verdict remain as produced. This directory adds an offline
re-comparison of the same retained bytes with the corrected comparator.

## Result

| Format | Verdicts | Regressions |
| --- | --- | --- |
| DOCX | 18 `PRESERVED` | none |
| XLSX | 12 `PRESERVED`, 1 `NOT_SUPPORTED` (charts, never claimed by GridCraft) | none |
| PPTX | 10 `PRESERVED` | none |

The 42 non-fidelity checks in the retained `fidelity.json` already passed, so
the same run now yields **83/83 accepted checks** (82 `PRESERVED`, 1 declared
`NOT_SUPPORTED`) instead of 67/83, and the strict probe would exit 0. This is
bounded synthetic-fixture coverage, not broad arbitrary-document fidelity.

## What changed in the comparator

- `_paragraphs_match` accepts exactly one inserted paragraph only when removing
  it reproduces the original paragraph list, it carries the single typed marker,
  and it adds no page break. Paragraph count, page-break indices, style indices,
  list indices, run positions and used styles are shifted accordingly.
- The original side is never shifted; only the saved side is aligned.
- XLSX style comparisons exclude the marker cell and normalise only the default
  font/border attributes above. Any non-default value (size, font name, rgb
  colour, border style, another theme) still fails.
- Regression tests cover the retained CE12 save, a synthetic inserted
  paragraph, an inserted paragraph with a page break (rejected), an unrelated
  colour change alongside an insertion (rejected), default-style rewrites
  (accepted) and real font/border changes (rejected).

## CI at this change

Commit `057d96c` (comparator, tests, evidence and documentation):

| Workflow | Outcome | Run |
| --- | --- | --- |
| Offline validation | success | https://github.com/Roddygithub/artcraft-storage-lab/actions/runs/46212827418 |
| Evidence Validation | success | https://github.com/Roddygithub/artcraft-storage-lab/actions/runs/46212827503 |

## Reproduce

```sh
python3 lab/real-seafile/results/2026-11-29-fidelity-comparator-correction/recompare.py
cd lab/real-seafile/results/2026-11-29-fidelity-comparator-correction
sha256sum -c SHA256SUMS
```

`recompare.py` reads only the committed 2026-11-27 packages, writes
`*-comparison.json` and `summary.json` here, and exits nonzero on any
regression. It does not run Seafile, a browser or an editor.

## Limits

- No new runtime replay. Production, HTTPS/hardware acceptance, broad document
  fidelity and the project GPT gate remain open.
- This correction is not an independent review.
- The earlier `fidelity.json`, screenshots and `verify.py` in the 2026-11-27
  directory still describe the run as recorded (67/83, 16 `ALTERED`).
