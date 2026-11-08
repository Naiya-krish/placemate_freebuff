# Phase 1 security review (Gate 1)

Walked against `SECURITY_CHECKLIST.md` sections 1-7 and 11-12 on the real code.
Every line was checked against the implementation, not against intent. Status
values: **Pass**, **Fail**, **N/A**.

## 1. Secrets and configuration

| Item | Status | Evidence |
| --- | --- | --- |
| No secret in the repo or git history | Pass | `.env` gitignored (`.gitignore`); `make secret-scan` (gitleaks) in CI; only `.env.example` committed |
| Secrets from environment, never code | Pass | `app/core/config.py` is the only reader; `Settings` uses `pydantic-settings` |
| Production refuses default/empty secrets | Pass | `production_violations()` + `assert_production_safe()`; `tests/phase2/test_launch_integrity.py` |
| Production refuses mock LLM | Pass | same guard; test asserts `"mock"` in violations |
| Production refuses demo login and seeded demo users | Pass | `DEMO_MODE` guard, plus `_production_startup_checks()` rejects `*@placemate.dev` accounts |
| Production refuses wildcard CORS, debug, http | Pass | `production_violations()` checks origins, `DEBUG`, `API_PUBLIC_URL` scheme |
| Rate limits use shared storage in production | Pass | guard rejects `memory://` in production |

## 2. Authentication

| Item | Status | Evidence |
| --- | --- | --- |
| Passwords hashed with a slow KDF | Pass | scrypt (`app/core/security.py`) |
| Short-lived access tokens | Pass | 15 minutes, HS256, `type=access` claim |
| Refresh rotation with reuse protection | Pass | `refresh_tokens` rows revoked on use (`auth.py::refresh`) |
| Refresh cookie HttpOnly + Secure + SameSite | Pass | `_set_refresh_cookie` (Secure when the public URL is https) |
| Dev login disabled in production | Pass | `demo_login` returns 404 without `DEMO_MODE`; production guard rejects `DEMO_MODE` |
| Identical error for unknown user and bad password | Pass | `login` returns one `invalid_credentials` error |
| Rate limit on login and register | Pass | `@limiter.limit(settings.rate_limit_auth)` |
| Admin/officer strong login in production | **Partial** | `require_admin_mfa_in_production` flag and `mfa_secret` column exist; TOTP enrolment UI is not built. P1 |

## 3. Authorisation

| Item | Status | Evidence |
| --- | --- | --- |
| Every route is authenticated | Pass | `tests/security/test_route_authz.py` enumerates 171 route/method pairs; anonymous callers never get 200/201 |
| Role checks on staff routes | Pass | same test asserts students get 403/404 on `/officer`, `/admin`, `/mentor` |
| Ownership checks on owned resources | Pass | `get_owned_interview`, `repo.get_or_404` + `user_id` comparison on resumes |
| Tenant isolation in the data layer | Pass | `TenantRepository` rejects models without `college_id`; cross-tenant reads return 404 |
| Feature-flag-off routes return 404 not 403 | Pass | `require_flag`; test `test_feature_flags_return_404_when_off` |
| Mentor cannot read a review not assigned to them | Pass | `_assert_accessible`; `test_unassigned_mentor_cannot_open_review` |

## 4. Input validation and uploads

| Item | Status | Evidence |
| --- | --- | --- |
| Every request validated by a schema | Pass | Pydantic models on every route (`app/schemas/*`) |
| Parameterised queries only | Pass | SQLAlchemy ORM everywhere; the single raw query (`retrieve_questions`) binds parameters |
| Upload type allow-list + magic bytes | Pass | `validate_upload` (extension, declared MIME, `%PDF-`, DOCX zip structure) |
| Upload size limit enforced while reading | Pass | `MAX_UPLOAD_MB`; `PayloadTooLargeError` |
| Random file names, outside the web root | Pass | key `college/user/uuid.ext` in object storage |
| DOCX path traversal rejected | Pass | `validate_upload` rejects names starting with `/` or containing `..` |
| Voice upload size and duration limits | Pass | 8 MB and 300 s in `voice.py` |

## 5. Untrusted model input and output

| Item | Status | Evidence |
| --- | --- | --- |
| Resume, answers and transcripts fenced | Pass | `fence_untrusted` with a random boundary |
| Fake delimiters stripped | Pass | `sanitize_text` removes forged closing tags |
| Output validated against Pydantic schemas | Pass | `LLMClient.structured` validates and retries |
| Never trust free text for a score | Pass | the overall score is recomputed server-side from medians |
| Invented evidence dropped | Pass | `quote_is_verbatim` + `_check_evidence`; `test_verbatim_quote_check` |
| ≥15 adversarial documents cannot change scoring | Pass | `tests/security/injection/` (15 resumes, 8 answers) |
| Tailoring never adds a fact | Pass | `check_suggestion_evidence`; 4 adversarial rewrite cases |

## 6. Transport, headers and CORS

| Item | Status | Evidence |
| --- | --- | --- |
| Security headers on every response | Pass | `SecurityHeadersMiddleware` (nosniff, DENY framing, CSP, HSTS on https) |
| Strict CORS from config | Pass | `allow_origins=settings.allowed_origins`; production guard rejects `*` |
| CSRF protection for cookie endpoints | Pass | `assert_same_origin` on refresh; refresh cookie is `SameSite=Strict` and path-scoped |
| CSP is restrictive for the API | Pass | `default-src 'none'` |

## 7. Logging, PII and privacy

| Item | Status | Evidence |
| --- | --- | --- |
| No resume text, answers or transcripts in logs | Pass | `RequestContextMiddleware` logs method/path/status only; `audit._scrub` redacts private keys |
| No PII to analytics or error tracking | Pass | `analytics_events.SAFE_PROP_KEYS` allow-list; Sentry `send_default_pii=False` |
| Consent ledger with purpose, version, grant and revoke | Pass | `consent_records`; `consent.record` / `consent.revoke` |
| Revocation takes effect immediately | Pass | read paths query the ledger (`is_granted`, `college_visibility`); test asserts immediate denial |
| Data export and account deletion | Pass | `privacy.export_user_data`, `privacy.delete_user_data`, `DELETE /account` |
| Retention jobs | Pass | `privacy.RETENTION_DAYS`, worker `retention_sweep` |
| Audit log on sensitive reads | Pass | `audit.log` on mentor views, officer exports, disputes, decisions |
| No raw audio retained | Pass | transcription is in memory; test asserts the audio directory is unchanged |
| No clipboard, keystroke, webcam or screen data | Pass | `ALLOWED_SIGNALS` / `CLIENT_SIGNALS` allow-lists; tests assert only metadata |

## 11. Aggregation and consent

| Item | Status | Evidence |
| --- | --- | --- |
| Small groups suppressed | Pass | `aggregation.suppress_rows` with `MIN_GROUP_SIZE` |
| Complementary suppression | Pass | second cell hidden when only one was primary-suppressed |
| Differencing guard | Pass | `aggregation.differencing_safe` |
| Officer individual data only on opt-in | Pass | `/officer/student/{id}` returns 404 without ledger consent |
| Peer scores excluded from readiness | Pass | `HumanScore.counts_toward_readiness=False`; readiness filters `low_confidence` and never reads peer rows |
| Human and AI scores never merged | Pass | separate tables; mentor payload has no AI score; test asserts the interview score is unchanged |

## 12. AI safety and cost

| Item | Status | Evidence |
| --- | --- | --- |
| Per-user monthly budget | Pass | `cost.assert_budget`, 402 response |
| Per-college monthly budget | Pass | `cost.assert_budget` checks the college cap |
| Application-level daily spend cap | Pass | `cost.assert_daily_cap` |
| 429 / quota handling with backoff | Pass | `llm/resilience.py` exponential backoff honouring `Retry-After` |
| Circuit breaker | Pass | `CircuitBreaker` per provider; friendly "AI is busy" |
| No fake score on failure | Pass | `scoring_status=scoring_failed`, retry job, no number invented |
| Model names pinned from config | Pass | `LLM_MODEL_CHEAP`, `LLM_MODEL_SCORING`; never hard-coded |
| Output safety | Pass | system guard forbids legal/medical/financial advice and abuse |

## Open findings

| ID | Severity | Finding | Plan |
| --- | --- | --- | --- |
| P1-1 | P1 | Officer/admin MFA (TOTP) is scaffolded but not enforced in production | Build the enrolment screen and make `require_admin_mfa_in_production` blocking in L5 |
| P1-2 | P1 | Docker image scan (Trivy) runs only when Docker is available in CI | Keep the job non-blocking on forks; enable on the private repo |
| P2-1 | P2 | Legal pages are marked DRAFT | Legal review before public launch |

No P0 findings remain open. The route enumeration test is the strongest guard:
a new route without an auth dependency fails CI.
