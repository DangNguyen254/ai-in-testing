# Measurements: what is measured, how, and what every run and check showed

Every test, run and check recorded in the project's documents, as of **2026-11-25**. Part 1
says what the yardsticks are; Part 2 lists what was wrong with them and how it was corrected;
Part 3 gives every result, oldest first, with its reading. Sources: `PROJECT_STATUS.md` (PS)
and the files in `docs/archive/` (mainly `design-step-status.md`, cited as "status"). Numbers
are copied from the sources; where a later correction changed a reading, the correction is
named next to it. Names of the real suite never appear (pairs are ids: `g01`, `t01`, `ta01`).

---

## Part 1. The yardsticks

### 1.1 Ticket sets

| Set | Size | What it is | Used | Status |
|---|---|---|---|---|
| Stand-in eval pairs | 6 → 12 → 21 → 27 stand-in tickets; 13 → 19 public httpx issue/fix-PR pairs; 2-3 mined pairs | synthetic tickets linked to stand-in tests; public bug fixes | phases 5-8, stand-in v4-v7 | historical (the stand-in is too easy: every metric at the ceiling) |
| Stand-in v6 dev / held-out | STND-129..136 dev, 137..144 held out (+145) | real-suite shapes, written before the tool ran | 10-26 | historical |
| Stand-in v7 dev / held-out | STND-146/147 dev, 148/149 held out | mixed and legacy areas | 10-26/27 | historical |
| `golden.json` (`g01`..`g15`) | 15 real tickets, 2-3 areas, person-reviewed drafts | the test each ticket points to, hidden | 11-05 .. 11-16 | **retired** 11-23: 10-11 of 15 references are feature tests a bug broke (parked by a ticketed `skipif`), not tests written for the ticket |
| Cold sets `class` (`k01`..) / `area` (`a01`..) | the same 15 | also hide the reference class's other tests / every test file of its folder | 11-16 .. 11-17 | historical |
| **`train.json`** (`t01`..`t22`) | 22: 2 test-plan, 9 real, 8 reverse-interpolation, 3 reverse-extrapolation; 6 areas | **warm**: only the reference hidden | from 11-18 | the yardstick (diagnosis) |
| **`train-cold-area.json`** (`ta01`..`ta22`) | the same 22 (ids `ta`n = `t`n) | **cold**: every test file of the reference's folder hidden; area given | from 11-18 | the yardstick (the new-area case) |
| **`val.json`** | 6 real (2 test-plan, 4 real tickets, 3 areas) | held-out: looked at once per kept change, never for diagnosis | built 11-18 | **not used yet** |
| Blind try | 6 tickets with no test yet (with and without neighbours) | the last test, judged by the rubric | held by the human | **not run** |

Kinds are always reported apart: `real`, `test-plan` (a QE's test-plan item copied as
written, with the test made for it), `reverse` (a ticket a session reverse-wrote from a real
test in the style of real tickets). Ticket criteria: `golden-ticket-criteria.md`.

### 1.2 Criteria (scored by code against the reference test, per run)

| Name | What it measures | Notes |
|---|---|---|
| C1 | same file and class as the reference (a new file in its folder when none of its class is left) | miss reasons: `area`, `excluded`, `not a candidate`, `rank r/n`, `moved`, template's class |
| C2 / `c2_recall` | share of the reference's calls the output makes, compared by what a call resolves to (class + member), or as written (since 11-18) | `c2_precision` (11-18); `c2w_recall` adds property writes (11-17); calls through imported names counted (11-18) |
| `c2u_recall` | C2 one level down: a call to the test's own helper counts as the calls inside it, both sides | added 11-23 for lever B |
| `checks_recall` | the reference's checks the output makes (chains read in assertions; check helpers and expectation helpers since 11-19) | |
| C3 / `c3_recall` | key paths of the reference's entry, two levels deep, present in the output's entries | `c3_precision` (11-18); shares over nothing left out of means (11-18) |
| C4 | no value nothing supports (the made-up-value warning) | |
| C5 | as many test cases as the reference | |
| C6 | do the checks cover the expected outcome (a person's yes/no) | filled once, in baseline-0 |
| C7 | the validators pass (and the sandbox collect, when run) | read as "valid", not "good": repair runs until it passes |
| C8 | the generation context named the reference's helpers and data blocks | only tests that a word occurs in the context |
| `scaffold` | share of four shell items matching the reference class: bases, non-marker class decorators, each marker at the same level(s), setup/teardown names | added 11-19 |
| habits | docstring and comment presence as the area's majority does | 11-25 (`.scratch/habit_match.py`) |
| reported per kind | means per real / test-plan / reverse; **pair by pair**: better or worse in both runs | the keep rule (11-12) |

### 1.3 Other instruments

| Instrument | What | Status |
|---|---|---|
| Verdict sheet (`archive/verdict-sheet.md`) | a person reads 15 outputs: keep/edit/rewrite, first thing wrong, where, would it run, does it test the ticket, another member OK?, style; three team questions | never filled; team questions answered provisionally 11-17 |
| Style verdict v1 / v2 (`prompt/style-verdict-prompt.md`, `prompt/style-verdict-v2-prompt.md`) | a suite-reading Claude Code session judges blind X/Y pairs: items S1-S9 (+ R1 readable steps, R2 names in v2), accept/edit/reject, minutes, reason, maintainability, which is better | v1 11-19, v2 11-25 |
| Blind-try rubric (`blind-try-rubric.md`) | code checks + person columns A-E, G, H placement, I honest about gaps, J checklist; pass criteria written in advance | not run |
| Reverse drafts (`prompt/reverse-draft-prompt.md`) | a session writes the test case a QE would have written, lines marked ticket / decision / routine | written 11-18; score not run |
| Step truth (`prompt/step-truth-prompt.md`) | the reference test line by line against the draft's lines | 11-17 |
| Agent upper bound (`prompt/agent-upper-bound-prompt.md`) | the same model as a Claude Code session with lookups, scored with the same criteria | 11-17 |
| Equivalence verdicts (`prompt/equivalence-prompt.md`) | missed and extra calls judged: equivalent / weaker / absent / needed / wrong | 11-17 |
| Free scripts (`.scratch/`, counts only) | `compare_runs.py`, `reachable*.py`, `c2_misses.py`, `c3_misses.py`, `c3_kinds.py`, `extent.py`, `gap_counts.py`, `scaffold_items.py`, `readability_items.py`, `habit_match.py`, `marker_sources.py`, `unseen_names.py`, `area_picks.py`, `gap_suggest.py`, `custom_keys.py`, `helper_bodies.py`, `helper_calls.py`, and others | ongoing |
| Cost and time | calls, tokens, the provider's reported cost (`UsageMeter`, 10-22); per-stage times (11-23) | ongoing |

---

## Part 2. What was wrong with the measures, and what was done

| Found | Problem | Effect | Done |
|---|---|---|---|
| 10-06 | The stand-in is too easy | every generation metric at the ceiling; can't separate configurations | real-suite yardsticks from 11-02 |
| 10-08 | Judge marked config defaults as unsupported | all "partly" verdicts | judge_draft_v2 |
| 11-02 | No fixed yardstick on real tickets; single runs judged by eye | the trial loop drifted | golden set |
| 11-11 | C8 only tests that a word occurs in the context | "had it, didn't use it" overstated | read with `c2_misses.py` (shown / def counts) |
| 11-12 | Run-to-run noise as large as a switch's effect (a switch that can't change C2 moved it 4 better / 4 worse) | pass-rate differences of one or two runs mean nothing | the keep rule, per ticket in both runs |
| 11-16 | `cold-class` C1 expects a new file; the reference class's own helpers are out of reach | C2 falls for a reason the tool can't help | read with `reachable.py` |
| 11-17 | C2 resolves a new class's calls through a class the index lacks | C2 ≈ 0 for any new class (cold) | `agent_pages.py`; scorer fixed 11-18 |
| 11-17 | The golden references are mostly parked feature tests (10-11 of 15) | absolute numbers mean "how close to the test the ticket affects" | new sets 11-18; `golden.json` retired 11-23 |
| 11-17 | C2 sees `self` calls only: no writes, values, same-page checks, equivalent routes | | writes: small (0.47 → 0.46); equivalents: large (0.47 → 0.62) |
| 11-17 | A free check's parser failed on some test chunks (usage table 59% → really 73%) | | corrected |
| 11-18 | Three training references unreadable by the scorer's parser scored a free 1.0; about 30% of reference calls go through imported names, invisible to C2 | | the index's parser; `::` calls counted |
| 11-18 | Shares over nothing (no data, no checks) counted as 1.0 in means | means lifted | left out; reports show how many runs count |
| 11-18 | New training set has no person-reviewed drafts (the old set had 15 of 15) | old and new numbers not like for like | noted |
| 11-19 | `checks_recall` counted only chains read in assertions; real references check through check helpers | 4 runs counted | check-helper and expectation-helper calls count |
| 11-20 | **The scorer resolved the reference's calls against the run's cold copy** (the reference class hidden) | cold C2 was text matching; E2's "48 of 88 missed calls exist in the copy" not established | fixed (`417d5dc`): resolved in the full index; cold runs re-scored: means moved ≤ 0.02, readings stand |
| 11-23 | Lever A first ran on the retired `golden.json` | | redone on `train.json` |
| 11-24 | Helper-writing was "accepted" for stubs that only raise | lever B unmeasured | stub helpers rejected |
| 11-25 | `scaffold` counts names and levels; the reviewer reads values, order and indent | scaffold rose while the reviewer's S3 stayed wrong 10 of 10 | `scaffold_items.py`, `marker_sources.py` |
| 11-25 | `unseen_names`' free check (0 false alarms on 210 reference names) missed two kinds: methods of the assertion object (a class outside the repo) used once, and attributes a class decorator injects; found when the stand-in's own tests failed it after it became the default. Also: a new-area class that already names its base (the code-built shell) lost the base's import; real runs passed only because the writer wrote it | none on the measured runs: in the real suite the assertion methods are used widely and the writer imported the base (C7 held) | both fixed with tests (`7866e81`) |
| 11-26 | A page the new test class makes in its own setup (`self.page = Page(...)`) resolved only through the class's base | on the stand-in such calls stayed as written; **in the real runs they already resolved** (`cold-right-page` ta19: 17 of 17 made-page calls gave the same key both ways): I first read it as the cause of the right-page drop, **wrongly**; re-scoring both runs changed nothing | fixed anyway (`b3f1f83`, right on the stand-in, no effect on the real runs) |
| open | Validators pass by construction; the style check reads style from the checked code; the cold set keeps the area's non-test files and the framework; samples are small | | noted (review 11-18) |

---

## Part 3. Results, oldest first

### 3.1 Build phases on the stand-in and public code (10-05 .. 10-09; PS)

| Date | What | Result |
|---|---|---|
| 10-05 | Phase 0-2 | fresh clone to green checks in 109 s; 5 httpx issues + a Jira sample normalized; live drafts 7 passed, the vague ticket → insufficient info |
| 10-05 | Phase 4 indexer | stand-in ids equal `pytest --collect-only`; httpx 60 files in ~2 s; 1,020 files cold 33 s, cached 10 s |
| 10-05 | Phase 5 retrieval, recall@10 / MRR | httpx: no LLM 0.591 / 0.526 → LLM on 0.618 / 0.671 → + rerank **0.772 / 0.782**; stand-in 0.667 / 0.218 → **1.000 / 0.694** (weights set once; directional) |
| 10-05/06 | Phase 6 live generation | v1 5/5 (STND-104 read a key its entry lacked → data-key validator); v2 5/5; human style check v2: about 75-80% of the real shape (gaps traced to the stand-in → v3); v3 5/5 after a template-ranking fix; v4 5/5 (placeholder fixed; the linked test was in context) |
| 10-06 | Haiku 4.5 vs Sonnet 5.5 for retrieval steps | httpx 0.668 / 0.564 vs 0.725 / 0.697, Haiku 4x slower; through the CLI not cheaper → Sonnet kept |
| 10-06 | Phase 7 validators + sandbox | hand-written stand-in: no errors; live-v4 5/5 pass; all 10 outputs collect in 6-8 s; isolation probe passed |
| 10-06 | **Phase 8 baseline** (Sonnet, 81 calls, ~14 min) | retrieval LLM-on httpx 0.755 / 0.753, stand-in 1.000 / 0.403; generation (stand-in, leave-one-out) 12/12 generated, validators 1.000 first attempt, 0 invented names, collect 12/12, ~49 s a ticket; judge (unvalidated) 7 faithful, 5 partly |
| 10-07 | check-suite | stand-in clean (36 = 36 ids); httpx untuned 2,601 errors (shows which config to set) |
| 10-08/09 | Step 7 eval runs 1-3 (stand-in, 21 tickets) | validators first / after repair 0.18 / 0.35 → 0.71 / 0.81 → **0.90 / 1.00**; collect 12/17 → 21/21 → 21/21; calls 114 → 83 → 65; each run's failures fixed in code (inherited-test entries, false "covered", collect parser, leave-one-out copies, unread-key stripping vs inheritance, domain from the ticket's component) |
| 10-09 | Browser-limit tickets (6) / the variant path (STND-128) | 6/6 first attempt, judge 0.95; variant patch planned and collected |
| 10-09 | Console-log reader | a real passed log and a real failed (environment) log read correctly |
| 10-13 | First real test cases (2 QE specs, private) | both methods in the right class, valid first attempt; one seeded data in a wrong structure → `data_shape` validator |

### 3.2 Agents, guides and the realistic stand-in (10-22 .. 10-27; PS)

| Date | What | Result |
|---|---|---|
| 10-22 | Haiku 5.5, retrieval (28 stand-in pairs) | no LLM 0.964 / 0.251; rewrite 0.982 / 0.312; **investigator 1.000 / 0.412** (194 calls, 30 min; 26 of 28 used all 6 turns; its "missing" list unusable as is) |
| 10-22 | Haiku 5.5, generation (21 tickets) | validators 0.952 / 1.000 (Sonnet 0.905 / 1.000): Haiku matches Sonnet on mechanical metrics |
| 10-23 | Part C: guides (Sonnet $0.31, Opus $0.70 for 7 areas) used by Haiku | validators first attempt 0.952 → 1.000, invented names 2 → 0; one ticket of gain, one run each; more claims warnings; Opus no better |
| 10-26 | Stand-in v6, Haiku, dev runs 1-5 and held-out (STND-137..144) | held-out: 7/7 pass after repair (6/7 first), 7/7 collect, 0 invented names, gap 1/1, vague 1/1, $0.07; the "right name, wrong thing" limit seen on STND-145 |
| 10-26 | Agent 2 on 3 gap tickets | each a correct one-line member, all checks passed, regenerated tests used it |
| 10-26/27 | Stand-in v7 dev (3 runs) and held-out | expectations met (a new module in the right style; legacy tickets out of scope) |
| 10-27 | Investigator on (v6 + v7 dev) | gaps 2/2 (STND-145 met for the first time); 73 calls vs 27, $0.15 vs $0.06 |

### 3.3 The real suite: calibration and the first trial (10-27 .. 11-02)

| Date | What | Result |
|---|---|---|
| 10-27/28 | Calibration (`check-suite` on the team's own tests) | errors 69,977 → 1,409; clean files 0 → 58 (of 171); index memory peak 2.5 GB → 1.1 GB |
| 10-27 .. 11-02 | Trial on real tickets of one area (~50 commits, `trial-fixes`) | right area, usually right class; code and data fell short differently each run; 31 problems, nothing measured (`archive/trial-findings.md`) |
| 10-29 .. 11-02 | Knowledge plan D/E | glossary: no retrieval gain; area guides (~$11) and framework guide: no visible effect |

### 3.4 The golden set (11-05 .. 11-13; status)

| Run | C1 | C2 | C3 | C4 | C5 | C6 | C7 | C8 | Cost |
|---|---|---|---|---|---|---|---|---|---|
| baseline-0 (15 x 3, pass@1) | 38% | 11% | 36% | 80% | 82% | 28% | 82% | 62% | 133 calls, $1.46 |
| confirm-placement (switches 1-3 on) | **60%** | 7% | 33% | 87% | 93% | | 67% | 57% | $0.93 |
| baseline-1 (+ two bug fixes) | 60% | **20%** | 33% | 83% | 87% | | **100%** | 63% | $0.59 |
| baseline-2 (glossary updated, `use_in_templates`) | 53% | 17% | 40% | 83% | 87% | | 97% | 63% | $0.70 |
| member-cards (D2 small) | 53% | 20% | 43% | 90% | 87% | | 97% | 63% | $0.61 |
| step-plan (D1 small) | 57% | 17% | 43% | 87% | 83% | | 97% | 70% | $0.87 |
| seed-floor | 60% | 20% | 43% | 87% | 93% | | 100% | 63% | $0.81 |
| sonnet-generate (B1) | 57% | 13% | 40% | 83% | 93% | | 100% | 70% | **$8.05** |

- Error analysis (11-09): placement first failure on 10 of 15 tickets.
- Placement replays (11-10, 11-11, recorded replies): seven rules, each traded one ticket for
  another; base placement 8-9 of 15 with no code change from run to run.
- `c2_misses.py` (11-11): of 51 missed helpers, 0 inlined, 10 out of reach, 26 never shown in
  use in the context.
- Member cards and the step plan: missed helpers 54 against 51; more calls, not the right ones.
- C3 misses (11-12): 70 of 88 are a whole section absent, mostly the model choosing to carry
  less data, with the block in the base entry or a sibling.
- Keep rule re-judged (11-12): `seed_floor` on (better on 3 tickets, worse on none, recall
  0.77); the others off or removed.
- A1/A2 (11-12): recall means flat (C2 0.45-0.49, C3 0.66-0.71); most missed items are used
  somewhere else in the suite (36 of 51 helpers, 71 of 79 blocks).
- B1 (11-13): per ticket no gain with Sonnet generating; dropped.

### 3.5 The diagnostics of 2026-11-16 (status; reasoning in `archive/design-direction.md`)

| Run | Hidden / given | C1 | C2 | C3 | C7 | Reading |
|---|---|---|---|---|---|---|
| seed-floor (warm) | the reference | 60% | 0.47 | 0.77 | 30/30 | the yardstick |
| **right-template** | right template given | **83%** | 0.56 | 0.75 | 27/27 | placement is a template problem; data unchanged |
| cold-class | + the class's other tests | 10%* | 0.38 | 0.65 | 26/26 | still valid and in style; attaches to a sibling class |
| **cold-area** | + every test file of the folder | 0% | **0.00** | 0.50 | 27/30 | every output in another folder; adapts a wrong neighbour; only 24 of 112 missed helpers used by any remaining test |
| **right-steps** | right template + the reference's calls given | 87% | **0.85** | 0.83 | 28/28 | the writer is not the limit; choosing members is |

*C1 at `class` level expects a new file; not a fair measure there.

- **Derivability audit** (a session): about 1 item in 10 of a reference comes from outside
  the ticket and the suite; the class is clear from the ticket on 5 of 15; drafts keep
  everything the ticket states; on ticket-stated steps the tool never skips (7 of 11 another
  route, 4 weaker).
- **Framework probe** (free): of the references' entry paths, 60% are seed sections no call
  names, 31% an expectation section whose presence follows a check, 9% custom keys →
  assumption "data follows the calls" mostly false. Seed: neighbours supply ~80%, the rest of
  the suite ~20-25%.
- **Speed**: patch validation > 420 s → 69 s; copy indexing 97 s → 27 s; two runs of a
  ticket together made each run slower (216 s → 367 s median) → kept at one.

### 3.6 2026-11-17: the agent upper bound, the planner, the measure corrected

| What | Result |
|---|---|
| **Agent upper bound, warm** (6 tickets, Haiku session, 30 lookups, place given) | C2 **0.69** vs the tool 0.42 (right template); better on 4 of 6; data 0.77 vs 0.73; its lead is in calls the index can't type |
| **Agent upper bound, cold** | reachable reference calls: agent **6 of 12**, tool 1 of 24; 2 of 6 outputs gaps only |
| Planner v1 (index tools; g06, g13) | reference calls in the plan 0/4, 2/6 (agent 4/4, 4/6); pinned template: still 0/4, 2/6; the plan made g06 worse (0.25 → 0.00) |
| Planner v2 (reads files) | prediction failed: 0/4, 1/6; g06 asked for no lookup |
| Usage table (free) | reference calls in the class's table 73%, class or folder 86%; first 40 rows 80% |
| Picking from the table (one call, 15 x 2, $0.04) | recall **0.42** (predicted ≥ 0.65; rows hold 0.75); better than right-template on 4, worse on 6 |
| Validators on the real suite | 171 files: 60 clean, 1,459 errors; after the validator audit's 5 settings and the tool-gap fixes: **105 clean (61%), 858 errors** |
| Validator audit (91 sampled errors) | rule wrong 5, config 16, **tool gap 35**, team inconsistent 18, real defect 17 |
| Property writes in C2 | 0.47 → 0.46 (small) |
| **Equivalent routes** (245 judged items) | yardstick C2 0.47 → **0.62**; right-template 0.56 → 0.67; picking 0.42 → 0.43 (+27 wrong calls) |
| **Step truth** (119 draft lines) | a test = the class's routine (103 rows no line asks) + a few specific steps (41); tool keeps routine 81%, asked lines 65%, checks 34%, specific 35% |
| Ticketed skips | 10-11 of 15 golden references are feature tests parked by their ticket; only ~12 tests in the suite cite a ticket as their reason to exist |
| Cold line by line | routine kept warm 81% / cold class 73% / **cold area 44%**; asked calls 58% / 39% / **6%** |
| Design review (a Sonnet session) | yardstick atypical; C2 sees calls only; tests are page-led or mixed more than helper-led (of 20: 4 / 8 / 8); building data from the nearest entry holds; 12 of 18 `CLAUDE.md` pattern bullets hold only partly |
| New-area base by code | fired on 0 of 15 |
| **area-confirmed** (`oracle_area` + `area_scaffold`) | new file in the right folder 20/22 (28/30 after a fix); routine 44% → **73-78%**; asked calls 6% → 11-12%: **the place and routine land, the specific steps don't** |
| Drafts vs step truth | the reference does nothing for only 11 of 119 draft lines; drafts miss 40 specific items |

### 3.7 2026-11-18: new sets, planner v3, the cold baseline

| What | Result |
|---|---|
| Base rewrite fixed (free) | given base carried 12 → 28 of 30 |
| Ticket ids in the suite | 611 ids; 42 good candidate pairs; real tickets used up after a pair check (14 real pairs) |
| Sets built | `train.json` 22, `val.json` 6 (see 1.1) |
| Reverse drafts (training) | real tickets: lines from the ticket 32%, **a person's decision 51%**, routine 17%; reverse tickets carry more than real ones (read apart) |
| Contract card (free) | covers 54% of routine rows (base alone 42%), all of the gain decorators; not built |
| Planner v3 (one conversation; 48 calls, $0.20) | lookups 6 and 3; reference calls 1/4, 1/6: failed |
| Evidence-checked planner (6 tickets, $0.62) | lookups median 14 (met); reference calls 9 of 22; C2 0.54 vs agent 0.69: **it looks, and still chooses badly** |
| **train-cold-area baseline** (fixed scorer) | over the first 39 of 44 runs: C2 0.14 (real ≈ 0), C3 0.41, C3 precision 0.40, C1 89%, C7 73%; with the 5 timed-out runs made again: C1 100%, C2 0.15, C7 82% (`archive/plan-2026-11-19.md` §2); reverse pairs higher than real |

### 3.8 2026-11-19: prompts, skeleton, first style verdict

| What | Result |
|---|---|
| Run A, seed floor off (cold) | prediction failed; floor stays on |
| **R1 `cold-prompts-v7`** (generate_v7 + repair_v3) | C2 0.15 → 0.11 (within noise); C7 82% → 89%; **NEEDS placeholders in 40 of 44 runs** (~3 a run): the gaps were already there, the old prompts hid them |
| **Style verdict v1** on R1 (5 tickets) | base reject 4 / edit 1 vs v7 reject 3 / edit 2; hidden substitutes 6 → 2; v7's NEEDS: 7 of 15 false (the suite has the member); scaffold wrong 8 of 10 in both |
| How the suite scaffolds (428 classes) | one non-marker decorator on 397; markers mostly at module or class level, rarely on methods; setup varies per class (61 of 169 equal the folder's most common) |
| Skeleton shell, no model | 0.56 cold / 0.62 warm (markers 0.41 / 0.75; setup 0.14 both): +0.07 where +0.25 was predicted; not run |
| E2 (later re-read) / E3 | real: 27% of missed calls gone with the area; references check mostly through check helpers |
| R1's C3 precision | v7 writes more data by hand (seed for the starting state, custom keys) |

### 3.9 2026-11-20: given members, scorer fix, suite model

| What | Result |
|---|---|
| **Given-members** (`oracle_steps`, cold) | real C2 0.04 → **0.63** (6 better, 0 worse), reverse 0.18 → 0.60, checks 0.08 → 0.42: **grounding is the lever**; the writer uses a reachable given member (0.70 real, 0.93 reverse); 8 in 10 placeholders ask for something the reference doesn't call |
| Scorer fix + cold re-score | no score fell; means moved ≤ 0.02; on real tickets missed calls: 34 helpers on test classes (gone), 8 page/framework, 43 unresolved |
| Suite model on the real suite | 3,923 classes, ~59,600 members, 14% with a docstring; test call sites resolved: `self` chains 67% → **96%** after typing rules (not a clean test), locals 98%, module-level 82% |
| Navigation | of 293 classes tests call, 87% reached from the roots, 99% from where tests start |
| Related members / examples | an example by structure for 17%; for a member no test uses, almost never (3%) |
| Short lists (free) | a page in the copy always has the member; page lists median **185** (predicted 30-80) |

### 3.10 2026-11-21 .. 11-23: the picker and the levers (cold set unless said)

C2 recall on real pairs (R1 0.04; given-members ceiling 0.63), reverse in brackets:

| Run | What it added | Real | Reverse | Verdict |
|---|---|---|---|---|
| picker v1 | route, short list, pick | 0.17 | 0.14 (3 pairs worse) | off |
| picker v2 | + branches, made pages, MORE, soft gaps | **0.20** | 0.22 | soft gaps kept; others off |
| picker v3 | + two-level route | 0.18 | 0.22 (1 worse) | off |
| picker v4 | soft gaps + members learned from calls | 0.15 | 0.20 | off |
| picker v5 | soft gaps + co-use round | 0.09 | 0.24 | off |

- Where it loses: places 368 (60 shown); a branch's members median 20,000; the reference's
  page never among the 30 offered; learned members ~210 a place. It picks well when shown
  (reverse 13 of 14).
- Lever A on the retired `golden.json` warm: C2 0.37 → 0.50 (2 better, 0 worse); later shown
  not to hold on `train.json` (3.11).
- Lever B (free): proposals on in R1 (19 made, 18 accepted, 13 used) redo **0 of 34** hidden
  helper uses.
- Lever C (free): co-use ranks 8 real reference members into a top 10 the words missed; the
  run picked 4 by co-use, 0 a reference call.
- **Training set warm** (`train-warm-v7`): real C2 **0.26**, checks 0.36, C3 0.60 (precision
  0.75), C7 94%; reverse 0.56 → given names (0.63 cold) beat having neighbours.
- **Time per run**: ~250-290 s; **80% waiting on the model** (~6.5 calls, ~33 s each through
  the CLI); code under a minute; a suite-model cache bug cost ~12 min on first runs (fixed).
- Draft framing (free): bug wording in 3 of 9 real, 3 of 11 reverse, 1 of 2 test-plan drafts.

### 3.11 2026-11-24 .. 11-25: picker warm, lever B, the style bundle, verdict v2

| What | Result |
|---|---|
| **Picker warm** (`train.json`) | real 0.25 → **0.19**, reverse 0.60 → 0.48 (2 worse): prediction failed; off |
| Lever B ceiling (free) | of 17 hidden real helpers, **8** rebuildable from the copy's bases |
| `c2u_recall` (re-scored) | R1 real 0.09, given-members 0.59 |
| **New drafts** (`cold-v8-base` vs R1) | real 0.04 → 0.15 (one pair), reverse 0.19 → 0.13 (ta12, ta16 worse), reverse C7 18/22 → 15/22: failed on reverse; kept as default (scope fix) |
| **Lever B** (`cold-v8-helpers`) | 24 helpers accepted and used on real pairs; real `c2u` 0.19 → 0.12; **42 of 46 helpers were stubs** → not measured |
| Style gaps (free) | cold real: markers at the reference's level 0 of 88, setup 3 of 18; suite comments 7% of tests (one folder most) |
| **Style bundle, cold** (vs `cold-v8-base`) | real `scaffold` 0.42 → **0.53** (6 better, 0 worse); markers 0 → **38 of 88**; C7 16/18 → **18/18**; habits 4 → 12 of 18; C2 0.15 → 0.16; setup 3 → 0 of 18; reverse scaffold +0.06 (8 better, 3 worse) |
| **Style bundle, warm** (vs `train-warm-v7`) | level on scaffold and C2 (0.25 → 0.28); habits 8 → **18 of 18**; C7 17/18 → 15/18 (one ticket's import bug, fixed and checked) |
| **Style verdict v2** (5 real cold tickets, blind) | base: reject 5, 405 min; bundle: **edit 1, reject 4**, 380 min; style better 4 of 5, reads better 4 of 5; items wrong 25 → 18; scaffold (S3) and page objects (S5) wrong in all 10; NEEDS 14 → 10, false gaps 7 → 2 |
| Duplicated markers (free) | baseline 19 of 43 runs, bundle 0 of 44 |
| Marker sources vs references (9 real) | priority: draft 7; component: parent folder 3, draft 1, base class 0; project: no source (config 1) |
| Invented names (free) | names no class defines and no code uses: in 7 of 18 real bundle runs, all passing the validators; **0 of 210** names in the references |
| Pilot of `area_values` + `unseen_names` (3 tickets) | validators 3/3, indent the configured one, no invented names; marker values still off (3 tickets: no reading) |
| Area / class pick list (free) | with neighbours, the right one is in the top 3: folder 13, class 11 (the tool's own pick: 6), base 14 of 18; hidden area: folder 8, base 2 |
| Gap suggestions by words (free) | a reference member in the top 3 for 1-2 of 95 real gaps: fails |
| Data precision (free) | extra custom keys: cold real 44 → 70, warm 40 → 54; area-hidden outputs carry 2.0-2.3 custom keys an entry against 0.44 in the references (1.51 in their areas) |

### 3.12 2026-11-25: the header fix (`area_values` + `unseen_names` in the bundle)

**Prediction (written before the run).** Run `cold-bundle-values`: the style bundle as in
`cold-bundle` plus `generate.area_values` and `validation.unseen_names`, on
`train-cold-area.json`, 22 x 2, against `cold-bundle` (same drafts). About $2. Baseline marker
values, free (`.scratch/marker_match.py`, all 44 runs pooled, same as the reference):
component 8, priority 15, project 6 (`cold-v8-base`: 3, 16, 6). Expected:
- priority same as the reference: 15 → **25 or more** of 44 (the draft's value is kept; the
  draft gave the right one on 7 of 9 real references);
- component: 8 → 8-14 (the parent folder gave 3 of 9 real; a small move, no reading alone);
- project: about the same or lower (left to the configured value; no source finds it: the
  person's pick);
- invented names (`.scratch/unseen_names.py`), runs passing the validators with any: real
  7 → **0-1**, reverse 8 → 0-1; NEEDS per run may rise (those steps become gaps);
- `scaffold` real no worse than 0.53 by more than 0.05, no pair worse in both runs; C2 real
  within noise of 0.16, no pair worse in both runs; C7 within 10 points on each kind.

Reading: holds → the bundle with both switches goes to the held-out check once (`val.json`,
needs the human's yes). Priority up with component and project flat → the remaining header
fault is the values no code source holds: they go to the person's pick list (P17 step 3).

**Measured (44 of 44 generated, no failed run; `.scratch/cold-bundle-values.log`,
`.scratch/score-values.log`, `.scratch/marker-match2.log`).** Against `cold-bundle`:

| Kind | component same | priority same | project same | invented names (runs passing with any) | C2 | scaffold | C7 | NEEDS |
|---|---|---|---|---|---|---|---|---|
| real (9 x 2) | 2 → **8** of 18 (better ta06 ta07 ta08, none worse) | 8 → **11** (better ta07 ta08, none worse) | 2 → 2 | 7 → **1** | 0.16 → 0.18 (ta06 better, none worse) | 0.53 → 0.54 (none worse) | 18/18 → 17/18 (one run) | 54 → 59 |
| reverse (11 x 2) | 6 → 6 | 3 → 4 | 4 → 4 | 8 → 6 | 0.17 → 0.24 (ta19 better) | 0.64 → 0.62 (none worse) | 18/22 → **22/22** | 71 → 69 |
| test-plan (2 x 2) | 0 → 0 | 4 → 4 | 0 → 0 | 1 → 0 | 0.00 → 0.00 | 0.40 → 0.40 | 4/4 → 4/4 | 5 → 8 |

Other criteria: C3 recall real 0.44 → 0.38 (no pair worse in both runs), reverse ta15 worse on
C3; test-plan ta02 worse on C2 one level down; habits as the area unchanged (real 12 of 18).

Against the prediction: priority pooled 15 → 19, not 25 or more (**fails**: the prediction
pooled the kinds, but reverse drafts' priority rarely matches their references, 3 → 4; on
real pairs 8 → 11 of 18, near the draft's 7 of 9 ceiling); component 8 → 14 pooled (holds);
project the same (holds); invented names real 7 → 1 (holds), reverse 8 → 6 (**fails**, 0-1
predicted); scaffold, C2 and C7 within the bounds, no pair worse (hold); NEEDS up a little on
real (as expected).
Reading: by the keep rule the two switches pass on the tickets they target (real header
values better on 3 pairs in both runs, none worse; invented names nearly gone on real) with no
other criterion falling beyond a pair. The header is still not right: project has no source
(2 of 18) and component is right on 8 of 18. Next: the held-out check once on `val.json`
with the bundle and both switches (needs the human's yes).

### 3.13 2026-11-25: free checks on the open items (while `cold-bundle-values` ran)

| Check (script, log) | Result | Reading |
|---|---|---|
| **Why ta12 and ta16 got worse** (`.scratch/draft_change.py`, `draft-change*.log`; `draft_v6` vs `draft_v7` cached drafts, R1 vs `cold-v8-base`) | ta12: primary steps **word for word the same**, preconditions 0.93, expected 0.83, intent 0.50 overlap; same template and file; C2 0.75 → 0.25 in both runs (1 of 4 reference calls instead of 3). ta16: steps 0.75 overlap; **the template changed in both new runs**; C2 0.33 → 0.00 in both. Across all pairs the new drafts are a little longer (steps 4.7 → 5.0, reverse preconditions 2.3 → 2.7), test kind changed on 1 of 11 reverse pairs | ta16: the new wording led retrieval to another template, and the test followed it. ta12: the draft barely changed, so the drop may come from the code changed between 11-19 and 11-23, not the draft; the two runs can't separate them. Settling it: ta12 and ta16 with `draft_v6` on today's code (4 runs, about $0.20) |
| **Draft score, the code part** (E5; `.scratch/draft_vs_reverse.py` without `--judge`) | test kind as the reference: real 9/9 both versions; reverse 8/11 → 7/11. Deployment: real **0/9** both versions; reverse 11/11; test-plan 2/2 | the line-by-line part needs `--judge` (22 model calls, under $0.50) |
| Deployment, by category (`.scratch/deploy_check.py`) | real: draft "both" where the test is cloud-only 5, draft "cloud" where it runs on both 4; every real reference's deployment is a person's decision (none from the ticket); reverse: the ticket states it (9) and the draft follows | not a matching fault: a real ticket doesn't say where the test runs, and the draft guesses. A field for the person to confirm (the slot draft), not a prompt fix |
| **Parse failures** (A3; `.scratch/parse_fails.py`, `.scratch/parse_first.py`, 8 reports from 11-19 to 11-24) | code that did not parse: **0 of 352 runs**, first attempt included; the only failed run left is a timeout | A3 (3 runs on 11-13, golden set) has not recurred since `generate_v7`: closed, unless it shows again |
| **Framework contract** (`.scratch/framework_contract.py`, `framework-contract*.log`; cold training set, built only from code and tests outside the reference's folder) | where a reference test body's calls live, real (36 calls over 9 pairs): the test's own class 36%, framework code outside its base 33%, other test files' classes 17%, its base in framework code 11%, pages 3% (reverse: pages 70%). As contracts: every public base member offers 241 and holds 6%; members half the base's family calls 8%; the family's top 20 17%; the suite's top 20 11%; the framework's 50 most used 14% (reverse 0-3%). Data: the seed and expectation sections the references use are **all named by the framework's own code** (real 14 of 14), custom keys almost never (0 of 4) | the framework decides the frame (base, setup, which data sections exist and which helper reads which) but not the body: what a test calls is feature-specific, mostly its own class's helpers and framework functions spread thin, and no usage rule predicts it. A contract stage would give what config and the skeleton already give; it would not move C2. The steps still need the right page or helpers from the person or the ticket |
| **Does the framework shape the helpers?** (`.scratch/helper_contract.py`, `helper-contract.log`; the calls inside the reference's own helpers, resolved as the scorer does; contracts from classes outside the folder on the same framework base) | real: 6 of 9 references call own helpers (13 helpers, 26 calls inside): framework 27%, other test classes 15%, pages 0%, **unresolved 58%**. The family's helpers' 20 or 50 most-called members hold 15% (offering 112 / 262); the family's test bodies' top 50 8%; the base's public members 0%. Reverse: top 50 23%; test-plan 31% | no stronger than for the test body (17%). Of what can be resolved, the framework's habit predicts little; but more than half of a helper's calls don't resolve at all (locals, objects the catalog can't type), and the suite model skips methods of test classes entirely, so helper bodies are partly invisible to every measure and to the picker. Lever B's ceiling (11-24) found 8 of 17 hidden helpers rebuildable from the bases: the parts exist, the habit doesn't say which |
| **Helpers, measured again with helper bodies in the suite model** (schema 2, `26e32ef`; `.scratch/framework_contract.py`, `framework-contract4.log`) | real: 13 own helpers, 26 calls inside, 8 still resolve to nothing (31%, was 58% with the scorer's resolver). Of the 18 resolved: **framework code 72%** (other framework code 50%, the base 22%), the class's own methods 17%, other test classes 11%, pages 0%. As contracts: the family's helpers' top 20 / 50 hold 0 of 18; the framework's 50 most-used members 3 of 18 (17%, offering 450); the base's public members 0. Reverse: framework 47%, pages 35%; top-50 framework 29%. Test-plan: framework 100%; family helpers' top 50 46% | the framework is what helpers are **made of**, not what their habit predicts: helpers call framework code outside the base (managers, module functions), and no usage list picks which. Lever B's helper agent was shown the bases' members and page chains, not that framework code, where half of a real helper's calls live. A helper-writing step needs those framework functions in view, chosen by what they do, not by how often they're used |
| **Can a helper's framework calls be found by purpose?** (`.scratch/helper_purpose.py`, `helper-purpose.log`; candidates: 52,396 members and functions in non-test code; purpose = the real helper's own name and docstring, an upper bound for a gap text) | real (7 helpers, 13 framework calls): by words alone top 10 **0**, top 30 0, top 100 6. **Near the base** (what the area's base classes' own methods reach in one step, about 390 candidates a pair, no words): **10 of 13 (77%)**; near the base and in its top 30 by words: 5 of 13 (38%). Test-plan: near the base 9 of 13, with words 7 of 13. Reverse: near the base 4 of 9 framework calls, pages 0 of 6 | yes, the framework shapes the helpers, through structure: a helper mostly calls framework code the base itself already uses. Words over the whole framework find nothing; the base's own dependencies hold three quarters of what a helper needs in a set of a few hundred. What's left is ordering inside that set (words give 38% in its top 30, with the helper's own name as purpose) |
| **Ordering the near-the-base set** (`.scratch/helper_purpose.py`, `helper-order.log`; same helpers and upper-bound purpose as above) | real (13 framework calls, 10 near the base): by structure alone (how many base methods call it, then its class) top 10 / 20 / 30: 4 / 4 / 4; words then structure 4 / 4 / 8; **structure and words fused: 6 / 8 / 8**. Test-plan (13, 9 near): words then structure **7 / 9 / 9**. Reverse (9 framework, 4 near): 1-4 in the top 30; pages 0 | a list of about 20 per helper, from the base's dependencies ordered by structure and purpose, holds about 60% of a real helper's framework calls (8 of 13), against 0 by words over all framework code. Upper bound: the purpose was the real helper's own name and docstring; a gap text says less. 13 calls on 7 helpers: a sign, not a proof |
| **Run-to-run noise** (`.scratch/noise.py`; the gap between a pair's two runs, same settings) | warm real C2: mean gap **0.24**, 3 of 9 pairs 0.25 or more (`train-warm-v7`; 0.09 in `warm-bundle`); test-plan 0.71; scaffold warm real 0.22. Cold real C2: **0.00** in all three cold runs (C2 sits near 0) | warm C2 moves by a quarter with nothing changed, so a warm pair-level C2 change below that is noise; cold C2 is quiet only because it is near zero, so it can show a gain but not a small loss. A keep threshold should come from these gaps |
| **Index scope** (`.scratch/index_scope.py`, container) | the configured repo is the copy's top folder; 1,620 of 1,643 Python files indexed (597 test files); non-test files: 995 in folders that hold tests, 51 in folders with none (32 indexed) | the index covers the whole copy, but the copy is the test side (framework, page objects, tests); product code is not in it |
| **Data for a new area** (`.scratch/reachable.py` on `cold-bundle`, `reach-c3-bundle.log`; the area hidden) | data blocks (key paths two levels deep) the outputs missed: real 46, of them **38 (83%) in some entry left in the copy**; reverse 77, 55 (71%); test-plan 22, 14. Calls, for comparison: 221 missed, 43 (19%) used by a test left in the copy | most of a new area's missing data has the same shape somewhere else in the suite, unlike its calls. A key path is not a value: the right block from another area still needs choosing and its values flagged (P12 step 5). The data side of a new area is a search problem the suite can answer; the call side is not |

### 3.14 2026-11-25: the held-out check (`val.json`, once)

**Set-up and pass rule (written before the runs).** The held-out set `val.json` (6 real
tickets: 2 test-plan, 4 real) made cold the same way as the training cold set
(`.scratch/cold_set.py ... area`, ids `va01`..`va06`: every test file of the reference's folder
hidden). Two runs, 6 x 2 each, in one job: `val-cold-base` (the `cold-v8-base` settings:
oracle area, area scaffold, `generate_v7`, `repair_v3`) and `val-cold-bundle-values` (the
bundle + `area_values` + `unseen_names`, as in 3.12). About $1 for both. Cold only: the
switches act where the area is hidden; with neighbours the bundle was level (3.11).
The held-out set **agrees** when, pair by pair against `val-cold-base`:
1. no pair is worse in both runs on C2, `scaffold` or C7, and at most one on C3;
2. runs with invented names passing the validators are not more;
3. component and priority same as the reference: not fewer runs (`.scratch/marker_match2.py`).
It disagrees otherwise; then the switches stay off and the result is read, not tuned on.

**Result (read once; `.scratch/val-pair.log`, `.scratch/score-val.log`).** Baseline 12 of 12
generated; the bundle 11 of 12 (va05 r2 timed out on the model twice; read with one run there).

| Kind | C2 | scaffold | C7 | invented names (runs with any) | component same | priority same |
|---|---|---|---|---|---|---|
| real (4) | 0.08 → 0.13 (va05 better, none worse) | 0.50 → **0.65** (4 better: va03-06, none worse) | 8/8 → 7/7 | 8 → **0** | 2 → 4 (va03 better, none worse) | 0 → 0 |
| test-plan (2) | 0.00 → 0.00 | 0.25 → 0.40 (2 better) | 4/4 → 4/4 | 3 → **0** | 0 → 0 | 4 → 4 |

C3: no real pair has data to compare; test-plan 0.24 → 0.41 (mixed). Against the pass rule:
(1) no pair worse on C2, scaffold or C7, none on C3 (holds); (2) invented names 11 → 0 runs
(holds); (3) component and priority not fewer (holds). **The held-out set agrees**: the bundle
with `area_values` and `unseen_names` is kept. Each pair's first bundle run took 15-25 minutes
building the suite model of its new cold copy (the picker's; once per copy).

### 3.15 2026-11-25: helpers built from the framework near the base

**The built list, measured free first** (`.scratch/helper_near.py`, `helper-near*.log`; the
function the helper writer gets, `proposals.nearbase.near_base`, top 20): real 5 of 13 helper
calls (1 of 13 without the base's `_` members, which real helpers call: private members are
now offered); test-plan 2 of 13; reverse 3 of 15. Below the 8 of 13 of the first measure (3.13):
that script counted candidates slightly differently; this is the number the run should be read
against.

**Prediction (written before the run).** Run `cold-helpers-near`: the defaults (the bundle) +
the oracle area + `proposals.new_class_helpers` + `helper_candidates: near_base` +
`proposal_helper_v2`, on `train-cold-area.json`, 22 x 2, against `cold-bundle-values`. About $2,
plus one rebuild of each copy's suite model (schema 2), so it runs longer. Caveat: the baseline
ran on suite model schema 1; schema 2 also adds helper calls to the graph the picker reads, so a
small part of any difference may come from that. Expected, on real pairs:
- helpers written and accepted that are not stubs: in 4 or more of 18 runs (lever B's first run:
  24 accepted, nearly all stubs; stubs are rejected since);
- `c2u_recall` (calls one level down) no worse than 0.22, better in both runs on at least one
  pair, none worse; C2 and C7 within the bounds of 3.12;
- most helper gaps still end as gaps: the list holds about 2 in 5 of a real helper's calls.
Reading: holds → helper-shaped gaps (P18 2c) build on this list; fails → the list is not
enough on its own, and helpers stay declared gaps with a name and a purpose.

**Measured (`cold-helpers-near`, 42 of 44 generated: ta15 r1 and ta20 r1 timed out twice;
killed once at 10 of 44 by a memory leak in the new code, fixed `26eb294` and resumed;
`.scratch/score-helpers.log`, `helper-calls.log`, `.scratch/helper_rows.py`).** Against
`cold-bundle-values`:

| Kind | helpers accepted / rejected | runs whose final test calls one | `c2u` | C2 | checks | C7 |
|---|---|---|---|---|---|---|
| real (9 x 2) | **9** / 17 (all used) | **8 of 18** | 0.22 → 0.22 (0 better, 0 worse) | 0.18 → 0.15 (0 worse) | 0.33 → 0.25 (0 worse) | 17/18 → 17/18 |
| reverse (11 x 2) | 4 / 16 | 4 of 20 | 0.26 → 0.24 (**ta12, ta19 worse**) | 0.24 → 0.18 (ta12, ta19 worse) | 0.00 → 0.00 | 22/22 → 18/20 (ta12 worse) |
| test-plan (2 x 2) | 3 / 5 | 2 of 4 | 0.15 → 0.19 | 0.00 → 0.00 | 0.00 → 0.00 | 4/4 → 4/4 |

What the written helpers do (`helper_calls.py`, real): 9 helpers make 20 calls; 1 of them is a
call a hidden reference helper makes (2 share its first step); of the 34 hidden helper uses,
1 has a call made by a written helper.
Against the prediction: non-stub helpers accepted and used in 4 or more of 18 real runs
(**holds**, 8); `c2u` better on a real pair (**fails**: none); no pair worse (**fails** on
reverse: ta12, ta19); C7 within bounds on real (holds), reverse 22/22 → 18/20 (two runs lost).
Reading: the list fixes what lever B lacked: helpers are now real code built from the base's
framework dependencies, and the tests call them. But they are not the area's helpers: they do
other things than the hidden ones (1 of 34), so recall doesn't move. Real helpers can be
written from the framework; which work a helper should do is the same open question as which
steps a test should take. By the keep rule the switch stays off. (The graph-change confound
does not matter here: nothing moved up.)
Attribution (free, 11-26): none of the runs that got worse (ta12 both runs, the C7 losses on
ta11 and ta12, the two timeouts) had a helper; the helpers cost nothing measured. The drops
come from elsewhere (run noise, or the graph change under the picker).


### 3.16 2026-11-26: the helper verdict (pass rule written before the reply)

The human's rule (11-26): a helper is kept when it gives the test a reasonable meaning and
nothing gets worse, whether or not it matches the reference. The judge: the suite-reading
session, `docs/prompt/helper-verdict-prompt.md`, on every run of `cold-helpers-near` whose final
test calls a written helper (expected 14: real 8, reverse 4, test-plan 2), each next to the same
pair and run of `cold-bundle-values` (sheet: `.scratch/helper_sheet.py`). Free to us.

**Pass rule.** `proposals.helper_candidates: near_base` with `new_class_helpers` becomes the
default when all three hold:
- (a) at least 2 in 3 of the helpers the tests call are H1 `yes`/`partly`, H2 `yes`/`partly`
  and H4 `keep`/`edit`;
- (b) the test with helpers means something reasonable (T2 `yes`/`partly`) at least as often as
  the one without, and is `no` where the one without is `yes`/`partly` on at most 1 item;
- (c) its verdict (T3) is worse than the one without on at most 2 items, and its median minutes
  (T4) are not higher.
Holds: the switch goes on (DESIGN 4.1, DECISIONS). Fails: it stays off, and the most common H5
reason says what to fix. The session's verdicts stay unvalidated until the mentor's first look.

**Result (the session's reply, 11-26; 14 items, 16 helpers; unvalidated until the mentor's
look).**

| Measure | With helpers | Without (NEEDS) |
|---|---|---|
| helpers sensible (H1 and H2 `yes`/`partly`, H4 `keep`/`edit`) | **10 of 16** (keep 2, edit 9, reject 5; corrected 11-26 from "edit 8, reject 6", a miscount) | - |
| helpers duplicating a member the suite has (H3) | 8 of 16 | - |
| reads better (T1) | 13 of 14 | 1 of 14 |
| means something reasonable (T2 `yes`/`partly`) | **12 of 14** | 6 of 14 |
| verdict (T3) accept / edit / reject | 0 / 12 / 2 | 0 / 5 / 9 |
| minutes (T4), median / mean | 60 / 58 | 60 / 66 |

Against the pass rule: (a) **fails by one helper** (10 of 16; 2 in 3 needs 11); (b) holds
(12 against 6; `no` where the other is reasonable on 1 item); (c) holds (worse on 1 item; median
minutes equal, mean lower). By the rule written before the reply, the switch stays off.
The judge's most common problem: a helper that never returns or checks anything (a check that
can't pass or fail), or a member called in the wrong form (arguments); half the helpers redo
what a suite member already does. Reading: the tests are clearly better with helpers (9 rejects
become edits, 13 of 14 read better); the helpers themselves are a third wrong, for reasons code
can check: no argument check exists (P18 1e), nothing rejects a helper that does nothing a step
can observe, and an existing member that does the work isn't preferred.

### 3.17 2026-11-26: the right page given (`eval.oracle_pages`)

**Free first** (`.scratch/page_oracle.py`, `page-oracle.log`; full index; the reference's calls,
writes and checks, its own helpers unfolded, resolved as the scorer does; the given page is the
class outside test files and the reference class's lineage holding most of them):

| Kind | references with a page class | on the first page | on the first three | own class and bases | unresolved |
|---|---|---|---|---|---|
| real (9) | 4 | 4 of 68 (6%) | 4 (6%) | 24 | **35** |
| reverse (11) | 7 | 53 of 106 (50%) | 67 (63%) | 21 | 18 |
| test-plan (2) | 2 | 4 of 20 (20%) | 4 | 12 | 4 |

Real references hardly work through a page class: their steps are the class's own helpers and
the base (24), and half resolve to nothing the catalog can type (35: locals, objects made at run
time). A person's page pick cannot carry a real ticket's steps; it can carry a reverse one's.

**Prediction (written before the run).** Run `cold-right-page`: the defaults + the oracle area +
`eval.oracle_pages: 1` (one page, as one click would give), `train-cold-area.json`, 22 x 2,
against `cold-bundle-values`. About $2. Caveat as in 3.15: the baseline ran on suite model
schema 1. Expected:
- reverse: `c2u` and C2 0.24 → **0.35 or more**; of the 7 reverse pairs with a page, 4 or more
  better in both runs, none worse in both;
- real: C2 and `c2u` within 0.06 of the baseline (the ceiling above); test-plan about the same;
- C7 within the bounds of 3.12.
Reading: reverse rises → given the page, the picker chooses its members well: a page pick list
(P18 step 3) is worth building for UI tickets, but does not answer real ones, whose steps need
the class's own helpers (P18 2c) and objects the catalog can't type. Reverse stays low → even
the right page doesn't make the picker choose: the loss is choosing within a page, not finding it.

**Measured (`cold-right-page`, 44 of 44 generated; `compare-right-page*.log`).** Against
`cold-bundle-values`: real `c2u` 0.22 → 0.23, C2 0.18 → 0.18 (ta06 worse); reverse `c2u`
0.26 → 0.24, C2 **0.24 → 0.19** (ta19 worse), C7 22/22 → 19/22 (ta15); test-plan `c2u` 0.15 →
0.19. Re-scored after the scorer change of Part 2 (11-26): the same to two decimals (that change
had no effect on these runs; my first reading, that the scorer hid the gain, was wrong).

What the picker did with the page (`given_page_use.py`, `made_page_calls.py`, free): reverse,
38 picks on the given page in 14 runs, 31 used by the final tests; the tests' calls through the
page are mostly the reference's own (23 of 32 keys), but they make **18 of the 106** reference
keys on that page (17%), and the steps elsewhere got fewer (C2 down).

Against the prediction: reverse 0.35 or more (**fails**: 0.19); real within 0.06 (holds); C7
(**fails** on reverse: 3 runs lost). Reading, as written beforehand: even the right page doesn't
make the picker choose; given a page, it picks correct members but few of the ones the test
needs, and the page crowds out the other steps. The loss is choosing within a page (and across
the test), not finding the page. A page pick list in `run` (P18 3) is not justified by this;
`eval.oracle_pages` stays a diagnostic.

### 3.18 2026-11-26: the helper checks replayed free (`proposals.helper_checks`)

Built from the helper verdict (3.16): a helper's calls fit the suite's definitions; the test can
observe it; a helper that only forwards to one existing call is offered to the writer as that
call (`005a5c5`). Replayed with no model call (`.scratch/helper_checks_replay.py`,
`helper-checks-replay.log`) on the references' own helpers (29) and the 16 judged helpers:

| | first version | narrowed (`727fd03`) |
|---|---|---|
| references' own helpers flagged (false alarms) | 1 of 29 ("drops a value"); 1 is itself a wrapper | **0 of 29** (the wrapper stays: offered as its call) |
| judged unsound (6) caught | 6 | **4** (3 sent back, 1 wrapper offered as its call); 2 missed (no rule sees their fault) |
| judged sound (10) touched | 5 sent back (mostly "always raises": an action helper with one part left as a NEEDS) | 1 sent back, 1 wrapper offered as its call |
| argument findings | 0 anywhere | 0 anywhere |

The narrowing follows the human's rule: an action helper that does its steps and leaves one part
as a NEEDS is a visible gap the judge kept; a check or a value the test reads that can never come
is what the judge objected to. Caveat: the narrowing was decided on these 16 helpers, so the
next verdict on the same tickets confirms the fix rather than proving it.

**Prediction (written before the run).** Run `cold-helpers-checks`: the defaults + the oracle
area + `proposals.enabled`, `new_class_helpers`, `helper_candidates: near_base`,
`proposal_helper_v2` (as `cold-helpers-near`) + `proposals.helper_checks`, `train-cold-area.json`,
22 x 2, against `cold-bundle-values`. About $2, a little more for the helpers sent back. Then the
helper verdict again (`docs/prompt/helper-verdict-prompt.md`, sheet from this run). Expected:
- helpers written and called by the final test: in about as many runs as `cold-helpers-near`
  (real 8 of 18), a few fewer where a check finding couldn't be fixed;
- the verdict passes the 3.16 rule, (a) included: 2 in 3 of the helpers sound;
- no pair worse in both runs because of a helper (attributed run by run, as in 3.15); C2 and
  `c2u` within noise (no recall gain is expected: the helpers do other work than the hidden ones).
Holds: helpers with the checks become the default (the human's reasonable-output rule), then the
held-out check. Fails on (a): the checks don't reach the faults that matter; the two missed kinds
in the verdict notes say what is left.

**Measured (`cold-helpers-checks`, 44 of 44 generated, ta08 r1 remade once after invalid model
output; `compare-helpers-checks.log`).** Against `cold-bundle-values`:

| Kind | helpers accepted / rejected (`cold-helpers-near` before) | runs whose test calls one | `c2u` | C2 | C7 |
|---|---|---|---|---|---|
| real (9 x 2) | 6 / 20 (9 / 17) | 5 of 18 (8) | 0.22 → 0.22 (none worse) | 0.18 → 0.16 (none worse) | 17/18 → 17/18 |
| reverse (11 x 2) | 3 / 19 (4 / 16) | 3 of 22 (4) | 0.26 → 0.27 (ta19 worse) | 0.24 → 0.21 (ta19 worse) | 22/22 → 21/22 |
| test-plan (2 x 2) | 2 / 6 (3 / 5) | 1 of 4 (2) | 0.15 → 0.15 | 0 → 0 | 4/4 → 4/4 |

Attribution: ta19, the only pair worse in both runs, had no accepted helper in either (it was
worse in 3.15 and 3.17 too). Against the prediction so far: helpers in a few fewer runs (holds:
real 8 → 5); no pair worse because of a helper (holds); C2 and `c2u` within noise (holds). 

**The second verdict (the session's reply, 11-26; 9 items, 11 helpers; `docs/prompt/helper-verdict-2-prompt.md`;
codes in `.scratch/helper-verdict-2-codes.txt`).**

| Measure | First verdict (3.16) | Second, with the checks |
|---|---|---|
| helpers sound (H1 and H2 `yes`/`partly`, H4 `keep`/`edit`) | 10 of 16 | **5 of 11** |
| helpers duplicating a member the suite has (H3) | 8 of 16 | 8 of 11 |
| reads better: with / without / same (T1) | 13 / 1 / 0 | **3 / 5 / 1** |
| reasonable (T2): with / without | 12 / 6 of 14 | 7 / 7 of 9 |
| rejected (T3): with / without | 2 / 9 | 6 / 5 |
| median minutes (T4): with / without | 60 / 60 | 60 / 60 |

Against the pass rule: (a) **fails** (5 of 11; 8 needed); (b) holds (7 against 7; worse on 1);
(c) holds (worse on 1; median equal). Against the prediction: the verdict passes (**fails**).
The judge's most common problem: helpers that raise "not implemented" after a partial setup
(the kind the narrowed checks let through, on the human's rule), and helpers that redo what the
suite or the base already provides; some misuse a member. What it liked best: small wrappers
over one suite action, which the wrapper check now replaces by the call.
Reading: with fewer and checked helpers, the tests are no longer better than with the NEEDS
left in place, and the helpers are less often sound. Two verdicts (25 helpers) say the same
thing: a written helper mostly redoes an existing member or does other work than its step; the
loss sits before the helper writer, in the step that declares a gap where the suite already has
the member, not in the helper. Small samples (9 and 14 items) and an unvalidated judge. The
helper switches stay off (`helper_candidates: near_base`, `new_class_helpers`, `helper_checks`).

### 3.19 2026-11-26: area style with a guard (P18 2e; free)

The human's rule (11-25): a new test follows its area's own cosmetic style unless that style is
extreme. Measured with no model call (`.scratch/area_style.py`, `area-style*.log`; the real
suite's test and data files; an area is a test file's folder):

| | indent | quotes | JSON indent | JSON key spacing |
|---|---|---|---|---|
| suite: distinct values, majority's share | 3, 90% | 2, 59% | 4, 77% | 2, 73% |
| areas (2+ files) differing from the suite / rare (value under 10% of files) / split (files agree under 2/3) | 2 / 2 / 1 of 17 | 5 / 0 / 2 of 17 | 3 / 2 / 3 of 18 | 9 / 0 / 2 of 18 |
| references whose own file the rule reproduces (the reference left out of its area): configured | 20 of 22 | 13 | 14 of 16 | 11 of 16 |
| area majority | 20 | 16 | 14 | 11 |
| area majority, guarded | 20 | **20** | 14 | 11 |

The configured style is the suite's majority on all four. The guard changes only quotes, in two
large areas whose files are split, and there it reproduces 4 more references than the area's
majority and 7 more than the configured value; it is never worse. On the outputs of
`warm-bundle`: code added to an existing file already follows the file (quotes 38 of 38, indent
36 of 38); the 6 new files match the reference as often under the guarded rule as under today's
(template's file) rule (quotes 4, indent 6). In a new area (cold) there are no area files and the
configured style applies, as before. JSON: the guard changes nothing; not built for JSON.
Built as a free code-only change (`7a97907`, `style.area_majority`, on): a new file in an
existing area takes the area's majority indent and quotes, guarded, instead of its template's.

### 3.20 2026-11-27: how much of a reference another test holds (precedent ceiling; free)

`.scratch/precedent_ceiling.py`, `precedent-ceiling.log`; `train.json`, the full suite (7,587
tests). A test's steps: what its calls and writes reach (suite model), its own-class helpers
replaced by what they reach; its data: key paths two levels deep. A code-only mechanism
profile (no words): the data sections it uses, the request methods in its expectations, page
objects reached or not, its class's nearest framework base. Shares of the reference's steps:

| Pool | held by | real (9) | reverse (11) | test-plan (2) |
|---|---|---|---|---|
| cold (outside the area) | the best test there is (upper bound) | **0.34** (data 0.47) | 0.29 (0.37) | 0.40 (0.64) |
| | the top 5 by profile | 0.16 (data 0.37) | 0.09 (0.25) | 0.13 (0.64) |
| | the best test's rank by profile, median | 359 | 1,214 | 1,664 |
| warm (the area's other tests in) | the best test there is | **0.75** (data 0.56) | 0.93 (0.51) | 1.00 |
| | the top 5 by profile | **0.58** (data 0.52) | 0.49 (0.48) | 1.00 |

16% of a real reference's steps sit in its own class (helpers' private parts) and no other
test has them. Reading: a new area's steps are mostly not in any other test (cold ceiling 0.34
real, and the profile does not find even that), so no precedent, by words or by mechanism, can
carry a cold test's steps; a cold test can get its frame and data from elsewhere (data 0.47),
not its steps. Warm, the area's tests hold three quarters, and a crude code profile already
puts 0.58 in its top 5, while the tool's warm output makes 0.26 (C2, `train-warm-v7` /
`warm-bundle`): the warm loss is after the steps exist in the suite.

**Where the warm runs lose them** (`.scratch/context_ceiling.py`, `context-ceiling.log`;
`warm-bundle`, 44 runs; same step measure; a class or page object in context counts all its
members as shown, so "in context" is generous):

| | real | reverse | test-plan |
|---|---|---|---|
| in the retrieved hits | 0.60 | 0.95 | 1.00 |
| in the writer's context (hits, template, target class, helpers) | **0.71** | 0.88 | 1.00 |
| made by the output (`c2u`) | **0.38** | 0.72 | 0.49 |

Retrieval is not the main warm loss: the writer is shown about 0.71 of a real reference's
steps (in about 14 chunks) and makes 0.38. The loss is choosing among what it is shown, which
the draft can't steer: half of a real test is decisions the ticket doesn't state (3.7).


### 3.21 2026-11-27: what the ticket analysis names (P19 step 1; `draft_v8`, warm)

`.scratch/analysis_clues.py`, `analysis-clues.log` (22 calls, under $0.10; two tickets needed a
second call: the CLI gave up once on the strict schema) and `analysis-clues-c.log` (the same
drafts recounted, no calls). Warm: the codebase summary leaves out only the pair's hidden tests.
A value counts as named when it appears, case and spacing aside, in the analysis' literals or
data. Area: the reference's folder name inside the analysis' area. Page: a word of a page class
the reference works on inside where or area.

| | real (9) | reverse (11) | test-plan (2) |
|---|---|---|---|
| reference values (entries and code strings, 3+ chars) | 199 | 106 | 58 |
| ... of those in the ticket at all | **14 (7%)** | 25 | 11 |
| ... of those the analysis names (literals, data) | **13** (14 anywhere in it) | 20 (23) | 8 (11) |
| area names the reference's folder | **4** | 5 | 2 |
| where names its page (references with a page) | **1 of 4** | 7 of 7 | 0 of 2 |
| context listed, references that seed state | 5 of 5 | 6 of 6 | 2 of 2 |
| check kind agrees (small word list; crude) | 4 | 8 | 0 |
| tickets with feature words | **0** | 3 | 0 |
| clues quoted / inferred / missing | 212 / 62 / 52 | 225 / 60 / 62 | 59 / 13 / 10 |
| quotes the ticket lacked (made inferred by code) | 4 | 4 | 2 |
| questions for the person, a ticket | 5.7 | 5.3 | 6.5 |

Reading:
- **The analysis is faithful to the ticket.** It names 41 of the 50 reference values the
  tickets hold in its literals and data (48 anywhere in it); 10 of 496 quotes were not the
  ticket's words and code made them inferred.
- **But a real ticket holds 7% of its reference's values.** The rest (paths, response fields,
  seeds, names) are decisions the ticket doesn't state, as in 3.7. No reading of the ticket can
  supply them; the analysis lists them as questions (about six a ticket), which is where the
  person's edit (step 3) comes in.
- **Relating the ticket to the codebase is weak on real tickets:** the right area 4 of 9, the
  right page 1 of 4 (reverse tickets, written from their test, 7 of 7). The summary per area
  is not enough for the model to place a real ticket.
- **No real ticket introduces feature words** (0 of 9): the product code is not worth fetching
  (P19, the human 11-27).
- Context is listed whenever the reference seeds state, but only its presence is measured, not
  its content; the check-kind count rests on a word list and is not read further.
- Gate ("names a clear share of what the references use"): **holds for what the ticket says,
  not for what the reference uses.** Step 2 can add to the writer only what the analysis adds
  beyond the draft (mechanism, context, strength, an area half right), so its expected gain is
  small; its prediction is written before its run.

Next (P20): a scout over the suite model for the placement, guides as checked rules for the
domain decisions, and the scenario fields asked of the person with a proposal.

**Past runs had no guide (checked 11-27, 3.22):** the guides would have described their
references, but no yardstick run had one in its context, so none was told about its reference.

Found on the way: the summary's ties were ordered by set order, which changes with each
process's hash seed, so the summary (part of the draft cache key) changed between runs and no
draft was ever reused. Fixed (`07addd1`, ties by name, a test under three seeds).


### 3.22 2026-11-27: the values a person would be asked, and the guides (P20 step 1; free)

**(a) The references' values by kind** (`.scratch/value_kinds.py`, `value-kinds.log`;
`train.json`). A value is a leaf of the reference's entries (its key path, list positions
folded), or a string constant of its test function. Its neighbours: the other tests of its
folder, the pair's hidden ones left out. Each value gets the first kind that fits:
placeholder; filler (the neighbours with that key mostly hold this value); in the ticket;
scenario (a question for the person).

| | real (9) | reverse (11) | test-plan (2) |
|---|---|---|---|
| data values | 263 | 108 | 120 |
| ... filler (the area's usual value: code can adapt it) | **146 (56%)** | 57 | 89 |
| ... placeholder | 4 | 8 | 2 |
| ... in the ticket | 3 | 14 | 9 |
| ... scenario: the area's most common value for the key is right | **2** | 10 | 2 |
| ... scenario: the key is in the area, its usual value is another | **56** | 18 | 18 |
| ... scenario: no neighbour has the key | **52** | 1 | 0 |
| code strings | 93 | 54 | 11 |
| ... in a neighbour test's code / scenario | 52 / 41 | 40 / 12 | 8 / 3 |
| **questions a test** (scenario keys), median (max) | **2** (28) | 0 (7) | 8 (8) |
| ... with the code strings | **5** (49) | 3 (7) | 10 (10) |
| ... tests with 5 or fewer (data keys) | 8 of 9 | 9 of 11 | 0 of 2 |
| marker values registered in the suite's `pytest.ini` | 21 of 32 | 33 of 47 | 8 of 10 |
| markers equal to the area's majority | 20 of 24 | 30 of 36 | 4 of 6 |

Reading:
- **The gate holds**: a real test would leave the person a median of 2 data questions (5 with
  its code strings); 8 of 9 real tests have 5 or fewer. One real test has 28 (49), a test with
  a large block new to its area.
- **Half the values can be adapted from the area** (56% of a real reference's data values are
  the area's usual value for that key): the "adapt, not copy" route is real.
- **The proposal from the area's usual value is almost never right** (2 of 58 real scenario
  values whose key the area has): a scenario field is one the area varies, so its most common
  value is the wrong guess. The proposal needs another source; to be checked free (step 8:
  the nearest entry with the same key, the analysis' literals, the scout's targets).
- **Markers**: the area's majority already matches 20 of 24 real markers; `pytest.ini` holds
  two thirds of their values (not all are registered). Code chooses them; the model doesn't.

**(b) The guides** (`.scratch/guides_check.py`, `guides-check-warm.log`, `guides-check-cold.log`):

| | |
|---|---|
| guides on the suite | 135 built (1 framework guide) and 2 authored |
| references whose file a built guide was built from | 22 of 22 |
| ... whose class / test a guide names | 20 / 4 of 22 |
| `guides.use_in_generation` in the yardstick reports (`warm-bundle`, `cold-bundle-values`) | on |
| runs with a guide in the context | **0 of 44 warm, 0 of 44 cold** |

Reading: the guides exist for every training area and describe the references (classes named
in 20 of 22), but **no eval run ever read one**. The eval runs each pair on a copy of the repo
in a folder named after the pair, and the guides folder is looked up by the repo folder's name
(`guides_dir`), so the copy finds none. Checked on the stand-in: a guide is found from the repo's
own folder and not from a copy named like the eval's. Real use, on the repo itself, would find
them; runs outside the eval (the early manual trials) may have read them. So the guides were never measured, the "no visible effect" of DESIGN 2.2 says
nothing about them, and no past run was told about its reference. P20's guides must be looked
up from the original repo's name, and be built with the references left out, since the old
ones would leak.

**(c) What building the training areas' rules costs** (`ticket2test rules --estimate --areas-of
train.json --leave-out train.json`, totals only, `rules-estimate-2.log`): the 22 references sit
in 12 areas (large areas are split into one sub-area per module); 31 linked tests left out;
worst case $1.89 on Sonnet. The private config's `guide` step model is Haiku.


### 3.23 2026-11-27: the training areas' rules built (P20 step 5; Sonnet API, $1.12)

`ticket2test rules --areas-of train.json --leave-out train.json`, the `guide` step on Sonnet for
this command (`rules-build.log`); counted by `.scratch/rules_counts.py` (`rules-counts.log`,
counts only). 12 areas (the 22 references' sub-areas), 31 linked tests cut from the material.

| | |
|---|---|
| built | 12 of 12; spent **$1.12** (worst case $1.89) |
| items written | 310 |
| ... rules (mechanism / check / scope) | 35 / 33 / 21 |
| ... behaviours of helpers and page actions | 87 |
| ... data notes | 27 |
| ... fields (scenario / filler) | 36 / 21 |
| ... pitfalls | 50 |
| dropped by the name check | **1** |
| items with no code name behind them | 0 |
| guides naming a left-out reference's test | **0** |
| paths or chains written (asked for none) | 1 |

Reading: the gate (most items keep their names) holds, 309 of 310, and no guide names a
left-out reference. But the name check only says a name exists (it also accepts data keys and
values), not that the item is true: whether the rules are right is step 7's review and judge.
One path slipped through despite the prompt; code could strip paths, not needed yet.


### 3.24 2026-11-27: the scout on the training tickets, warm (P20 step 6)

Written before the run. `.scratch/scout_pass.py` on `train.json` (warm: only the pair's linked
and hidden tests left out), the P19 analysis drafts from the cache, Haiku CLI (`investigate`
step), about 20 calls a ticket. Against: the analysis' area (4 of 9 real, 3.21), today's
writer context (0.71 of a real reference's steps in about 14 chunks, 3.20).

Prediction (real tickets): the reference's area is a kept target's on **6 or more of 9**; its
pages kept for about half; the kept targets hold **0.55-0.70** of its steps in **8 or fewer**
targets, and all targets read hold more (the cut loses some). Reverse tickets higher on all.
The gate (P20 step 6): area clearly above 4 of 9; steps held at or above 0.71 with fewer
chunks. Below 0.71 but with half the chunks is a mixed result, read with step 9.


**Result** (`scout-pass.log`; 22 tickets, about 12 calls each, no read failed, every scoping
stopped by itself after about 5 turns):

| | real (9) | reverse (11) | test-plan (2) |
|---|---|---|---|
| the reference's area is a kept target's | **4** (predicted 6+) | 10 | 2 |
| ... any target's | 5 | 11 | 2 |
| the reference's pages kept | 2 of 4 | 4 of 14 | 1 of 2 |
| its steps held by the kept targets | **0.35** (predicted 0.55-0.70) | 0.61 | 0.31 |
| ... by all targets read (before the cut) | 0.35 | 0.61 | 0.31 |
| ... named for a draft line in a read's uses | 0.19 | 0.17 | 0.06 |
| targets read / kept a ticket | 6.1 / 4.1 | 6.5 / 5.7 | 9.5 / 8.5 |
| names scoping gave that the graph lacked | 26 | 17 | 5 |

**Why** (`.scratch/scout_diag.py`, `scout-diag.log`, from the saved results, free):
- The lookup missed names in common forms: on real tickets 21 of the 26 were bare member names
  (no class), 13 of them naming one member only; on reverse tickets 14 of 17 were test ids
  written the pytest way (`::` before the test). A lookup bug, not the model's.
- Scoping names members and classes, not similar tests: real kept targets were 14 classes,
  14 members, 2 pages and 6 tests; 5 of 9 real tickets named no test. A member shows one step,
  a test a whole sequence, so the steps held stay low. It made about 4 lookups a ticket.
- The relevance cut lost nothing (all read = kept).

**As an addition to today's context** (`.scratch/scout_adds.py`, `scout-adds.log`; the
`warm-bundle` runs' writer context plus the scout's kept targets; free):

| | real | reverse | test-plan |
|---|---|---|---|
| in today's writer context | 0.71 | 0.88 | 1.00 |
| the scout's kept targets | 0.35 | 0.61 | 0.31 |
| **both** | **0.79** | 0.93 | 1.00 |
| the scout adds (in its targets, not in the context) | 0.07 | 0.05 | 0 |

Reading: the scout enriches the ticket before the draft; retrieval and the writer still run
after it, so the comparison that counts is what it adds, not what it holds alone (corrected
11-27: an earlier reading here judged it as a replacement for retrieval, which it was never
meant to be). It found the reference's area no better than the analysis alone (4 of 9 real),
and its four kept targets add 0.07 of a real reference's steps to today's context. Two general fixes follow from the diagnosis, not from single tickets:
resolve bare member names that name one member and pytest-style test ids; ask scoping for the
tests of the same kind, not only members. The writer's loss is choosing among what it is
shown (0.71 shown, 0.38 made, 3.20), so more coverage is not the main lever; what the scout
gives that retrieval doesn't is a role and a draft line per target, which step 9 tests.


### 3.25 2026-11-27: the scout v2, warm (P20 step 6, rerun)

Written before the run. Changes from 3.24, all general (from its diagnosis): the lookup
resolves bare member names that name one member, pytest-style test ids and names copied from a
find line; scoping (`scout_scope_v2`) asks first for the tests of the same kind and must make 3
lookups before its targets count; the tracks read the ticket's steps from the analysis, not a
draft (they run before it). Same tickets, same analyses, Haiku CLI.

Prediction (real tickets): names the graph lacks fall from 26 to under 8; most tickets name a
test; the reference's area is a kept target's on 6 or more of 9; the kept targets hold
0.45-0.60 of its steps and add 0.10 or more to today's context (0.71 -> 0.80 or more); about
15 calls a ticket.


**Result** (`scout-pass-v2.log`, `scout-adds-v2.log`, `scout-diag-v2.log`; 22 tickets, no read
failed, every scoping stopped by itself):

| | real v1 | **real v2** | predicted | reverse v1 | reverse v2 |
|---|---|---|---|---|---|
| names the graph lacked | 26 | **5** | under 8 | 17 | 2 |
| tickets that named no test | 5 of 9 | 3 of 9 | most name one | 6 of 11 | |
| kept tests (in the reference's folder) | 6 (4) | 14 (7) | | 8 (7) | |
| the reference's area is a kept target's | 4 | **4** | 6+ | 10 | 9 |
| its steps held by the kept targets (all read) | 0.35 (0.35) | **0.38 (0.43)** | 0.45-0.60 | 0.61 | 0.76 |
| ... named for a ticket step in the reads' uses | 0.19 | 0.23 | | 0.17 | 0.28 |
| **added to today's context** (0.71 real, 0.88 reverse) | +0.07 | **+0.07** (0.79) | +0.10 | +0.05 | +0.10 (0.97) |
| targets kept / calls a ticket | 4.1 / 11.9 | 6.7 / 15.3 | 15 calls | 5.7 / 12.4 | 9.2 / 17.6 |

Reading: the fixes did what they were for (unresolved names 26 -> 5; twice the kept tests,
more of them in the reference's folder), and reverse tickets gained clearly (0.61 -> 0.76,
adding 0.10). On real tickets the outcome didn't move: the area is still found 4 of 9, the
kept targets hold 0.38, and they add the same 0.07 to today's context. The prediction missed
on all three. The cut now loses a little (0.43 read, 0.38 kept). A real ticket doesn't say
where it belongs, and reading the graph doesn't settle that either: the area is the person's
call in `run` (and the oracle's in the eval). What the scout gives beyond coverage is a role and
a ticket step per target (0.23 of a real reference's steps named for a step); whether that helps
the draft and the writer choose is only measured end to end (step 9).


### 3.26 2026-11-27: Track B on the training tickets (P20 step 7)

`.scratch/rules_pass.py` (`rules-pass.log`): per ticket, the rules guides of the scout v2's kept
targets' areas (3.25), distilled for the ticket and reviewed against the kept targets' code;
Haiku CLI, 2 calls a ticket with a guide.

| | real (9) | reverse (11) | test-plan (2) |
|---|---|---|---|
| tickets with a guide fetched | **5** | 9 | 2 |
| rules kept | 36 (on 4 tickets) | 56 | 20 |
| ... as the guide wrote them / revised by the review / added from the code | 17 / 6 / 13 | 20 / 15 / 21 | 9 / 4 / 7 |
| ... mechanism / check / scope | 13 / 15 / 8 | 27 / 16 / 13 | 6 / 9 / 5 |
| dropped: unknown names / unsupported by the code | 0 / 0 | 1 / 0 | 0 / 0 |

Reading: on 4 real tickets the scout's kept targets sat in areas with no rules guide (only the
12 training areas have one, and the scout found the reference's area 4 of 9, 3.25), so they got
no rules. The review called no rule unsupported: either the rules agree with the code or the
review is lenient; the verdict below tells which.

**The verdict (pass rule written before the reply):** the routine judge checks the 36 rules of
the 4 real tickets that have them (`docs/prompt/rules-verdict-prompt.md`, folder
`rules-verdict`, built by `.scratch/rules_sheet.py`; each rule's source kept apart in
`rules-verdict-key.json`): true / partly / false against the code, applies, needed, harm, and
the important rules missing per ticket. **Pass: at least 70% `true`, at most 10% `harm yes`,
at least 40% `needed yes`.** The rules go into the draft (step 9) only if all three hold.

**The verdict** (the routine judge, 36 rules on t07, t09, t10, t11; codes in
`.scratch/rules_verdict_codes.txt`, notes in the private `rules-verdict/verdicts.md`):

| | all 36 | as the guide wrote them (17) | revised by the review (6) | added by the review from the code (13) |
|---|---|---|---|---|
| true / partly / false | **21 (58%)** / 12 / 3 | **12 (71%)** / 3 / 2 | 2 / 4 / 0 | 7 / 5 / 1 |
| applies | 36 | 17 | 6 | 13 |
| needed | 20 (56%) | 8 (47%) | 3 | 9 |
| harm | 2 (6%) | 0 | 0 | **2** |

Missing important rules: 2 on one ticket, 0 on the others. The judge's most common fault: rules
that restate what the class or its helpers already do (per-class skips, setup and teardown,
waits inside helpers); some cite the wrong class or mechanism.

Reading: **the pass rule fails on `true`** (58% against 70%; harm 6% and needed 56% pass), so
the rules stay out of the draft (`rules.use` off). Split by source, the rules as the guide wrote
them would pass all three (71% true, no harm, 47% needed); the review made them worse: its
corrections turned 4 of 6 into "partly", and the 2 harmful rules are both its additions. That
is a reading of 36 rules on 4 tickets, after the fact: before changing the review, check it on
other tickets (the reverse tickets' 56 rules, with the same rubric and a rule written first).


### 3.27 2026-11-27: the ticket enriched by the scout, end to end, warm (P20 step 9a) — prediction

Written before the run. `ticket2test golden train.json --repeat 2`, the defaults plus
`draft.analysis` and `scout.enabled` (rules off until their verdict passes, 3.26: one change at a
time). The flow: the first draft gives the analysis (its drafts are not used), the scout reads
the leave-one-out copy, the draft is written again with the findings (`draft_v9`), retrieval and
the writer run as before with the findings in the writer's context. Against `warm-bundle`
(3.20: real `c2u` 0.38, reverse 0.72).

Prediction: real `c2u` from 0.38 to **0.42-0.48**; reverse from 0.72 to 0.75 or more; no pair
worse in both runs because of it; validators and collect no worse. Reason: the scout adds 0.07
of a real reference's steps to the context (3.25), and names a ticket step for 0.23 of them; the
writer's loss is choosing (0.71 shown, 0.38 made), which the roles may help a little. If real
`c2u` doesn't move, coverage plus roles isn't what the writer lacks.

---

## What the measurements say together (2026-11-25)

1. **Structure and style can be done by code.** Validators pass on nearly every run;
   invented names are near zero; the class shell, markers and the area's docstring habit
   improved by code alone (3.11).
2. **The specific steps are the hard part, and words don't solve it.** Given the right member
   names, the writer reaches 0.63-0.85; every way of having the tool choose them by words
   (cards, step plan, planner v1-v3, picking, picker v1-v5, co-use, learned members) stayed at
   0.1-0.2 cold or hurt warm (3.6, 3.10, 3.11). A coding agent with lookups did better (3.6).
3. **The tickets are not the main limit; the place and a person's decisions are.** Drafts
   keep what tickets state; about half of a real test is decisions a person makes (3.7).
   Placement lands when someone gives the area (3.6); a short pick list would hold it with
   neighbours (3.11).
4. **A new area lacks what its tests would call**: its own helpers (34 of 85 misses on real
   tickets) and its own seed data (3.5, 3.9).
5. **Every number is a sign, not a proof**: 9 real tickets, 2 runs, large run-to-run noise;
   the reviewer's verdicts are a model session's until the mentor checks a few.
