#!/usr/bin/env python3
"""Import interview questions from CSV.

Columns: prompt, role, topic, difficulty, ideal_answer, key_points, reference_key_points
``key_points`` and ``reference_key_points`` are semicolon-separated.

Every imported row starts as ``status=draft`` with ``source=csv:<filename>`` so it
appears in the content gate until a mentor reviews it.

Usage:
    python scripts/import_questions_csv.py --file questions.csv --college NOVA
    python scripts/import_questions_csv.py --file q.csv --global --dry-run
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, ValueError):  # pragma: no cover
    pass

REQUIRED = {"prompt", "role", "topic"}
VALID_ROLES = {"general", "swe", "data", "core", "product"}
VALID_TOPICS = {"project", "technical", "hr"}
VALID_DIFFICULTY = {"easy", "medium", "hard"}


def _split(value: str) -> list[str]:
    return [part.strip() for part in (value or "").split(";") if part.strip()]


def main() -> int:
    parser = argparse.ArgumentParser(description="Import questions from CSV")
    parser.add_argument("--file", type=Path, required=True)
    parser.add_argument("--college", help="College code; omit with --global")
    parser.add_argument("--global", dest="is_global", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    from app.db.session import SessionLocal
    from app.models.question import QuestionBank
    from app.models.user import College
    from app.services.embeddings import embed_text

    if not args.file.exists():
        print(f"File not found: {args.file}", file=sys.stderr)
        return 2

    rows = list(csv.DictReader(args.file.read_text(encoding="utf-8-sig").splitlines()))
    if not rows:
        print("No rows found", file=sys.stderr)
        return 2
    missing = REQUIRED - set(rows[0].keys())
    if missing:
        print(f"Missing required columns: {sorted(missing)}", file=sys.stderr)
        return 2

    errors: list[str] = []
    for index, row in enumerate(rows, start=2):
        if row["role"] not in VALID_ROLES:
            errors.append(f"row {index}: role must be one of {sorted(VALID_ROLES)}")
        if row["topic"] not in VALID_TOPICS:
            errors.append(f"row {index}: topic must be one of {sorted(VALID_TOPICS)}")
        difficulty = (row.get("difficulty") or "medium").strip()
        if difficulty not in VALID_DIFFICULTY:
            errors.append(f"row {index}: difficulty must be one of {sorted(VALID_DIFFICULTY)}")
        if len((row.get("prompt") or "").strip()) < 10:
            errors.append(f"row {index}: prompt is too short")
    if errors:
        print("Validation failed:", file=sys.stderr)
        for line in errors:
            print(f"  {line}", file=sys.stderr)
        return 1

    with SessionLocal() as db:
        college_id = None
        if not args.is_global:
            if not args.college:
                print("Pass --college CODE or --global", file=sys.stderr)
                return 2
            college = db.query(College).filter(College.code == args.college.upper()).first()
            if college is None:
                print(f"Unknown college code: {args.college}", file=sys.stderr)
                return 2
            college_id = college.id
        created = skipped = 0
        source = f"csv:{args.file.name}"
        for row in rows:
            prompt = row["prompt"].strip()
            exists = db.query(QuestionBank).filter(QuestionBank.prompt == prompt).one_or_none()
            if exists is not None:
                skipped += 1
                continue
            key_points = _split(row.get("key_points", ""))
            db.add(
                QuestionBank(
                    college_id=college_id,
                    role=row["role"].strip(),
                    topic=row["topic"].strip(),
                    difficulty=(row.get("difficulty") or "medium").strip(),
                    prompt=prompt,
                    ideal_answer=(row.get("ideal_answer") or "").strip(),
                    key_points=key_points,
                    reference_key_points=_split(row.get("reference_key_points", "")) or key_points,
                    status="draft",
                    source=source,
                    embedding=embed_text(prompt + " " + " ".join(key_points)),
                )
            )
            created += 1
        if args.dry_run:
            db.rollback()
            print(f"Dry run: would create {created}, skip {skipped}")
            return 0
        db.commit()
    print(
        f"Imported {created} question(s), skipped {skipped} existing. Mark them reviewed in Admin."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
