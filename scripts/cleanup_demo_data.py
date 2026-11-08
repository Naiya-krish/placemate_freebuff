#!/usr/bin/env python3
"""Remove seeded demo accounts (and everything they own) before production.

The API refuses to start in production while ``*@placemate.dev`` accounts exist,
because every demo account shares one known password. This script removes them.

Usage:
    python scripts/cleanup_demo_data.py --dry-run
    python scripts/cleanup_demo_data.py --yes
    python scripts/cleanup_demo_data.py --yes --keep-colleges   # keep colleges/rubrics
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, ValueError):  # pragma: no cover
    pass

DEMO_DOMAIN = "@placemate.dev"


def main() -> int:
    parser = argparse.ArgumentParser(description="Delete seeded demo data")
    parser.add_argument("--yes", action="store_true", help="Required to delete anything")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--keep-colleges",
        action="store_true",
        help="Keep colleges, rubrics and the question bank; delete only demo users",
    )
    args = parser.parse_args()

    from app.db.session import SessionLocal
    from app.models.interview import Interview
    from app.models.resume import Resume
    from app.models.user import College, User
    from app.services.privacy import delete_user_data
    from sqlalchemy import func

    with SessionLocal() as db:
        demo_users = db.query(User).filter(func.lower(User.email).like(f"%{DEMO_DOMAIN}")).all()
        if not demo_users:
            print("No demo accounts found. Nothing to do.")
            return 0

        print(f"Found {len(demo_users)} demo account(s):")
        for user in demo_users:
            resumes = db.query(Resume).filter(Resume.user_id == user.id).count()
            interviews = db.query(Interview).filter(Interview.user_id == user.id).count()
            print(
                f"  {user.email:28s} role={user.role:8s} resumes={resumes} interviews={interviews}"
            )

        if args.dry_run or not args.yes:
            print("\nDry run. Re-run with --yes to delete these accounts and their data.")
            return 0

        deleted = 0
        for user in demo_users:
            delete_user_data(db, user)
            deleted += 1
        print(f"Deleted {deleted} demo account(s) and all owned artefacts.")

        if not args.keep_colleges:
            removed = 0
            for college in db.query(College).all():
                remaining = (
                    db.query(func.count(User.id)).filter(User.college_id == college.id).scalar()
                    or 0
                )
                if remaining == 0:
                    db.delete(college)
                    removed += 1
            db.commit()
            print(f"Removed {removed} empty demo college(s) (rubrics and questions cascade).")
        print("Production startup guard will now pass.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
