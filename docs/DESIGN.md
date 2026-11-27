# Design: the original design, every design tried since, and the design today

As of **2026-11-25**. Part 1 is the design the project was built to; Part 2 lists every
design tried after it, by pipeline stage, with what became of it; Part 3 is how the direction
changed; Part 4 is the design as it stands, with its switches and limits. Numbers are in
`MEASUREMENTS.md`, reasons in `DECISIONS.md`, plans in `PLANS.md`. Sources: `CLAUDE.md`,
`PROJECT_STATUS.md` (PS), and `docs/archive/` (especially `project-overview.md`,
`integration-fit-check.md`, `design-direction.md`, `plan-2026-11-19.md`,
`design-step-status.md`).

---

## Part 1. The original design (built 2026-10-05 .. 11-02)

### 1.1 What it is for

From a ticket (a bug, a feature, a story, a task, a test plan), produce a draft test for a QE
to review: **test code plus its JSON test data**, in the target suite's style, reusing its
base classes, page objects and helpers. A person always reviews and runs the test. The tool
never runs tests against real systems, never writes to the target repo, and never sends
private data out. It is generic: the ticket source, the codebase, the model and the team's
conventions sit behind adapters and config. Built on public code and an invented practice
suite (`standin/`).

Three wishes shaped it (`archive/project-overview.md`): **reuse before writing**; **logic
wherever possible, AI only where needed** (target: a small, cheap model); **nothing private
in or out**.

### 1.2 The pipeline

A **fixed workflow**: code decides the steps and their order.

```
ticket → normalize → draft [AI] → enough info? ── no → questions (a partial draft)
                                     │ yes
                       [a person reviews the draft]
→ query words [AI] → search (BM25 + exact names) → expand through the code → rerank
→ follow-up rounds or the investigator [AI]
→ domain and reuse decision (code: covered / new case / new method / new module)
→ context within a token budget → write the test steps and a data plan [AI]
→ scaffold, data entries, ids and style by code
→ validators → repair loop [AI, capped] → sandbox collect (pytest --collect-only)
→ missing pieces → proposals [AI, opt-in] → reviewer checklist
→ output (file or patch) → [a person reviews and runs it] → read the run's console log
```

| Stage | What it does | Built |
|---|---|---|
| Normalize | GitHub issues, Jira export, pasted Markdown → one `Ticket` | phase 1; pasted tickets for the real suite |
| Draft | `TestCaseDraft`: intent, markers, test kind, deployment, preconditions, steps, expected outcome, variants; `insufficient_info` with questions; a support checklist checked in code | phase 2; self-rated confidence removed 10-08 |
| Index | tree-sitter chunks (a test = function + decorators + markers + parametrize + its JSON entries), static pytest ids (stacked parametrize bottom-first, inherited tests, class variants), a symbol catalog with **page-object property chains**, BM25 with identifier splitting, cached per file | phase 4; inheritance and variants 10-07; import maps 10-26 |
| Retrieval | LLM query rewrite (verified identifiers), BM25 + grep, reciprocal-rank fusion, expansion through the syntax tree, a deterministic reranker (max 3 chunks a file), follow-up rounds; templates (nearest tests with data, by component and test shape) | phase 5; shape 10-08 |
| Reuse decision | domain = a folder (from the ticket's component, else the hits); IDF-weighted word overlap decides covered / variant / method / module; skips narrower deployment gates and legacy classes | 10-08 .. 10-26 |
| Generation | context (template, its entry, target class, helpers, page objects, conventions doc, area guide) under a budget; the model writes steps and an **entry plan**; code copies the class shell, builds entries from the nearest entry (5-step rule), computes ids, formats to the suite's style | phase 6; patches 10-08 |
| Validation | about 27-31 deterministic checks (names and chains exist, imports, base class, assertion object, markers, naming, style, ids vs entries, data keys read and consumed, data shape, placeholders, claims, locators, raw driver, risky patterns, payloads, private terms) as errors (block, feed repair) or warnings (reviewer) | phase 7 and after |
| Repair | the errors go back to the model, at most 3 rounds | phase 7 |
| Sandbox | `pytest --collect-only` of the generated module in a container: no network, read-only repo copy, limits, non-root | phase 7 |
| Missing pieces | names the test needed and the suite lacks, checked against the catalog (missing / exists / close match / owner unknown / not test-side); agent 2 proposes the missing member as a separate patch | 10-23, 10-26 |
| After a run | the QE's console log read into a verdict per test (passed / environment / test problem / check failed / not run / unclear) | 10-08 |
| Suite tools | `check-suite` (the validators over the suite's own tests: calibration), suite map, area guides, mining ticket ↔ test pairs, the eval harness | 10-07 .. 10-23 |

**Bounded agents** inside the workflow (the human, 10-22; a fifth 11-17), each with read-only
tools, step and token budgets, and output checked by code:
(1) investigation (retrieval), (2) missing-piece proposals, (3) repair, (4) log triage
(planned, not built), (5) planning (built, dropped 11-19).

**Around every model call:** secret scrubbing, prompt-injection payloads masked as
`[[PAYLOAD_n]]` (10-08), private terms redacted (10-08), structured JSON output with capped
retries, a usage meter (10-22).

### 1.3 The practice suite (`standin/`)

| Version | Date | What it added |
|---|---|---|
| v1 | 10-05 | invented app, page objects via `nav.<area>.<page>`, base class, decorators, data loader by pytest id |
| v2 | 10-06 | class scaffold and decorator stack, properties, array data files, style rules |
| v3 | 10-06 | per-tenant policy app with a top bar (object save, save / publish / reset), four test shapes, `targets` / `interactions`, placeholders |
| v4 | 10-07 | file policies, an AI browsing agent, inherited tests, tests calling tests, class variants |
| v5 | 10-09 | browser-session limit (a real WebSocket endpoint) |
| v6 | 10-23 | real-suite shapes: defaults row, per-function data files, unittest base, dotted page paths, near-duplicate helpers |
| v7 | 10-26 | mixed and legacy areas, import-time stubs |

### 1.4 Hard constraints and method

Hard constraints 1-9 (no private data, no secrets, generated code only in a container,
read-only targets, no vendor lock-in, no unbounded loops, MIT, no prompt logging by default,
Claude works only inside the repo) and the guardrails are in `CLAUDE.md`. The method of the
design step (measure first, free checks first, one switch at a time off by default, the keep
rule, write the prediction first, don't tune against the result, three kinds of ticket sets)
is in `CLAUDE.md` too.

---

## Part 2. Every design tried since, by stage

"Status": **kept** (on by default), **off** (built, measured, off by default), **removed**
(taken out of the code), **not built** (designed only), **used in runs** (set per run, not the
default). "Measured" points into `MEASUREMENTS.md`.

### 2.1 The draft

| Design | When | What | Status | Measured |
|---|---|---|---|---|
| Partial draft with questions (`skeleton_v1`) | 10-08 | an insufficient ticket gets a draft with numbered questions in place | kept (`draft.skeleton: auto`) | PS |
| Support checklist instead of self-rated confidence | 10-08 | explicit sections, component named, invented numbers, grounding, checked in code | kept | PS |
| Vocabulary in the draft (glossary, known values; `draft_v4`-`v6`) | 10-29 .. 11-02 | ticket words translated into suite words; priority guide; variants only for named values | kept (`knowledge.use_in_draft`) | 3.3: no measured effect |
| **Any ticket kind** (`draft_v7`, `skeleton_v2`) | 11-23, default 11-24 | bug, feature, story, task, test plan; no "steps to reproduce" demanded | **kept** (default) | 3.11: 2 reverse pairs worse; 3.13: ta16 via another template, ta12 unclear (draft or code drift) |
| `draft.area` (folder + base class, proposed / confirmed) | 11-17 | the person confirms where the test goes | built; in the eval the oracle confirms it; real use: typed by hand | 3.6 |
| Slot draft with provenance (stated with a quote / inferred with a source / default / question; starting state, actor, setup variant, data values, checks; ≤ 3 questions) | 11-19 | the draft proposes the person's decisions | **not built** | reverse drafts 3.7 (half of a real test is decisions); 3.13 (deployment: a decision on 9 of 9 real, the draft wrong on all 9) |
| Implied expected result written out as inferred | 11-18 | | not built | |
| `revise <id> "<instruction>"` | 11-09 | revise a draft by instruction | not built | |

### 2.2 Retrieval and knowledge

| Design | When | What | Status | Measured |
|---|---|---|---|---|
| Deterministic reranker | 10-05 | bonuses + per-file cap + minimum tests | kept | 3.1 |
| LLM reranker | 10-05 | | not built (no trigger) | |
| Conditional query rewrite | 10-08 | rewrite only when results are thin | not built (rule would catch 1 of 6) | PS |
| Investigator (agent 1, `investigator_v1`-`v3`) | 10-22 .. 10-27 | read-only tools over the index; cheap-first outputs | off (2.5x cost) | 3.2 |
| Scout (agent 1 rebuilt, CodeScout-style; P20) | 11-27 | scoping with read-only tools over the suite model (`scout/tools.py`: areas, find, outline, callers), at most 15 targets, one read per target with a relevance cut, roles and member hints checked, one explore wave | built, off (`scout.enabled`); not wired into `run` or the eval | |
| Area rules (`guide_v4`; P20 Track B) | 11-27 | meaning-only guides tied to graph names, built with given tests left out (`ticket2test rules`); per ticket distilled and reviewed against the scout's code (`scout/rules.py`) | built, off (`rules.use`); no rules built on the suite yet | |
| Suite map, known values | 10-23, 10-29 | per-area summaries and data values from code | kept (used by the draft and guides) | |
| Area guides, framework guide, guides by Claude Code | 10-23 .. 11-02 | one strong-model call per area; sessions with tools | on (`guides.use_in_generation`), but **no eval run ever read one** (the eval's repo copy is named after the pair and guides are looked up by the repo folder's name; MEASUREMENTS 3.22): never measured. Built from the area's tests, references included (they name the reference's class in 20 of 22). To be **replaced** by `guide_v4` (P20: meaning only, references left out) | 3.2, 3.3 |
| Glossary (tracker → suite words) | 10-29 .. 11-11 | a Claude Code session builds and reviews it | kept | 3.3: no retrieval gain |
| `knowledge.use_in_templates` | 11-11 | glossary markers count as the ticket's components | kept | 3.4 (replay 8 → 9) |
| `knowledge.search_named_classes` | 11-11 | search a class the glossary names | off | 3.4 |

### 2.3 Placement and reuse

| Design | When | What | Status | Measured |
|---|---|---|---|---|
| Template by test shape | 10-08 | kind + action words | kept | |
| Strict "covered" | 10-08 | words must match on their own | kept | PS |
| Class named after the draft's subject | 10-09 | `method_named_min` | kept | PS |
| Narrower gates, frozen classes skipped; component match preferred | 10-26 | | kept | PS |
| `both_means_unspecified`, `kind_fallback`, `classes_from_domain`, `template_class_wins` | 11-05 .. 11-09 | experiments 1-3 | kept (on) | 3.4 (C1 38% → 60%) |
| `kind_as_preference` | 11-10 | | removed | 3.4 |
| Class by summed retrieval scores (`class_from_retrieval`) | 11-10 | | removed | 3.4 |
| `dataless_hit_class` (two forms) | 11-10 | | removed | 3.4 |
| `glossary_class_wins` | 11-11 | | off (open: g12's entry) | 3.4 |
| Class-habit floor | 11-16 | | dropped (fitted to two tickets) | |
| D6: the QE names the nearest test | 11-02 | | not built (justified for placement only) | 3.5 |
| `eval.oracle_template`, `oracle_steps`, `oracle_area` | 11-13 .. 11-17 | diagnostics: give a stage the right answer | eval only | 3.5, 3.9 |
| `eval.oracle_pages` | 11-26 | diagnostic: the page class holding most of the reference's calls goes first among the picker's places; given it, reverse C2 fell 0.24 → 0.19 (choosing, not finding, is the loss) | eval only | 3.17 |
| Area / class pick list for the person | 11-25 | 3 proposals from retrieval | **not built** (free check: holds with neighbours) | 3.11 |

### 2.4 Choosing the members (the specific steps)

| Design | When | What | Status | Measured |
|---|---|---|---|---|
| Helper code in the context (`context_helpers`) | trial | the class's helpers and base methods | kept on, never ablated; "mixed" in the trial (copying) | trial-findings |
| Member cards (D2 small, `context_member_cards`) | 11-11 | one line per callable member | **removed** 11-17 | 3.4 |
| Step plan (D1 small, `step_plan`) | 11-12 | one call maps draft lines to cards | **removed** 11-17 | 3.4 |
| Planner v1 / v2 / v3 / evidence-checked (agent 5) | 11-17 .. 11-18 | the model plans members by lookups (index tools, then file reads, then one conversation); code checks | off; **dropped for real use** 11-19 | 3.6, 3.7 |
| Planner calling a real coding agent | 11-17 | | rejected by the human | |
| New-area base by code (`generate/newarea.py`) | 11-17 | an unused base named by the component | built, unwired (fired 0 of 15) | 3.6 |
| Usage table (`index/usage.py`) | 11-17 | each test's calls in order, counted per class and folder | built, not used by the pipeline | 3.6 |
| Picking from the usage table (`generate/pick.py`) | 11-17 | one call picks rows per line | parked | 3.6 (0.42) |
| Contract card by code | 11-18 | base lineage + family majority | not built | 3.7 |
| **Suite model** (`suitemodel/`, SQLite) | 11-20 | nodes with facts, resolved edges (calls, writes, leads to, related), queries | **built** (used by the picker) | 3.9 |
| **Per-step picker** (`generate.picker.*`) | 11-20 .. 11-23 | route each line to a place, pick from a short list or NONE; `soft_gaps`, `branches`, `made_pages`, `more_rounds`, `two_level`, `outside_members`, `couse_round` | off (all switches) | 3.10, 3.11 |
| `picker.new_area_only` | 11-24 | the picker only where the area has no tests | off (in the style bundle) | 3.11 |
| Gap suggestions by words | 11-25 | 3 suggested members per NEEDS gap | not built (fails) | 3.11 |
| Label text of page objects as a search signal | 11-23 | | parked | |

### 2.5 Writing and repair

| Design | When | What | Status | Measured |
|---|---|---|---|---|
| `generate_v2`-`v6` | 10-06 .. 11-02 | entry plans, outcome checks, placeholders, missing list | `generate_v6` is the config default | |
| **`generate_v7`** | 11-19 | the template is a style example only; a confirmed area as facts; **no substitution**: a missing step is `raise NotImplementedError("NEEDS: ...")` + a `missing` row | **used in runs** (not the default) | 3.8 |
| **`repair_v3`** | 11-19 | never substitute, never remove a check, never change an expected value; members listed | **used in runs** (default `repair_v2`) | 3.8 |
| `repair.keep_checks` | 11-19 | a round that loses a check is refused; one round | off | |
| Warning-started repair rounds | trial | some warnings start a round | kept on (`claims`, `unread_subkeys`), never ablated; "mixed" in the trial | trial-findings |
| `generate_v8` | 11-24 | the area's docstring and comment habit | off (in the style bundle) | 3.11 |
| Sonnet API writes the code | 11-13 | | dropped | 3.4 |
| Sample and select (D5) | 11-02 | | not built (needs running tests) | |

### 2.6 Shell and style

| Design | When | What | Status | Measured |
|---|---|---|---|---|
| Class shell copied from the template in code | 10-08 | imports, decorators, base, setup from the template class | kept | |
| `generate.area_scaffold` | 11-17 | a new area's test on the confirmed base; imports by general rules | used in runs (off by default) | 3.6, 3.7 |
| **Skeleton** (`generate.skeleton`) | 11-19, fixed 11-24/25 | the shell from the suite's conventions (markers where the scope keeps them; setup from same-base classes in the folder, "none" counts; the writer's setup where the area has tests; not on existing classes; imports for every name the head uses) | off (in the style bundle) | 3.8, 3.11 |
| `skeleton.nearest_scope` | 11-19 | conventions from the nearest parent folder | removed (no change) | 3.8 |
| **`generate.area_values`** | 11-25 | priority from the draft, component from the parent folder's other areas, project left to the person; indent and data layout not from another area's file | **kept** (default 11-25) | 3.11 (pilot), 3.12, 3.14 |
| Local style for patches (`style.follow_local`) | 10-26 | | kept | |
| Guarded area style (`style.area_majority`) | 11-26 | a new file in an existing area: the area's majority indent and quotes, unless rare in the suite or split in the area | **on** (free code-only change) | 3.19 |

### 2.7 Data

| Design | When | What | Status | Measured |
|---|---|---|---|---|
| Entries built from the nearest entry (5-step rule) | 10-06 | the model chooses sections and changes; code copies | kept | review 11-17: holds for the suite |
| Base entry from the class's entries; other entries in context | trial | | kept on, never ablated | |
| Convention sections copied by code | trial | sections every entry of a file has | kept | |
| Dataless templates | 11-09 | a class with no data gives a template without an entry | kept | 3.4 |
| `generate.seed_floor` | 11-12 | code keeps the base's seed sections | kept (unproven) | 3.4, 3.7 |
| Data for a new area from entries elsewhere, values flagged | 11-18 | | not built | 3.13: 83% of missed real blocks exist elsewhere |
| A custom-key habit rule | 11-25 | | not built (no safe source) | 3.11 |

### 2.8 Validation and missing pieces

| Design | When | What | Status | Measured |
|---|---|---|---|---|
| `data_shape`, `page_locators`, `raw_driver`, `constructed_pages`, `star_imports`, `risky`, `hooks`, `path_strings`, `variants`, `constants` | 10-08 .. 10-26 | | kept | PS |
| Validator audit fixes (5 settings, 9 tool-gap patterns) | 11-17 | the validators understand more of the team's patterns | kept | 3.6 (105 of 171 files clean) |
| `gaps` warning (lists NEEDS placeholders) | 11-19 | | kept | |
| **`validation.unseen_names`** | 11-25 | a name no class defines and no code uses is an error | **kept** (default 11-25) | 3.11, 3.12, 3.14 |
| A validator that rejects NEEDS placeholders | 11-19 | | not built | |
| Fail-closed chain resolver | 11-19 | every chain step resolved or a declared gap | not built (unseen_names is a first form) | |
| Agent 2 proposals (existing classes) | 10-26 | one missing member as a patch; regenerate | off by default; on in the runs (private config) | 3.2, 3.10 |
| **Lever B: helpers on the new test class** (`proposals.new_class_helpers`) | 11-23 | a helper method on the new class from existing members | off; stubs rejected | 3.11 |
| Helper writer shown the framework near the base (`proposals.helper_candidates: near_base`, `proposal_helper_v2`; suite model schema 2 with test-class helpers) | 11-25 | the base's framework dependencies, ordered by reliance and the gap's words; in-body imports of suite names | off: helpers become real and used, but do other work than the area's (3.15); two verdicts fail the reasonable-output rule (3.16, 3.18) | 3.13, 3.15, 3.16, 3.18 |
| Helper checks (`proposals.helper_checks`): calls fit their definitions, a helper the test relies on can finish and fail, a one-call wrapper becomes that call | 11-26 | 0 false alarms on 29 reference helpers | off: the second verdict was worse (5 of 11 sound) | 3.18 |
| Coverage check (one model call) | trial | is the draft already covered? | off | trial-findings |

### 2.9 Running and measuring

| Design | When | What | Status |
|---|---|---|---|
| Eval harness, leave-one-out copies, mining | 10-06 .. 10-26 | | kept |
| Golden runs: `--repeat`, `--resume`, `golden-rescore`, report per run | 11-05 .. 11-10 | | kept |
| Cold sets (`hide`), new sets with kinds | 11-16 .. 11-18 | | kept |
| Detached runs with checkpoints (`crun.sh`, `ckpt.py`) | 11-20 | | kept |
| Per-stage timings | 11-23 | | kept |
| Two tickets at a time (`eval.golden_parallel`) | 11-16 | | kept at 1 (slower when 2) |
| Retry a timed-out model call inside the run | 11-25 | | not built |

---

## Part 3. How the direction changed

| Date | Direction | Why it changed |
|---|---|---|
| 10-05 .. 10-27 | **Build the pipeline** on the stand-in; port to the real suite; calibrate | |
| 10-27 .. 11-02 | **Trial on real tickets**, fixing run by run | each fix answered the last run; nothing measured; paused 11-02 |
| 11-02 .. 11-12 | **Measure first**: a golden set, criteria, error analysis, one switch at a time | ten changes moved nothing beyond noise |
| 11-12 .. 11-16 | **Fix the yardstick**, then diagnostics that give a stage the right answer | |
| 11-16 | The goal stated: the team's style **also with no similar test**. The tool is a *template adapter*; direction: **compose from the framework**, a planner that chooses members by lookup | `cold-area`: no template → wrong area, C2 0.00; `right-steps`: given the members, the writer reaches 0.85 |
| 11-17 | Planner built and failed (twice); calling a coding agent rejected. **Minimize the human's part, don't remove it**: the draft proposes, the person confirms | every attempt to decide alone hit what the ticket and the code can't say |
| 11-19 | **Who owns which job**: convention → code; which members exist → code; steps, data, members per step → the model proposes; intent → the person confirms. Order: prompts, diagnostics, skeleton, suite model, picker, slot draft | the review and the research (`archive/plan-2026-11-19.md` §9) |
| 11-20 .. 11-24 | **Grounding** is the lever (given members: real 0.04 → 0.63); suite model, picker, levers A-C | the picker helped a little cold, hurt warm; words don't find the members |
| 11-24 | **"Better" = the team's style**, readability included | the human |
| 11-25 | **Picks from short lists**: code does convention, the person picks the few things only they know (area, class) from proposals, the model writes the steps | free checks: a pick list holds the area/class with neighbours; word suggestions for members fail |

---

## Part 4. The design today (2026-11-25)

### 4.1 One configuration (since 2026-11-25)

The style bundle with `area_values` and `unseen_names` became the default after the held-out
check agreed (MEASUREMENTS 3.14; commit `a96e17e`). The "R1 settings" and the separate bundle
settings are history; runs now use the defaults plus the eval's oracle area.

| | Default (`config.yaml`) |
|---|---|
| Draft | `draft_v7`, `skeleton_v2` |
| Writer / repair prompts | `generate_v8` / `repair_v3` |
| Area | confirmed by a person in `run`, by the oracle in the eval (`eval.oracle_area`); `area_scaffold` on |
| Shell | `skeleton` (the suite's conventions), `area_values` (priority from the draft, component from the parent folder, project from config); a new file in an existing area in the area's guarded majority style (`style.area_majority`, 11-26) |
| Members | template + context; the picker only where the area has no tests (`soft_gaps`, `new_area_only`; wired in the eval only) |
| Validation | `unseen_names` on (fixed 11-25: the assertion object's methods and decorator-injected attributes are not flagged) |
| Proposals | off by default; on in the private config |
| Seed floor, reuse switches 1-3, `use_in_templates`, guides, glossary, helper code in context, warning-started repair | on |
| `keep_checks`, `new_class_helpers`, planner, investigator, `draft.analysis`, `scout.enabled`, `rules.use` | off |

### 4.2 Real use versus the eval

| | In the eval | In real use (`run`) |
|---|---|---|
| The area (folder, base) | given by the oracle | typed by a person into the draft, or not given (then the template's area) |
| The picker | wired | **not wired** |
| Drafts | cached per ticket and prompt version | made and reviewed per ticket |
| The questions step (`skeleton`) | off | on (`auto`) |

### 4.3 What holds, what doesn't (from the measurements)

- **Holds:** the fixed workflow; the index, catalog and suite model; entries built by code
  from the nearest entry; the validators and the sandbox; placement and the class's routine
  when the area is given; style improvements by code.
- **Doesn't yet:** choosing the specific members (real tickets about 0.15-0.26 calls recall
  against 0.63 when the names are given); a new area's own helpers and seed data; data
  precision (custom keys) where the area is hidden; NEEDS placeholders that stop the test
  early; marker values for a new area (project has no source).
- **Known limits** (since 10-26): a real but wrong member passes every check; a member needing
  a new locator can't be proposed; constructor-built pages aren't typed; dynamic code is
  partly invisible; data outside JSON files and languages other than Python aren't supported.

### 4.4 Where the design goes next

Since 2026-11-27, second plan (`PLANS.md` P20): two tracks feed one spec. A scout reads the
suite model with read-only tools and keeps at most 15 checked targets, each with its role
(structure: where the test goes, which members). The area guides, rebuilt as meaning only and
tied to graph nodes, are distilled for the ticket and reviewed against the graph and the
scout's code (meaning: the rules a ticket doesn't state). Code sorts the data fields by kind
and asks the person only the scenario fields, each with a proposed value. The person edits the
spec at the draft review; the writer takes it as is. The flow: ticket, analysis, the two
tracks, then the draft, retrieval and the writer as before: the tracks enrich the ticket and
replace no stage (the human, 11-27). The reason (MEASUREMENTS 3.21): the
analysis is faithful to the ticket but places a real ticket poorly, and a real ticket holds
little of its test's values.

The P19 text below is kept for the record (its step 1, the analysis, is P20's input).

Since 2026-11-27 (`PLANS.md` P19): more clues from the ticket, read against a summary of the
codebase built from the suite model, checked and edited by the person in the draft review, and
given to the writer as sourced facts; similar tests stay context only. The reason (MEASUREMENTS
3.20): warm, the writer is shown most of a reference's steps (0.71) and makes about half
(0.38); cold, no other test holds them. The planner is paused for the steps no context holds.

The P18 proposal of 11-25 below is kept for the record; its triage and contract parts are not
being pursued now.


Proposed 2026-11-25 (`PLANS.md` P18, waiting on the human): move the centre from "find
similar tests and members, then write" to "triage the ticket, take the frame from the
framework's consumers, ask the person the few decisions, and write against that". By stage:
- **Index:** an engine card (keys a shared data-driven function reads). Measured 11-25: the
  framework's code names every data section a test uses but predicts none of its body's calls,
  so a base contract adds nothing to what config and the skeleton give (MEASUREMENTS 3.13).
  Product code is not in the container's copy.
- **Triage (code):** covered (by meaning and context) → a JSON-only engine row → a method in an
  existing class → a new class → a new helper.
- **Draft:** confirmed slots with their source (area, deployment, project, context).
- **Generation:** the frame from the contract, not a neighbour; gaps as named helpers whose
  bodies hold the NEEDS, so the test reads end to end.
- **Validation:** call arguments against signatures; the check rule by area habit.
- **Measure:** labelled triage outcomes, a value score, a realistic cold set, the blind try with
  minutes.
The picker stays off; P17's pick list and slot draft become P18 step 3.
