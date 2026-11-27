# Plans: every plan from the start, and where each item stands

Every plan the project has followed, oldest first, with the status of each item as of
**2026-11-25**. Built from the documents in `docs/archive/` (each section names its source),
`PROJECT_STATUS.md` and `CLAUDE.md`. The current plan is the last section.

Status words: **done**; **partly** (part built or measured); **dropped** (decided against,
with the reason); **superseded** (replaced by a later plan's item, named); **open** (still to
do); **parked** (kept for later on purpose). Numbers behind each result are in
`MEASUREMENTS.md`; the reasons behind each decision are in `DECISIONS.md`; what each design is
in `DESIGN.md`.

---

## Contents

| # | Plan | Dates | Source |
|---|---|---|---|
| P1 | Build phases 0 to 9 | 2026-10-05 .. 10-06 | `CLAUDE.md` (Build phases), `PROJECT_STATUS.md` |
| P2 | Handoff next steps | 2026-10-06 | `PROJECT_STATUS.md` (Current state) |
| P3 | Stand-in v4 and reuse support (7 steps) | 2026-10-07 .. 10-09 | `PROJECT_STATUS.md` |
| P4 | Suite map, guides, gaps (A to F) | 2026-10-23 | `PROJECT_STATUS.md` |
| P5 | Real-suite fit plan (5 steps) | 2026-10-26 | `PROJECT_STATUS.md`, `archive/integration-fit-check.md` |
| P6 | Knowledge plan (A to E) | 2026-10-29 .. 11-02 | `archive/knowledge-plan.md` |
| P7 | Design-step plan (steps 1 to 5, D1 to D6) | 2026-11-02 | `archive/design-step-plan.md` |
| P8 | Next steps after confirm-placement | 2026-11-09 | `archive/design-step-status.md` |
| P9 | "Fix the yardstick" plan (A to D) | 2026-11-12 | `archive/design-step-status.md` |
| P10 | Design direction: phases A, B, C | 2026-11-16 .. 11-17 | `archive/design-direction.md` |
| P11 | Planner and usage-table plans | 2026-11-17 | `archive/design-step-status.md` |
| P12 | The plan from 2026-11-18 (steps 0 to 6) | 2026-11-18 | `archive/design-step-status.md` |
| P13 | Whole-pipeline review: what to do | 2026-11-18 | `archive/review-2026-11-18.md` |
| P14 | Plan 2026-11-19: experiments E1-E9, workstreams W1-W8, the order | 2026-11-19 .. 11-24 | `archive/plan-2026-11-19.md` |
| P15 | The levers A, B, C (and lever B's design) | 2026-11-22 .. 11-24 | `archive/plan-2026-11-19.md` §11, `archive/lever-b-design.md` |
| P16 | Style work | 2026-11-24 .. 11-25 | `archive/design-step-status.md` |
| **P17** | **Current plan** | **2026-11-25** | `archive/plan-2026-11-25.md` |
| | Open items in one list | | below |

---

## P1. Build phases 0 to 9 (2026-10-05 .. 10-06)

The original build plan: complete each phase, with passing tests, before the next.

| Phase | What | Status |
|---|---|---|
| 0 | Skeleton: config, interfaces, CLI, checks | done 10-05 |
| 1 | Ticket normalizer (GitHub, Jira export) | done 10-05 |
| 2 | Draft generation (structured, insufficient-info path) | done 10-05 |
| 3 | Synthetic stand-in repo | done 10-05 |
| 3b | Stand-in v2/v3 (real-framework patterns) | done 10-06 |
| 4 | Indexer (tree-sitter, chunks, catalog, pytest ids, BM25) | done 10-05 |
| 5 | Retrieval (rewrite, BM25 + grep, expansion, follow-ups, templates) | done 10-05 |
| 6 | Code generation (code + JSON pair) | done 10-06 (real-codebase style check deferred to integration) |
| 7 | Validators, repair loop, sandbox | done 10-06 |
| 8 | Eval harness (retrieval, faithfulness, collect, report) | done 10-06; fail-before/pass-after **dropped** 10-08 (out of scope) |
| 9 | Rust support | **dropped** 2026-11-25 (the human: out of scope) |

## P2. Handoff next steps (2026-10-06)

| Item | Status |
|---|---|
| Phase 9 (Rust), or skip it | dropped (see P1) |
| Hand-label the 12 LLM-judge verdicts | superseded: the judge prompt was fixed (judge_draft_v2, 10-08); person and session verdicts replaced it (P9 C, P14 E7) |
| Port to the company environment (approvals → install → private config → index → sandbox → check-suite until clean → conventions → one ticket → style check → mining) | done in practice: calibration on the real suite 10-27/28, real runs since 10-27 in the container |

## P3. Stand-in v4 and reuse support (2026-10-07 .. 10-09)

| Step | Status |
|---|---|
| 1 Stand-in v4 (file policies, AI browsing agent, reuse patterns) | done 10-07 |
| 2 Inheritance and class variants in indexer and validators | done 10-07 |
| 3 Payload masking | done 10-08 |
| 4 Reuse-first output (covered / variant / method / module, as a patch) | done 10-08 |
| 5 Logic-first items (judge v2, template by shape, variant coverage, fixes in code, class shell in code, privacy) | done 10-08; conditional query rewrite measured, not built |
| 6 Run generated API tests in the sandbox | **replaced** 10-08 by reading the real run's console log (`results`) |
| 7 One LLM eval run | done (eval runs 1 to 3, 10-08 .. 10-09) |

## P4. Suite map, guides, gaps (agreed 2026-10-23)

| Part | Status |
|---|---|
| A Suite map (code only) | done 10-23 |
| B Area guides by a strong model, under a $50 cap | done 10-23 |
| C Measure guides on the stand-in | done 10-23 (a gain of one ticket, one run each) |
| D Finding real missing pieces (`gaps/`) | done 10-23 |
| E Optional Haiku rerun of the investigator | done 10-27 (finds more gaps at 2.5x cost; kept optional, off) |
| F Agent 2 (missing-piece proposals) | done 10-26 |

Also in this period: Track 1 (real-suite shapes in the tool) and Track 2 (stand-in v6), done
10-23; v6 dev and held-out evals, done 10-26.

## P5. Real-suite fit plan (2026-10-26)

| Step | Status |
|---|---|
| 1 Sandbox for import-time needs (env, stubs, extra paths, collect ignore) | done 10-26 |
| 2 Calibration on a mixed suite (rule levels per area, style from the patched file, ...) | done 10-26 |
| 3 Name protection (star imports, same class name in two modules) | done 10-26 |
| 4 Reviewer warnings for risky patterns | done 10-26 |
| 5 Eval without git history (pairs from skip reasons) | done 10-26 |
| Stand-in v7 + Haiku dev and held-out runs | done 10-26/27 |

Open questions from that time: the company's LLM provider; a company conventions doc;
approval to bring the code into the company environment. Answered 2026-11-25 (the human):
the provider stays the Claude Code CLI for now (no API); there is no official conventions doc.
The approval is still **open**.

## P6. Knowledge plan (2026-10-29 .. 11-02)

| Part | Status |
|---|---|
| A Known values (code) | done |
| B Glossary (a Claude Code session) | done, updated 11-11 and reviewed |
| C Use both in search, area choice, draft and generation | done |
| D Measure | done: retrieval showed no gain; trial reruns judged by eye only |
| E Area guides (and a framework guide, guides written by Claude Code) | done: no visible effect; ablation never run (P7 step 3) |

Open from it: the QE's test case as the input or a "like test X, but…" form; a persistent
code-knowledge layer; a comparison with a Claude Code session (became the agent upper bound,
done 11-17).

## P7. Design-step plan (2026-11-02, after the first real-suite trial)

| Step | Status |
|---|---|
| 1 Yardstick: golden set, criteria C1-C8, k runs, pass@1 and pass^k | done (baseline-0, 11-05..09) |
| 2 Error analysis (open coding, failure modes) | done (a session's error analysis, 11-09) |
| 3 Ablate the trial additions (guides, glossary, coverage check, warning-started repair, helper code, budget) | **open**: never run; still listed as open in P10 and P14 |
| 4 D1 helpers chosen, not written | tried small (`step_plan`, 11-12): no gain, removed 11-17 |
| 4 D2 helper contract cards | tried small (`context_member_cards`, 11-11): no gain, removed 11-17; a code-built card checked free 11-18, not built |
| 4 D3 gaps, not guesses | done in another form: NEEDS placeholders (generate_v7, 11-19) |
| 4 D4 warnings go to the reviewer, not to repair | not built as such; `repair.keep_checks` (11-19) guards checks instead |
| 4 D5 sample and select | not built ("not taken now", 11-19: selection needs running tests) |
| 4 D6 "like test X, but…" (QE names the nearest test) | justified for placement by `right-template` (11-16); not built |
| 5 Upper-bound comparison (a Claude Code session with the suite) | done (agent upper bound, 11-17) |

## P8. Next steps after confirm-placement (2026-11-09)

| Item | Status |
|---|---|
| 1 baseline-1 | done 11-10 |
| 2 g07 "not a candidate" (kind filter) | tried (kind as a preference): removed 11-10, lost tickets |
| 3 Template in another class (recall vs ranking; rank classes, glossary, model choice) | tried: summed scores removed; glossary rules off; seven placement rules in all, each traded tickets |
| 4 C2 "had it, didn't use it" → D1/D2 | tried (P7 step 4), no gain |
| 5 Later: validator hole for invented members; dropped steps; retrieval misses | validator hole: built 11-25 (`validation.unseen_names`, off); others superseded |

## P9. "Fix the yardstick before more changes" (2026-11-12)

| Item | Status |
|---|---|
| A1 Score against what was reachable | done (most misses reachable elsewhere) |
| A2 Recall means next to pass rates | done (flat) |
| A3 Parse failures | closed 11-25: 0 of 352 runs since 11-19 (MEASUREMENTS 3.13); reopen if it shows again |
| B1 A stronger model writes the code (Sonnet API) | done 11-13: no gain; dropped |
| B2 The right template given (oracle) | done 11-16 (`right-template`) |
| C The human judges 15 outputs (verdict sheet) | **superseded**: put off 11-17 for the mentor; session verdicts since (P14 E7) |
| D Decide (D6, stronger model, D3/D4; no more placement rules) | done in P10 |

## P10. Design direction (2026-11-16 .. 11-17)

Goal stated by the human 11-16: tests in the team's style **also with no similar test**.

| Phase / item | Status |
|---|---|
| A1 Read `cold-area` against its prediction | done 11-16 |
| A2 Run `right-steps` | done 11-16 |
| A3 The human fills the verdict sheet (15 outputs) | put off (see P9 C) |
| A4 Agent upper bound (six tickets, new session) | done 11-17 |
| A5 Ablate always-on context pieces | **open** (see P7 step 3) |
| B One design decision | done 11-17: build the planning step |
| C Build behind a switch, golden warm + cold, held-out once, blind try | planner built and failed three times (11-17/18); dropped for real use 11-19 |
| Direction "compose from the framework, don't adapt a neighbour" | **superseded** 11-17 evening by "minimize the human's part, don't remove it" (P12), then by the style goal (P16) |

## P11. Planner and usage-table plans (2026-11-17)

| Item | Status |
|---|---|
| Planner v1 (index tools) | built; failed its check |
| Planner v2 (reads files) | built; prediction failed |
| Planner calling a real coding agent | **dropped** by the human 11-17 |
| Usage table: 1 build; 2 free check; 3 picking (one call); 4 picks to writer + 15 x 2; 5 cold, held-out, blind | 1, 2, 3 done (3 failed: 0.42); 4, 5 not run; picking code kept unused, then parked 11-18 |

## P12. The plan from 2026-11-18 (agreed with the human)

| # | Step | Status |
|---|---|---|
| 0 | `area-confirmed` scored (no-template baseline, area given) | done |
| 1 | Three sets as in ML (training, validation, blind), real + reverse-written, scored by kind | done 11-18 (`train.json` 22, `val.json` 6; blind tickets held by the human) |
| 2 | The draft's yardstick (reverse drafts; decision items proposed) | partly: reverse drafts written 11-18; the score (`draft_vs_reverse.py`) **not run** |
| 3 | The draft proposes area, specific steps, data, checks; implied expected result written out as inferred | partly: area (built, needs the person or oracle); draft_v7 any ticket kind (default 11-24); slots and stated/inferred status **not built** |
| 4 | Planner v3, one conversation | built and failed (11-18); evidence-checked variant failed too |
| 5 | Data from entries elsewhere, values flagged | **open** |
| 6 | Held-out set once, then the blind try | **open** |

## P13. Whole-pipeline review: what to do (2026-11-18)

| # | Item | Status |
|---|---|---|
| 1 | Fix the yardstick: compare as written (S3), separate recalls + precision (S2) | done 11-18 |
| 1 | Oracle-draft condition (reverse drafts as the confirmed draft) (S5) | **open** (E4 in P14) |
| 1 | A person's verdict on ~10 outputs (S1) | partly: session verdicts 11-19, 11-25; the mentor not yet |
| 1 | A colder set hiding the feature's page objects (S6) | **open** |
| 2 | Draft schema: per-line status, slots (G1) | **open** |
| 3 | A confirmed area drives the new-area path; no foreign seed; "nothing fits" (G2-G4, I4) | partly: area facts in the prompt (generate_v7), area scaffold, skeleton, area values; "nothing fits" and the area proposer's caller **open** |
| 4 | Repair: a missing member becomes a gap; a round that loses a check is refused (V1, V2) | built: generate_v7 / repair_v3 (no substitution), `repair.keep_checks` (off) |
| 5 | Index: writes in the usage table, framework definitions, member facts (I1-I3, I7) | partly: the suite model (member kinds, setters, signatures, docstrings, edges) |
| 6 | Validators: style from the area, `self.X` typed (V4-V6) | partly: `validation.unseen_names` (off); style from the area via skeleton / area values |
| | Small: G6, G9, I6 | G6 done (generate_v7); G9, I6 **open** |

## P14. Plan 2026-11-19

**Experiments (E):**

| # | Experiment | Status |
|---|---|---|
| E1 | Finish A and B; compare pair by pair | A done (fails, floor stays on); B hung at 23 of 44 (reference only) |
| E2 | C2 split by what the copy held | done 11-19 (re-read after the scorer fix 11-20) |
| E3 | What the real references check | done 11-19 (checks score fixed) |
| E3b | Given-members run | done 11-20 (grounding is the lever) |
| E4 | Given-draft run (reverse drafts as the confirmed draft) | **open** |
| E5 | Draft score against reverse drafts | **open** |
| E6 | Code-built candidate list again | superseded by the suite model and the picker |
| E7 | A person's verdict on 10-15 outputs | partly: session verdicts (v1 11-19, v2 11-25); mentor at a milestone |
| E8 | Warm baseline, fresh | done 11-23 (`train-warm-v7`) |
| E9 | Validation set per kept change; blind try last | **open** (nothing has been kept yet) |

**Workstreams (W):**

| | Workstream | Status |
|---|---|---|
| W1 | Measurement (checks measure, reachable C2, given-draft, colder set, verdicts) | partly |
| W2 | The draft (any ticket kind, stated/inferred/question, slots) | partly: any ticket kind done (draft_v7) |
| W3 | Writer prompt and context (template as style only, area facts, NEEDS) | done (generate_v7; generate_v8 adds the area's docstring habit, off) |
| W4 | Missing pieces and repair | partly (repair_v3, keep_checks off; NEEDS not rejected by a validator) |
| W5 | New-area path | partly (area scaffold, skeleton, area values; "nothing fits", proposer open) |
| W6 | Index and finding members (suite model, picker) | built; picker off |
| W7 | Validators (`self.X` hole, style from area) | partly (`unseen_names`, off) |
| W8 | Small fixes, the run-B hang | **open** |

**The order (decided 2026-11-19):**

| # | Step | Status |
|---|---|---|
| 1 | The prompts (generate_v7, repair_v3) | done; used in every run since (not the default) |
| 2 | Diagnostics (E1-E3, given-draft, given-members) | done except given-draft |
| 3 | Code-written skeleton | built 11-19 (off); fixed and in the style bundle 11-24/25 |
| 4 | Suite model | built 11-20 (phases 1-3, 5) |
| 5 | Per-step picker | built 11-20..23; paused 11-22; off after failing warm 11-24 |
| 6 | Slot draft with provenance + required-check set | **open** |
| alongside | Verdict protocol; cold-start slice; fail-closed resolver | verdicts done (v1, v2); cold-start slice **open**; resolver partly (`unseen_names`) |

## P15. The levers A, B, C (2026-11-22 .. 11-24)

| Lever | Status |
|---|---|
| A The picker where the area has tests | done: helped on the retired `golden.json` (11-23), **failed** on `train.json` warm (11-24); off |
| B Proposals for the area's own helpers (design: helpers on the new test class) | built 11-23; run 11-24: 42 of 46 helpers were stubs, not measured; stubs now rejected; off. Needs a way to show the helper agent the right members first |
| C A signal other than words (co-use) | done: co-use round 11-23, 0 reference calls picked; off |
| Direct API for speed | dropped 11-23 (no API key) |

## P16. Style work (2026-11-24 .. 11-25)

"Better" = follows the team's style, readability and maintainability included (the human,
11-24).

| Item | Status |
|---|---|
| Measure the style gaps (class shell, readability) for free | done |
| Fix the skeleton's setup rule; `generate_v8` (area's docstring habit); `picker.new_area_only` | done (off by default) |
| Three pilots, five bundle bugs fixed | done |
| Full runs with the bundle (cold and warm) | done 11-25: style better where the area is hidden, level elsewhere |
| Style verdict v2 (5 tickets, session) | done 11-25: better on every count that moved, still mostly rejected |
| Fix shell values (`generate.area_values`) and the invented-name hole (`validation.unseen_names`) | built 11-25 (off); pilot 3 of 3 valid |
| Two tickets at a time (speed) | dropped (tried 11-16: each run slower) |

## P17. Current plan (2026-11-25, `archive/plan-2026-11-25.md`)

Principle: **code does convention; the person makes the few choices only they can make
quickly, each picked from a short list the tool proposes; the model writes the steps.**

| Step | Item | Status |
|---|---|---|
| 1a | Area / class pick-list accuracy (free) | done: holds the answer with neighbours (folder 13, class 11, base 14 of 18 in the top 3); not for a new area |
| 1b | Gap suggestions by words (free) | done: fails (1-2 of 95 real gaps); dropped from step 3 |
| 1c | Where data precision is lost (free) | done: custom keys; no rule built |
| 1d | Retry a timed-out model call once inside the run | **open** |
| 2 | By the verdict: make the bundle the default, merge `style`, held-out once; or fix the top fault | the human chose the fault first (11-25): `cold-bundle-values` (bundle + `area_values` + `unseen_names`, cold) done: passes the keep rule on real tickets (component 2 → 8 of 18, priority 8 → 11, invented names 7 → 1; none worse), prediction partly failed (MEASUREMENTS 3.12); next: the held-out check once on `val.json` (under $1, needs a yes) |
| 3 | The person's picks: area and class pick list in `run`; an oracle-page run (~$2) first | oracle-page run done (P18 2f, 11-26): the right page doesn't lift the steps; a page pick list not justified |
| 4 | The real flow: picker wired for new areas; picks in `run`; blind try with the human's picks and minutes; the mentor's look | **open** |
| aside | Label text of page objects; a looking-up generator; tool-written helpers | parked |

## P18. Triage and contracts by code (2026-11-25; branch `triage-helpers`; replaced by P19 on 11-27)

From: the measurements (members by words failed 14 ways; given members the writer reaches
0.63; half of a real test is a person's decision; deployment wrong on 9 of 9 real; 83% of a new
area's missed data exists elsewhere), the human's "the framework is the convention", and an
outside review by the suite-reading session, checked against our records before use.

Principle: **code reads the framework's consumers to get the frame; code triages the ticket;
the person confirms the few decisions; the model writes steps against confirmed context; a
gap is a named helper, not a dead end.** No more word-based member pickers.

| Step | Item | Status |
|---|---|---|
| 0 | Held-out check (3.14); if it agrees: the bundle + `area_values` + `unseen_names` the default, merge `style` (the human's yes), one configuration from then on | held-out **agrees** (11-25); the default since `a96e17e` (two bugs found and fixed on the way, `7866e81`); merging `style` waits on the human |
| 1a | Free: framework contract (`.scratch/framework_contract.py`) | done 11-25 (3.13): the framework names every seed and expectation section the references use, but no contract predicts a test body's calls (6-17% real); the body is the feature's own helpers (36%) and framework functions spread thin |
| 1f | Free: does the framework shape the helpers (the human's question) | done 11-25 (3.13): the family's helper habit predicts 15% of the calls inside real helpers; 58% of those calls don't resolve; the suite model skips test-class methods. Helper bodies indexed (schema 2, `26e32ef`) and measured again: real helpers' resolved calls go 72% to framework code (50% outside the base), and no usage list predicts them (0-17%). Lever B never showed that framework code to the helper agent |
| 1b | Free: data-driven engines: data files that feed a shared function (rows, no own module), how many the index links (`function_data_prefix` already links `<function>*` files), how many references are engine rows; the keys each engine reads against the keys in its rows | **open** |
| 1c | Free: run-to-run noise per pair | done (3.13): warm real C2 gap 0.24 |
| 1d | Free: index scope | done 11-25 (`.scratch/index_scope.py`): the configured repo is the copy's top folder and the index holds 1,620 of its 1,643 Python files; but the copy is almost only the test side: 51 non-test files sit in folders with no tests (32 indexed) against 995 beside the tests. Product code is not in the container's copy; adding it is the human's call |
| 1e | Free: validator holes: call arguments against the suite model's signatures (no arity or keyword check exists today), false alarms on the references; tests with no check, per area | **open** |
| 2a | A framework contract stage | **reduced** by 1a: for calls it would not help; for the frame and data sections it repeats what config and the skeleton give. Kept only as the engine card (2b), and as a port-time aid (data sections read from the framework's code instead of typed into config) |
| 2b | A **triage route "engine row"**: a JSON-only entry for an existing engine, decided by code from its engine card, ahead of method / module | after 1b |
| 2c' | Free: can a helper's framework calls be found by purpose | done 11-25 (3.13): by words over all framework code, 0 in the top 30; **near the base** (what the base's own methods reach), 10 of 13 real in about 390 candidates; with words inside that set, 5 of 13 in its top 30. Ordered (3.13): structure and words fused put 8 of 13 real calls in a top 20 (upper-bound purpose). Next: the helper-writing step shown this list (the base's dependencies, fused order, about 20) instead of the bases' members and page chains; behind a switch, prediction first, one cold run (~$2, needs a yes) |
| 2c'' | The helper writer shown the framework near the base (`helper_candidates: near_base`) | built (`c199352`), measured 11-26 (3.15): real helpers written and used in 8 of 18 real runs, but they do other work than the hidden ones (1 of 34); no recall gain, 2 reverse pairs worse; off. Reopened 11-26 under the human's reasonable-output rule: the worse runs had no helper; the helper verdict (3.16): tests better with helpers (reasonable 12 vs 6 of 14, rejects 2 vs 9), but helpers 10 of 16 sensible against 11 needed: **off**; the failures are code-checkable (arguments, a helper with no observable effect, a duplicate of a member) |
| 2g | **Helper checks** (`proposals.helper_checks`, off), from the helper verdict (3.16): a helper's calls fit the suite's definitions; the test can observe it (no unconditional raise, a return where the test reads its value, a check helper asserts, no value built and dropped); a wrapper of one existing call is offered as that call. Findings go back to the helper writer | built 11-26 on branch `helper-checks` (`005a5c5`, merged after the right-page run, which uses `src/`); free replay done (3.18, narrowed `727fd03`): 0 false alarms on the references' 29 helpers; 4 of the 6 unsound judged helpers caught, 1 of the 10 sound sent back. Run `cold-helpers-checks` and the second verdict (3.18): helpers sound 5 of 11 (first 10 of 16), tests no longer read better with them (3 with, 5 without); fails the pass rule; **off**. Most helpers redo an existing member: the loss is the gap declared where a member exists |
| 2f | The right page given (`eval.oracle_pages`, built `5c00c6c`) | free count 11-26 (3.17): real references hold 6% of their steps on a page class (reverse 50%); run `cold-right-page` (11-26, 3.17): reverse C2 0.24 → 0.19, real unchanged; the picker uses the page and picks correct members, but only 17% of the reference's on that page: choosing, not finding, is the loss; the page pick list is **not** justified |
| 2c | **Helper-shaped gaps**: the test body calls a proposed helper (name, signature, docstring) whose own body holds the NEEDS, so the test reads end to end; the helper goes in a separate patch, counted as a declared gap, not as solved (revisits the 11-24 stub rejection, which judged stubs as helpers) | after step 0 |
| 2d | Validators from 1e, only with 0 false alarms on the references | after 1e |
| 2e | **Area style with a guard**: keep the area's own cosmetic style (10-26), except where it is extreme: the area's files disagree among themselves, or its value is one almost no other area uses; then the suite's majority. Free check first: how often an area's detected style is rare in the suite | done 11-26 (3.19): rare or split areas are few; the guard matters for quotes only (references reproduced 16 → 20 of 22, never worse); built as a free code-only change, `style.area_majority` on (`7a97907`) |
| 3 | The person's part: the area/class pick list in `run` (P17 step 3) and the slot draft confirming deployment, project and context (preconditions, identity, policy state), each with its source | open |
| 4a | Triage labels on test-plan items | **dropped** 11-25 by the human: the test-plan items cover one area and have no existing tests, so the labels would say little |
| 4b | A value score: literals the ticket states (paths, expected strings, numbers) found in the output | open (free scorer) |
| 4c | A realistic cold set (S6) | **dropped** 11-25 by the human: the current sets already show where it fails; a more realistic one adds nothing now |
| 4d | The blind try with minutes, against writing the test from scratch, moved up to right after step 2 | the mentor's milestone |
| 5 | Ablation of the always-on pieces (guides, glossary, helper code): one cold run with all three off first | open since 11-02, paid |

Not doing: more word-based member pickers; the locator-label signal stays parked (its only
test was 3 reverse-written tickets, and our picker never had the right page among 30 offered);
replaying the agent's lookups through the planner (dropped 11-19 for time and for choosing
badly while looking well).

Answered 11-25: free code-only changes are kept on a clean free check (CLAUDE.md, method
point 4); style follows the area's own unless it is extreme (2e); index scope measured (1d).

## P19. Clues first, the person edits, the writer chooses with them (2026-11-27; step 1 done, steps 2-3 taken into P20)

From: two free checks (MEASUREMENTS 3.20). Outside its area no test holds much of a real
reference's steps (0.34 at best), so a new area's steps can't be borrowed from anywhere. Warm,
the writer is shown 0.71 of a real reference's steps and makes 0.38: the loss is choosing among
what it is shown, which the draft can't steer (half of a real test is decisions the ticket
doesn't state, 3.7). And the human (11-26/27): stop matching words, let the model read and
understand; tests are context only (no "covered", no precedent as the base); the tool proposes
and the person only edits; the planner is paused, not dropped.

| Step | Item | Cost | Gate | Status |
|---|---|---|---|---|
| 1 | **Ticket analysis**: `draft_v8` with an optional `analysis` block in the same model call (the sorted ticket with quoted literals; feature words; mechanism: operation, object, kind of check, positive or negative; where: UI path, endpoints; context: identity, tenant, capability and settings, policy state, deployment; data; links; strength; questions), each item marked quoted, inferred or missing. To understand the codebase, the call also gets a summary **built from the suite model (the graph)**: per area, its base classes, the pages its tests reach, its data sections and kinds of check; and the glossary. Behind `draft.analysis`, off. A free script then scores how much of each reference the analysis names (literals, kind of check, pages or area, context) | under $0.10 (22 calls) | the analysis names a clear share of what the references use | done (MEASUREMENTS 3.21): faithful to the ticket (41 of its 50 reference values named), but a real ticket holds 7% of its reference's values; area right 4 of 9 real, page 1 of 4; no real ticket has feature words. Gate holds for what the ticket says, not for what the reference uses |
| 2 | **The analysis to the writer**, as sourced facts (which steps, where, under what context, checked how); tests stay context only; code still builds shell, data, style. Behind a switch, prediction first | ~$2 warm + ~$2 cold | warm `c2u` up from 0.38 toward the 0.71 shown, no pair worse because of it; cold frame and data no worse | **replaced** by P20 (the merged spec to the writer, P20 step 9) |
| 3 | **The person's edit**: the draft review shows the analysis; the person corrects it before anything is searched or written; `run` uses the edited one (real use, not only the eval) | free, code | tests on the stand-in | **taken into** P20 step 8 (the person edits the spec and fills the fields) |
| 4 | **The planner, revisited** (paused 11-27, not dropped): with the analysis as input, it looks up steps no context holds (mostly cold) and may write helpers from members it read; 12 minutes a ticket is acceptable if it pays | a run | its own prediction | decided after 2 |
| 5 | **Blind try with minutes**: the mentor's accept / edit / reject and minutes against writing from scratch | the mentor's time | a milestone | after 2 holds |

Product code (the application's own source: the exact keys, defaults and limits of a feature no
test uses yet): tried only if it costs nothing, i.e. if it is already in the container's copy;
the codebase won't change (the human, 11-27), so new features are unlikely. Step 1 counts how
often tickets bring feature words at all.

Not in this plan: "covered" detection, a precedent as the base, word-based member pickers,
written helpers (two verdicts failed, 3.16, 3.18), the page pick list (3.17). From P18, still
open and kept for later: 1b data engines, 1e argument checks on test bodies, 4b a value score.

## P20. Current plan: a scout on the graph and guides as checked rules; the person fills the fields (2026-11-27)

From: P19 step 1 (MEASUREMENTS 3.21: the analysis is faithful to the ticket, but places a real
ticket poorly, area 4 of 9 and page 1 of 4, and a real ticket holds 7% of its reference's
values) and the human's research (`research-findings.md`: CodeScout and TrajSpec, and how to
combine them). Two tracks feed one spec: **Track A**, a CodeScout-style scout over the suite
model (structure: where the test goes, which members it uses), and **Track B**, the area guides
rebuilt as rules and handled the TrajSpec way (meaning: the domain rules a ticket doesn't
state). Values the ticket can't give are sorted by code, and the few that only a person can
decide are asked, each with a proposed value. The P19 analysis stays the input.

**Track A: the scout** (agent 1, investigation, rebuilt on the suite model; no new kind of agent)

| Stage | What | Who |
|---|---|---|
| A0 graph | the suite model as built (classes, members, tests, edges, data entries) | code |
| A1 scoping | reads the ticket, the analysis and the codebase summary; looks up the graph with read-only tools (the areas; a node by name: test, class, page, member; a node's outline: a test's resolved steps and data sections, a class's or page's members; who calls a member); returns at most 15 targets, each with why; code checks each exists | Haiku CLI, capped turns |
| A2 per-target read | one call per target with its code sliced out (a test and its entry; a class or page with its members, also those no test uses yet); returns a relevance score, its role for the new test (frame, step, check, seed, data shape, none), which member for which draft line (checked to exist), names to open next (code resolves them; added once, within the 15), alternatives; below a threshold it is dropped | Haiku CLI, in parallel, capped |

**Track B: guides as checked rules**

| Stage | What | Who |
|---|---|---|
| B0 the guides, rebuilt (`guide_v4`) | meaning only, no paths and no lists the graph already has (classes, page chains, examples): **purpose** (what the area's tests prove); **rules** (domain rules and invariants, each tagged mechanism, required check or scope); **behaviours** (per helper or page action: what it asserts, waits for or returns, its side effects); **data meaning** (values that only work with another block, what each mode or action value does, which fields make a test that test and which are filler); **pitfalls**. Every item names the graph nodes it rests on; code drops a name the graph lacks. Written once per area by a strong model, **for the training areas first**; the other areas wait until P20 shows the guides help | Sonnet API, once per area |
| B1 fetch | the guides of the areas Track A kept (and the analysis' area); no separate search | code |
| B2 distill | the rules of that slice that apply to this ticket, sorted into mechanism, required behaviour and scope, each citing its guide item | Haiku CLI, 1 call |
| B3 review | code first (every name in a rule must be in the graph); then one call checks each rule against Track A's code: supported, revised or dropped; a detail the code shows and the rule lacks is added, marked inferred | code + 1 call |

The old guides (`guide_v3`) are not patched: their meaning sits inside path-based lists.
Guides for the eval are built with **every training reference left out** (one build), and a cold
run gets **no guide for its hidden area** (a new area has none), because a guide written from an
area's tests describes those tests.

**The values: fields sorted by kind (code), the person fills the rest**

| Kind of field | Value from | Who |
|---|---|---|
| framework placeholders (`:tid`, tenant and user placeholders, the unique-name placeholder) | the area's entries | code |
| filler (the same across the area's entries) | adapted from the surrounding tests: their usual value, not one whole entry copied | code |
| markers | the values registered in the suite's `pytest.ini`, read by code; the neighbours' choice; the model picks from that list only when the ticket names one | code |
| what the ticket states | the analysis' quoted literals | code |
| **scenario fields** (values that differ between neighbouring entries) | **asked**: "fill in `<field>`; proposed: `<value>`", the proposal being the ticket's word, else the area's most common value for that field | the person, at the review |

**The flow (the human, 11-27): the tracks enrich the ticket; they replace nothing.**
`ticket -> analysis -> Tracks A and B -> draft -> retrieval -> (the planner, when revisited) ->
writer -> validation, repair`. The tracks run on the ticket and its analysis, before any draft;
what they find (Track A's targets with their roles, which ticket step each serves, and the
alternatives against tunnel vision; Track B's reviewed rules; the fields to fill with their
proposals; the questions) goes with the ticket into the draft, and from there to retrieval and
the writer, which stay as they are and can use it. The person edits it at the draft review.
Discovery stays apart from writing: the writer doesn't refine it. Tests stay context only, each
with its role; none is the base.

**Fit:** the scoping loop is agent 1; every other stage is a single call checked by code;
everything goes through `LLMClient` (no Claude Code features, no embeddings); code does no word
ranking (the model chooses what to look up); every loop and fan-out has a cap from config. The
planner stays paused; TrajSpec's first stage (an exploratory run whose log is kept and its
output thrown away) could later be the planner's log.

| Step | Item | Cost | Gate | Status |
|---|---|---|---|---|
| 1 | **Free checks** (masked counts): (a) the 22 references' values by kind (placeholder, filler, marker, in the ticket, scenario) and the scenario fields a test, i.e. the questions a person would face; (b) the guides on the real suite: built or not, for how many training areas, and in the generation context of past runs or not (the stand-in's config has `guides.use_in_generation: true`, DECISIONS 10-23 says off: the private config decides) | free | scenario fields a handful a test (median about 5 or fewer); otherwise the fields-to-fill idea is rethought | **done** (MEASUREMENTS 3.22): holds, a real test median 2 data questions (5 with code strings), 8 of 9 at 5 or fewer; 56% of its values are the area's usual ones; but the area's usual value is the right proposal for 2 of 58 scenario values. Guides: 135 built, every training area covered, yet no eval run ever read one (the eval's repo copy is named after the pair) |
| 2 | **`guide_v4`**: schema, prompt, the check against the graph, a build that leaves given tests out; on the stand-in with the fake model | free, code | tests on the stand-in | **built** (`b85fadd`, `0880e1c`): `models/rules.py`, `guides/rules.py`, `prompts/guide_v4.md`, `ticket2test rules --areas-of <set> --leave-out <set>`; areas matched by file (a split area's sub-areas are modules) |
| 3 | **Track A**: the graph tools, scoping, per-target reads, the filter; behind `scout.enabled`, off; stand-in | free, code | tests on the stand-in | **built** (`b85fadd`): `scout/tools.py` (areas, find, outline, callers; an eval's hidden tests and their files' classes left out), `scout/run.py` (scoping conversation, reads in parallel, the cut, one explore wave), `scout_scope_v1`, `scout_read_v1`; not wired into `run` or the eval yet |
| 4 | **Track B per ticket**: fetch, distill, review (code and one call); behind a switch, off; stand-in | free, code | tests on the stand-in | **built** (`b85fadd`): `scout/rules.py`, `rules_distill_v1`, `rules_review_v1`, `rules.use` off |
| 5 | **Guides for the training areas**, all training references left out; looked up by the original repo's name, not the eval copy's (3.22) | estimate (free, `rules --estimate`): **12 areas, 31 tests left out, worst case $1.89 on Sonnet** (about $0.10 on Haiku, the `guide` step's model in the private config); **the human's yes** | most items keep their names after the check | **done** (MEASUREMENTS 3.23): 12 of 12 built on Sonnet, $1.12; 309 of 310 items kept their names; no guide names a left-out reference |
| 6 | **Scout pass**, warm then cold, scored free: what the enrichment brings, i.e. the reference's area, pages and steps in the kept targets, and what they add to today's writer context | ~$1-2 a pass; **yes** | area clearly above the analysis alone (4 of 9 real); its targets add steps today's context lacks; cold: steps beyond the 0.34 no other test holds | first warm pass (MEASUREMENTS 3.24): area 4 of 9 real, kept targets 0.35 of the steps, adding 0.07 to today's context (0.71 -> 0.79); causes: the lookup missed bare member names and pytest-style ids, scoping named members, not similar tests. Fixed (v2) and rerun (3.25): unresolved names 26 -> 5, twice the kept tests, reverse +0.10 (0.88 -> 0.97); real unchanged: area 4 of 9, adds 0.07 (0.71 -> 0.79). **Gate partly met** (it adds; the area is not found better). Cold not run |
| 7 | **Track B pass** (distill and review on the 22) and a handful of rules for the routine judge, its pass rule written first | under $0.20 + a verdict; **yes** | most rules survive the review; the judge calls them correct | pass **done** (MEASUREMENTS 3.26): 5 of 9 real tickets got a guide, 36 rules on 4 of them, none dropped by the review; verdict **failed** on correctness: 58% true (pass 70%), harm 6%, needed 56%; the guide's own rules alone 71% true, no harm; the review's corrections and additions were the weaker part (3.26). `rules.use` stays off; to check on other tickets before changing the review |
| 8 | **The fields to fill** (code) and **the person's edit** (P19 step 3): the spec and the fields in the draft review; `run` uses the edited spec. The proposal's source chosen by a free replay first (the area's usual value is right for 2 of 58, 3.22): the nearest entry with the same key, the analysis' literals, the scout's targets | free, code | tests on the stand-in; the replay picks the proposal source | |
| 9 | **The enriched ticket through the pipeline**: the draft reads the tracks' findings, then retrieval and the writer as today, warm and cold, prediction first. In the eval no person answers: the scenario fields keep their proposals (the tool alone); an oracle switch filling them from the reference measures what the person's answers are worth | ~$2 each + the scout; **yes** | warm `c2u` up from 0.38, no pair worse because of it; cold frame and data no worse | wired (`87ab423`, `scout.enabled`, off); 9a (scout only, rules after their verdict) prediction written (MEASUREMENTS 3.27); waiting for the yes |
| 10 | Held-out once (`val.json`); then the blind try with minutes (P19 step 5) | the mentor's time | a milestone | |

Not in this plan: patching the old guides; guides for the other areas before step 9 holds; the
planner (paused); "covered" detection, a precedent as the base, word-based member pickers,
written helpers, the page pick list (as in P19).

### P20 candidates from the research (read 11-27 against the measurements; none decided)

`research-findings.md` grew with six more sections. Read against where our runs lose (warm: the
writer chooses 0.38 of the 0.71 it is shown, 3.20; cold: no other test holds the steps, 3.20;
real tickets hold 7% of their tests' values, 3.21; the rules' review made rules worse, 3.26).
The papers are about finding the code to fix for a bug; ours is finding the suite members a new
test uses, so each is weighed for that.

| Idea | What it fixes there | Our loss it would touch | Reading |
|---|---|---|---|
| Permutation self-consistency (shuffle the list, pick several times, vote; options as full text, no labels) | position bias when picking from a list | small: the picker picked well when the right list was shown (13 of 14, 3.10); the area pick from the summary's list (4 of 9) is one place it could help | cheap; worth a free-ish try on the area pick only if the area matters downstream (the eval gives the area by oracle, `run` by the person) |
| Doc2Query / Doc2Query++ (per member, generated ticket-style phrases added to the BM25 index) | vocabulary mismatch in search | retrieval, which is not the main warm loss (0.60 retrieved, 0.71 shown); cold members no test uses | word matching at heart; phrases generated from names repeat the names (see the summarization paper), and BM25 already splits identifiers; costly per member. Not now |
| RepoRift (enrich the query, write a throwaway code sketch, look each of its pieces up, vote) | one broad search missing parts | the scout's start: its targets in the wrong area (3.25) | the sketch's names are generic (ReCo's point), so lookups by them stay word matching; the scout already looks up by meaning. Maybe as a cheap seed list for scoping, later |
| ReCo (rewrite the query and the code into one style for BM25) | style mismatch in BM25 | retrieval | two calls per function offline, BM25-only. Not now |
| Code-Craft HCGS (bottom-up summaries along the call graph: leaves first, parents from their callees' summaries; 1-hop context at query time) | an orchestrator summarized alone misses what its helpers do | **the warm choosing loss**: the writer and the scout's reads see members by name and signature; a behaviour summary per member could let them choose by what it does. Also the guides' and the review's main fault (rules restating what helpers already do, 3.26) | the most promising of the six for us: a clear hypothesis on a measured loss. Cost depends on the members in reach (count pending, free). If adopted, built against the names-not-bodies warning (next row; the human, 11-27): **code extracts each method's facts from the syntax tree first** (its asserts and raises, waits, attributes written, members called, what it returns); **the model only words them**, from the body, those facts and its callees' summaries (bottom-up), and flags a name that disagrees with its body; **code checks each summary against the facts** ("asserts ..." with no assert or raise in the body or its callees is dropped); and **a swap test** (a sample's names replaced by unrelated ones) shows whether the summaries follow the body or the name |
| LLMs summarize from names, not bodies (adversarial names mislead every model) | a failure mode, not a method | every summary or check we ask a model for: the guides, the scout's reads, the review | a caution with support in our data: the review that read snippets added rules restating what helpers do (3.26); any summary prompt must trace the body (asserts, waits, state changes, callees) and flag a name that disagrees with its body |

Not adopted from the combining section: a separate "routing index", and the review "cross-checks
every claim against the code" as written: our review did that and made the rules worse (3.26).
The names-not-bodies warning reaches the area rules too (the human, 11-27): they were written by
a model from code, so a rule may describe what a name suggests rather than what the code does;
71% of the guide's own rules were true (3.26), not all. Turning the review off removes the step
that did worse, not this risk: a verdict on tickets the judge hasn't seen is needed before the
rules go into the draft, and a fact check by code (what a rule claims a helper asserts or waits
for, against its syntax tree) is the kind of check that could replace the review.

## Open items in one list (2026-11-27)

Measurement and sets:
- Held-out check (`val.json`), once per kept change (the bundle's agreed 11-25); the blind try
  with minutes after P19 step 2.
- Ablation of the always-on context pieces (guides, glossary, helper code), open since 11-02.
- Given-draft run (E4) and the draft score against reverse drafts (E5): E5's code part done
  11-25 (real deployment 0 of 9: a person's decision the draft guesses); the line-by-line part
  needs `--judge` (22 model calls, under $0.50).
- A colder set that also hides the feature's page objects (S6); a cold-start slice by novelty.
- The mentor's verdict on a few tests (milestone), which also validates the session's verdicts.
- The run-B hang (an uncapped loop). (Parse failures, A3: closed 11-25, none in 352 runs.)

Design:
- The slot draft with provenance and the required-check set (P14 step 6; P13 item 2).
- A confirmed area for real use: the area / class pick list (P17 step 3); "nothing fits".
- Data for a new area (P12 step 5): free check 11-25, 83% of the data blocks real outputs miss
  have the same key path in an entry elsewhere in the suite (calls: 19%); not built.
- Members for real tickets: written helpers closed (3.16, 3.18); P19 step 1 done (3.21); the
  routes left are P20 (the scout and the guides as rules; it replaces P19 step 2) and the
  planner (P19 step 4, paused).
- Repair: retry timeouts (1d); NEEDS placeholders that end the test early (verdict v2 readability).
- Why ta12 and ta16 got worse with the new drafts: ta16 followed another template; ta12's
  draft barely changed (draft or code drift; 4 runs with `draft_v6`, about $0.20, would settle it).
- The project marker for a new area (no source found: a question for the person).

Decisions waiting on the human:
- Renew the container's Claude CLI login before **2026-12-08**.
- Approval to bring the code into the company environment (open since 10-26). The provider
  stays the Claude Code CLI (no API available) and there is no official conventions doc
  (the human, 2026-11-25).
