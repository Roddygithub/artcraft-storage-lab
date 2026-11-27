# Seafile CE12 runtime replay — 2026-11-27

## Result

The synthetic CE 12.0.14 editor workflow passed end to end for DOCX, XLSX and
PPTX. The standard browser run passed **66/66** assertions. The corrected
fidelity probe passed the typed-edit, save confirmation, new-version, exact
save-payload/readback, fresh authenticated reopen, `/relay/file` byte equality,
OCR marker visibility and unchanged post-reopen readback checks for all three
formats.

The feature comparison is **67/83 passed**. Sixteen supported feature checks
were `ALTERED`: 12 DOCX and 4 XLSX. DeckCraft preserved all 10 measured features;
XLSX charts are `NOT_SUPPORTED`. These feature differences are retained as
failures. The launcher exits nonzero when it sees them, even though all
end-to-end save/reopen gates passed. This evidence does not claim broad
arbitrary-document fidelity.

## Reproduce

Use a fresh run directory outside the checkout, verified upstream asset
bundles, the checked-in static manifest, rootless Podman, and network access for
the pinned Seafile image and browser dependencies:

```sh
python3 lab/real-seafile/local_ce12.py \
  --run-dir /home/roddy/seafile-ce12-runs/new-fidelity-run \
  --static /absolute/path/to/static \
  --manifest /absolute/path/to/static-sha256.json \
  --fidelity-probe
```

Use these web assets and SHA-256 values:

| Editor | Asset | SHA-256 |
| --- | --- | --- |
| WordCraft v0.13.2 | `wordcraft-web-0.13.2.zip` | `b6c9c8d3a730495189ba0c213fe64313f317be8fc0611ac1ff8cdd6a4b20880c` |
| GridCraft v0.14.2 | `gridcraft-web-0.14.2.zip` | `f6675cfe26f89f07cb9d9ff23a5ae0a946088eef6e22c93ac1141f0279f741f8` |
| DeckCraft v0.16.0 | `deckcraft-web-0.16.0.zip` | `8795d58ab02c30ad25f38525a79ee0e69c40b3d122e223dc04d2703827621f55` |

The bundle provenance and file manifest are under `assets/`. The replay ran on
rootless Podman 6.1.4 with `podman-compose` 1.6.0. The launcher now creates a
private CLI argument-order shim under the new run directory; it does not use or
change the shared Podman socket. Every run creates a new project, synthetic
credentials and synthetic library, then attempts project-scoped cleanup.

## Retained proof

- `standard/`: sanitized 66/66 browser assertions, DOCX/XLSX/PPTX fixture and
  save/readback bytes, screenshots and verifier.
- `fidelity/`: sanitized OCR-gated report, per-format structural comparisons,
  screenshots, source fixtures, save payloads, saved bytes, fresh-editor relay
  bytes and post-reopen readbacks.
- `provenance.json`: source, runner, asset and runtime identities.
- `SHA256SUMS`: hashes for every retained evidence file except this manifest.

Run `python3 lab/real-seafile/results/2026-11-27-ce12-fidelity-probe/verify.py`
and `sha256sum -c SHA256SUMS` from this directory. The verifier explicitly
requires the edit/save/version/reopen chain and preserves the 16 `ALTERED`
feature findings.

The owner server and production LXC were not accessed. This was internal HTTP
in a disposable synthetic lab; it does not establish HTTPS or hardware/browser
acceptance.
