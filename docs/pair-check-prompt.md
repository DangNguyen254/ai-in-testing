# Prompt: check each ticket-test pair of the new sets

For the training and validation sets: a session that reads the real suite checks, for each
pair, that the test answers the ticket and that the ticket says enough, and for the
reverse-written pairs, that the ticket doesn't leak the test's details. Run it in a **new**
session opened on the real suite's folder, after pasting the tickets and before writing the
pairs list: it finds the pasted tickets itself (split cases included) and writes the list.
Paste everything between the lines, unchanged.

---

```text
You are a Quality Engineer reviewing pairs of (ticket, automated test) in this repository.
Work read-only, except for the three files named at the end. Don't run anything.

Inputs:
- t2t-private/output/golden-candidates.csv: candidate tickets whose test side is already
  checked. Use the rows whose "verdict" is good or maybe, and their columns "id" and "area".
- The pasted tickets: the folder named by "tickets_dir" in t2t-private/golden.json. A ticket
  is pasted as <id>.md, or split into cases as <id>-001.md, <id>-002.md, ... (one ticket, one
  case per file). Each pasted file is one pair. Ignore candidates with no pasted file.
- t2t-private/output/ticket-ids.csv: the tests that cite each id (rows with that "id" whose
  "kinds_here" includes docstring or comment; the test is file::class::test). For a pair, the
  test is the one of these that checks that file's case; if several do, pick the closest and
  say so.
- For each test: read it, its class (setup, decorators, bases), the helpers it calls, and its
  data entry (the JSON file next to the test file, the entry whose id equals the test name).
Number the pairs p01, p02, ... in the order of the file names. Never open anything else under
t2t-private.

For each pair, decide:
1. covers: does the test check what the ticket asks? "yes", "partly" (it checks part of it, or
   checks it another way), or "no" (it tests something else). One sentence why.
2. expected: is what should be true at the end "stated" in the ticket, "implied" (obvious from
   the title or description, e.g. "the button does nothing" means it should work), or
   "missing"?
3. steps: is what to do "stated", "implied", or "missing"?
4. extra: how many things the test does or checks that the ticket neither says nor implies
   (a value, a case, a check, a starting state), not counting what every test of its class
   does (log in, open the area, save and publish).
5. Only for tickets written afterwards from a test (not the case here unless told): leak: does
   the ticket name anything a real ticket wouldn't: class, method, page-object or data-key names, internal values or paths, the exact check?
   "yes" (list what) or "no". User-visible labels and values a user would type are fine.
6. verdict: "keep", "keep as insufficient-info" (the ticket really says too little), or "drop"
   (covers is "no", or a reverse ticket leaks).

Write all three:
0. t2t-private/output/pairs-checked.csv with columns key,test,kind,set,verdict: key is the
   pasted file's name without .md, test is path::Class::test_method, kind is real, set is
   empty, verdict as below. One row per pair.
1. t2t-private/output/pair-check.json, exactly this shape:
   {"pairs": {"<id>": {"covers": "...", "expected": "...", "steps": "...", "extra": 0,
     "leak": "no", "verdict": "...", "why": "..."}}}
   (leak "n/a" for real and test-plan pairs)
2. t2t-private/output/pair-check.md: the same, readable.

Then reply in the chat with ONLY pair ids and the short words above (covers, expected, steps,
extra, leak, verdict), one line per pair, and totals. No names of classes, helpers, files,
keys, values, tickets or features, and no quotes.
```

---

## When the reply comes

`t2t-private/output/pairs-checked.csv` is the pairs list: delete the `drop` rows, fill `set`
(train or val; the cases of one ticket in the same set), fix `kind` where an item is
test-plan, then build with `.scratch/build_sets.py`. Keep the counts in the status doc. `extra` is a first measure of
how much a person adds beyond the ticket, per pair and by source.
