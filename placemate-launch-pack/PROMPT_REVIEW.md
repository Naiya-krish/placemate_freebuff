# Review of the Earlier Prompts

You asked me to check whether the earlier prompts were the best. They were good outlines but not the best way to get a working product. Here is what was weak and what the new pack does instead.

## What was wrong

| # | Weakness in the earlier prompts | Why it hurts | Fix in this pack |
|---|---|---|---|
| 1 | Phase 1 was one giant prompt | Tools run out of context, skip items, or finish half-built | Phase 1 is split into slices 1A-1G with their own tests |
| 2 | Rules were repeated inside every prompt | Long prompts, drift between phases, rules forgotten | One permanent `AGENTS.md` / `CLAUDE.md` holds the rules |
| 3 | "If ambiguous, choose the simplest and continue" | The tool can silently make big decisions | Small decisions go in an ADR; big or blocked ones make it **stop and ask** |
| 4 | No proof-of-work required | Tools often say "done" without running anything | Every slice ends with a report that includes test output and a "You verify" list |
| 5 | Security was left mostly to Phase 4 | Weak habits get built in early and are costly to fix | Baseline security (secret scan, dependency scan, upload checks, injection tests) is in Phase 1; Phase 4 deepens it |
| 6 | Real AI services were assumed from the start | You can't test without paid keys, and results vary | Every external service has a **mock provider** first |
| 7 | Phase 2 mixed six large features | Highest chance of a broken half-build | Phase 2 is 8 slices, ordered by risk: cheap and valuable first, voice later |
| 8 | Human mock interviews were missing | The hybrid model, which gives trust and calibration data, was not built | New slice 2C covers peer rounds, mentor review, live sessions, blind scoring and safety |
| 9 | Human and AI scores could be mixed | Contaminates the scoring-validity result in your paper | Rules require separate fields and blind human scoring |
| 10 | No seed data or demo path | Hard to judge progress | Each slice names demo data and a click-through to check |
| 11 | No performance or accessibility baseline | Problems appear late | Basic budgets and accessibility checks are in Phase 1 |
| 12 | Phase 4 listed "do everything" | Too broad for one run | Phase 4 is split into 6 slices |
| 13 | Prompts didn't say what to do when credentials are missing | The tool may invent fake keys or fail silently | Rule: stop and list exactly what you must create |
| 14 | No instruction on scope control | Tools add features you didn't ask for | Rule: new ideas go to `docs/BACKLOG.md`, not into code |

## What stayed the same

- The product scope, branch tracks, rubric and privacy-first design.
- The phase order: MVP, depth, scale, hardening.
- The requirement that all project files live inside the `placemate/` folder.

## Your pasted Phase 2 prompt

It was sound, but it:

- had no human mock interviews,
- put voice, languages, tracks, tests and GD in one run,
- had no per-slice tests, "You verify" steps or stop rules.

All of that is fixed in `02_PHASE2_DEPTH.md`. Your original content is preserved, just reorganised into slices.

## Honest limit

Even the best prompts do not guarantee a bug-free build. They raise the odds of a working result by keeping each step small, tested and verifiable. You still need to run the app, read the code you will defend, and fix what fails.
