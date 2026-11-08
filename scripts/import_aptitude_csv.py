#!/usr/bin/env python3
"""Import aptitude questions from CSV.

Columns: stem, option_a..option_d, answer (A|B|C|D), section, topic, difficulty, explanation

Usage:
    python scripts/import_aptitude_csv.py --file aptitude.csv --college NOVA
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

LETTERS = {"A": 0, "B": 1, "C": 2, "D": 3}
VALID_SECTIONS = {"quantitative", "logical", "verbal", "data-interpretation"}


def main() -> int:
    parser = argparse.ArgumentParser(description="Import aptitude questions")
    parser.add_argument("--file", type=Path, required=True)
    parser.add_argument("--college", required=True, help="College code")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    from app.db.session import SessionLocal
    from app.models.assessment import AptitudeQuestion
    from app.models.user import College

    if not args.file.exists():
        print(f"File not found: {args.file}", file=sys.stderr)
        return 2

    rows = list(csv.DictReader(args.file.read_text(encoding="utf-8-sig").splitlines()))
    errors: list[str] = []
    for index, row in enumerate(rows, start=2):
        if (row.get("section") or "").strip() not in VALID_SECTIONS:
            errors.append(f"row {index}: section must be one of {sorted(VALID_SECTIONS)}")
        if (row.get("answer") or "").strip().upper() not in LETTERS:
            errors.append(f"row {index}: answer must be A, B, C or D")
        options = [row.get(f"option_{letter.lower()}") for letter in LETTERS]
        if any(not (option or "").strip() for option in options):
            errors.append(f"row {index}: all four options are required")
        if len((row.get("stem") or "").strip()) < 10:
            errors.append(f"row {index}: stem is too short")
    if errors:
        print("Validation failed:", file=sys.stderr)
        for line in errors:
            print(f"  {line}", file=sys.stderr)
        return 1

    with SessionLocal() as db:
        college = db.query(College).filter(College.code == args.college.upper()).first()
        if college is None:
            print(f"Unknown college code: {args.college}", file=sys.stderr)
            return 2
        created = skipped = 0
        for row in rows:
            stem = row["stem"].strip()
            exists = (
                db.query(AptitudeQuestion)
                .filter(
                    AptitudeQuestion.college_id == college.id,
                    AptitudeQuestion.stem == stem,
                )
                .one_or_none()
            )
            if exists is not None:
                skipped += 1
                continue
            db.add(
                AptitudeQuestion(
                    college_id=college.id,
                    section=row["section"].strip(),
                    topic=(row.get("topic") or "general").strip(),
                    difficulty=(row.get("difficulty") or "medium").strip(),
                    stem=stem,
                    options=[row[f"option_{letter.lower()}"].strip() for letter in LETTERS],
                    answer_index=LETTERS[row["answer"].strip().upper()],
                    explanation=(row.get("explanation") or "").strip(),
                )
            )
            created += 1
        if args.dry_run:
            db.rollback()
            print(f"Dry run: would create {created}, skip {skipped}")
            return 0
        db.commit()
    print(f"Imported {created} aptitude question(s), skipped {skipped}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
