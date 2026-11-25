# Design step: status

## Start here (2026-11-16)

**Newest (2026-11-25): the style verdict (v2, a session that reads the suite; 5 real cold tickets, run 1, blind).** Bundle against `cold-v8-base`: verdicts reject 5 -> edit 1 / reject 4; minutes 405 -> 380; style better 4 of 5 (1 same), reads better 4 of 5; items wrong 25 -> 18 (method S4 4 -> 0, formatting 4 -> 2, data S7 4 -> 5); NEEDS 14 -> 10, false gaps 7 -> 2. **The class scaffold (S3) is wrong in all 10**: marks copied from another area (wrong component and project values, duplicated markers, decorator order, indent 4 or 6 where the area uses 3, another data-file convention). Readability: members that don't exist with no gap marker, code after a NEEDS raise that never runs. Details below ("The style verdict v2").

**Newest (2026-11-24, branch `style`): "better" now means the team's style, readability included (the human).** Free checks found the class shell the largest style gap (cold real: markers at the reference's level 0 of 88, setup 3 of 18) and comments the only readability gap (the suite comments 7% of its tests, one folder most of them: the rule is "as the area does"). Built, off by default: the skeleton's setup rule fixed, `generate_v8` (the area's docstring/comment habit), `picker.new_area_only`; three pilots (3 tickets each) fixed five bugs of the bundle; the third passed the validators on 6 of 6. Prediction for the bundle below; verdicts later.

**Newest (2026-11-24): three predictions failed.** The picker on the training set warm (real C2 0.25 -> 0.19): off. The new drafts (`draft_v7`/`skeleton_v2`, now the default) on the cold set: real 0.04 -> 0.15 (one pair), reverse 0.19 -> 0.13 with 2 pairs worse. Lever B: 24 helpers written and used on real pairs, real C2 one level down 0.19 -> 0.12: off. Next, free: what the written helpers call against the hidden ones, and why 2 reverse pairs got worse with the new drafts.

**2026-11-22: the picker is paused after four runs; `docs/archive/plan-2026-11-19.md` section 11** says where it stands and the next levers (A: the picker where the area has tests; B: missing-piece proposals; C: another signal than words).

**2026-11-19: `docs/archive/plan-2026-11-19.md`** gathers everything validated, the
experiments pending and the work planned, and is where the next session starts. This file
stays the history.

How the work is done is in `CLAUDE.md` ("How the work is done now", with the goal and method
points 8 to 10 added today). This file is the record: the newest state is in this block, and
the history below it is in the order it happened (today's entries are under "A new plan",
after the right-template result).

- **The goal (the human, 2026-11-16):** tests in the suite's, the team's and the codebase's
  style, also with no similar test or area to copy from. Today's generator adapts a template,
  so the no-template case is the measure that matters.
- **Yardsticks (15 x 2, Haiku API, today's defaults):**

  | Run | What is hidden | C2 mean recall | C3 mean recall | Validators, of generated |
  |---|---|---|---|---|
  | `seed-floor` (warm) | the reference | 0.47 | 0.77 | 30/30 |
  | `right-template` (diagnostic) | the reference; right template given | 0.56 | 0.75 | 27/27 |
  | `cold-class` | and the class's other tests | 0.38 | 0.65 | 26/26 |
  | `cold-area` | and every test file of the folder | 0.00 (see 2026-11-17: about half of the reference's calls can't be reached there) | 0.50 | 27/30 |
  | `right-steps` (diagnostic) | the reference; right template and the reference's calls given | 0.85 | 0.83 | 28/28 |

- **Where the loss is, from today's free checks and Haiku's audit:**
  - Placement is a template problem: the right template lifts C1 from 60% to 83%. The class is
    clear from the ticket and draft on 5 of 15. D6 (the QE names the nearest test) fits, for
    tickets that have a neighbour.
  - The tickets are not the limit on helpers and data: about one item in ten of a reference
    test comes from outside the ticket and the suite; the drafts keep what the ticket states.
  - With the right template, half of what is still missed was in the output's own class, a
    quarter elsewhere in the suite, a fifth nowhere else.
  - On ticket-stated steps the tool never skips: 7 of 11 "missed" helpers are another route
    Haiku judges equivalent (C2 overstates there), 4 are weaker. Whether another route passes
    review is the team's call.
  - The data side is a real loss, and mostly follows from the test doing less (no backend
    check, no data read); under the right template it is concentrated in g10 (no template),
    g13 and g11.
  - Without the class's tests the output is still valid; the tool attaches to a sibling class.
- **Done:** `cold-area`: every output went to another folder and helper recall is 0.00 on all
  30 runs (the tool adapts another area's test). `right-steps`: with the reference's calls
  given, helper recall goes from 0.56 to 0.85, so the writer is not the limit; the choice of
  members is. Both were read against predictions written before the runs.
- **Agent upper bound, with neighbours (2026-11-17):** helper recall 0.69 on six tickets, the
  tool 0.42 with the right template; better on four of six, as predicted. Data 0.77 against
  0.73: lookups find the calls, not the data.
- **Agent upper bound, no template (2026-11-17):** the agent makes 6 of the 12 reachable
  reference calls on six tickets, the tool 1 of 24; three of six tickets above 0 (predicted
  four). The first scoring (0.08) could not see a new class's calls; corrected below.
- **Phase B decided (2026-11-17):** build the planning step (the model chooses members by
  lookup, code checks, the writer writes from the plan), first slice behind
  `generate.planner.enabled`, branch `planner`. Its prediction is written below, before any
  code. The verdict on 15 outputs waits for the build. `generate.step_plan` and
  `generate.context_member_cards` are **removed** (measured, moved nothing).
- **Then (Phase A, nothing here tunes the tool):** the human's verdict on 15 outputs
  (`docs/archive/verdict-sheet.md`); the agent upper bound on about five tickets
  (`docs/prompt/agent-upper-bound-prompt.md`). **Phase B:** one design direction, with its predicted
  effect written first. **Phase C:** build it behind a switch, golden warm and cold, the
  held-out set once, then the blind try (`docs/blind-try-rubric.md`).
- **Not to do:** more placement rules; rules fitted to single tickets (the class-habit floor
  was dropped for that); more context hints (guides, glossary, member cards, step plan and a
  stronger model all moved nothing).
- **Open:** runs that fail to generate (the code doesn't parse; 2 to 4 of 30 a run; needs one
  `--debug-log` run and a masked look); g01 overflows the context budget under a pinned
  template; the always-on context pieces were never ablated (plan step 3); C8 tests names
  only; `glossary_class_wins` waits for a person's look at g12's glossary entry.
- **On:** `knowledge.use_in_templates`, the joined-marker fix, the updated and reviewed
  glossary, `generate.seed_floor` (found and judged on the golden set: its real test is the
  held-out set). **Off:** `knowledge.search_named_classes`,
  `generate.reuse.glossary_class_wins`,
  `eval.oracle_template`, `eval.oracle_steps` (diagnostics, never on by default).
  **Removed:** `kind_as_preference`, `class_from_retrieval`, `dataless_hit_class`.
- The container's memory limit is 8 GiB since today; one golden run uses up to 4.9 GiB, so
  runs go one at a time. Pushed on 2026-11-13; today's commits are local until the next OK.

## Phase B (2026-11-17): the decision, and the prediction for the first build

**Decision (the human, 2026-11-17).** Build the planning step: the model chooses the members
by looking them up, code checks the plan, the writer writes from it. The person's verdict on
the 15 yardstick outputs is put off until this is built and measured (it goes to the human's
mentor, and outputs of the new build are the better thing to send). The three team questions
are being answered by the human now, provisionally. The agent rule in `CLAUDE.md` has a fifth
agent, Planning. `design-step` is merged into `main`; the work is on the branch `planner`.

**Why this, from the measurements only** (section 6 of `docs/archive/design-direction.md`):
assumption 1 holds (`right-steps`: given the calls, helper recall 0.85) and assumption 2
holds as far as six tickets can say (the agent upper bound: 0.69 against the tool's 0.42,
four of six). Assumption 5 is mostly false (data can't be derived from calls), and the agent
runs agree (data 0.77 against 0.73).

**The first build is the smallest slice that puts assumption 2 inside the tool:**
- `generate.planner.enabled` (off by default). After the template and the draft are known,
  the model gets the draft as numbered lines and the investigation's read-only tools, within
  a turn budget, and returns rows: `call` or `check` (a member), or `gap` (what is missing).
- Code checks each row: the member exists (catalog), or it is marked `unknown` when the
  catalog can't type the chain (a third of the references' calls are like that, and the
  agent's whole lead was there), never rejected for that alone. Rows that fail go back, for a
  capped number of rounds on one shared budget.
- The plan reaches the writer the way `eval.oracle_steps` gives it the reference's calls (the
  path `right-steps` measured: 0.85 with nothing enforcing it). So this slice enforces
  nothing either: planned calls the test doesn't make are counted in the run's record and
  put on the reviewer's checklist. Enforcement through repair is added only if that count
  shows the writer dropping them.
- Counters in every run and in the golden report: turns and rounds used, how it stopped,
  near cap.
- **Not in this slice:** `seed` rows and anything else about data; a scaffold without a
  template; placement. The template path stays as it is underneath. Each is a later slice
  with its own prediction.

**Prediction, written before any code (15 x 2, Haiku API, against `seed-floor`):**

| Measure | Yardstick | Predicted with the planner on |
|---|---|---|
| C2 mean recall, warm | 0.47 | 0.58 or more |
| C2, the six agent tickets (g04 g05 g06 g10 g13 g15) | 0.40 | 0.55 or more (the agent: 0.69, with the place given) |
| C3 mean recall, warm | 0.77 | within 0.03: this slice does nothing for data |
| C1 | 60% | unchanged: placement is not touched |
| Validators, of generated | 30/30 | no worse than 28 |
| C2, `cold-class` | 0.38 | 0.45 or more |
| Runs that hit or nearly hit a cap | | under a third; over that, the tools or the plan format are wrong, not the cap |
| Model calls a run | about 4 | about 8 to 12 |

By the keep rule, per ticket: kept when the tickets with a helper miss improve in both runs
and none gets worse in both. If C2 stays within 0.05 of the yardstick while the plans
themselves hold the reference's calls (scored like the agent's outputs), the loss is in
handing the plan to the writer, not in planning. If the plans don't hold them, the tool's
lookups are weaker than a coding agent's, and the tools are what to fix. `cold-area` is not
part of this prediction: half of the reference's calls can't be reached there, and this slice
keeps the template.

**Built (2026-11-17, branch `planner`, off by default).** `generate/planner.py`,
`models/plan.py`, `prompts/planner_v1.md`, `generate.planner` in the config (8 turns over all
rounds, 2 rounds, a later round gets 2 turns, 4 lookups a turn; the tools and their output
caps are the investigator's). It runs after placement is decided, for a new method or a new
module, in the class the test goes into or is built like. A run's record has `plan` (how it
stopped, turns, rounds, rows by kind, unknown rows, lookups: counts only), `plan_near_cap`
and `plan_unmade`; the golden log prints the first; the plan itself is kept as `plan.json`
next to the generated test. A planner that fails is a note and the test is written as
without it. Tests: `tests/test_planner.py` (fake model, stand-in).

**First paid check (2026-11-17, `planner-check`, g06 and g13, one run each): the planner
runs inside its caps' mechanics, and plans badly.** Not a result on the prediction (two runs);
a check that the thing works before 30 runs are spent.

| | g06 | g13 |
|---|---|---|
| Stopped | turn budget, 8 of 8 turns, round 2 used | done, 5 of 8 turns, round 1 |
| Lookups | 23 | 13 |
| Rows | 3 seed, 6 gap, no call | 2 call, 2 seed, 3 gap |
| Members named and refused by the check | 4 (helpers of the class, one level) | 0 |
| ...that exist on the reference's class | 0 of 4: they were invented | |
| The reference's calls found | 0 of 4 | 2 of 6 |
| Planned in the reference's class | no (C1 failed) | yes |
| C2 (yardstick) | 0.25 (0.25) | 0.67 (0.75) |
| Planned, not in the test | 0 | 0 |

(`.scratch/plan_facts.py`, `.scratch/plan_class.py`: counts only.) The same model as a coding
agent, with the place given, found 4 of 4 and 4 of 6 on these two tickets.

What holds: the check refused every invented member and turned it into a gap, nothing was
guessed into the test, and the writer made every call it was given. What doesn't: the plans.
Three differences from the agent's sessions, none measured yet, so none is fixed yet:
1. **What it can keep in view.** The planner's tool outputs are cut at 3,000 characters each
   and the whole transcript at 24,000 (the investigator's caps, made for a cheap retrieval
   step); older outputs are dropped. With 23 lookups most of what it read was gone by the
   time it wrote rows. The agent read 6 to 17 files whole. A dropped-output counter is the
   free way to see this.
2. **The place.** g06 was planned in the wrong class (placement is wrong on 40% of the
   yardstick); the agent was given the right one. `eval.oracle_template` gives the planner
   the same condition.
3. **The prompt leans to gaps** ("a gap is a correct answer"): 5 of 16 rows are gaps the
   model chose itself.

Next, in this order: count dropped outputs (code, free); rerun the same two tickets with
the right template pinned, so the planner is read apart from placement and like the agent
(about a tenth of a run). The 15 x 2 run waits until the plans on these two are near the
agent's.

**The same two tickets with the right template pinned (2026-11-17, `planner-check-pinned`):
the place and the memory are not the cause.**

| | g06 | g13 |
|---|---|---|
| Planned in the reference's class | yes | yes |
| Stopped | turn budget, 8 of 8, round 2 used | done, 8 of 8 turns |
| Lookups; outputs cut; outputs dropped from view | 27; 1; 2 | 26; 5; 3 |
| Rows | 1 call, 1 check (unknown), 3 seed, 4 gap | 4 call, 2 seed, 2 gap |
| The reference's calls found | 0 of 4 | 2 of 6 |
| C2 (`right-template`'s mean for the ticket) | 0.00 (0.25) | 0.67 (0.75) |

- Guess "it forgets what it read": **no.** 2 and 3 outputs of 26 dropped.
- Guess "the wrong class": **no.** With the right class g06 still finds none.
- **The plan made g06 worse** (0.25 to 0.00): the writer followed it, gaps included, and
  left out what the template alone would have given. A thin plan is not neutral.
- What is left is what the planner can see. Its tools read the index: members by class,
  chains, outlines. Three of g06's four reference calls are ones the catalog can't resolve,
  which is exactly where the agent's lead was (above). They are visible in the code of the
  class's tests and helpers, read as text, and not in a member list. The agent read 6 files
  whole and found 4 of 4 with 11 lookups; the planner made 27 index lookups and found none.

So the index-tool planner is not the agent that was measured. The measured thing read files.
Next design decision (not built): the planner's lookups become reads of the repo copy as
text (a file or a range of it, a text search, a folder listing; read-only, capped, inside the
copy only, which the agent rules allow), with a view large enough to keep them, and a plan
that adds to the template's calls instead of replacing them when it has gaps.

**Planner, second version: it reads files (decided 2026-11-17, the human: "do it"). Written
before the code.**

What changes, and only this: the lookups. The loop, the plan's rows, the code check, the
counters and the switch stay.
- Three tools over the repo copy as text, replacing the index tools for the planner: `read`
  (a file or a line range), `grep` (a pattern across the copy), `list` (a folder). Read-only,
  no path outside the copy, nothing executed, outputs scrubbed and capped.
- Its own view: about 16,000 characters an output and 120,000 for the history (the
  investigator's 3,000 and 24,000 were made for a cheap retrieval step).
- It starts from the file of the class the test goes into and is told to read it first.
- A member the catalog can't type is kept as `unknown` only when a tool output showed its
  name; one that no output showed is sent back (`unseen`). So `unknown` is backed by what
  was read, which is the design's "cited evidence is in the tool log".
- The plan adds to the template: a gap row no longer tells the writer to leave the step out.

**Prediction (g06 and g13, one run each, right template pinned, as in the two checks above):**

| | g06 | g13 |
|---|---|---|
| The reference's calls in the plan (first version; the agent) | 3 of 4 or more (0; 4) | 4 of 6 or more (2; 4) |
| C2 of the written test (first version; without the planner) | 0.75 or more (0.00; 0.25) | 0.67 or more (0.67; 0.75) |
| Stops on a cap | at most one of the two | |

If the plans reach those numbers, the 15 x 2 run of the Phase B prediction follows. If they
don't, with the files readable and in view, a planner made of this project's own tools does
not reproduce the coding agent, and the next question is whether the step should call a real
coding agent (read-only, in the copy) instead. Cost: more than the first version, since whole
files are re-sent every turn; measured on these two runs before any larger one.

**The second version measured (2026-11-17, `planner-v2-pinned`): the prediction failed.**

| | g06 | g13 | Predicted |
|---|---|---|---|
| The reference's calls in the plan | 0 of 4 | 1 of 6 | 3 of 4, 4 of 6 |
| C2 of the written test | 0.00 | 0.67 | 0.75, 0.67 |
| Turns; lookups | 1 of 8; **0** | 4 of 8; 7 | |
| Rows | 3 seed, 6 gap | 2 call, 2 seed, 3 gap | |
| Stopped | no actions asked | done, round 2 used | |

With files readable and room to keep them, the model hardly looked: on g06 it asked for no
lookup at all and returned six gaps on its first turn; on g13 seven lookups in four turns.
The same model in a coding-agent session made 11 to 15 lookups on these tickets and found 4
of 4 and 4 of 6. So what differs is not the tools or the view (both versions had enough of
each to do better than nothing) but the loop: here the model is asked, once a turn, for a
JSON object with an `actions` list, through a one-shot call; there it works in the agent loop
it was trained for. Two versions, two failures, on the same two tickets: by the rule written
before this run, a planner made of this project's own tools does not reproduce the coding
agent. Changing the prompt again to make it look more would be the third change fitted to
these two tickets (method point 8).

What stands: the code check, the counters and the hand-over to the writer all work, and they
don't depend on who makes the plan. **Open for the human:** let the planning step call a real
coding agent (the Claude Code CLI the tool already uses as its model, with only its read,
search and list tools, confined to the copy, a turn cap, and the same plan JSON checked by
the same code). That changes the agent rule ("its tools are the project's own functions")
and works only with the CLI provider, so it is the human's decision.

**Decided by the human (2026-11-17): the planning step does not call a real coding agent.**
The reason: the project would then be no more than a validator a coding agent could call as
a skill. The tool's own steps must do the work. The planner stays in the code, off by
default, with both failed checks recorded above; what comes next is a rethink of the whole
design, stage by stage, before anything else is built.

**A free check for the rethink (2026-11-17, `.scratch/usage_ceiling.py`, no model): where
else the reference tests' calls can be found by syntax alone.** The idea being weighed: code
extracts, at index time, what each test calls in order (as written, no type resolution) and
what the framework defines, so the choice of members is made from counted usage instead of
by a model looking things up. Each of the 56 `self` calls of the 15 references, put in the
first place that has it:

| Where the same call is found | Calls | Share | Running total |
|---|---|---|---|
| Another test of the reference's class makes it, as written | 33 | 59% | 59% |
| A test of another class in the same folder | 10 | 18% | 77% |
| A test elsewhere in the suite | 1 | 2% | 79% |
| No test, but a function or method of that name is defined outside the tests (the framework) | 9 | 16% | 95% |
| Only a method of the reference's own class has the name | 3 | 5% | |
| Nowhere | 0 | | |

- A usage table of the class alone holds 59% of what the references call; with the folder
  77%. The tool's helper recall is 0.47, and it has those tests in reach: g04 and g13 have
  every reference call in their class's other tests (179 and 84 tests) and score 0.20 to 0.75.
  The knowledge is there; it isn't presented as "this step is done by this member".
- The framework's own definitions add 16 points that no test shows (the human's point: the
  table must cover the framework folder, not only the tests). That row matches by name only,
  among 24,542 names, so 95% is an upper bound; the first three rows are exact matches.
- Per ticket the class row is all or nothing: 8 tickets have most of their calls in the
  class, 6 have none there (their class has 0 to 2 other tests, or the call is the
  framework's). For those the folder and the framework are the only source.

**Usage table, steps 1 and 2 (2026-11-17).** Plan agreed with the human: (1) a usage table
in the index, by syntax, no model; (2) a free check of it on the golden set; (3) the picking
alone, one model call per ticket, scored against the reference's calls, prediction first;
(4) the picks to the writer and the 15 x 2 run; (5) cold sets, held-out, blind try.

Step 1 built: `index/usage.py` (each test's `self` calls in order as written; a class's or a
folder's calls counted, with usual position, an example and, when the catalog can type it,
the defining class; every function and method outside the test files, area helper modules
included). Built on demand from the index, 15 s on the real suite (6,534 tests, 34,724
definitions). Not used by the pipeline yet. Tests: `tests/test_usage.py`.

Step 2 (`.scratch/usage_table_check.py`, the reference and the pair's hidden tests left out):

| | Reference calls (of 56) |
|---|---|
| In the class's table | 41 (73%) |
| In the class's or the folder's | 48 (86%) |
| In the first 10 / 20 / 40 rows (class first, then folder) | 39 (70%) / 43 (77%) / 45 (80%) |

- 40 rows take 5,500 to 9,900 characters (about 2,000 to 3,300 tokens): it fits a prompt.
- **Correction:** the free check before this one said 59% for the class. It parsed some test
  chunks with a parser that fails on them and counted those tests as calling nothing; the
  table's parser handles them. 73% is the right figure.
- Out of reach of the rows: g07 and g12 (one call each, in neither class nor folder) and the
  two tickets whose class has no other test (g09, g10: 2 of 2 and 2 of 5 from the folder).

Next is step 3, the first paid step; its prediction is written before it runs.

**Usage table, step 3: the prediction, written before the run (2026-11-17).** One Haiku API
call per ticket (`generate/pick.py`, `prompts/pick_v1.md`): the draft's lines and the first
40 rows of the table (the class's calls, then its folder's), the reference and hidden tests
left out; the model picks rows per line by label. The class is the reference's (placement
given), so the fair comparison is `right-template` (placement given there too: C2 0.56), not
the yardstick's 0.47. Scored by `.scratch/pick_eval.py`, 15 x 2, no test written.

| Measure | Predicted |
|---|---|
| Picks' recall of the reference's calls, resolved like C2, mean | 0.65 or more (ceiling about 0.80) |
| Tickets where the picks beat `right-template`'s C2 (mean of two runs each) | 8 of 15 or more |
| Tickets where they are worse in both runs | 3 or fewer |

Reading: at 0.65 or more, picking from a counted table works where looking things up didn't,
and step 4 (the picks to the writer, 15 x 2) follows. Under 0.56, one call doesn't pick well
from a table either, and the choice goes to the QE (ticking rows, or naming the nearest
test). In between: read which lines were missed before deciding. Cost: 30 short calls.

**Usage table, step 3 measured (2026-11-17, `.scratch/pick_eval.py`, 15 x 2, Haiku API,
30 calls, 0.04 USD): the prediction failed on all three lines.**

| Measure | Predicted | Measured |
|---|---|---|
| Picks' recall of the reference's calls, mean | 0.65 or more | **0.42** (ceiling of the rows shown 0.75; `right-template` 0.57 on the same tickets) |
| Tickets better than `right-template` | 8 or more | **4** (g02, g04, g06, g15) |
| Tickets worse in both runs | 3 or fewer | **6** (g05, g07, g08, g11, g12, g13) |

The rest tie (g03, g14, and g09, g10 at 0 for both); g01 has no `right-template` score.
- The picks hold about half of what the rows hold (0.42 of 0.75). The rows are there; one
  call doesn't pick the right ones from them, as one call didn't from the member cards.
- Where the rows don't hold the call (g07, g12: ceiling 0), the tool scores 1.00 and the
  picks 0: the template had what the table doesn't.
- By the rule written before the run (under 0.56), one model call does not pick members
  well from a counted table either. Three ways of having the model choose members (the step
  plan from cards, the planner with lookups in two versions, picking from the table) have
  now each failed against simply adapting the right template.
- What stands: the usage table itself (it holds 75 to 80% of the right calls, and it is
  free), and the finding that the knowledge is in the suite. What fails is the choice by a
  model in one or a few calls. Per the rule, the choice goes to the QE next (ticking rows of
  the table, or naming the nearest test), unless the design review shows a reason the table
  or the picking is measured wrong. No prompt change is tried on these tickets (method
  point 8). The picking code stays, unused.

**Our validators on the real suite (2026-11-17, `check-suite` with the private config;
`.scratch/suite_counts.py`, counts only).** 171 test files, 17,775 tests: 60 files clean,
1,459 errors (assertions 424 in 55 files, data keys 533 in 40, ids 337 in 27, names 82 in 21,
data shape 49 in 20, page objects 24 in 8, base class 10 in 7); style deviates in 168 files.
This is where the calibration of 2026-10-27/28 ended, not a step back: it took the errors
from 69,977 to 1,409 and the clean files from 0 to 58, and stopped there. Two thirds of the
team's own files still fail at least one check the generated tests are repaired to pass.

**The fresh design (2026-11-17, `docs/prompt/fresh-design-prompt.md`, a session that read only the
real suite).** Its stages: index (code); read the ticket into a fixed schema, every field
quoted from the ticket (small model, checked by code); a sufficiency gate by code on required
slots; route the ticket to a test family by code, unsupported families stop (v1 covers about
58% of methods); anchors, the nearest siblings by structure, with a fallback for features
with no test (code); a plan, a small model choosing from a menu of existing page-object
members and copying quoted values; render the Python and JSON by code from the siblings'
templates; static gates (every chain resolves, ids, keys, markers, every literal traced to
the ticket, a neighbour or a registry); a review packet. Compared with ours:
- The same skeleton: index, draft, gate, anchors (our templates), validators, review. Its
  plan step is our step 3, a small model picking from a menu, which measured 0.42.
- Different: sufficiency decided by code on slots, not by the model; a test-family router
  that declines what it doesn't cover; the code rendered by code from siblings, the model
  only filling slots; literals traced as a gate (our C4 is a warning).
- Its own least-sure part is the expected-response data of a new feature, with a free
  experiment: hide about 50 entries that have 3 or more siblings, rebuild each from its
  nearest sibling changing only what the test's own steps set, and count exact reproductions
  (70% or more: code-only; under 40%: ask the ticket author for a sample response).

**The measure corrected (2026-11-17): equivalent routes judged, writes counted, and the
step-level truth.** Three things read together.

1. **Property writes barely matter to the score** (`c2w_recall`, re-scored on the kept runs):
   yardstick 0.47 -> 0.46, `right-template` 0.56 -> 0.54, `right-steps` 0.85 -> 0.80,
   `cold-class` 0.38 -> 0.38, `cold-area` 0.00 -> 0.00. The step
   truth agrees: 8 of 334 rows for draft lines are writes. The review's "C2 is blind to writes"
   is true and small here.
2. **Equivalent routes do matter** (`docs/prompt/equivalence-prompt.md`, 245 judged items, 164 by
   reading a body; `.scratch/equivalence_rescore.py`):

   | | Missed: equivalent / weaker / absent / unsure | Extra: needed / harmless / wrong | C2 -> with equivalents |
   |---|---|---|---|
   | yardstick (`seed-floor`) | 10 / 10 / 14 / 3 | 43 / 3 / 5 | **0.47 -> 0.62** (6 -> 9 runs at 1.0) |
   | `right-template` | 9 / 9 / 13 / 1 | 31 / 4 / 1 | **0.56 -> 0.67** |
   | picking (step 3) | 1 / 9 / 21 / 1 | 23 / 7 / 27 | about 0.42 -> 0.43 |

   About a quarter of the tool's "misses" are another acceptable route; most of its extra calls
   are needed. The picking's misses are real (1 equivalent of 32) and it adds 27 wrong calls:
   step 3's failure stands, and is worse than it looked.
3. **What a reference test is made of, line by line** (`docs/prompt/step-truth-prompt.md`, 119 draft
   lines of the 15 tickets, rows per line): call 77, write 8, setup 45, data 59, check 41,
   inside a helper 72, **none 32**. And **144 rows the reference does that no draft line asks
   for: 103 routine for the class, 41 specific.**
   - 32 of 119 draft lines (27%) are not done by the reference at all.
   - Most of a line's work is in setup, the data entry or inside a helper, not in a call in
     the test body (126 body rows of 334).
   - The reference's unasked rows outnumber the rows for draft lines that are calls, writes
     or checks (144 against 126), and 103 of them are the class's routine.

**Reading.** A test here is the class's routine (setup, data, routine calls, most of which no
ticket line asks for) plus a few specific steps the ticket drives. That is why adapting the
right template beats every method that builds the test from the draft's lines: the template
carries the routine; per-line choice cannot, because the routine is not in the lines. The
loss that remains is in two places: the right class (placement, C1 60%) and the few specific
steps. With the measure corrected, the yardstick is 0.62 and the right template 0.67, so
placement is worth about 0.05 and the specific steps the rest of the way to 1.0.

**How the references are parked (2026-11-17, `.scratch/skip_kinds.py`, free).** Of the
suite's 7,587 tests: plain `skip` 37 (0.5%); conditional `skipif` 344 (4.5%), 234 of them
naming a ticket id (3.1%); two custom skip decorators on 4,380 tests (57.7%: platform and
environment gating, routine). **10 of the 15 references carry a `skipif` that names their own
ticket**; the other 5 carry only the routine gating. No other test is skipped for a golden
ticket. So the review's "parked" references are tests written for the ticket and gated on it,
which is how 3% of the suite (its bug tests, as far as this shows) is written: atypical of the
suite as a whole, but possibly the normal shape of a test for a bug ticket here. If so, a
generated test for a bug should carry that decorator too; the tool doesn't know it. A
question for the human, not a change.

**Back to the goal: the no-template case, measured line by line (2026-11-17, free).** The
human's reminder the same evening: the goal is an acceptable test from a ticket with no
template, for a new feature; not a better template adapter or placer. So the checks below
read the `cold-area` set (every test file of the reference's folder removed).

| Share of the reference's rows the output does (loose) | Warm | Cold class | **Cold area** |
|---|---|---|---|
| Routine for the class, no line asks | 81% | 73% | **44%** (setup 54%, data 13%) |
| Asked by a draft line | 65% | 46% | **18%** |
| ...calls / checks / data | 58% / 34% / 75% | 39% / 21% / 46% | **6% / 12% / 22%** |

The routine collapses too: with no neighbour the tool adapts another area's test and brings
that area's scaffold. **The scaffold is reachable from the framework** (`.scratch/routine_sources.py`,
`.scratch/scaffold_match.py`, `.scratch/base_kinds.py`):
- the reference class's bases are defined outside the removed folder for 18 of 19, its class
  decorators for 53 of 53, and 35 of its 37 data sections occur in entries elsewhere;
- yet the outputs carry the reference's base class 2 of 30 times (warm: 25 of 30) and 74% of
  its class decorators (warm: 94%);
- of the 19 bases, 10 are shared bases (20 to 76 other test classes use them) and **9 are an
  area base that no remaining test uses, all 9 named by a word of the draft's component or
  the folder**: the framework has the area's base, and only its name points to it.
- the test body's calls: 18 on classes outside the folder, 18 on classes inside it (the
  area's own helpers, gone with it: the "helpers first" case, proposals), 20 the catalog
  can't type.

**Next for the goal (not built; prediction to be written first):** the scaffold of a test
with no template made by code from the framework, not copied from another area's test: the
area base found by the draft's component among bases no test uses yet (else the suite's
shared base for the test kind), the suite's common decorator stack, the base's own setup.
Then the specific steps against the framework's pages (the usage table's definitions), with
the missing area helpers as proposals, and the data sections from entries elsewhere with
values flagged. The template path stays for tickets that have neighbours; the measure is
`cold-area`, line by line, and the agent's no-template run.

**Rethink (the human, 2026-11-17, end of day): minimize the human's part, don't remove it.**
The original design kept a person in the loop at the draft and asked the tool to make that
touch small; the work since has tried to make the tool decide everything alone (placement,
members, base class), and each attempt hit something the ticket and the code can't say. The
direction now: **the draft is where the tool proposes everything it can't know for sure (the
area and base class, missing information, the specific steps and checks, the data values) and
the person confirms or corrects only those; the tool does the rest.** Improving the draft is
the work. Built the same day: `draft.area` (folder and base class, proposed and confirmed)
and `generate.area_scaffold`, which builds a new area's test on the confirmed base; measured
with `eval.oracle_area` standing in for the person.

**The draft has no yardstick.** No draft written by a person exists to compare with. What can
stand in, cheapest first:
1. The step truth already says how a draft lines up with the reference test: of 119 draft
   lines, 32 (27%) are not done by the reference; the reference does 41 specific things no
   line names (and 103 routine ones, which a draft need not name).
2. A measure of the human's touch: how many draft fields a person has to change before the
   test is right. The person's own corrections are then the ground truth.
3. Drafts reverse-written from the reference tests by the suite-reading session: what a
   draft should have said for that test to follow. Model-made, so a proxy only.

**The tool's drafts against the step truth, by kind of line (2026-11-17, free,
`.scratch/draft_lines_vs_truth.py`).** Of 119 draft lines, the reference does nothing for
only 11 (5 of 37 preconditions, 6 of 67 steps, 0 of 15 expected outcomes): **what the drafts
say is mostly right.** Correction to the earlier "32 none": that counted rows, and a line
with other rows too is done. What they leave out is the specific part: the reference does
40 things for this test that no draft line names (data 16, calls 12, setup 11, a write and a
check), besides 103 routine rows. Those 40 are the likely "decision" lines a person adds, the
part of the draft to propose as questions or best guesses.

**Prediction for `cold-area` with the area confirmed (written before the run, 2026-11-17):**
`eval.oracle_area` + `generate.area_scaffold`, 15 x 2, Haiku API, against `cold-area`. The
area is given for 14 of 15 (one reference's base is gone with its folder).

| Measure | `cold-area` | Predicted |
|---|---|---|
| Reference's base class carried | 2 of 30 | 24 of 30 or more |
| C1 (a new file in the reference's folder) | 0 of 30 | 24 of 30 or more |
| Routine rows kept (line by line, loose) | 44% | 60% or more |
| Asked calls kept | 6% | 15% or more |
| C2 mean recall | 0.00 | above 0.10 |

Reading: if the base and folder land but the routine and calls don't move, the scaffold isn't
where the no-template loss is, and the specific steps need the person's input too. If they
move, a confirmed area is a small, high-value human touch for a new feature.

**Result (2026-11-17, `area-confirmed`, free scoring).** 22 of 30 runs made a test. **The 8
failures (a01, a05, a06, a07, both runs) were a tool bug**: those bases sit under a folder
whose name has a hyphen, so the rewrite's `from <module path> import` didn't parse and the
re-format raised. Fixed (the import is now copied from how the suite's own files import the
base; a rewrite that doesn't format is dropped, never the run); `.scratch/area_rebase_check.py`
shows all 15 now format. Those four tickets are not re-run yet. Over the 22 runs, against
`cold-area` (loose line-by-line; the per-ticket comparison covers the 11 tickets both have):

| Measure | `cold-area` | area confirmed | Predicted | |
|---|---|---|---|---|
| New file in the reference's folder | 0 of 30 | **20 of 22** | 24 of 30 | met in rate |
| Reference's base: same set / shares one | 2 / 8 of 30 | 4 / 12 of 22 | 24 of 30 | **not met** |
| Setup rows kept (asked) | 34 of 90 | 60 of 60 | | |
| Routine rows kept | 44% | **73%** | 60% | met |
| Asked calls kept | 6% | 12.5% | 15% | not met |
| Asked checks / data kept | 12% / 22% | 16% / 20% | | flat |
| Reachable reference calls made (`agent_pages.py`) | 1 of 26 | 3 of 20 | | |
| C2 mean | 0.00 | 0.00 | above 0.10 | not measurable: C2 is 0 by construction for a new class |

Per ticket (asked rows, loose), 9 of 11 up, 1 flat, 1 slightly down (0.38 to 0.33); most of
the gain is the setup rows, which the scaffold makes.

**Reading.** The confirmed area does what a place can do: the folder, the scaffold and the
class's routine land (routine 44% to 73%). The specific part of the test does not move: the
calls and checks the draft asks for stay low (12% / 16%), data is flat, and of the reference
calls that exist in the copy the tool makes 3 of 20. That is the prediction's first branch:
**the scaffold is not where the no-template loss is; the specific steps need the person's
input too** (or a draft that proposes them). The base count is lower than the rewrite should
give (12 of 22 share a base): the comparison is by written name, and references carry mixins
or aliased names; not chased, since the place itself lands. Kept as is, both switches off by
default; next is the draft proposing the specific steps (the 40 "decision" items).

**The four lost tickets re-run (2026-11-18, `area-confirmed-fix`, 8 runs, 3 timed out and
were resumed): all 30 runs now made.** Over the 30 (loose): folder 28 of 30; setup rows 90 of
90; routine 78% (`cold-area` 44%); asked 32% (18%); asked calls 17 of 154, 11% (6%); checks
15% (12%); data 25% (22%); reachable reference calls made 3 of 26 (1 of 26). The reading above
stands: the place and the routine land, the specific steps don't.

**The base class: the rewrite applied in only 12 of 30 (`.scratch/rebase_why.py`, counts
only).** Every reference writes the given base, so the base measure was not the cause. The
other 18:
- 8 (a01, a05, a06, a07): no import line in the copy. The only files importing the base were
  in the removed folder, and its module path isn't importable (a hyphen). This is the real
  new-area case too: nobody imports the base yet.
- 8 (a04, a11, a12, a13): the writer made two test classes; the rewrite only handles one.
- 2 (a09): the base is defined inside the removed folder; not in the copy at all.
Two general fixes, not fitted to tickets: learn the import roots from how the suite imports
any module (the folder prefix its imports strip), and rewrite every test class that lacks
the base. Free to check with `rebase_why.py` ("would apply now"); no paid run needed to see
whether it applies. The step-truth numbers would barely move: setup is already 90 of 90.

**The base rewrite fixed (2026-11-18, free check `.scratch/rebase_why.py`): 28 of 30 runs
would now carry the given base** (12 did). Every test class gets the base (8 runs had two). A
base nothing imports yet gets its import by general rules, in order: the suite's own import
of it; pytest's folder rule (a test's first non-package folder is on the import path); a
relative import inside the test's package (the four hyphen tickets: the base sits in the
test's own package, below a folder that isn't a Python name); the suite's import roots. The
2 left (a09) have the base inside the removed folder. Not re-run: setup rows were already 90
of 90.

**Ticket ids in the suite (2026-11-18, `.scratch/ticket_ids.py`, list in
`t2t-private/output/ticket-ids.csv`):** 611 distinct ids; 227 in a test's docstring or
comment (the likeliest "written for this ticket"), 78 only in a skip or skipif (parked), 264
in no test (module text or data values; some are not tickets at all).
`.scratch/golden_candidates.py` checks the test side by code (cited by 1 to 3 tests, all
present and not switched off, on the suite's base classes, 3 or more statements using self,
not in the golden set): 42 good and 2 maybe of 93 ids cited in a test, in 5 areas, 24 reading
a data entry; list in `t2t-private/output/golden-candidates.csv`. The human checks only the
tickets (`docs/golden-ticket-criteria.md`).

**Two free checks on the other session's no-neighbour ideas (2026-11-18).**
- **The contract card** (`.scratch/card_coverage.py`, the no-template copies, the area's base
  given): of 98 routine rows, the base's own members hold 42% and a card built by code (the
  base's lineage, plus the family's majority decorators, common calls, ending calls and data
  paths) 54%: setup 52 of 75, data 0 of 15, calls 0 of 5. Of 44 setup rows a draft line asks
  for, base 86%, card 93%. In 4 of 14 pairs the base has no other test class at all, so the
  family has nothing to give, and data never comes from it. The card adds about 12 points over
  the confirmed base, all of it decorators; not built as its own step (a cheap add to the area
  note later, if anything).
- **The stricter draft's four slots** (`.scratch/decision_slots.py`): of the 41 specific rows
  no draft line names, 6 are backend (an expectation section or a validation check) and none
  register as a UI path (calls through a local don't start at the page root, so that is a
  floor); the rest are helper calls 13, setup 11, starting state 7, custom data keys 4. So a
  draft that asks only for the UI path, backend path, sample response and flow order covers a
  minority; it should also propose the starting state and the setup variant, and the helper
  calls are the planner's job.

**The current golden pairs checked by code (2026-11-18, `.scratch/golden_validity.py`):** 10
of 15 references are parked by their own ticket (g01, g04-g11, g13): a feature test the
ticket broke, not one written for it; those pairs are not valid as "the test for this ticket"
(their areas still are). The other 5 (g02, g03, g12, g14, g15) are not parked, but no test
names its ticket, so code can't confirm them: the human checks each in the tracker (a fix or
link that added that test). **The human's answer (2026-11-18):** four of the five are
items of a feature's test plan, copied word for word, whose tests were written for them: valid,
marked `test-plan` (the input is a QE's test case, closer to a draft than a ticket; scored
apart, and the only person-written drafts we have, so also the style examples for reverse-
written tickets and drafts). The fifth has a real ticket (a title that makes the behaviour
clear) and a test not parked: valid as `real`. So 5 usable pairs today; the other 10 keep
only their areas. The 44 candidates sit in 5 folders: 16 in the folder of g02, g03,
g14 and g15; 7 in g08's; 8 in g09's and g10's; 13 outside every golden folder; none in the
folders of the other seven pairs.

**The pair check (2026-11-18, `docs/prompt/pair-check-prompt.md`, the human's Haiku session) on the
10 pasted candidates:** 8 keep, 1 drop, 1 not judged. Free follow-ups
(`.scratch/pairs_fix.py`, `.scratch/p04_why.py`): the unjudged pair's test exists (located for
the session); both near-twin entries the session doubted exist as written; the dropped pair's
test was written for its ticket, but its whole class is parked by another ticket (always-true
skipif): kept, since the sets compare code and nothing is run. `golden_candidates.py` checks
only a test's own skips, not its class's: a gap to fix. So 10 usable new pairs, plus the 5 from
the old set (4 test-plan, 1 real): 15 real, suggested 9 training and 6 validation, with
reverse-written tickets only to top up training.

**Real tickets used up (2026-11-18).** A wider candidate pass (`golden_candidates.py --wide`:
tickets named at a class, base-class check only a "maybe") gave 21 more; the human read them
and none was usable. One was dropped in the first round (p01). So the sets have 14 real pairs
(4 test-plan in the human's area, 10 real tickets) in 5 areas, and no more test-plan items
from the same feature (it would skew the sets toward it). Plan: validation 5 real; training 9
real plus 10 reverse-written tickets (`.scratch/make_areas.py`: about 3 pairs per area,
interpolation 7 in 4 areas, extrapolation 3 in one area with no real pair;
`.scratch/reverse_targets.py` picked 10 typical tests, none an old golden test). The pair
check checks reverse tickets too, with the leak check for them.

**The new sets are built (2026-11-18): `t2t-private/sets/train.json` (22) and `val.json`
(6).** Real: 17 pairs (4 test-plan items and 13 real tickets: the old set's usable five, 9
from the candidates, 3 cases of one of the human's tickets); reverse-written: 11 (in the
style of 3 of the human's real tickets, own sections copied; the free leak scan
`.scratch/reverse_leaks.py` found no test identifier or data key in any; the pair check kept
all 11, no leak). Assigned by `.scratch/assign_sets.py` (seeded): validation 6, all real (2
test-plan, 4 real tickets, 3 areas, at most half of an area's real tickets, a ticket's cases
together); training 22 (2 test-plan, 9 real, 8 reverse-interpolation, 3
reverse-extrapolation) in 6 areas, about 3 a area, 7 in the human's. Two flags of
`build_sets.py`, accepted: one test parked by another ticket (like p04), and two different
tickets whose answer is the same test (both kept). 11 near-twins listed, all found.

**Reference drafts for the training set (2026-11-18, `docs/prompt/reverse-draft-prompt.md`,
`t2t-private/output/reverse-drafts-train.json`; read by code, counts only).** Lines of
preconditions, steps, expected and other, by source; "not covered" lines (the ticket asks, the
test doesn't) counted apart:

| Pairs | Lines | ticket | decision | routine | Not covered |
|---|---|---|---|---|---|
| Real tickets (9) | 112 | 32% | **51%** | 17% | 20 |
| Test-plan items (2) | 35 | 46% | 37% | 17% | 4 |
| Reverse-written (11) | 128 | 58% | 28% | 14% | 3 |

Reading: for a real ticket, half of what its test does is a person's decision; the draft must
propose these. Real tickets ask for more than their test does (20 lines), so a draft line
beyond the test is not wrong. Reverse tickets carry more than real ones (deployment came out
"from the ticket" in 9 of 11 reverse pairs, a decision in 8 of 9 real ones): reverse pairs are
read apart, never pooled. The human's test-plan items are about 18 words against about 17
reference lines: a person's test case is terse and the decisions are made while automating, so
the reference drafts describe the test, not what a person writes; the draft should propose the
decisions for the person to confirm. Next: the draft score (`.scratch/draft_vs_reverse.py`).

**The warm baseline stopped, the scoring fixed (2026-11-18).** The warm run on the training set
was stopped after 9 of 44 runs (the human: it re-measures the neighbour case and blocked the
fixes; it is re-run fresh later, not resumed). Scoring changes (`eval/reference.py`, review
S2-S4): a reference call counts when the output makes it as resolved or as written (a new class
scored near 0 before); new `checks_recall` (the `self` chains the reference's assertions read,
which C2 leaves out), `c2_precision` and `c3_precision`; the report prints the means of all.
**Numbers from before this are not comparable** on C2 for new classes. Then the no-template
baseline started (`train-cold-area`, area confirmed, 22 x 2, Haiku API).

**The code-built list and the picker: parked, not dropped (the human, 2026-11-18).** The
picking measured 0.42 against a list holding 0.75-0.80, but it chose for draft lines that don't
name the specific steps, in one call, warm, scored with the old C2 (blind to checks and
writes). It stays a part of the design: the code-built list as the planner's input in place of
raw file search, the confirmed draft saying what each step is, the chooser picking per
confirmed step, code checking every pick, unfilled slots as `<<NEEDS: ...>>` sentinels the
validator rejects (from the design session's review). Measured together, with the fixed score.
The free check running now (`.scratch/candidate_recall.py`) asks whether code can build such a
list with no test to copy.

**The cold candidate-list check is void; it found two measurement gaps (2026-11-18).**
`.scratch/candidate_recall.py` read the references with the scorer's `_function`, which fails on
3 of the 22 training references (t12, t15, t17: the index's `usage._function` reads them), so
**those pairs score C2, writes and checks as a free 1.0**; and it built candidates from page
chains and the base only. Not to be read. What it showed by the way: the 22 references make
226 calls; C2 sees those through `self` (91) and through locals bound to a `self` chain (52);
**64 (about 30%) go through module-level names (imported helper functions and classes) and
are invisible to C2, the usage table and the catalog's chains**; 11 are builtins, 7 on locals
from a constructor or call. And for most real pairs the reference's members went with the
folder: the area's own helpers, inside its test files, which a new feature doesn't have yet
(the missing-piece proposals' case). To do after the cold run (src changes): the scorer reads
with the robust parser and the cold run is rescored; module-level calls counted, resolved to
what they name, plumbing left out; then the candidate check again.

**The no-template baseline measured and rescored (2026-11-18, `train-cold-area`, 22 x 2, area
confirmed, Haiku via the CLI; 39 of 44 generated, 5 lost to the 300 s time-out, made again by
the queued resume).** Scored with the fixed scorer (the index's parser; calls, writes and
checks through module-level names counted, plumbing left out; means leave out shares over
nothing, the Runs column says how many count):

| Measure | First scoring | Fixed scorer | Runs that count |
|---|---|---|---|
| C2 calls recall | 0.20 | **0.14** | 39 |
| calls and writes recall | 0.19 | 0.14 | 39 |
| checks recall | 0.95 | 0.50 | **4** (the other references check nothing through a chain or helper) |
| calls precision | 0.21 | 0.15 | 38 |
| C3 data blocks recall | 0.64 | **0.41** | **24** (15 runs' references have no data: their 1.0 was free) |
| C3 precision | 0.62 | 0.40 | 25 |
| C2 pass; C1; C7 | 11%; 89%; 73% | **0%**; 89%; 73% | |

Reading: the first numbers were lifted by shares over nothing (t12, t15, t17's free C2 1.0;
data-less references' free C3). With the area given, placement is right (C1 89%) and the calls
almost never: C2 is 0 on every real pair but two runs (0.29, 0.33). Counting module-level
calls moved no pair up: the tool doesn't make the reference's helper calls either. The checks
recall can't be read yet (4 runs). By kind (ta01-02 test-plan, ta03-11 real, ta12-22 reverse):
reverse pairs score higher (ta12 0.75, ta17 0.60, ta18 0.17/0.67, ta19 0.71), real ones near 0.
This is the yardstick for the two re-runs below.

**Run A judged (2026-11-19, `cold-seedfloor-off` against `train-cold-area`, pair by pair,
`.scratch/compare_runs.py`): the prediction failed; the seed floor stays on.** C3 precision
better in both runs on 3 pairs (1 real, 2 reverse), worse in both on 2 (1 real, 1 reverse),
the rest same or mixed; means 0.34 -> 0.30 real, 0.35 -> 0.40 reverse. C3 recall: no pair
worse, one better. C2: no pair better or worse in both runs. The predicted +0.10 precision is
not there, and the keep rule fails (a pair worse in both runs). Reading: on the no-template
path the floor's copied sections are not where the over-seeding comes from; the model's own
copy choice is. No change.

**Plan step 1, the prompts: design and prediction (2026-11-19, written before any code).**
From `docs/archive/prompt-review-2026-11-19.md` and `docs/archive/plan-2026-11-19.md` 9.3. Three switches, all
off by default:
- `generate.prompt_version: generate_v7`. The closest test is a style example, not a
  skeleton (no "exactly", "unchanged"); the markers given are used as given; a confirmed area
  is authoritative and arrives as facts in its own section (`{{area}}`, filled by code from
  the area base: name, import line, folder, methods), not as instruction text under "Team
  conventions"; data and backend checks follow the draft, the closest test's entry only as a
  starting point (no foreign seed unless the draft needs that state); **no substitution**: a
  step or check with no member is written as `raise NotImplementedError("NEEDS: ...")` at its
  place and listed in `missing`; the rules tuned on one pagination ticket written generally;
  the suite's save flow as "the conventions and examples show", not stand-in facts.
- `repair.prompt_version: repair_v3`. Never substitute (a listed member only when it does
  exactly that step, else the placeholder); never remove or weaken a check; never change an
  expected value; `missing` kept in the reply; the members of each class an error names, with
  their kinds, listed (`{{members}}`, by code) so the feedback is precise.
- `repair.keep_checks` (code). A round whose test has fewer checks of any kind than before
  (assertion calls by method, bare asserts, expectation-helper and check-helper calls) or
  changes an expected value in an entry's expectation section is refused: the earlier
  version is kept and repair stops. One repair round is `repair.max_attempts: 1` (config).
A validator warning (`gaps`) lists each NEEDS placeholder, so the reviewer sees them.

Prediction (cold set, 22 x 2, against `train-cold-area` rescored; run R1 = the two prompts,
R2 = R1 + `keep_checks` + one round):
- C1 unchanged (the area path decides placement).
- C2 calls recall within 0.05 of the baseline (0.15): substitutions sometimes hit the
  reference's call by luck, placeholders don't; calls precision up by 0.05 or more.
- Runs with at least one NEEDS placeholder or `missing` row: more than the baseline's runs
  with a `missing` row, on real pairs (their members went with the folder).
- C7 within 10 points (a placeholder is valid code; R2's single round may cost a few).
- R2: no repair round removes a check or changes an expected value (by construction); time
  a ticket down.
Read: C2 down by more than 0.05 means the substitutions were carrying real calls; C7 down by
more than 10 means the placeholder or the rules confuse the model.

**Built (2026-11-19), all off by default, tested on the stand-in (fake model):**
`prompts/generate_v7.md`, `prompts/repair_v3.md`; `newarea.area_facts` fills `{{area}}`, and the
pipeline adds the old area text only for prompts without it (`generator.area_in_prompt`);
`repair.members_text` fills `{{members}}`; `repair.keep_checks` with `check_profile` /
`lost_checks`; the `gaps` warning (`validator.check_gap_placeholders`). Left for later in this
step: the data-less template note and the plan text still come from code (the planner is off),
and the marker fallback to the template's component (P7) is code, not prompt. Not yet run with
a real model. The runs, each about 1-1.5 USD and about 5 h (R2 less, one round):

```bash
podman exec -e T2T_CONFIG=/root/work/t2t-private/company.yaml -e T2T_EVAL__ORACLE_AREA=true -e T2T_GENERATE__AREA_SCAFFOLD=true -e T2T_GENERATE__PROMPT_VERSION=generate_v7 -e T2T_REPAIR__PROMPT_VERSION=repair_v3 t2t uv run ticket2test golden /root/work/t2t-private/sets/train-cold-area.json --repeat 2 --label cold-prompts-v7
```

```bash
podman exec -e T2T_CONFIG=/root/work/t2t-private/company.yaml -e T2T_EVAL__ORACLE_AREA=true -e T2T_GENERATE__AREA_SCAFFOLD=true -e T2T_GENERATE__PROMPT_VERSION=generate_v7 -e T2T_REPAIR__PROMPT_VERSION=repair_v3 -e T2T_REPAIR__KEEP_CHECKS=true -e T2T_REPAIR__MAX_ATTEMPTS=1 t2t uv run ticket2test golden /root/work/t2t-private/sets/train-cold-area.json --repeat 2 --label cold-prompts-v7-guard
```

Check first that the report's config shows `generate_v7` (the private config must not pin the
prompt versions over the environment).

**R1 measured (2026-11-19, `cold-prompts-v7`, 22 x 2, 44 of 44 after one resume; median
284 s a run).** Against `train-cold-area`, pair by pair (`.scratch/compare_runs.py`) and the
gap count (`.scratch/gap_counts.py`):

| Measure | Baseline | R1 | Predicted | Met |
|---|---|---|---|---|
| C1 | 100% | 100% | unchanged | yes |
| C2 calls recall | 0.15 | 0.11 (real 0.05 -> 0.04, reverse 0.25 -> 0.18; worse in both runs on 1 reverse pair) | within 0.05 | yes |
| Calls precision | 0.14 | 0.12 | up 0.05 or more | **no** |
| C7 | 82% | 89% (real 0.78 -> 0.94) | within 10 points | yes |
| Runs with a `missing` row | 43 of 44 | 42 of 44 | more than the baseline | **no** (framed wrong: the baseline already lists gaps) |
| Runs with a NEEDS placeholder in the code | 0 | **40 of 44** (137 placeholders, about 3 a run; about 1 per `missing` row) | | |
| C3 precision | 0.38 | 0.30 (worse in both runs on 3 pairs; more runs carry data: 32 against 28) | not predicted | |
| Checks recall | 0.50 (4 runs) | 0.00 (4 runs, 2 pairs) | | |

Reading: **the gaps were already there; the old prompts hid them.** The baseline's writer
listed missing members in 43 of 44 runs and then wrote a substitute or left the step out;
with v7 the same gaps stand in the code as placeholders, at the step they belong to. The
overlap scores can't reward that: a placeholder never matches the reference, and the two
pairs whose checks C2-style scoring can read lost them to placeholders. By the keep rule as
measured (one pair worse on C2, three on C3 precision) it is not kept. What it really asks
is whether a test with about three visible gaps is better for the reviewer than one with
hidden substitutes: a person's verdict on a few pairs side by side settles it (plan E7).
Open: C3 precision fell (v7 seeds more blocks); what the extra blocks are is not checked.

**The style verdict on R1 (2026-11-19, `docs/prompt/style-verdict-prompt.md`, a session that reads the
suite; 5 tickets, run 1, X/Y shuffled, partly unblinded by the placeholders).** Unblinded
with the key (`verdict-v7-key.json`):

| | Baseline | v7 |
|---|---|---|
| Verdicts | reject 4, edit 1 | reject 3, edit 2 |
| Minutes to mergeable (sum of 5) | 155 | 165 |
| Fits the style better | 2 tickets | 2 tickets (1 same) |
| Reason codes | wrong or missing check 4, other 1 | wrong member 4, missing member 1 |
| Hidden substitutes (an existing member doing something else) | **6** | **2** |
| NEEDS placeholders; of them the suite does have the member | 0 | 15; **7** |
| Class scaffold (S3) wrong | 4 of 5 | 4 of 5 |
| Data entry (S7) wrong | 4 of 5 | 3 of 5 |

Reading:
- **v7 is not worse for a reviewer, and hides less**: substitutes 6 -> 2, two edits instead of
  one, the same time to mergeable, the style a tie. The overlap scores' "worse" was the
  placeholders, not worse tests.
- **Half of v7's gaps are false**: the suite has a member for 7 of 15. The writer doesn't
  find members that exist: the grounding steps (definition index, per-step picker) are where
  the gaps get smaller.
- **The biggest style fault is in both versions: the class scaffold** (8 of 10 wrong: the
  base class and the platform decorators missing, markers repeated on each test method
  instead of at class or module level), then **data entries shaped like another area's** (7
  of 10). The method-level markers come from our own prompt rule ("every test method carries
  the markers"; v6 and v7), not from the suite; the validator accepts markers at any level.
  These are what the code-written skeleton from the area's rules (plan 9.4 step 6) fixes.
- Small: 5 tickets, one reviewing model, one run each. A direction, not a measurement.

**How the suite scaffolds a test class (2026-11-19, `.scratch/scaffold_conventions.py`, counts
only, 428 test classes in 24 folders).**
- Class decorators other than markers: essentially **one**, on 397 of 428 classes; no class
  decorator's arguments name the class's own module or data file. The 64 distinct decorator
  stacks are mostly marker combinations.
- **Markers sit mostly at module level** (`pytestmark`) or class level, rarely on methods: of
  the frequent markers, one is at module level in 371 classes (135 of them also on methods),
  another at class level in 275, another at module 207 / class 183, another module 166 /
  class 81. The stand-in (and our prompts, v6 and v7: "every test method carries the
  markers") put priority and suite on each method: wrong for this suite.
- Bases: one base in 401 classes; within a folder the base list differs in 13 of 16 folders.
- Setup: 139 `setup`, 39 `setUp`, 20 `setup_method`, 14 `setup_class` (teardowns alike); only
  61 of 169 setups in a folder equal the folder's most common one: per-class options vary.
- Today's shell is rebuilt in code from the borrowed test's class (`with_template_shell`,
  always on), then the area base swapped in: on the no-template path, another area's
  markers, decorators and setup. That is the scaffold fault the style verdict found.

**Plan step 3, the skeleton: design and prediction (2026-11-19, before any code).**
`generate.skeleton` (off by default). Code writes the class shell from the suite's own
conventions instead of the borrowed test's:
- base: the confirmed area base (else the borrowed test's, as today);
- class decorators: those (other than markers) on most test classes of the scope, with their
  most common argument text and import line;
- markers: each where the scope puts it most (module `pytestmark`, class, or method), values
  from `marker_values`; markers the model put elsewhere are moved there;
- setup/teardown: the most common among classes on the same base, else the borrowed test's,
  with a review item;
- scope: the target folder's test classes when it has any, else the whole suite;
- the model's test methods (and helpers it wrote) are spliced into this shell; imports merged.
A new score, `scaffold` (by code, in `eval/reference.py`): of four items, the share the output
matches the reference class: the same bases, the same non-marker class decorators, each
required marker at the same level, the same setup/teardown names. Computed on the kept runs
first (free), so the baseline and R1 have it before the run.

Prediction (R3 = R1's prompts + `skeleton`, cold set, 22 x 2, against R1): `scaffold` up by
0.25 or more (mean); C2, C3 and C7 within noise of R1 (the body is the same model's); the
style verdict's S3 (scaffold) `wrong` on at most 2 of 5 outputs, from 4 of 5.

**The skeleton built; its shell scored with no model (2026-11-19).** `generate.skeleton` and the
`scaffold` score are in (commits 261bd23, 18c3120). Rescored for free: `scaffold` is 0.49 on
the baseline, 0.44 on R1. The shell is written by code alone, so its score can be had
without a run (`.scratch/shell_dryrun.py`, the shell built from each ticket's suite copy
against the reference class): **0.56** (real 0.53, reverse 0.61, test-plan 0.40), only +0.07
on the baseline where +0.25 was predicted. By item: decorators 0.95, bases 0.75, markers
0.41, setup 0.14. The cause: in the cold set the ticket's whole folder is hidden, so every
shell came from the suite-wide conventions, and markers and setup are set per area. R3 is
not run on this; it would fail the prediction.
A general change from this diagnostic (not from single tickets): with no tests in the
folder, the conventions come from the nearest parent folder holding at least 3 test classes
(the neighbouring areas), then the suite (`skeleton.nearest_scope`). Measured by the same
free dry run; the validation set confirms it later.
**Result: no change** (identical scores: in this suite the nearest parent with 3+ test
classes is the suite's root), so it was reverted.

**E2 and E3 (2026-11-19, free, `.scratch/reachable2.py`, `.scratch/check_kinds.py`, cold set).**

E3, what the 22 references check (by test): checks go through the suite's **check helpers**
(the configured `validation.check_helpers` patterns: 17 calls), far more than assertions on a
page chain (4 tests) or on plain values (3 calls); no reference calls an expectation helper
directly; 6 of 22 tests show no check of any of these kinds (their checks sit inside helpers
or page methods the patterns don't name). **So `checks_recall` (chains read inside
assertions) is blind to most real checks**, which is why only 4 runs counted. Fix: count a
check-helper call (by its resolved name) as a check too, and report the tests with none.

E2, each reference call the tool missed, by what the run's suite copy held:

| Run, kind | Reference calls | Found | Missed, another test makes it | Missed, defined but unused | Missed, gone with the hidden area | Unresolved |
|---|---|---|---|---|---|---|
| baseline, real (18 runs) | 88 | 4 | 28 | 20 | 24 | 12 |
| baseline, reverse (22) | 144 | 28 | 9 | 4 | 18 | 85 |
| R1, real | 88 | 3 | 29 | 20 | 24 | 12 |
| R1, reverse | 144 | 20 | 15 | 4 | 18 | 87 |

Reading:
- **On real tickets, most missed calls exist in the copy**: 48 of 88 (55%) are there, 28 of
  them with another test showing how to use them. The tool finds 4. Grounding has the room:
  this is what the suite model and the picker are for.
- **27% are gone with the area** (24 of 88): only missing-piece proposals can cover them.
- **Reverse references resolve badly** (85 of 144 unresolved): the scorer's resolution
  can't name what most of their calls reach. The suite model's resolution coverage is its
  first measure for a reason; the C2 numbers on reverse pairs carry this uncertainty.

**The checks score fixed (2026-11-19, from E3):** a call to a check helper
(`validation.check_helpers`) or to an expectation helper now counts as a check. On the
stand-in, tests with nothing countable fell from 28 of 90 to 2; every test still scores 1.0
against itself.

**The given-members run: prediction (2026-11-19, written before the run).** R1's settings
(generate_v7, repair_v3, area given) plus `eval.oracle_steps`: the writer is given the
reference's calls (members only, no order or arguments; module-level ones as plain names).
Label `cold-v7-given-members`, 22 x 2, about 1-1.5 USD. Against R1 (rescored with the fixed
checks score), pair by pair:
- C2 calls recall on real pairs from 0.04 to **0.40 or more**: about 55% of their calls exist
  in the copy (E2), and the members given by name show which. Reverse from 0.18 to 0.45 or more.
- Members that went with the hidden area (27% on real pairs) come back as NEEDS placeholders,
  not calls: placeholders per run stay at about 3 or fall a little, not to 0.
- C7 within 10 points of R1.
Reading: C2 on real pairs at 0.40 or more says grounding is the lever (the suite model and
the picker are worth building first). Below 0.25 says the writer or the validators lose
the given members (e.g. to placeholders for members they can't resolve): look there before
building the suite model.

**The given-members run: measured (2026-11-20, `cold-v7-given-members`, 22 x 2, 44 of 44
after one resume of 9 timeouts).** Against R1 rescored with the fixed checks score, pair by
pair (`.scratch/compare_runs.py`, `.scratch/gap_counts.py`):

| Kind | C2 recall R1 -> given | Pairs better / worse | Checks recall | C2 precision | C7 | Placeholders per run |
|---|---|---|---|---|---|---|
| real (9) | 0.04 -> **0.63** | 6 / 0 | 0.08 -> 0.42 | 0.04 -> 0.45 | 0.94 -> 0.83 (no pair worse in both) | 3.0 -> 2.9 |
| reverse (11) | 0.18 -> **0.60** | 6 / 0 | 0.00 -> 0.32 | 0.22 -> 0.59 | 0.82 -> 0.82 | 3.5 -> 2.1 |
| test-plan (2) | 0.00 -> 0.58 | 2 / 0 | 0.00 -> 0.25 | 0.00 -> 0.47 | 1.00 -> 1.00 | 1.3 -> 2.8 |

All runs: C1 100%, C7 84% (R1 89%), C3 recall 0.40 (0.42), C3 precision 0.37 (0.30),
scaffold 0.44 (0.44). C3 recall and precision move only as noise (mixed pairs; precision
worse in both runs on ta10, ta11).

Against the prediction: C2 real 0.63 (predicted 0.40 or more) and reverse 0.60 (0.45 or
more) **hold**; C7 within 10 points holds overall (5 points; real pairs fell 11, no pair worse
in both runs); placeholders stay at about 3 on real pairs, as predicted.

Reading:
- **Grounding is the lever.** Given the members by name, the writer uses most of them and
  little else (precision 0.04 -> 0.45 on real pairs). So the suite model and the picker
  (plan steps 4-5) come next, as planned.
- **Even given, about 4 in 10 calls are missed and checks recall is 0.42.** That is the
  ceiling a perfect picker reaches with today's writer; the rest is order, arguments and
  checks, which the draft's slots (step 6) carry.
- **Placeholders don't fall on real pairs although the members are given** (52 vs 54):
  checked below.

**The placeholders and the missed given members (2026-11-20, free, `.scratch/gap_vs_given.py`,
`.scratch/reachable2.py` on the given-members report).**

| Real pairs (18 runs) | Given-members | R1 |
|---|---|---|
| `missing` rows | 55 | 59 |
| naming a given member the output doesn't call | 10 | 0 |
| naming nothing given (by name, or half its words) | 45 | 53 |
| given members missed | 43 of 88 | 85 of 88 |
| missed, by what the copy held: with an example / defined only / gone / unresolved | 6 / 13 / 18 / 6 | 29 / 20 / 24 / 12 |
| reachable recall (found over found + example + defined) | **0.70** | 0.06 |

Reverse: 13 of 47 rows name a given member, 32 nothing given; missed 49 (4 / 3 / 17 / 25);
reachable recall 0.93. Test-plan: 5 of 11 rows name a given member; all 6 missed are gone.

Reading:
- **About 8 in 10 placeholders ask for something the reference doesn't call** (45 of 55 on real
  pairs). They are not the members gone with the area: the writer asks for steps the
  reference does another way or not at all. This fits the style verdict (7 of 15
  placeholders false gaps). Placeholders are a writer behaviour to look at, not a measure of
  what the suite lacks.
- **Given a reachable member, the writer uses it**: reachable recall 0.70 on real pairs and
  0.93 on reverse. On real pairs every reachable given member was used except on ta05 (one
  large reference, 17 calls, 19 reachable members missed over its two runs). The rest of
  the misses are members gone with the area (18 of 43), which only missing-piece proposals
  can cover.
- So a picker that finds the right members would be used by today's writer. The remaining
  cost is the false gaps, which the draft's slots (step 6) should bound.

**Suite model, phases 1-2: prediction (2026-11-20, written before the real-suite measure).**
`ticket2test suite-model` (counts only) builds nodes with facts and resolved call / write
edges into SQLite. On the stand-in: 307 of 312 test call sites resolve (the rest are calls on
strings or the driver); 32 of 339 value members are typed to a class. On the real suite,
over its test call sites:
- `self` chains and locals bound to one: **80% or more** resolved (the plan's prediction);
- module-level names: **90% or more** resolved, not counting names from outside the suite
  (`external`);
- members: a kind for every one (by construction); with a docstring under a quarter.
Reading: at or above, the edges are good enough for the picker's short lists and the
"examples for a member" query; below, the unresolved reasons say what to fix first
(`unknown_type`: the catalog's typing; `no_root`: attributes the catalog doesn't see).

**Suite model, phases 1-2: measured on the real suite (2026-11-20, free; `.scratch/suite-model-real.log`,
`.scratch/suite-model-unresolved.log`, counts only).** 3,923 classes (362 page, 521 test),
about 59,600 members (35,199 methods, 21,592 fields, 1,870 settable, 323 read-only
properties, 598 nested pages); 8,257 have a docstring (14%). Test call sites:

| How | Sites | Resolved | Not resolved: reasons |
|---|---|---|---|
| `self` chains | 12,927 | **67%** | unknown type 4,203 |
| locals bound to a chain | 27,208 | **93%** | unknown type 1,771; external 43; other 41 |
| chains together | 40,135 | **85%** (predicted 80%+: holds) | |
| module-level names (external 151 left out) | 1,491 | **82%** (predicted 90%+: fails) | unknown name 211, in a suite module but not a class or function 51 |
| writes through locals | 6,360 | 99% | |

Why `self` chains fail: 82% of the unresolved sites start at **one field**, 97% at three. The
first is a suite object (112 different members called through it, almost none dict or
string methods), defined in 12 classes, typed in none: 10 of its 13 assignments are
`self.x = x` from an unannotated parameter of `__init__` or a setup method. The second and
third are typed to a suite class in some of their defining classes but not in the one the
test's class reaches first.

Reading:
- The edges are good enough on chains; the misses are concentrated, so two general typing
  rules should lift `self` chains from 67% to about 90%: (a) a member untyped where it is
  first found takes the type a base class's definition gives it; (b) a field set from an
  unannotated parameter is typed by usage: the suite class whose members cover the members
  called through it (unique, and covering nearly all). Both in the suite model's resolver,
  not the catalog, until a consumer needs them.
- The module-level shortfall (211 names the test module neither imports nor defines) is not
  looked at yet.

**Suite model typing rules: prediction (2026-11-20, before the measure).** (a) a base's
definition types a member untyped where first found; (b) a field typed by usage (the topmost
suite class whose members cover at least 90% of the 3 or more members called through it,
unique). Test call sites: `self` chains 67% -> **88% or more**; locals 93% -> 93% or more;
nothing resolved before becomes unresolved. On the stand-in, no change expected (its fields
are typed).

**Suite model typing rules: measured (2026-11-20, `.scratch/suite-model-real-typed.log`).**
`self` chains 67% -> **72%** (predicted 88% or more: fails); locals 93% -> 97%; module-level
unchanged. Why (`.scratch/suite-model-usage-diag.log`): the main field (3,833 sites, 107
members called through it) is covered at 93% by four classes, none above another, so "one
topmost class" refused it. The second (173 sites) isn't a member the catalog finds on the
owner at all; the third has one member called through it, under the minimum of 3.
Changed after reading this (so the next number is not a clean test of a prediction): sibling
candidates are kept, and a call through the field resolves only when every candidate reaches
the same definition. Measured next against the same 88%.

**Suite model typing, final (2026-11-20, `.scratch/suite-model-real-typed2.log`, `-typed3.log`,
`.scratch/suite-model-cand-diag.log`).** The sibling-candidates change moved nothing on tests
(72%): its reading was wrong. Counted over test sites alone, one class covers the main field;
the rule also counts the framework methods' calls through it, which add 13 members no suite
class defines (set at run time or a library's) and pushed every class under 90%. Fixed: the
coverage counts only called members some suite class defines (on that count one class covers
it, and 100 of its 104 members agree across candidates).

| Test call sites | Before typing | Rules (a)+(b) | Final |
|---|---|---|---|
| `self` chains (12,927) | 67% | 72% | **96%** |
| locals bound to a chain (27,208) | 93% | 97% | **98%** |
| chains together (40,135) | 85% | 90% | **97%** |
| module-level (1,491, external left out) | 82% | 82% | 82% |

Against the 88% prediction for `self` chains: met at 96%, but after two changes made from the
real suite's diagnostics, so not a clean test. Of what is left on `self` chains, 373 are
calls to a member the reached class doesn't define (most of them through the main field: run-time
members), 145 an unknown type. Module-level names: the 211 unlinked sites are 14 names (top 5: 93%;
`.scratch/suite-model-modnames.log`): 43 are an index gap (an import inside a `try`/`if`
block, or a definition not seen as top-level), 167 have no import in the module at all
(defined in another suite module, or nowhere: run-time names). Fixing the gap would lift
module-level from 82% to about 85%; module-level calls are 4% of test call sites, so it waits.
The edges are good enough for the next phases (navigation edges, the "does it exist" query,
related members), which the picker (plan step 5) builds on.

**Suite model, phase 3 (navigation): prediction (2026-11-20, before the measure).** The
measure is not "pages reachable from the root" (the catalog's page list is defined that way,
so it would be 100%), but: of the suite classes whose members tests call, how many are
reached by member steps (fields, properties, method returns) from (a) the chain roots alone,
(b) where tests start (their own class and its mixins, `self.<x>`, classes built through
module-level names). Stand-in: 18 / 26 and 26 / 26. Real suite: (a) **70% or more**, (b) **95%
or more**. Below 95% on (b) means the picker's "members reachable from a page" would miss
pages tests really use.

**Suite model, phase 3: measured (2026-11-20, `.scratch/suite-model-real-nav.log`).** Of the
293 suite classes whose members tests call: **255 (87%)** reached from the chain roots
(predicted 70%+: holds), **291 (99%)** from where tests start (predicted 95%+: holds); 1,822
`leads_to` edges. Navigation is complete enough for "members reachable from a page".

**Suite model, phase 5 (related members, examples): prediction (2026-11-20, before the
measure).** For each suite member tests use, its own uses hidden: does a related member
(override, sibling page, shared field) give an example; against a bare-name search, and how
many bare-name finds are on unrelated classes only. Stand-in: by structure 20 of 83, bare
name 30 (12 of them unrelated only); unused page members with an example by structure 3 of
252. Real suite (362 page classes, many on shared bases): by structure **40% or more** of
used members; bare-name finds unrelated only **30% or more** of bare-name finds; unused page
members with an example by structure **25% or more**.

**Suite model, phase 5 (related members, examples): measured (2026-11-20,
`.scratch/suite-model-real-examples.log`).** Of 5,512 suite members tests use, own uses hidden:

| | Count | Share | Predicted |
|---|---|---|---|
| example by structure | 920 (sibling 893, override 14, shared field 13) | **17%** | 40%+: fails |
| example by bare name | 1,056 | 19% | |
| bare-name finds on unrelated classes only | 149 | **14%** of them | 30%+: fails |
| page members no test uses, with an example by structure | 472 of 13,902 | **3%** | 25%+: fails |

Reading:
- Structural relations are sparse: most used members have no override, sibling or shared
  field that tests use. Siblings carry what there is. Bare names find about as much and are
  mostly right (86%) in this suite, so structure's advantage over words is small here.
- **For a member no test uses, there is almost never an example** (3%). In the cold case the
  picker and writer get a member's kind, signature and docstring (14% have one), not a usage
  line; "examples for a member" helps only where a sibling page is used.
- Shared state is under-counted: only writes are edges (reads of `self.<field>` are not);
  adding reads is cheap but would not change the cold-case reading.

**Suite model, the "does it exist" query on R1's gaps: prediction (2026-11-20, before the
measure; `.scratch/exists_r1.py`, free).** Built on each pair's own suite copy. On R1
(`cold-prompts-v7`, nothing given): of the reference members the writer missed that exist in
the copy (E2: 49 on real pairs), the share the query ranks in the top 10 for at least one of
the run's own `missing` rows (its name and step text): **25% or more** on real pairs; at top
1, under half of that. Low by construction: 8 in 10 rows ask for something the reference
doesn't call. Reading: at 25% or more, the query is worth wiring into the writer's gap step
(a row's top candidates offered before a placeholder is kept); far below, word matching on
the writer's rows is not enough, and the picker (from the draft's steps) carries it alone.

**The "does it exist" query on R1's gaps: not readable; the scorer resolves cold runs' calls
against the wrong index (2026-11-20, `.scratch/exists-r1.log`, `.scratch/exists-keys.log`).**
The measure found **0** missed members that exist in the copy on real pairs (2 on reverse),
against the 49 E2 implied. Sorting R1's missed keys against the full suite's model
(`.scratch/exists_keys.py`, counts only):

| Missed keys | Real (85) | Reverse (124) | Test-plan (14) |
|---|---|---|---|
| a chain or a bare name, no `Class.member` form | 44 | 93 | 14 |
| a `name.member` whose name is no class in the suite | 33 | 29 | 0 |
| on a class in a test file | 8 | 0 | 0 |
| on a page or framework class | **0** | 2 | 0 |

The cause is in `score()` (`eval/reference.py`): golden runs pass it the run's own suite copy
(`used_index`), and it resolves the reference's calls from the reference's class in that
index. In a cold copy that class is hidden, so every `self.` call stays as written
(`nav.save`, `nav.rules.editor.name`). So, for every cold run so far:
- **C2 there is text matching**: a call reaching the right member by another chain counts as a
  miss; same-text calls still match. Runs compared with each other stay comparable (same
  scorer); absolute cold C2 understates. Warm runs (the class kept) are not affected.
- **E2 was misread**: its "another test makes it" counted call text another test also writes,
  and "defined" counted bare names matching any symbol. "48 of 88 missed calls exist in the
  copy" is not established. The predictions built on it (this query's 25%, the short lists'
  "about 55%") rested on that number. The short-list check is not affected (it walks the
  suite model's own edges, not the scorer's keys).
- `missing_helpers` keys in cold reports are mostly call text, not `Class.member`.

Fix: resolve the reference's calls with the full index (the facts already do, in
`call_keys`), and a generated class missing from the copy through its bases. Check: every
test still scores 1.0 against itself; then re-score the kept cold runs (free, CPU only).

**The picker on the cold set: measured (2026-11-21, `cold-v7-picker`, 44 of 44 after one
resume of 4 timeouts; `.scratch/picker-compare.log`).** Against R1 (re-scored), pair by pair:

| Kind | C2 recall R1 -> picker | Better / worse | Checks recall | C2 precision | C7 |
|---|---|---|---|---|---|
| real (9) | 0.04 -> **0.17** | 1 / 0 | 0.08 -> 0.25 | 0.04 -> 0.23 | 0.94 -> 0.78 (no pair worse in both) |
| reverse (11) | 0.19 -> **0.14** | 0 / **3** (ta12, ta18, ta19) | 0.00 -> 0.00 | 0.23 -> 0.17 | 0.82 -> 0.77 |
| test-plan (2) | 0.00 -> 0.00 | 0 / 0 | 0.00 -> 0.00 | 0.00 -> 0.00 | 1.00 -> 0.75 |

C3 moves as noise. The given-members run stays above the picker on 5 real and 6 reverse pairs.

What the picker showed and picked (`.scratch/picker_check.py`, the reference's resolved calls
against each run's `picker.json`):

| Reference calls, both runs | In the copy | Shown in a short list | Picked |
|---|---|---|---|
| real, framework members | 42 | 13 | 5 |
| real, page members | 2 | 2 | 2 |
| reverse, page members | 122 | **1** | 1 |
| reverse, framework members | 22 | 8 | 8 |
| on test-file classes (real / reverse / test-plan) | 40 / 22 / 14 | 0 / 4 / 0 in the copy | 0 |

Shown lists: median 25 (real), 37 (reverse) members.

Against the prediction: real 0.10-0.25 **holds** (0.17); reverse 0.35 or more **fails**
(0.14, three pairs worse in both runs); checks on reverse **fail** (0.00); C7 within 10
points **fails** on real pairs (16 points, no pair worse in both runs); the right member in
the shown list for 50% or more of reverse page calls **fails** (1 of 122).

**Decision: `generate.picker.enabled` stays off.** It fails the keep rule's (b): three
reverse pairs are worse in both runs.

Reading:
- **The loss is before the pick, in the places.** Every reverse page member the reference
  calls is in the copy, but 1 of 122 was ever shown: the route did not send the step to the
  reference's page, or the page was not among the places offered (`max_places` 60,
  `max_depth` 4, ranked by word overlap). When the right member is shown, it is mostly
  picked (reverse 9 of 9, real 7 of 15).
- **The gaps cost reverse pairs what R1 found by itself.** A step with no member becomes a
  placeholder the writer is told to keep, where R1's writer sometimes found the member in
  its context.
- **On real pairs the gain is framework members** (helpers on base classes): 5 picked of
  42, so the lift is real but small, and the page members there are few (2).
- **Your question (the 28 test-file helpers): they are gone.** Of the test-file helpers the
  given-members run missed, 2 of 28 on real pairs have their class in the copy, 0 of 17 on
  reverse. The cold ceiling below 1.0 is the hidden area, as read before.
Next (free): replay the places from each copy's saved model with the run's own starts, and
count for the reference's page classes whether they were offered at all, at what rank and
depth; that splits "not offered" from "offered, not routed to" before any change is made.

**The training set warm, first measured with today's settings (2026-11-23, `train-warm-v7`,
R1's settings, 41 of 44 generated, 3 timeouts to re-make; `.scratch/train-warm-baseline.log`).**
Against R1 on the cold set, the same 22 tickets (ids `ta`n = `t`n, checked 22 of 22): what
hiding the area costs.

| Kind | C2 recall cold -> warm | Checks | C3 recall | C3 precision | C7 |
|---|---|---|---|---|---|
| real (9) | 0.04 -> **0.26** (2 better, 0 worse) | 0.08 -> 0.36 | 0.37 -> 0.60 | 0.29 -> 0.75 | 0.94 -> 0.94 |
| reverse (11) | 0.19 -> **0.56** (8 better, 2 worse) | 0.00 -> 0.36 | 0.42 -> 0.69 | 0.28 -> 0.64 | 0.82 -> 0.90 |
| test-plan (2) | 0.00 -> 0.35 | 0.00 -> 0.38 | 0.55 -> 0.82 | 0.45 -> 1.00 | 1.00 -> 1.00 |

Reading: with the area's tests present, real tickets reach 0.26 calls recall, data recall
0.60 at precision 0.75, validators 94%. Given the reference's member names on the cold set
(given-members), real C2 is 0.63: more than the warm writer gets from the area's own tests.
Naming the right members matters more than having neighbours to copy from.

**The draft step treated every ticket as a bug (found 2026-11-23, by the human, on one
blind ticket's draft; nothing tuned on it).** `draft_v6` says "turn a bug ticket into draft
test cases", asks for steps to reproduce, and makes the main draft "reproduce the reported
problem and verify the fixed behavior"; the questions step (`draft.skeleton: auto`) runs
whenever a ticket has no explicit steps or expected section (most feature and test-plan
tickets) and `skeleton_v1` asks what "fixed" looks like (the human's feature test-plan ticket
got "what failure do you see"). The scope was never bugs only (CLAUDE.md). Unseen so far:
the eval turns the questions step off, and the training set's drafts went through.
New, not default: `draft_v7` and `skeleton_v2` (`88cb284`), any ticket kind. Making
`draft_v7` the default changes every training ticket's draft, so it is measured first (the
training set's 2 test-plan pairs and its feature-like reverse pairs are where it should
differ); `skeleton_v2` only runs in real use.
The prompt review had found it on 2026-11-19 (D1, severity M) and it was left for the slot
draft step instead of fixed then; that was a mistake. How much reached the runs (free,
`.scratch/draft_framing.py` on the cached `draft_v6` drafts every training run shared): primary
drafts with bug words (fix, reproduce, regression, no longer, still, instead, broken): real 3
of 9, reverse 3 of 11, test-plan 1 of 2; intent framed as a fix: 1, 2, 1. Light and in few
drafts; every run compared shared the same drafts, so comparisons between runs hold.

**Correction (2026-11-23): lever A ran on the retired 15-ticket `golden.json`, not the
training set.** The warm comparison above (`warm-v7` -> `warm-v7-picker`, C2 0.37 -> 0.50) is a
real measurement but on the old set, whose references were mostly not written for their
ticket, and not the cold set's tickets. The co-use run on it (`warm-v7-picker-couse`) was
stopped at 8 of 30. CLAUDE.md now names `train.json` (warm) and `train-cold-area.json` (cold)
as the yardstick.

**The picker where the area has tests, on the training set: prediction (2026-11-23, before
the runs).** `train.json` warm (22 x 2, only the reference hidden), two runs identical but for
the picker: `train-warm-v7` (R1's settings: generate_v7, repair_v3, area given, area
scaffold) and `train-warm-v7-picker` (the same plus the picker with `soft_gaps`). Haiku API,
about 3-4 USD together. Pair by pair:
- Real C2 recall up **0.05 or more**, 2 or more real pairs better in both runs, none worse
  (on `golden.json` warm: +0.13, 2 better, none worse).
- Reverse C2 at least the baseline's; no reverse pair worse in both runs.
- Checks recall up or flat; C7 within 10 points on each kind.
Reading: holds -> the picker with soft gaps goes to the held-out set (`val.json`); flat on the
training set's real pairs -> the golden gain came from that set's references, and the picker
stays off.

**The picker where the area has tests: measured (2026-11-24, both runs 44 of 44 after the
timeouts were made again: baseline 3, picker 4; `.scratch/train-warm-remake.log`). The
prediction fails; the picker stays off.** Pair by pair (better / worse = in both runs):

| Kind | C2 recall base -> picker | better / worse | C2 precision | Checks | C3 recall | C7 |
|---|---|---|---|---|---|---|
| real (9) | 0.25 -> **0.19** | 0 / 0 (4 same, 5 mixed) | 0.19 -> 0.13 | 0.33 -> 0.21 | 0.54 -> 0.68 (1 better) | 17/18 -> 16/18 |
| reverse (11) | 0.60 -> **0.48** | 1 / **2** | 0.63 -> 0.49 | 0.36 -> 0.21 (1 worse) | 0.70 -> 0.70 | 20/22 -> 20/22 |
| test-plan (2) | 0.35 -> 0.38 | 0 / 0 | 0.35 -> 0.31 | 0.38 -> 0.50 | 0.82 -> 0.77 (1 worse) | 4/4 -> 4/4 |

Against the prediction: real C2 up 0.05 or more (**fails**, down 0.06), 2 or more real pairs
better (**fails**, 0), none worse (holds); reverse no worse (**fails**, 2 pairs worse in both
runs, mean down 0.12); checks up or flat (**fails**); C7 within 10 points (holds). Reading:
where the area's tests are present, the writer already finds its members from the
neighbours, and the picker's short lists take the place of what the neighbours showed. The
`golden.json` warm gain (+0.13) came from that set's references. The picker with
`soft_gaps` stays off; its held-out check is not run. Its code stays (every switch off).
Means of all 44: C2 0.43 -> 0.35, C2 pass 8 -> 4.

**Lever B, free checks (2026-11-24).** (1) The ceiling (`.scratch/helper_bodies.py` on R1,
counts only): the distinct hidden helpers the references call, and how many could be
rebuilt in one step from members of a base the cold copy still holds (every call of the
body available):

| Kind | hidden helpers | rebuildable | half or more of their calls available | their calls: through a base / another hidden helper / neither |
|---|---|---|---|---|
| real | 17 | **8** | 9 | 21 / 5 / 6 |
| reverse | 9 | 7 | 7 | 21 / 1 / 2 |
| test-plan | 7 | 7 | 7 | 17 / 0 / 0 |

About half the real tickets' hidden helpers are within reach of a helper written on the new
class from its bases' members; the rest call other hidden helpers or attributes the hidden
class set up. (2) C2 one level down (`c2u_recall`, a call to the test's own helper counts as
the calls inside it, both sides), the cold runs re-scored: R1 real 0.09 (C2 0.04), reverse
0.25 (0.19), test-plan 0.24 (0.00); given-members real 0.59 (0.63), reverse 0.63, test-plan
0.15.

**Two cold runs: predictions (2026-11-24, before the runs).** `draft_v7`/`skeleton_v2` are the
default from today (the human: before any further run), so lever B is compared against a
cold baseline made with them, and that baseline also measures the draft change against R1.
Both on `train-cold-area.json`, 22 x 2, R1's settings (generate_v7, repair_v3, area given,
area scaffold, proposals on), Haiku API, about 2 USD each.
- **`cold-v8-base`** (R1's settings, new drafts) against R1: C2 and checks on every kind
  within noise (real 0.04, reverse 0.19 +-0.05); no pair worse in both runs on C2; any
  difference on the pairs whose old drafts carried bug wording (real 3, reverse 3, test-plan
  1); C7 within 10 points.
- **`cold-v8-helpers`** (the same plus `proposals.new_class_helpers`) against `cold-v8-base`:
  real `c2u_recall` up **0.05 or more**, 2 or more real pairs better in both runs, none worse;
  reverse `c2u_recall` no worse, no reverse pair worse in both runs; plain C2 flat (a written
  helper's name rarely matches the reference's); 4 or more helpers written and accepted on
  real pairs across the two runs; C7 within 10 points.
Reading: holds -> lever B goes to the held-out set; helpers written but `c2u` flat -> read
which calls the helpers make against the ceiling's 8 before any change; few helpers written
-> the writer doesn't list `helper` rows for them (a count of its gap rows says which).

**The two cold runs: measured (2026-11-24; `cold-v8-base` 43 of 44, ta21 r1 timed out twice;
`cold-v8-helpers` 44 of 44 after 2 re-made; `.scratch/cold-v8.log`, `cold-v8-remake.log`;
helpers counted with `.scratch/helper_counts.py`).**

*The new drafts (`cold-v8-base` against R1):*

| Kind | C2 | C2 one level down | Checks | C3 recall | C7 |
|---|---|---|---|---|---|
| real (9) | 0.04 -> 0.15 (1 better: ta03, 0 worse) | 0.09 -> 0.19 | 0.08 -> 0.25 (ta03) | 0.37 -> 0.50 | 17/18 -> 16/18 |
| reverse (11) | 0.19 -> 0.13 (1 better, **2 worse**: ta12, ta16) | 0.25 -> 0.18 | 0.00 -> 0.00 | 0.42 -> 0.33 | 18/22 -> **15/22** |
| test-plan (2) | 0.00 -> 0.00 | 0.24 -> 0.20 | 0.00 -> 0.00 | 0.55 -> 0.50 | 4/4 -> 4/4 |

Against the prediction (within noise, no pair worse, C7 within 10 points): **fails on reverse**
(2 pairs worse in both runs, C7 down 14 points); real's rise is one pair (ta03). The new drafts
stay the default: they fix a scope error the human required fixed, not a tuning switch. Open:
why ta12 and ta16 got worse (a free look at how their drafts changed, before any prompt edit).

*Lever B (`cold-v8-helpers` against `cold-v8-base`):*

| Kind | runs with a helper written and accepted | new-class helpers ok / rejected / used | C2 one level down | C2 | Checks | C7 |
|---|---|---|---|---|---|---|
| real (9) | 13 of 18 | 24 / 1 / 24 | 0.19 -> **0.12** (0 better, 0 worse, 2 mixed) | 0.15 -> 0.07 | 0.25 -> 0.12 | 16/18 -> 17/18 |
| reverse (11) | 11 of 22 | 17 / 1 / 15 | 0.18 -> 0.19 (1 better: ta16) | 0.13 -> 0.15 | 0.00 -> 0.00 | 15/22 -> 17/22 |
| test-plan (2) | 4 of 4 | 7 / 1 / 7 | 0.20 -> 0.15 | 0.00 -> 0.00 | 0.00 -> 0.00 | 4/4 -> 4/4 |

Against the prediction: helpers written (holds: 24 accepted on real pairs, against 4 or
more); real `c2u` up 0.05 or more with 2 pairs better (**fails**: down 0.07, no pair better);
reverse no worse (holds); C7 within 10 points (holds). Proposals on existing classes fell
(real 20 -> 9 accepted) as helpers took their place. **`proposals.new_class_helpers` stays
off.** Reading, as written before the run: the tool now writes the missing helpers and the
test uses them, but the calls inside them are not the ones the reference's helpers make. Next
(free): compare the calls inside the written helpers with the hidden helpers' calls on the
ceiling's 8 rebuildable real helpers, before any change.

**Why lever B didn't move C2: the helpers were stubs (2026-11-24, free;
`.scratch/helper_calls.py`, `.scratch/helper-calls.log`).** Of the 46 accepted new-class
helpers in `cold-v8-helpers`, **42 only raise `NotImplementedError("NEEDS: ...")`** (the prompt
allows it where no listed member does a part); the code check passed them (they use only
existing names) and the test was written again calling them. The 24 on real pairs make 29
calls in all, 2 through `self.`; none is a call a hidden helper makes, and no hidden helper
(rebuildable or not) has a call made by a written helper. So the run measured tests that
hand their steps to empty methods, not helpers built from the bases: lever B is not
measured yet. Fixed in code: a helper that only raises is not accepted, the row stays a gap
(no extra call). Reading: the helper agent, shown the bases' members (60 at most) and 25 chains
ranked by words, finds nothing to build from in 42 of 46 cases, the same narrowing-by-words
loss as the picker. A second run with the fix would accept about 4 helpers and come out near
the baseline: not run. Lever B needs a way to show the helper agent the right chains first.

**The style bundle: prediction (2026-11-24, before the runs; branch `style`).** All on:
`draft_v7` (default), area given, area scaffold, `generate_v8`, `repair_v3`, proposals on,
`generate.skeleton` (setup from the writer where the area has tests; not on tests spliced into
an existing class), `picker.enabled` + `soft_gaps` + `new_area_only`; helpers off. Runs:
`cold-bundle` (`train-cold-area.json`, 22 x 2) against `cold-v8-base` (same drafts), and
`warm-bundle` (`train.json`, 22 x 2) against `train-warm-v7` (**old drafts**: the warm
comparison mixes the draft change in; read as the bundle's level, not one switch's effect).
About 4 USD. Expected:
- cold: `scaffold` real up 0.10 or more (0.42), reverse up (0.55); markers at the reference's
  level on real pairs from 0 of 88 to 20 or more; C2 real no worse than 0.15 (the picker
  runs here), C7 within 10 points on each kind;
- warm: most tests go into existing classes, where the skeleton is off: `scaffold` and C2
  within noise of the baseline (real 0.65, 0.25), C7 within 10 points;
- both: docstring/comment presence as the area does more often than the baselines
  (`.scratch/readability_items.py`).
Reading: holds -> the bundle's outputs go to the verdict (style and readability, blind
against the baseline's); the code-only parts are then taken apart for free.

**The style bundle: measured (2026-11-25; `cold-bundle` and `warm-bundle`, 44 of 44 each
after 5 timeouts were made again; `.scratch/bundle*.log`; shell items
`.scratch/scaffold_items.py`, habits `.scratch/habit_match.py`).**

Cold (against `cold-v8-base`, same drafts):

| Kind | scaffold | markers at the reference's level | C2 | C7 | docstring and comments as the area |
|---|---|---|---|---|---|
| real (9) | 0.42 -> **0.53** (6 better, 0 worse) | 0 -> **38** of 88 | 0.15 -> 0.16 | 16/18 -> **18/18** | 4 -> **12** of 18 |
| reverse (11) | 0.58 -> 0.64 (8 better, **3 worse**) | 6 -> 39 of 106 | 0.13 -> 0.17 | 15/22 -> 18/22 | 14/21 -> 18/22 |
| test-plan (2) | 0.25 -> 0.40 (2 better) | | 0.00 -> 0.00 | 4/4 -> 4/4 | 2 -> **0** of 4 |

Warm (against `train-warm-v7`, old drafts):

| Kind | scaffold | C2 | C7 | docstring and comments as the area |
|---|---|---|---|---|
| real (9) | 0.65 -> 0.67 (0 / 0) | 0.25 -> 0.28 | 17/18 -> **15/18** | 8 -> **18** of 18 |
| reverse (11) | 0.72 -> 0.73 | 0.60 -> 0.64 | 20/22 -> 20/22 | 16 -> 20 of 22 |
| test-plan (2) | 0.80 -> 0.80 | 0.35 -> 0.35 | 4/4 -> 4/4 | 0 -> 4 of 4 |

Against the prediction: cold scaffold real +0.11 (holds), markers 38 (holds, 20 or more), C2
no worse (holds), C7 within 10 points (holds, better); warm scaffold and C2 within noise
(hold); habits as the area more often (holds, except cold test-plan: the suite's habit, used
when the area is hidden, is the wrong guess for the test-plan areas); **warm C7 real 17 -> 15
fails** (11 points): both t05 runs, a new class whose kept setup and base lost the writer's
imports. Fixed in code (`06acdd6`: the shell imports any name its head uses from the writer's
module); the t05 check (`bundle-t05-check`): run 1 passes the validators with the skeleton and the writer's setup (scaffold 0.75); run 2 timed out on the model. Other costs: cold setup same as the reference 3 -> 0 of 18
(the suite's setup convention, area hidden), C3 precision down a little (cold reverse 0.41 ->
0.29, warm real 0.75 -> 0.48 over more runs). Readability note: the area's tests rarely
comment (0 of 22 reference folders comment most tests; 7 give most a docstring); the
references written for these tickets comment more than their areas do.
Reading: the bundle's style is better where the area is hidden and the same or better where
it has tests; it goes to the verdict (`docs/prompt/style-verdict-v2-prompt.md`), blind against the
baselines.

**The style verdict v2 (2026-11-25; `docs/prompt/style-verdict-v2-prompt.md`, a Claude Code session
that reads the suite; ta03 ta04 ta06 ta07 ta08 drawn by seed from the 9 real cold pairs; run 1;
X/Y shuffled; unblinded with `verdict-key.json`).** Unvalidated until the mentor checks some.

| | `cold-v8-base` | the bundle |
|---|---|---|
| Verdicts | reject 5 | edit 1 (ta03), reject 4 |
| Minutes to mergeable (sum of 5) | 405 | 380 |
| Fits the style better | 0 | 4 (ta04 same) |
| Easier to read and maintain | 1 (ta04) | 4 |
| Maintainable as it is | no 5 | with notes 1, no 4 |
| Reason codes | place 1, member 1, missing-member 2, check 1 | data 1, member 2, missing-member 1, check 1 |
| NEEDS; of them false gaps; substitutes | 14; 7; 3 | 10; 2; 3 |

Items marked `wrong`, of 5 outputs each (baseline -> bundle): S1 1 -> 1, S2 1 -> 0, **S3 5 ->
5**, S4 4 -> 0, **S5 5 -> 5**, S6 0 -> 0, **S7 4 -> 5**, S8 4 -> 2, S9 0 -> 0, R1 1 -> 0, R2 0 -> 0.

The session's most common style problem: "the scaffold and marks were copied from another
area": wrong component and project values, duplicated markers, decorators in the wrong
order, an indent of 4 or 6 where the area uses 3, a data-file convention the area doesn't
use. Most common readability problem: "steps call members that do not exist and carry no gap
marker, and code sits after a gap raise where it never runs, so the test cannot reach its
own check". It also flagged that one ticket's body carries login details for a third-party
site (not reproduced; for the human to remove from the ticket).
Reading: the bundle is better for a reviewer on every count that moved, and still not
acceptable. Scaffold scores rose (0.42 -> 0.53) while S3 stays wrong 5 of 5: the score counts
names and levels, the reviewer reads the values and the order too. Where the area is hidden
the shell's values and the formatting came from the suite or another area's template, which
is what the reviewer saw. S5 (page objects) wrong in all 10 is the member problem. Next:
the values the shell carries (component and project from the draft, not the suite's most
common), the indent and data-file layout for a new area, and why invented members pass the
validators.

**After the verdict v2 (2026-11-25; branch `style`).** Built, off by default:
`generate.area_values` and `validation.unseen_names`. Free checks first:
- marker sources against the references, area hidden (`.scratch/marker_sources.py`, real 9):
  priority from the draft 7 (neighbours outside the area 5, base class 2); component from
  the parent folder's other areas 3 (draft exact 1, base class 0, suite 0); project: no source
  (config 1, every other 0). So: the draft's priority kept, the component from the parent
  folder, the project left to the person;
- invented names (`.scratch/unseen_names.py`): names no class defines and no suite code uses
  were in 7 of 18 real and 8 of 22 reverse bundle runs, all passing the validators; 0 of 210
  names in the 22 references. Now an error (repair marks the step NEEDS);
- duplicated markers (`.scratch/marker_dups.py`): baseline 19 of 43 runs, bundle 0 of 44.
Pilot (ta04 ta09 ta13, run 1, bundle + both switches): validators 3 of 3, indent 3 (the
configured one; the verdict saw 4 or 6), no invented names left; marker values against the
references: component 0 of 3, priority 1 of 2, project 0 of 3 (three tickets: no reading).

**The co-use round on the cold set: measured (2026-11-23, `cold-v7-picker5`, picker with
`soft_gaps` and `couse_round`, 43 of 44 generated, ta14 r1 timed out (to re-make);
`.scratch/picker5-compare.log`).** Pair by pair:

| Kind | C2 recall R1 / v2 / **v5** | v5 vs R1 better / worse | Checks R1 / v2 / v5 | C7 R1 / v5 |
|---|---|---|---|---|
| real (9) | 0.04 / 0.20 / **0.09** | 0 / 0 | 0.08 / 0.29 / 0.12 | 0.94 / 0.83 |
| reverse (11) | 0.19 / 0.22 / **0.24** | 1 (ta19) / 0 | 0.00 / 0.00 / 0.00 | 0.82 / 0.81 |

The co-use round: real pairs 8 slots re-asked, 4 picks, **0** a reference call; reverse 14,
3, 1. Against the prediction: real C2 0.22 or more (**fails**, 0.09); 4 or more co-use picks
on real pairs (holds, 4, none a reference call); no pair worse than R1 (holds); C7 within 10
points (real 11: fails at the edge). **`couse_round` stays off**: what tests call together
with the picks is the picks' neighbours, not the member the line needs.

The picker's variants on real pairs (v1 0.17, v2 0.20, v3 0.18, v4 0.15, v5 0.09): none
better or worse than another pair by pair in both runs; on 9 real pairs x 2 runs with small
C2 per pair, these means differ within noise. What holds across them: above R1 (0.04), never
a pair worse than R1 with soft gaps.

**Time per run, first measured (2026-11-23, the 32 runs made after the cache fix, report's
time table).** Mean seconds, a pair's first run / later runs: total 292 / 250; generate
(writing, validation, repair, proposals) 222 / 214; picker 25 / 25; retrieval 21 / 10; suite
model 3 / 1 (the cache now holds; before the fix a first run spent about 12 minutes here);
the eval's copy setup 34 / 0. **Waiting on the model: 226 / 213 s, about 80% of a run**, over
about 6.5 calls (about 33 s a call through the Claude Code CLI). The code's own work is under
a minute; the rest is the model calls, so a direct API (seconds a call) is the lever for time.

**Lever A measured: the picker where the area has tests (2026-11-23, `warm-v7` and
`warm-v7-picker`, golden.json 15 x 2, 30 of 30 each after resumes of 1 and 2 timeouts;
`.scratch/warm-and-checks.log`).** Pair by pair, `warm-v7` -> `warm-v7-picker`:

| | Mean | Better / worse in both runs |
|---|---|---|
| C2 recall | 0.37 -> **0.50** | 2 (g07, g12) / 0 |
| C2 precision | 0.42 -> 0.44 | 3 / 1 (g04) |
| checks recall | 0.40 -> 0.50 | 2 / 0 |
| C3 recall | 0.60 -> 0.66 | 2 / 0 |
| C3 precision | 0.78 -> 0.78 | 0 / 0 |
| C7 | 0.87 -> 0.90 | 0 / 0 |

Against the prediction (C2 within 0.05, at most one pair better): **fails, upward**. The
picker helps more where the area has tests than on the cold set (real cold 0.04 -> 0.20):
with the area's pages reachable from `self`, the right member is on a short list.
**By the keep rule the picker with `soft_gaps` passes on the warm set** (the pairs it lifts
improve in both runs, none worse, no other criterion falls); it is kept as a candidate and
goes to the held-out set: the validation set `val.json` (6 real tickets, built 2026-11-18
from the human's traced tickets), looked at once. (Corrected 2026-11-23: an earlier version of
this line said the held-out set wasn't built; it was, on 2026-11-18.)

**Lever B, free (2026-11-23, `.scratch/helper_match.py`, `.scratch/helper-match.log`).**
Missing-piece proposals were already on in R1 (19 made on real pairs, 18 accepted, 13 used by
the test). Of the 34 uses of hidden area helpers on real pairs, **0** are redone by a
proposal or a new helper making half or more of the helper's calls; 4 have their calls made
inline (given-members: 0 and 7). So today's proposals propose other things than the area's
helpers. Making them cover those needs a design change (what a proposal is asked for, and
where it goes), not a switch: brought to the human, not built.

**Lever C, free (2026-11-23, `.scratch/couse_replay.py` on picker v2's cold runs).** Of the
reference members on a slot's place: shown by words real 14 of 28, reverse 11 of 25; not
shown but in the top 10 by co-use with the run's picks real **8**, reverse 6; by co-use with
the template's calls real 1, reverse 6. Built (`4319fce`): `generate.picker.couse_round`, a
slot answered NONE gets one more list ranked by co-use with the picks.

**The picker with `soft_gaps` and `couse_round`: prediction (2026-11-23, before the runs).**
Two runs, about 2 + 1.5 USD (the human's yes for B and C, 2026-11-22): `cold-v7-picker5` (the
cold set, R1's settings plus the picker with those two) and `warm-v7-picker-couse` (the warm
set, the same). Pair by pair:
- Cold, against R1 and v2: real C2 **0.22 or more** (v2 0.20), no real or reverse pair worse
  than R1 in both runs; 4 or more picks from the co-use round on real pairs.
- Warm, against `warm-v7-picker`: C2 within 0.05 or up (0.50), no pair worse than `warm-v7`
  in both runs; 4 or more co-use picks.
- C7 within 10 points of each run's baseline.
Reading: co-use picks that are reference members and real C2 up say co-use is the signal
words lack, and the switch joins the picker for the held-out check; co-use picks that aren't
reference members say it brings in neighbours of the picks, not the needed member.

**The picker where the area has tests (lever A, plan 11.4): prediction (2026-11-22, before
the runs).** The warm golden set (`golden.json`, 15 x 2, only the reference hidden, its
neighbours present). Two runs, identical but for the picker: `warm-v7` (R1's settings:
generate_v7, repair_v3, area given, area scaffold) and `warm-v7-picker` (the same plus the
picker with `soft_gaps`; everything else off). Haiku API, about 1-1.5 USD each. Pair by pair:
- **C2 recall within 0.05 of `warm-v7`**, at most 1 pair better and none worse in both runs:
  with neighbours present the template and context already show the area's members, so the
  picker repeats what the writer has; its gain on the cold set (real 0.04 -> 0.20) came from
  framework members the cold writer lacked.
- Checks recall and C7 within 10 points of `warm-v7`.
Reading: within noise says the picker adds nothing where neighbours exist and stays off (its
cold gain alone doesn't justify 2-3 more calls a run); C2 up 0.05 or more with 2 or more
pairs better says it helps in the common case too, and goes to the held-out check.

**The picker with `soft_gaps` and `outside_members` on the cold set: measured (2026-11-22,
`cold-v7-picker4`, 44 of 44 after one resume of 8 timeouts; `.scratch/picker4-compare.log`,
`.scratch/learned-route.log`).** Pair by pair:

| Kind | C2 recall R1 / v2 / **v4** | v4 vs R1 better / worse | Checks R1 / v2 / v4 | C7 R1 / v4 |
|---|---|---|---|---|
| real (9) | 0.04 / 0.20 / **0.15** | 1 / 0 | 0.08 / 0.29 / 0.21 | 0.94 / 0.83 |
| reverse (11) | 0.19 / 0.22 / **0.20** | 0 / 0 | 0.00 / 0.00 / 0.00 | 0.82 / 0.82 |

Learned members: 4 real picks and 3 reverse were on a learned member, **none a reference
call**. For the reference's unresolved calls (`self.<attr>.<member>`, per run): a slot went
to their place in 7 of 10 real cases, the member was among the 10 shown in 2, picked in 0.
The rule learned members on every class the suite reaches (about 3,700 per real run), so 38
of 95 real slots were on places of more than 100 members.

Against the prediction: real C2 0.30 or more (**fails**, 0.15); 16 or more listed misses
picked (**fails**, 0); no pair worse than R1 (holds); C7 within 10 points (real 11: fails
at the edge).

**Decision: `outside_members` stays off.** The route goes to the right place; the member is
lost in a list of hundreds ranked by the guess's words, and the learned names lengthen every
other list too.

**Where the picker stands after four runs (v1-v4, about 8 USD).** Best on real pairs is v2,
0.20 C2 (R1 0.04, the given-members ceiling 0.63), with one pair better than R1 in both runs
(ta03); `soft_gaps` is the one switch that showed a gain (no pair worse than R1). Every
other loss has the same shape: the right member, page or place exists and is in reach, and
word ranking over a long list puts it outside what the model sees. The picker is not kept;
its code stays, off.

**Members the suite calls that no repo class defines (2026-11-22, free;
`.scratch/untyped_why.py`, `.scratch/outside_usage.py`, `.scratch/outside_replay.py`).**
R1's unresolved misses, distinct (pair, call): real 18, reverse 6.
- 17 of the real 18 (and all 6 reverse) go through **one** attribute: set from a class
  outside the repo (to the catalog) and typed by the suite model to an in-repo class that
  doesn't define the members called on it, the shape of a wrapper passing calls on to an
  outside object. Its package isn't installed where the tool runs, so its members can't be
  read from the library.
- **The suite's own calls know them**: 13 of the 18 real misses are made elsewhere in the
  pair's copy (11 by 3 or more tests or methods); the copy calls a median of 145 distinct
  members on that attribute.
- Built (`e12ebb0`, refined after): `generate.picker.outside_members` learns members from
  the suite's unresolved call chains, walked from the class `self` is: a step a class doesn't
  define is added to that class ("called N times in the suite through it"); an attribute
  leading nowhere gets a stand-in class. Ranked by use when the guess doesn't decide.
- Replayed on each copy with R1's own starts: **16 of the 18 real misses are now listed on
  their place** (was 0), 3 in the top 10 by use alone, 16 in the top 30; reverse 6 of 6. The
  places are long (median about 210 members), so the route's guessed name decides.

**The picker with `soft_gaps` and `outside_members` on the cold set: prediction (2026-11-22,
before the run).** R1's settings plus the picker with those two (branches, made pages, MORE
and two levels off), label `cold-v7-picker4`, 22 x 2, Haiku API, about 2 USD. Against R1
and v2, pair by pair:
- **Real C2 recall 0.04 (R1) / 0.20 (v2) -> 0.30 or more**, 3 or more real pairs better
  than R1 in both runs, none worse.
- Reverse C2 at least R1's 0.19, no reverse pair worse than R1 in both runs.
- From `picker.json`: 8 or more of the 16 listed real misses picked (both runs counted
  apart, so 16 or more of 32).
- C7 within 10 points of R1 on each kind.
Reading: real at 0.30 or more says the suite's usage is a signal for members, as the
area folder might be for pages; then the held-out check. Listed but not picked says the
guess or the short list loses them among 210.

**The two free checks after picker v3 (2026-11-22; `.scratch/route_or_rank.py`,
`.scratch/area_page.py`, `.scratch/page_base_rule.py`; `.scratch/page-checks.log`,
`.scratch/page-base-rule.log`).**

1. **Route or ranking: the route, but for a reason in the index.** 62 of 66 reverse branch
   slots went to the made-pages branch (over 100 pages each); the reference's page was in the
   chosen branch for 0 of 66 (real: 1 of 46). On ta20-22 one of the two reference page
   classes is in the copy as a *framework* class: the index calls a class a page only when a
   chain from a root reaches it (`catalog._page_objects`), and a page only the hidden area's
   test classes create never is. So it was never in the made-pages branch.
2. **The area's folder points to the page only partly.** Pages ranked by the rare words
   their module and class name share with the reference's folder: of the 8 reference page
   classes on reverse pairs, all share a word, 3 rank in the top 5 and 6 in the top 30 of 362
   pages (the draft's words: 0 of 66 offered). With a structural page rule (a class whose
   bases include a base page classes have: 914 candidates in the copy), the ta20-22 class the
   index calls framework is taken in, and ranks in the top 5 by the area on each of the three;
   ta18-19's pages rank below 30. Real pairs have one reference page class (ta03), below 30.

Reading:
- For reverse pairs, a page rule by structure plus ranking by the area would put one page of
  each of ta20-22 in front of the page step; ta18-19 stay out. That is at most three pairs.
- **For real tickets the picker has little left to win**: their reference calls are 2 page
  members, 42 framework members (picked 4-6), and the rest helpers gone with the area or
  calls through attributes the index can't type (43 of R1's 85 misses; the given-members run
  found 25 of those when given their names).
- So the next lever for real tickets is the index, not the picker: typing the attributes
  the catalog leaves untyped (fields set from a constructor or a helper's return in setup or
  `__init__`). It can be measured for free first: how many of those 43 misses resolve after it.

**Picker v3 (the two-level route) on the cold set: measured (2026-11-22,
`cold-v7-picker3`, 44 of 44 after two resumes of 7 and 2 timeouts;
`.scratch/picker3-compare.log`).** Pair by pair:

| Kind | C2 recall R1 / v2 / **v3** | v3 vs R1 better / worse | Checks recall R1 -> v3 | C7 R1 / v2 / v3 |
|---|---|---|---|---|
| real (9) | 0.04 / 0.20 / **0.18** | 1 / 0 | 0.08 -> 0.29 | 0.94 / 0.83 / 0.89 |
| reverse (11) | 0.19 / 0.22 / **0.22** | 2 (ta16, ta18) / **1** (ta12) | 0.00 -> 0.00 | 0.82 / 0.82 / 0.73 |
| test-plan (2) | 0.00 / 0.00 / 0.00 | 0 / 0 | 0.00 -> 0.00 | 1.00 / 1.00 / 1.00 |

The page step (`.scratch/page_step.py`, from `picker.json` `pages`, both runs):

| | Real | Reverse |
|---|---|---|
| calls routed to a branch | 46 | 66 |
| a page chosen | 28 | 47 |
| **the reference's page among the 30 offered** | **1** | **0** |
| the chosen page is the reference's | 0 | 0 |

Reference members shown / picked: reverse page 9 / 8 of 122 (v2: 6 / 5), real framework 10 / 4.
Made-page picks: real 19, reverse 14, none on a reference page.

Against the prediction: reverse page members shown 25 or more (**fails**, 9); reverse C2
0.28 or more (**fails**, 0.22); no reverse pair worse than R1 (**fails**, ta12); the
reference page offered in 50% or more of branch slots (**fails**, 0 of 66); real C2 about
0.20 (holds, 0.18); C7 within 10 points (holds, reverse 9 points down).

**Decision:** `two_level` stays off; the picker is not kept. Three runs (v1-v3, about 6 USD)
say the same thing at every level: the picker chooses well among what it is shown, and
nothing in it finds the right page in a large suite. Words fail at each cut: the place
ranking (v1), the flattened branch list (v2) and the page ranking (v3; the reference page is
never in the 30 offered).

Reading: the draft's words don't name the suite's pages. Finding the page needs another
signal than words. Two free checks before any more building:
1. Route or ranking: is the reference's page in the branch the route chose at all (rebuild
   the branch from the copy's saved model)? If not, the route picks the wrong branch.
2. A signal that isn't words: is the reference's page's module or folder related to the
   confirmed area's folder (the area is given in these runs)? If it is for most pairs, pages
   can be ranked by the area, which a new test in an existing area always has.

**Picker v3 (the two-level route) on the cold set: prediction (2026-11-21, before the
run).** `two_level` built (`07f5ea8`): a call routed to a branch gets a page step (the
branch's 30 best pages by class name, members and chain; the model picks one), then that
page's own short list. Run: R1's settings plus the picker with `soft_gaps`, `branches`,
`made_pages`, `two_level` (`more_rounds` off: 4 picks of 80 in v2), label `cold-v7-picker3`,
22 x 2, Haiku API, about 2-2.5 USD. Against R1 and v2, pair by pair:
- **Reverse page members shown: 6 -> 25 or more of 122**: the page step narrows the
  branch to one page, so the member is one of that page's own list (median about 30, as on
  real pages), not of 20,000.
- Reverse C2 recall 0.22 -> **0.28 or more**, at least 2 of ta18-22 better than R1 in both
  runs, no pair worse than R1 in both.
- Real C2 about 0.20 (within 0.05 of v2): real page members are few (2).
- C7 within 10 points of R1 on each kind.
- From `picker.json` (`pages`): the reference's page is among the offered pages for 50% or
  more of the branch slots that hold it, and chosen for half of those.
Reading: reverse at 0.28 or more with the targets better says the route was the missing
step; the picker then goes to the held-out check. The page offered but not chosen says the
page step's description is too thin; not offered says the page ranking (by words) misses it.

**Picker v2 on the cold set: measured (2026-11-21, `cold-v7-picker2`, 44 of 44 first time;
`.scratch/picker2-compare.log`).** Pair by pair:

| Kind | C2 recall R1 / v1 / **v2** | v2 vs R1 better / worse | Checks recall R1 -> v2 | C7 R1 / v1 / v2 |
|---|---|---|---|---|
| real (9) | 0.04 / 0.17 / **0.20** | 1 / 0 | 0.08 -> 0.29 | 0.94 / 0.78 / 0.83 |
| reverse (11) | 0.19 / 0.14 / **0.22** | 1 / **0** | 0.00 -> 0.00 | 0.82 / 0.77 / 0.82 |
| test-plan (2) | 0.00 / 0.00 / 0.00 | 0 / 0 | 0.00 -> 0.00 | 1.00 / 0.75 / 1.00 |

C3 moves as noise. Per fix, from `picker.json` (`.scratch/picker_fixes.py`, both runs):

| | Real | Reverse |
|---|---|---|
| picks (slots) | 77 (118) | 98 (167) |
| picks on a made page | 10 | 18 |
| slots on a branch / picks there | 49 / 0 | 72 / 0 |
| MORE asked / picks from the second list | 21 / 0 | 59 / 4 |
| reference members shown / picked | framework 14 / 6, page 2 / 2 | page **6** / 5 of 122, framework 8 / 8 |
| median candidates behind a slot | 237 | **20,363** |

Against the prediction: real C2 0.20 (0.20-0.30: holds, at the edge); no pair worse than R1
on C2 in either kind (holds); reverse page members shown 6 of 122 (40 or more: **fails**);
reverse C2 0.22 (0.30 or more: **fails**); real framework shown 14 (20 or more: **fails**);
C7 within 10 points of R1 (real 11: **fails**, at the edge); checks on reverse (fails).

Reading, per fix:
- **`soft_gaps` works**: v1's three reverse pairs worse than R1 are gone (0 worse), and C7
  is back to R1's on reverse pairs.
- **`branches` and `made_pages` route but don't reach the member**: the model sends 72
  reverse slots to a branch, but a branch's short list is the best 10 by words out of every
  member of every place in it (median 20,363 for reverse; the made-pages branch holds every
  page no chain reaches). Word ranking cannot find one member there: 0 picks on a branch,
  and most made-page picks are not the reference's pages (6 of 122 shown). As built, the
  branch flattens the second level of the route instead of asking it.
- **`more_rounds` adds little** (4 picks from 80 MORE): the next 10 of a long word-ranked
  list is rarely better than the first.
- So the picker, on what it can be shown, picks well (reverse 13 of 14, real 8 of 16); what
  it lacks is a way to narrow a large suite to the right page. That is a routing step, not
  a ranking one.

**Decision:** `soft_gaps` stays with the picker; `branches`, `made_pages` and `more_rounds`
stay off as built. The picker itself (with soft gaps) is no worse than R1 on any pair and
lifts real C2 by 0.16 and checks by 0.21; it is not kept yet: the targets (reverse ta18-22)
did not improve.

Next (general, from the stage counts): **route in two levels for real**: a slot sent to a
branch gets a second route call that shows the branch's places (class name, chain, a few
members, a docstring line) and picks the page, then the usual short list of that page.
About one more small call per run.

**Picker v2 on the cold set: prediction (2026-11-21, before the run).** The four fixes are
built as switches (`917d31d`): `branches`, `made_pages`, `more_rounds: 1`, `soft_gaps`.
They are run together, label `cold-v7-picker2`, R1's settings plus the picker with all four,
22 x 2, Haiku API, about 2-2.5 USD; the copies' suite models are saved, so no model builds.
One run for four switches departs from method point 3; each stage is still told apart for
free from `picker.json` (a pick's place is a branch, a made page or a second list), and a
switch whose stage shows no gain is turned off before the held-out check. Against R1 and
picker v1, pair by pair:
- **Reverse page members shown: 1 -> 40 or more of 122** (made pages reach ta20-22's 74,
  branches ta18-19's 28). Reverse C2 recall 0.19 (R1) -> **0.30 or more**, and no reverse
  pair worse than R1 in both runs (soft gaps leave the writer's own finds).
- **Real framework members shown: 13 -> 20 or more of 42** (MORE). Real C2 0.17 (v1) ->
  **0.20-0.30**; no real pair worse than R1 in both runs.
- C7 within 10 points of R1 on each kind; checks recall on reverse above 0.00.
Reading: both hold, the picker is worth the held-out check (with the switches whose stages
gained). Pages shown but C2 flat says the pick or the writer loses them (the shown and
picked counts tell which). Pages still not shown says the route doesn't choose the branches.

**Where the picker loses the reference's members (2026-11-21, free; `.scratch/places_replay.py`,
`.scratch/unreached_why.py`; `.scratch/places-replay.log`, `.scratch/unreached-why.log`).**
The run's own starts (the area's base, the template's class) replayed in each copy's saved
model, every place the picker can reach, no cap; both runs counted:

| Reference calls | Reverse, page (122) | Real, framework (42) | Real, page (2) |
|---|---|---|---|
| not reachable from the starts (nor the roots) | **74** (ta20-22) | 0 | 0 |
| reachable within depth 4, behind 60 or more shallower places (cut by `max_places`) | **28** (ta18, ta19; 368 places) | 0 | 2 |
| offered, not shown (routed elsewhere, or not in the 10 shown) | 20 | **29** (13 shown, 5 picked) | 0 |

Why not reachable: on ta20-22 every page call starts from a field the reference class makes
itself (47 of 61 reverse page calls), which the cold copy hides with the class. On ta18-19
the chain starts from a base's member, so the page is there, behind too many places.

Reading, with a general fix for each stage (not from single tickets: each is a stage the
counts show losing members on several pairs):
1. **Pages a class makes itself are not places** (61% of reverse page calls): offer the
   page classes no chain reaches from the starts as places "made in the class's setup",
   ranked like the others; a pick there tells the writer which class to create.
2. **Large suites have more places than the cap** (368): route in two levels, first the
   branch (`self.<step>`), then the place within it, so nothing is cut unseen.
3. **The short list misses the member** (real framework 29 of 42, the `self` lists are
   long): the pick may answer MORE once per slot and see the next 10.
4. **A gap told the writer to keep a placeholder** (reverse pairs lost what R1 found itself):
   a gap now says the picker found nothing, and the writer may still use a member from its
   context (the validators check that it exists).

**The scorer fixed for cold runs, and the cold set re-scored: prediction (2026-11-20, before
the re-score; free, CPU only).** The reference's calls, writes and checks now resolve in the
full index (kept in its facts), and a class the output adds resolves through the first of its
bases the run's copy holds (`417d5dc`; a test reproduces the old behaviour). Re-scored:
`train-cold-area` (the baseline), `cold-prompts-v7` (R1), `cold-v7-given-members`.
- A match on either form still counts, so **no run's C2 recall, C2 precision or checks recall
  can fall**; they rise only where the output reaches a reference member by another chain.
- Mean C2 recall per kind rises by **0.00 to 0.07** in each run: local names were already
  followed, and the cold loss is calls not made, not spelling. Given-members stays about
  0.55 or more above R1 on real pairs (now 0.63 vs 0.04).
- Missed keys on real pairs become mostly `Class.member` (**60% or more**); on reverse pairs
  the unresolved share falls from about 60% (E2: 85 of 144) to **under 30%**.
Reading: a rise above 0.10 for a kind means earlier cold readings understated it, and the
status doc is corrected. Either way the given-members reading (grounding is the lever)
stands unless its lead over R1 falls below 0.40. With resolved keys, the "does it exist"
measure and E2 can be read again (each about 7 h of CPU, only if needed).

**The cold set re-scored with the fixed scorer: measured (2026-11-20,
`.scratch/rescore-cold.log`, `.scratch/rescore-compare.log`; old reports kept as
`report-before-fix.json`).** Before -> after, mean, no pair worse anywhere (as built):

| Run, kind | C2 recall | C2 precision | Checks recall |
|---|---|---|---|
| baseline, real / reverse | 0.05 -> 0.05 / 0.25 -> 0.27 | 0.04 -> 0.04 / 0.27 -> 0.29 | now scored with the fixed checks score too: 0.08 / 0.14 |
| R1, real / reverse | 0.04 -> 0.04 / 0.18 -> 0.19 | 0.04 -> 0.04 / 0.22 -> 0.23 | 0.08 -> 0.08 / 0.00 -> 0.00 |
| given-members, real / reverse | 0.63 -> 0.63 / 0.60 -> 0.62 | 0.45 -> 0.45 / 0.59 -> 0.61 | 0.42 -> 0.42 / 0.32 -> 0.39 |

Test-plan pairs: unchanged. Given-members against R1 after the fix: C2 real 0.04 -> 0.63 (6
pairs better, 0 worse), reverse 0.19 -> 0.62 (6 / 0).

Missed keys, R1 after the fix (`.scratch/exists_keys.py`):

| R1 | Real (85) | Reverse (123) |
|---|---|---|
| on a class in a test file (the class's own or a base test helper) | 34 | 20 |
| on a page / framework class | 2 / 6 | 84 / 4 |
| a `name.member` whose name is no class (an untyped attribute or local) | 33 | 11 |
| a longer chain / module-level, unresolved | 10 / 8 | 4 / 4 |

Against the prediction: no score fell (holds); C2 rose 0.00-0.02 per kind (0.00-0.07:
holds); the given-members' lead over R1 on real pairs is 0.59 (stays above 0.55: holds);
resolved missed keys on real pairs **49%** (60% or more: fails); on reverse the unresolved
share is **12%** (under 30%: holds).

Reading:
- **The earlier cold readings stand.** The fix moved means by 0.02 at most (checks on
  given-members reverse by 0.07); spelling was not where the cold loss was. Comparisons made
  before the fix are kept.
- **On real tickets, the missed calls are mostly not page members.** Of R1's 85: 34 are
  helpers on classes in test files (the reference class's own helpers, gone with the area,
  or a base test class's), 8 page or framework members, 43 unresolved even in the full index
  (33 through an attribute or local the catalog can't type). Reverse tickets are the
  opposite: 88 of 123 are page or framework members.
- So for real tickets the picker (members of pages and of `self`'s bases) can reach a small
  part of what is missed; the area's own helpers need missing-piece proposals, and the
  untyped attributes are an index gap (the catalog can't type them). The "does it exist"
  measure would have only 8 members to find on real pairs: not worth 7 hours to re-run.

**The picker on the cold set: prediction (2026-11-20, before the run).** R1's settings
(generate_v7, repair_v3, area given, area scaffold) plus `generate.picker.enabled`, label
`cold-v7-picker`, 22 x 2, Haiku API, about 1.5-2 USD (2-3 small calls more per run); the
first run per pair also builds and saves its copy's suite model. Against R1 (re-scored),
pair by pair; the given-members run (0.63 / 0.62) is the ceiling a perfect picker reaches:
- **Reverse pairs: C2 recall 0.19 -> 0.35 or more**, 3 or more of 11 pairs better in both
  runs, none worse: 88% of what R1 misses there are page or framework members.
- **Real pairs: C2 recall 0.04 -> 0.10-0.25**, not more: of R1's misses only 8 of 85 are page
  or framework members, 34 are helpers in test files (mostly gone with the area) and 43 are
  untyped. A rise above 0.25 would mean the suite model types what the catalog doesn't.
- Checks recall up on reverse pairs (0.00 -> 0.15 or more), about flat on real pairs.
- C2 precision up with recall (the picks are real members), C7 within 10 points of R1,
  placeholders per run about the same on real pairs, down on reverse pairs.
- From `picker.json`: the right member is in the shown list for 50% or more of the
  reference's page calls on reverse pairs (the lists are long; ranking decides).
Reading: reverse at 0.35 or more and real near 0.10-0.25 says the picker works where the
members exist, and real tickets need the area's helpers (proposals) and typed attributes
next. Reverse below 0.30 says the route or the short list loses them: `picker.json` tells
which (no member shown, or shown and not picked).

**The picker's short lists: prediction (2026-11-20, before the check; `.scratch/shortlist_check.py`,
free).** On the cold set, each reference call through a chain is walked in the full suite to
the page its last step is looked up on (a perfect step -> page resolution); then, in the
pair's own suite copy: is the page there, reachable from the roots or the reference class's
base, and is the member in its list; how long the list is. Predicted on real pairs: member
in the page's list for **about 55%** of the calls (E2: 55% of missed calls exist in the
copy); page reachable for **90% or more** of the pages present; list length median **30-80**,
10 or fewer for **under 20%** of the lists. Reading: lists that long mean the picker needs a
first cut (by the step's words or the member kind the step needs) before the 5-10 shown.

**The picker's short lists: measured (2026-11-20, `.scratch/shortlist-check.log`).** Reference
calls walked to one page in the full suite: real 36 of 55 (5 module-level, 8 not resolved, 6
page not unique), reverse 82 of 88, test-plan 7 of 7.

| Real pairs | Measured | Predicted |
|---|---|---|
| member in the page's list, of the calls | 18 of 36 (**50%**) | about 55%: holds |
| page reachable, of the pages present | 18 of 18 (100%) | 90%+: holds |
| list length median | **185** (17 of 18 over 100) | 30-80: fails |
| lists of 10 or fewer | 0 of 18 | under 20%: holds |

Reverse pairs: page present 66 of 82, reachable 29 of 66, member in the list 66 of 66, median
1,893. Test-plan pairs: no page present (7 of 7 gone).

The measure is mixed (point 5): a direct `self.x()` call is walked to the reference's own
test class, not to the base class that defines `x`. In a cold-area copy that class is hidden
(counted "page gone"); where it is present (most reverse pairs) it is a test class, so it is
never "reachable" and its list is its whole lineage (hence 1,893). The real pairs' 18 present
pages are all reachable page objects, so their lengths are clean.

Reading:
- **A page that is in the copy always has the member** (84 of 84): the copy drops pages,
  not members.
- **Page lists are about three times longer than predicted** (median 185 on real page
  objects; none of 10 or fewer). The 10 the picker shows depend on ranking by the route's
  guessed name and the line's words, and that is the picker's main risk. Each slot's shown
  list and its page's length are now kept in `picker.json`, so after the run a free script
  tells a short-list miss from a wrong pick.
- Not settled: how the misses split between `self` calls and calls through a chain. A fixed
  script (a `self` call goes to the non-test class that defines the member; counts split)
  settles it. It is free, and through the picker's model cache it builds the models the picker
  run then reuses. To run after the "does it exist" measure, once `picker-step` is merged.

**The shell, warm and cold, with the reasons for the misses (2026-11-19, `.scratch/shell_dryrun.py`
with and without `--warm`; warm = the full suite with only the reference's class left out).**

| | Shell score | Bases | Decorators | Markers | Setup |
|---|---|---|---|---|---|
| Cold (area hidden; suite-wide conventions) | 0.56 | 0.75 | 0.95 | 0.41 | 0.14 |
| Warm (the area's other classes) | **0.62** | 0.75 | 0.82 | **0.75** | 0.14 |

Misses, cold -> warm: markers right 44 -> 81, at another level 35 -> 21, absent from the
shell 28 -> 5. Setup: the reference has none where the shell has one (4 -> 5), the shell has
none where the reference has one (4 -> 4), a different set (11 -> 10); same in 3 (both).
Reading:
- **The area's own classes fix the markers** (0.41 -> 0.75): their level is an area
  convention. With the area hidden, nothing in the suite tells it.
- **Setup is a per-class choice**, not a convention: the most common form misses about 6 in
  7 classes, warm or cold. No rule over the suite will find it; it belongs in the draft as a
  setup-variant slot the person confirms (plan step 6), with the area's options listed.
- Bases miss on 5 of 22 in both: the confirmed area base is not the reference class's whole
  base list there (an extra base or a different class). Not looked into yet.
- So R3 on the cold set would add about +0.07 to `scaffold` (the prediction was +0.25): not
  run. The skeleton stays built and off; it is the right shell where the area exists, and in
  a new area the marker level and setup become decisions the draft proposes.

**Where R1's C3 precision went (2026-11-19, `.scratch/extra_blocks.py`, counts only).** Data
blocks of the output that the reference lacks, baseline -> v7:

| Kind | Runs with data | Reference has none, output has | Output blocks | Extra blocks | Extra seed | Extra custom | Extra sections written by hand / copied from the starting entry |
|---|---|---|---|---|---|---|---|
| real (18 runs) | 11 -> 10 | 3 -> 3 | 107 -> 111 | 69 -> 76 | 32 -> 39 | 27 -> 28 | 21 / 9 -> 25 / 4 |
| reverse (22) | 13 -> 18 | 4 -> 7 | 73 -> 106 | 38 -> 65 | 24 -> 43 | 10 -> 21 | 17 / 4 -> 36 / 4 |
| test-plan (4) | 4 -> 4 | 0 -> 0 | 40 -> 57 | 16 -> 33 | 2 -> 2 | 2 -> 19 | 4 / 4 -> 7 / 4 |

Reading: on real tickets almost nothing changed. The fall is on reverse and test-plan pairs:
v7 copies less from the foreign starting entry (as intended: 9 -> 4 copied sections on real
pairs) but **writes more data by hand**: seed blocks for the starting state the draft
describes, and custom keys for values, also on tests whose reference keeps those values in
the code or seeds nothing (7 runs). The cause is v7's rule 9 ("the seed sections for the
starting state the draft describes"; "the expected backend results, which come from the
draft"). Whether that data belongs in the entry or in the code is a style question: the
style verdict (S7) answers it.

**The planner is dropped for real use (the human, 2026-11-19).** A ticket takes 5-6 min with
the defaults and about 12 min with the planner (B so far: median 754 s, up to 23 min), too slow
for real use. Run B finishes and its result is kept as a reference for comparison only; it is
not a candidate to switch on. (Area guides were checked: no cold run had one in its context.
The glossary, built from the full suite, is on in the cold runs; judged too small to matter.)

**Checks while run B goes (2026-11-19, free, stand-in only).**
- The fixed scorer scores every stand-in test 1.0 against itself (90 of 90), also with each
  test moved into a class no index knows (the no-template case); module-level calls are seen
  and resolve (9 in 5 tests). Shares over nothing: checks 28, data 16, calls 1 of 90.
- The leave-one-out copy cuts the reference's code and its data entries, and `area` removes
  the folder's test files with their data files (as read in `eval/generation.py`). Open: side
  inputs built from the full suite (an area guide folder, the glossary, a conventions doc)
  would let a cold run see the hidden area. `.scratch/leak_inputs.py` answers it with
  yes/no and counts from a report and the config.
- Ready for after run B: `.scratch/compare_runs.py` (switch against baseline, pair by pair:
  better or worse in both runs, by kind), `.scratch/reachable2.py` (each missed reference call
  as: another test makes it / defined only / gone with the hidden files), and
  `.scratch/check_kinds.py` (what the references check: chains, plain values, the expectation
  helper; why only 4 of 39 references count in the checks recall). On the stand-in, 24 of 90
  tests check only through the expectation helper, which `checks_recall` doesn't see.

**Two switch re-runs queued on the no-template set (the human, 2026-11-18): predictions, written
before the runs.** The old switches were judged on the old golden set, whose references are
mostly parked tests, so a low score may have been the set's. Two re-run, not all:
`.scratch/queued_runs.sh` runs them one after the other in the container after the cold
baseline ends and the scorer fixes are in, each resumed once for runs lost to time-outs (the
baseline too: 5 of 44 timed out). Same set, area given; compared with `train-cold-area`
rescored with the fixed scorer, pair by pair, real, test-plan and reverse apart.

| Run | Switch | Targets | Prediction | Cost, time |
|---|---|---|---|---|
| A `cold-seedfloor-off` | `seed_floor` off | C3 precision (the floor copies the template's seed sections, here another area's) | C3 precision up by 0.10 or more (mean); C3 recall down by 0.05 or less; C2, checks and validators within noise | as the baseline, about 1-1.5 USD, about 5 h |
| B `cold-planner-evidence` | planner on, `conversation`, `require_evidence` (time-out 600 s, a run-side setting) | C2 and checks recall | C2 and checks within 0.05 of the baseline (lookups up, choice not: the 2026-11-18 reading); the plan's gap rows more on real pairs (their members went with the folder) | about 5-6 USD (about 0.10 a run for the planner), 8-10 h |

Keep rule as always. A is kept (the floor off on the new-area path) if C3 precision rises on
the pairs in both runs and no pair's C3 recall falls in both runs. B is kept only if C2 rises
on real pairs in both runs, which would contradict the prediction.

## The plan from 2026-11-18 (agreed with the human)

Grouped from the ideas since 2026-11-17; each step's prediction is written before it runs.

| # | Step | Status |
|---|---|---|
| 0 | `area-confirmed` scored: the no-template baseline with the area given | done (above) |
| 1 | **Three sets, as in ML (the human, 2026-11-18); real tickets mixed with tickets reverse-written from tests in the style of one or two real ones, each pair marked real or reverse; validation at most a third reverse, blind real only; scores reported by kind**: a training set to diagnose and tune on (the golden set, rebuilt with references written for their ticket, not parked: 11 of 15 today are a feature test a bug broke); a validation set, looked at once per change to keep or drop it, never tuned on; a test set, the blind try (new tickets). Tickets come from the ids in the suite (`ticket_ids.py`), traced by the human; reverse-written tickets only as a fallback | the human traces tickets |
| 2 | **The draft's yardstick**: reverse drafts on the new set, scored harder: how many of the decision items (data, calls, setup, checks) the draft proposes; a "missing" flag counts only when neither the ticket nor the suite answers it; a proposal counts when the person keeps it | after 1 |
| 3 | **The draft proposes** the area (built), the specific steps, data and checks, as best guesses or questions; an expected result the ticket only implies ("the button doesn't work") is written out and marked inferred for the person to confirm (the human, 2026-11-18) | after 2 |
| 4 | **Planner v3, one conversation**: the model's own turns stay in the history, one lookup a turn chosen from the last result, explore first and return the plan at the end, no "a gap is correct" exit, starts from the usage table; the code check stays. Caps from config: turns (about 30, like the agent runs), history size (old outputs cut first, the model's notes kept), a last turn that forces the plan. The client already sends a message history. Two tickets first, then 15 x 2 | stand-in first, free |
| 5 | Data from entries elsewhere, values flagged | later |
| 6 | Held-out set once, then the blind try | last |

Why planner v3 differs from v1/v2: they sent a new one-shot call each turn with only the tool
log (the model's `thought` was dropped), asked for up to four lookups at once before any
result, and for the whole plan every turn. The agent sessions that found the calls worked in
one conversation, one lookup at a time.

**Planner v3: the design and the prediction (written before any code, 2026-11-18).**
`generate.planner.conversation` (off by default), prompt `planner_v3`. Only the loop changes;
the tools (read, grep, list over the copy), the code check, the rows and the hand-over stay.
- One conversation, as API messages (system, then user and assistant turns), not a new
  one-shot prompt per turn. The model's own replies, its reasoning included, stay in the
  history. Nothing CLI-only (no CLI sessions): the API takes the same messages; the CLI
  client only stands in for it.
- One lookup a turn, chosen after seeing the last output. The plan is asked for once, when
  the model says it has looked enough (or on a forced last turn), not every turn.
- No "a gap is a correct answer" exit: a gap needs a cited lookup of where the step would be.
- The first message holds the class's usage table (its calls and its folder's, 40 rows): a
  start, not a menu.
- Rows the check sends back go back as a message in the same conversation.
- Caps from config: about 30 turns (the agent runs used 11 to 15 lookups), a history budget
  (old tool outputs cut first, the model's replies kept), a forced plan on the last turn.

Prediction, the two tickets of the earlier checks (g06, g13, right template pinned), then the
agent's six no-template tickets with the area given (a04 a05 a06 a10 a13 a15):

| Measure | v1; v2 | The agent | Predicted v3 |
|---|---|---|---|
| Lookups, g06 / g13 | 27 / 26; 0 / 7 | 11 / 11 | 8 or more each |
| Reference calls in the plan, g06 | 0 of 4; 0 of 4 | 4 of 4 | 3 of 4 or more |
| Reference calls in the plan, g13 | 2 of 6; 1 of 6 | 4 of 6 | 4 of 6 or more |
| Reachable reference calls made, the six, no template | tool 1 of 24 (2 runs) | 6 of 12 | 5 of 12 or more (one run each) |
| Runs stopped by a cap | | | at most one in eight |

If the two pinned tickets reach the agent's numbers, the loop was the difference and the six
no-template tickets follow. If lookups rise but the right calls don't, the model looks and
still chooses badly: the usage table and the draft's specific steps (plan steps 2 and 3)
carry it, not the planner. If lookups stay low, the form of the conversation (a JSON reply
each turn) is still not the agent loop, and the next question is the API's native tool use.
Cost: measured on the two tickets first (each turn re-sends the history).

**Planner v3 measured (2026-11-18, `planner-v3-pinned`, g06 and g13, one run each, 48 calls,
0.20 USD): the prediction failed.**

| | g06 | g13 | Predicted |
|---|---|---|---|
| Lookups (v1; v2; the agent) | 6 (27; 0; 11) | 3 (26; 7; 11) | 8 or more each |
| Reference calls in the plan (v1; v2; the agent) | 1 of 4 (0; 0; 4) | 1 of 6 (2; 1; 4) | 3 of 4, 4 of 6 |
| Turns; how it stopped | 9 of 30; round cap | 4 of 30; done | |
| Members named and refused by the check | 8 of 10 (all `self.<helper>` that don't exist) | 0 of 3 | |
| C2 of the written test (without the planner) | 0.25 (0.25) | 0.67 (0.75) | |

The conversation didn't make it look: it stopped after 6 and 3 lookups with 21 and 26 turns
left, and on g06 it named eight helpers that don't exist after looking (the check refused
them all, and they became gaps). By the rule written before the run ("if lookups stay low,
the form of the conversation, a JSON reply each turn, is still not the agent loop"), what is
left between this and the agent is the form of each turn: here every reply is forced into
one JSON object (structured output), its reasoning a field inside it; the agent writes free
text and calls tools in the format it was trained on (native tool use). Testing that needs the
API's tool use: the CLI stand-in has no custom tools without its own (CLI-only) mechanisms,
which the human ruled out. Three versions of the planner have now failed on these two
tickets; no prompt change is tried on them (method point 8). The switch stays off.

**The human's reading (2026-11-18): the exit was never closed.** v3 changed the prompt ("never
make a gap of a line you haven't looked for") but not the code that accepts the plan: a gap
row passes with any note, a plan of gaps after three lookups passes, and refused members
become gaps at the round cap. So stopping early cost the model nothing in all three versions,
and the JSON form of a turn is not shown to be the cause. The fix is in the passing
conditions, by code, not in the prompt.

**Evidence-checked plans: the prediction, written before the code (2026-11-18).**
`generate.planner.require_evidence` (off by default), with `min_lookups`:
- a gap row passes only with evidence from this conversation: a lookup about its line (a
  search pattern or a path read that shares a word with the line's text) or a note that names
  a file read or searched; otherwise it goes back as `no_evidence`;
- a plan returned after fewer than `min_lookups` lookups goes back unread ("look first");
- a call or check row still needs its member shown in an output (as before).
Measured with v3 (the conversation), template pinned, one run each, on the six tickets the
agent ran with neighbours. g06 and g13 are reported apart: the idea came from them.

| Measure | v3 on g06, g13 | The agent (six) | Predicted, the other four (g04 g05 g10 g15) | Predicted, g06 g13 |
|---|---|---|---|---|
| Lookups a ticket (median) | 6, 3 | 13 | 8 or more | 8 or more |
| Gap rows a plan | 8, 2 | | half of v1's or fewer | 3 or fewer each |
| C2 of the written test, mean (the agent; `right-template`) | 0.25, 0.67 | 0.69 (0.42) | 0.55 or more | g06 0.50 or more |
| Runs stopped by a cap | | | at most 1 of 4 | at most 1 of 2 |

Reading: lookups and C2 up together: the open exit was the cause, and the 15 x 2 run follows.
Lookups up, C2 flat: the model now looks and still chooses badly (then the draft's specific
steps and the usage table carry it). Lookups flat because it runs into the caps returning gaps
again and again: the turn's form is the next suspect, and that needs the API's tool use.
Cost: about 0.10 USD a ticket on v3, so about 0.60 for the six.

**Evidence-checked plans measured (2026-11-18, `planner-evidence`, six tickets, template
pinned, one run each, 141 calls, 0.62 USD): the model now looks, and still chooses badly.**

| Pair | Lookups (v3) | Stopped | Reference calls in the plan | C2 (the agent; `right-template`) |
|---|---|---|---|---|
| g04 | 21 | done | 1 of 5 | 0.20 (0.40; 0.20) |
| g05 | 14 | done, round 2 | 3 of 4 | 0.75 (1.00; 1.00) |
| g06 | 18 (6) | round cap | 1 of 4 (1) | 0.25 (1.00; 0.25) |
| g10 | | failed: a model call timed out (300 s) | | 0.00 (0.40; 0.00) |
| g13 | 5 (3) | done | 2 of 6 (1) | 0.67 (0.67; 0.75) |
| g15 | 9 | done, round 2 | 2 of 3 | 0.67 (0.67; 0.33) |

Against the prediction: lookups 8 or more (median 14): **met**; runs stopped by a cap at most
one: **met**; C2 of the other four 0.55 or more: **not met** (0.54 over the three made, 0.40
with g10's failure as 0); g06 0.50 or more: **not met**; gap rows on g06 3 or fewer: not met
(6, four of them members that don't exist). By the reading written before the run, this is
the second branch: **lookups up, C2 flat. Closing the exit made it look (g06 6 to 18 lookups)
but not choose the reference's members**: 9 of 22 reference calls in the plans, against the
agent's C2 of 0.69 on the same six. One ticket (g15) rose to the agent's level; one (g05) fell.
So the planner's looking is not the limit; what it picks is. The draft's specific steps
(plan step 3) and the person's confirmation carry that, as the earlier reading said. The
switches stay off. Also: a long conversation can exceed the model call's 300 s time-out (g10).
Caveat: measured on the old golden pairs, whose references are mostly parked tests; the
comparison between methods holds, the absolute numbers don't.

**The new-area base by code: checked free, not wired (2026-11-17).** `generate/newarea.py`
(an area base: a framework class leading to a suite base, used by no test yet, named by the
draft's component) was built and tested on the stand-in, then checked on the no-template
copies before any run: **it fired on 0 of 15** (and, rightly, 0 of 15 on the normal set).
**Correction:** the earlier "9 area bases named by the component or the folder" came mostly
from the folder's name, which a new feature doesn't have; against the component only a few
share a word. On the copies (`.scratch/unused_bases.py`, `.scratch/base_rule.py`):
- the reference's base is a base no test of the copy uses in 4 of 15; in the other 11 it is
  a shared base other tests use (several area bases are `Test`-named framework classes listed
  as allowed bases, and some second bases are mixins);
- a general rule (an unused base sharing a word with the draft, else the most used base) is
  right on 3 of 15; the most used base alone on 0; one of the three most used on 4.
So which base a new area's test inherits is not readable from the draft and the suite by
these means; the review's finding agrees (the folder decides the base and the data). The
module stays, unwired. What it suggests: for a new feature the place (the folder, hence the
base) is a decision a person gives, like the template was for the warm case.

**What the ticketed skipif means (2026-11-17, the step-truth session; 30 tests with one and
30 without, 7 folders, seeded random, golden tests excluded).** **No: it is how the team
switches a test off while a ticket is open, not how it writes a test for a bug.** Of the 235
tests with a ticketed skipif, 219 gates are always true and 18 depend on the environment;
none on a version, build or flag. Of 30 sampled: 1 clearly a bug test, 2 possibly, 3 parked
for a non-bug reason, 24 ordinary feature tests parked behind a bare ticket id. 194 of the
235 share their ticket with other parked tests (75 distinct tickets: one blocking ticket
parks many tests). Almost no gate says when it comes off. Only about 12 tests in the whole
suite cite a ticket as the reason they exist. Its count for the golden set: 11 of 15.

**What that does to the golden set.** For most golden pairs the reference is not "the test
written for this ticket" but **a feature test the ticket's bug broke, switched off until it
is fixed**. The comparison still measures something real (the reference exercises the
behaviour the ticket describes, in the team's way), and every method was measured on the
same pairs, so comparisons between methods hold. But the absolute numbers mean "how close to
the existing test this ticket affects", not "how close to the test a person wrote for it",
and for those tickets the team's own answer might be "this is covered by an existing test,
re-enable it" (the review's "existing twin"). The mining rule (ticket in a skip reason ->
that test) pairs tickets with tests they block, not tests made for them.

**Line by line against the step truth (2026-11-17, `.scratch/step_truth_score.py`, free).**
Every row of the truth, kept or not by the kept outputs. Strict: the same call (or resolved
to the same member, or judged equivalent). Loose: also a call of the same member name (the
truth often writes calls through a local, checks through the assertion object). Setup counts
as kept when the output is in the reference's class or names the setup member (lenient).
"Inside a helper" rows are not scored. Loose figures, strict in brackets:

| Rows | Yardstick | Right template | Right calls given |
|---|---|---|---|
| **Asked by a draft line** | **65%** (56) | 67% (59) | 75% (64) |
| ...setup / data | 96% / 75% | 100% / 83% | 100% / 87% |
| ...calls / writes | 58% / 56% | 59% / 40% | 71% / 63% |
| ...checks | **34%** (29) | 34% | 41% |
| **Routine for the class, no line asks** | **81%** (80) | 86% | 87% |
| ...setup / data / calls | 91% / 50% / 5 of 10 | 97% / 48% / 4 of 6 | 97% / 57% / 4 of 6 |
| **Specific, no line asks** | **35%** | 34% | 54% |
| ...calls / data | 1 of 24 / 7 of 32 | 0 of 23 / 6 of 30 | 8 of 24 / 13 of 32 |

**Reading.** The tool keeps the class's routine (81%, its setup 91%); the right template adds
little to it (86%). The loss is in the specific part: the checks a draft line asks for (34%),
the calls a line asks for (58%), and what the reference does specifically for this test that
no line names (1 of 24 calls, 7 of 32 data blocks). That decides step 2 of the plan: **2b,
help the writer with the lines the template doesn't already do, keep the template's routine**,
not 2a (placement). The checks stand out: given the reference's calls, they rise only to 41%,
because the given calls leave out the assertion object's calls, and what a check asserts is a
value, not a member.

**Validator audit (2026-11-17, `docs/prompt/validator-audit-prompt.md`; private report
`t2t-private/output/validator-audit.{json,md}`).** 10 errors sampled per check (91 in all),
each opened in the suite:

| Check | Rule wrong | Config | Tool gap | Team inconsistent | Real defect | Change |
|---|---|---|---|---|---|---|
| assertions | 1 | 2 | 2 | 2 | 3 | split |
| data_keys | 0 | 2 | 4 | 1 | 3 | split |
| ids | 0 | 0 | 5 | 0 | 5 | split |
| names | 0 | 0 | 8 | 0 | 2 | rule |
| data_shape | 0 | 8 | 0 | 2 | 0 | setting |
| page_objects | 0 | 0 | 6 | 0 | 4 | split |
| base_class (7) | 0 | 0 | 7 | 0 | 0 | rule |
| style | 4 | 0 | 0 | 6 | 0 | split |
| data_file | 0 | 4 | 0 | 6 | 0 | setting |
| raw_driver (1), page_locators (3) | 0 | 0 | 3 | 1 | 0 | |
| **all** | **5** | **16** | **35** | **18** | **17** | |

Ranked by how much they would make a generated test look less like the team's: data_file,
data_keys, style, ids, assertions, names, data_shape, page_objects, base_class,
page_locators.

- The rules are mostly right: 5 of 91 rejections are a rule the team doesn't follow. 17 are
  real defects in the suite the validators rightly catch.
- **The biggest share, 35 of 91, is the tool not understanding a pattern the team uses** (all
  base_class and 8 of 10 names errors). A generated test that uses such a pattern is rejected
  and repaired towards something the tool understands: the repair loop pushes away from the
  team exactly there. 16 more are settings in the private config.
- Follow-up (`docs/prompt/tool-gaps-prompt.md`): 15 distinct tool-gap patterns (ids 3, data_keys 3,
  one shared with ids, assertions 2, names 2, page_objects 2, base_class 2, page_locators 1),
  each with an invented example in `t2t-private/output/tool-gaps-public.md`; 5 settings to
  change in the private config (`validation.check_helpers`, `validation.assertion_methods`,
  `data.expectation_sections`, `data.allowed_expectation_sets`, `style.json.key_separator`).
  Correction to the audit: data_keys is tool gap 3 and real defect 4 (not 4 and 3).
- **The 5 settings applied by the human; `check-suite` again:** clean files 60 -> 64 of 171,
  errors 1,459 -> 1,342 (data_keys 533 -> 447, data_shape 49 -> 20; the rest unchanged).
- **Tool gaps fixed on the stand-in, one test each (N1 with the real suite's namespace shape,
  P1, P2, A1, A2, I3, B1, B2, L1); `check-suite` after them:**

  | | Calibration end (Oct) | 5 settings | 8 patterns | N1 namespace shape |
  |---|---|---|---|---|
  | Clean files (of 171) | 58 | 64 | 96 | **105 (61%)** |
  | Errors | 1,409 | 1,342 | 918 | **858** |
  | assertions / names | 418 / 110 | 422 / 82 | 31 / 82 | 31 / 22 |
  | page_objects / base_class | 24 / 10 | 24 / 10 | 4 / 1 | 4 / 1 |

  What is left is mostly data_keys (447 in 40 files) and ids (333 in 24), where the audit
  found real defects and the remaining patterns (I1, I2, D1, D2; N2 is 2 lines). Not fixed:
  they are small or rare by the audit's counts.
- Next: the settings in the private config (done, above); the tool gaps described as general patterns with invented names, so they
  can be built into the stand-in and the validators fixed there (a follow-up prompt).

**Step 3 rerun with the picks saved and the misses classified (2026-11-17, 0.03 USD; picks
kept in `t2t-private/output/pick-eval`).** Same means (0.42, ceiling 0.75). Each reference call
of each run (112), hit or missed, by where it sits in the table:

| Kind of reference call | Hit | Missed |
|---|---|---|
| Not in the 40 rows shown | 0 | 22 |
| Class, glue (made by half the class's tests or more), at the start | 23 | 5 |
| Class, glue, in the middle | 9 | 3 |
| Class, glue, at the end | 10 | 8 |
| Class, specific (fewer than half), at the start / middle / end | 2 / 7 / 2 | 4 / 9 / 0 |
| Folder only | 1 | 7 |

Picked calls the reference doesn't make: 90 (three a run).

- **My explanation was wrong.** I said the picks miss the glue no draft line names. Glue is
  picked 42 times of 58 (72%); specific calls 11 of 24 (46%).
- The misses: 22 are not in the rows at all (the ceiling), 16 glue (half of them at the end,
  where checks sit), 13 specific, 7 from the folder only.
- Read with the review: the table and the score both see calls only, and the references are
  atypical. This doesn't decide anything until the measure is fixed.

**The design review (2026-11-17, `docs/prompt/design-review-prompt.md`, a Sonnet session that read
the tool, the real suite and the private folder; full report in
`t2t-private/output/design-review.md`, names-free reply relayed).** The suite copy it read
has no git history, so Q6 is judgement; Q5 was a subagent's reading, two claims re-checked.

What it says, and what it does to our readings:

1. **The yardstick is not typical.** 11 of the 15 reference tests were parked by a
   ticket-linked skip (about 3% of the suite is). Every golden number so far is measured on
   tests the team wrote and set aside, not on how it usually writes tests.
2. **The helper criterion sees only part of a test.** C2 counts `self` calls. It ignores
   property writes (page fields set by assignment: about two thirds of the biggest area's
   tests), the same-page check, values and equivalent routes. The usage table has the same
   blind spot. So C2, `right-steps`' 0.85, the planner checks and the picking's 0.42 all
   measure the calls only.
3. **Tests are not mostly helper calls.** Of 20 tests read: helper-led 4, page-led 8, mixed 8.
   Setup does a large share of the work in 9, and the data entry steers loops or branches in
   10. The picking prompt said the opposite ("a test is mostly a short sequence of calls, one
   per step"), and the agreed direction assumed it (the human's Q1 answer included).
4. **Placement: the file decides the feature, the folder the base class and data, the class
   is a scaffold variant** (200 files, 471 classes, 65 multi-class files). C1 asks for file
   and class; the class half may be stricter than the team's own unit.
5. **Data: building from the nearest entry holds.** Of 32 blocks in 10 entries, 16 are exact
   copies from the same file, 8 adapted from a same-file neighbour, 4 from another file, 4
   new, none from a helper. Five of the 15 references have no entry.
6. **Patterns in `CLAUDE.md`:** of 18 bullets, 6 hold and 12 hold partly; two parts are
   wrong (import order is almost never alphabetical; "never both `targets` and
   `interactions`" fails in about 3% of entries).
7. **Beliefs behind the tool's misses** (Q5): a test is an edit of a template that must carry
   an entry; only catalog names are allowed; every test must show a check; an "or" in the
   draft becomes two tests; placement by word overlap with no notion of an existing twin.

Its three checks (Q8): run the tool's validators on the real tests (`check-suite`); re-score
the kept runs with a corrected helper and data score; count how many tickets already map to
an existing test through a skip reason.

**Reading.** Method point 5 ("distrust your own measure") applies to the yardstick itself.
Points 1 and 2 mean the numbers that decided today's direction (the agent at 0.69, the
picking at 0.42, the planner's misses) were taken on atypical tests with a score that sees
only calls. They are not thrown away, but no design decision should rest on them until the
measure is fixed. Next, all free or nearly: (a) `check-suite` on the real suite, masked;
(b) C2 extended to property writes and re-scored on the kept runs with `golden-rescore`;
(c) the skip-reason count; (d) with the human, a golden set whose references are typical
tests, not parked ones.

**The three team questions (2026-11-17): the human's first answers, set aside until the
mentor has been asked.** Nothing is built on them yet.
- **Q1: no**, with this meaning: a test made of helper calls, one per step of the scenario
  ("open the page, add a rule, go to a page, do something, check its log"), is what is
  wanted. What is not acceptable is a test that spells out line by line how a page is opened
  or how to browse. So for a new area the helper comes first, in the team's style.
- **Q2: propose.** The tool writes the missing helper as a separate patch, in the test's own
  class, never in the framework. **When a helper close to what is needed already exists, the
  tool proposes a change to it that keeps the existing tests working** (the human's example:
  a new argument with a default, and a branch on it), not a near-copy beside it. Adding
  test B must not break or disturb test A. This widens agent 2, which today may only add
  code: the rule in `CLAUDE.md` ("may add new code, never change existing framework code")
  already allows it for test-side helpers, since they are not framework code, but the
  proposal check has to learn "an existing caller still gets the old behaviour" (every
  existing call stays valid: new parameters have defaults, the default path is unchanged).
- **Q3: guess, flagged**, and a guess must be a value that really exists in the suite, never
  an invented one.

**Cost.** Developed on the stand-in with the fake model, free. The first paid golden run is
asked for when the stand-in checks pass; about two to three times a plain run.

## The agent upper bound, with neighbours (2026-11-17): helper recall 0.69, the tool 0.42 with the right template

The same prompt on the six `g` ids (one Haiku session each, 30 lookups allowed, the place
given, only the reference hidden). Here every reference call is reachable and the class is in
the copy, so C2 means what it says (`.scratch/score_agent.py`). The tool's numbers are its
two runs of the same ticket under `right-template` (placement given there too).

| Pair | Why chosen | Agent C2 | Tool C2 | Agent C3 | Tool C3 | Lookups | Gaps named |
|---|---|---|---|---|---|---|---|
| g04 | the class shows the helper | 0.40 | 0.20 | 1.00 | 1.00 | 13 | 1 |
| g05 | control | 1.00 | 1.00 | 1.00 | 1.00 | 13 | 0 |
| g06 | the helper is elsewhere in the suite | 1.00 | 0.25 | 1.00 | 1.00 | 11 | 0 |
| g10 | no template | 0.40 | 0.00 | 0.17 | 0.11 | 15 | 3 |
| g13 | the backend check dropped | 0.67 | 0.75 | 0.43 | 0.29 | 11 | 1 |
| g15 | the tool takes another route | 0.67 | 0.33 | 1.00 | 1.00 | 14 | 2 |
| mean | | **0.69** | **0.42** | 0.77 | 0.73 | 13 | |

Against today's defaults (`seed-floor`) on the same six the tool has C2 0.40 and C3 0.71.

Against the prediction (2026-11-16): the agent beats the tool's helper recall on at least four
of six: **met, four of six** (g04, g06, g10, g15; g05 ties as the control; g13 is one call
lower).

The reading, with `right-steps` (given the calls, the generator writes them: 0.85):
- **The agent finds the calls**, with 11 to 15 lookups of the 30 allowed. By the table in
  `docs/prompt/agent-upper-bound-prompt.md` this is the first row: generation that chooses members by
  looking them up is worth building. It closes about half of the way from the tool (0.42) to
  the calls given (0.85).
- The data side barely moves (0.77 against 0.73). g10 and g13 stay low for both: lookups
  don't fix data, as the seed checks of 2026-11-16 said.
- **Where the gain sits** (`.scratch/agent_pages.py` on the same outputs): of the reference
  calls the index resolves to a class and member, the agent makes 7 of 12 and the tool 14 of
  24, the same share. The agent's lead is all in the calls the index can't resolve (compared
  as written): g06 4 of 4 against 1 of 4, g04 and g10 one more each. So the agent finds
  members the catalog doesn't know how to type. For the design this cuts both ways: lookups
  reach what the catalog misses, and a plan "checked by code" would have to mark exactly
  these rows `unknown`, not wrong.
- Limits: one session a ticket against a mean of two runs; six tickets chosen by kind of
  miss, not at random; the first prompt kept the draft out of reach (fixed after g05's first
  session; whether g05 was redone is not recorded, and the `a` runs may have been made from
  the ticket alone, which counts against the agent, not for it). A sign strong enough to decide Phase B on, not a number to quote.

## The agent upper bound, no template (2026-11-17): half of what can be reached, where the tool makes almost none

Six sessions on Haiku (a04 a05 a06 a10 a13 a15), one ticket each, 30 lookups allowed, the
place given, every test file of the reference's folder removed
(`docs/prompt/agent-upper-bound-prompt.md`). Scored first with `.scratch/score_agent.py`: helper
recall 0.08, data recall 0.40.

**That first reading was wrong, and so is part of `cold-area`'s.** C2 resolves the new test's
calls through its class. A class written new is not in the index, so nothing resolves and the
recall is 0 whatever the test calls. And most of what the reference calls is not in the copy
at all: its own class's helpers went with the folder. `.scratch/agent_pages.py` (checked on
the stand-in: a new class repeating the reference scores 8 of 8) resolves a new class through
the base it is written with, replaces the reference's own helpers by what they call, and
counts what is reachable in the copy:

| Pair | Reference calls, opened up | Reachable in the copy | Agent makes | Tool makes (2 runs) | Classes shared, agent | Classes shared, tool |
|---|---|---|---|---|---|---|
| a04 | 5 | 4 | 1 | 0, 0 | 1 of 2 | 1, 1 |
| a05 | 4 | 2 | 2 | 0, 0 | 2 of 2 | 0, 0 |
| a06 | 4 | 1 | 0 (no call at all; 2 gaps named) | 0, 0 | 0 of 1 | 0, 0 |
| a10 | 3 | 1 | 0 (no test function parsed; 2 gaps named) | 1, 0 | 0 of 1 | 1, 0 |
| a13 | 6 | 4 | 3 | 0, 0 | 2 of 2 | 1, 0 |
| a15 | 0 | 0 | nothing to measure (3 gaps named) | nothing to measure | | |
| all | 22 | 12 | **6 of 12** | **1 of 24** | 5 of 8 | 4 of 16 |

Data blocks (C3, unchanged measure): agent 0.40, the tool 0.64 on the same six.

Against the prediction (written 2026-11-16): helper recall above 0 on at least four of six:
**not met as written, three of six** (three of the five where anything is reachable). Data
not better than the tool's: **met**.

The reading:
- With lookups, the same model lands on the feature's own classes on three tickets and makes
  half of the reachable calls. The one-shot tool, adapting another area's test, makes 1 of 24.
  That is the difference the direction counts on, on a small sample (12 calls, one session
  each): a sign, not a result.
- **The no-template yardstick measures little.** Only 12 of 22 calls are reachable, and a15
  has none. `cold-area`'s "0.00 on all 30 runs" stays true of the tool (it writes in another
  folder, where its calls do resolve), but half of that zero could not have been anything
  else. With no template, code can count the reachable calls and the classes; whether the
  test is a good one needs a person (columns E and G of the verdict sheet on these outputs).
- Two of six outputs name gaps and write no usable test (a06, a10). By the direction's own
  rule a gap is a valid output, but code can't tell an honest gap from giving up.
- The data side is worse than the tool's, as predicted: there is no entry to copy.

Next: the same prompt with neighbours (the six `g` ids), where every reference call is
reachable and C2 means what it says; and a person's look at two of these six outputs.

## `cold-area` measured (2026-11-16): with the folder's tests gone, the tool adapts a test of another area

15 x 2, Haiku API, 100 calls, $1.16; every test file of the reference's folder removed (42
to 4,098 tests a ticket). All 30 generated. Stopped at 23 runs for the speed work and
resumed, so it holds runs from before and after the speed fixes (they don't change output).

| | C2 mean recall | C3 mean recall | Validators, of generated | Made-up values |
|---|---|---|---|---|
| `seed-floor` (warm) | 0.47 | 0.77 | 30/30 | 87% |
| `cold-class` | 0.38 | 0.65 | 26/26 | 80% |
| `cold-area` | **0.00** | 0.50 | 27/30 | 73% |

**Against the prediction written before the result:** validators "all pass": wrong, 27 of
30. Failed generations "4 to 7": wrong, none. Helpers "0.25 to 0.35": wrong, 0.00 on all 30
runs. Data blocks "0.45 to 0.60": right, 0.50. "The four big-folder tickets fall most":
mostly (g11, g12, g13 at 0.00 on data blocks; g04 stays at 1.00). "More modules than
methods": wrong, 22 methods and 8 modules.

- **Placement (`cold_placement.py`):** all 30 outputs are in **another folder**, 22 as a
  method in another area's class. The tool found the nearest remaining neighbour and adapted
  it, though it belongs to another feature.
- **The zero on helpers is real, not the scorer** (`c2_misses.py`): of 112 missed helpers, 34
  are the reference class's own (gone with its file) and 78 are page members; the new test
  touched the same page or class for only 10 of those 78, and a call of the member was shown
  in the context for 2. The new tests are built on other pages.
- **Only 24 of the 112 are used by any test left in the suite** (`reachable.py`). With the
  folder's tests removed, most of what the reference calls exists only in the framework's
  code, with no test showing its use. That is the no-template case exactly: the knowledge is
  in the framework and today's tool doesn't read it by itself.
- **Data blocks:** 131 missed in 20 runs; a whole seed section 44, expectations 38, custom
  keys 24; six runs have no entry where the reference has one. 105 of the 131 exist in some
  other entry of the suite.
- Read: valid code in the suite's style, for the wrong part of the product. A tool that
  needs a neighbour takes a wrong one when the right one is missing; it does not fall back
  to the framework. This is the baseline for the goal, and it supports the direction in
  `docs/archive/design-direction.md` (compose from the framework) more strongly than anything
  measured before.

## `right-steps` measured (2026-11-16): given the members, the generator writes the test

15 x 2, Haiku API, 65 calls, $0.66. `eval.oracle_template` and `eval.oracle_steps` both on:
the right template, and the calls the reference makes listed in the context (names only, no
order, no arguments). Compared with `right-template`, so the one difference is that the
choice of members is given. 28 of 30 generated: g01 fails on the context budget in both runs
(as before); g02 r2 and g03 r2 timed out and were made again with `--resume`.

| | C1 | C2 pass, of generated | C2 mean recall | C3 pass, of generated | C3 mean recall | Validators, of generated |
|---|---|---|---|---|---|---|
| `right-template` | 83% | 8/27 | 0.56 | 14/27 | 0.75 | 27/27 |
| `right-steps` | 87% | **20/28** | **0.85** | 13/28 | **0.83** | 28/28 |

**Against the prediction written before the run:** "helpers rise to 0.85 or more if the
generator can use a given choice; under about 0.75 it doesn't make the calls even when told":
0.85: right. "Data blocks
rise a little, the expectation section following the check on g13": right (0.75 to 0.83; g13
from 0.29 to 0.86). "g01 fails on the budget again": right.

- **Helpers, per ticket against `right-template`:** better on g03, g04, g08, g09, g10, g13,
  g14, g15; the same on g05, g06, g07, g11, g12 (four of them already at 1.00); worse on
  none. g04 goes from 0.20 to 1.00, g15 from 0.67 and 0.00 to 1.00.
- **What still misses with the calls given:** g09 (0.50) and g10 (0.40, 0.20), where no test
  of the reference's class is left, so its own helpers aren't there to call; g06 (0.25, both
  runs, unchanged: three of its four calls are ones the catalog can't resolve); g14 (0.80).
- **Data blocks** follow the calls where a call implies them (g13, g15, g10 a little) and
  stay where they were otherwise (g12 0.60, g14, g11 one run at 0.00): the seed side is not
  moved by knowing the calls, as the entry check said (60% of an entry is seed).
- **Read: assumption 1 holds.** The writer is not the limit. Told which members a correct
  test calls, with nothing about order or arguments, the same model in the same one shot
  writes them on 20 of 28 runs against 8 of 27. The choice of members is the limit, and the
  remaining misses are members that don't exist where the test is written. So the planning
  step is the part to build, not a new writer; and data needs its own source.
- **Speed, first full run on the faster code, two runs of a ticket together:** 131 minutes
  for 30 runs (146 before). Little gain: a run's own time rose from a median of 216 s to
  367 s, so two calls at once are each slower (and two second runs timed out). The index and
  validation fixes hold; making runs together is not worth it on this account, and
  `eval.golden_parallel` stays at 1.

## Two free checks for the "compose from the framework" direction (2026-11-16)

`.scratch/framework_probe.py <golden.json>` on the warm golden set (`.scratch/framework-probe.log`),
no model call. Both were asked because `cold-area` showed the tool has no way from a draft to
the framework except through a test.

**1. What the reference tests call, and whether a search of the framework finds it.**
- The 15 reference tests make 56 `self` calls in all (1 to 7 each; this is all C2 counts).
  **The catalog resolves 36 of them to a class (64%)**; 20 stay unresolved (all 7 of g01, g07,
  most of g06 and g08): the known limit of static typing on this suite.
- Of the resolved ones most lead into the reference's **own class line** (helpers of the test
  class and its area base). Only **9 framework classes outside that line** are called, over
  7 tickets. So the references mostly work through helpers that live with the tests of the
  area, not through page objects called directly.
- Searching only page objects, classes and helper functions (362 + 3,561 + 36,246 chunks, no
  tests) with the draft's words: of those 9 classes, 4 rank in the top 5, 6 in the top 30,
  1 in the top 200, 2 not at all. A small sample; plain search finds about two in three.

**2. How much of a reference entry the test's calls could tell.** 93 key paths (two levels,
as C3 counts) over the 11 references that have an entry:

| Kind | Paths | Could a plan of calls say it is needed? |
|---|---|---|
| Seed section | 56 (60%) | no: the framework applies whatever is there; nothing in the calls names it |
| Expectation section | 29 (31%) | its presence, when a backend check is planned (the check is called through a helper in 22 of them); its content, no |
| Custom key read by a called helper | 7 | yes |
| Custom key the test reads itself | 1 | only if the plan says so |

Read, and what it changes in `docs/archive/design-direction.md`:
- **Assumption 5 is mostly false as written.** "What the entry must hold follows from the
  calls" covers at most 40% of the paths, and the content of none. Seed data is the largest
  part and has to come from somewhere else: an entry elsewhere in the suite (105 of the 131
  blocks missed in `cold-area` exist in another entry), the draft's preconditions mapped to
  seed sections by the model, or a marked gap. The plan needs `seed` rows that name where
  each section comes from; code can't derive them.
- **A new area has no helper layer.** The references call their own class's helpers more
  than pages. With no test class in the area those helpers don't exist, so a composed test
  either calls the pages directly or the helpers are proposed too (agent 2's kind of output).
  Whether a test written straight on the pages is acceptable is a question for the team.
- **The plan's "every member exists" check has a hole of about a third** on this suite: a
  call the catalog can't resolve can be neither confirmed nor refused. It needs the
  validators' existing third verdict (unknown), shown to the reviewer, not an error.
- The entry point is not the main worry: where a class can be named at all, search over the
  framework finds it about two times in three with the draft's words alone.

**Two more free checks the same evening (`.scratch/seed_and_unresolved.py`,
`.scratch/seed-unresolved.log`).**

*Where seed data could come from.* The references hold 20 seed sections. Does another entry
of the suite hold the same thing?

| Compared as | In the reference's folder | Outside it |
|---|---|---|
| the same value | 9 | 3 |
| the same once text values are blanked | 16 | 4 |
| the same keys two levels down | 17 | 5 |

Every section's *name* exists outside the folder; its *shape* mostly doesn't. So the
neighbours supply about 80% of the seed data and the rest of the suite about 20 to 25%. For a
new area seed data can't be copied: it is specific to the feature, and has to be a marked gap
or a flagged guess (asked of the team as Q3 in `docs/archive/verdict-sheet.md`). The earlier "105 of
131 missed blocks exist elsewhere" counted key paths, not whole sections, and was too kind.

*Why 20 of the references' 56 calls don't resolve to a class.*

| Kind | Calls |
|---|---|
| `self.<attribute>.<method>()`: the attribute resolves, but to a type that is not a class of the suite | 10 |
| a chain whose first step the class line doesn't have (the root attribute is not known to the catalog) | 8 |
| a first step of unknown type | 2 |

None is a deep chain breaking midway. Half are objects that come from outside the suite's
own classes; the other half are roots the catalog doesn't know on that class (all 7 calls of
g01). That second half looks like calibration (declare the attribute and its type in the
private config, as `index.chain_roots` does for the page root), not a limit of static
reading; worth one question to the session that can see the suite.

*The agent upper bound* is ready in two versions (`docs/prompt/agent-upper-bound-prompt.md`): with
neighbours and with the folder's tests removed, scored by `.scratch/score_agent.py`, with its
prediction written in the prompt file.

## Why golden runs were slow, and three fixes (2026-11-16)

The `cold-area` run was stopped by hand at 23 of 30 after five hours (its runs are kept; it
is resumable). The process was not waiting on the model: it used a full CPU core, and single
runs took 17, 41 and 53 minutes. Measured with `.scratch/stage_times.py` (the stages that
make no model call, run again on a kept run and timed; no cost):

| What | Before | After | Cause |
|---|---|---|---|
| Validating one patch into a class with about 840 tests | over 420 s (cut off; the run it came from took 53 min, with one validation per attempt and repair) | 69 s | the class's own members were collected by a walk of the whole class once per test in it; now once per class (`validate/validator.py`, `validate/datause.py`) |
| Indexing a ticket's copy (15 a run, plus the suite) | 97 s every time | 27 s when unchanged | the saved index's file section was found by the text of the next section's key, which also occurs inside the data when the suite's code uses that name, so the section was cut short and never reused; the sections now start with a mark that can't occur in the data (`index/indexer.py`). Every log line "Ignoring unreadable index" was this. |
| A ticket's two runs | one after the other | together, with `T2T_EVAL__GOLDEN_PARALLEL=2` (default 1) | they share the ticket's index and mostly wait on the model; each run has its own staging folder and the usage meter is safe to share (`eval/golden.py`, `llm/meter.py`) |

Each has a test that fails on the old code. None changes what is generated or how it is
scored, so the `cold-area` report holds runs from before and after them. Earlier reports
are unaffected. One golden run of 30 took about two and a half hours before (116 minutes in
the runs, about 30 preparing); the first full run on the new code will show the new time.
Still open on speed: a patch is validated as the whole patched file and the whole unpatched
file on every attempt (the unpatched half could be done once), and reading a class's
references takes 20 s on the largest file.

## Where the work stopped on the old machine (2026-11-05)

Branch `design-step`, last code commit `dbc2970`. Method (`docs/archive/design-step-plan.md`): measure on
the golden set, do error analysis, then change one thing at a time behind a config switch and
judge it on golden runs. No per-run fixing.

The work moved machines after the old machine's podman VM hung during experiment 3c (it ran out
of memory). The three folders were backed up: the repo, the container's tool copy (`ai-prj`), and
the private folder (`t2t-private`: the golden set, frozen drafts, glossary, every report and kept
run). On the new machine the repo is mounted into the container (see
`docs/prompt/new-machine-prompt.md`).

## Baseline-0 (all 15 tickets, 3 runs each, rescored, C6 merged)

| Criterion | pass@1 | pass^k |
|---|---|---|
| C1 placement | 38% | 33% |
| C2 helpers | 11% | 0% |
| C3 data blocks | 36% | 33% |
| C4 no made-up values | 80% | 67% |
| C5 case count | 82% | 73% |
| C6 checks cover the outcome | 28% | 14% |
| C7 validators | 82% | 80% |
| C8 context recall | 62% | 53% |

133 LLM calls, $1.46. Its report is in the private folder's `output/golden/` (label
`baseline-0`); the first check on a new setup is to rescore it and get the same numbers.

Error analysis (by a Claude Code session with `docs/prompt/error-analysis-prompt.md`): placement was the
first failure on 10 tickets; steps or checks dropped on 3; an invented member the validator
didn't flag on 1 (seen in 6 more); no data template on 1 (g08). Placement sub-causes: deployment
gate excluded the class (g09, g13), the kind filter (g05, g08), class chosen by name/word match
(g04, g06, g07, g14, g15), retrieval miss (g01).

## Experiments so far (each a switch in `generate.reuse`, all now `true` in `config.yaml`)

| # | Switch | What it does | Result |
|---|---|---|---|
| 1 | `both_means_unspecified` | a draft's "both" (also its default) flags a deployment-gated class instead of excluding it | fired; not the cause on g13 |
| 1 | `kind_fallback` | no class of the draft's kind in the area: classes of any kind are considered | fired on g05, g08; not enough alone |
| 2 | `classes_from_domain` | every class in the area is scored for a new method, not only those of the 8 closest tests | g05/g13 were "not a candidate" before; now scored, but rank low (g05 21/22) |
| 3 | `template_class_wins` | the closest template's class takes the new method whatever its word-overlap score | g08: decided right, then a later step made it a module (see below) |

Off = baseline-0 behaviour for each. The report's Config block lists all four.

Diagnostics added on the way (no model cost):
- Each run records how placement was decided (`reuse_placement` in `generated.json`), and a C1
  miss in the runs table says why, without names: `area`, `excluded`, `not a candidate`,
  `rank r/n (its match vs the winner's)`, `decided right, output is … in another place`, plus
  where the template was (`template's class` / `template in another class` / `no template in
  the area`).

Bugs found and fixed in `dbc2970`:
- With experiment 1's switch, a gated class holding the closest template raised a KeyError: g09
  and g13 crashed in experiments 2 and 3 (they looked like connection failures).
- Regenerating with proposed members threw away the first pass's reasons, so g08's fallback
  (method → module) didn't say why.

Fixed on the new machine (2026-11-05; not committed, the copy has no git history):
- The catalog's class order (`SymbolCatalog.mro`) walked bases depth-first; it now uses
  Python's C3 order, so in a diamond (`D(B, C)`, both from `A`, only `C` overriding) a lookup
  finds `C`'s member, as Python does, not `A`'s. Where Python would refuse the order, the old
  walk is kept. Found by the research review. It can change member lookups in validation,
  placement and the C2 scorer, so it also lands in experiment 3c. The pre-fix file is kept in
  `.scratch/pre-c3/catalog.py`: if the baseline rescore differs from the table above, rescore
  again with it in place to tell a setup problem from this fix.

Experiment 3c (2026-11-09, one run each, $0.08): g09 and g13 placed right (C1 yes; both
missed in all 3 baseline runs); g08 failed: "no template test with a JSON data entry". Counts
by `.scratch/pair_facts.py`: g08's area keeps no data at all (44 test files, none with a data
file; the reference reads no data). Fixed, not yet measured: a class that keeps no data gives
a template without an entry; the new test reads no data and comes without a data file (the
validation sends back a test that reads data anyway); a method patch then changes only the
code. Tests: `tests/test_dataless.py` on the stand-in's `TestExceptionsWidgets`.
Rerun of g08 with the fix (`exp3c-dataless`, one run, $0.02): generated for the first time
with the switches on, placed right (C1 yes), C3/C4/C5/C7 pass; C2 0.75 with C8 helpers 0.75:
the one helper it missed was not in the context (retrieval).

## Confirm-placement (all 15 tickets, 2 runs each, all switches on, C3 and no-data fixes)

| Criterion | baseline-0 pass@1 | now pass@1 | now pass^k |
|---|---|---|---|
| C1 placement | 38% | **60%** | 60% |
| C2 helpers | 11% | 7% | 7% |
| C3 data blocks | 36% | 33% | 33% |
| C4 no made-up values | 80% | 87% | 87% |
| C5 case count | 82% | 93% | 93% |
| C7 validators | 82% | **67%** | 67% |
| C8 context recall | 62% | 57% | 53% |

97 LLM calls, $0.93 (label `confirm-placement`). pass^k is over 2 runs, baseline-0's over 3:
compare pass@1. Every ticket gave the same C1 in both runs.
- C1: placed right on 9 of 15 (g02, g03, g08–g14). New since baseline: g08, g09, g13, g14.
  The six misses: five are "template in another class" (g01, g04 by 0.31 vs 0.32, g05, g06,
  g15): with `template_class_wins` placement follows the template, so these are template choice
  (retrieval), not the class score. g07 is "not a candidate" even with `classes_from_domain`:
  not yet explained.
- C7 fell (g05, g06, g07, g09, g10 fail in both runs; read with `.scratch/c7_checks.py`, check
  ids and message kinds only):
  - g05, g06, g07 (all method patches into a class): one `ids` error from the first attempt to
    the last, "orphan entries" (g05, g07) and "recorded ids differ" (g06). Our bug: patch
    validation drops findings the unpatched file already had, matching them by message, and
    both messages listed all of the file's ids, which the patch changes. A stale entry already
    in the class's data file became the patch's own error. Fixed: one finding per stale entry,
    the recorded-ids message gives only the differences, and findings match by test too
    (`test_a_problem_the_file_already_had_is_not_reported_as_new`). Rerun `fix-patch-ids`
    (g05–g07 × 2, $0.16): C7 6/6 (was 0/6), 14 calls (no repairs wasted); C1 still no on all
    three (template choice, as expected).
  - g09, g10 (new modules): one "undefined name" left after 3 repairs. Read with
    `.scratch/undefined_names.py` (facts only): a CapWords name defined only in the template's
    own file, in the context, imported nowhere in the suite. Likely cause: `class_scaffold`
    copies the template's class line and imports, but a base class defined in that same file
    has no import to copy. Confirmed: in all four runs it is the base of the new class, a small
    class in the template's file that the template's own class inherits (in g10 its name has
    the test-class prefix, so importing it would collect it twice). Fixed: the scaffold brings
    such bases whole, before the class, and the class shell copies them in code
    (`test_a_base_class_defined_in_the_templates_file_comes_with_the_new_module`). Rerun
    `fix-local-base` (g09, g10 × 2, $0.17): C7 4/4 (was 0/4), C1 still yes; C2 0 with C8
    failing (helpers 0.50 / 0.80, g10 blocks 0.50): retrieval, as in the baseline analysis.
- C2 stays the weakest: C8 passes but C2 fails on g01–g04, g06, g11, g13 ("had it, didn't use
  it": D1/D2's target). C8 misses (retrieval): g08, g09, g10, g12, g14, g15.

## Baseline-1 (2026-11-10: all 15 tickets, 2 runs each, every switch and fix in)

The new yardstick. Compare pass@1 (baseline-0 had 3 runs).

| Criterion | baseline-0 | confirm-placement | baseline-1 pass@1 | baseline-1 pass^k |
|---|---|---|---|---|
| C1 placement | 38% | 60% | 60% | 60% |
| C2 helpers | 11% | 7% | **20%** | 13% |
| C3 data blocks | 36% | 33% | 33% | 33% |
| C4 no made-up values | 80% | 87% | 83% | 80% |
| C5 case count | 82% | 93% | 87% | 87% |
| C7 validators | 82% | 67% | **100%** | 100% |
| C8 context recall | 62% | 57% | 63% | 60% |

70 LLM calls, $0.59 (label `baseline-1`; confirm-placement took 97 calls, $0.93).
- C7: 30/30. Both fixes (patch ids, local base classes) hold on every ticket, and no calls
  go to repairs that can't succeed.
- C1: unchanged and deterministic. The same 9 tickets are placed right, and the same 6
  misses have the same ranks: g07 is "not a candidate", and g01, g04, g05, g06 and g15 are
  "template in another class". This matches the 2026-11-09 read under step 3 below.
- C2: 6/30 (g01 r1, g02 ×2, g05 ×2, g11 r2). It is still the weakest. Where C8 passes and C2
  fails (g01 r2, g03, g04, g06, g11 r1, g13), the model had the helper and didn't use it.
- C3: 10 of 15 fail, and on 7 of them C8's blocks are 1.00 (g02, g03, g05, g09, g11, g12,
  g13). The data blocks were in the context, but the entry left them out. g05 and g11 are at
  0.00, so their entry has none of the reference's paths. That is not yet explained.
- C5 misses: g04 and g13 (both runs). C4 misses: g06 r1, g10, g15.
- C8 misses (retrieval): g08, g09, g10, g12 r1, g14, g15. The same set as before.

## Next steps, in order (2026-11-09, end of day; all pushed up to 68e4545)

1. **baseline-1**: done (above).

**Placement replay (2026-11-10)**: one retrieval per ticket (16 model calls), then the
placement decision in code under six settings. Tickets placed right, of 15:

| Setting | Right | Against base |
|---|---|---|
| base (baseline-1's rules) | 8 | g11 is a miss here and was right in baseline-1: retrieval varies run to run |
| kind as a preference | 5 | lost g09, g10 (a method where a new file was right), g12; gained none |
| class by summed retrieval scores | 6 | lost g08, g12; gained none |
| both | 4 | |
| class of search's best test | 9 | gained g04; lost none |
| best test, with kind as a preference | 7 | lost g09, g10 |

- Kind as a preference and the summed scores were removed from the code: both lost tickets
  and gained none.
- g07 is not a placement problem: no test of its reference class is retrieved, and the class
  keeps no data. It moves to the recall group (g01, g05, g06, g07).
- g04 is the one ticket a placement rule fixes: search ranks a test of the reference class
  first, but 1 of its 179 tests has data, so it couldn't be the template.
- g15 and g11: the reference class's tests are retrieved but rank last (g15: 2/2). No rule
  over retrieval scores fixes that; it is ranking inside retrieval.

**The data rule, tried twice and removed.** "When search's best test has no data, its class
is the template's class" gained g04 and lost g11 (replay 2: base 9, rule 9). Tightened to
"and its class keeps almost no data", it did the same (replay 3: base 8, rule 8): g11's other
class is as dataless as g04's (110 tests, 0 with data, against 179 with 1). Nothing about data
separates the two, so the switch is gone and placement is baseline-1's again.

What the three replays showed:
- Base placed 8, 9 and 8 of 15 right with no change to the code: g11 and g14 flip with the
  retrieval. A placement change worth one ticket can't be told from this noise in a single
  run.
- Every remaining C1 miss is retrieval: the reference class's tests are not retrieved (g01,
  g05, g06, g07) or rank below another class's (g04, g11, g15).
- So baseline-1 stays the yardstick; no baseline-2 for placement. Next is the retrieval
  diagnosis: per miss, where the reference's tests drop out (never found, cut by the top-k or
  the per-file cap, or reranked down), and a retrieval-only score to judge changes on.

**g04 and g15, next facts (2026-11-10).** The replay script now also prints how the template
ranking sees search's best test, the winning template and the reference class's best retrieved
test (component match, kind, action, data, rank), and once, how much of the suite sits in
classes that keep no or almost no data. It saves each retrieval under
`t2t-private/output/placement-replay/`, so only the first run makes model calls and later runs
see the same retrieval (`--fresh` retrieves again). Same command as above.
- g04: if its best test matches component and shape as well as the winning template, and g11's
  doesn't, let tests without data compete in the template ranking. If a large share of the
  suite is in dataless classes, this is worth doing whatever g11 shows.
- g15: if the winning template matched the wanted component and the reference's tests didn't,
  the component points elsewhere (draft or glossary); if neither matched, it is ranking.
- Glossary route: `docs/prompt/glossary-gaps-prompt.md`, for Haiku. An entry lifts a class's tests in
  search, so it can help g15 and the tickets whose tests aren't retrieved. It can't make a
  class without data the template's class, so it doesn't fix g04 (or g06, g07) alone.

**Replay facts (2026-11-10, on saved retrievals).**
- 39% of the suite's tests are in classes that can't supply a template: 215 of 428 classes
  have no data entry (24% of the tests), 4 more have almost none (15%).
- g04 and g11 are mirror images: in g04 search's best test is right and the action-matching
  template is wrong; in g11 the reverse. No ordering of component, action, score and data
  fixes one without breaking the other. No rule for g04.
- The reference class matched the wanted component on 1 ticket of 13. Three causes:
  - **our bug (fixed, not yet measured)**: the template ranking compared a joined marker
    ("a,b") whole; the rest of the tool splits it. g02, g03, g14, g15: all their reference
    tests match once split. `test_a_joined_component_marker_matches_by_each_of_its_values`.
  - vocabulary: g04, g12, g13 have a single-valued marker that isn't the ticket's or the
    draft's component. In g12 and g13 the component matches another class and pulls the
    template there. For Haiku: `docs/prompt/glossary-gaps-prompt.md` (the `markers` field).
  - no marker at all on the reference class: g01, g05, g06, g07, g08. Component can't help.
- Next: the replay with `--fresh` (15 small calls; the saved retrievals hold the old
  templates), to see what the fix does to g15 and that g02, g03, g14 stay.

**Fresh replay after the joined-marker fix (2026-11-10): base 8.** g02, g03, g14 and g15's
reference tests now match the component. No ticket changed because of it: in g14 and g15 a
sibling class matches the same component and wins on action and score. g13 came back and g14
went, as before with no code change: a fresh retrieval is too noisy to credit one ticket to a
change.

What the glossary says for the same tickets:
- g04, g12, g13: a matched, confirmed term has the reference class's marker, and the template
  ranking didn't use it (it takes the ticket's and the draft's words only). Built, off, not yet
  measured: `knowledge.use_in_templates`, the matched terms' markers count as the ticket's
  components (`test_a_matched_terms_marker_counts_as_the_tickets_component_for_the_template`).
  The same marker is also on the class that wins today, so it may tie rather than decide.
- g02, g03, g14, g15: a matched, confirmed term names the reference class itself. Open: does
  a term also name the sibling that wins in g14 and g15? If not, "a class a confirmed term
  names is the template's class" would settle them.
- g01, g05, g07: a term matched, with no markers, classes or folders. g06, g08, g09, g10: none
  matched. These are the glossary's gaps (`docs/prompt/glossary-gaps-prompt.md`).

**Recorded replay (2026-11-10, both columns on the same recorded replies): base 8, with
`knowledge.use_in_templates` 9.** g13 gained (a new module became a method in the reference
class), none lost. g04 and g12 unchanged: the glossary's marker is also on the class that wins
there, so it ties. In g15 the glossary names both the reference class and the sibling that
wins, so "a class the glossary names wins" can't separate them: not built. The switch is on by
default since 2026-11-11.

Glossary updated by Haiku (2026-11-11). Its entries are `proposed`. Many are outside what the
human can judge, so a new Haiku session reviews them: `docs/prompt/glossary-review-prompt.md` (every
field checked again from the suite, unsupported values removed, confirmed entries marked
`reviewed: model <date>`). Then the replay with `--fresh`, then baseline-2 (with `--resume`
available).

**Fresh replay with the updated, reviewed glossary (2026-11-11): 9 of 15 placed right.**
- The glossary now reaches every ticket: a matched term names the reference class on 14 of 15
  (4 before the update).
- Placement didn't move with it (9; the markers switch on or off gives the same 9 now). Right:
  g02, g03, g08–g14. Misses: g01, g04, g05, g06, g07, g15.
- g01, g05, g06, g07: the glossary names the reference class and still none of its tests is
  retrieved. Cause, in `retrieve`: a named class is only lifted in the ranking, so its tests
  must already be found by the ticket's own words; the fallback search in the glossary's words
  runs only when no named place has any hit, so with several matched terms one term's hit
  keeps another term's class out. Built, off, not yet measured:
  `knowledge.search_named_classes` (each named class without a test among the results is
  searched itself: its `named_class_tests` closest tests join, for at most
  `named_classes_max` classes).
  `test_a_class_the_glossary_names_is_searched_when_the_tickets_words_miss_it`.
- g04 and g15: the glossary names both the reference class and the class that wins; unchanged.

**`search_named_classes` measured (free replay): 9 against 9, stays off.** It got one more
reference test retrieved (g05), none for g01, g06, g07 (their added tests rank below the top
10), and it pushed g12's reference tests down. No placement change.

**Built, off, not yet measured: `generate.reuse.glossary_class_wins`.** The retrieval route
keeps running into the template step (tests must be found, rank high, and have data). The
glossary is a shorter route: when the confirmed terms a ticket matched name exactly one class
in the chosen area, that class holds the template and takes the method, whatever search ranked
first and whatever kind the draft guessed (flagged for the reviewer when the kind differs). A
class without data uses the no-data path. Several named classes, or a term nobody confirmed,
change nothing. `test_the_one_class_a_confirmed_glossary_term_names_takes_the_method`.
Expected from the facts: g06 and g07 (one named class each, not today's winner); g05 and g01
depend on how many classes their terms name in the area; g04 and g15 name two and won't move.

**`glossary_class_wins` measured (free replay): 9 against 9, stays off.** It gained g07 (the
only class the terms name; an API class under a UI draft) and lost g12: there the one class a
confirmed term names in the area is not the reference class. Where exactly one class is named
and the reference class still has tests (g07, g08, g11, g12, g13), the glossary is right on 4
of 5 and today's placement on 4 of 5: the rule is as good as the glossary's entry, no better.
g06 names two classes, g01's naming term is only proposed: unchanged. Worth a person's look:
g12's entry (is that class a second valid home, or a wrong entry?).

**Where placement stands (2026-11-11).** 9 of 15 on the recorded replies, after seven rules
tried: each one traded a ticket for another. With 15 tickets and one ticket of run-to-run
noise, placement can't be tuned further on this set. Kept from the work: the joined-marker fix,
`knowledge.use_in_templates` (on), the updated and reviewed glossary, checkpoints and
`--resume`, the kept retrievals, the replay with recorded replies. Off: `search_named_classes`,
`glossary_class_wins`.

Next: **baseline-2** (all 15 × 2, `--resume` if it stops). The replay only sees placement;
the new glossary also feeds the draft, search and the generation context, so C2, C3 and C8 may
have moved. Then the weakest criteria: C2 (20%) and C3 (33%), both far below C1 (60%).

### Baseline-2 (2026-11-11: all 15 × 2, updated and reviewed glossary, `use_in_templates` on)

| Criterion | baseline-1 pass@1 | baseline-2 pass@1 | baseline-2 pass^k |
|---|---|---|---|
| C1 placement | 60% | 53% | 47% |
| C2 helpers | 20% | 17% | 13% |
| C3 data blocks | 33% | 40% | 33% |
| C4 no made-up values | 83% | 83% | 80% |
| C5 case count | 87% | 87% | 80% |
| C7 validators | 100% | 97% | 93% |
| C8 context recall | 63% | 63% | 53% |

69 LLM calls, $0.70 (label `baseline-2`). **Nothing moved beyond noise**: one run is 3 points,
and every difference is one or two runs.
- One failed run, g06 r1: the model's code didn't parse on all 3 attempts. g06 r2 generated,
  so chance. It costs every criterion one run; `--resume` makes it again.
- C1: 16/30. The same 6 tickets miss in both runs (g01, g04, g05, g06, g07, g15). g11 and g14
  are right in one run and wrong in the other: the run-to-run retrieval noise the replay
  showed. The glossary work didn't lift placement in a full run, as the replays said.
- C2: 5/30 (g02 ×2, g05 ×2, g07 r2). Of the 24 misses, 16 had every reference helper in the
  context (C8 helpers 1.00): the model had them and didn't call them. Generation, not search.
- C3: 12/30. g05 now passes (was 0.00). Of the 17 misses, 11 had every block in the context
  (g02, g03 r2, g09, g11, g12, g13); 6 lacked some (g10, g14, g15). g11 is still at 0.00.
- C4 misses: g10, g15. C5 misses: g04 r1, g13.
- C8 misses: g08, g09 r2, g10, g12 r2, g14, g15. The same tickets as baseline-1.

`--resume` made g06 r1 again and it failed the same way ($0.73 in all), so g06 failed 2 of 3
generations: more than chance. Its parse error's message is printed by the script below.

First step on C2, free: `.scratch/c2_misses.py <golden.json> <report.json>` counts, per
missing helper and without names, whether it was in the context, whether the template calls
it, whether another test of the output's class calls it, whether the new test used another
member of the same page, whether it was inlined, and whether it is out of reach (a method of
the reference class, output in another class). It also counts how many of the new test's calls
its template makes. Reading: mostly "template doesn't call it" and "calls all in the template"
means the model copies the template's steps, which D1 (a step plan from a menu) targets;
"in the context, same page used" means it picked the wrong member, which D2 (contract cards)
targets; "out of reach" is placement, not generation.

**First run of the script (baseline-2, 24 runs missing C2, 51 missing helpers):**
- Inlined: 0 of 51. The trial's "helper body copied" failure isn't what C2 catches now.
- Out of reach (a reference-class method, output elsewhere): 10, all g14 r2 and g15.
  Placement, not generation.
- The template calls it: 8 of 51 (g03, g13, one each in g04 r1 and g09 r1). The other 43 are
  steps the template doesn't have. Where the template's calls could be read, the new test
  mostly repeats them (g03 3 of 3, g04 5 of 6, g13 5 of 8).
- Same page or class used, other member: 20. Page or class not touched at all: 31.
- 10 of the 24 runs miss by one helper (g01, g03, g07 r1, g08 r2, g11, g12).
- Name in the context: 43 of 51, but this is C8's test, and C8 only asks whether the word
  occurs anywhere in the context. A common member name passes even when it is another page's.
  So "had it, didn't use it" is weaker evidence than it looked.
- Not trusted yet: 11 runs show a template with 0 `self` calls, and several new tests make 1
  or 2. Either those tests work through calls C2 doesn't count (locals, constructors, module
  functions) or the template wasn't read.

The script now also counts `shown` (a chunk in the context calls that member on that page),
`def` (its definition is in the context), `common` / `rare` (how many of the reference
class's other tests call it), and all calls next to `self` calls. That run decides: mostly
not shown and not defined means the generator never saw the member as a choice (a member
menu for the pages in play); shown but unused means it needs to know what the member does
(D2) or be made to map each step to a member (D1).

**Second run (the sharper counts), of the 51 missing helpers:**
- Shown in a call by some chunk in the context: 25. Not shown anywhere: 26. Its definition
  in the context: 2 (undercounted for base-class helpers, whose chunk is the class header).
- No other test of the reference class calls it (`rare`): 27, of which 14 are g09 and g10,
  whose reference class has no other test. At least half call it (`common`): 13, of which 7
  are out of reach (g14 r2, g15).
- The new tests are not thin: 3 to 19 calls in all each. C2 counts `self` calls only.
- Still open: 13 runs show a template with no calls at all, so the template's code wasn't
  read by the script there. "Follows the template" holds only where it was read.

Reading, corrected: about half of the misses were never an option the generator could see in
use, so "the model had it and didn't use it" (from C8) was too strong, and for C2 the context
is part of the problem. The context shows the calls the template and the similar tests make;
a step none of them has is at most a name in the chain list.

**Built, off by default: `generate.context_member_cards`** (`generate/members.py`, D2 in its
smallest form). One line per member the new test can call: the non-test methods of the
template's class and its in-repo bases, and the members of the pages the template, the
examples and the class's other tests reach. Each line has the call, whether it is an action
or a value, its parameters, its owner, the first sentence of its docstring, and "returns a
value" / "asserts" from its body. The draft's words rank them; `member_cards_max` (60) caps
them; a shared base page's members come once, last. The piece sits before the base classes
and examples, so the budget keeps it. No prompt change, no LLM call.
`test_member_cards_list_what_the_test_can_call_beyond_the_template`.
To measure: `T2T_GENERATE__CONTEXT_MEMBER_CARDS=true` on a golden run, against baseline-2
(C2 first; C7 and C4 must not fall). It can't reach the 10 out-of-reach misses or a member of
a page no test of the class touches.

**Measured (2026-11-11, label `member-cards`, 15 × 2, 71 calls, $0.61): no gain. The switch
stays off.**

| Criterion | baseline-2 pass@1 | member-cards pass@1 | member-cards pass^k |
|---|---|---|---|
| C1 placement | 53% | 53% | 47% |
| C2 helpers | 17% | 20% | 20% |
| C3 data blocks | 40% | 43% | 40% |
| C4 no made-up values | 83% | 90% | 80% |
| C5 case count | 87% | 87% | 87% |
| C7 validators | 97% | 97% | 93% |
| C8 context recall | 63% | 63% | 60% |

- Every difference is one or two runs. All 30 runs generated (g06 r1 too, this time).
- C2: 6/30 (g02 ×2, g05 ×2, g12 ×2) against 5/30. g12 gained both runs; g07 r2 passed in
  baseline-2 and both g07 runs are at 0.00 now. One ticket for another: not a gain.
- C8's helper recall didn't rise on the tickets that lacked a helper's name (g08 0.75, g09
  0.50, g10 0.80, g14 0.80). The cards' text is in the context C8 reads, so on those tickets
  the cards did not list the missing helper: it is outside the template class's lineage and
  the pages its tests reach, or past the cap of 60.
- On the other tickets the name was already in the context and the helper is still not
  called. So listing what can be called is not enough by itself.
- Not yet known: whether fewer helpers are missed per run (51 in baseline-2). The script
  counts it for free on this run's report.
- The count, read with the script: **54 helpers missed over 24 runs, against 51 over 24 in
  baseline-2** (which also had one failed run). No drop. Name in the context 46 of 54, shown
  in a call 26, inlined 0, out of reach 10, the template calls it 5, rare 31. The same
  picture as before the cards.
- So the generator doesn't pick a member because it is listed. The switch stays off; the
  code is kept only as the menu for D1 (each draft step mapped to a member before the code
  is written) and is removed if D1 doesn't use it.

**Built, off by default: `generate.step_plan`** (`generate/plan.py`, prompt `step_plan_v1`;
D1 in its smallest form). One LLM call before generation, on the generate step's model: the
draft's lines (preconditions, steps, expected outcome; labels S1...) and the member cards
(labels M1..., the same ranked and capped list) go to the model, and it answers with labels
only, at most 3 members a line, none when no member clearly does the line. Code drops any
label that wasn't shown. The result is a context piece, "Step plan", with the chosen cards
under each step, placed where the cards go (before the base classes and examples). The
generator still writes the code; the generate prompt is unchanged. A plan that can't be read
means no plan, and its calls are counted. It works without `context_member_cards` (the cards
are its menu either way). `test_step_plan_puts_the_member_for_each_step_into_the_context`.
- Not in this version: code writing the calls from the plan, and a check that the generated
  test calls what was planned. Both wait for a run that shows the plan helps.
- It can't choose a member the cards don't list (g08, g09, g10, g14 above) and can't fix the
  10 out-of-reach misses.
- To measure: `T2T_GENERATE__STEP_PLAN=true` on a golden run, label `step-plan`, against
  baseline-2: C2 and the missed-helper count (51) first; C7 and C4 must not fall. About 30
  more Haiku API calls, so about $0.75.

**Measured (2026-11-12, label `step-plan`, 15 × 2, 108 calls, $0.87): no gain. Off.**

| Criterion | baseline-2 | member-cards | step-plan |
|---|---|---|---|
| C1 | 53% | 53% | 57% |
| C2 | 17% | 20% | 17% |
| C3 | 40% | 43% | 43% |
| C4 | 83% | 90% | 87% |
| C5 | 87% | 87% | 83% |
| C7 | 97% | 97% | 97% |
| C8 | 63% | 63% | 70% |

- C2: 5 of 30 again. g01 r2 gained; g05 lost both runs (it passed in baseline-2 and in
  member-cards). One ticket for another.
- C8's rise is not a gain: the plan's text is in the context C8 reads, so it adds names.
- g15 r2 failed (the code didn't parse, 3 attempts), as g06 did before.
- Reading: neither listing the members nor having a model pick one per step makes the
  generator call them.
- Missed helpers (script): 54 over 24 runs (baseline-2 51, member-cards 54). The new tests
  make more `self` calls (123 against 91 in member-cards) and follow the template less (25
  against 29), and use another member of the right page more often (26 against 20). So the
  plan changes what is called, but not into the reference's helpers: more calls, not the
  right ones.
- D1 is paused (the human's call); C3 is next.

### C3: what the misses are (2026-11-12, free, on the `step-plan` report)

`.scratch/c3_misses.py <golden.json> <report.json>` counts, per reference block (key path two
levels deep, as C3 scores it) the new entries lack: whether the base entry has it, whether
the model kept its section (`copy_sections`), whether a "removed unread" note names it,
whether another entry of the template's class has it, whether its whole section is absent,
and whether the new code mentions the key. `.scratch/c3_noentry.py` says, for runs with no
new entry, how many entries and plans there are.

16 runs miss C3 (13 pass, 1 failed): 88 missing paths.
- **Whole section absent: 70 of 88.** Rarely a key inside a kept section.
- **The base entry had it: 48. Another entry of the class had it: 56.** Neither: 32 (g10 20,
  g14 9 of which 6 out of reach, g15 2 out of reach).
- **No entry at all, 26 paths (g09 ×2, g11 ×2):** the model returned no entry plan (0
  plans), though the template has data and a base entry was chosen. g11 is a new method in
  an existing class. The new test then reads no data, which the rules allow, so nothing
  stops it.
- **Sections not kept, about 13 (g12, g13):** entries exist, but the model kept none or few
  of the base's sections (g13: 2 entries, 2 paths in all).
- **Section kept, a key in it missing: g02, g03, part of g10.** The stripper's notes never
  name them (0), so either the model's `delete` changes took them or the notes aren't in
  `generated.notes`. Not settled.
- The new code mentions the missing key in 7 of 88.

Reading: C3 is mostly the model choosing to carry less data than the reference (no entry,
or sections dropped), with the blocks right there in the base or a sibling. Not retrieval.
Candidate change, one switch: when the template's class keeps data and the model returns no
entry for the new test, or drops a seed section every entry of the class has, code puts the
base's section back (the framework consumes seed sections, so they aren't "unread"). To check
first, free: which sections the 13 dropped ones are (seed or expectation), and whether the
`delete` changes explain g02/g03.

**The kinds (`.scratch/c3_kinds.py <report.json>`, no index, counts only), of the 88:**

| | whole section missing | a key inside a kept section |
|---|---|---|
| seed (`settings`, `policy`, `tenants`, ...) | 38 (g09, g10, g11, g12) | 7 (g02, g03, g12) |
| expectation (`targets`, `interactions`) | 14 (g09, g13) | 11 (g10, g14, g15) |
| other (keys the test body reads) | 18 (g09-g14) | 0 |

- The model's plan left the section out of `copy_sections` for 73 of 88.
- g02 and g03 are settled: the model's own `delete` changes removed those keys (5 of 5).
  The stripper removed nothing.
- So a seed-section floor reaches at most 38 paths, and passes a ticket only where nothing
  else is missing: likely g12 alone (g09 also lacks an expectation and custom keys, g11 a
  custom key, g10 has blocks no entry holds). C3 recall would rise more than its pass rate.
- An expectation section can't be put back by code unless the test calls its helper, and the
  custom keys only matter if the code reads them. Both are the model's choice of what the test
  does, the same as C2.

**Built, off by default: `generate.seed_floor`** (`generator.seed_floor`). After an entry is
built from the model's plan, code adds every seed section (`data.seed_sections`) the base entry
has and the new entry lacks, relabelled like a copied section, with a note. Seed sections are
applied by the framework, so the stripper never removes them.
`test_seed_floor_keeps_the_base_seed_sections_the_model_left_out`.
- A first version also gave an entry to a test the model left without one. That can't
  happen: the response check already refuses a test that reads data and has no entry. So
  g09 and g11's new tests read no data at all, and the floor doesn't reach them (26 paths).
  Removed.
- Reach: the seed sections dropped from existing entries, about 12 paths (g10, g12). Expected
  gain: C3 recall on g10 and g12; a pass likely on g12 only. Watch C4 (a copied section
  carries the base's values) and C7.
- To measure: `T2T_GENERATE__SEED_FLOOR=true`, label `seed-floor`, against baseline-2.
- **Measured (label `seed-floor`, 28 of 30 generated, 2 CLI timeouts (cause not known),
  $0.73): no gain. Off.** C3 40% (baseline-2 40%); recall rose where it reaches (g12 0.40 ->
  0.60, g10 r2 0.17 -> 0.33) but no ticket passed because of it. C4 80% (g06 ×2, g10 r2, g15
  r2), C7 93% (the two failed runs): within noise. To resume after A1.
- Resumed (both runs generated, $0.81 in all): C1 60%, C2 20%, C3 43%, C4 87%, C5 93%, C7
  100%, C8 63%. C3 is 13/30 against 12/30: one run, noise.
- **Re-judged by the keep rule (CLAUDE.md, method point 4): on by default since 2026-11-12.**
  C3 recall per ticket against baseline-2: better in g11, g12, g14 (not worse in either run),
  worse in none; mean recall 0.77, the highest of the five full runs (others 0.66-0.71).

### Earlier verdicts re-judged by the keep rule (2026-11-12)

Per ticket, a ticket counts as better (worse) when neither run is worse (better) and the sum
moved. The seed floor acts after the model's reply, so it can't change C2: its C2 column is
pure run-to-run noise, and it is large: **4 tickets better and 4 worse with nothing changed.**

| Switch | Judged on | Better | Worse | Verdict |
|---|---|---|---|---|
| `seed_floor` (C3) | full run | g11, g12, g14 | none | on |
| `context_member_cards` (C2) | full run | g12, g13 | g01, g04, g07 | off: inside the noise above; the missed-helper count didn't drop (54 vs 51) |
| `step_plan` (C2) | full run | g12, g13 | g04, g05, g07, g08 | off: same |
| `kind_as_preference` (C1) | replay, recorded replies | none | 3 tickets | removed: a firm loss |
| summed retrieval scores (`class_from_retrieval`) (C1) | replay | none | 2 tickets | removed: a firm loss |
| `dataless_hit_class` (C1) | replay | g04 | g11 | removed: a firm loss, in both forms |
| `search_named_classes` (C1) | replay | none | none (g12's reference ranked lower) | off: no effect |
| `glossary_class_wins` (C1) | replay | g07 | g12 | off, **but open**: g12's loss may be a wrong glossary entry. If a person finds the entry wrong (or that class a second valid home), it is a gain with no loss and goes on. |

The placement replays reuse recorded model replies, so there is no run-to-run noise in them:
their losses are real, and the old verdicts stand. Member cards and the step plan were judged
on full runs, where the per-ticket noise on C2 is as large as their effect; they are not shown
harmful, but not shown useful either, and the missed-helper counts (a more direct measure)
didn't move. They stay off; a fair re-test would take two more full runs each.

## A new plan (2026-11-12): fix the yardstick before more changes

Ten changes since baseline-1 (seven placement rules, the glossary, member cards, the step
plan) moved nothing beyond noise. Three things in how we measure and choose:
1. C2 and C3 ask for the one reference test exactly, and part of it looked new to the suite
   (31 of 54 missed helpers are called by no other test of its class; 32 of 88 missed blocks
   are in no entry of the class). A1 below shows that reading was wrong: most of it is used
   elsewhere in the suite.
2. C6 (is the draft useful to a QE) has never been filled, so every choice was made on proxies.
3. The upper bound (plan step 5: a stronger generator) was never run, so we don't know whether
   the ceiling is the model or the pipeline.

Plan: **A** fix the yardstick (free): A1 score C2/C3 against what was reachable, A2 recall
means next to pass rates, A3 the parse failures. **B** two diagnostic runs: B1 Sonnet API
generates (everything else unchanged), B2 the reference class's nearest test given as the
template (D6 as an oracle; needs a switch). **C** the human judges 15 outputs (keep / small
edit / rewrite). **D** then decide: D6, a stronger generation model if B1 shows the model matters, D3/D4 (gaps and
warnings to the reviewer); D1 in full parked; member cards and the step plan removed unless
reused; no more placement rules.

**A2 (`.scratch/reachable.py <report.json> --means-only`):** the recall means are as flat as
the pass rates, so nothing moved under the 1.0 bar either.

| Report | C2 pass | C2 mean recall | C3 pass | C3 mean recall |
|---|---|---|---|---|
| baseline-1 | 6/30 | 0.45 | 10/30 | 0.66 |
| baseline-2 | 5/30 | 0.47 | 12/30 | 0.71 |
| member-cards | 6/30 | 0.49 | 13/30 | 0.70 |
| step-plan | 5/30 | 0.48 | 13/30 | 0.67 |

**A1 (`.scratch/reachable.py <report.json>`, on baseline-2): the ceiling is high, and my
reading in point 1 above was wrong.** "Reachable" here is broad: another test anywhere in the
suite the run saw calls the helper, or an entry anywhere has the key path.
- C2: 36 of the 51 missed helpers are reachable. Pass against the reachable part: 9/29
  (exact: 5/30).
- C3: 71 of the 79 missed blocks are reachable. Pass against the reachable part: 12/29, the
  same as exact.
- So "rare in the reference's class" did not mean "new to the suite": most of what the
  generator misses is used somewhere else in the suite. Only a small part is out of reach.
  The gap is real, not an artifact of the exact match. (Upper bound: being somewhere in
  thousands of tests is not the same as being findable.)

**A3:** all three parse failures (g06 ×2, g15 r2) are "syntax error near line 1" from the
tree-sitter check. Not modern syntax tree-sitter lacks (nested f-string quotes, `match`,
`type`, `except*` all parse). The model's raw reply isn't kept, so the cause (a fence, escaped
newlines, prose before the code) needs one `--debug-log` run of g06 and a masked look at the
code's first line. Open.

**B1 needs no yaml change:** `-e 'T2T_LLM__CLAUDE_CODE_CLI__STEP_MODELS={"generate":"claude-sonnet-5-5"}'`
moves only the generate step (and repair, which reuses its request) to Sonnet; every other
step stays on Haiku (`.scratch/models_per_step.py` prints the model per step).

**B1 measured (2026-11-13, label `sonnet-generate`, 15 × 2, 69 calls, $8.05): a stronger
model writing the code does not help.** Same settings as the `seed-floor` run (Haiku API
generating, $0.81); only the generate model differs (the report's config shows it). The run
was cut at 7 of 30 by a machine shutdown and finished with `--resume`; all 30 generated.

| | C1 | C2 | C3 | C4 | C5 | C7 | C8 | C2 mean recall | C3 mean recall |
|---|---|---|---|---|---|---|---|---|---|
| `seed-floor` (Haiku API) | 60% | 20% | 43% | 87% | 93% | 100% | 63% | 0.47 | 0.77 |
| `sonnet-generate` | 57% | 13% | 40% | 83% | 93% | 100% | 70% | 0.40 | 0.74 |

Per ticket, by the keep rule: on C2 no ticket is better in both runs and one is worse in
both (g06, 0.25 to 0.00); on C3 none is better in both and one is worse in both (g14, with
its placement also lost in one run). Nine tickets have the same C2 recall in both runs under
either model, and the tickets at 0.00 (g07, g09, g10, g15) stay at 0.00. So the misses are
not the generating model's weakness: with the same context, a stronger model leaves out the
same helpers and blocks. What the model is given (the template and the examples) decides
it. **A stronger model for generation is dropped**; it costs ten times as much for
nothing. (An earlier note here called this D5; in the plan D5 is sample-and-select, which this
run doesn't test, though nine tickets scoring the same in every run under both models
suggests picking among samples has little to choose from.) B2 (the reference class's nearest test given as the template) is the next
diagnostic. Both g06 runs generated here, so the parse failure (A3) didn't show under
Sonnet. Compared with `.scratch/cmp_logs.py <log A> <log B>` (from the two run logs).

**B2 built (2026-11-13): `eval.oracle_template`, off.** A diagnostic for golden runs only.
After search, the nearest remaining test of the reference's class goes first among the
templates (a test with data before one without, then the most words shared with the draft,
then the search score); with `template_class_wins` the class then follows it. A class with
no test left pins nothing, and each run's progress line says `template pinned: yes` or
`no test left in the class`. It doesn't force the area: where the area choice leaves the
reference's file out, placement can still miss, and the placement column will show it. It
measures what the right template alone gains on helpers called and data blocks present, which
is also what "the QE names the nearest test" (D6) could gain at most. Turned on for one run
with `-e T2T_EVAL__ORACLE_TEMPLATE=true`; compare against `seed-floor`. Not run yet.

**B2 measured (2026-11-16, label `right-template`, 15 × 2, Haiku API, 69 calls, $0.63): the
right template fixes placement, lifts helpers a little, and does nothing for data blocks.**
The run was cut at 21 of 30 by a machine shutdown and finished with `--resume`.

| | C1 | C2 | C3 | C4 | C5 | C7 | C8 | C2 mean recall | C3 mean recall |
|---|---|---|---|---|---|---|---|---|---|
| `seed-floor` | 60% | 20% | 43% | 87% | 93% | 100% | 63% | 0.47 | 0.77 |
| `right-template` | 83% | 27% | 47% | 83% | 83% | 90% | 63% | 0.56 | 0.75 |

- 27 of 30 generated. **g01 failed both runs on the context budget** (the pinned template
  makes the required context about 22,000 tokens against the 16,000 limit), and g11 r2
  failed; none on a model call. Failed runs count as misses in the pass rates, which is why
  C5 and C7 look lower. The template was pinned in 24 runs; g09 and g10 have no test left in
  the reference's class, so they ran as usual.
- **Placement:** g04, g05, g06, g15 now right in both runs (wrong in both before); g07 still
  "not a candidate" (the draft's kind filters its class out); g11 lost one run to the
  failure. 25 of the 27 generated runs are placed right.
- **Helpers called, per ticket:** better in both runs g07 (0.00 to 1.00); better in part g12,
  g15, g03; worse in both g04 (0.40 to 0.20, now in the right class); the rest the same.
  g09, g10 stay at 0.00 (not pinned), g06 at 0.25 and g14 at 0.60 with the right template.
- **Data blocks, per ticket:** g15 better in both (0.80 to 1.00), g14 worse in both (0.79 to
  0.71); g13 0.29, g12 0.60, g11 0.00 unchanged with the right template.

Read: naming the nearest test (D6) is worth about four tickets of placement, which no
placement rule reached, and a small gain on helpers. It is not the answer to the helper and
data-block misses: with the right class and its nearest test as the template, mean helper
recall is 0.56 and data-block recall is unchanged. Those misses are things the nearest test
doesn't have either (steps and sections the new test needs from elsewhere), which matches
the earlier finding that most missed helpers are steps the template lacks. D6 is worth
building for placement. Its cost to guard: a large named template can overflow the context
budget (g01), so the pinned path needs the template trimmed or the budget raised for it.

**What is still missed with the right template (2026-11-16, free: `c2_misses.py`,
`c3_misses.py`, `reachable.py` on the `right-template` report; masked logs in
`.scratch/rt-*.log`).** 27 generated runs, placed right in all the runs the scripts list.

| Where the missed item exists | Helpers (47, in 19 runs) | Data blocks (69, in 13 runs) |
|---|---|---|
| In the output's own class (the template calls it or another test does; the base entry or a sibling entry has it) | 20 (g02, g03, g04, g13, g15) | 41 |
| Only elsewhere in the suite | 13 (g06, g08, g09, g10, g14) | 20 (mostly g10) |
| Nowhere else in the suite | 14 | 8 (g14 6, g10 2) |

- Helpers: 10 of the 20 are called by the template itself. g02 r2 dropped all three its
  template calls and shares none of its calls with it. Inlined: 0.
- Blocks: a whole section absent for 50 of 69; the base entry had 31. g11 r1 has no entry and
  g13 has 2 paths, with the blocks in the base entry.
- Read: about half of what is missed was in the class the tool wrote into and was left out
  (generation); about a quarter is in the suite outside the class (the fixed context doesn't
  reach it); about a fifth is used by nothing else in the suite (the author's choice or
  added with the reference: no pipeline produces it, it should be a marked gap).
- Suspected cause for the blocks, not yet checked: `generate_v6` tells the model to leave out
  what the scenario doesn't read ("leave out everything else", "seed only what the scenario
  reads", "delete sub-keys"), a rule decided on the stand-in. If the real suite's entries
  commonly carry sections their test doesn't read, the rule is wrong for it. Free check: count
  entries with sections the test never reads. For the helpers no cause yet; whether the
  draft has a step for each dropped helper is in the derivability audit.

**The suspicion above checked on the kinds (2026-11-16, `c3_kinds.py` on the
`right-template` report, `.scratch/rt-c3-kinds.log`): mostly wrong.** Of the 69 missed
blocks:

| Kind | Count | Where | What it is |
|---|---|---|---|
| Expectation section absent | 22 | g10, g13 | the new test calls no backend check, so no section |
| Seed section absent | 13 | g10 r1, g11 r1 | the new test has no entry at all (it reads no data) |
| Custom key absent | 15 | g09, g10, g11, g13, g14 | a value the reference reads from data; the new test keeps it in code or doesn't use it |
| A key inside a kept seed section | 16 | g02, g09, g10 r2, g12, g14 | 6 removed by the model's own delete changes |
| A key inside a kept expectation | 3 | g02, g09 | |

So 50 of 69 follow from what the new test does (no data read, no backend check, values in
code), the same choice as the helpers, not from stripping. Only the 16 keys inside kept seed
sections fit the "leave out what isn't read" rule, and 6 of them are the model's deletes. The
suite-wide count of unread sections is not needed. A possible small switch, not built: no
delete changes inside a copied seed section (the seed floor for sub-keys).

**The derivability audit (2026-11-16, by Haiku with `docs/prompt/derivability-audit-prompt.md`,
against `seed-floor`; a model's judgement, not yet spot-checked by a person).** Where a
writer who had not seen the reference could have learned each thing it does; "missed" = the
tool lacked it in every generated `seed-floor` run.

| | ticket | draft only | class habit | findable in the suite | outside |
|---|---|---|---|---|---|
| Reference helpers (89) | 48 | 3 | 17 | 12 | 9 |
| Reference data blocks (97) | 48 | 3 | 30 | 10 | 6 |
| Missed helpers (24) | 11 | 1 | 4 | 3 | 5 |
| Missed data blocks (28) | 7 | 3 | 9 | 3 | 6 |

- The class is clear from the ticket and draft on 5 of 15 (g02, g09, g10, g12, g14). Haiku
  hesitated between "findable" and "outside" on 6 items.
- Only about one item in ten of a reference test comes from outside the ticket and the
  suite (9 of 89 helpers, 6 of 97 blocks), and it sits in few tickets (g10 has 10 of the 15,
  then g09, g14, g11). Those are missed almost always (11 of 15), as they must be.
- The rest is missed at about the same rate whatever its source: ticket 23% of helpers and
  15% of blocks, class habit 24% and 30%, findable 25% and 30%. Nearly half of the helpers
  missed every time (11 of 24) are for something the ticket states.
- Read: the tickets are not the main limit on helpers and data blocks; they are the limit on
  placement (10 of 15 don't say which class, which fits the right-template result: D6). With
  the scripts above, three counts now agree that most of the gap is the pipeline not using
  what the ticket and the class give it.
- A limit of the audit as written: the bins take the first that fits, so "ticket" doesn't say
  whether the frozen draft kept the item. Follow-up question for Haiku, at the end of the
  prompt file: of the missed items in the ticket bin, how many does the draft state.

**Follow-up answered (2026-11-16, Haiku): the drafts kept them.** Of the 11 helpers missed
every time that the ticket states, the draft states 9 and partly states 2; of the 7 blocks, 4
and 3. None is absent from the draft. So the draft step is not where these are lost: the
generator had the step in the draft and did not call the member that does it. (18 items, a
model's judgement.) Still open, and it decides whether this is a real omission or the
yardstick: did the new test do that step another way (an equivalent member), do it wrongly,
or not at all. Second follow-up at the end of the prompt file.

**Follow-up 2 answered (2026-11-16, Haiku): for the helpers, mostly another route, never
skipped.** What run 1's test did for the draft line of each of those 18 items:

| | same effect, another member or block | weaker | absent |
|---|---|---|---|
| Helpers (11) | 7 | 4 | 0 |
| Data blocks (7) | 1 | 4 | 2 |

- Helpers: no stated step is skipped. In 7 of 11 the test does it through a member Haiku
  judges equivalent, and C2 counts that as a miss. So on the steps a ticket states, C2
  overstates the gap; the real loss there is the 4 "weaker" ones. Whether "same effect,
  another member" is acceptable is the team's call (the goal is the suite's and the team's
  way, so the preferred helper may matter): a person's verdict, not Haiku's.
- Data blocks: 6 of 7 are weaker or absent. The data side is a real loss.
- Only the ticket-stated items were asked (18 of the 52 missed every time). The class-habit,
  findable and outside items are not covered.

**The goal, stated by the human (2026-11-16):** tests in the suite's, the team's and the
codebase's style, **also when there is no similar test or area to copy from** (a completely
new test). Against that goal the weakest tickets are the measure: g09 and g10 (no test left
in the reference's class) are at 0.00 on helpers in every run under both models and hold
most of the "outside" items. Today's generator adapts a template; with no template it has
nothing to lean on. Proposed, not built: a second yardstick on the same 15 tickets with the
reference's whole class (or folder) hidden, so every ticket is a "no template" case.

**The no-template yardstick, designed (2026-11-16; built as a script, not run yet).**
`.scratch/cold_set.py <golden.json> class|area <out.json>` writes a copy of the golden set
with more hidden, through the existing `hide` field (no change to `src/`); it prints counts
only. Checked on the stand-in with `.scratch/cold_set_smoke.py` (hide lists accepted, copies
index, no model call).

| Level | What is hidden besides the reference | What the tool still has | It measures |
|---|---|---|---|
| warm (today's golden set) | the pair's own `hide` | the class's other tests | copying a neighbour |
| `class` (ids k01...) | every other test of the reference's class (its helpers and setup stay) | sibling classes of the folder, the framework | a new class in a known area (g09 and g10's case, for all 15) |
| `area` (ids a01...) | that, and every test file of the reference's folder with its data files | other areas, the framework | a completely new area |

- New pair ids, because the leave-one-out copies are cached per pair id and the scripts that
  read a report open that copy: a cold run under the old ids would make the warm reports'
  scripts read cold copies.
- Scoring as it is: with the class emptied the scorer already expects a new file in the
  reference's folder (C1). At `area` level C1 only says whether the folder is still chosen.
  C2 will count the reference class's own helpers as missed (the new test is in another
  class): read C2 with `reachable.py`, and `c2_misses.py`'s `far` count, next to it.
- What to read first: C7 and C4 (is the output still valid and in the suite's style with no
  neighbour), then C2 and C3 mean recall against warm (0.47 and 0.77). g09 and g10 predict a
  large fall on C2. If it doesn't fall, the template does less than assumed.
- Cost: about $0.80 a level (15 x 2, Haiku API). `class` first.

**Where "the new test does less" comes from (2026-11-16, free: `.scratch/extent.py` on the
`right-template` report, `.scratch/rt-extent.log`).** For the 13 runs that miss C3: does the
new test make a backend check (a direct call of an expectation helper), does it have an
entry, and did its template and the output's class.

| Ticket | What the new test lacks | Its template | The output's class |
|---|---|---|---|
| g13 (both runs) | the backend check (4 expectation paths a run) | checks | 42 of 84 tests check |
| g11 r1 | any entry (4 seed paths, 1 custom) | has entries | 741 of 741 have one |
| g10 (both runs) | the backend check (7 a run); r1 also any entry (9 seed) | doesn't check, has an entry | no other test (a new class) |
| g09, g10 r2, g13, g14 | custom keys the reference reads | has custom keys only in g14 | |
| g02, g12 | only keys inside kept sections | | |

- Two plain drops by the model, each against its own template and class: g13's check and
  g11's entry. A floor from the class's habit would catch both (the class always has an
  entry; the template checks and half the class does).
- g10 is the no-template case, and it alone is 32 of the 69 missed blocks: nothing near it
  shows the check. C3's gap under the right template is mostly three tickets.
- The custom keys are the reference's own (the template has none in 5 of 7 runs): not
  something a neighbour shows.
- The `cold-class` run (label `cold-class`, started 2026-11-16, Haiku API) was going during
  this; the script reads the warm copies, the run the cold ones.

**`cold-class` measured (2026-11-16, 15 x 2, Haiku API, 69 calls, $0.77): the output stays
valid, helpers fall a little, data blocks fall more, and the tool never writes a new class.**
Every other test of the reference's class hidden (0 to 742 a ticket); same drafts and
settings as `seed-floor`. 26 of 30 generated (k03 r2 and k06 r2 didn't parse, k02 r1 failed
validation, k10 r1 a CLI timeout); failed runs count as misses in the pass rates.

| | C1 | C2 | C3 | C4 | C5 | C7 | C8 | C2 mean recall | C3 mean recall |
|---|---|---|---|---|---|---|---|---|---|
| `seed-floor` (warm) | 60% | 20% | 43% | 87% | 93% | 100% | 63% | 0.47 | 0.77 |
| `cold-class` | 10% | 13% | 37% | 80% | 73% | 87% | 40% | 0.38 | 0.65 |

- **Valid and in style without the class's tests:** all 26 generated runs pass the
  validators; made-up values only in k15.
- **Placement (`.scratch/cold_placement.py`):** all 26 in the reference's folder; 23 are a
  method in a sibling class (8 in the reference's file, 15 in another file of the folder), 3
  a new module (k09, k10, as in the warm runs). None used the emptied class. C1 says 10%
  because the scorer expects a new file; whether a method in a sibling class is acceptable is
  the team's call, so C1 is not a fair measure at this level. And it means this level is not
  "no template": the tool found another neighbour to lean on.
- **Helpers, per ticket against `seed-floor`:** the same on 7 (g04 to g07, g09, g10, g15),
  better on g01 and g12, worse in both runs on g13 and g14, worse in the one generated run on
  g02 and g03, slightly worse on g08 and g11. The controls hold (g09, g10: nothing more was
  hidden, same scores). For half the tickets the class's own tests added nothing to the
  helpers called.
- **Data blocks:** worse on g02, g03, g11, g12, g13, g14; the rest the same. The entry is
  built by code from the base entry, so losing the class's entries costs more here than on
  the helpers, which the model chooses.
- Read: a sibling class is enough for a valid test in the suite's style; the class's own
  tests are worth about 0.09 of helper recall and 0.12 of data-block recall. The real
  no-template measure is the `area` level (not run).

**`cold-class`, what is missed (2026-11-16, free: the four scripts, `.scratch/cc-*.log`).**
- Helpers: 57 missed in 22 runs, and **23 of them are the reference class's own helpers**
  (`far`): the new test sits in a sibling class and cannot call them. That is the distortion
  expected from this level, and it accounts for most of the fall from 0.47 to 0.38: against
  what was reachable, 10 of 26 runs pass (warm: 9 of 29). So with the class's tests gone the
  tool calls the framework's members about as well as before.
- Data blocks: 79 missed in 15 runs; a whole seed section 27, custom keys 20, a whole
  expectation 15. Five runs have no entry at all where the reference has one (two in the
  warm right-template run), with a template that has one in all five: the no-data test is
  chosen more often without the class's entries.

**How changes are guarded from here (the human's point, 2026-11-16: don't tune against the
result).** The golden set, warm or cold, is for measuring and diagnosing. No change is
derived from single tickets' misses (the class-habit floor proposed after `extent.py` was
dropped for that reason, and because it needs neighbours). Before a run that tests something,
its prediction is written here. A change is kept only after the held-out set agrees (the
human's tickets that still have a test, mostly one area; looked at once, yes or no), and the
blind try (tickets with no test yet, with and without neighbours) is the last test. The seed
floor was found and judged on the golden set, so it is on that footing too.

**Predictions, written before the results (2026-11-16).**
- `cold-area` (running; every test file of the reference's folder removed, 42 to 4,098 tests
  a ticket), against `cold-class`: all generated runs still pass the validators; more runs
  fail to generate (4 of 30 in `cold-class`; expect 4 to 7); helpers mean recall falls from
  0.38 to about 0.25 to 0.35; data blocks from 0.65 to about 0.45 to 0.60; the four tickets
  whose folder holds half the suite (g04, g11, g12, g13) fall most; more new modules than
  methods. If helpers stay near 0.38, neighbours in the folder matter as little as the
  class's own tests did.
- `right-steps` (next; `eval.oracle_template` and `eval.oracle_steps` both on, against
  `right-template`: helpers 0.56, data blocks 0.75): if the generator can use a given choice,
  helpers mean recall rises to 0.85 or more and data blocks rise a little (the expectation
  section follows the check on g13). Helpers under about 0.75 would mean it doesn't make the
  calls even when told which: the one-shot writing is the limit, not the choice. No rise in
  data blocks would mean the data side needs its own fix. g01 fails on the context budget
  again (14 tickets in practice).

Read: search is not the bottleneck for C3. Two thirds of their misses happen with the
helper or block already in the context. Next is step 4 below (what the generator does with
what it has), not more retrieval or placement rules.

The glossary is thin (about 12 terms, many without markers or classes): it was built before
most of the golden tickets were pasted. `docs/prompt/glossary-gaps-prompt.md` is now a full update
prompt for Haiku: every ticket reread, a marker check and classes for every term, feature
phrases, empty entries reworked, the golden set off limits. After it: confirm the entries you
agree with, then the replay with `--fresh`.

The replay now records the model's replies per ticket and gives them back in order, so after
one recording run (15 small calls) every later run is free and sees the same replies: only the
code or a setting differs. It compares the settings in its `VARIANTS` (today: base, and
`knowledge.use_in_templates` on).

2. **g07, "not a candidate"** (free): placement scores only classes whose tests are of the
   draft's kind, and a test counts as UI only when a `self.<chain>` starts at a chain root
   (`index.chain_roots`). Suspect: the reference class's tests are classified as the other
   kind (they reach pages another way), and `kind_fallback` doesn't fire because the area has
   classes of the draft's kind. (An empty class is ruled out: it would read "not a new file
   next to it".) Check: `uv run python .scratch/class_kinds.py <golden.json> <report.json> g07`.
   If confirmed: classify a test as UI when it reaches a page object by any chain (the
   catalog already resolves them), or score every class and let kind only break ties.
3. **Template in another class** (g01, g04, g05, g06, g15): with `template_class_wins` the class
   follows the template, and the template is the first test with data ranked by (same
   component marker, same shape, retrieval score) whose class is in the area. First check, per
   run: were the reference class's tests in the context at all, and does the chosen template
   share its component marker and kind:
   `uv run python .scratch/template_facts.py <golden.json> <report.json> g01 g04 g05 g06 g15`.
   - not in the context: a recall problem (query, glossary entries for these features);
   - in the context but ranked below a sibling: options, cheapest first:
     a. rank classes, not single tests: sum the retrieval scores of each class's tests in the
        area and take the template from the best class (deterministic, a switch);
     b. glossary entries that name the feature's class (a human edit; `backed` already lets
        the template's class win when the ticket names its feature);
     c. a bounded model choice among the top few classes (a new LLM step: ask the human).
   **Read (2026-11-09, on confirm-placement's runs):**
   - g07: the reference class is an API class (23 tests, all API, none reaching a page
     object another way); the draft said UI in both runs. Kind is a hard filter and the area
     has UI classes (13 of 44), so `kind_fallback` doesn't fire. Cause: the filter trusts the
     draft's guess. Fix: kind as a preference (other-kind classes scored, with a factor).
   - Recall (the reference class's tests never in the context): g01 (template from another
     file and component), g05 (same file, other component), g06 (its only remaining test has
     no data, so it can't be a template anyway). Retrieval work, not placement.
   - Ranking (in the context, lost): g04 (reference class at context positions 2–3, but 1 of
     its 179 tests has data; templates need data, so a data-keeping class in the same file
     wins), g15 (positions 5–7 of 7; the template from another file and component). Fix:
     choose the class from its tests' retrieval ranks (option a), then its template, with
     the no-data path when the class keeps little data.
4. **C2 "had it, didn't use it"** (g01–g04, g06, g11, g13): D1/D2 (step plan, contract cards).
5. Later: the validator hole for invented members; dropped steps; C8 retrieval misses (g08,
   g09, g10, g12, g14, g15).

## Running in the container

The `t2t` container was created before `company.yaml` existed, so it has no `T2T_CONFIG`.
Pass the config on every exec, for example:

```bash
podman exec -e T2T_CONFIG=/root/work/t2t-private/company.yaml t2t uv run ticket2test golden /root/work/t2t-private/golden.json --repeat 2 --label <label>
```

The `t2t-private` folder name isn't secret; only its contents and the real suite's names are.

A golden run saves its report after every run (2026-11-10). If it stops, or you stop it with
Ctrl+C to continue the next day, run the same command with `--resume` and the run's folder:

```bash
podman exec -e T2T_CONFIG=/root/work/t2t-private/company.yaml t2t uv run ticket2test golden /root/work/t2t-private/golden.json --repeat 2 --resume /root/work/t2t-private/output/golden/<label>-<time>
```

The command prints this folder when it starts. The config must be the same as when the run
began. Runs that failed on a model call (a lost connection) are made again; the others are kept.
Each run's folder now also keeps `retrieval.json`, so placement can be replayed with no model
calls.

## Reading results without leaking names

Reasons and errors carry the private suite's names. When asking the human for them, give a
command that masks them (file paths, capitalised names, bracketed values, the `domain:` line),
and remind them to check before pasting. Never repeat a name that slips through.
