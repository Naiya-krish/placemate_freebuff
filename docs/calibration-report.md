# Calibration report

_Generated 2026-11-08._ Anonymised: interview ids only.

Target weighted kappa per criterion: **0.6**

| Criterion | n | AI mean | Human mean | Bias (H-A) | Weighted kappa | 95% CI | Rank corr |
| --- | --- | --- | --- | --- | --- | --- | --- |

## Mentor-to-mentor agreement (the ceiling)

- Double-scored pairs: 0
- Mean absolute difference: None
- Agreement: None

## Gate

- Mean kappa across criteria: **0.0**
- Passes threshold on every criterion: **False**

Set `CALIBRATION_PASSED=true` (and restart) only when this table meets the target
on a frozen, held-out set, and only after a second mentor has reviewed a sample.

### What to do when kappa is low

1. Revise rubric wording and anchors with mentors.
2. Re-test on the held-out set, never on the tuning set.
3. If one criterion is consistently biased, check the prompt for that criterion.
