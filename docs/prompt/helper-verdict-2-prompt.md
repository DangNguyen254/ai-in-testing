# Prompt: a verdict on the helpers the tool wrote, second run with the helper checks (2026-11-26)

For a Claude Code session that can read the suite (the routine judge). Open the session in
`/root/work`. Paste everything below the line.

Second use (MEASUREMENTS 3.18): the same rubric and pass rule (3.16) on the run `cold-helpers-checks`, where written helpers also pass code checks (their calls fit the suite's definitions, a check helper can fail, a helper that only forwards to one call is replaced by that call). The rubric text below is unchanged from the first use.

First use: in the run `cold-helpers-near` (`docs/MEASUREMENTS.md` 3.15) the tool wrote helpers on the
new test class from framework code near the area's base, and the final tests called them. They
do other work than the hidden reference's own helpers, so the reference-match criteria score
them zero. The human's rule (11-26): a helper is kept when it gives the test a reasonable
meaning and nothing gets worse. This verdict settles that. The pass rule is in
`docs/MEASUREMENTS.md` 3.16, written before the reply.

Before pasting, build the sheet in the container (free, prints counts only):

```bash
podman exec -e T2T_CONFIG=/root/work/t2t-private/company.yaml -w /root/work/ai-prj t2t python3 .scratch/helper_sheet.py /root/work/t2t-private/sets/train-cold-area.json /root/work/t2t-private/output/helper-verdict-2 /root/work/t2t-private/output/golden/cold-bundle-values-20261125T033855/report.json /root/work/t2t-private/output/golden/cold-helpers-checks-20261126T063238/report.json
```

---

You are reviewing helper methods that a tool wrote, the way a member of the test team would
review them in a pull request. The question is whether each helper means something sensible
for its test, and whether the test reads better with it than with a placeholder.

## What to open (and nothing else)

- `/root/work/t2t-private/output/helper-verdict-2/index.csv`: one row per item: `item`, `pair`,
  `kind`, `ticket` (the ticket file, under the `tickets_dir` named in
  `/root/work/t2t-private/sets/train-cold-area.json`), `reference_tests` (the test the team
  wrote for this ticket, `path::Class::test`), `area_folder`, `helpers` (how many).
- `/root/work/t2t-private/output/helper-verdict-2/<item>/`:
  - `with.py`, `with.json`: the test the tool wrote with its helpers (the helpers are methods
    of the test class; `helpers.txt` names them);
  - `without.py`, `without.json`: the same ticket written by the tool without helpers, where
    `raise NotImplementedError("NEEDS: ...")` marks steps it found no member for (absent if
    that run produced nothing);
  - `helpers.txt`: the written helpers' names, and whether the test calls each.
- The ticket file, the reference test with its class's own helpers, and the suite's own code
  (framework, base classes, page objects, managers, other tests), to check what the helper's
  calls really do.

Never open any other folder under `t2t-private/output`, or the `ai-prj` folder.

## Background you need

- The tool wrote these tests **without seeing the area's existing tests** (they were hidden).
  It saw the framework, other areas, and the area's base class. Its helpers are built from
  framework code that the base class itself already uses.
- A helper that does the step **another valid way** than the reference's helper is fine. Judge
  whether it does what the step needs, not whether it matches the reference.
- Check each call inside a helper against the suite's code: that the member exists, takes
  those arguments, and does what the helper's name and docstring say.

## For each helper the test calls (each line of `helpers.txt` marked "called by the test")

| Code | Question | Answers |
|---|---|---|
| H1 | Does the helper do what its name and docstring say, with the suite's members used correctly (arguments, order, waits)? | `yes`, `partly`, `no` |
| H2 | Does it do the work the test's step needs for this ticket? | `yes`, `partly`, `no` |
| H3 | Does the suite already have a member that does this (so the test should have called it)? | `no`, `yes` |
| H4 | What would a QE do with it? | `keep` (as is), `edit` (a quick fix), `reject` |
| H5 | If `edit` or `reject`: the main reason | `wrong-call` (a member misused), `wrong-work` (does something else than the step), `duplicate`, `style`, `too-big` (does more than one step), `other`, or `-` |

## For each item (with vs without)

| Code | Question | Answers |
|---|---|---|
| T1 | Which test is easier to read and maintain: a teammate reading only the test method can tell its steps and what it checks | `with`, `without`, `same` |
| T2 | Does the test, as written, mean something reasonable for the ticket (its steps, run against the product, would check what the ticket asks)? Answer for each | `yes`, `partly`, `no` |
| T3 | Verdict for each test | `accept`, `edit`, `reject` |
| T4 | Minutes a team member would need to make each mergeable | a number for each |

When `without` is absent, answer T1 `-` and T2-T4 for `with` only.

## What to write, and what to reply

1. Write your full notes to `/root/work/t2t-private/output/helper-verdict-2/verdicts.md`: per
   helper the answers with a short reason for every `partly`, `no`, `yes` on H3, `edit` or
   `reject`; per item the answers. Names and code are fine in this file.
2. Reply in chat with **codes and numbers only**: no names, file paths, class, member or key
   names, values, or quotes from the code or ticket. Number the helpers within an item h1, h2,
   ... in the order of `helpers.txt`. Use this shape:

```
item helper H1 H2 H3 H4 H5
ta05-r1 h1 yes partly no edit wrong-work
...
item T1 T2-with T2-without T3-with T3-without T4-with T4-without
ta05-r1 with yes partly edit reject 15 40
...
```

Then add one line on the most common problem with the helpers, and one on what the helpers
did best, in general words (for example "waits for the wrong event", not a member's name).
