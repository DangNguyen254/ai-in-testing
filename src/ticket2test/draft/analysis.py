"""Code checks on the ticket analysis (``draft.analysis``, P19 step 1).

A clue marked "quoted" must carry words the ticket really has: its quote is looked up in the
ticket text (case and spacing ignored). One that isn't found is kept as "inferred" with no quote,
and counted, so a paraphrase is never shown to the reviewer as the ticket's own words.
"""

from __future__ import annotations

import re

from ticket2test.models.draft import Clue, Mechanism, TicketAnalysis

_SPACE = re.compile(r"\s+")


def _norm(text: str) -> str:
    return _SPACE.sub(" ", text).strip().lower()


def check_quotes(analysis: TicketAnalysis, ticket_text: str) -> tuple[TicketAnalysis, int]:
    """The analysis with every unfound quote turned into an inferred clue, and how many."""
    haystack = _norm(ticket_text)
    unfound = 0

    def fix(clue: Clue) -> Clue:
        nonlocal unfound
        if clue.source != "quoted":
            return clue.model_copy(update={"quote": ""}) if clue.quote else clue
        if clue.quote and _norm(clue.quote) in haystack:
            return clue
        unfound += 1
        return clue.model_copy(update={"source": "inferred", "quote": ""})

    lists = ("action", "expected", "preconditions", "literals", "where", "context", "data",
             "links", "strength")  # fmt: skip
    update: dict[str, object] = {name: [fix(c) for c in getattr(analysis, name)] for name in lists}
    m = analysis.mechanism
    update["mechanism"] = Mechanism(
        operation=fix(m.operation),
        object_kind=fix(m.object_kind),
        check_kind=fix(m.check_kind),
        outcome=m.outcome,
    )
    update["area"] = fix(analysis.area)
    return analysis.model_copy(update=update), unfound
