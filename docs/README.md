# docs: where everything is

Consolidated on **2026-11-25** from every design, plan, review and status document since the
project began. Start with the four files below; everything they were built from is in
`archive/`, unchanged except for links.

## The four records (read in this order)

| File | What it holds | Look here for |
|---|---|---|
| [PLANS.md](PLANS.md) | every plan from the build phases to today (P1-P20), each item with its status; the open items in one list | what was planned, what was done, what is left, **the current plan** (its last section) |
| [DECISIONS.md](DECISIONS.md) | every recorded decision: date, who (the human, a rule, the work), why, and whether it still holds | why something is the way it is; what not to try again |
| [MEASUREMENTS.md](MEASUREMENTS.md) | the ticket sets, the criteria and instruments; what was wrong with them and how it was fixed; every run and check with its numbers and reading | a number, a run, what a criterion means |
| [DESIGN.md](DESIGN.md) | the original design; every design tried since, by stage, with its fate; how the direction changed; the design today and its switches | how the tool works, what exists and what is on |

Working rules (method, privacy, runs) stay in `../CLAUDE.md`. The build log of phases 0-8 and
the work to 2026-10-27 stays in `../PROJECT_STATUS.md`. Usage is in `../README.md`.

## How-to documents (current)

| File | What |
|---|---|
| [commands.md](commands.md) | the CLI commands |
| [container-setup.md](container-setup.md) | the workbench container |
| [integration-brief.md](integration-brief.md), [porting-checklist.md](porting-checklist.md) | connecting the tool to a real suite |
| [golden-ticket-criteria.md](golden-ticket-criteria.md) | checking a candidate ticket for the training, validation and blind sets |
| [blind-try-rubric.md](blind-try-rubric.md) | how the blind try is judged |
| [research-findings.md](research-findings.md) | the human's research: CodeScout, TrajSpec, and how to combine them (the source of P20) |

## prompt/: prompts for a Claude Code session that reads the real suite

Pasted by the human into a session on another account; the session replies with counts only.

| Kept in view | File |
|---|---|
| Verdicts | [style-verdict-v2-prompt.md](prompt/style-verdict-v2-prompt.md) (current), [style-verdict-prompt.md](prompt/style-verdict-prompt.md) (v1); [rules-verdict-prompt.md](prompt/rules-verdict-prompt.md) (P20's area rules, 11-27) |
| Reverse-written tickets and drafts | [reverse-ticket-prompt.md](prompt/reverse-ticket-prompt.md), [reverse-draft-prompt.md](prompt/reverse-draft-prompt.md) |
| Others (used once each; results in `MEASUREMENTS.md`) | `agent-upper-bound`, `area-survey`, `calibration-investigation`, `company-yaml`, `derivability-audit`, `design-review`, `equivalence`, `error-analysis`, `fresh-design`, `glossary`, `glossary-gaps`, `glossary-review`, `golden-set`, `guide-authoring`, `new-machine`, `pair-check`, `real-suite-conventions`, `step-truth`, `tool-gaps`, `validator-audit` (each `prompt/<name>-prompt.md`) |

## archive/ (the sources, as written)

| File | Dates | What it was |
|---|---|---|
| `design-step-status.md` | 11-05 .. 11-25 | the day-by-day record of the design step (the main source of MEASUREMENTS and DECISIONS) |
| `design-step-plan.md` | 11-02 | why the trial loop drifted; the plan to measure first |
| `design-direction.md` | 11-16 | the decisions of 11-16 and the "compose, don't adapt" direction |
| `plan-2026-11-19.md` | 11-19 .. 11-24 | everything validated, experiments E1-E9, workstreams W1-W8, the order, the levers |
| `plan-2026-11-25.md` | 11-25 | the plan written before this consolidation (now P17 in PLANS) |
| `review-2026-11-18.md` | 11-18 | the whole-pipeline review (S, I, G, V findings) |
| `prompt-review-2026-11-19.md` | 11-19 | the review of the tool's prompts |
| `lever-b-design.md` | 11-23 | helpers for an area that has none yet |
| `trial-findings.md` | 11-02 | the first real-suite trial: 31 problems |
| `knowledge-plan.md` | 10-29 .. 11-02 | vocabulary and meaning: known values, glossary, guides |
| `project-report.md`, `project-overview.md` | 11-02, 11-09 | the project as built before the design step |
| `integration-fit-check.md` | 10-26 .. 11-09 | the as-built pipeline and limits, for a fit check |
| `golden-set.md` | 11-05 .. 11-16 | the golden set and its criteria (the set is retired) |
| `verdict-sheet.md` | 11-16 .. 11-17 | a person's verdict sheet (never filled; replaced by session verdicts) |
| `demo-slide-STND-145.md` | 11-10 | a demo on the stand-in |
