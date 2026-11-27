# Prompt: a verdict on the rules picked for a ticket (P20 step 7, 2026-11-27)

For a Claude Code session that can read the suite (the routine judge). Open the session in
`/root/work`. Paste everything below the line. The folder is `rules-verdict`, built with
`.scratch/rules_sheet.py`.

**The pass rule (written before the reply, MEASUREMENTS 3.26):** over all rules judged, at
least 70% `true`, at most 10% `harm yes`, and at least 40% `needed yes`. The rules are kept as
input to the draft only if all three hold.

---

You are checking short rules a tool wrote about an existing pytest test suite. For each ticket,
the tool picked the rules it thinks a test for that ticket must respect: how the test operates
(mechanism), what proves the outcome (check), which part of the product and which settings
(scope). They will be given to the steps that draft and write the test. Check them against the
suite's code, the way a member of the test team would.

## What to open (and nothing else)

- `/root/work/t2t-private/output/rules-verdict/index.csv`: one row per ticket: `pair`, `kind`,
  `ticket` (the ticket file, under the `tickets_dir` named in
  `/root/work/t2t-private/sets/train.json`), `reference_tests` (the test the team wrote for this
  ticket, `path::Class::test`), `area_folder`.
- `/root/work/t2t-private/output/rules-verdict/<pair>.md`: the rules picked for that ticket,
  numbered.
- The ticket file, the reference test and its data entry, and the suite's own code (tests,
  base classes, page objects, helpers, data files) to check each rule.

Never open `rules-verdict-key.json`, any other folder under `t2t-private/output`, or the
`ai-prj` folder.

## For each rule

| Code | Question | Answer |
|---|---|---|
| true | Does the suite's code agree with the rule? | `true`, `partly` (right in part, or too general), `false` |
| applies | Does it concern a test for this ticket? | `yes`, `no` |
| needed | Would a test for this ticket go wrong without it (a missing step, a wrong order, a missing or repeated check, a missing setting or seed)? | `yes`, `no` |
| harm | Would following it make the test wrong? | `yes`, `no` |

Judge against the code, not against the reference test alone: a rule can be true and needed
even when the reference test does it another way.

## Per ticket

- `missing`: how many rules a test for this ticket needs that the suite's code makes clear and
  the list lacks (count only the important ones).

## What to write, and what to reply

1. Write your full notes to `/root/work/t2t-private/output/rules-verdict/verdicts.md`: per
   rule, the four answers with a short reason for every `partly`, `false`, `no` (on applies or
   needed) and `harm yes`; per ticket, the missing rules. Names and code are fine in this file.
2. Reply in chat with **codes and numbers only**: no names, file paths, class, member or key
   names, values, or quotes from the code or ticket. Use this shape:

```
pair rule true applies needed harm
t03 1 true yes yes no
t03 2 partly yes no no
...
missing: t03 1, t05 0, ...
```

Then add one line on the most common fault in the rules, in general words (for example "a
check the helper already makes", not the helper's name).
