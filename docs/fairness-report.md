# Fairness report

_Generated 2026-11-08 with provider `mock` on 5 labelled samples._

> This report is a tool for mentors and reviewers. It must be re-run on
> consented pilot data before any claim about fairness is published.

## Mean content score by group

| Group key | Value | Mean score |
| --- | --- | --- |
| language | bn | 60.0 |
| language | en | 53.8 |
| language | hi | 50.0 |
| register | formal | 52.9 |
| register | hinglish | 60.0 |
| accent | bengali-english | 60.0 |
| accent | indian-english | 56.7 |
| accent | neutral | 41.5 |
| branch | CSE | 60.0 |
| branch | ECE | 60.0 |
| branch | IT | 50.0 |
| branch | MECH | 41.5 |

## Human-label check (higher label should score higher)

| Human label | Mean score |
| --- | --- |
| adequate | 41.5 |
| strong | 57.5 |

## Checks

- Length bias (Pearson r between words and score): 0.734
- Technical criterion, mixed/regional answers: 56.7
- Technical criterion, formal English: 50.0
- Settings: {"scoring_samples": 3, "model_cheap": "gemini-2.0-flash-001", "model_scoring": "gemini-2.5-pro", "rubric_version": "v2", "round": "technical"}

## How to read this

- A **length bias** above 0.4 means longer answers score higher regardless of quality.
- A **technical gap** above 10 points between equal-quality regional and English
  answers is a fairness bug: check the prompt for language-biased wording.
- Synthetic fixtures prove the tooling works. They are **not** evidence that the
  live model is fair; run this on consented pilot interviews.
