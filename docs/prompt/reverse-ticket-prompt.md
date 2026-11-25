# Prompt: tickets reverse-written from tests, in the style of real ones

Fills the areas where real tickets are short. A session that reads the real suite writes,
for each target test, the ticket a person would have filed before the test existed, copying
the style of a few real tickets and test-plan items, gaps included. Isolated on purpose: it
isn't told what the tickets are for. Run it in a **new** session opened on the real suite's
folder. Paste everything between the lines, unchanged.

Before running it (both are done by code, see the status doc of 2026-11-18):
1. The targets: `.scratch/reverse_targets.py` writes `t2t-private/output/reverse-targets.csv`
   (area, mode, test) from `t2t-private/output/reverse-areas.csv` (how many per area).
2. The style: `t2t-private/style-examples.txt`, a few of the kept real tickets (one line
   each: the ticket file's path), picked by code: a mix, with one or more that leave out the
   expected result.

---

```text
You write tickets the way this team writes them. For each test listed below, write the
ticket that someone on the team would have filed BEFORE that test existed: a bug report or
a feature request, which then led to the test. Work read-only, except for the files named at
the end. Don't run anything.

Inputs:
- t2t-private/style-examples.txt: paths (full paths, or relative to t2t-private) of real
  tickets. Read them first. They are the style to copy: their length, their wording, their level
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
- Use the examples' layout: the same sections, with the same headings and in the same order
  (feature type, deployment target, browsers, and whatever else they have), each as a
  "## <heading>" section, under a first line "# <KEY>: <title>". Fill each section the way the
  examples do, from what the test shows (for a deployment target or a browser, what the test
  runs on). Leave a section empty or out when the examples often do. KEY is REV-001, REV-002,
  ... in the order of the targets.
- A test plan section, if the examples have one: write it at their level of detail, as its
  author would have before the test existed; don't copy the test's steps and checks one for
  one.
- Write what a ticket's author knew before the test existed, nothing more: don't add cases,
  values or checks the examples' level of detail wouldn't have.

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
`docs/prompt/pair-check-prompt.md` over them: the leak check is what keeps these honest.
