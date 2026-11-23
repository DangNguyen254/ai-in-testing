# Lever B: helpers for an area that has none yet (design draft, 2026-11-23)

A draft for the human to decide on. Nothing here is built. Numbers come from the cold set
(`train-cold-area.json`), R1's run, counted by `.scratch/helper_match.py`.

## The problem

Real tests in the suite call helpers written for their own area: a method on the test class,
or on the area's test base, that sets up the area's objects, walks a multi-step UI sequence,
or wraps a check. In a new area those helpers don't exist yet. In the cold set they are
hidden with the area, which is how a brand-new feature looks to the tool.

- On real pairs, **34 of the 85 calls R1 missed** are such helpers (40%), the largest single
  block. 32 of them are gone from the cold copy (the class that defines them is hidden).
- No member picker can reach them: they don't exist. Giving the writer the reference's
  member names (the given-members run) recovered **none** of them as calls.
- Today the tool either writes a NEEDS placeholder, or makes the helper's calls directly in
  the test (4 of 34 have half or more of their calls made inline).

## What exists today

Agent 2 (`proposals/`) proposes one missing member when a reported gap's owner is an
**existing** repo class (a page object or a test helper class): the model writes the member
from the class's own members, code checks that nothing existing changes and that only
existing names are used, and the test is written again using it. It is on in R1: 19 made on
real pairs, 18 accepted, 13 used by the test. **None of them redoes a hidden helper's work**
(0 of 34): they add page members, not the area's sequences. The writer's gaps for an area
step are owned by the new test class, which isn't a repo class, so no proposal is made for
them.

## The design, in three parts

### 1. What is proposed: an area helper, built only from what exists

When a draft step needs a sequence no single member does, and the step's gap is owned by the
new test class, agent 2 proposes **a helper method on the new test class**: a short method
that makes the calls the step needs, from members that exist (pages, framework helpers,
validation helpers), with parameters for what varies. The same checks as today: only
existing names, nothing existing changed. The test calls the helper; the review checklist
lists it as new code.

It is still agent 2 (missing-piece proposals): new code only, never a change to existing
framework code. What changes is the target: the new class, not only existing classes.

### 2. Where the helper goes (decision 1)

| Option | Where | For | Against |
|---|---|---|---|
| a (recommended first) | the new test class | no shared code touched; the review is one file; how a new area's first test is usually written | a second test of the area can't reuse it until someone moves it |
| b | the area's test base class, when the area has one | reusable by the area's next tests | changes a shared class (new code only, but a bigger review); in a truly new area there is no base yet |
| c | a for the first test, b proposed as a follow-up when a second test needs the same helper | both | two steps to build |

### 3. How it is measured (decision 2)

C2 counts the reference's helper call as one item (`area_helper()`), so a new helper named
otherwise never matches, even when it does the same thing. Two measures, both by code:

- **Helper body recall** (no change to C2): of the reference's hidden helpers, the share
  that some new helper redoes, by half or more of the helper's own calls
  (`.scratch/helper_match.py`, built and run: today 0 of 34). The direct measure of this
  lever.
- **C2 one level down** (a scorer change): a call to a helper defined in the same test file
  counts as the calls inside it, on both sides, the reference and the output. C2 then
  compares actions, not helper names. It changes every C2 number, so it would be a new column
  next to C2, not a replacement, and every kept run re-scored for free.

Plus placeholders per run (should fall) and C7 (must not fall), and later the verdict:
whether a reviewer accepts a proposed helper.

## Steps, each with its prediction written first

1. **Free: what the hidden helpers do.** For the 34 (real) and 18 (reverse) hidden-helper
   uses: how many calls their bodies make, of which kinds (page, framework, validation,
   another hidden helper), and how many of those calls exist in the cold copy. That is the
   ceiling: a helper whose body calls only things the copy has can be proposed; one that
   calls other hidden helpers can't, in one step.
2. **Build** the target change in agent 2 (gaps owned by the new class -> a helper on it),
   behind a switch, off by default, with the prompt as a new version. Stand-in tests.
3. **One cold run** (about 2 USD), against R1: helper body recall, placeholders, C7, C2.
4. If it helps: warm on `train.json`, then the held-out set.

## Decisions (the human, 2026-11-23)

1. **Helpers go on the new test class** (option a).
2. **"C2 one level down" is added** as a new column next to C2 (C2 itself unchanged).
3. Not a question (the human, 2026-11-23): helpers are normal in the suite, and every
   generated test is reviewed by a person anyway. The review checklist names each helper the
   tool wrote, so the reviewer can tell new code (never run yet) from existing helpers the
   test only calls. Nothing to ask the mentor.

## The questions as first asked

1. Where helpers go: option a first (recommended), b, or c?
2. Add "C2 one level down" as a new column? (It doesn't change C2, but it's a new yardstick
   to read.)
3. Is a proposed helper on the new test class acceptable to the team's review, or should
   every new helper be flagged for a person even when its checks pass? (The verdict would
   tell; the mentor's first look could include one.)
