# Security checklist

Walk this against the **code**, not intent. Record Pass / Fail / N/A with one line of
evidence. Reviews live in `docs/security-review-phase1.md` and
`docs/security-review-phase2.md`.

## 1. Secrets

- [ ] No secret in the repository or in git history (`make secret-scan`)
- [ ] `.env` is gitignored; only `.env.example` with placeholders is committed
- [ ] Production secrets come from a secret manager, never an image or repo
- [ ] No service-account key file in the repo, image or compose file
- [ ] The app refuses to start in production with a default or placeholder secret

## 2. Authentication

- [ ] Passwords hashed with a slow KDF (scrypt)
- [ ] Access tokens are short-lived and typed (`type=access`)
- [ ] Refresh tokens rotate on use and are revoked on reuse
- [ ] Refresh cookie is HttpOnly, Secure on https, SameSite=Strict, path-scoped
- [ ] Login errors are identical for unknown user and wrong password
- [ ] Login and register are rate limited
- [ ] Dev/demo login returns 404 in production
- [ ] Officer/admin accounts require MFA in production (currently P1, not enforced)

## 3. Authorisation

- [ ] A route-by-route test enumerates every route and rejects anonymous callers
- [ ] Student routes are student-only; staff routes require the right role
- [ ] Ownership checked on every user-owned resource
- [ ] Tenant isolation enforced in the data layer, not only the UI
- [ ] Cross-tenant probes return 404, not 403
- [ ] A feature flag that is off returns 404, not 403
- [ ] Mentors can only open reviews assigned to them

## 4. Input and uploads

- [ ] Every request body is validated by a Pydantic schema
- [ ] All queries are parameterised
- [ ] Upload allow-list plus magic-byte check
- [ ] Upload size enforced while reading
- [ ] Random storage names outside the web root
- [ ] Archive path traversal rejected (DOCX)
- [ ] Voice upload size and duration limits

## 5. AI input and output

- [ ] Untrusted content is fenced with a random boundary
- [ ] Forged delimiters are stripped
- [ ] Every model output is validated against a schema, with bounded retry
- [ ] Scores are recomputed server-side; free text is never a score
- [ ] Quoted evidence must be verbatim or it is dropped
- [ ] ≥15 adversarial documents cannot change a score
- [ ] Tailoring and the bridge builder cannot add a fact

## 6. Transport and headers

- [ ] Security headers on every response (nosniff, frame DENY, CSP, HSTS on https)
- [ ] CORS origins come from config and never include `*` in production
- [ ] CSRF origin check on cookie-authenticated endpoints
- [ ] API CSP is restrictive (`default-src 'none'`)

## 7. Logging and privacy

- [ ] No resume text, answers or transcripts in logs
- [ ] No PII sent to analytics or error tracking
- [ ] Consent ledger with purpose, version, grant and revoke time
- [ ] Revocation is immediate
- [ ] Data export and account deletion are complete
- [ ] Retention jobs run and are documented
- [ ] Audit log on sensitive reads
- [ ] No raw audio retained
- [ ] No clipboard, keystroke, webcam or screen data

## 8. Human mock interviews

- [ ] Mentors score blind; the AI score is absent from the review payload
- [ ] Human and AI scores stored separately and never merged
- [ ] Conflict rules block assignment
- [ ] Weekly cap respected
- [ ] Review link expires
- [ ] Unauthorised users cannot open a review
- [ ] Consent required before sharing resume/transcript
- [ ] Audit log written on every mentor view
- [ ] Peer scores excluded from readiness and analytics
- [ ] Peers from different colleges cannot match
- [ ] Blocked users cannot book each other
- [ ] Report reaches a moderation queue
- [ ] No recording without explicit per-session consent (off by default)

## 9. Voice, assessments and sandbox

- [ ] Raw audio deleted immediately after transcription (test)
- [ ] Voice requires consent
- [ ] Delivery metrics never affect the content score
- [ ] User code never runs in the API process
- [ ] Sandbox has no network, unprivileged user, CPU/memory/process/output/time limits
- [ ] Hidden test cases never exposed through any response
- [ ] Code runs are rate limited
- [ ] Server-side deadline cannot be bypassed from the client

## 10. Assessment integrity

- [ ] Practice mode records no signals
- [ ] Assessment mode shows a disclosure and records consent before the test
- [ ] Signals are metadata only (no clipboard contents)
- [ ] Flags never change a score by themselves
- [ ] A reviewer records every decision, audited
- [ ] Students can read and contest their own summary
- [ ] Accommodation setting disables chosen signals
- [ ] False-positive rate reported in the audit

## 11. Aggregation

- [ ] Small groups suppressed in the data layer (`MIN_GROUP_SIZE`)
- [ ] Complementary suppression hides a second cell
- [ ] Differencing guard blocks overlapping filters
- [ ] Exports use the same suppression as the API
- [ ] Individual data only with ledger consent

## 12. AI provider and cost

- [ ] Per-user monthly budget
- [ ] Per-college monthly budget
- [ ] Application-level hard daily spend cap
- [ ] 429/quota handled with backoff honouring `Retry-After`
- [ ] Circuit breaker opens after repeated failures
- [ ] No fabricated score on failure
- [ ] Model names pinned from config
- [ ] System guard forbids legal/medical/financial advice and abuse
