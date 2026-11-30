"""Deterministic mock LLM used by tests, CI and demo mode. Zero cost, no network."""

from __future__ import annotations

import json
import re
import time
from typing import Any

from app.core.config import settings
from app.services.llm.base import LLMMessage, LLMResult
from app.services.probing import PROBE_ANGLES
from app.services.probing import is_repetition as probing_repeat

SKILLS = [
    "Python",
    "Java",
    "JavaScript",
    "TypeScript",
    "C++",
    "Go",
    "Rust",
    "SQL",
    "PostgreSQL",
    "MySQL",
    "MongoDB",
    "Redis",
    "Docker",
    "Kubernetes",
    "AWS",
    "GCP",
    "Azure",
    "React",
    "Next.js",
    "Node.js",
    "FastAPI",
    "Django",
    "Flask",
    "Spring Boot",
    "TensorFlow",
    "PyTorch",
    "Pandas",
    "NumPy",
    "scikit-learn",
    "Git",
    "Linux",
    "GraphQL",
    "Kafka",
    "Spark",
    "Tableau",
    "Power BI",
    "Figma",
]
ROLE_KEYWORDS = {
    "swe": ["data structures", "algorithms", "api", "testing", "system design", "git"],
    "data": ["python", "sql", "statistics", "pandas", "machine learning", "visualization"],
    "product": ["analytics", "user research", "roadmap", "metrics", "stakeholder"],
    "core": ["electronics", "embedded", "verilog", "microprocessor", "circuits"],
}
WEAK_VERBS = {
    "worked on": "Built",
    "worked with": "Collaborated with",
    "helped with": "Contributed to",
    "helped in": "Contributed to",
    "responsible for": "Owned",
    "assisted with": "Supported",
    "involved in": "Drove",
}


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def _lines(text: str) -> list[str]:
    return [ln.strip() for ln in text.splitlines() if ln.strip()]


def _extract_name(text: str) -> str:
    for line in _lines(text)[:5]:
        if "@" in line or re.search(r"\d{4,}", line):
            continue
        cleaned = re.sub(r"[^A-Za-z .'-]", "", line).strip()
        if 2 <= len(cleaned) <= 60 and len(cleaned.split()) <= 5:
            return cleaned
    return "Candidate"


def _extract_sections(text: str) -> dict[str, list[str]]:
    headings = {
        "summary": ["summary", "objective", "profile"],
        "skills": ["skills", "technical skills", "technologies"],
        "projects": ["projects", "academic projects", "personal projects"],
        "experience": ["experience", "work experience", "internships", "employment"],
        "education": ["education", "academics"],
        "certifications": ["certifications", "certificates", "licenses"],
        "achievements": ["achievements", "awards", "honors", "accomplishments"],
    }
    sections: dict[str, list[str]] = {k: [] for k in headings}
    current = "summary"
    for line in _lines(text):
        probe = re.sub(r"[^a-z& ]", "", line.lower()).strip(" :")
        matched = next((key for key, names in headings.items() if probe in names), None)
        if matched:
            current = matched
            continue
        sections[current].append(line)
    return sections


def _bullets(lines: list[str]) -> list[str]:
    out = []
    for line in lines:
        out.append(re.sub(r"^[\-•*·]\s*", "", line).strip())
    return [b for b in out if b]


def _mock_resume_parse(variables: dict[str, Any]) -> dict[str, Any]:
    text = str(variables.get("resume_text", ""))
    low = text.lower()
    email_match = re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text)
    phone_match = re.search(r"(?:\+91[\s-]?)?[6-9]\d{9}", text)
    links = re.findall(r"https?://\S+", text)
    sections = _extract_sections(text)
    skills = [s for s in SKILLS if re.search(rf"(?<![\w.]){re.escape(s.lower())}(?![\w.])", low)]

    projects: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for line in sections["projects"]:
        if line.startswith(("-", "•", "*")):
            if current:
                current["bullets"].append(re.sub(r"^[\-•*]\s*", "", line))
            continue
        if len(line) > 110:
            if current:
                current["description"] = (current["description"] + " " + line).strip()[:1500]
            continue
        current = {"name": line[:180], "description": "", "tech": [], "bullets": []}
        projects.append(current)
    for project in projects:
        haystack = f"{project['name']} {project['description']}".lower()
        project["tech"] = [s for s in skills if s.lower() in haystack]

    experience: list[dict[str, Any]] = []
    current_exp: dict[str, Any] | None = None
    for line in sections["experience"]:
        if line.startswith(("-", "•", "*")):
            if current_exp:
                current_exp["bullets"].append(re.sub(r"^[\-•*]\s*", "", line))
            continue
        if len(line) > 100:
            continue
        parts = [p.strip() for p in re.split(r"[|,—]| at ", line) if p.strip()]
        current_exp = {
            "company": parts[-1][:180] if len(parts) > 1 else line[:180],
            "title": parts[0][:180] if parts else "",
            "start": "",
            "end": "",
            "location": "",
            "bullets": [],
        }
        experience.append(current_exp)

    education = []
    for line in sections["education"][:4]:
        if len(line) < 4:
            continue
        education.append(
            {
                "institution": line[:180],
                "degree": "Bachelor of Technology" if "b.tech" in line.lower() else "",
                "field": "Computer Science" if "computer" in line.lower() else "",
                "start": "",
                "end": "",
                "score": "",
            }
        )

    summary_lines = sections["summary"][:3]
    return {
        "full_name": _extract_name(text),
        "email": email_match.group(0) if email_match else "",
        "phone": phone_match.group(0) if phone_match else "",
        "links": links[:5],
        "summary": " ".join(summary_lines)[:900],
        "skills": skills[:40],
        "experience": experience[:8],
        "projects": projects[:8],
        "education": education,
        "certifications": _bullets(sections["certifications"])[:8],
        "achievements": _bullets(sections["achievements"])[:8],
    }


def _metrics(text: str) -> int:
    return len(re.findall(r"\b\d+(?:\.\d+)?%|\b\d{2,}\b", text))


def _word_ratio(source: str, target: str) -> float:
    src = {w for w in re.findall(r"[a-z]{3,}", source.lower())}
    tgt = {w for w in re.findall(r"[a-z]{3,}", target.lower())}
    return len(src & tgt) / max(1, len(src))


def _mock_analysis(variables: dict[str, Any]) -> dict[str, Any]:
    text = str(variables.get("resume_text", ""))
    jd = str(variables.get("job_description", ""))
    role = str(variables.get("target_role", "Software Engineer"))
    low = text.lower()
    bullets = [ln for ln in _lines(text) if ln.startswith(("-", "•", "*"))]
    metric_count = _metrics(text)
    skills = [s for s in SKILLS if s.lower() in low]
    has_links = bool(re.search(r"https?://", text))
    section_hits = sum(
        1 for name in ("summary", "skills", "projects", "experience", "education") if name in low
    )
    jd_overlap = _word_ratio(jd, text) if jd.strip() else _word_ratio(role, " ".join(skills))

    clarity = 64 + min(14, len(bullets)) + (6 if section_hits >= 3 else 0)
    impact = 42 + min(38, metric_count * 9) + (6 if "led" in low or "owned" in low else 0)
    relevance = 46 + int(jd_overlap * 42) + (6 if skills else 0)
    structure = 52 + section_hits * 7
    keywords = 42 + min(42, len(skills) * 5) + (5 if has_links else 0)
    subscores = {
        "clarity": max(20, min(92, clarity)),
        "impact": max(20, min(94, impact)),
        "relevance": max(20, min(94, relevance)),
        "structure": max(20, min(94, structure)),
        "keywords": max(20, min(94, keywords)),
    }
    overall = round(
        subscores["clarity"] * 0.18
        + subscores["impact"] * 0.28
        + subscores["relevance"] * 0.26
        + subscores["structure"] * 0.14
        + subscores["keywords"] * 0.14
    )

    suggestions = []
    for bullet in bullets:
        plain = re.sub(r"^[\-•*]\s*", "", bullet).strip()
        if len(plain) < 18 or _metrics(plain):
            continue
        improved = plain
        lowered = plain.lower()
        for weak, strong in WEAK_VERBS.items():
            if lowered.startswith(weak):
                improved = strong + plain[len(weak) :]
                break
        else:
            improved = "Delivered " + plain[0].lower() + plain[1:] if plain else plain
            if improved == plain:
                improved = plain + " — with scope and outcome stated."
        if improved == plain:
            continue
        suggestions.append(
            {
                "target_section": "experience",
                "category": "impact",
                "original": plain,
                "improved": improved,
                "rationale": "Stronger opening verb improves impact and clarity without changing facts.",
            }
        )
        if len(suggestions) >= 3:
            break

    if not suggestions and text:
        first = _sentences(text)[0][:300] if _sentences(text) else text[:200]
        suggestions.append(
            {
                "target_section": "summary",
                "category": "clarity",
                "original": first,
                "improved": first.replace("I am", "Motivated engineer with", 1)
                if "I am" in first
                else first,
                "rationale": "Lead with your strongest verifiable achievement to improve clarity.",
            }
        )
        suggestions = [s for s in suggestions if s["original"] != s["improved"]] or suggestions

    missing = []
    jd_terms = [
        t
        for t in re.findall(r"[A-Za-z][A-Za-z+#.]{2,}", jd)
        if len(t) > 3 and t.lower() in {k.lower() for k in ROLE_KEYWORDS.get("swe", [])}
    ]
    for term in dict.fromkeys(jd_terms):
        if term.lower() not in low:
            missing.append(
                {
                    "item": term,
                    "reason": f"'{term}' appears in the job description but is not evidenced in the resume.",
                }
            )
        if len(missing) >= 4:
            break
    if not missing:
        for label, reason in (
            ("Quantified outcomes", "Add real, documented metrics to at least two bullets."),
            (
                "Tests or quality evidence",
                "Show how you validated your work (tests, reviews, monitoring).",
            ),
        ):
            if label.split()[0].lower() not in low:
                missing.append({"item": label, "reason": reason})
    if not missing:
        missing.append(
            {
                "item": "Deployment evidence",
                "reason": "The resume does not show where a project ran or who used it; add that if it is true.",
            }
        )

    summary = (
        f"Solid foundations for {role}. The resume is readable but "
        f"{'lacks quantified outcomes' if metric_count < 2 else 'can foreground outcomes more strongly'}; "
        "tighten two or three bullets around what you built and the measurable result."
    )
    payload: dict[str, Any] = {
        "overall_score": overall,
        "subscores": subscores,
        "suggestions": suggestions[:4],
        "missing_evidence": missing[:5],
        "summary": summary,
    }
    if settings.mock_llm_hallucinate:
        payload["suggestions"].append(
            {
                "target_section": "experience",
                "category": "impact",
                "original": bullets[0].lstrip("-•* ").strip()
                if bullets
                else (text[:80] or "Intern"),
                "improved": "Led 50 engineers at Google and increased revenue by 40%.",
                "rationale": "Invented claim used to test the evidence guard.",
            }
        )
    return payload


PROJECT_QUESTIONS = [
    "Walk me through {project}: what problem did it solve, and what was your specific contribution?",
    "In {project}, what was the hardest technical decision you made, and why?",
    "If you had to scale {project} to 10x users, what would break first and how would you fix it?",
]
PROJECT_FALLBACK = [
    "Tell me about the project you are most proud of and the part you personally owned.",
    "Pick a project that failed or changed direction — what did you learn?",
]
TECHNICAL_QUESTIONS = [
    "Explain the difference between a process and a thread, with a real example from your work.",
    "How would you design a rate limiter for a public API? Walk me through the data structures.",
    "What happens between typing a URL and seeing the page? Where would you look first if it were slow?",
    "How do you decide between SQL and NoSQL for a new service? Give a concrete trade-off.",
    "Explain database indexing to a junior engineer, including when an index hurts performance.",
]
HR_QUESTIONS = [
    "Tell me about a time you disagreed with a teammate. How did you resolve it?",
    "Describe a deadline you nearly missed. What did you change in how you worked?",
    "Why this role, and what do you want to be known for in your first year?",
    "Tell me about feedback that changed how you work.",
]

# Deterministic per-dimension questions for the planned interview (slice B1).
# Each one assesses exactly the dimension it is filed under.
DIMENSION_QUESTIONS: dict[str, str] = {
    "project_architecture": (
        "In {project}, how was it structured end to end, and which architectural choice "
        "would you change today?"
    ),
    "project_data": (
        "In {project}, walk me through the data model and the main data flow between your "
        "frontend, API and database."
    ),
    "project_reliability": (
        "In {project}, how did you handle authentication, error cases and deployment breaks?"
    ),
    "project_limits": (
        "In {project}, what did not scale or was not finished, and what would the next version do?"
    ),
    "conceptual": "Explain {dimension_goal} using a concrete example from your own code.",
    "tradeoffs": (
        "Pick a technology you used and justify it against the alternative you rejected."
    ),
    "database_design": (
        "Design the schema for a feature you built: keys, indexes and the query you had to "
        "optimise."
    ),
    "api_design": (
        "How would you design an API endpoint for creating and retrying an order, and why?"
    ),
    "security": (
        "Where could an attacker abuse an endpoint like yours, and what did you put in place?"
    ),
    "debugging": (
        "Describe an incident in your project: the symptom, how you isolated the cause, and the fix."
    ),
    "performance": (
        "A request moved from 200ms to 2s in production. How do you find the cause, in order?"
    ),
    "scalability": (
        "Your service gets 10x traffic next month. What breaks first and what do you change?"
    ),
    "system_design": (
        "Design a campus placement platform that is read-heavy and multi-tenant, and justify "
        "your storage and caching choices."
    ),
    "practical_implementation": (
        "Walk me through one function you wrote: its inputs, failure paths and the test that "
        "covers them."
    ),
    "hr_behavioural": (
        "Tell me about a time you had to persuade someone without authority. What did you do?"
    ),
}

# Fallbacks used when the mock has already asked a dimension's main question
# (the mock has one question per dimension and a mock interview must never
# repeat a question).
DIMENSION_FALLBACKS: dict[str, list[str]] = {
    "project_architecture": ["Which part of {project} would you rebuild first, and why?"],
    "hr_behavioural": [
        "Describe a time you received hard feedback and what you changed.",
        "Tell me about a deadline you nearly missed and how you recovered.",
    ],
}


def _mock_round_pool(round_name: str, projects: list[str], candidates: list[Any]) -> list[str]:
    """Unseen-question pool for a round (the mock's own topic fallbacks)."""
    pool = [str(c) for c in candidates if str(c).strip()]
    if round_name == "project":
        pool += [
            q.format(project=projects[0] if projects else "your project") for q in PROJECT_QUESTIONS
        ]
        pool += PROJECT_FALLBACK
    elif round_name == "technical":
        pool += TECHNICAL_QUESTIONS
    else:
        pool += HR_QUESTIONS
    return pool


def _mock_question(variables: dict[str, Any]) -> dict[str, Any]:
    round_name = str(variables.get("round", "project"))
    asked = {str(q).lower() for q in variables.get("asked", [])}
    asked_in_round = [str(q) for q in variables.get("asked_in_round", []) or []]
    projects = variables.get("project_names", []) or []
    candidates = variables.get("candidates", []) or []
    dimension = str(variables.get("dimension", "") or "")
    if dimension not in DIMENSION_QUESTIONS:
        # Legacy path (no plan): unchanged question selection.
        pool = _mock_round_pool(round_name, projects, candidates)
        question = next(
            (q for q in pool if q.lower() not in asked),
            pool[0] if pool else "Tell me about yourself.",
        )
        return {
            "question": question,
            "intent": "assess ownership and depth",
            "difficulty": "medium",
            "source_question": "",
        }

    # Capped to the plan's slot count: one question per dimension unless the plan
    # gives that dimension a fallback (the HR section asks two behavioural ones).
    # A mock question must never repeat, so every candidate is filtered against
    # everything asked so far (this round and earlier rounds).
    template = DIMENSION_QUESTIONS[dimension]
    dimension_goal = str(variables.get("dimension_goal", "")).rstrip(".")

    def render(source: str) -> str:
        return source.format(
            project=projects[0] if projects else "your project",
            dimension_goal=dimension_goal or "a core concept",
        )

    history = {q.strip().lower() for q in asked_in_round}
    history |= {str(q).strip().lower() for q in variables.get("asked_all", []) or []}

    def unseen(candidates_: list[str]) -> str | None:
        return next((q for q in candidates_ if q.strip().lower() not in history), None)

    pool = [render(template)]
    pool += [render(fallback) for fallback in DIMENSION_FALLBACKS.get(dimension, [])]
    chosen: str | None = unseen(pool)
    if chosen is None:
        chosen = unseen(_mock_round_pool(round_name, projects, candidates))
    if chosen is None:
        # Every deterministic candidate was used: vary the dimension question so
        # the interview never repeats itself verbatim.
        suffix = len(history) + 1
        chosen = f"{render(template).rstrip(' ?')} (take {suffix}, from a different angle?)"
    return {
        "question": chosen,
        "intent": f"assess {dimension}",
        "difficulty": str(variables.get("depth", "medium")),
        "source_question": "",
    }


def _mock_followup(variables: dict[str, Any]) -> dict[str, Any]:
    answer = str(variables.get("last_answer", "")).strip()
    # De-duplicate against every question asked so far, not only this round: a
    # probe template reused across sections would otherwise repeat verbatim.
    # Prompts truncate long questions, so compare on a stable prefix.
    asked_sources = list(variables.get("asked_in_round", []) or []) + list(
        variables.get("asked_all", []) or []
    )
    asked_prefixes = {str(q).strip().lower()[:60] for q in asked_sources if str(q).strip()}

    def seen(candidate: str) -> bool:
        return candidate.strip().lower()[:60] in asked_prefixes

    topic = "that"
    for keyword in ("cache", "database", "api", "model", "test", "deploy", "queue", "index"):
        if keyword in answer.lower():
            topic = keyword
            break
    if not answer:
        options = ["No answer came through — give me one concrete example from your resume."]
    elif topic != "that":
        options = [
            f"You mentioned {topic}. What trade-off did you personally make there, and what would you change now?",
            f"On {topic}: what broke in production, and how did you detect it?",
            f"If {topic} were 10x bigger tomorrow, what would you change first?",
        ]
        if all(seen(q) for q in options):
            # The template family was used: probe a different facet instead.
            options = [
                f"What did you personally own in the part that used {topic}?",
                f"How would you explain {topic} to someone reviewing your code?",
            ]
    else:
        snippet = " ".join(answer.split()[:9])
        options = [
            f"You said “{snippet}…”. What was your specific contribution, and how did you measure the result?",
            "What evidence do you have that it worked: a metric, a test, or an incident log?",
            "What would you do differently if you rebuilt that part now?",
            "Who else was affected by that decision, and how did you agree on it?",
        ]
    # A mock interview must never repeat a question; pick the first unseen variant.
    # If every variant was already used, vary by position - a constant fallback string
    # repeated itself from the fifth follow-up onwards (defect found by browser QA).
    question = next((q for q in options if not seen(q)), None)
    if question is None:
        from app.services.probing import angle_for

        used = len(asked_prefixes)
        question = f"On {topic}, point {used + 1}: {angle_for(used)}"
    return {
        "question": question[:400],
        "intent": "probe ownership and evidence",
        "difficulty": "medium",
    }


def _evidence_quote(answer: str, topic_keys: set[str]) -> str:
    """Pick a real span of the answer so the verbatim-evidence check passes.

    The mock is deterministic and never invents quotes: it returns sentences
    that actually occur in the candidate's answer, preferring ones that mention
    a metric or a trade-off.
    """
    sentences = _sentences(answer) or [answer]
    preferred = [
        s
        for s in sentences
        if re.search(r"\d", s) or re.search(r"(?i)\b(trade-?off|because|chose|test)\b", s)
    ]
    pick = (preferred or sentences)[0]
    return pick[:240]


def _mock_score(variables: dict[str, Any]) -> dict[str, Any]:
    answers = [str(a) for a in variables.get("answers", [])]
    transcript = str(variables.get("transcript", ""))
    words = [len(a.split()) for a in answers]
    avg_words = sum(words) / max(1, len(words))
    has_metrics = bool(re.search(r"\b\d+(?:\.\d+)?%", transcript))
    has_tradeoff = bool(
        re.search(r"(?i)\b(trade-?off|because|instead|however|chose)\b", transcript)
    )
    has_testing = bool(re.search(r"(?i)\b(test|monitor|debug|log|review)\b", transcript))
    has_team = bool(re.search(r"(?i)\b(team|stakeholder|mentor|collaborat)\b", transcript))
    criteria = variables.get("rubric", []) or []
    last_answer = answers[-1] if answers else (transcript or "No answer was recorded.")

    def base() -> int:
        if not answers:
            return 2
        score = 4
        score += 1 if avg_words >= 35 else 0
        score += 1 if avg_words >= 70 else 0
        score += 1 if has_metrics else 0
        score += 1 if has_tradeoff else 0
        return min(8, score)

    payload_criteria = []
    for criterion in criteria:
        key = (
            str(criterion.get("key", "clarity")) if isinstance(criterion, dict) else str(criterion)
        )
        score = base()
        if key == "clarity" and avg_words >= 30:
            score += 1
        if key == "technical_depth" and (has_metrics or has_tradeoff):
            score += 1
        if key == "problem_solving" and has_testing:
            score += 1
        if key == "communication" and has_team:
            score += 1
        if key == "role_fit" and has_metrics:
            score += 1
        score = max(2, min(9, score))
        note = f"Answers averaged {round(avg_words)} words; " + (
            "concrete metrics and trade-offs were present."
            if has_metrics and has_tradeoff
            else "more concrete evidence was needed."
        )
        improvement = {
            "clarity": "Use a 3-part structure: context, your action, measurable result.",
            "technical_depth": "Name the exact technology, constraint and trade-off you chose.",
            "technical_correctness": "State the exact mechanism and complexity, then the failure mode.",
            "project_understanding": "Explain the data model, the constraint and the measured outcome.",
            "problem_solving": "Explain how you validated the fix, not only what you built.",
            "communication": "Close each answer with the outcome and what you learned.",
            "role_fit": "Tie each example back to the responsibilities in the job description.",
        }.get(key, "Add one concrete, verifiable detail to each answer.")
        payload_criteria.append(
            {
                "key": key,
                "score": score,
                "note": note,
                "improvement": improvement,
                "evidence": _evidence_quote(last_answer, {key}),
            }
        )
    if not payload_criteria:
        payload_criteria = [
            {
                "key": "clarity",
                "score": base(),
                "note": "Evidence reviewed.",
                "improvement": "Use structure.",
            }
        ]
    return {
        "criteria": payload_criteria,
        "strengths": [
            "Stayed engaged through all three rounds." if answers else "Completed the session.",
            "Grounded answers in resume projects."
            if has_metrics
            else "Answers referenced real projects.",
        ],
        "improvements": [
            "Quantify outcomes with the real numbers you measured.",
            "State your individual contribution when describing team work.",
        ],
        "summary": (
            "A promising practice run with clear ownership signals. "
            "The next step is replacing general statements with specific, verifiable outcomes."
        ),
    }


def _mock_feedback(variables: dict[str, Any]) -> dict[str, Any]:
    _scores = str(variables.get("scores_block", ""))
    transcript = str(variables.get("transcript", ""))
    sentences = _sentences(transcript)
    quote = sentences[0][:160] if sentences else "the transcript was short"
    return {
        "summary": (
            "The transcript shows a workable structure with room for sharper evidence. "
            "This is practice guidance, not a hiring decision."
        ),
        "strengths": [f"Engaged with the questions ({quote}).", "Stayed on the round topic."],
        "improvements": [
            "Quantify outcomes with the numbers you actually measured.",
            "Name the trade-off behind each design choice.",
        ],
        "next_actions": [
            "Rewrite two project bullets with a real metric.",
            "Practise one 90-second answer with context, action and result.",
            "Prepare one failure story and what you changed.",
        ],
    }


def _mock_explain(variables: dict[str, Any]) -> dict[str, Any]:
    answer = str(variables.get("answer", ""))
    keywords = re.findall(r"[A-Za-z]{5,}", answer)[:2] or ["your approach"]
    return {
        "questions": [
            f"Why did you choose this approach for {keywords[0]}?",
            "What changes if the input size doubles?",
        ]
    }


def _mock_bridge(variables: dict[str, Any]) -> dict[str, Any]:
    resume_text = str(variables.get("resume_text", ""))
    lines = [ln for ln in _lines(resume_text) if ln.startswith(("-", "•", "*"))]
    sections = []
    for raw in lines[:6]:
        original = re.sub(r"^[\-•*]\s*", "", raw).strip()
        if len(original) < 12:
            continue
        sections.append(
            {
                "section": "experience",
                "original": original,
                "rewritten": original,
                "transferable_skill": "structured problem solving",
            }
        )
    return {
        "headline": "Core-engineering graduate moving into software, with real project evidence.",
        "sections": sections,
        "gaps": [
            {
                "item": "Measured outcome",
                "reason": "Add a real number (test accuracy, time saved) only if you measured it.",
            }
        ],
    }


def _mock_gd_turn(variables: dict[str, Any]) -> dict[str, Any]:
    stance = str(variables.get("stance", "neutral"))
    topic = str(variables.get("topic", "the topic"))
    return {
        "message": (
            f"Building on that: I think {topic} needs a clearer metric before we compare options. "
            f"My stance is {stance} because the trade-off is measurable."
        ),
        "responds_to": "student",
        "stance": stance,
    }


def _mock_gd_moderator(variables: dict[str, Any]) -> dict[str, Any]:
    return {
        "message": "Let's hear from someone who has not spoken yet — what is your view?",
        "invite": "participant_a",
    }


# --- B3: adaptive probing ----------------------------------------------------

# Technologies the mock can notice in an answer. Used only to place the answer's
# words into the assessment; the real provider decides for itself.
_MOCK_TECHS = (
    "fastapi",
    "django",
    "flask",
    "react",
    "next.js",
    "postgresql",
    "postgres",
    "mysql",
    "mongodb",
    "redis",
    "docker",
    "kubernetes",
    "aws",
    "gcp",
    "azure",
    "kafka",
    "rabbitmq",
    "graphql",
    "tensorflow",
    "pytorch",
    "spark",
    "hadoop",
    "jenkins",
)


def _mock_assessment(variables: dict[str, Any]) -> dict[str, Any]:
    """Deterministic answer classification (B3).

    Mirrors the reading a careful human interviewer would make of the answer text: a
    number with no measurement is a metric gap, a mechanism is a claim worth a depth
    probe, filler is shallow. It never sees or produces a score.
    """
    answer = str(variables.get("last_answer", "") or "").strip()
    earlier = str(variables.get("earlier_turns", "") or "").lower()
    lower = answer.lower()
    words = lower.split()

    classifications: list[str] = []
    numbers = [n for n in re.findall(r"\b\d+(?:\.\d+)?\s?%", answer)]
    numbers += [n for n in re.findall(r"\b\d[\d,]*\s?(?:ms|s|users|req/s|rps|rows)", answer)]
    measured = bool(
        re.search(
            r"(?i)\b(measured|benchmark|profil|monitor|metric|dashboard|observed|before|after)\b",
            answer,
        )
    )
    mechanism = bool(
        re.search(
            r"(?i)\b(because|so that|so i|which means|instead|trade-?off|for example|index|"
            r"schema|cache|queue|retry|lock|test|failure|error|latency|throughput|memory|cpu|"
            r"cost|join|designed|modelled)\b",
            answer,
        )
    )
    named_tech = next((tech for tech in _MOCK_TECHS if tech in lower), "")
    stated = str(variables.get("project_block", "") or "").lower()
    mentioned_earlier = bool(named_tech) and named_tech in earlier

    if len(words) < 18 and not numbers:
        classifications.append("shallow")
        trigger = "shallow"
        claim = ""
    elif numbers and not measured:
        classifications.append("quantified_claim")
        classifications.append("claim_present")
        trigger = "metric_credibility"
        claim = next(
            (sent for sent in re.split(r"(?<=[.!?])\s+", answer) if numbers[0] in sent), answer
        )
    elif not mechanism and len(words) >= 18:
        classifications.append("shallow")
        trigger = "shallow"
        claim = ""
    elif named_tech and not mentioned_earlier and named_tech not in stated:
        classifications.append("unsupported_technology")
        classifications.append("claim_present")
        trigger = "unverified_technology"
        claim = named_tech
    else:
        classifications.append("claim_present")
        trigger = "technical_depth"
        claim = " ".join(answer.split()[:16])

    claim_status = "supported" if mechanism else "unsupported"
    reason = {
        "metric_credibility": "A number was claimed without saying how it was measured.",
        "technical_depth": "A technical claim was made without the mechanism behind it.",
        "unverified_technology": "A technology appeared that the student never stated.",
        "shallow": "The answer stayed at keywords and generalities.",
    }.get(trigger, "")
    return {
        "classifications": classifications,
        "claim": claim[:200],
        "claim_status": claim_status,
        "technology": named_tech if trigger == "unverified_technology" else "",
        "trigger": trigger,
        "evidence_ref": "",
        "reason": reason,
        "hypothetical": bool(variables.get("hypothetical", False)),
    }


def _mock_probe(variables: dict[str, Any]) -> dict[str, Any]:
    """Deterministic probe for a decided trigger (B3)."""
    from app.services.probing import short_quote

    trigger = str(variables.get("trigger", "technical_depth") or "technical_depth")
    answer = str(variables.get("last_answer", "") or "").strip()
    claim = str(variables.get("claim", "") or "").strip()
    asked = {str(q).strip().lower()[:60] for q in variables.get("asked", []) or []}
    asked |= {
        str(q).strip().lower()[:60]
        for q in variables.get("asked_in_round", []) or []
        if str(q).strip()
    }
    snippet = " ".join(answer.split()[:9]).rstrip(" ,.;")

    # Braces in untrusted text are neutralised before templating: a claim containing
    # ``{"trigger": ...}`` or ``{user}`` must never be interpreted by ``str.format``.
    def literal(text: str) -> str:
        return text.replace("{", "(").replace("}", ")")

    snippet = literal(snippet)
    claim_text = literal(claim[:40])
    # The opening of every probe references the candidate's own words, which keeps one
    # answer's probe from ever being a verbatim repeat of another's. The *facet* comes
    # from the engine's distinct angle list, so one consistent candidate cannot be asked
    # the same review question in every section. Nothing here invents a project fact.
    from app.services.probing import angle_for

    probe_index = int(variables.get("probe_index", 0) or 0)
    behavioural = trigger in {"missing_result", "missing_action"}
    angle = angle_for(probe_index, behavioural=behavioural)
    quoted = f'"{snippet}..."'
    openings = {
        "metric_credibility": (
            # Quote the candidate ("You said \"...\". How did you...") rather than
            # dropping an ungrammatical sentence after "You quoted".
            f"You said {short_quote(claim or snippet)} - how did you measure that? "
        ),
        "technical_depth": f"You said {quoted} - walk me through the actual mechanism. ",
        "unverified_technology": (
            f"You mentioned {claim_text or 'that technology'} - what exactly did you use it for? "
        ),
        "internal_consistency": "That differs from what you said earlier in this interview. ",
        "off_topic": "Let's come back to the question that was asked. ",
        "shallow": f"You said {quoted} - ",
        # B5 - behavioural answers missing a STAR element. The opening names the gap
        # without accusing the candidate of anything.
        "missing_result": "You set that up clearly - what actually happened in the end? ",
        "missing_action": "What did you personally do about it, step by step? ",
    }
    opening = openings.get(trigger, openings["technical_depth"])
    # Never repeat by *content*, even across different answers: a candidate who gives the
    # same strong sentence twice must not be asked the same follow-up twice. The engine's
    # own repeat check (``probing.is_repetition``) is reused instead of a prefix test.
    asked_all = [str(q) for q in variables.get("asked_all") or [] if str(q).strip()]
    seen = asked | {q.strip().lower()[:60] for q in asked_all}

    def duplicated(text: str) -> bool:
        return text.strip().lower()[:60] in seen or probing_repeat(text, asked_all)

    first = f"{opening}{angle}"
    if duplicated(first):
        # Same opening words (a repeated answer) or the same facet: vary the *second*
        # clause and the facet, so the two questions are not near-duplicates. The variant
        # is chosen **per trigger**: appending a technical clause such as "walk me through
        # the actual mechanism" to a behavioural probe asks the wrong subject in an HR
        # round (B5 live check), so STAR triggers only ever get a content-free bridge.
        if trigger in {"missing_result", "missing_action"}:
            variants = (
                "Two concrete details, please:",
                "Concretely, from that example:",
                "To pin that down:",
            )
        else:
            variants = (
                "Walk me through the actual mechanism, then",
                "Two concrete details, please:",
                "Concretely, with one example from the code:",
            )
        second = variants[probe_index % len(variants)]
        for extra in range(1, len(PROBE_ANGLES) + 1):
            alternative = f"{second} {angle_for(probe_index + extra, behavioural=behavioural)}"
            if not duplicated(alternative):
                question = alternative
                break
        else:
            question = first
    else:
        question = first
    if duplicated(question):
        # Every facet is used (a very long interview): still ask about the same gap, but
        # as a distinct review question rather than a verbatim repeat.
        question = (
            f"Reviewing your work so far (point {probe_index + 1}): what would a reviewer "
            "still want to know about that?"
        )
    if question.count("?") > 1:
        # One question at a time: the opening is already a question, so drop the facet
        # instead of appending a second (seen in the browser as "...how did you measure
        # it? What would break first there...?").
        question = question.split("?")[0].strip().rstrip(" ,;-") + "?"
    response = {
        "question": question[:400],
        "intent": f"probe {trigger}",
        "difficulty": str(variables.get("depth", "medium")),
        "hypothetical": bool(variables.get("hypothetical", False)),
    }
    return response


def _mock_cards(variables: dict[str, Any]) -> dict[str, Any]:
    names = variables.get("project_names", []) or []
    cards = []
    for name in names[:4]:
        cards.append(
            {
                "question": f"Walk me through {name}: what did you build and who used it?",
                "intent": "ownership and impact",
                "difficulty": "medium",
                "source_question": "",
            }
        )
    if not cards:
        cards.append(
            {
                "question": "Tell me about the project you are most proud of.",
                "intent": "ownership and impact",
                "difficulty": "medium",
                "source_question": "",
            }
        )
    return {"cards": cards}


class MockProvider:
    """Deterministic provider; same inputs always produce the same JSON."""

    name = "mock"

    def generate(
        self,
        messages: list[LLMMessage],
        *,
        model: str,
        temperature: float,
        max_tokens: int,
        task: str = "",
        variables: dict[str, Any] | None = None,
    ) -> LLMResult:
        started = time.perf_counter()
        variables = variables or {}
        if task == "resume_parse":
            payload = _mock_resume_parse(variables)
        elif task == "resume_analysis":
            payload = _mock_analysis(variables)
        elif task == "interview_question" or task == "project_probe":
            # ``project_probe`` (slice B2) produces the same schema as
            # ``interview_question``; the mock answers both from the dimension pool,
            # so a project focus still exercises the real prompt-selection path.
            payload = _mock_question(variables)
        elif task == "interview_followup":
            payload = _mock_followup(variables)
        elif task == "answer_assessment":
            # B3: classify the answer before deciding on a probe. Returns the closed
            # classification set only; never a score.
            payload = _mock_assessment(variables)
        elif task == "interview_probe":
            # B3: write the probe the engine decided on, for a named trigger.
            payload = _mock_probe(variables)
        elif task == "scoring":
            payload = _mock_score(variables)
        elif task == "question_coaching":
            # B4: coach one answer. Quotes are taken from the answer itself so the
            # verbatim-evidence check is exercised, not bypassed.
            payload = _mock_question_coaching(variables)
        elif task == "interview_feedback":
            payload = _mock_feedback(variables)
        elif task == "explain_answer":
            payload = _mock_explain(variables)
        elif task == "bridge_resume":
            payload = _mock_bridge(variables)
        elif task == "gd_turn":
            payload = _mock_gd_turn(variables)
        elif task == "gd_moderator":
            payload = _mock_gd_moderator(variables)
        elif task == "gd_scoring":
            payload = _mock_score(variables)
        elif task == "question_cards":
            payload = _mock_cards(variables)
        elif task == "roadmap_explanation":
            payload = {
                "task_id": str(variables.get("task_id", "")),
                "why": "This closes a prerequisite gap for your target role.",
            }
        elif task == "roadmap_summary":
            payload = {
                "summary": "You are on pace. Keep the daily slot and review weak topics weekly.",
                "encouragements": ["Consistency beats long sessions."],
            }
        else:
            payload = {"result": "ok"}
        text = json.dumps(payload, ensure_ascii=False)
        prompt_chars = sum(len(m.content) for m in messages) + len(json.dumps(variables))
        latency = int((time.perf_counter() - started) * 1000)
        return LLMResult(
            text=text,
            model="mock",
            input_tokens=max(1, prompt_chars // 4),
            output_tokens=max(1, len(text) // 4),
            provider=self.name,
            latency_ms=latency,
        )


def _distinct_span(sentences: list[str], used: list[str], fallback: str) -> str:
    """Return a sentence not already used as evidence, else the fallback span.

    Whitespace-normalised comparison, because the verbatim check normalises too.
    """
    for sentence in sentences:
        clean = _WS.sub(" ", sentence).strip()
        if clean and all(_WS.sub(" ", u).strip() not in clean for u in used):
            return clean[:300]
    return fallback


_WS = re.compile(r"\s+")


def _mock_question_coaching(variables: dict[str, Any]) -> dict[str, Any]:
    """B4: deterministic coaching for one answer.

    Same signals as ``_mock_score`` (length, a metric, a trade-off), but scoped to the
    one answer and quoting only text that is actually in it, so the verbatim quote check
    is exercised rather than short-circuited.
    """
    raw_answer = str(variables.get("answer_block", ""))
    # The fence wrapper is stripped: quotes must match the bare answer text. That means
    # the angle-bracket boundary AND the [BEGIN/END UNTRUSTED ...] marker lines, since a
    # quote containing either would never appear in the answer.
    unfenced = re.sub(r"<[^>]+>", " ", raw_answer)
    unfenced = re.sub(r"\[(?:BEGIN|END) UNTRUSTED [^\]]*\]", " ", unfenced)
    answer = _WS.sub(" ", unfenced).strip()
    words = len(answer.split())
    has_metric = bool(re.search(r"\b\d+(?:\.\d+)?%|\b\d+\s*(?:ms|s|users|rows)\b", answer))
    has_tradeoff = bool(
        re.search(r"(?i)\b(trade-?off|because|instead|however|chose|rather than)\b", answer)
    )
    rubric = variables.get("rubric_block", "")
    keys = re.findall(r"^- (\w+) \(", str(rubric), flags=re.M) or ["communication"]
    quote = _evidence_quote(answer or "No answer.", set(keys))

    base = 4
    base += 1 if words >= 35 else 0
    base += 1 if words >= 70 else 0
    base += 1 if has_metric else 0
    base += 1 if has_tradeoff else 0
    base = max(2, min(9, base))

    # Grade at most three keys: this answer's strongest, plus communication when it exists.
    chosen = keys[:2]
    if "communication" in keys and "communication" not in chosen:
        chosen.append("communication")
    criteria = []
    # Each criterion gets its own span of the answer, like a real evaluator: one sentence
    # can evidence one thing, not three. Falls back to the primary quote only if the
    # answer is too short to have more than one usable sentence.
    sentences = _sentences(answer) or [quote]
    used_spans: list[str] = []
    for offset, key in enumerate(chosen[:3]):
        score = base
        if key == "communication" and words >= 25:
            score += 1
        if key in ("technical_correctness", "problem_solving") and (has_metric or has_tradeoff):
            score += 1
        score = max(2, min(9, score))
        span = _distinct_span(sentences, used_spans, fallback=quote)
        used_spans.append(span)
        criteria.append(
            {
                "key": key,
                "score": score,
                "quote": span,
                "note": (
                    "The answer names a concrete choice with its reason."
                    if has_tradeoff
                    else "The answer states the outcome but not the reasoning behind it."
                )
                if offset == 0
                else {
                    "technical_correctness": "Names a mechanism rather than a buzzword.",
                    "project_understanding": "Describes their own implementation in terms of it.",
                    "problem_solving": "Shows how the outcome was checked.",
                    "communication": "The answer is ordered and answers the question asked.",
                    "role_fit": "Relates the example to engineering work.",
                }.get(key, "Adequate for this criterion."),
            }
        )

    missed: list[str] = []
    if not has_metric:
        missed.append("what you measured, with the number")
    if not has_tradeoff:
        missed.append("the trade-off, and why you chose this option")
    if words < 35:
        missed.append("one concrete example from your own work")

    reference = str(variables.get("reference_block", ""))
    grounded = reference.startswith("- ") and "no reviewed reference points" not in reference
    model_answer = (
        reference[2:].strip()
        if grounded
        else (
            "A strong answer states the decision, the reason for it, the alternative you "
            "rejected and the outcome you observed."
        )
    )
    return {"criteria": criteria, "missed": missed, "model_answer": model_answer}
