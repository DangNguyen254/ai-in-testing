# Prompt review (2026-11-19)

Read-only review of the prompts the default path sends: `draft_v6`, `query_rewrite_v1`,
`retrieval_followup_v1`, `generate_v6`, `repair_v2`, `variant_v1`, `coverage_v1`,
`skeleton_v1`, and the instruction text that code adds to the generation context (area,
data-less template, known values, plan, oracle steps). Judged against the goal: an acceptable
test for a new feature, also with no neighbour to copy. Every finding was checked against the
code that fills the prompt; two were measured on the training set's cached drafts (no model
call). Severity: H high, M medium, L low.

## The pattern

The writer's instructions assume a template from start to end: the system text says to follow
the template "exactly" and copy its scaffold unchanged, the data comes from "the template's
entry", backend checks are done "like the template", and a missing member is replaced by "the
closest existing call". The no-template work added contrary instructions as context text
(written in code, not in `prompts/`) placed under the heading "Team conventions for tests", and
then fixed the output in code (the base class rebased after the fact). The prompt and its
patches pull in opposite directions, and the system text wins.

## Generation (`generate_v6`)

| # | Finding | Sev |
|---|---|---|
| P1 | Template-first by design: "follow the template test, its module imports and class scaffold, and the examples exactly"; "Copy the template's imports and class scaffold unchanged". With a foreign template (no neighbour) this copies another area's scaffold, decorators and setup | H |
| P2 | Contradicts the new-area text: code appends "the new test class inherits [the area base], not the template's base class; the template shows the suite's style, not this area's steps" (`newarea.area_context`), but the system text says to copy the scaffold unchanged. The code then rewrites the base (`with_area_base`), so the model's choice is overridden, not informed | H |
| P3 | Rule 1 "use the closest existing call" next to rule 13 "list what is missing, don't call it": the model is told to substitute and to report. A substitution is silently wrong code; the missing step leaves no mark in the code (no placeholder) | H |
| P4 | Suite facts written as prompt rules, from the stand-in: the top bar, "an object's own save first, then the shared top bar's save and publish", "Publish waits by itself", `self.nav.<area>.<page>`. CLAUDE.md puts suite-specific parts in config; these belong in the conventions doc or config, where they can be wrong per area and fixed without a new prompt | M |
| P5 | Rules tuned on one stand-in ticket (the generate_v4 commit: "The STND-106 review found semantic gaps ... that the stand-in's own pagination test taught"): rule 5 (check the state before and after a move), rule 6 (page sizes, sort orders), rule 7's "a total across pages vs. the rows of one page", rule 3's "(e.g. no next page)". Sound advice, but pagination-shaped, and the method now forbids changes derived from single tickets | M |
| P6 | Data from the template: entries are built from "the base entry (the template's entry)", blocks are copied only from "Other entries of this class" (the template's class), backend checks are done "like the template". A data-less foreign template makes the context say "the new test reads no data either ... return an empty entries list": another area decides the new test's data | H |
| P7 | Markers: "project and component come from the class scaffold"; in code (`marker_values`) the component is the draft's value only when the suite already uses it, else the template's; the priority can come from the template's neighbours (`priority_from`). With a foreign template, a new feature gets another area's component | M |
| P8 | The user message says "Write a new test module next to `{{template_file}}`": the location is the template's, also on the new-area path, where code then moves it to the area folder | L-M |
| P9 | The area text, the plan and the oracle steps reach the model under the heading "Team conventions for tests" (all three are joined into `conventions`, then `Piece("Team conventions for tests", ...)`): facts about this ticket are labelled as team rules | M |
| P10 | The model is never told what the framework offers beyond what tests already use: the context has the template, similar tests, chains and page objects they touch, and the area base's method list (new-area only). Members no test calls yet stay invisible (review I2) | H |
| P11 | "from a reviewed test-case draft": in the eval and in the default path the draft is not reviewed (review S5); the prompt trusts the draft's steps as confirmed | L |

## Repair (`repair_v2`)

| # | Finding | Sev |
|---|---|---|
| R1 | "an error about a missing member means that name does not exist, so use the existing member the context shows instead"; "keep the closest valid code": a missing member always becomes a substitution or a deletion (review V1) | H |
| R2 | Nothing says a check, step or helper call may not be removed to pass; "change only what the findings require" is the only guard (review V2) | H |
| R3 | "the template test and its class show which helpers check what": the template again as the source of truth for checks | M |
| R4 | The reply's field list ("module_name, code, entries, review_checklist, notes") leaves out `missing`, which the schema has: a repaired reply tends to drop the missing list (code keeps earlier attempts' lists, so the record survives; the model's view of it doesn't) | L |

## Draft (`draft_v6`)

| # | Finding | Sev |
|---|---|---|
| D1 | Written for bugs: "You turn a bug ticket", the primary draft must "reproduce the reported problem and verify the fixed behavior", insufficient info is judged on "steps to reproduce" and "expected behavior". Tickets are any kind (CLAUDE.md). Measured: none of the 22 training tickets came back insufficient (the paste reader maps acceptance criteria to the expected result), so the harm is in the framing of feature tickets, not in refusals | M |
| D2 | "If a detail is unknown, leave it out of the steps rather than guessing": the specific steps a test needs disappear without a trace (review G1). `skeleton_v1` already has the better pattern (an unknown stays in the step as a numbered question), but it runs only for insufficient tickets | H |
| D3 | "Write for a reviewer who may not be an engineer ... short imperative sentences": the steps are kept general on purpose; the writer then has to find the specifics alone. Made sense when the template carried them | H |
| D4 | No status per line (stated / inferred / question), no slots for starting state, data values or setup; `expected_outcome` is one string, while the writer's rule 5 needs every outcome checked apart | H |
| D5 | Deployment: "cloud or on_prem only if the ticket says the problem happens in just that kind of deployment". Measured on the 9 real training tickets: 0 of 9 match the reference test. 5: the ticket names no deployment and the test is gated to one (the team's choice, not in the ticket); 4: the ticket names one and the test runs on both. The prompt follows its rule; the value is a team decision the draft should propose from the area's convention and mark inferred, not read from the ticket | M |
| D6 | The vocabulary rule points to "the areas and classes where the feature is tested": right with a neighbour, it steers a new feature toward an existing area | L-M |

## Search (`query_rewrite_v1`, `retrieval_followup_v1`)

| # | Finding | Sev |
|---|---|---|
| Q1 | Both are written to find tests for a bug ("Prefer searches that would find tests for the affected code, or the code a ticket's error message comes from"). With no neighbour, what is needed is the framework's members (page objects, helpers, the area base), not tests | M |

## Fine as they are

- The injection guards, JSON-only replies, schemas and secret scrubbing in every prompt.
- `variant_v1` and `coverage_v1`: they work on an existing test by design (add a case, or
  decide a draft is already covered), so their template use is their job.
- `skeleton_v1`: unknowns as numbered questions in place, numbers only from the ticket. The
  model for the draft the direction asks for.
- The generation rules on naming, ids, data keys read and present, checks matching the
  test's name: general and enforced by the validators too.

## What this suggests (not started; each needs a prediction and a measure first)

1. **One source of truth per kind of fact.** The template is a style example, never the
   skeleton; area facts (base, folder, component, deployment) come from the confirmed draft
   and are authoritative; suite facts (save flows, waits, roots) move to the conventions doc
   or config. Remove "exactly" and "unchanged".
2. **No substitution anywhere.** Generate rule 1 and repair R1 lose "closest existing call";
   a step with no member is written as a `<<NEEDS: ...>>` placeholder and listed in `missing`;
   repair may not remove a check or step (enforced by code, review V2).
3. **The draft for any ticket kind**, proposing the specific steps, data and deployment, each
   line marked stated / inferred / question (the skeleton's question pattern), outcomes as a
   list.
4. **Instruction text out of code into `prompts/`**, versioned, under honest headings (area,
   plan), not "Team conventions".
5. **Search for members as well as tests** when the area has no tests.
6. **Example rules from one ticket** (P5) move to the conventions doc or are written
   generally.
