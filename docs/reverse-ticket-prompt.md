# Prompt: tickets reverse-written from tests, in the style of real ones

Fills the areas where real tickets are short. A session that reads the real suite writes,
for each target test, the ticket a person would have filed before the test existed, copying
the style of a few real tickets and test-plan items, gaps included. Isolated on purpose: it
isn't told what the tickets are for. Run it in a **new** session opened on the real suite's
folder. Paste everything between the lines, unchanged.

Before running it:
1. Pick the targets: `.scratch/reverse_targets.py` writes
   `t2t-private/output/reverse-targets.csv` (area, mode, test) from your areas list.
2. Write `t2t-private/style-examples.txt`: one path per line, relative to `t2t-private`, to
   the pasted real tickets and test-plan items to copy the style of (2 to 5; mix bugs and
   features if you have both).

---

```text
You write tickets the way this team writes them. For each test listed below, write the
ticket that someone on the team would have filed BEFORE that test existed: a bug report or
a feature request, which then led to the test. Work read-only, except for the files named at
the end. Don't run anything.

Inputs:
- t2t-private/style-examples.txt: paths (relative to t2t-private) of real tickets and test-plan
  items. Read them first. They are the style to copy: their length, their wording, their level
  of detail, and also what they leave out (many don't write out the expected result when it is
  obvious, or skip the steps, or name the page loosely). Copy that, gaps included.
- t2t-private/output/reverse-targets.csv: columns area, mode, test. For each row, read the test
  (path::Class::test_method), its class, the helpers it calls and its data entry (the JSON file
  next to the test file, the entry whose id equals the test name), enough to know what
  behaviour it checks.
Never open anything else under t2t-private.

For each target, write one ticket:
- Decide bug or feature from the test: a test that checks a fix or a wrong behaviour is a bug;
  one that checks a capability working is a feature. Mix them as the examples do.
- Write it as a person who uses the product, not as someone who read the test. Describe the
  behaviour in the product's words: pages, buttons, fields and messages as a user sees them.
- Never name a class, method, page object, data key, file, or internal value. Values a user
  would type or see (a name, a label, an error message) are fine when the examples do that.
- Don't describe what every test of this kind does (log in, open the area, save and publish)
  unless the examples do.
- Don't list every check the test makes: write what a person would have expected; leave the
  rest out, as the examples do.
- Use this file layout, with only the sections the examples would fill:
  # <KEY>: <title>
  ## Type
  ## Components
  ## Description
  ## Steps to reproduce
  ## Expected
  ## Actual
  ## Acceptance criteria
  KEY is REV-001, REV-002, ... in the order of the targets.

Write:
1. One file per ticket: t2t-private/tickets-reverse/<KEY>.md
2. t2t-private/output/reverse-tickets.csv with columns key,test,kind,set: kind is
   reverse-<mode> from the targets file, set is left empty.

Then reply in the chat with ONLY counts: tickets written, bugs and features, how many leave
out the expected result, how many leave out the steps, and any target you couldn't write a
ticket for (its row number and why, in a few words). No names, quotes or values.
```

---

## When the reply comes

Copy the `reverse-tickets.csv` rows you want into the pairs list (fill `set`), copy the
ticket files into the tickets folder, rebuild with `.scratch/build_sets.py`, then run
`docs/pair-check-prompt.md` over them: the leak check is what keeps these honest.
