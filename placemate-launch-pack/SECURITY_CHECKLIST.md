# PlaceMate: Security Checklist

Place this file in the project root as `SECURITY_CHECKLIST.md`. Review it at the end of every phase and fully before any real student uses the system.

**Priority:** P0 = must fix before launch · P1 = fix before pilot ends · P2 = fix soon after.
**How to verify:** each item says what to check. Record the result and date. A ticked box without evidence does not count.

| Field | Value |
|---|---|
| Reviewer | |
| Date | |
| Version or commit | |
| Phase reviewed | |

---

## 1. Secrets and configuration

- [ ] **P0** No real secret exists in the repo or its Git history. Verify: run a secret scanner (for example gitleaks) over full history
- [ ] **P0** `.env` is in `.gitignore`; only `.env.example` with placeholders is committed
- [ ] **P0** Production secrets live in the host's secret manager, not in files or images
- [ ] **P0** JWT and session secrets are long and random, different per environment
- [ ] **P1** Secrets rotated on a schedule and after any suspected leak; rotation steps written in the runbook
- [ ] **P1** The app refuses to start in production with default or empty secrets
- [ ] **P1** Debug mode and API docs are off or protected in production
- [ ] **P2** Separate credentials for development, staging and production

## 2. Authentication and sessions

- [ ] **P0** Login uses a trusted provider (Google, college email, or a vetted auth library); no home-made password storage
- [ ] **P0** If passwords exist: hashed with Argon2 or bcrypt, never logged
- [ ] **P0** Tokens are short-lived; refresh tokens are rotated and revocable
- [ ] **P0** Cookies are `HttpOnly`, `Secure`, `SameSite` set correctly
- [ ] **P1** Login and password-reset endpoints are rate limited; lockout or slow-down after repeated failures
- [ ] **P1** Logout invalidates the session on the server
- [ ] **P1** Email verification before sensitive actions
- [ ] **P2** Optional 2FA for officers and admins

## 3. Authorization and tenant isolation

- [ ] **P0** Every API route checks the caller's role and ownership; a route-by-route access test exists
- [ ] **P0** Tenant isolation enforced in the data layer (queries scoped by college), not only in the UI
- [ ] **P0** Cross-tenant test: user from College A requesting College B ids always gets 403 or 404
- [ ] **P0** Students can read only their own resumes, interviews and scores
- [ ] **P0** Officers see aggregates only unless the student has opted in (consent ledger checked)
- [ ] **P0** Admin actions are separate and logged
- [ ] **P1** IDs in URLs are unguessable (UUIDs) and still permission-checked
- [ ] **P1** Recruiter module cannot reach practice scores, transcripts or raw resumes (automated test)

## 4. Input validation and file uploads

- [ ] **P0** All request bodies validated with schemas; unknown fields rejected
- [ ] **P0** Only parameterised queries; no string-built SQL
- [ ] **P0** Uploads: allowed types only (PDF, DOCX), real content type checked by magic bytes, size limit enforced
- [ ] **P0** Uploaded files are stored outside the web root with random names; never executed
- [ ] **P1** Resume parsing runs with time and memory limits (protect against zip bombs and malicious PDFs)
- [ ] **P1** Output encoding on every page; no unsafe HTML rendering of resume text
- [ ] **P1** Server never fetches user-supplied URLs (or uses an allow-list) to prevent SSRF
- [ ] **P2** Antivirus scan on uploads

## 5. AI-specific security

- [ ] **P0** Resume and answer text is treated as untrusted data and wrapped in clear delimiters
- [ ] **P0** Untrusted text can never change system or scoring instructions
- [ ] **P0** Model output is validated against a schema; invalid output is rejected, not trusted
- [ ] **P0** Prompt-injection test suite exists and passes (hidden text, "ignore instructions", markup, role-play, fake scores)
- [ ] **P0** The model has no tools or data access it does not need; it cannot read other users' data
- [ ] **P1** Per-user and per-college token budgets stop runaway cost
- [ ] **P1** Tailoring tool cannot invent experience; unsupported claims are flagged (test exists)
- [ ] **P1** Prompts and rubric versions are stored and changes are reviewed
- [ ] **P1** Calibration regression test blocks model or prompt changes that hurt agreement
- [ ] **P1** No student personal data is sent to the model beyond what the task needs
- [ ] **P2** LLM provider terms checked for data retention and training use

## 6. Privacy and data protection (DPDP-aligned)

- [ ] **P0** Clear consent at sign-up; separate consent for sharing individual results with a college
- [ ] **P0** Consent ledger with timestamps, versions and revocation
- [ ] **P0** Account and data deletion endpoint works and is tested
- [ ] **P0** Raw audio deleted right after transcription; a test proves no audio file remains
- [ ] **P0** No PII, secrets or full transcripts in application logs
- [ ] **P1** Data inventory written: what is stored, why, where, how long
- [ ] **P1** Retention jobs delete expired data automatically
- [ ] **P1** Data export endpoint for the student's own data
- [ ] **P1** Access to personal data by staff is logged
- [ ] **P1** Backups follow the same retention and deletion policy
- [ ] **P1** **(You)** Privacy policy and terms reviewed by a lawyer
- [ ] **P2** Data processing agreements signed with each college and vendor

## 7. Web and API protections

- [ ] **P0** HTTPS everywhere; HTTP redirects to HTTPS; HSTS enabled
- [ ] **P0** CORS allows only your own frontend origins
- [ ] **P0** CSRF protection where cookies are used
- [ ] **P1** Security headers set (Content-Security-Policy, X-Content-Type-Options, frame protection, Referrer-Policy)
- [ ] **P1** Rate limiting on all public routes, stricter on login, upload and AI endpoints
- [ ] **P1** WebSocket connections authenticated and authorised per interview; message size and rate limits
- [ ] **P1** Error messages do not leak stack traces, queries or file paths
- [ ] **P1** API keys for colleges are scoped, hashed in storage, revocable and rate limited
- [ ] **P2** Pagination limits on all list endpoints

## 8. Code execution sandbox (Phase 2 onward)

- [ ] **P0** User code never runs in the API process
- [ ] **P0** Sandbox has no network access, no access to secrets, and runs as an unprivileged user
- [ ] **P0** CPU, memory, process count, output size and time limits enforced
- [ ] **P0** Escape tests exist (fork bomb, file reads outside the sandbox, network calls, infinite loops)
- [ ] **P1** Sandbox is on separate infrastructure or a separate container network from the database

## 9. Voice features (Phase 2 onward)

- [ ] **P0** Microphone access only after clear permission; recording visibly indicated
- [ ] **P1** Audio upload size and duration limits
- [ ] **P1** Speech provider terms checked; audio not retained by the provider where avoidable
- [ ] **P1** Content score uses transcript only; accent does not lower the score (fairness report current)

## 10. Payments and billing (Phase 3 onward)

- [ ] **P0** No card data stored; payment handled by a provider
- [ ] **P0** Webhooks verified by signature and protected against replay
- [ ] **P1** Plan limits enforced on the server, not only in the UI
- [ ] **P1** Invoices and usage records protected by tenant isolation

## 11. Infrastructure, containers and dependencies

- [ ] **P0** Database and Redis are not exposed to the public internet
- [ ] **P0** Services run as non-root with minimal permissions
- [ ] **P0** Storage buckets are private; files served via short-lived signed URLs
- [ ] **P1** Dependency scanning in CI (Python and JavaScript); build fails on high severity
- [ ] **P1** Container image scanning in CI
- [ ] **P1** Static analysis (SAST) in CI
- [ ] **P1** Lock files committed; dependencies pinned
- [ ] **P1** Branch protection and required review before merging to main
- [ ] **P2** Infrastructure defined as code and reviewed

## 12. Logging, monitoring and response

- [ ] **P1** Structured logs with correlation IDs and PII redaction
- [ ] **P1** Alerts for error spikes, failed logins, scoring failures, cost spikes and queue backlog
- [ ] **P1** Audit log for admin actions, consent changes and data access
- [ ] **P1** `INCIDENT_RESPONSE.md` written: severity levels, who to contact, breach notification steps
- [ ] **P1** Backups automated and a restore drill completed and dated
- [ ] **P2** Status page for users

## 13. Fairness and trust (security of outcomes)

- [ ] **P1** Rubric is visible to students; feedback cites the transcript
- [ ] **P1** Disputed or high-variance scores can be reviewed by a human mentor
- [ ] **P1** Fairness audit by branch, language and accent reported each semester
- [ ] **P1** Score used for practice guidance only, never presented as a hiring decision

---

## Pre-launch gate (all must be true)

- [ ] No open P0 items
- [ ] No open P1 items without a written, dated plan
- [ ] Secret scan, dependency scan and container scan all clean
- [ ] Cross-tenant and recruiter-isolation tests pass
- [ ] Prompt-injection suite passes
- [ ] Restore drill completed
- [ ] Privacy policy and consent reviewed
- [ ] Incident response document ready

| Sign-off | Name | Date |
|---|---|---|
| Developer | | |
| Reviewer or mentor | | |

## Findings log

| # | Item | Priority | Finding | Fix | Owner | Date closed |
|---|---|---|---|---|---|---|
| 1 | | | | | | |
