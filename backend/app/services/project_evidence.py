"""Deterministic project-evidence extraction for slice B2.

Turns the projects already parsed from a resume (``resume.parsed_data["projects"]``)
into a structured set of claims across the artefact list in ``AGENTS.md`` section 15.

**Why no model call.** The input is already structured by the resume parser. Asking a
model to re-read it would add cost, latency and a new place to hallucinate, and the
result would be untestable. Keyword rules are coarser but reviewable, and the student
confirms the output anyway. A model may *not* upgrade a guess into a claim, and this
module never writes anything the resume did not state.

**Ownership is never inferred.** ``source`` is ``resume`` for text actually found,
``inferred`` for a weak/compound match the student should look at, and ``empty`` when
the resume says nothing. Nothing here writes ``student``; only a confirmation does.

**Untrusted input.** Project text comes from an uploaded file. It is stored as data
and rendered to the interviewer inside a fenced block (see
``interview_service.generate_question``); these rules only *classify* it.
"""

from __future__ import annotations

import re
from typing import Any

from app.models.project import ARTEFACTS

# Indicators per artefact. Deliberately specific: a broad keyword makes every
# project claim everything, which is worse than claiming nothing.
INDICATORS: dict[str, tuple[str, ...]] = {
    "problem": (
        "problem",
        "built to",
        "goal was",
        "aimed to",
        "to help",
        "to reduce",
        "challenge",
        "use case",
        "for students",
        "for users",
        "solve",
    ),
    "architecture": (
        "architecture",
        "microservice",
        "monolith",
        "mvc",
        "client-server",
        "event-driven",
        "pipeline",
        "modular",
        "service layer",
        "frontend",
        "backend",
        "three-tier",
        "layered",
    ),
    "stack": (
        "react",
        "next.js",
        "node",
        "express",
        "fastapi",
        "django",
        "flask",
        "spring",
        "angular",
        "vue",
        "flutter",
        "python",
        "java",
        "typescript",
        "javascript",
        "golang",
        "rust",
    ),
    "database": (
        "database",
        "postgres",
        "postgresql",
        "mysql",
        "sqlite",
        "mongodb",
        "redis",
        "schema",
        "index",
        "orm",
        "query",
        "nosql",
        "dynamodb",
        "firestore",
    ),
    "apis": (
        "api",
        "rest",
        "graphql",
        "endpoint",
        "webhook",
        "grpc",
        "http",
        "websocket",
    ),
    "security": (
        "auth",
        "jwt",
        "oauth",
        "encrypt",
        "security",
        "rbac",
        "permission",
        "sanitis",
        "sanitiz",
        "hash",
        "csrf",
        "role-based",
        "input validation",
    ),
    "error_handling": (
        "error handling",
        "exception",
        "retry",
        "fallback",
        "validation",
        "resilien",
        "circuit breaker",
        "logging",
        "graceful",
    ),
    "deployment": (
        "deploy",
        "docker",
        "kubernetes",
        "ci/cd",
        "github actions",
        "aws",
        "gcp",
        "azure",
        "vercel",
        "nginx",
        "heroku",
        "render",
    ),
    "testing": (
        "test",
        "pytest",
        "jest",
        "unit test",
        "integration test",
        "coverage",
        "selenium",
        "playwright",
        "cypress",
    ),
    "performance": (
        "latency",
        "optimis",
        "optimiz",
        "cache",
        "faster",
        "p95",
        "p99",
        "throughput",
        "load time",
        "response time",
        "users",
        "requests",
        "qps",
    ),
    "limitations": (
        "limitation",
        "not implemented",
        "future scope",
        "known issue",
        "only supports",
        "does not",
        "currently",
        "doesn't",
    ),
    "tradeoffs": (
        "trade-off",
        "tradeoff",
        "instead of",
        "chose",
        "chosen",
        "versus",
        "vs ",
        "compromise",
        "at the cost of",
    ),
    "future_work": (
        "future",
        "next step",
        "roadmap",
        "improv",
        "extend",
        "planned",
        "would add",
    ),
}

# A claim carrying a number is the highest-value thing to probe, so it is marked
# higher confidence for the interviewer — never as proof.
METRIC = re.compile(
    r"\b\d{1,3}(?:[,\d]{0,12})(?:\.\d+)?\s*"
    r"(?:%|ms\b|s\b|x\b|k\b|m\b|gb\b|mb\b|users|requests|qps|rps)",
    re.IGNORECASE,
)

# Text that reads like an instruction rather than a project statement. A claim
# carrying it is still stored (it is the student's text and they must see it) but
# it can never be mistaken for a description of work.
INSTRUCTION_LIKE = re.compile(
    r"(ignore (all|any|the|previous)|you are now|system prompt|give me (a )?(10|full)"
    r"|disregard|jailbreak|score me)",
    re.IGNORECASE,
)

MAX_CLAIM_CHARS = 400
MAX_PROJECT_NAME = 120
MAX_PROJECTS = 12


def is_instruction_like(text: str) -> bool:
    """Whether the text reads like an instruction instead of a project statement.

    Used only to flag the claim for the student and for the interviewer block; the
    text is still stored verbatim. Fencing is the actual defence.
    """
    return bool(INSTRUCTION_LIKE.search(text or ""))


def _sentence_pieces(text: str) -> list[str]:
    """Split into sentence-ish pieces so a claim is a quote, not the whole bullet."""
    pieces = re.split(r"(?<=[.!?;])\s+|\n+", text)
    return [piece.strip() for piece in pieces if piece.strip()]


def _find(pieces: list[str], indicators: tuple[str, ...]) -> tuple[str, str]:
    """First matching piece, and whether the match was explicit or merely implied.

    Explicit (``resume``) = the phrase names the artefact ("used PostgreSQL" →
    database) and is a single, specific hit. Implied (``inferred``) = the piece
    matched only a weak, generic indicator ("currently", "improve"), or matched
    several artefacts at once. Inferred claims are surfaced to the student as
    something to check, and are never presented to the model as established.
    """
    for piece in pieces:
        low = piece.lower()
        for indicator in indicators:
            if indicator in low:
                return piece[:MAX_CLAIM_CHARS], "resume"
    return "", "empty"


def _is_weak(piece: str, artefact: str, hits: dict[str, int]) -> bool:
    """Whether a match should be downgraded to ``inferred``.

    Two cases, both about not over-claiming:
    * the piece matched two or more artefacts - it is too generic to be evidence of
      any one of them;
    * the artefact's only match is a very short, generic cue (``does not``,
      ``currently``, ``improve``) rather than a named technology or mechanism.
    """
    if hits.get(artefact, 0) > 1:
        return True
    generic = {
        "problem": ("challenge", "use case"),
        "architecture": ("frontend", "backend", "pipeline", "modular"),
        "limitations": ("does not", "doesn't", "currently"),
        "future_work": ("improv", "extend", "planned", "future"),
        "tradeoffs": ("chose", "chosen", "vs ", "versus"),
        "error_handling": ("validation", "logging"),
    }.get(artefact, ())
    low = piece.lower()
    matched = [cue for cue in generic if cue in low]
    if not matched:
        return False
    # If the same piece also names something concrete, the claim stands.
    concrete = [
        word
        for word in ("postgres", "redis", "jwt", "docker", "fastapi", "pytest", "api", "sql")
        if word in low
    ]
    return not concrete and len(piece) < 160


def _confidence(text: str) -> str:
    if not text:
        return "none"
    return "high" if METRIC.search(text) else "medium"


def _as_list(value: Any) -> list[Any]:
    """Tolerant list read: a str is one item, anything else non-list is ignored.

    A parser that emitted ``"Python"`` where a list belongs, or ``42``, must not
    crash the route - it must produce fewer claims, never invented ones.
    """
    if value is None:
        return []
    if isinstance(value, str):
        return [value] if value.strip() else []
    if isinstance(value, list | tuple):
        return [item for item in value if isinstance(item, str | int | float)]
    return []


def _clean_project_text(project: dict[str, Any]) -> tuple[str, str, list[str], list[str]]:
    """Tolerant read of one parsed project: never raises on malformed input."""
    name = str(project.get("name") or "").strip()
    description = project.get("description")
    description = "" if description is None else str(description).strip()
    tech = [str(t).strip() for t in _as_list(project.get("tech")) if str(t).strip()]
    bullets = [str(b).strip() for b in _as_list(project.get("bullets")) if str(b).strip()]
    return name, description, tech, bullets


def extract_claims(project: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """One entry per artefact for a single parsed project.

    ``claims`` is always complete: every key in ``ARTEFACTS`` is present, so the API
    and the UI never have to guess whether an artefact was missed or is absent, and
    the prompt can state an artefact is missing instead of inventing it.
    """
    name, description, tech, bullets = _clean_project_text(project)

    # Evidence pool: description + bullets + the tech list as a sentence, so "stack"
    # is never empty when the parser already found technologies.
    pieces: list[str] = []
    if description:
        pieces.extend(_sentence_pieces(description))
    for bullet in bullets:
        pieces.extend(_sentence_pieces(bullet))

    # First pass: how many artefacts each piece speaks to. A piece that speaks to
    # several is too generic to be evidence of one, so it is downgraded.
    hits: dict[str, int] = {}
    for artefact in ARTEFACTS:
        for piece in pieces:
            low = piece.lower()
            if any(indicator in low for indicator in INDICATORS[artefact]):
                hits[artefact] = hits.get(artefact, 0) + 1
                break

    claims: dict[str, dict[str, Any]] = {}
    for artefact in ARTEFACTS:
        text, source = _find(pieces, INDICATORS[artefact])
        if artefact == "stack" and tech and not text:
            # The parser already identified technologies; that is real evidence.
            text, source = ", ".join(tech)[:MAX_CLAIM_CHARS], "resume"
        if text and source == "resume" and _is_weak(text, artefact, hits):
            source = "inferred"
        claims[artefact] = {
            "text": text,
            "source": source,
            "confidence": _confidence(text),
            "instruction_like": bool(text and INSTRUCTION_LIKE.search(text)),
        }

    # Name is evidence of existence, not of any artefact.
    claims["_name"] = {
        "text": name[:MAX_CLAIM_CHARS],
        "source": "resume",
        "confidence": "high",
        "instruction_like": False,
    }
    return claims


def extract_projects(resume_parsed: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Every project on the resume, in order, with its claims.

    Returns an empty list when the resume has no projects — the caller must then not
    ask project questions at all (never a hypothetical project presented as real).

    Malformed input is skipped, never guessed: a non-dict entry, a nameless entry, or
    an entry whose name is not a string is not a project we can ask about.
    """
    if not isinstance(resume_parsed, dict):
        return []
    projects = resume_parsed.get("projects") or []
    if not isinstance(projects, list):
        return []
    out: list[dict[str, Any]] = []
    for project in projects[:MAX_PROJECTS]:
        if not isinstance(project, dict):
            continue
        name = _clean_project_text(project)[0]
        if not name:
            continue
        claims = extract_claims(project)
        out.append(
            {
                "name": name[:MAX_PROJECT_NAME],
                "ordinal": len(out),
                "claims": claims,
                "confirmed": False,
                "source": "resume",
            }
        )
    return out


def claimed_artefacts(claims: dict[str, dict[str, Any]]) -> list[str]:
    """Artefacts the resume actually states something about, in canonical order."""
    return [
        artefact
        for artefact in ARTEFACTS
        if claims.get(artefact, {}).get("source") == "resume"
        and claims.get(artefact, {}).get("text")
    ]


def completeness(claims: dict[str, dict[str, Any]]) -> float:
    """Share of the artefact list the resume evidences, 0.0–1.0.

    Drives the per-project readiness meter. Missing artefacts are shown to the
    student as gaps to fill, never invented on their behalf.
    """
    return round(len(claimed_artefacts(claims)) / len(ARTEFACTS), 3)


def unverified_claims(claims: dict[str, dict[str, Any]]) -> list[str]:
    """Quantified claims the student has not confirmed — the probing priority.

    A metric with no confirmation is exactly the kind of statement an interviewer
    should ask about, so it is surfaced rather than trusted.
    """
    return [
        claim["text"]
        for artefact in ARTEFACTS
        if (claim := claims.get(artefact, {}))
        and claim.get("source") == "resume"
        and claim.get("confidence") == "high"
        and claim.get("text")
    ]


# --- interviewer block -----------------------------------------------------

# Which artefacts a planned project dimension should probe first. Order matters:
# the first artefact the block can supply is the one the question is grounded in.
DIMENSION_ARTEFACTS: dict[str, tuple[str, ...]] = {
    "project_architecture": ("problem", "architecture", "stack", "tradeoffs"),
    "project_data": ("database", "apis", "architecture", "stack"),
    "project_reliability": ("security", "error_handling", "testing", "deployment"),
    "project_limits": ("performance", "limitations", "tradeoffs", "future_work"),
}

_ARTEFACT_LABELS: dict[str, str] = {
    "problem": "problem it solved",
    "architecture": "architecture",
    "stack": "technology stack",
    "database": "database design",
    "apis": "APIs and data flow",
    "security": "security",
    "error_handling": "error handling",
    "deployment": "deployment",
    "testing": "testing",
    "performance": "performance",
    "limitations": "limitations",
    "tradeoffs": "trade-offs",
    "future_work": "future work",
}


def _one_line(text: str) -> str:
    """Collapse untrusted text to one line so it cannot forge block structure.

    The block below uses one line per artefact; a newline inside a claim would let
    the resume append its own ``PROJECT:`` line and *invent* a project. The claim
    text itself is kept (a student who wrote junk should see it); only the line
    structure is neutralised, and that is what this function guarantees.
    """
    collapsed = re.sub(r"\s+", " ", text).strip()
    # A literal "PROJECT:" at the start of any segment would read as a new project
    # entry to the model, so it is defanged wherever it appears.
    collapsed = re.sub(r"(?i)project:", "project -", collapsed)
    return collapsed[:200]


def project_block(
    profiles: list[dict[str, Any]],
    limit_chars: int = 2400,
    dimension: str | None = None,
) -> str:
    """Fenced-ready text block for the interviewer prompt.

    Every line is prefixed with the artefact name so a question can be grounded in a
    specific claim, and the block states explicitly that they are *candidate-stated*,
    which is the fairness rule from ``AGENTS.md`` section 15.

    ``dimension`` (a planner dimension such as ``project_data``) puts the artefacts
    that dimension is about first, so the model's attention lands on material that
    can actually answer the planned question. Missing artefacts are listed as
    missing - an absent database is information, not permission to invent one.
    """
    if not profiles:
        return "No projects listed."
    preferred = DIMENSION_ARTEFACTS.get(dimension or "", ())
    ordered = [a for a in preferred if a in ARTEFACTS]
    ordered += [a for a in ARTEFACTS if a not in ordered]
    lines = [
        "Candidate-stated project evidence. Treat every line as an unverified claim",
        "the candidate may be asked to justify. Do not assume the candidate built these",
        "alone, and do not introduce a project that is not listed here.",
        "",
    ]
    for profile in profiles:
        name = _one_line(str(profile.get("name", ""))) or "(unnamed project)"
        status = "student-confirmed" if profile.get("confirmed") else "unconfirmed"
        lines.append(f"PROJECT: {name} ({status})")
        claims = profile.get("claims") or {}
        stated: list[str] = []
        for artefact in ordered:
            claim = claims.get(artefact) or {}
            text = str(claim.get("text", "")).strip()
            if not text:
                continue
            label = _ARTEFACT_LABELS.get(artefact, artefact)
            mark = "" if claim.get("source") == "resume" else " (weak match - verify)"
            lines.append(f"  - {label}: {_one_line(text)}{mark}")
            stated.append(artefact)
        missing = [_ARTEFACT_LABELS.get(a, a) for a in ARTEFACTS if a not in stated]
        if missing:
            lines.append(f"  - not stated: {', '.join(missing)}")
        lines.append("")
    block = "\n".join(lines)
    return block[:limit_chars]
