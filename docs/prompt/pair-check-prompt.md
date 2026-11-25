# Prompt: check ticket-test pairs (light, we are short on tickets)

A session that reads the real suite checks each pair in one list and adds the result to the
pairs list. Lenient on purpose: tickets are scarce, so it drops a pair only when it can't be
used at all. Replaces `docs/prompt/golden-set-prompt.md` (stricter, and it took parked tests as
references).

Before each round, code writes `t2t-private/output/to-check.csv` with exactly the pairs to
check this round (nothing else is read). Run the prompt in a **new** session opened on the
real suite's folder. Paste everything between the lines, unchanged.

---

```text
You are helping a Quality Engineer pair tickets with the automated tests written for them in
this repository. Tickets are scarce: keep every pair that can be used, and drop one only for
the reasons listed below. Work read-only, except for the two files named at the end. Don't
run anything.

Input: t2t-private/output/to-check.csv, one row per pair, columns:
- key: the pair's name;
- ticket_file: the ticket's file (a full path);
- test: the test, as path::Class::test_method. When it is empty, find the test yourself: the
  test in the "area" folder written for this ticket's case (search that folder for the
  behaviour the ticket describes);
- area: a test folder;
- kind: real, test-plan, or reverse-... (written afterwards from the test).
Read only the files this list names and the suite's code. Never open anything else under
t2t-private.

Many tickets have no Expected and no Actual section. That is normal and never a reason to drop
or downgrade a pair: read the expected result from the title and description ("Rule not saved
after edit" means it should be saved after edit; "the button does nothing" means it should
work).

For each row, read the ticket and the test (and enough of its class and data entry to see what
it checks), then:
1. covers: "yes" if the test checks the behaviour the ticket is about, also when it checks more,
   or checks it in its own way; "no" if it tests a different behaviour (or, for an empty test,
   if no test in the area does it).
2. clear: "yes" if a reader can tell what to do and what should be true at the end, from any
   part of the ticket, the title included; steps may be loose or only implied. "no" only if
   neither can be told at all.
3. near-twins: other tests the answer could be copied from: a test that differs from this one
   only in a value or two, or an older or newer copy of the same test in another class or file.
   List them as path::Class::test_method (or a whole file path). Not merely tests of the same
   area: those are fine. Empty when there are none.
4. leak, only for kind reverse-...: "yes" if the ticket names what a real ticket wouldn't
   (class, method, page-object or data-key names, internal values or paths, the exact check),
   else "no". User-visible labels and values a user would type are fine.
5. verdict:
   - "keep" when covers is yes;
   - "keep (unclear)" when covers is yes and clear is no (still useful, as a ticket that says
     too little);
   - "drop" only when covers is no, the ticket isn't about a behaviour (a refactor, a
     deployment or triage item), the test is switched off for a reason unrelated to the
     ticket, or leak is yes.

Write:
1. Add one row per pair to t2t-private/output/pairs-checked.csv (columns key,test,kind,set,
   verdict,hide; create it with that header if it doesn't exist; never change rows already
   there): key and kind from the list; test as found; set empty; hide is the near-twins
   separated by "; ".
2. Add the same pairs to t2t-private/output/pair-check.md: the verdict and one line of why
   (what in the test matches the ticket, or why it was dropped).

Then reply in the chat with ONLY the row numbers of to-check.csv (1, 2, ...) and the short
words (covers, clear, how many near-twins, leak where checked, verdict), one line per pair,
and totals. No names of classes, helpers, files, keys, values, tickets or features, and no
quotes.
```

---

## When the reply comes

Code reads `pairs-checked.csv` for the next step (redrawing reverse targets so they avoid the
real pairs' test files, or building the sets with `.scratch/build_sets.py`). Keep the counts
in the status doc.
