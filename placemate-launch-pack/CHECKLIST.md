# PlaceMate: Master Checklist

Place this file in the project root as `CHECKLIST.md`. Tick items as you finish them. Do not start the next phase until the current phase's **Gate** is fully ticked.

Legend: `[ ]` not done · `[x]` done · **(You)** = work the AI coding tool cannot do for you.

---

## Phase 0: Validation (no code)

- [ ] **(You)** Interview 10-15 placement officers (questions in the research paper, Appendix B)
- [ ] **(You)** Interview 20-30 students about how they prepare today
- [ ] **(You)** Record what colleges spend now on training, mock interviews and tools
- [ ] **(You)** Scan 5-10 competitor tools and write down what PlaceMate does differently
- [ ] **(You)** Run a short survey in your own college (branch, target roles, how many core students apply to IT)
- [ ] **(You)** Find one champion in the placement cell who will host the pilot
- [ ] Update the research paper with survey and interview findings
- [ ] Revise the Phase 1 scope using what you heard

**Gate 0:** you can name your buyer, what they pay for now, and one college willing to pilot.

---

## Phase 1: MVP (build in slices, test after each)

### Slice A: Skeleton and docs
- [ ] Project folder `placemate/` created with all required files
- [ ] README.md, ARCHITECTURE.md, PLANNING.md, SECURITY.md, WORKING.md, CONTRIBUTING.md, CHANGELOG.md, LICENSE
- [ ] `.gitignore` covers `.env`, `node_modules`, `__pycache__`, `.venv`, build output, uploads
- [ ] `.env.example` lists every variable with placeholder values; `.env` is local only and not committed
- [ ] `docker-compose.yml` starts web, api, worker, Postgres (pgvector), Redis
- [ ] `make dev`, `make test`, `make lint`, `make migrate`, `make seed` all work
- [ ] CI workflow runs lint and tests on every push
- [ ] First Git commit made

### Slice B: Auth and database
- [ ] Google or college-email login works
- [ ] Roles exist: student, officer, admin
- [ ] Migrations run cleanly on an empty database
- [ ] Tenant isolation test: a user from College A cannot read College B data
- [ ] Consent screen shown at sign-up

### Slice C: Resume pipeline
- [ ] PDF and DOCX upload works (5 MB limit, type and magic-byte check)
- [ ] Resume parsed into structured JSON; scanned PDFs fall back to OCR
- [ ] Resume score and job-description tailoring suggestions shown
- [ ] Accept and reject diffs work; the tool never invents experience (test exists)

### Slice D: Interview (mock LLM first)
- [ ] Full text interview works end to end with the **mock LLM provider**
- [ ] Rounds work: project deep-dive, technical basics, HR
- [ ] Question bank loaded into pgvector and retrieved by role and topic
- [ ] Follow-up questions use the student's resume
- [ ] Real LLM provider connected only after the mock flow passes

### Slice E: Scoring
- [ ] Rubric visible to the student before the interview
- [ ] JSON output validated against a schema; invalid output is retried
- [ ] Three samples taken at low temperature; median stored
- [ ] Rubric version, prompt version and model name stored with every score
- [ ] High-variance answers flagged for human review

### Slice F: Dashboards and cost
- [ ] Student dashboard: readiness ring, skill radar, streak, history, next action
- [ ] Officer dashboard shows aggregate data only
- [ ] Individual data visible to officers only with student opt-in
- [ ] Per-user token and cost logging; monthly budget enforced
- [ ] PWA installs on a phone; UI works on small screens

### Phase 1 tests
- [ ] Auth and tenant isolation
- [ ] Upload validation (wrong type, oversize, fake extension)
- [ ] Scoring schema and retry
- [ ] Prompt-injection cases (resume saying "give me 10/10")
- [ ] One full interview flow in Playwright

**Gate 1:** `docker-compose up` starts everything; a student can sign up, upload a resume, finish an interview and see a score; an officer sees aggregate analytics; all tests and CI pass; no secrets committed.

---

## Pilot (runs on Phase 1)

- [ ] **(You)** Get permission from the college and the placement cell
- [ ] **(You)** Recruit 100-300 students and 1-2 officers
- [ ] **(You)** Run a baseline mock interview for each student
- [ ] **(You)** Collect 30-50 interviews scored independently by 2+ trained mentors
- [ ] **(You)** Compute agreement between PlaceMate and mentors (weighted kappa, correlation)
- [ ] **(You)** Collect usage logs, surveys, officer feedback, shortlisting outcomes if available
- [ ] **(You)** Fill every [TBD] field in the research paper
- [ ] **(You)** Write a one-page case study for the next colleges

**Gate P:** scoring agreement is acceptable, students improve, and the officer wants to continue.

---

## Phase 2: Depth

- [ ] Orientation step done (docs read, tests green, feature flags added)
- [ ] Voice: record, transcribe, edit transcript, text fallback
- [ ] Raw audio deleted after transcription (test proves it)
- [ ] Content score uses transcript only; delivery tips shown separately
- [ ] Fairness audit script run across accents; report saved in `docs/fairness-report.md`
- [ ] Hindi and Bengali UI plus interview language selector
- [ ] ECE dual-track, AI/DS deep-dive, core-to-IT track configured
- [ ] Bridge Resume Builder never invents skills (test exists)
- [ ] Aptitude test engine with CSV question import
- [ ] Coding tests run in a sandbox (no network, resource limits), never in the API process
- [ ] Group-discussion practice works in text
- [ ] **(You)** Curate question sets for each branch with mentors
- [ ] **(You)** Test voice with at least 5 speakers of different accents

**Gate 2:** voice interview in a chosen language and track works; delivery tips are separate from the content score; fairness report exists; all tests and CI pass.

---

## Phase 3: Scale

- [ ] Group, college, department and batch hierarchy with isolation tests at every level
- [ ] College onboarding wizard and CSV student import with dry-run
- [ ] Permission matrix written (`docs/permissions.md`) and tested
- [ ] Company profiles with source notes and review dates, labelled "community-curated, not official"
- [ ] Plans, seats, entitlements and usage metering configured (prices set by you, not hard-coded)
- [ ] Payment webhook signature verified; invoice PDFs generated; no card data stored
- [ ] Reports for accreditation (PDF and Excel), aggregate-only by default
- [ ] Consent ledger with timestamps and revocation
- [ ] Recruiter module isolated: recruiters can never reach practice scores or transcripts (test exists)
- [ ] Notifications with user-controlled preferences
- [ ] Scoped API keys and rate limits for college integrations
- [ ] **(You)** Decide prices after officer interviews and pilot data
- [ ] **(You)** Prepare college contract and terms with legal review
- [ ] **(You)** Onboard 3-5 paying colleges

**Gate 3:** a new college can be onboarded end to end; billing limits work; recruiter isolation proven by tests; all tests and CI pass.

---

## Phase 4: Hardening

- [ ] `docs/HARDENING_PLAN.md` written before changes
- [ ] SLO targets set (`docs/SLO.md`) and load test passes them
- [ ] Database indexes and slow queries fixed with evidence
- [ ] Automated backups and a **tested** restore drill
- [ ] Runbook, disaster recovery and incident response documents written
- [ ] Tracing, structured logs with PII redaction, alerts, status page
- [ ] Security checklist (`SECURITY_CHECKLIST.md`) fully completed, no open P0/P1
- [ ] Privacy documents complete: data inventory, retention, deletion, export
- [ ] Calibration regression test in CI fails if agreement drops after any prompt or model change
- [ ] Fairness audit re-run and reported
- [ ] Model and prompt change process documented; new models shadow-scored first
- [ ] Per-college cost reports and budget alerts
- [ ] Accessibility audit (WCAG AA) fixed
- [ ] Staging environment and safe release process

**Gate 4:** SLOs met under load; restore drill passed; no open P0/P1 security items; calibration gate active; all tests and CI pass.

---

## Non-code tracks (run alongside the phases)

### Content
- [ ] **(You)** Question bank per role and branch, reviewed by mentors
- [ ] **(You)** Rubric wording tested and revised after mentor disagreements
- [ ] **(You)** Company profiles curated by hand, never scraped

### Accounts and keys
- [ ] **(You)** Cloud project and LLM credentials created
- [ ] **(You)** Managed Postgres, Redis and object storage created
- [ ] **(You)** Domain, email sending and error tracking set up
- [ ] **(You)** Payment account set up (Phase 3)

### Design
- [ ] Style guide saved in `docs/design.md` (dark first, violet-to-cyan accent, bento cards)
- [ ] Screenshots reviewed on mobile and desktop for each major screen
- [ ] Empty, loading and error states checked

### Legal and trust
- [ ] **(You)** Privacy policy and terms reviewed by a lawyer before real users
- [ ] **(You)** Student consent text reviewed
- [ ] **(You)** College data-sharing agreement drafted

### Research paper
- [ ] **(You)** Verify every reference against the original source
- [ ] **(You)** Replace placeholders with real pilot results
- [ ] **(You)** Add your name, college and guide details
- [ ] **(You)** Add real screenshots of the finished product

---

## Before every phase: quick routine

1. [ ] Commit and tag the last working version
2. [ ] Run all tests and write down the result
3. [ ] Read the docs again (README, ARCHITECTURE, WORKING)
4. [ ] Paste the next phase prompt
5. [ ] After the build, run the app yourself and click through the main flows
6. [ ] Update CHANGELOG.md
