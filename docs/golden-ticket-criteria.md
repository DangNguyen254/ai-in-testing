# Which tickets make a good pair (training, validation and blind sets)

A pair is **one ticket + the test the team wrote for it**. The tool reads the ticket and writes
a test; the team's test is what it is compared with. A pair is only useful if the team's test
really answers that ticket, and the ticket says enough that a person could have written it.

Use `t2t-private/output/ticket-ids.csv` to find candidates, then check each one against this
page. When unsure about a ticket, leave it out: a few clean pairs beat many doubtful ones.

## 1. The test side (check this first: it rules out most ids)

Needed:
- **The test was written for this ticket.** Its docstring or a comment names the ticket
  (CSV: `kinds_here` = docstring or comment), or you know it was added for this ticket.
- **Not only parked by it.** A skip or skipif naming the ticket means the ticket *broke* an
  existing test; that test wasn't written for it (CSV: `parked_only` = yes → skip). This is
  what went wrong with 11 of the current 15.
- **One to three tests** for the ticket (CSV: `tests_for_id` 1–3). An id on dozens of tests is
  a blocker or an epic, not a test's reason.
- **The test is in the suite's usual shape**: a UI test through the page objects, or an API
  test. Not a one-off script, not a test that is mostly custom helper code written for it.
- **The test still exists** and is not skipped now.

Good to have:
- A data entry for the test (most tests have one; a few with none is fine).
- The test is recent enough that the framework it uses is the current one.

## 2. The ticket side

Which sections matter depends on the ticket's kind. The pasted-ticket file has these sections
(`ticket2test new-ticket`); fill what the ticket has, leave the rest empty.

| Section | Bug | Feature / story / task | Why |
|---|---|---|---|
| Title | needed | needed | |
| Description | needed | needed | what the ticket is about |
| Steps to reproduce | **needed** | good to have (often written as "how it should work") | the test's steps come from here |
| Expected | **needed** | **needed**, or acceptance criteria instead | the test's checks come from here |
| Actual | good to have | **not expected: leave it empty** | only a bug has a wrong behaviour to describe |
| Acceptance criteria | good to have | **needed** if there is no Expected | a feature's "expected" usually lives here |
| Preconditions (in Description or Steps) | good to have | good to have | the starting state; else the tool proposes it |
| Components / labels | good to have | good to have | hints for the area, never required |
| Test plan (pasted from the linked plan) | good to have | good to have | the closest thing to a person's draft |
| Comments | only if they change the behaviour | same | e.g. "agreed: the button is disabled, not hidden" |
| Attachments | only text you can paste | same | screenshots can't be read |

An empty **Actual** on a feature ticket is normal: the tool doesn't require it (it only notes
whether the ticket has one).

**Enough information** means a person reading only the ticket could say what to do and what
should be true afterwards. The where (area, page) and the exact values may be missing: those
are what the tool proposes and you confirm. A ticket whose steps and expected result are both
missing is still worth keeping **only** as an "insufficient information" case, and at most one
or two of those per set.

## 3. Leave out

- Tickets whose behaviour is only in a screenshot, a video or a meeting.
- Tickets about a change with no test (docs, infrastructure, refactoring).
- Tickets that name the fix but not the behaviour ("bump the version", "refactor X").
- Tickets where the test checks something other than what the ticket asks (a test that
  happens to mention the ticket).
- Duplicates: two tickets for the same test, keep one.
- Anything you'd hesitate to paste into the private folder.

## 4. The mix, per set

- **Areas:** several, not only yours. For the validation set: 3–4 from your area, 1–2 from
  each of 3–4 others.
- **Kinds of test:** add, edit, delete and UI-only (search, filter, validation errors), plus an
  API test or two if they exist. Add is the most common, so it can be the largest share.
- **Bugs and features:** both.
- **With and without neighbours:** a few whose area has few or no other tests (this is the
  goal's case). Note which ones they are.
- **Sizes:** training about 15 or more; validation 8–10 (6 at the least); the blind set is new
  tickets with no test yet.

## 5. What to send back (counts only, no names)

For each set: how many pairs, how many per area (area 1, 2, ... is enough), how many bugs and
features, how many with no neighbours. The pairs themselves go into the private folder as a
golden file, like `golden.json`.
