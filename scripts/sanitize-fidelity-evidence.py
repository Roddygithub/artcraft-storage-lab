#!/usr/bin/env python3
"""Sanitize a fidelity_probe.py report while retaining structured SHA-256 proof."""
import argparse
import json
import re
import sys

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+")
UUID = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b")
HEX_ID = re.compile(r"\b[0-9a-f]{32,64}\b")
QUERY = re.compile(r"\?[^?<\s'\"<>)]*")
MARKER = re.compile(r"(marker=)[A-Za-z0-9_-]+")


def sanitize(value, key=None):
    if isinstance(value, dict):
        hashes = bool(key and "sha256" in key)
        return {name: sanitize(item, "sha256" if hashes else name)
                for name, item in value.items()}
    if isinstance(value, list):
        return [sanitize(item) for item in value]
    if not isinstance(value, str):
        return value
    if key == "marker":
        return "<synthetic-marker>"
    text = QUERY.sub("?<query>", value)
    text = EMAIL.sub("<synthetic-account>", text)
    text = UUID.sub("<id>", text)
    text = MARKER.sub(r"\1<synthetic-marker>", text)
    if not (key and ("sha256" in key or key == "source_commit")):
        text = HEX_ID.sub("<id>", text)
    return text


def leaks(value, path=""):
    found = []
    if isinstance(value, dict):
        hashes = bool(path and path.endswith("sha256"))
        for key, item in value.items():
            child = f"{path}.{key}" if path else key
            if hashes:
                child = f"{path}.sha256"
            if isinstance(item, str) and ("sha256" in key or key == "source_commit"):
                continue
            found.extend(leaks(item, child))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            found.extend(leaks(item, f"{path}[{index}]"))
    elif isinstance(value, str):
        if path.endswith("sha256") or path.endswith("source_commit"):
            return found
        for pattern in (EMAIL, UUID, HEX_ID):
            if pattern.search(value):
                found.append(path)
                break
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input")
    parser.add_argument("output")
    args = parser.parse_args()
    report = sanitize(json.load(open(args.input, encoding="utf-8")))
    found = leaks(report)
    if found:
        print(f"refusing to write: possible identifier remains at {found[:5]}", file=sys.stderr)
        return 1
    with open(args.output, "w", encoding="utf-8") as output:
        json.dump(report, output, indent=1, ensure_ascii=False)
        output.write("\n")
    print(f"sanitized: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
