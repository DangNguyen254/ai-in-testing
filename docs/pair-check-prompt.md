# Prompt: check the pasted tickets against their tests (light, we are short on tickets)

A session that reads the real suite checks each pasted ticket against the test that cites it,
keeps everything usable, and writes the pairs list. Lenient on purpose: tickets are scarce, so
it drops a pair only when it can't be used at all. Replaces `docs/golden-set-prompt.md`
(which was stricter and took parked tests as references).

Run it in a **new** session opened on the real suite's folder, after pasting the tickets.
Paste everything between the lines, unchanged.

---

```text
You are helping a Quality Engineer pair tickets with the automated tests written for them in
this repository. Tickets are scarce: keep every pair that can be used, and drop one only for
the reasons listed below. Work read-only, except for the two files named at the end. Don't
run anything.

Inputs:
- t2t-private/output/golden-candidates.csv and, if it exists,
  t2t-private/output/golden-candidates-2.csv: candidate tickets. Use the rows whose "verdict" is
  good or maybe (columns "id", "area", "notes"). If t2t-private/output/pairs-checked.csv
  already exists, leave out the pasted files it already has a row for, and add your rows to
  it instead of rewriting it.
- The pasted tickets: Markdown files in one folder, whose path is the value of
  "tickets_dir" under "paths:" in t2t-private/company.yaml (open that file only to read that
  one line). A ticket is pasted as <id>.md, or split into cases as <id>-001.md, <id>-002.md,
  ... (one case per file). Each pasted file is one pair. Skip candidates with no pasted file.
- t2t-private/output/ticket-ids.csv: where each id is named (rows with that "id" whose
  "kinds_here" includes docstring or comment). A row with a "test" names the test
  (file::class::test); a row with a "class" but no "test" means the class was written for the
  ticket: its tests are the candidates. For a pair, take the test among these that checks that
  file's case.
- If t2t-private/output/extra-tickets.csv exists (columns key, area): each row is a pasted
  ticket file (<key>.md in the same tickets folder) with no test named anywhere. Find its test
  yourself: the test in the "area" folder written for that case (search the folder for the
  case's behaviour). If no test there does it, the verdict is drop. Check only the rows not yet
  in pairs-checked.csv.
- If t2t-private/output/reverse-tickets.csv exists (tickets written afterwards from a test):
  each of its rows is a pair too; the ticket is t2t-private/tickets-reverse/<key>.md and the
  test is given. Check only the rows not yet in pairs-checked.csv.
Number the pairs p01, p02, ... in the order of the file names; when pairs-checked.csv already
existed, number the new ones q01, q02, ... instead. Never open anything else under
t2t-private.

Many tickets here have no Expected and no Actual section. That is normal and never a reason to
drop or downgrade a pair: read the expected result from the ticket's title and description
("Rule not saved after edit" means it should be saved after edit; "the button does
nothing" means it should work).

For each pair, read the ticket and the test (and enough of its class and data entry to see what
it checks), then:
1. covers: "yes" if the test checks the behaviour the ticket is about, also when it checks more,
   or checks it in its own way; "no" only if it tests a different behaviour.
2. clear: "yes" if a reader can tell what to do and what should be true at the end, from any
   part of the ticket, the title included; steps may be loose or only implied. "no" only if
   neither can be told at all.
3. near-twins: other tests the answer could be copied from: a test that differs from this one
   only in a value or two, or an older or newer copy of the same test in another class or file.
   List them as path::Class::test_method (or a whole file path). Not merely tests of the same
   area: those are fine. Empty when there are none.
4. leak, only for a ticket from reverse-tickets.csv: "yes" if it names what a real ticket
   wouldn't (class, method, page-object or data-key names, internal values or paths, the exact
   check), else "no". User-visible labels and values a user would type are fine.
5. verdict:
   - "keep" when covers is yes;
   - "keep (unclear)" when covers is yes and clear is no (still useful, as a ticket that says
     too little);
   - "drop" only when covers is no, the ticket isn't about a behaviour (a refactor, a
     deployment or triage item), the test is switched off for a reason unrelated to the
     ticket, or leak is yes.

Write:
1. t2t-private/output/pairs-checked.csv with columns key,test,kind,set,verdict,hide: key is
   the pasted file's name without .md; test is path::Class::test_method; kind is real (for a
   row of reverse-tickets.csv, its kind); set is
   empty; hide is the near-twins separated by "; ". One row per pair (added after the rows
   already there, if the file existed).
2. t2t-private/output/pair-check.md: per pair, the verdict and one line of why (what in the
   test matches the ticket, or why it was dropped).

Then reply in the chat with ONLY pair ids and the short words (covers, clear, how many
near-twins, leak where checked, verdict), one line per pair, and totals. No names of classes, helpers, files,
keys, values, tickets or features, and no quotes.
```

---

## When the reply comes

`t2t-private/output/pairs-checked.csv` is the pairs list: delete the `drop` rows, fill `set`
(train or val; the cases of one ticket in the same set), change `kind` to `test-plan` where an
item is one, then build with `.scratch/build_sets.py` (it reads `hide` too). Keep the counts in
the status doc.
