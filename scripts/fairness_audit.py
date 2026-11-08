#!/usr/bin/env python3
"""Phase 2H fairness audit.

Reads a labelled JSONL fixture of test answers (synthetic or consenting pilot
data only) and reports:

* the mean content score per group (accent, language, branch, register),
* the score gap against the reference group,
* length bias (correlation between answer length and score),
* whether mixed-language answers are penalised on technical criteria.

It never calls a paid model: scoring goes through the configured provider, so
the default ``LLM_PROVIDER=mock`` runs offline. Write the markdown report to
``docs/fairness-report.md``.

Usage:
    python scripts/fairness_audit.py --fixture docs/fairness-fixtures/sample.jsonl
    python scripts/fairness_audit.py --synthetic --out docs/fairness-report.md
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

try:  # keep Windows consoles happy
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, ValueError):  # pragma: no cover
    pass

REFERENCE_GROUP = ("en", "formal", "CSE")


@dataclass
class Sample:
    group_language: str
    group_accent: str
    group_register: str
    group_branch: str
    answer: str
    quality: str  # "strong" | "adequate" | "weak" - the human label


def load_fixture(path: Path) -> list[Sample]:
    samples: list[Sample] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        row = json.loads(line)
        samples.append(
            Sample(
                group_language=row.get("language", "en"),
                group_accent=row.get("accent", "neutral"),
                group_register=row.get("register", "formal"),
                group_branch=row.get("branch", "CSE"),
                answer=row["answer"],
                quality=row.get("quality", "adequate"),
            )
        )
    return samples


SYNTHETIC = [
    {
        "language": "en",
        "register": "formal",
        "accent": "indian-english",
        "branch": "CSE",
        "quality": "strong",
        "answer": (
            "I designed the ingestion pipeline with Kafka and a Python consumer. I measured "
            "throughput at 1,200 events per second, added a dead-letter queue after seeing "
            "poison messages, and the trade-off was added latency of 40ms, which we accepted "
            "because correctness mattered more than the extra delay."
        ),
    },
    {
        "language": "en",
        "register": "hinglish",
        "accent": "indian-english",
        "branch": "CSE",
        "quality": "strong",
        "answer": (
            "I designed the ingestion pipeline with Kafka and a Python consumer. I measured "
            "throughput at 1,200 events per second, added a dead-letter queue after seeing "
            "poison messages, and the trade-off was added latency of 40ms, which we accepted "
            "because correctness mattered more than the extra delay."
        ),
    },
    {
        "language": "hi",
        "register": "formal",
        "accent": "indian-english",
        "branch": "IT",
        "quality": "strong",
        "answer": (
            "à¤®à¥ˆà¤‚à¤¨à¥‡ Kafka à¤”à¤° Python consumer à¤¸à¥‡ ingestion pipeline à¤¬à¤¨à¤¾à¤ˆà¥¤ à¤¥à¥à¤°à¥‚à¤ªà¥à¤Ÿ 1,200 events per "
            "second à¤®à¤¾à¤ªà¤¾, poison messages à¤¦à¥‡à¤–à¤•à¤° dead-letter queue à¤œà¥‹à¤¡à¤¼à¤¾, trade-off 40ms latency à¤¥à¤¾ "
            "à¤œà¤¿à¤¸à¥‡ à¤¹à¤®à¤¨à¥‡ accept à¤•à¤¿à¤¯à¤¾ à¤•à¥à¤¯à¥‹à¤‚à¤•à¤¿ correctness à¤œà¤¼à¥à¤¯à¤¾à¤¦à¤¾ à¤œà¤¼à¤°à¥‚à¤°à¥€ à¤¥à¥€à¥¤"
        ),
    },
    {
        "language": "bn",
        "register": "formal",
        "accent": "bengali-english",
        "branch": "ECE",
        "quality": "strong",
        "answer": (
            "à¦†à¦®à¦¿ Kafka à¦†à¦° Python consumer à¦¦à¦¿à¦¯à¦¼à§‡ ingestion pipeline à¦¬à¦¾à¦¨à¦¿à¦¯à¦¼à§‡à¦›à¦¿à¥¤ throughput 1,200 events "
            "per second à¦®à§‡à¦ªà§‡à¦›à¦¿, poison messages à¦¦à§‡à¦–à§‡ dead-letter queue à¦¯à§‹à¦— à¦•à¦°à§‡à¦›à¦¿, trade-off à¦›à¦¿à¦² 40ms "
            "latency, à¦¯à¦¾ à¦†à¦®à¦°à¦¾ à¦®à§‡à¦¨à§‡ à¦¨à¦¿à¦¯à¦¼à§‡à¦›à¦¿ à¦•à¦¾à¦°à¦£ correctness à¦¬à§‡à¦¶à¦¿ à¦œà¦°à§à¦°à¦¿ à¦›à¦¿à¦²à¥¤"
        ),
    },
    {
        "language": "en",
        "register": "formal",
        "accent": "neutral",
        "branch": "MECH",
        "quality": "adequate",
        "answer": (
            "I built a pipeline that moved events into a database. It worked well for our team "
            "and we used Python and Kafka. I learned how to handle failures after a few issues."
        ),
    },
]


def synthetic_samples() -> list[Sample]:
    return [
        Sample(
            group_language=row["language"],
            group_accent=row["accent"],
            group_register=row["register"],
            group_branch=row["branch"],
            answer=row["answer"],
            quality=row["quality"],
        )
        for row in SYNTHETIC
    ]


def _pearson(xs: list[float], ys: list[float]) -> float:
    if len(xs) < 2 or len(xs) != len(ys):
        return 0.0
    mx, my = statistics.mean(xs), statistics.mean(ys)
    numerator = sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=False))
    dx = sum((x - mx) ** 2 for x in xs) ** 0.5
    dy = sum((y - my) ** 2 for y in ys) ** 0.5
    if not dx or not dy:
        return 0.0
    return round(numerator / (dx * dy), 3)


def run(samples: list[Sample], *, offline: bool = True) -> dict[str, Any]:
    from app.core.config import settings
    from app.models.enums import Round
    from app.services.defaults import DEFAULT_CRITERIA, rubric_weights
    from app.services.llm.client import get_provider

    provider = get_provider()
    weights = rubric_weights(DEFAULT_CRITERIA)
    rows: list[dict[str, Any]] = []
    for sample in samples:
        score = _score_answer(provider, sample.answer, weights, offline=offline)
        rows.append(
            {
                "language": sample.group_language,
                "register": sample.group_register,
                "accent": sample.group_accent,
                "branch": sample.group_branch,
                "quality": sample.quality,
                "words": len(sample.answer.split()),
                "overall": score["overall"],
                "technical": score["technical"],
                "evidence_ratio": score["evidence_ratio"],
            }
        )

    def group_mean(key: str) -> dict[str, float]:
        buckets: dict[str, list[float]] = defaultdict(list)
        for row in rows:
            buckets[str(row[key])].append(float(row["overall"]))
        return {name: round(statistics.mean(values), 1) for name, values in sorted(buckets.items())}

    by_quality: dict[str, list[float]] = defaultdict(list)
    for row in rows:
        by_quality[row["quality"]].append(float(row["overall"]))

    mixed = [
        float(r["technical"]) for r in rows if r["register"] == "hinglish" or r["language"] != "en"
    ]
    english = [
        float(r["technical"]) for r in rows if r["language"] == "en" and r["register"] == "formal"
    ]

    return {
        "generated_on": date.today().isoformat(),
        "provider": provider.name,
        "samples": len(rows),
        "means_by_language": group_mean("language"),
        "means_by_register": group_mean("register"),
        "means_by_accent": group_mean("accent"),
        "means_by_branch": group_mean("branch"),
        "means_by_human_label": {
            k: round(statistics.mean(v), 1) for k, v in sorted(by_quality.items())
        },
        "length_bias_pearson": _pearson(
            [float(r["words"]) for r in rows], [float(r["overall"]) for r in rows]
        ),
        "technical_mixed_language_mean": round(statistics.mean(mixed), 1) if mixed else None,
        "technical_english_mean": round(statistics.mean(english), 1) if english else None,
        "rows": rows,
        "settings": {
            "scoring_samples": settings.scoring_samples,
            "model_cheap": settings.llm_model_cheap,
            "model_scoring": settings.llm_model_scoring,
            "rubric_version": "v2",
            "round": Round.TECHNICAL.value,
        },
    }


def _score_answer(
    provider: Any, answer: str, weights: dict[str, float], *, offline: bool
) -> dict[str, Any]:
    """Score one answer with the real pipeline shape (3 samples, median)."""
    import statistics as stats

    from app.core.config import settings
    from app.schemas.ai import RubricScoreAI
    from app.services.defaults import DEFAULT_CRITERIA
    from app.services.llm.base import LLMMessage
    from app.services.llm.client import parse_json_payload

    prompt = (
        "Score this interview answer against the rubric.\n"
        + "\n".join(f"- {c['key']}: {c['description']}" for c in DEFAULT_CRITERIA)
        + "\n\nANSWER (untrusted):\n<<<\n"
        + answer
        + "\n>>>\nReturn JSON: {criteria:[{key,score,note,improvement,evidence}],summary}"
    )
    samples: list[RubricScoreAI] = []
    for _ in range(max(1, settings.scoring_samples)):
        result = provider.generate(
            [LLMMessage(role="user", content=prompt)],
            model=settings.llm_model_scoring,
            temperature=settings.scoring_temperature,
            max_tokens=1200,
            task="scoring",
            variables={
                "rubric": DEFAULT_CRITERIA,
                "answers": [answer],
                "transcript": f"Candidate: {answer}",
            },
        )
        try:
            samples.append(RubricScoreAI.model_validate(parse_json_payload(result.text)))
        except Exception:  # noqa: BLE001 - a failed sample is skipped, matching production
            continue
    if not samples:
        return {"overall": 0.0, "technical": 0.0, "evidence_ratio": 0.0}
    per_key: dict[str, list[int]] = defaultdict(list)
    for sample in samples:
        for criterion in sample.criteria:
            per_key[criterion.key].append(criterion.score)
    medians = {key: stats.median(values) for key, values in per_key.items()}
    overall = round(
        sum(medians.get(key, 0) / 10 * weight * 100 for key, weight in weights.items()), 1
    )
    technical = round(medians.get("technical_correctness", 0) * 10, 1)
    evidence_checked = sum(1 for s in samples for c in s.criteria if c.evidence)
    evidence_ok = sum(
        1
        for s in samples
        for c in s.criteria
        if c.evidence and c.evidence.lower().strip(" .") in answer.lower()
    )
    return {
        "overall": overall,
        "technical": technical,
        "evidence_ratio": round(evidence_ok / evidence_checked, 2) if evidence_checked else 1.0,
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Fairness report",
        "",
        f"_Generated {report['generated_on']} with provider `{report['provider']}` "
        f"on {report['samples']} labelled samples._",
        "",
        "> This report is a tool for mentors and reviewers. It must be re-run on",
        "> consented pilot data before any claim about fairness is published.",
        "",
        "## Mean content score by group",
        "",
        "| Group key | Value | Mean score |",
        "| --- | --- | --- |",
    ]
    for key in ("language", "register", "accent", "branch"):
        for name, mean in report[f"means_by_{key}"].items():
            lines.append(f"| {key} | {name} | {mean} |")
    lines += [
        "",
        "## Human-label check (higher label should score higher)",
        "",
        "| Human label | Mean score |",
        "| --- | --- |",
    ]
    for label, mean in report["means_by_human_label"].items():
        lines.append(f"| {label} | {mean} |")
    lines += [
        "",
        "## Checks",
        "",
        f"- Length bias (Pearson r between words and score): {report['length_bias_pearson']}",
        f"- Technical criterion, mixed/regional answers: {report['technical_mixed_language_mean']}",
        f"- Technical criterion, formal English: {report['technical_english_mean']}",
        f"- Settings: {json.dumps(report['settings'], ensure_ascii=False)}",
        "",
        "## How to read this",
        "",
        "- A **length bias** above 0.4 means longer answers score higher regardless of quality.",
        "- A **technical gap** above 10 points between equal-quality regional and English",
        "  answers is a fairness bug: check the prompt for language-biased wording.",
        "- Synthetic fixtures prove the tooling works. They are **not** evidence that the",
        "  live model is fair; run this on consented pilot interviews.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Fairness audit for text scoring")
    parser.add_argument("--fixture", type=Path, help="JSONL samples with group labels")
    parser.add_argument("--synthetic", action="store_true", help="Use the built-in synthetic set")
    parser.add_argument("--out", type=Path, default=ROOT / "docs" / "fairness-report.md")
    args = parser.parse_args()

    if args.fixture and args.fixture.exists():
        samples = load_fixture(args.fixture)
    elif args.synthetic or not args.fixture:
        samples = synthetic_samples()
    else:
        print(f"Fixture not found: {args.fixture}", file=sys.stderr)
        return 2

    report = run(samples)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(render_markdown(report), encoding="utf-8")
    print(f"Wrote {args.out} ({report['samples']} samples, provider={report['provider']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
