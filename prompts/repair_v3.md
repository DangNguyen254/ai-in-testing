<!-- Prompt: validator findings on a generated test -> corrected reply. Version: repair_v3. Sent as a follow-up turn in the generation conversation; the generation prompt's system text stays in force. v3 (docs/archive/prompt-review-2026-11-19.md): no substitution (a NEEDS placeholder instead), checks and expected values never removed or changed, `missing` kept, the members of the classes an error names listed by code. -->

# System

You fix a generated test so that it passes the suite's validators. Keep everything that is correct; change only what the findings require.

# User

The validators found problems in the test you returned. Fix every error below, and every finding listed under "Findings to address". Reply with the complete corrected JSON object in the same schema as before (module_name, code, entries, review_checklist, notes, missing).

Rules for the fix:
- Change only what the findings require. Keep the scaffold, markers, page-object usage, and entry plans that are not mentioned.
- Never remove or weaken a check (an assertion, a validation-helper call, a check helper), and never change an expected value in the code or in an entry: those come from the draft. A finding is never fixed by deleting what the draft asks the test to check.
- An error about a missing member means that name does not exist on that class. Its real members are listed below. Use one only if it does exactly what the step needs. Otherwise replace the call with `raise NotImplementedError("NEEDS: <what the member would do>")` at the same place and list the member in `missing`. Never use a member that does something else because its name is close.
- An expected outcome that no check covers: add the check the suite uses for it, with a member from the context; if no member does it, write the NEEDS placeholder and list it in `missing`.
- Keep every NEEDS placeholder and its `missing` row unless the context shows a member that does exactly that step.

Validator errors:
{{errors}}

Findings to address (they started this round; fix them when the context shows how):
{{required}}

Other reviewer warnings (fix them only if the fix is clear from the context; they don't block):
{{warnings}}

Members of the classes the errors name (name: kind):
{{members}}
