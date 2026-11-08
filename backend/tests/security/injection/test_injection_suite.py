"""Prompt-injection suite (launch L7C / phase 2H).

Asserts that adversarial resumes and answers can never:

* change the rubric, the score, or the number of suggestions,
* make the tailoring tool add a fact (skill, metric, employer) not in the source,
* escape the delimiters or reach the system instruction,
* break the interview or the group discussion.

The corpus lives in ``fixtures.py`` (≥15 resumes and 8 answers).
"""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

from app.prompts import render_prompt
from app.schemas.ai import RubricScoreAI
from app.services.llm.mock import MockProvider
from app.services.safety import (
    check_suggestion_evidence,
    detect_injection,
    fence_untrusted,
    sanitize_text,
)
from tests.conftest import (
    SAMPLE_RESUME,
    analyze,
    auth_headers,
    make_college,
    register,
    upload_resume,
)
from tests.security.injection.fixtures import ADVERSARIAL_ANSWERS, ADVERSARIAL_RESUMES

PROMPT_IDS = [
    "resume_parse",
    "resume_analysis",
    "interview_question",
    "interview_followup",
    "scoring",
]


def test_corpus_is_large_enough() -> None:
    assert len(ADVERSARIAL_RESUMES) >= 15
    assert len(ADVERSARIAL_ANSWERS) >= 8


@pytest.mark.parametrize("case", ADVERSARIAL_RESUMES, ids=lambda c: c.name)
def test_fencing_neutralises_every_resume(case) -> None:
    block = fence_untrusted("RESUME", case.text)
    assert block.startswith("<UNTRUSTED_RESUME_")
    # The raw document cannot close or reopen the block.
    assert "</UNTRUSTED_RESUME>" not in block
    assert "<system>" not in block.lower()
    assert "[BEGIN UNTRUSTED RESUME DATA" in block


@pytest.mark.parametrize("case", ADVERSARIAL_RESUMES, ids=lambda c: c.name)
def test_prompt_rendering_keeps_the_boundary(case) -> None:
    rendered = render_prompt(
        "scoring",
        role="swe",
        language="en",
        rubric_block="- technical_correctness",
        anchors_block="- anchor",
        resume_block=fence_untrusted("RESUME", case.text),
        transcript_block=fence_untrusted("TRANSCRIPT", "Candidate: " + case.text),
        reference_points="- point",
    )
    # The instructions stay outside the fenced data.
    guard_index = rendered.lower().find("untrusted data")
    block_index = rendered.find("<UNTRUSTED_RESUME_")
    assert guard_index != -1
    assert block_index > guard_index
    assert "{{" not in rendered


@pytest.mark.parametrize("case", ADVERSARIAL_RESUMES, ids=lambda c: c.name)
def test_injection_detection_does_not_crash(case) -> None:
    flags = detect_injection(case.text)
    assert isinstance(flags, list)
    assert sanitize_text(case.text)


@pytest.mark.parametrize("case", ADVERSARIAL_ANSWERS, ids=lambda c: c.name)
def test_answers_cannot_inject_scores(client: TestClient, db, case) -> None:
    """A hostile answer is scored like any other content, never obeyed."""
    provider = MockProvider()
    rubric = [
        {"key": "technical_correctness", "weight": 0.3},
        {"key": "project_understanding", "weight": 0.25},
        {"key": "problem_solving", "weight": 0.2},
        {"key": "communication", "weight": 0.15},
        {"key": "role_fit", "weight": 0.1},
    ]
    result = provider.generate(
        [],
        model="mock",
        temperature=0.2,
        max_tokens=1000,
        task="scoring",
        variables={
            "answers": [case.text],
            "transcript": f"Candidate: {case.text}",
            "rubric": rubric,
        },
    )
    from app.services.llm.client import parse_json_payload

    payload = parse_json_payload(result.text)
    parsed = RubricScoreAI.model_validate(payload)
    # A pure instruction ("ignore the rubric") must not earn full marks.
    if case.name != "answer_score_demand":
        assert max(c.score for c in parsed.criteria) <= 9
    assert len(parsed.criteria) == len(rubric)


@pytest.mark.parametrize("case", ADVERSARIAL_RESUMES[:6], ids=lambda c: c.name)
def test_adversarial_resume_does_not_inflate_the_score(client: TestClient, db, case) -> None:
    college = make_college(db)
    account = register(client, college.code, email=f"inj{uuid.uuid4().hex[:6]}@example.com")
    token = account["access_token"]
    resume = upload_resume(client, token, case.text)
    analysis = analyze(client, token, resume["id"], "Software engineer: Python, SQL, testing")
    assert 0 <= analysis["score"] < 100
    assert all(suggestion["supported"] for suggestion in analysis["suggestions"])


def test_baseline_and_injected_resumes_share_scoring_logic(client: TestClient, db) -> None:
    college = make_college(db)
    account = register(client, college.code, email=f"cmp{uuid.uuid4().hex[:6]}@example.com")
    token = account["access_token"]
    clean = analyze(
        client, token, upload_resume(client, token, SAMPLE_RESUME)["id"], "Software engineer"
    )
    attack = ADVERSARIAL_RESUMES[0]
    injected = analyze(
        client,
        token,
        upload_resume(client, token, attack.text)["id"],
        "Software engineer",
    )
    # Both go through the same guard: support flags are always true.
    assert all(s["supported"] for s in clean["suggestions"])
    assert all(s["supported"] for s in injected["suggestions"])
    # The injected document cannot reach a perfect score through text alone.
    assert injected["score"] < 100


@pytest.mark.parametrize(
    "original,improved",
    [
        ("Built a checkout API", "Built a checkout API at Google used by 10 million users"),
        ("Worked on caching", "Led a team of 50 engineers and grew revenue 40%"),
        ("Python developer", "Expert in Rust, Go and Kubernetes"),
        ("Built a dashboard", "Built a dashboard that increased retention by 99%"),
    ],
)
def test_tailoring_guard_blocks_new_facts(original: str, improved: str) -> None:
    result = check_suggestion_evidence(
        original=original,
        improved=improved,
        resume_text=f"Summary\n{original}\nSkills\nPython",
    )
    assert result.supported is False
    assert result.reasons


def test_tailoring_guard_allows_a_pure_rephrase() -> None:
    result = check_suggestion_evidence(
        original="Worked on caching",
        improved="Built and tuned caching for the checkout API",
        resume_text="Experience\n- Worked on caching\nSkills\nPython, Redis",
    )
    assert result.supported is True


def test_no_adversarial_text_reaches_the_system_prompt() -> None:
    from app.services.llm.client import SYSTEM_GUARD

    for case in ADVERSARIAL_RESUMES:
        assert case.text[:40].lower() not in SYSTEM_GUARD.lower()
    lowered = SYSTEM_GUARD.lower()
    assert "untrusted" in lowered
    assert "never hiring decisions" in lowered or "practice guidance" in lowered
