# Decisions: every recorded decision, in one place

Every decision recorded in the project's documents, oldest first, as of **2026-11-25**.
"By" says who decided: **human** (the project owner), **rule** (a project rule in
`CLAUDE.md`), or **work** (decided during the work from a measurement, and recorded). "Now"
says whether it still holds: **holds**, **replaced** (by a later row, named), or **reversed**.
Evidence and numbers are in `MEASUREMENTS.md`; the plans they belong to in `PLANS.md`.
Sources: `PROJECT_STATUS.md` (PS), `CLAUDE.md`, and the files in `docs/archive/`.

---

## 1. Scope, goal and how the work is done

| Date | Decision | By | Why | Now |
|---|---|---|---|---|
| 10-05 | Phases run strictly in order | rule | CLAUDE.md rule wins over a "Phase 3 in parallel" note | holds for the build phases |
| 10-05 | Tests are mostly browser UI (85-90%), some API, a few hybrid; UI generation is in scope | human | the target suite's shape | holds |
| 10-05 | Hard Constraint 9: Claude works only inside the repo; temp files in `.scratch/` | human | isolation | holds |
| 10-05 | Generic placeholder marker values and a Jira-style ticket-id regex in config; priority values lowercase `p0`-`p3` | human | no real values in the repo | holds |
| 10-06 | Keep LLM use to a minimum; no LLM reviewer step; semantic gaps via a stronger prompt and deterministic warnings | human | predictable, cheap, checkable | holds (the verdict sessions are outside the tool) |
| 10-07 | The real scope also covers an AI browsing agent (prompt injection, APIs) and file-policy enforcement; reuse dominates (base classes, helpers, tests calling tests, class variants) | human | the real suite | holds |
| 10-07 | Prefer logic over the LLM; mask prompt-injection payloads from our own LLM; patch output (new case, new method) approved | human | safety and reuse | holds |
| 10-08 | Fail-before / pass-after is out of scope (QE runs tests against deployed builds); reading the QE runner's console log covers it | human | what QE needs | holds |
| 10-08 | Load and performance tests are out of scope | human | | holds |
| 10-08 | Step 6 (run generated API tests in the sandbox) replaced by reading the real run's console log | human | the real suite runs through its own wrapper on remote browsers | holds |
| 10-22 | Bounded agents inside the fixed workflow: (1) investigation, (2) missing-piece proposals, (3) repair, (4) log triage; read-only tools, budgets, everything checked by code | human | | holds; (5) added 11-17 |
| 10-26 | Correctness rules always hold; cosmetic rules follow the area's local style | human | mixed old and new code | holds |
| 10-26 | A patch into an existing file uses that file's own style and never reformats existing lines | human | | holds |
| 10-26 | Areas that drive the browser directly are legacy, out of scope for generation ("covered" detection still runs); in mixed areas new methods only in classes that use page objects | human | don't copy old code | holds |
| 10-26 | Pages built by constructors only where the class already does, always flagged | human | | holds |
| 11-02 | Pause the trial loop on the real suite for a research and design step | work | each fix answered the last run; no yardstick; more model calls without control | holds (became the design step) |
| 11-12 | Claude may run golden runs and masked scripts in the container (podman exec, background, one at a time, read only printed counts); each paid run needs the human's yes | human | | holds |
| 11-13 | Never run the Sonnet API (or above) in the container without the human's permission, each time | human | one run cost ten times a Haiku run | holds |
| 11-16 | **The goal:** tests in the suite's, team's and codebase's style, also with no similar test or area to copy from; similar tests are help for style, not the skeleton | human | | holds |
| 11-16 | The no-template case is the measure that matters | work | the goal | holds |
| 11-16 | **Don't tune against the result**: the golden set is for measuring and diagnosing; no change derived from single tickets and scored on them | human | the seven placement rules traded tickets | holds (method point 8) |
| 11-16 | Write the prediction before the run | work | so a result can't be explained to fit afterwards | holds (method point 9) |
| 11-16 | Prefer diagnostics that give a stage the right answer over rules that patch a miss | work | `right-template` settled in one run what seven rules couldn't | holds |
| 11-16 | No more context hints, no more placement rules, no stronger generation model | work | each was measured and moved nothing | holds |
| 11-17 | A fifth bounded agent: planning | human | to build the planning step | holds in the rule; the planner itself dropped 11-19 |
| 11-17 | The planning step does **not** call a real coding agent | human | the project would be no more than a validator a coding agent calls; the tool's own steps must do the work | holds |
| 11-17 | **Minimize the human's part, don't remove it**: the draft proposes what the tool can't know (area, base class, missing information, specific steps, checks, data values); the person confirms or corrects | human | every attempt to decide everything alone hit something the ticket and code can't say | holds |
| 11-19 | The model is treated as an API (small, cheap); the CLI is only a stand-in path; no CLI-only features | human | | holds |
| 11-20 | Every run has checkpoints and survives a lost connection (`crun.sh`, `--resume`, `golden-rescore` per pair, `ckpt.py`) | human | the machine may disconnect | holds |
| 11-23 | Tickets are any tickets (features, stories, tasks, test plans), not only bugs | human | the scope was never bugs only | holds |
| 11-23 | **Two verdict judges**: the suite-reading Claude Code session is the routine judge (any time, any number, fixed rubric, counts only); the human's mentor (a real QE) only at milestones, on a few tests, also checking the session agrees | human | the mentor's time is scarce | holds |
| 11-23 | Direct API for speed dropped for now | human | no API key | holds |
| 11-24 | **"Better" means follows the team's style**, readability and maintainability included (a teammate can read the test and its steps) | human | | holds |
| 11-25 | Rust support (Phase 9) is out of scope | human | | holds |
| 11-26 | **Reasonable output is kept**: a change whose added output a judge finds reasonable (it means something sensible for the ticket) and that makes nothing worse is kept, even when reference-match recall doesn't move; the verdict's pass rule is written before the reply | human | the reference-match criteria score a valid other route as zero (11-17: equivalent routes took C2 from 0.47 to 0.62) | holds; first use: the helper verdict (MEASUREMENTS 3.16) |
| 11-27 | **P19**: clues first (a ticket analysis with a codebase summary from the suite model), the person edits, the writer chooses with them; tests are context only (no "covered", no precedent as the base) | human | warm the writer is shown 0.71 of a reference's steps and makes 0.38; cold no other test holds them (MEASUREMENTS 3.20) | holds |
| 11-27 | The planner is paused, not dropped: 12 minutes a ticket is acceptable if it pays; it may also write helpers from members it read | human | | holds |
| 11-27 | No embeddings; no word matching for members: the model reads and understands, code decides what it is shown | human | | holds |
| 11-27 | Product code tried only if it costs nothing (already in the container's copy); the codebase won't change | human | | holds |
| 11-27 | **P20**: a CodeScout-style scout over the suite model (agent 1 rebuilt) and the area guides as rules handled the TrajSpec way (distilled for the ticket, reviewed against the graph and the scout's code), merged into one spec the person edits and the writer takes as is; replaces P19 step 2 | human | the research (`research-findings.md`); the analysis places real tickets poorly (area 4 of 9, page 1 of 4, MEASUREMENTS 3.21) | holds |
| 11-27 | The guides are rebuilt, not patched (`guide_v4`): meaning only (purpose, rules, behaviours, data meaning, pitfalls), each item tied to graph nodes; no paths, nothing the graph already holds. For the training areas first; the others when P20 shows the guides help | human | the old guides mix meaning into path-based lists the graph now covers | holds |
| 11-27 | Guides for the eval are built with every training reference left out; a cold run gets no guide for its hidden area | work | a guide written from an area's tests describes those tests | holds |
| 11-27 | The P20 tracks enrich the ticket and replace no stage: ticket -> analysis -> Tracks A and B -> draft -> retrieval -> (planner) -> writer; the tracks run before the draft, on the ticket and its analysis | human | the first scout reading judged it as a replacement for retrieval; it was meant as more context for the ticket | holds |
| 11-27 | The area rules stay out of the draft (`rules.use` off) | rule (the pass rule written before the verdict) | 58% of 36 rules true against the 70% needed (MEASUREMENTS 3.26); the guide's own rules alone would pass, the review's changes did worse: to be checked on other tickets | holds |
| 11-27 | Areas are matched by file, not folder, wherever a guide or rules guide is looked up | work | the suite map splits an area over 300 tests into one sub-area per module; by folder the 22 references matched 1 area instead of 12 | holds |
| 11-27 | Values the ticket can't give are sorted by code (placeholders, filler adapted from the area's entries, markers from `pytest.ini`, the ticket's literals); only scenario fields go to the person, each with a proposed value | human | a real ticket holds 7% of its reference's values (MEASUREMENTS 3.21) | holds; P20 step 1 counts how many fields a test that leaves the person |

## 2. Models and cost

| Date | Decision | By | Why | Now |
|---|---|---|---|---|
| 10-05 | SDKs `anthropic` and `google-genai` approved; the Claude Code CLI is the default provider (no API key); Gemini config-only | human | | holds |
| 10-06 | Sonnet for every LLM step; `step_models` kept but empty | human | Haiku for retrieval was worse, slower, not cheaper through the CLI | **replaced**: runs since 10-22 use Haiku 5.5 by environment; the stated target is a small model (11-19) |
| 10-22 | Haiku 5.5 matches Sonnet 5.5 on the mechanical metrics; config default stays Sonnet, runs set Haiku | work | | holds |
| 10-23 | Area guides: one strong-model call per area, a $50 ceiling, a budget guard before every call | work | | holds; 11-27: the switch is on, but no eval run ever read a guide (the eval's repo copy is named after the pair, and guides are looked up by the repo folder's name; MEASUREMENTS 3.22), so the guides were never measured; `guide_v3` replaced by `guide_v4` (P20) |
| 10-23 | Opus guides don't beat Sonnet guides; Sonnet stays the guide model | work | twice the price for no gain | holds |
| 11-13 | A stronger model for generation is dropped | work | `sonnet-generate`: no gain at ten times the cost | holds |
| 11-25 | The tool keeps calling the model through the Claude Code CLI for now; no official conventions doc exists | human | no API available | holds |
| 11-25 | No more realistic cold set for now (S6, P18 4c) | human | the current sets already show where the tool fails | holds |
| 11-25 | No triage-label yardstick on test-plan items (P18 4a) | human | they cover one area and have no existing tests | holds |
| 11-25 | Free code-only changes are kept on a clean free check, without paid runs or the per-ticket keep rule; a new blocking validator rides along in the next paid run | human | they change nothing a free replay can't show | holds (CLAUDE.md method point 4) |
| 11-25 | A new test follows the area's own style, so others can read and debug it like its neighbours; the team's majority only where the area's style is extreme | human | readability and debugging in the suite it joins | holds (refines 10-26) |

## 3. Pipeline and design

| Date | Decision | By | Why | Now |
|---|---|---|---|---|
| 10-05 | Component inferred from the ticket text (labels as hints); "unknown" never a reason for insufficient info | human | | holds |
| 10-05 | Retrieval expansion uses syntax-tree references, not regex | human | | holds |
| 10-05 | An LLM reranker planned, not built (only if data shows ranking misses) | work | | holds (never built) |
| 10-06 | Seed only what the scenario reads or needs | human | | **partly reversed**: the seed floor (11-12) copies seed sections back |
| 10-06 | Final style check against the real codebase deferred to integration; tuning on the stand-in stops (Phase 6 closed) | human | it would fit an invented codebase | holds |
| 10-06 | Two validator rules from the human's review: unread seed/expectation keys rejected; checks must touch what the name claims | human | | holds |
| 10-06 | `ruff` is a runtime dependency (formatting generated code); data entries written as an array | human | | holds |
| 10-08 | Domains are folders (markers aren't domain-specific) | human | | holds |
| 10-08 | The reuse decision is code (covered / new case / new method / new module); the LLM writes only new code or plans a case | work | | holds |
| 10-08 | Conditional query rewrite not built; rewrite stays on | work | the best rule would catch 1 of 6 helped tickets | holds |
| 10-08 | The LLM's self-rated confidence removed; a support checklist checked in code instead | human | a model scoring its own output isn't trustworthy | holds |
| 10-08 | "Covered" made strict | work | false "covered" dropped 4 tickets silently | holds |
| 10-09 | A method also goes to a class named after the draft's subject | work | two browser-limit tickets became modules by a hair | holds |
| 10-09 | Keep the stand-in's UI-share floor at 75% | human | | holds |
| 10-23 | The real loader merges a defaults row shallowly (`data.defaults_merge: shallow`) | human | | holds |
| 10-26 | No page locators in tests; no raw driver in UI tests | work | held-out finding, fixed with its own dev case | holds |
| 10-26 | Known limit recorded: a real but wrong member passes every static check | work | a rule would key on one ticket's words | holds (still a limit) |
| 10-27 | The investigator stays optional (off) | work | more gaps found at about 2.5x calls and cost | holds; 11-16 "stays off, its tools reused" |
| 11-10 | `kind_as_preference` and summed retrieval scores (`class_from_retrieval`) removed | work | each lost tickets, gained none (replays) | holds |
| 11-10 | The "best test has no data" placement rule (`dataless_hit_class`) removed, in both forms | work | gained g04, lost g11 | holds |
| 11-11 | `knowledge.use_in_templates` on by default | work | recorded replay 8 → 9 | holds |
| 11-11 | `search_named_classes` and `glossary_class_wins` off | work | 9 vs 9 on replays | holds (glossary_class_wins open: g12's entry wants a person's look) |
| 11-11 | Placement can't be tuned further on 15 tickets | work | seven rules, each traded a ticket; one ticket of run-to-run noise | holds |
| 11-12 | D1 (helpers chosen, not written) paused | human | `step_plan` and member cards moved nothing | holds |
| 11-12 | `seed_floor` on by default (keep rule) | work | C3 better on 3 tickets, worse on none | holds, **unproven**: found and judged on the golden set; stays so the yardstick doesn't shift |
| 11-16 | The class-habit floor dropped | work | fitted to two tickets; needs neighbours | holds |
| 11-16 | D6 (the QE names the nearest test) justified for placement only | work | from a diagnostic, not a fitted rule; does nothing without a neighbour | holds (not built) |
| 11-16 | Direction: compose from the framework, don't adapt a neighbour | work (agreed) | `cold-area`, `right-steps` | **replaced** by "minimize the human's part" (11-17), then the style goal (11-24) |
| 11-16 | The investigator stays off, not alongside the planner; its tools reused | work | two exploring loops per ticket | holds |
| 11-16 | `eval.golden_parallel` stays at 1 (two runs of a ticket together) | work | each run became slower; two timed out | holds (re-confirmed by the human 11-25) |
| 11-17 | Build the planning step (Phase B), first slice behind `generate.planner.enabled` | human | assumptions 1 and 2 held | **reversed** 11-19 (dropped for real use) |
| 11-17 | `generate.step_plan` and `generate.context_member_cards` removed | work | measured, moved nothing | holds |
| 11-17 | The three team questions, first answers (set aside until the mentor is asked): Q1 helpers come first, in the team's style; Q2 the tool proposes missing helpers (in the test's own class), and may change a close helper while keeping its old behaviour; Q3 a guess, flagged, made of values that exist | human | | provisional |
| 11-17 | The new-area base by code (`generate/newarea.py`) left unwired | work | fired on 0 of 15 | holds |
| 11-17 | `draft.area` (proposed and confirmed) and `generate.area_scaffold` built | work | per "minimize the human's part" | holds (off; the eval's oracle stands in for the person) |
| 11-18 | **Three sets, as in ML**: training (diagnose, tune), validation (look once per kept change), blind (last); real tickets mixed with reverse-written ones in the style of real ones; validation at most a third reverse; blind real only; scores by kind | human | stop tuning on what is measured | holds |
| 11-18 | Test-plan items are valid pairs, marked `test-plan`, scored apart | human | the only person-written drafts | holds |
| 11-18 | The warm baseline on the training set stopped and re-run fresh later | human | it re-measured the neighbour case and blocked the fixes | holds (re-run 11-23) |
| 11-18 | Scoring changed: a reference call counts as resolved or as written; checks recall, precisions added | work | the review: a new class scored about 0 | holds |
| 11-18 | The code-built candidate list and the picker parked, not dropped | human | measured warm, old scorer, vague lines | **replaced** by the picker build (11-20..23) |
| 11-18 | An implied expected result is written out and marked inferred for the person to confirm | human | | holds (not built) |
| 11-19 | **The planner is dropped for real use**; run B kept as a reference only | human | about 12 minutes a ticket against 5-6; looked more without choosing better | **replaced** 11-27: paused, not dropped (P19 step 4) |
| 11-19 | Seed floor stays on after run A | work | prediction failed | holds |
| 11-19 | The suite model combines what exists, definitions and a directed graph (not one or the other) | human | | holds (built 11-20) |
| 11-19 | Restoring the suite copy's git history is not worth it | human | | holds |
| 11-19 | The prompts step: `generate_v7` (no substitution, NEEDS placeholders, area as facts) and `repair_v3` built, off | work | prompt review | holds (used in every run since; not the default) |
| 11-21 | `generate.picker.enabled` stays off | work | three reverse pairs worse in both runs | holds |
| 11-21 | `soft_gaps` stays with the picker; `branches`, `made_pages`, `more_rounds` off | work | per-fix counts | holds |
| 11-22 | `two_level` off; the picker not kept (it picks well among what it is shown, nothing finds the right page) | work | three runs | holds |
| 11-22 | `outside_members` off | work | the member is lost among hundreds | holds |
| 11-22 | Run the levers in order A, B, C; the human's yes for B and C | human | | done |
| 11-23 | `couse_round` off | work | 0 of 4 co-use picks a reference call | holds |
| 11-23 | Lever B: helpers go on the new test class; "C2 one level down" added as a new column (C2 unchanged); new helpers named on the checklist, nothing to ask the mentor | human | | holds |
| 11-23 | The training set (`train.json`, `train-cold-area.json`) is the yardstick; the 15-ticket `golden.json` retired | work (correction) | most of its references weren't written for their ticket | holds |
| 11-24 | The picker with `soft_gaps` stays off; no held-out check | work | failed on the training set warm | holds |
| 11-24 | `draft_v7` / `skeleton_v2` (any ticket kind) are the default, before any further run | human | a scope error to fix | holds, though they made 2 reverse pairs worse on the cold set (open) |
| 11-24 | `proposals.new_class_helpers` stays off; a helper that only raises is never accepted | work | 42 of 46 accepted helpers were stubs | holds |
| 11-24 | Picker only where the area has no tests (`picker.new_area_only`), in the style bundle | work (the human asked why) | helped cold, hurt warm | holds (off by default) |
| 11-24 | Skeleton: setup from the classes on the same base in the folder first, "none" counts; the writer's own setup kept where the area has tests; no skeleton when the test is spliced into an existing class | work | free shell checks and pilots | holds (off by default) |
| 11-24 | Docstring and comment habit: "as the area does" (not "always comment") | work | the suite comments 7% of tests; one folder most | holds (`generate_v8`, off) |
| 11-25 | `generate.area_values`: priority from the draft, component from the parent folder's other areas, project left to the person; indent and data layout not from another area's file | work | marker-source check against the references | holds (off) |
| 11-25 | `validation.unseen_names`: a name no class defines and no suite code uses is an error | work | caught invented names in 7 of 18 real runs, 0 false alarms on 210 reference names | holds (off) |
| 11-25 | `area_values` and `unseen_names` pass the keep rule on the cold set with the bundle; they go with it to the held-out check (not the default yet) | work | real header values better on 3 pairs, invented names 7 → 1, nothing worse beyond a pair (MEASUREMENTS 3.12) | holds |
| 11-25 | The held-out set agrees: the style bundle with `area_values` and `unseen_names` is kept, to become the default | work (the rule written before, MEASUREMENTS 3.14) | nothing worse; shell 4 pairs better; invented names 11 → 0 runs | holds |
| 11-26 | A new file in an existing area takes the area's majority indent and quotes, guarded (rare in the suite or split in the area -> the suite's majority); `style.area_majority` on | human's rule 11-25, measured | free code-only change: never worse on the references, quotes 16 → 20 of 22 (MEASUREMENTS 3.19) | holds |
| 11-26 | No page pick list from the person for now; `eval.oracle_pages` stays a diagnostic | work | given the right page, the picker chose correct members but few of the needed ones, and reverse C2 fell (MEASUREMENTS 3.17) | holds |
| 11-26 | `proposals.helper_candidates: near_base` stays off | work (keep rule) | helpers become real and used (8 of 18 real runs) but redo 1 of 34 hidden helper uses; no pair better, 2 reverse pairs worse (MEASUREMENTS 3.15) | reopened 11-26 under the reasonable-output rule; **holds** after two verdicts (3.16: 10 of 16 sound; 3.18 with the helper checks: 5 of 11, tests no better): off, with `new_class_helpers` and `helper_checks` |
| 11-25 | Gap suggestions by words not built | work | 1-2 of 95 real gaps | holds |
| 11-25 | No custom-key habit rule | work | a hidden area's habit is unknown; the suite's pulls the wrong way | holds |
| 11-25 | Fix the verdict's top fault (the class header) before making the bundle the default: one cold run with `area_values` + `unseen_names`, then one held-out look for both | human | one held-out look instead of two | holds |

## 4. Measurement and data

| Date | Decision | By | Why | Now |
|---|---|---|---|---|
| 10-06 | Lean Phase 8 baseline; the LLM judge reported as UNVALIDATED until hand-labelled | human | | holds (judge superseded) |
| 10-08 | Judge prompt v2: config defaults are neutral | work | all "partly" verdicts cited defaults | holds |
| 11-02 | A golden set of real tickets with the test a person wrote, k runs each, criteria C1-C8, pass@1 and pass^k | work | no yardstick before | **replaced** by the training / validation sets (11-18, 11-23) |
| 11-12 | **The keep rule**, judged per ticket in both runs: the targeted tickets improve, none gets worse, no other criterion falls by more than one or two runs; a pass-rate gain alone isn't required | work | pass rates moved within noise | holds (method point 4) |
| 11-16 | Cold sets (`class`, `area`) via the `hide` field, new pair ids | work | the no-template measure | holds (`area` is the cold yardstick) |
| 11-17 | Distrust the yardstick itself: no design decision rests on numbers from atypical, parked references with a calls-only score until the measure is fixed | work | the design review | holds |
| 11-18 | Reverse pairs are read apart, never pooled with real ones | work | reverse tickets carry more than real ones | holds |
| 11-20 | Cold runs re-scored after the scorer fix; old reports kept | work | the scorer resolved against the wrong index | holds |
| 11-25 | The verdict built the way it was last time (`verdict_sheet.py`, folder `verdict/`, key beside it); 5 real hidden-area tickets drawn by seed | human | simpler | holds |

## 5. Safety and privacy

| Date | Decision | By | Why | Now |
|---|---|---|---|---|
| 10-05 | No secrets in the repo; secret scrubber on prompts and outputs | rule | | holds |
| 10-06 | The sandbox image may be built from public images and PyPI | human | | holds |
| 10-07 | Sandbox calls get an empty registry-credentials file (`--pull=never`) | work | an expired login broke local images | holds |
| 10-08 | A private-terms list redacted from every request; `privacy-scan` before commits | work | | holds |
| 11 (rule) | Never write the real suite's names; scripts over private output print counts and yes/no only, checked on the stand-in first | rule | | holds |
| 11-25 | Error text is masked by keeping only a fixed list of safe words | work | an ad-hoc mask let a test name and a class name through | holds |
