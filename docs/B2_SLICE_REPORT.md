# Slice report: B2 — Structured project evidence

> **Phase B, slice 2 of 5** · **Flag:** `PROJECT_INTERVIEW_ENABLED` (off by default)
> **Status:** complete. Every acceptance criterion has test evidence or a recorded manual check.
> **Companion docs:** [`docs/phases/PHASE_B_INTERVIEW.md`](docs/phases/PHASE_B_INTERVIEW.md) §4 ·
> [`docs/adr/018-b2-migration-reconciliation.md`](docs/adr/018-b2-migration-reconciliation.md)

---

## 1. Migration reconciliation decision and evidence

**The defect.** The file `c2d5f8b13e46` was authored for B3 (adaptive follow-up columns) but had been
overwritten in the working tree by the B2 draft: the filename still said *adaptive_followup*, the
contents created `project_profiles`, and the docstring asserted the id "previously carried the B3
columns… repurposed in place". A revision id that does not describe its contents is the one thing a
migration must never be.

**Evidence collected before changing anything:**

| Question | Method | Finding |
| --- | --- | --- |
| Revision graph | `ScriptDirectory.walk_revisions()` | linear; `c2d5f8b13e46` was the **single head** |
| Later revision depending on it | graph walk | **none** |
| Original B3 body | disassembled the stale `.pyc` under `alembic/versions/__pycache__/` | recovered exactly: `followup_depth`, `followup_plan`, `assessment`, `dimension` |
| Alembic-stamped databases | scanned every `*.db` in the repo for `alembic_version` | only `backend/placemate-demo.db`, stamped `616424cdc5cd` (pre-B1) |
| Other databases | table introspection | created by `create_all`; **no** `alembic_version` table |
| Multi-environment support | `alembic/env.py`, `Settings.database_url` | one URL; SQLite locally, Postgres in compose/CI |
| Applied anywhere? | above | **no** — but this was verified, not assumed |

**Decision.** The id names its slice; B2 gets its own id on top.

- `c2d5f8b13e46_adaptive_followup.py` — **restored** to B3's schema, docstring rewritten to tell the
  truth about the draft mishap.
- `e4a9c1f7d2b8_project_profiles.py` — **new**, `down_revision = "c2d5f8b13e46"`.
- No database was rewritten and no `alembic_version` row was edited by hand.

**Rejected alternatives** (full reasoning in ADR-018): keeping `project_profiles` under B3's id;
deleting and renumbering (would break any stamped database with *Can't locate revision*); squashing
history; shipping B3's columns inside B2.

**Resulting chain:** `… → 616424cdc5cd → b1c4e7a90d21 (B1) → c2d5f8b13e46 (B3 schema) → e4a9c1f7d2b8 (B2, head)`.

---

## 2. Files changed

**Created**
| File | Why |
| --- | --- |
| `backend/alembic/versions/e4a9c1f7d2b8_project_profiles.py` | The B2 table |
| `backend/app/prompts/v3/project_probe.md` | The B2 interviewer prompt |
| `frontend/src/app/dashboard/projects/page.test.tsx` | 12 Vitest tests |
| `docs/adr/018-b2-migration-reconciliation.md` | The migration decision |

**Modified — backend**
`alembic/versions/c2d5f8b13e46_adaptive_followup.py` (restored, renamed back),
`app/services/project_evidence.py`, `app/api/routes/projects.py`,
`app/services/interview_service.py`, `app/services/llm/mock.py`, `app/core/flags.py`,
`app/prompts/v3/interview_question.md`, `app/prompts/manifest.json`,
`tests/test_projects.py` (rewritten, 25 → 65 tests), `tests/test_interview_plan.py`.

**Modified — frontend**
`app/dashboard/projects/page.tsx`, `messages/{en,hi,bn}.json`.

**Modified — config/docs**
`.env.example`, `PHASES.md`, `docs/phases/PHASE_B_INTERVIEW.md`, `docs/ROADMAP.md`,
`docs/BACKLOG.md`, `docs/PROJECT_MAP.md`, `docs/database.md`, `docs/api.md`, `docs/prompts.md`,
`docs/adr/README.md`.

**Pre-existing uncommitted work preserved, not reverted:** `app/core/config.py`,
`app/models/{__init__,project}.py`, `app/api/router.py`, `tests/conftest.py`,
`hooks/use-nav-items.ts`, `lib/api.ts`, `lib/types.ts`.

---

## 3. Backend implementation

**`services/project_evidence.py` (deterministic, no model call).** The input is already structured by
the resume parser, so a model would add cost, latency and a new place to hallucinate. Rules are
coarse but reviewable, and the student confirms the output anyway.

- 13 artefacts (problem, architecture, stack, database, apis, security, error_handling, deployment,
  testing, performance, limitations, tradeoffs, future_work).
- `source` is `resume` for text actually found, `inferred` when the match was generic or the piece
  spoke to several artefacts, `empty` when the resume says nothing. **It never writes `student`.**
- `_as_list()` tolerates malformed parser output (`tech: "Python"`, `bullets: 42`, `None`) instead of
  iterating a string character by character.
- Metrics (`38%`, `420ms`, `10,000 users`, `1.2k`) set `confidence: high` — surfaced for probing,
  never treated as proof.
- `is_instruction_like()` flags text that reads as an instruction; the text is still stored verbatim.
- `project_block(profiles, dimension=…)` lists the dimension's artefacts first, states the rest as
  `not stated: …`, collapses every claim to one line and defangs `PROJECT:` inside a claim — so a
  resume cannot forge a second project.

**`api/routes/projects.py`.** Five routes, all gated by `require_flag` (404 when off, not 403, so the
feature cannot be enumerated), student-only (403 for officers).
`GET /projects`, `POST /projects/sync`, `GET /projects/{id}`, `POST /projects/{id}/confirm`,
`DELETE /projects/{id}`. `_table_ready()` turns a missing migration into a 503 with an actionable
message rather than a 500 stack trace. Confirmation can be **withdrawn** (`confirm: false`), which
immediately removes the project from interview material.

**`services/interview_service.py`.** `_confirmed_project_profiles` (confirmed only, tenant- and
resume-scoped), `_project_order` (dimension-relevant project first), `_target_project`,
`_has_stated_claim`, `_prompt_for` (the single prompt-selection point), `_has_interview_projects`
(confirmed-only ⇒ project sections are planned only when there is real evidence). A missing table is
caught as `OperationalError`/`ProgrammingError` and fails closed.

---

## 4. Frontend implementation

`/dashboard/projects`, built from the existing design system (`Card`, `Badge`, `Progress`, `Button`,
`StatTile`, `EmptyState`, `SkeletonRows`, `ErrorState`) — no new tokens, no new component kit.

- One card per project, expandable to all 13 artefacts, each showing **what the resume said** and
  from where (`From resume` / `Weak match` / `Approved by you`), with honest "Not stated on your
  resume" states — never a preticked checkbox.
- Coverage meter, confirmed count, unverified (quantified) claims panel, edit + confirm, remove.
- A single "practise" affordance to a `focus=project` interview; the redundant per-card button was
  removed after reviewing the rendered page.
- States: flag off → `FeatureOff`; loading → skeleton rows; **404 without a resume → a dedicated
  empty state linking to the resume page**; other errors → retryable `ErrorState`; per-action errors
  render with `role="alert"`.
- Nav entry comes from `useNavItems()` (shared by sidebar, mobile bar and ⌘K). `nav.projects` was
  missing from all three message files and was added.
- Labels are translated (`artefactLabels` × 13 in en/hi/bn), not hardcoded English.

---

## 5. Project evidence and AI prompt integration

`v3/project_probe.md` is selected **only** when the current section's dimension starts with
`project_` *and* a confirmed profile states an artefact that dimension probes. Every other case keeps
`interview_question`, and a follow-up keeps `interview_followup`. That single predicate is what makes
the change invisible to students without confirmed projects, and with the flag off.

The prompt enforces, each asserted by a test:

1. ground the question in a **specific line** of the confirmed evidence block;
2. **never invent** an architecture, framework, database, API, metric, user scale or deployment
   target — `not stated` may be asked *about*, never assumed;
3. a quantified claim is the best probe ("how did you measure it");
4. ask, never tell;
5. ownership is not the model's to assert;
6. one question, ≤ 45 words;
7. the evidence block is untrusted data, with the guard sentence **before** the block.

The block is passed through `fence_untrusted("PROJECT_EVIDENCE", …)` with a random boundary, exactly
like resume text.

---

## 6. Feature flags and defaults

| Flag | Default | Effect |
| --- | --- | --- |
| `PROJECT_INTERVIEW_ENABLED` | **false** | Off: routes 404; the interviewer receives the pre-B2 flat project string **byte-identical**; project sections are planned from resume names as before |
| `INTERVIEW_PLAN_ENABLED` | false | With it on, project sections require a **confirmed** profile once B2 is on |

`PROJECT_INTERVIEW_ENABLED` was missing from the `/config` flag table, which silently hid the page and
nav even when enabled. Fixed: a `phase_b` group was added and `all_flags()` now unions `FLAG_NAMES`,
so a shipped flag can never disappear from `/config` again. Both documented in `.env.example`.

---

## 7. Database migration details

| Item | Value |
| --- | --- |
| Revision | `e4a9c1f7d2b8` (`down_revision = c2d5f8b13e46`) |
| Table | `project_profiles` |
| Columns | `id`, `college_id`, `user_id`, `resume_id` (FK, `ON DELETE CASCADE`), `name`, `ordinal`, `claims` JSON/JSONB, `confirmed`, `confirmed_at`, `source`, `created_at`, `updated_at` |
| NOT NULL defaults | `ordinal=0`, `claims='{}'` (`'{}'::jsonb` on Postgres), `confirmed=false`, `source='resume'`, timestamps `now()` |
| Indexes | `college_id`, `user_id`, `resume_id`, `(resume_id, ordinal)` |
| Existing tables altered | **none** — additive only |
| Downgrade | drops the four indexes then the table; verified |

---

## 8. Security and tenant-isolation verification

- **Tenant isolation** — every read filters `college_id` **and** `user_id`; a profile belonging to
  another college *or* another student in the same college returns **404**, not 403. An explicit
  `resume_id` belonging to someone else is also 404, so the id space cannot be probed. Covered by
  `test_tenant_isolation_hides_another_colleges_project`, `test_two_students_same_college_are_isolated`,
  `test_resume_id_of_another_student_is_a_404`, `test_confirm_cannot_target_another_users_profile`,
  `test_delete_by_another_student_is_a_404`.
- **Cross-student leakage into an interview** — `test_interview_never_includes_another_students_project_evidence`
  proves one student's project never appears in another's prompt; `test_a_profile_from_another_resume_is_not_used`
  proves an older resume's profile cannot leak into a new one.
- **Authz** — auth required (401), officer forbidden (403), flag off (404). The route-level authz
  suite enumerates every route automatically and passes.
- **Untrusted input** — claim text is stored as data, rendered only inside a fenced block, and
  `test_project_block_cannot_be_given_a_fake_project_by_a_newline` plus
  `test_fenced_project_block_keeps_instructions_outside_the_data` prove an injected instruction cannot
  create a project or escape the fence. Unknown claim keys are rejected with 422, so the text cannot
  grow a new field, and claim text is length-capped at 600 characters server-side.
- **Ownership** — only `POST /projects/{id}/confirm` by the owner sets `confirmed_at`; the extractor
  can never write `source: "student"` (asserted).

---

## 9. Exact test commands and results

```powershell
# backend — B2 core suites
cd backend
& "../.venv/Scripts/python.exe" -m pytest tests/test_projects.py tests/test_interview_plan.py tests/test_interview_flow.py -q --no-header -p no:cacheprovider
# → 90 passed in 50.75s, exit 0

# backend — security (route authz, injection, tenancy)
& "../.venv/Scripts/python.exe" -m pytest tests/security -q --no-header -p no:cacheprovider
# → 243 passed in 33.80s, exit 0

# backend — remainder
& "../.venv/Scripts/python.exe" -m pytest tests -q --no-header -p no:cacheprovider --ignore=tests/security --ignore=tests/test_projects.py --ignore=tests/test_interview_plan.py --ignore=tests/test_interview_flow.py
# → 96 passed in 85.57s, exit 0
# total: 90 + 243 + 96 = 429 passed, 0 failed
```

(The suite is split only because the whole run exceeds this shell's 120 s foreground limit; the three
chunks together are the full suite, and match the earlier single-run figure of 429 passed.)

```powershell
cd backend
& "../.venv/Scripts/python.exe" -m ruff check .        # → All checks passed! exit 0
& "../.venv/Scripts/python.exe" -m ruff format --check .   # → clean
& "../.venv/Scripts/python.exe" -m mypy app            # → Success: no issues found in 107 source files

cd ../frontend
npx vitest run                                          # → 40 passed (5 files)
npx vitest run src/app/dashboard/projects/page.test.tsx  # → 12 passed
npx tsc --noEmit                                        # → clean, exit 0
npx eslint src --max-warnings=0                         # → 0 errors
npx prettier --check "src/app/dashboard/projects/**" "src/messages/*.json"   # → clean
npx next build                                          # → exit 0, /dashboard/projects present
```

**Browser check (real app, demo data).** Dark theme, light theme and 390 px mobile, all against real
`GET /projects` data. Final measurement after the defect in §12 was fixed:

| Page | `header` | `nav` |
| --- | --- | --- |
| `/dashboard` | 1 | 2 |
| `/dashboard/projects` | **1** | **2** |

---

## 10. Empty-database and populated-database migration results

| Case | Command | Result |
| --- | --- | --- |
| Empty DB | `alembic upgrade head` on a fresh SQLite file | `project_profiles` created, `alembic_version = e4a9c1f7d2b8` |
| Populated pre-B2 | `upgrade c2d5f8b13e46`, seed college/user/resume/interview, `upgrade head` | all rows preserved (1 interview), `project_profiles` empty, no backfill needed |
| Downgrade | `upgrade head` then `downgrade b1c4e7a90d21` | both B2 table and B3 columns removed cleanly |
| **Real dev DB** | `alembic upgrade head` on `backend/placemate-demo.db` | `616424cdc5cd → b1c4e7a90d21 → c2d5f8b13e46 → e4a9c1f7d2b8`; row counts identical (17 users, 14 resumes, 15 interviews) |
| Graph | `alembic heads` / `alembic current` | single head `e4a9c1f7d2b8`; current == head |

Automated by `test_migration_applies_on_empty_and_populated_database`,
`test_populated_database_with_rows_upgrades_without_data_loss`, `test_migration_downgrade_is_clean`,
`test_revision_graph_is_linear_and_the_b2_revision_is_on_top`,
`test_b3_revision_id_describes_b3_not_b2`.

---

## 11. Acceptance criteria with evidence

| Criterion (from `FIRST_SLICE.md` §3.11) | Evidence |
| --- | --- |
| A resume with 3 projects → 3 profiles | `test_listing_returns_one_profile_per_project`; browser check shows 2 real projects |
| Each claim keyed and provenance-tagged | `test_extract_claims_covers_every_artefact_key` |
| Student confirms/edits every claim; `confirmed_at` set only by them | `test_confirm_sets_ownership_and_marks_student_source`, `test_partial_confirmation_keeps_other_claims_honest`, `test_confirmation_can_be_withdrawn` |
| Interview project sections bind to **confirmed** profiles | `test_unconfirmed_projects_never_reach_the_interview`, `test_project_sections_are_dropped_when_nothing_is_confirmed` |
| Section dimension picks the project | `test_section_dimension_decides_the_target_project_and_artefact_order` |
| A claim is probed / surfaced for probing | `test_unverified_surfaces_only_quantified_resume_claims`; `project_probe` selected in `test_live_project_round_is_grounded_in_confirmed_evidence` |
| **No question references a project not on the resume** | `test_project_not_in_resume_is_never_asked`, `test_project_block_cannot_be_given_a_fake_project_by_a_newline` |
| Ownership never asserted | `test_extractor_never_claims_student_authorship`; prompt rule 5 asserted by `test_project_probe_prompt_forbids_invention_and_ownership_claims` |
| Flag off → byte-identical | `test_evidence_falls_back_when_the_flag_is_off`, `test_flag_off_returns_404` |
| Migration clean on empty **and** populated DB | §10 |
| `/dashboard/projects` correct in dark **and** light, and mobile | §9 browser measurement; duplicate-shell defect found there and fixed |

---

## 12. Defects fixed

| # | Defect | Effect |
| --- | --- | --- |
| 1 | `c2d5f8b13e46` carried B2's table under B3's id | a revision id that lies; certain future collision |
| 2 | `PROJECT_INTERVIEW_ENABLED` missing from `/config` | the client flag stayed off; page and nav invisible even when enabled |
| 3 | project sections planned from resume **names** | an unconfirmed project could still open a project round |
| 4 | evidence block ignored the section dimension | a `project_data` question answerable only by deployment claims |
| 5 | claim text did not defang `PROJECT:` | a newline could forge a project line |
| 6 | mock provider had no `project_probe` task | project rounds silently fell back to a generic payload |
| 7 | `str(project.get("tech") or [])` iterated a string | malformed parser output produced junk claims |
| 8 | hardcoded English artefact labels; payload field the API no longer returns | missing i18n; stale types |
| 9 | a 500 from `/projects` was swallowed by the retry predicate | a failure looked like an empty list |
| 10 | **page wrapped itself in `AppShell` while the dashboard layout already does** | **two headers, four navs, a duplicated brand band** — found by the browser check, fixed, re-measured 1/2, now guarded by `test_does_not_mount_the_app_shell_itself` |

---

## 13. Remaining limitations

- **Extraction is keyword-deterministic.** Prose the rules do not recognise leaves an artefact
  `not stated`; the student fills it in. Deliberate — a model must never upgrade a guess into a claim.
- **Profiles are per-resume.** A new upload produces fresh unconfirmed profiles; there is no merge
  across resume versions.
- **No permanent "dismissed" state.** A deleted profile is recreated (unconfirmed) on the next
  `GET /projects`; a tombstone column would be needed.
- **The interviewer is grounded but not yet adaptive.** It asks a question bound to a confirmed claim;
  it does not yet classify an answer to decide *whether* to probe. That is B3.
- **B3's columns exist but nothing uses them** (`interviews.followup_depth|followup_plan`,
  `interview_turns.assessment|dimension`). B3 must test them as part of its acceptance.
- **No live-model verification.** All tests run against the mock provider; `project_probe` has not been
  exercised against a real Gemini/Vertex call (needs a credential — a stop-and-ask).

---

## 14. Updated Phase B progress

| Slice | State | Class before → after | Tests |
| --- | --- | --- | --- |
| B1 Plan & coverage | ✅ | 3 → 1 behind flag | 23 backend + 8 frontend |
| **B2 Project evidence** | ✅ | 3 → **1 behind flag** | **65 backend + 12 frontend** |
| B3 Adaptive probing | ⚪ next | 2 → — | — |
| B4 Per-question evaluation | ⚪ | 5 → — | — |
| B5 HR depth | ⚪ | 2 → — | — |

**Phase B: 40% complete (2 of 5).** Overall: 27 of 41 slices (65%). B3 and every other phase are
unchanged — nothing beyond B2 was started.

---

## 15. Next recommended slice

**B3 — Adaptive probing on answer substance.** B2 supplies the material; B3 supplies the judgement.
Its scope: a classifier over the answer (claim present / quantified / contradicted / off-topic /
shallow / unsupported-technology), a trigger per probe, the plan's existing `probe_budget`, an audit
record per probe, and disclosure of any hypothetical scenario. It must prove the B3 columns are
actually used, and that **a probe never changes a score** (`AGENTS.md` §14).

Until B3 lands, product copy must not use the word "adaptive".
