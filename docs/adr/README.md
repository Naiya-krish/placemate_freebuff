# Architecture Decision Records

Short, dated records of decisions that were not obvious. Format follows
`AGENTS.md` §4.5: **pick the simplest option, write a short ADR, list it under "Assumptions"**.

ADRs 001–010 predate this folder and live inline in `ARCHITECTURE.md` §8. They are not duplicated
here. This folder starts at 011.

| ADR | Title | Status |
| --- | --- | --- |
| [011](011-deterministic-interview-plan.md) | The interview plan is deterministic code, not a model call | Accepted |
| [012](012-per-section-probe-budget.md) | Probe budget is charged per section, not per interview | Accepted |
| [013](013-probe-does-not-consume-a-slot.md) | A follow-up does not consume a question slot | Accepted |
| [014](014-client-plan-preview-mirror.md) | The web app mirrors the focus spec for a pre-interview preview | Accepted |
| [015](015-scoring-on-the-queue.md) | Scoring runs on the ARQ queue, with an explicit local fallback | Accepted |
| [016](016-single-flag-source.md) | Feature flags have one source of truth | Accepted |
| [017](017-shared-nav-list.md) | Sidebar, mobile bar and command palette read one nav list | Accepted |
| [018](018-b2-migration-reconciliation.md) | A revision id names its slice: B3 keeps `c2d5f8b13e46`, B2 ships as `e4a9c1f7d2b8` | Accepted |
| [019](019-b3-audit-in-turns.md) | The B3 probe audit record lives in the interview turns, not a new table | Accepted |
| [020](020-b4-coaching-scores.md) | B4 per-question coaching lives in its own table, behind a quote rule | Accepted |

**To add an ADR:** copy the shape of the most recent one, number it next, and add a row above.
