#!/usr/bin/env python3
"""Phase 2H / L6 calibration report.

Compares AI scores with **blind human scores** from ``human_scores`` and reports:

* weighted Cohen's kappa per criterion (AI vs mentor consensus),
* Spearman rank correlation of the overall scores,
* per-criterion bias (mean human minus mean AI),
* mentor-to-mentor agreement (the practical ceiling),
* bootstrap 95% confidence intervals.

Anonymised only: no names, emails or transcripts are printed or written.

Usage:
    python scripts/calibration_report.py --out docs/calibration-report.md
    python scripts/calibration_report.py --export docs/calibration-export.json
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, ValueError):  # pragma: no cover
    pass

TARGET_KAPPA = 0.6
BOOTSTRAP_ITERATIONS = 1000


@dataclass
class Pair:
    interview_id: str
    criterion: str
    ai_score: int
    human_score: int
    mentor_id: str | None


def weighted_kappa(ai: list[int], human: list[int], weights: str = "quadratic") -> float:
    """Cohen's kappa with quadratic weights on a 0-10 ordinal scale."""
    if len(ai) != len(human) or not ai:
        return 0.0
    categories = list(range(11))

    def w(i: int, j: int) -> float:
        distance = abs(i - j) / 10
        return 1 - (distance**2 if weights == "quadratic" else distance)

    n = len(ai)
    observed = sum(w(a, h) for a, h in zip(ai, human)) / n
    ai_counts = {c: ai.count(c) / n for c in categories}
    human_counts = {c: human.count(c) / n for c in categories}
    expected = sum(
        w(i, j) * ai_counts[i] * human_counts[j] for i in categories for j in categories
    )
    if expected >= 1:
        return 1.0
    return round((observed - expected) / (1 - expected), 4)


def spearman(xs: list[float], ys: list[float]) -> float:
    if len(xs) < 3:
        return 0.0

    def ranks(values: list[float]) -> list[float]:
        order = sorted(range(len(values)), key=lambda i: values[i])
        rank = [0.0] * len(values)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
                j += 1
            average = (i + j) / 2 + 1
            for k in range(i, j + 1):
                rank[order[k]] = average
            i = j + 1
        return rank

    rx, ry = ranks(xs), ranks(ys)
    mx, my = statistics.mean(rx), statistics.mean(ry)
    numerator = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    dx = sum((a - mx) ** 2 for a in rx) ** 0.5
    dy = sum((b - my) ** 2 for b in ry) ** 0.5
    return round(numerator / (dx * dy), 4) if dx and dy else 0.0


def bootstrap_ci(
    ai: list[int], human: list[int], *, iterations: int = BOOTSTRAP_ITERATIONS, seed: int = 7
) -> tuple[float, float]:
    rng = random.Random(seed)
    if len(ai) < 5:
        return (0.0, 0.0)
    values = []
    for _ in range(iterations):
        idx = [rng.randrange(len(ai)) for _ in range(len(ai))]
        values.append(weighted_kappa([ai[i] for i in idx], [human[i] for i in idx]))
    values.sort()
    return (round(values[int(0.025 * len(values))], 3), round(values[int(0.975 * len(values))], 3))


def load_pairs_from_db() -> list[Pair]:
    from app.db.session import SessionLocal
    from app.models.human import HumanScore
    from app.models.interview import InterviewScore

    pairs: list[Pair] = []
    try:
        with SessionLocal() as db:
            ai_rows = (
                db.query(InterviewScore)
                .filter(InterviewScore.scoring_status == "scored")
                .all()
            )
            if db.query(InterviewScore).count() == 0:
                return pairs
    except Exception as exc:  # noqa: BLE001 - empty or missing database is a valid state
        print(f"Could not read the database ({type(exc).__name__}); reporting zero pairs.")
        return pairs
    with SessionLocal() as db:
        ai_rows = (
            db.query(InterviewScore)
            .filter(InterviewScore.scoring_status == "scored")
            .all()
        )
        ai_by_interview = {row.interview_id: row for row in ai_rows}
        humans = (
            db.query(HumanScore)
            .filter(HumanScore.source.in_(["mentor", "faculty", "live_session"]))
            .all()
        )
        for human in humans:
            ai = ai_by_interview.get(human.interview_id) if human.interview_id else None
            if ai is None:
                continue
            ai_by_key = {str(item.get("key")): int(item.get("score", 0)) for item in ai.medians or []}
            for criterion in human.criteria or []:
                key = str(criterion.get("key"))
                if key in ai_by_key:
                    pairs.append(
                        Pair(
                            interview_id=str(human.interview_id),
                            criterion=key,
                            ai_score=ai_by_key[key],
                            human_score=int(criterion.get("score", 0)),
                            mentor_id=str(human.rater_id) if human.rater_id else None,
                        )
                    )
    return pairs


def load_pairs_from_file(path: Path) -> list[Pair]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    return [
        Pair(
            interview_id=row["interview_id"],
            criterion=row["criterion"],
            ai_score=int(row["ai_score"]),
            human_score=int(row["human_score"]),
            mentor_id=row.get("mentor_id"),
        )
        for row in rows
    ]


def analyse(pairs: list[Pair]) -> dict[str, Any]:
    by_criterion: dict[str, list[Pair]] = defaultdict(list)
    for pair in pairs:
        by_criterion[pair.criterion].append(pair)
    report: dict[str, Any] = {"criteria": {}, "interviews": len({p.interview_id for p in pairs})}
    for criterion, rows in sorted(by_criterion.items()):
        ai = [r.ai_score for r in rows]
        human = [r.human_score for r in rows]
        report["criteria"][criterion] = {
            "n": len(rows),
            "ai_mean": round(statistics.mean(ai), 2),
            "human_mean": round(statistics.mean(human), 2),
            "bias": round(statistics.mean(human) - statistics.mean(ai), 2),
            "weighted_kappa": weighted_kappa(ai, human),
            "kappa_ci": bootstrap_ci(ai, human),
            "rank_correlation": spearman(ai, human),
        }
    # Mentor-to-mentor: per interview, compare two human scores when present.
    per_interview: dict[str, list[float]] = defaultdict(list)
    for pair in pairs:
        per_interview[(pair.interview_id, pair.criterion)].append(pair.human_score)
    deltas = [
        abs(values[0] - values[1])
        for key, values in per_interview.items()
        if len(values) >= 2
    ]
    report["mentor_to_mentor"] = {
        "pairs": len(deltas),
        "mean_absolute_delta": round(statistics.mean(deltas), 2) if deltas else None,
        "agreement": round(max(0.0, 1 - statistics.mean(deltas) / 10), 3) if deltas else None,
    }
    kappas = [c["weighted_kappa"] for c in report["criteria"].values()]
    report["overall_kappa_mean"] = round(statistics.mean(kappas), 3) if kappas else 0.0
    report["passes_threshold"] = bool(kappas) and min(kappas) >= TARGET_KAPPA
    report["target_kappa"] = TARGET_KAPPA
    return report


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Calibration report",
        "",
        f"_Generated {datetime.now(UTC).date().isoformat()}._ Anonymised: interview ids only.",
        "",
        f"Target weighted kappa per criterion: **{report['target_kappa']}**",
        "",
        "| Criterion | n | AI mean | Human mean | Bias (H-A) | Weighted kappa | 95% CI | Rank corr |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for criterion, row in report["criteria"].items():
        ci = row["kappa_ci"]
        lines.append(
            f"| {criterion} | {row['n']} | {row['ai_mean']} | {row['human_mean']} | "
            f"{row['bias']:+.2f} | {row['weighted_kappa']} | [{ci[0]}, {ci[1]}] | "
            f"{row['rank_correlation']} |"
        )
    m2m = report["mentor_to_mentor"]
    lines += [
        "",
        "## Mentor-to-mentor agreement (the ceiling)",
        "",
        f"- Double-scored pairs: {m2m['pairs']}",
        f"- Mean absolute difference: {m2m['mean_absolute_delta']}",
        f"- Agreement: {m2m['agreement']}",
        "",
        "## Gate",
        "",
        f"- Mean kappa across criteria: **{report['overall_kappa_mean']}**",
        f"- Passes threshold on every criterion: **{report['passes_threshold']}**",
        "",
        "Set `CALIBRATION_PASSED=true` (and restart) only when this table meets the target",
        "on a frozen, held-out set, and only after a second mentor has reviewed a sample.",
        "",
    ]
    if not report["passes_threshold"]:
        lines += [
            "### What to do when kappa is low",
            "",
            "1. Revise rubric wording and anchors with mentors.",
            "2. Re-test on the held-out set, never on the tuning set.",
            "3. If one criterion is consistently biased, check the prompt for that criterion.",
            "",
        ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="AI vs blind human calibration")
    parser.add_argument("--input", type=Path, help="Anonymised JSON export of pairs")
    parser.add_argument("--export", type=Path, help="Write the anonymised pairs as JSON and exit")
    parser.add_argument("--out", type=Path, default=ROOT / "docs" / "calibration-report.md")
    args = parser.parse_args()

    pairs = load_pairs_from_file(args.input) if args.input else load_pairs_from_db()
    if not pairs and args.export:
        print("No pairs available yet. Run interviews with mentor reviews first.")
    if args.export:
        payload = [
            {
                "interview_id": p.interview_id,
                "criterion": p.criterion,
                "ai_score": p.ai_score,
                "human_score": p.human_score,
                "mentor_id": p.mentor_id,
            }
            for p in pairs
        ]
        args.export.parent.mkdir(parents=True, exist_ok=True)
        args.export.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(f"Wrote {args.export} ({len(payload)} rows)")
        return 0
    report = analyse(pairs)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(render_markdown(report), encoding="utf-8")
    print(
        f"Wrote {args.out}: {report['interviews']} interviews, "
        f"mean kappa {report['overall_kappa_mean']}, passes={report['passes_threshold']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
