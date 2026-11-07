# Phase 2 Addendum: Domain Roadmap and Assessment Integrity

Two gaps found in the earlier prompts:

1. **Domain roadmap.** Phase 1 only has a "next-best-action" card, 2B has an IT-pivot roadmap and Phase 3 has company prep. There was no general engine that trains a student for one specific domain job.
2. **Assessment integrity.** Nothing stopped a student from copying answers from another tab or pasting AI-written answers into tests and interviews.

Add these as two slices:

| Slice | Name | Place it | Flags |
|---|---|---|---|
| 2B2 | Domain roadmap engine | After 2B (tracks) | `ROADMAP_ENABLED` |
| 2F2 | Assessment integrity | After 2F (aptitude and coding tests) | `ASSESSMENT_MODE_ENABLED`, `INTEGRITY_SIGNALS_ENABLED` |

---

## Slice 2B2: Domain roadmap engine

**Design principle:** the plan is built by a **deterministic planner** (skill graph, prerequisites, time budget, deadline). The language model only writes explanations and optional practice questions. This keeps roadmaps reliable and repeatable, and stops the model from inventing skills or resources.

```
Read AGENTS.md. This is slice 2B2: the domain roadmap engine. Orient first (tests green, short summary). Slice 2B (tracks) must already pass. Works behind ROADMAP_ENABLED.

Build:
1. Role profiles (admin and mentor managed, migrations and admin UI): Role (for example Data Analyst, Software Developer, Embedded Engineer, VLSI, IT Services Fresher), Skill (name, level 1 to 4, importance weight, typical interview topics), SkillPrerequisite (edges), SkillAssessmentLink (maps skills to question-bank topics, aptitude topics and coding problems), LearningResource (title, link, type, source note, last-reviewed date, reviewer). Seed 4 roles with a small placeholder skill graph. Mentors will curate the real content later.
2. Skill gap analysis: inputs are parsed resume skills, interview scores per topic and criterion, aptitude and coding results, and an optional student self-assessment. Output is a proficiency estimate per skill WITH a confidence value (low confidence when there is little evidence). Resume claims alone never count as proven skill; they are marked "claimed, unverified" until a test or interview supports them.
3. Roadmap planner (pure Python, no LLM): back-plan from the student's placement date; order skills by prerequisites (topological sort) and importance; fit tasks into the student's daily time budget (for example 30 or 60 minutes); phases = Foundations, Core skills, Projects, Interview practice, Final polish. Each task is one of: learn (a curated resource), practise (a drill), test (a mini-quiz or coding problem), build (a project step that produces real resume evidence), or mock (an interview checkpoint). Same inputs must give the same plan.
4. Adaptation: weekly re-plan using new scores; skip mastered skills; schedule spaced repetition for weak topics; if the student falls behind, offer a reduced-scope plan with a clear statement of what is dropped and what that costs in role readiness.
5. Practice content: 5-minute drills and mini-quizzes from the reviewed question bank. If the model generates extra practice questions, label them "AI-generated, not reviewed" and keep them out of official scores.
6. The LLM may write the "why this task" explanation and a short weekly summary only. It may not add skills, resources or links that are not in the database. Add a guard that rejects any link not present in LearningResource.
7. Student UI: roadmap timeline, today's tasks (check off, snooze), skill progress rings, role-readiness percentage with a confidence note, "why this task" popover, controls to edit time budget, pause or switch role. Mobile first, skeleton loaders and empty states.
8. Officer view (aggregate only, small-group suppression under 5): common skill gaps by department and branch to guide training. No individual data without opt-in consent.
9. The IT-pivot roadmap from slice 2B must run on this same engine as a role profile, not as separate code.

Tests: planner determinism; prerequisite ordering; daily time budget never exceeded; deadline back-planning; re-plan after score changes; unverified resume claims are not treated as proven; guard rejects unknown links; planner works with the LLM disabled; aggregate analytics suppress small groups; admin permissions.

Finish with the end-of-slice report.
```

**You verify:** pick a role, set a placement date 8 weeks away, check that tasks follow prerequisites; change your scores and see the plan adapt; try to find any resource link that is not in the database.

---

## Slice 2F2: Assessment integrity

**Honest framing:** PlaceMate is mainly a **practice** tool, where cheating only harms the student. Integrity matters when a college runs a test as an assessment, and when AI-written answers could distort interview scores. No design can stop a second phone or a helper in the room. The goal is deterrence, detection, and making copied answers useless.

```
Read AGENTS.md. This is slice 2F2: assessment integrity. Orient first. Slice 2F (aptitude and coding tests) must already pass. Works behind ASSESSMENT_MODE_ENABLED and INTEGRITY_SIGNALS_ENABLED.

Build:
1. Two modes. PRACTICE mode (default): no integrity signals, results labelled "practice". ASSESSMENT mode: created by an officer or faculty member for a batch, with a start and end window, and integrity signals on.
2. Prevention that does not need surveillance: question pools with random selection per student; shuffled question and option order; parameterised numeric variants (per-student seeds); one question at a time with optional no-back navigation; strict timers enforced on the server; hidden test cases; rate-limited code runs.
3. Integrity signals (metadata only, never clipboard contents): tab or window focus loss (count and duration, Page Visibility and blur events); paste events in answer boxes (size and frequency); fullscreen exit; abnormally fast answers; large sudden text insertions; session or IP change mid-test; answer-text similarity and code similarity (token-based) between students in the same assessment.
4. Follow-up verification (the strongest defence): after a coding or written answer, the AI asks 1 to 3 short "explain your approach" or "what if the input changes" questions. A large mismatch between the submitted solution and the explanation sets a "needs review" flag. In text interviews, adaptive follow-ups plus paste detection apply the same idea. Voice rounds and live mentor sessions are the high-trust option for milestones.
5. Human review, no automatic punishment: flags go to a faculty or mentor review queue with a signal summary. Nothing lowers a score automatically. The reviewer records a decision (no concern, ask student to retake, mark invalid) with a reason. Students can see their own signal summary and contest it. College-level thresholds are configurable.
6. Privacy and fairness: NO webcam or screen recording in this slice (invasive, error-prone, bandwidth-heavy, and a privacy risk). Show a plain disclosure of every signal before the test and record consent. Store event metadata only, with a short retention period. Provide an accommodation setting that disables specific signals for students using assistive technology or with connectivity problems, because those can cause false positives. Report false-positive rates in the audit.
7. Integrity report for officers: aggregate counts of flags by assessment, and the outcome of reviews. Individual details only for the reviewer role.
8. Document the limits in SECURITY.md and WORKING.md: what the signals can and cannot detect.

Tests: signals recorded without any clipboard content stored; flags create review items but never change scores by themselves; accommodation setting disables the chosen signals; question order, options and numeric variants differ between students; server-side timer cannot be bypassed by editing the client; similarity detection on fixtures (a copied solution is flagged, two independent solutions are not); disclosure and consent shown before the test; reviewer decisions are audited; students can read and contest their own summary; practice mode records no integrity signals.

Finish with the end-of-slice report.
```

**You verify:** take a test in assessment mode, switch tabs and paste text, then check the review queue; confirm your score did not change on its own; turn on an accommodation and confirm that signal stops.

---

## Extra checklist items

Add these to `CHECKLIST.md` (Phase 2) and `SECURITY_CHECKLIST.md`:

- [ ] Roadmap planner is deterministic and works with the LLM turned off
- [ ] Every learning resource has a source note and review date; unknown links are rejected
- [ ] Resume-only skills are shown as "claimed, unverified"
- [ ] Assessment mode shows signal disclosure and records consent before the test
- [ ] Integrity flags never change a score without a human decision
- [ ] No clipboard contents, webcam or screen recordings are stored
- [ ] Accommodation setting disables signals that could cause false positives
- [ ] **(You)** Agree an assessment-integrity policy with the college (what counts as a violation, appeal process)
