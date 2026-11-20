# The Single Best First Implementation Slice

> **Companion to:** [`AUDIT_REPORT.md`](AUDIT_REPORT.md) · [`ROADMAP.md`](ROADMAP.md) ·
> [`RISKS.md`](RISKS.md)
> **Status:** proposal. **Not started.** Awaiting approval per `AGENTS.md` §4.

---

## Recommendation: **A1 — Commit the working tree and tag the baseline**

Then, immediately after: **B2 — Structured project evidence and project interviews.**

Two slices, in this order, because they answer two different questions: *"is our work safe?"* and
*"is our product distinctive?"* The first takes minutes. The second is the real product work.

---

## Part 1 — Why A1 must be first

### It is the only High-severity risk that is fixed by a command

`RISKS.md` R1. The working tree currently holds, **uncommitted**:

* the **P0 mentor-authorization fix** (an unassigned mentor could read a queued review),
* the **officer-consent read fix** (officer analytics could read consent incorrectly),
* all of slice B1 (planner, migration, service changes, WS events, web UI),
* a **Bengali translation repair** (4,833 mojibake strings fixed).

**0 commits, 0 tags** since `171580f`. 57 modified, 13 untracked.

There is no technical judgement to make here. Every hour this stays uncommitted, a single
`git checkout .`, a bad merge, or a disk failure destroys two security fixes and a slice of work.
The mitigation costs one command and carries no product risk.

### Acceptance criteria

* [ ] One commit (or a protected branch) containing the security fixes, B1 and the doc updates
* [ ] `git status` clean afterwards
* [ ] Tag `pre-audit-baseline`
* [ ] `make test` green **on the committed tree**, not only in the editor

### What it is *not*

Not a feature, not a refactor, not a reason to reorganise history. Squash if convenient. The point
is durability, not archaeology.

---

## Part 2 — Why B2 is the best first *feature* slice

### 2.1 It is the half of the differentiator that B1 deliberately left out

`AGENTS.md` §15:

> **Project understanding** — Students must be able to explain every important project they present
> in their resumes. […] Problem statement. Architecture. Technology stack. Database design. APIs and
> data flow. Security. Error handling. Deployment. Testing. Performance. Limitations. Trade-offs.
> Future improvements. **Never assume project ownership from resume text alone.**

Today, the interviewer receives a **single flat string of the first project's name** plus up to two
bullets. Everything in that paragraph is unreachable, because the interviewer has no structured
picture of the project to ask about.

B1 gave the interview a **structure** — sections, dimensions, depth, probe budgets. B2 gives it
**material**: the actual project the student claimed, split into the artefacts a real interviewer
probes.

### 2.2 It unblocks the two slices after it

```
B1 ✅  structure:  "we will examine architecture, then data, then reliability"
B2     material:   "…and this is what the student claims about *their* project"
B3     intellect:  "…and here is why this claim looks unsupported"
B4     feedback:   "…and here is precisely which answer lost points"
```

**B3 without B2 has nothing to probe.** Adaptive probing needs claims; claims come from structured
project evidence. Skipping B2 means B3 probes the *transcript* only, which is far weaker.

### 2.3 Why not the other candidates

| Alternative | Why not first |
| --- | --- |
| **D1 — Admin console** | High operational value, but it unblocks a *pilot*, not the product thesis. It is server-side plumbing with an existing API — deferrable in a way the differentiator is not. |
| **C1 — Coding/DSA** | Largest slice (L), and **blocked**: Judge0 is unverified in CI. Starting a 30-problem platform on unverified execution is how you ship broken code. |
| **A3/A4/A5 — flags, palette, async scoring** | Real, small, and should follow A1 quickly — but they are correctness/ergonomics, not differentiation. None changes what the product *is*. |
| **B3 — Adaptive probing** | Blocked on B2 for the project tier, and it is the highest-risk AI slice. It deserves a clean foundation underneath. |
| **Resume Studio** | Valuable, but orthogonal to the differentiator, and larger than it looks (editor + versioning + export). |

---

## 3. B2 — Specification

### 3.1 Goal

> Every project on a student's resume becomes a **confirmed, structured profile** — and every
> interview that discusses a project grounds its questions in that profile, **without ever asserting
> the student owned work they did not claim.**

### 3.2 Business value

* The student can rehearse explaining **their actual projects**, not generic ones.
* The interviewer stops asking "walk me through your project" and starts asking "you claim you cut
  p95 from 420 ms to 260 ms — how did you measure it, and what did you trade away?"
* It is the first feature that makes PlaceMate worth choosing over a free question list.

### 3.3 Current implementation status

| Layer | Status |
| --- | --- |
| Resume parse → `parsed_data.projects[]` (name, description, tech, bullets) | **1** — works |
| Interview receives project context | **3** — one name, flat string (`_project_evidence`) |
| Student confirmation of project claims | **6** — does not exist |
| Per-project readiness | **6** — does not exist |
| Project profile storage | **6** — no table |

### 3.4 Required frontend changes

New route **`/dashboard/projects`**, in the existing visual language. No new tokens, no layout system.

* One card per detected project, and a per-project readiness ring.
* Each card expands into the `AGENTS.md` artefact list: problem, architecture, stack, database,
  APIs/data flow, security, error handling, deployment, testing, performance, limitations,
  trade-offs, future work.
* Each field shows **what the resume said** vs **what the student confirms**, with explicit
  "not claimed" states — never a preticked checkbox.
* **"Practise this project"** action → creates a `focus: "project"` interview scoped to that project.
* Empty state when the resume has no projects, pointing at Resume Studio.
* Navigation entry added **through the shared `useNavItems()` hook** (from A4) so the sidebar,
  mobile nav and ⌘K stay in sync.

**Reuse:** `Card`, `CardHeader/Content`, `Badge`, `Progress`, `EmptyState`, `Skeleton`, existing
`rounded-xl`, `border-border`, `bg-surface/40` patterns. **Do not** introduce a new component kit.

### 3.5 Required backend changes

* `services/project_evidence.py`
  * deterministic extraction of claims from `resume.parsed_data.projects` (no model call — the
    source is already structured),
  * classification of each claim as `claimed` / `inferred` / `missing`,
  * **no ownership inference**: the extractor records what the resume says, and nothing more.
* Routes:
  * `GET /projects` — profiles for the current resume, with completeness,
  * `POST /projects/{id}/confirm` — student confirms or edits claims (versioned),
  * `POST /projects/{id}/interview` — starts a project-scoped interview.
* `interview_service.generate_question` — replace the flat project string with a **fenced,
  per-project block** and an `unverified_claims` list, passing the current section's dimension so
  the project section asks about architecture, data, or reliability as planned.
* Wire into the B1 planner so a project section targets **a specific project**, not always the first.

### 3.6 Database impact — additive only

New table `project_profiles`:

| Column | Type | Notes |
| --- | --- | --- |
| `id` | UUID PK | |
| `college_id` | UUID FK | **required for tenant isolation** |
| `user_id` | UUID FK | |
| `resume_id` | UUID FK | |
| `name` | String(120) | from the resume |
| `claims` | JSON | per-artefact claim + `source` + `confidence` |
| `confirmed_at` | DateTime \| null | null until the student confirms |
| `source` | String(20) | `resume` \| `student` |
| `created_at` / `updated_at` | DateTime | |

* **One forward-only migration.** Every column `NOT NULL` **must carry a `server_default`** — the
  exact defect found in the B1 migration (D1). Verify on an **empty and a populated** database.
* No existing table is altered. `resumes.parsed_data` is **read, never mutated**.

### 3.7 AI impact

* New prompt version `v3/project_probe.md` (prompts stay in `app/prompts/`).
* Inputs: the section's dimension and depth, the **fenced** project block, and the student's
  confirmed claims.
* Output validated by a Pydantic schema; retry on failure; **never** trust free text for a score.
* **The model must not assert ownership.** Claims are presented as *candidate-stated*. Anything the
  model infers rather than reads carries `source: "inferred"` and is never shown as fact.
* Token cost: bounded by trimming claims per project; counts into the existing per-user budget.

### 3.8 Security impact

* `college_id` on the new table + `TenantRepository` filtering; a cross-tenant read returns **404**.
* Project text is **untrusted data** — fenced exactly like resume text; it can never change system
  or scoring instructions.
* Student confirmation is the only path that marks a claim as theirs — **the resume alone is never
  treated as proof of ownership** (`AGENTS.md` §15, verbatim).
* No PII in logs; no project text in analytics events.

### 3.9 Dependencies

| Depends on | Why |
| --- | --- |
| **A1** | The B1 foundation must be durable before building on it |
| **B1** | Sections, dimensions and probe budgets already exist ✅ |
| A4 (recommended) | So the new nav entry is reachable from ⌘K |

### 3.10 Complexity

**M** — 2–3 sessions. Largest risks are the extraction rules and prompt quality, not plumbing.

### 3.11 Acceptance criteria

- [ ] A resume with 3 projects produces **3** `project_profiles`, each with ≥1 claim per artefact
- [ ] The student can confirm, edit and correct every claim; `confirmed_at` is set only by them
- [ ] A `project` interview covers **every** confirmed project with **≥1 claimed artefact**
- [ ] **At least one claim is probed** (via the B3 mechanism, or a substantive follow-up in B2)
- [ ] **No question references a project that is not on the resume**
- [ ] Ownership is never asserted in a question or in feedback
- [ ] With `INTERVIEW_PLAN_ENABLED=false`, behaviour is **byte-identical** to today
- [ ] Migration applies cleanly on empty **and** populated databases
- [ ] `/dashboard/projects` renders correctly in **dark and light** themes

### 3.12 Required tests

| Test | Asserts |
| --- | --- |
| Extraction fixtures | 5+ real resume shapes → expected claims; unparseable projects skipped, not guessed |
| `test_project_not_in_resume_is_never_asked` | The strongest guard in the slice |
| `test_ownership_never_asserted` | No prompt or output marks a claim as owned without confirmation |
| `test_projects_tenant_isolated` | College A cannot read College B's profile (404) |
| `test_project_confirm_requires_student` | Only the owner can confirm |
| `test_plan_project_sections_use_confirmed_projects` | Project sections bind to confirmed profiles |
| Migration tests | Empty DB + populated DB upgrade |
| Authz | Auto-covered by `security/test_route_authz.py` for the three new routes |
| Vitest | `/dashboard/projects` renders cards, empty state and confirmation flow |

### 3.13 Out of scope (deliberately)

* No spoken/video project interview.
* No automatic "is this project real" verification.
* No change to the rubric or its weights.
* No redesign of any existing page.
* Adaptive claim-probing *intelligence* is **B3** — B2 only supplies the material.

---

## 4. End-of-slice report format

`AGENTS.md` §10, verbatim:

```
## Slice report: <slice name>
**Changed:** files and features, in a few lines
**Commands run and results:** (exact commands, pass/fail counts)
**Assumptions / ADRs:** list
**Known gaps or risks:** list (be honest)
**You verify:** the exact commands and clicks the user should try
**Next slice:** name
```

An ADR is required for: claim-extraction rules, the profile confirmation model, and the decision to
keep extraction deterministic rather than model-driven.

---

## 5. Stop rules that apply to this slice

Per `AGENTS.md` §4 and §13, **stop and ask** if:

* a real credential or API key becomes necessary (live Vertex AI verification, Judge0, Google STT),
* a decision changes product behaviour, pricing or privacy,
* a test fails twice and cannot be fixed honestly,
* the work starts needing a change to `AGENTS.md` itself.

For small technical choices: take the simplest option, write a short ADR, and list it under
"Assumptions".
