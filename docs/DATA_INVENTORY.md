# Data inventory

What we store, why, where, and for how long. Kept in sync with
`backend/app/services/privacy.py::RETENTION_DAYS`.

> **Status:** draft for the institution and legal review. The data-fiduciary decision
> (college vs platform) and provider terms are **to be confirmed with the institution**.

## Personal data we hold

| Data | Why | Where | Retention |
| --- | --- | --- | --- |
| Name, email, role, branch, target role | Account and personalisation | `users` | Until account deletion |
| Password hash (scrypt) | Sign-in | `users.hashed_password` | Until account deletion |
| Google subject id, avatar URL | Google sign-in | `users.google_sub`, `avatar_url` | Until account deletion |
| Date of birth (optional) | Age gate (<18 needs guardian consent) | `users.date_of_birth` | Until account deletion |
| Consent decisions (purpose, version, grant/revoke time) | DPDP evidence | `consent_records` | Until account deletion + audit |
| Resume file and extracted text | Scoring, tailoring, interviews | Object storage + `resumes` | 365 days |
| Parsed resume structure | Interview grounding | `resumes.parsed_data` | 365 days |
| Resume score and suggestions | Feedback history | `resume_analyses` | 730 days |
| Interview transcript | Scoring, feedback, review | `interview_turns` | 365 days |
| Interview scores, samples, evidence | Explainability, calibration | `interview_scores` | 730 days |
| Usage (tokens, cost) | Budget enforcement | `usage_events` | 730 days |
| Integrity signal metadata | Confidence labelling | `integrity_signals` | 90 days |
| Mentor/human scores and comments | Separate, blind review | `human_scores`, `review_requests` | 730 days |
| Roadmap plan and progress | Coaching | `roadmap_plans`, `roadmap_tasks` | Until account deletion |
| Placement outcome (opt-in) | College outcome reporting | `placement_outcomes` | Until account deletion |
| Audit log (action + ids only) | Security | `audit_logs` | 730 days |
| Pseudonymous analytics events | Funnel counts | `analytics_events` | 730 days |

**Never stored:** raw audio (deleted immediately after transcription), clipboard
contents, keystrokes, webcam frames, screen recordings, resume text or answers inside
analytics or error tracking.

## Third parties

| Processor | Purpose | Data | Terms |
| --- | --- | --- | --- |
| Google Cloud — Vertex AI / Gemini | Parsing, question generation, scoring | Resume text, transcript (sent as untrusted data) | To be confirmed with the institution; check whether prompts are retained and the region |
| Google Cloud Storage | Resume files | Uploaded PDF/DOCX | Bucket private; lifecycle matches retention |
| Google Cloud Speech-to-Text / Text-to-Speech *(optional)* | Voice | Short audio, deleted after transcription | To be confirmed |
| Sentry *(optional)* | Error tracking | No personal data (`send_default_pii=False`, scrubbing on) | Configure scrubbing before enabling |
| PostHog *(optional)* | Pseudonymous funnel counts | Pseudonymous id only | Check hosting region |
| SMTP provider *(optional)* | Session reminders, invites | Email address, session time | To be confirmed |

## Region

Recommended: India (`asia-south1` Mumbai or `asia-south2` Delhi) for Vertex AI, storage
and the database. **Check that the chosen Gemini model is available there.** If it is not,
document the cross-border processing for legal review before launch (ADR required).

## Deletion

`DELETE /account` removes the user row (cascades remove resumes, analyses, interviews,
turns, scores, usage, consents, roadmap, assessments), deletes storage objects first, and
removes the pseudonymous analytics id. Backups age out within 30 days.

## Export

`GET /privacy/export` returns every stored item as JSON plus the retention policy.

## Logging

Structured logs contain method, path, status and ids only. `audit._scrub` redacts keys
named `email`, `name`, `answer`, `transcript`, `resume_text`, `content`, `phone`,
`password`, `token`.
