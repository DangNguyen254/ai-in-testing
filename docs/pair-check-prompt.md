# Prompt: check each ticket-test pair of the new sets

For the training and validation sets: a session that reads the real suite checks, for each
pair, that the test answers the ticket and that the ticket says enough, and for the
reverse-written pairs, that the ticket doesn't leak the test's details. Run it in a **new**
session opened on the real suite's folder, on `t2t-private/output/pairs-to-check.csv`
(written by `.scratch/pasted_candidates.py`, or by hand: key,test,kind,set,tickets_dir),
before the final pairs list is written. Paste
everything between the lines, unchanged.

---

```text
You are a Quality Engineer reviewing pairs of (ticket, automated test) in this repository.
Work read-only, except for the two files named at the end. Don't run anything.

Inputs:
- t2t-private/output/pairs-to-check.csv: columns key, test, kind, set, tickets_dir. One row per
  pair; number the rows p01, p02, ... in file order and use those as the pair ids. The
  ticket's text is <tickets_dir>/<key>.md. "test" names the test as path::Class::test_method.
  "kind" is how the ticket was made: real, test-plan (copied from a test plan), or
  reverse-... (written afterwards from the test).
- For each test: read it, its class (setup, decorators, bases), the helpers it calls, and its
  data entry (the JSON file next to the test file, the entry whose id equals the test name).
Never open anything else under t2t-private.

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
5. Only for kind reverse-...: leak: does the ticket name anything a real ticket wouldn't:
   class, method, page-object or data-key names, internal values or paths, the exact check?
   "yes" (list what) or "no". User-visible labels and values a user would type are fine.
6. verdict: "keep", "keep as insufficient-info" (the ticket really says too little), or "drop"
   (covers is "no", or a reverse ticket leaks).

Write:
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

Copy the rows marked `keep` (and `keep as insufficient-info`) into the pairs list, fill `set`
(train or val), fix `kind` where an item is test-plan, then build with `.scratch/build_sets.py`, and keep the counts in the status doc. `extra` is a first measure of
how much a person adds beyond the ticket, per pair and by source.
