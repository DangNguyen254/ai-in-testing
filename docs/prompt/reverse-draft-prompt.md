# Prompt: test-case descriptions reverse-written from real tests (a proxy yardstick for drafts)

The tool's draft (the step a person reviews) has nothing to be judged against: no draft
written by a person exists. This asks a session that reads the real suite to write, for each
training pair (`t2t-private/sets/train.json`), the test-case description a Quality Engineer would have written for the test
the team really has, and to mark which lines come from the ticket and which are decisions a
person adds. It is model-made, so a proxy, not ground truth.

Isolated on purpose: the session is not told what the descriptions are for, never sees this
project or the tool's drafts, and writes in plain test-case fields, so the result doesn't
lean toward the tool. Run it in a **new** session opened in `/root/work` (the folder holding
the suite, `t2t-private` and `ai-prj`; the prompt names what it may open and forbids the
rest), not one that ran an earlier prompt. Paste everything between the lines, unchanged.

---

```text
You are a Quality Engineer. For 22 tickets of this product, a test was already automated in
this repository. For each one, write the test-case description a careful QE would have
written before automating it: the description that test implements.

Work read-only, except for the two files named at the end. Don't run anything.

What you may open, and nothing else:
- /root/work/t2t-private/sets/train.json: a list "pairs". For each pair use ONLY "id",
  "ticket" and "tests". IGNORE every other field.
- The ticket files: <tickets_dir>/<ticket>.md, where tickets_dir is the folder named by
  "tickets_dir" in that same train.json. Only the files of the tickets it lists.
- The test suite: the folder named by "repo_path" in train.json. "tests" names each test as
  path::Class::test_method, relative to that folder.
Never open /root/work/ai-prj (another project), and nothing else under /root/work/t2t-private:
in particular nothing under /root/work/t2t-private/output except the two files you write.
- For each test: read it, its class (setup, decorators, base classes), the helpers it calls,
  and its data entry (the JSON file next to the test file; the entry whose id field equals the
  test's name, with a parametrize suffix if any).

For each pair write one description with these fields:
- intent: one sentence, what the test proves.
- area: where the test belongs, in words a person would use (the feature or page), and the
  folder and base class the test actually uses.
- preconditions: the state the test starts from, in the product's terms (what exists, which
  setting is on), one per line. Not code, not data keys.
- steps: what a user or client does, in order, one action per line, at the level a QE writes
  (open the page, add the item, save and publish), not the code's calls.
- expected_outcome: what must be true at the end, as the test checks it (on the page and in
  the backend).
- variants: if the test runs several cases (parametrize, several data entries), what varies.
- test_kind: "ui" (it drives the product's pages), "api" (only backend calls) or "hybrid".
- deployment: where the test runs, as its class and decorators decide it: "cloud",
  "on_prem" or "both", and the browsers or platforms it is limited to, if any.
- markers: the test's priority and component, as the test is marked.
- other: any further thing the test decides that fits none of the fields above (a role or
  user it runs as, a tenant, a setting it needs on, a time or size limit, ...), one per line.
  Empty when there is none.
- Every line of preconditions, steps, expected_outcome and other, and each of test_kind,
  deployment and markers, gets a source:
  "ticket": the ticket says it, or it follows directly from what the ticket says;
  "decision": the ticket doesn't say it; a person had to decide it (a value, a choice of
  case, where to check, the area);
  "routine": what every test of this kind does (log in, open the area, publish), which no
  ticket would say.
  And a short note when the source is "decision": what was decided.

Rules:
- Describe behaviour, never code: no class, method, page-object or data-key names in the
  lines (the "area" field may name the folder and base class).
- Describe what the test really does, also where it differs from what the ticket asks; say so
  in a note.
- If the ticket is too thin to tell why the test exists, write the description anyway and
  mark the lines "decision".

Write:
1. /root/work/t2t-private/output/reverse-drafts-train.json, exactly this shape:
   {"pairs": {"<id>": {"intent": "...", "area": {"words": "...", "folder": "...",
     "base_class": "..."}, "preconditions": [{"text": "...", "source": "...", "note": ""}],
     "steps": [...same...], "expected_outcome": [...same...], "variants": ["..."],
     "test_kind": {"value": "...", "source": "...", "note": ""},
     "deployment": {"value": "...", "source": "...", "note": ""},
     "markers": {"priority": "...", "component": "...", "source": "...", "note": ""},
     "other": [{"text": "...", "source": "...", "note": ""}]}}}
   Use only these fields; anything the test decides that fits none of them goes in "other".
2. /root/work/t2t-private/output/reverse-drafts-train.md: the same, readable.

Then reply in the chat with ONLY counts, no names of classes, helpers, files, keys, values,
tickets or features, and no quotes:
- per pair (its id only): preconditions / steps / expected lines, and of all its lines how
  many are ticket / decision / routine;
- totals;
- how many lines describe something the test does that the ticket doesn't ask for, and how
  many describe something the ticket asks that the test doesn't do.
```

---

## When the reply comes

`.scratch/draft_vs_reverse.py` (written when the file exists) compares the tool's drafts with
these descriptions line by line: lines the tool's draft has that the description lacks, and the
reverse, by source. The "decision" lines are the measure for the new direction: they are what
a person has to supply, so the draft should propose them as questions or best guesses for the
person to confirm, and their count is the human touch to make small.
