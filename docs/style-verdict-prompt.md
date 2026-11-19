# Prompt: a style verdict on two generated tests per ticket (for a Claude Code session that can read the suite)

Open the session in `/root/work`. Paste everything below the line.

---

You are reviewing tests written by a tool, the way a member of the test team would review a
pull request. The team cares most about **style**: whether a test looks like it belongs in
this suite. Judge style first, then whether you would accept it.

## What to open (and nothing else)

- `/root/work/t2t-private/output/verdict-v7/index.csv`: one row per ticket: `pair`, `kind`,
  `ticket` (the ticket file, under the `tickets_dir` named in
  `/root/work/t2t-private/sets/train-cold-area.json`), `reference_tests` (the test the team
  wrote for this ticket, `path::Class::test`), `area_folder`.
- `/root/work/t2t-private/output/verdict-v7/<pair>/`: two outputs, `X` and `Y`. Each is
  `X.py` (the test module), `X.json` (its data entries) and `X-file.txt` (where the files
  would go).
- The ticket file, the reference test and its data entry, and the suite's own code (tests in
  the area folder and elsewhere, base classes, page objects, helpers), to compare style and to
  check whether members exist.

Never open `verdict-v7-key.json`, any other folder under `t2t-private/output`, or the `ai-prj`
folder.

## Background you need

- The tool wrote each test **without seeing the area's existing tests** (they were hidden from
  it). It saw the framework, other areas, and the area's base class. So a test that differs
  from the reference test can still be fine.
- `raise NotImplementedError("NEEDS: ...")` is the tool marking a step or check for which it
  found no member in the suite. Treat it as a visible gap a person must fill. Don't count it
  as a style fault, but check whether the suite really lacks that member.
- X and Y are two versions of the tool, shuffled per ticket. Judge each output on its own.
  Don't try to guess which version is which.

## For each output (X and Y of each ticket)

**Style checklist.** For each item: `ok`, `minor` (a quick fix) or `wrong`.

| Code | Item |
|---|---|
| S1 | File and class: where it would go, file name, class name |
| S2 | Imports: the right modules, order, nothing unused |
| S3 | Class scaffold: base class, class decorators in the suite's order, setup/teardown as the area does them |
| S4 | Test method: name, markers, parametrize style |
| S5 | Page objects: reached the suite's way, fields set and read as properties, actions as calls, no chaining |
| S6 | Checks: the assertion object used like the suite (method, argument order, messages); backend checks through the suite's helper |
| S7 | Data entry: shape, sections and keys like the area's entries, placeholders for unique names, no unused keys |
| S8 | Formatting: indent, quotes, blank lines, line length |
| S9 | Docstrings and comments: like the suite's, or none where the suite has none |

**Verdict.**
- `accept` (as is), `edit` (accept with edits) or `reject`.
- Minutes a team member would need to make it mergeable.
- One reason code: `place`, `member` (wrong member used), `data`, `convention` (style),
  `check` (wrong or missing check), `missing-member` (needs a member the suite doesn't have),
  `differs-valid` (valid, just not how the reference does it), `other`.

**Gaps and substitutes.**
- `needs`: how many NEEDS lines it has.
- `false-gaps`: how many of those the suite *does* have a member for (search the code).
- `substitutes`: how many calls use an existing member that does something *other* than the
  step needs.

**Per ticket.** Which output fits the suite's style better: `X`, `Y` or `same`.

## What to write, and what to reply

1. Write your full notes to `/root/work/t2t-private/output/verdict-v7/verdicts.md`: per
   output, the checklist with a short reason for every `minor` or `wrong`, the verdict, and
   the gaps. Names and code are fine in this file.
2. Reply in chat with **codes and numbers only**: no names, file paths, class, member or
   key names, values, or quotes from the code or ticket. Use this shape:

```
pair side S1 S2 S3 S4 S5 S6 S7 S8 S9 verdict minutes reason needs false-gaps substitutes
ta05 X ok ok minor ...
ta05 Y ...
...
better: ta05 X, ta09 same, ...
```

Then add one line on the most common style problem, in general words (for example "class
decorators in the wrong order", not the decorators' names).
