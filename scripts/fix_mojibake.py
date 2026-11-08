#!/usr/bin/env python3
"""Repair UTF-8 text that was read as cp1252 and re-written (mojibake).

Windows PowerShell 5.1 reads files as the ANSI code page unless told otherwise,
so a script that rewrites a UTF-8 file in PowerShell turns every curly quote and
bullet into ``“``-style sequences. This tool reverses that specific damage.

Usage:
    python scripts/fix_mojibake.py --check
    python scripts/fix_mojibake.py --write
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUFFIXES = {".py", ".md", ".json", ".ts", ".tsx", ".css"}
SKIP_DIRS = {"node_modules", ".venv", ".next", "__pycache__", ".git", "storage", "playwright-report"}

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, ValueError):  # pragma: no cover
    pass

# The usual suspects produced by UTF-8 -> cp1252 -> UTF-8.
REPLACEMENTS = {
    "\u00e2\u20ac\u0153": "\u201c",  # left double quote
    "\u00e2\u20ac\u009d": "\u201d",  # right double quote
    "\u00e2\u20ac\u2122": "\u2019",  # right single quote
    "\u00e2\u20ac\u02dc": "\u2018",  # left single quote
    "\u00e2\u20ac\u201d": "\u2014",  # em dash
    "\u00e2\u20ac\u201c": "\u2013",  # en dash
    "\u00e2\u20ac\u00a6": "\u2026",  # ellipsis
    "\u00e2\u20ac\u00a2": "\u2022",  # bullet
    "\u00c2\u00b7": "\u00b7",  # middle dot
    "\u00c3\u00a9": "\u00e9",  # e-acute
    "\u00c3\u00a0": "\u00e0",
    "\u00c3\u00b1": "\u00f1",
}


def repair(text: str) -> str:
    for broken, fixed in REPLACEMENTS.items():
        text = text.replace(broken, fixed)
    return text


def iter_files():
    for path in ROOT.rglob("*"):
        if not path.is_file() or path.suffix not in SUFFIXES:
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        yield path


def main() -> int:
    parser = argparse.ArgumentParser(description="Repair mojibake in text files")
    parser.add_argument("--write", action="store_true", help="Rewrite damaged files")
    parser.add_argument("--check", action="store_true", help="Exit 1 when damage is found")
    args = parser.parse_args()

    damaged: list[Path] = []
    for path in iter_files():
        text = path.read_text(encoding="utf-8", errors="replace")
        fixed = repair(text)
        if fixed != text:
            damaged.append(path)
            if args.write:
                path.write_text(fixed, encoding="utf-8", newline="\n")
    for path in damaged:
        print(path.relative_to(ROOT))
    print(f"{len(damaged)} file(s) {'repaired' if args.write else 'with mojibake'}")
    if args.check and damaged:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
