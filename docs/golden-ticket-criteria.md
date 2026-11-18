# Checking a candidate ticket for the training, validation and blind sets

The test side is already checked by code: `t2t-private/output/golden-candidates.csv` lists
ticket ids whose test was written for them (the ticket is named in the test's docstring or a
comment), is active, is in the suite's usual shape and isn't in the current golden set.
Start with the rows marked `good`, then `maybe`. You only check the **ticket**, in the
tracker.

## Keep the ticket when

1. **What should be true at the end is clear**: an Expected result, acceptance criteria, or
   an expectation the ticket makes obvious without writing it ("The save button does
   nothing" means it should save). This is the one must. Drop it only when a reader can't
   tell what "working" would look like.
2. **It says what to do**, or it can be read from the ticket: steps to reproduce for a bug;
   for a feature, steps, a "how it should work" part, or a test plan.
3. **The behaviour is in text**: not only in a screenshot, a video or a call.
4. **The test checks what the ticket asks** (the `first_test` column names the test; a glance
   at its name is enough). Drop it if the test clearly checks something else.

Not needed:
- **Actual result**: only a bug has one. Feature, story and task tickets without it are fine.
- Preconditions, components, labels: good to have; the tool proposes what is missing.
- The area or page and exact values: the tool proposes these for you to confirm.

## Real and reverse-written tickets

Perfect tickets are rare, so a set may mix real tickets with tickets reverse-written from a
test (by a session that reads the suite, using one or two real tickets as the style to copy,
including their gaps). Mark each pair `real`, `test-plan` (a test-plan item copied as written, with the test made
for it) or `reverse` when you add it:
- Training: any mix.
- Validation: mostly real; at most a third reverse.
- Blind: real only.

## Drop the ticket when

- It names the fix but not the behaviour ("bump the version", "refactor X").
- It is a duplicate of another candidate (keep one).
- You'd hesitate to paste it into the private folder.

A ticket with neither steps nor an expected result can stay **only** as an "insufficient
information" case, one or two per set at most.

## The mix, per set

- Training: about 15 or more. Validation: 8 to 10 (6 at the least). Blind: new tickets with
  no test yet.
- Several areas (the CSV's `area` column), both bugs and features, and a few whose area has
  few other tests (`tests_in_folder`).

For each kept ticket: paste it with `ticket2test new-ticket <KEY>` and note its id and the
`first_test` from the CSV. Send back counts only (per set: pairs, areas, bugs and features).
