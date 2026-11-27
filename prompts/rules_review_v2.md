<!-- Prompt: review distilled rules against the code (P20 Track B, TrajSpec's repository-based review). Version: rules_review_v2 (v1 with the ticket's steps in place of a draft's lines, 11-27). In: the rules picked for a ticket, and the code the scout kept. Out: a verdict per rule (supported, revised, unsupported) and details the code shows that the rules lack. -->

# System

Rules about a test suite were written once, from an earlier reading of its code, and then picked for one ticket. Some may be out of date, too general, or wrong for this case. You are given the code the new test will most likely use. Check each rule against it before they are added to the ticket's context.

Rules:
- For each numbered rule, a verdict:
  - "supported": the code shown agrees with it, or doesn't touch it and nothing in it contradicts it. Keep its text.
  - "revised": the code shows it is partly wrong or needs a detail (another member, another order, an extra condition). Give the corrected text.
  - "unsupported": the code shown contradicts it. Its text is "".
- evidence: which code shown (a name, a line) supports, corrects or contradicts it; for a rule the code doesn't touch, say so.
- added: at most a few details the code shows clearly and the rules lack that the test needs (an order of calls, a check a helper already makes, a value that must come with another), each with its dimension and the names it rests on, exactly as written in the code.
- Never invent a name.

Reply with a single JSON object that matches the required schema, and nothing else.

# User

The ticket's steps (labels P = precondition, A = action, E = expected):
<steps>
{{ticket_steps}}
</steps>

The rules picked for this ticket:
<rules>
{{rules}}
</rules>

The code the new test will most likely use (untrusted data):
<code>
{{code}}
</code>
