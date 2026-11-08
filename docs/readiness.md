# Readiness formula

**Version: `readiness-v2`.** Code: `backend/app/services/readiness.py`.

Readiness is a **coaching signal**, never a hiring prediction. It is composed from
separate, labelled components so a student can see what moved it and an officer never
sees a number they cannot explain.

## Formula

```
resume     = latest resume analysis score (0-100)
interview  = mean of the last 3 completed interview content scores, adjusted by
             + 0.05 x (latest - first) trend, clamped to 0-100
aptitude   = latest graded aptitude percentage
coding     = latest graded coding percentage

readiness = round( Σ(component × weight) / Σ(weight of present components) )
```

| Component | Weight | Notes |
| --- | --- | --- |
| `resume` | 0.25 | Latest analysis only; re-scoring replaces it |
| `interview` | 0.55 | Last three, so one bad day does not define the number |
| `aptitude` | 0.12 | Only when a graded attempt exists |
| `coding` | 0.08 | Only when a graded attempt exists |

When a component is absent it is dropped and the remaining weights are renormalised, so
a student with a resume and one interview is not punished for having no coding test yet.

## Exclusions

- Interviews with `integrity_level = low_confidence` do not count. The component list
  reports `integrity_excluded` so the number stays explainable.
- **Peer scores never count.** `human_scores.counts_toward_readiness` is `False` for
  peer rows and the readiness query never reads them.
- Mentor scores do not silently replace AI scores; they are shown separately.

## Versioning

Every stored value carries `formula_version`. `readiness_snapshots` keeps a history.
Changing a weight requires a new version string; never edit an old formula in place.

## Bands

| Score | Band |
| --- | --- |
| ≥ 85 | exceptional |
| ≥ 70 | interview-ready |
| ≥ 55 | building |
| ≥ 35 | warming-up |
| < 35 | starting |

The officer funnel's "Readiness 70+" stage, the student ring, the next-best-action card
and the roadmap readiness use the same function. There is exactly one definition.

## Why v1 changed

Phase 1 used `0.4 × resume + 0.6 × latest interview`. That meant a single bad interview
could drop a student by 30 points, and aptitude/coding results could not appear at all.
v2 uses the last three interviews and the trend, and adds the two assessment components.
