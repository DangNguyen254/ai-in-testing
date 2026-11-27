"""Area rules (``guide_v4``, P20 Track B, 2026-11-27): an area guide holding meaning only.

The suite model (the graph) holds the structure: classes, page chains, members, who calls what.
A rules guide holds what the graph can't: what the area's tests prove, the domain rules a ticket
doesn't state, what a helper or page action asserts or waits for, what a data value means, which
fields make a test that test. Every item names the graph nodes it rests on, and code checks
them. Written once per area by a strong model (``prompts/guide_v4.md``), then per ticket
distilled to the rules that apply and reviewed against the graph and the scout's code.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ticket2test.llm.meter import Usage

Dimension = Literal["mechanism", "check", "scope"]
FieldRole = Literal["scenario", "filler"]


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class _CutLists(_Frozen):
    @model_validator(mode="before")
    @classmethod
    def _cut_long_lists(cls, data: Any) -> Any:
        """A list longer than its limit keeps its first items instead of failing the reply
        (as ``GuideOutput``: a strong-model call is too dear to lose to one item too many)."""
        if not isinstance(data, dict):
            return data
        cut = dict(data)
        for name, field in cls.model_fields.items():
            limit = next((m.max_length for m in field.metadata if hasattr(m, "max_length")), None)
            value = cut.get(name)
            if isinstance(value, list) and limit is not None and len(value) > limit:
                cut[name] = value[:limit]
        return cut


class Rule(_Frozen):
    """A domain rule or invariant of the area, and what it rests on in the code."""

    text: str = Field(max_length=500)
    dimension: Dimension  # how the test operates / what it must check / where and with what
    rests_on: list[str] = Field(max_length=8)  # graph names: classes, Class.member, test ids


class Behaviour(_Frozen):
    """What a helper or page action does that its name and the graph don't show."""

    name: str = Field(max_length=300)  # Class.member or a function name
    does: str = Field(max_length=400)  # "asserts <what>", "waits for <what>", "checks nothing"
    side_effects: str = Field(max_length=300)  # what else it changes or reads; "" when none


class Note(_Frozen):
    text: str = Field(max_length=500)
    rests_on: list[str] = Field(max_length=8)


class FieldNote(_Frozen):
    """A data field (a key path such as ``policy.rules[].name``): scenario or filler."""

    key: str = Field(max_length=200)
    role: FieldRole  # scenario: what makes a test that test; filler: the same for most tests
    why: str = Field(max_length=300)


class RulesOutput(_CutLists):
    """The fixed outline of a rules guide (the strong model's structured output)."""

    purpose: str = Field(max_length=1200)  # what the area's tests prove, in a few sentences
    rules: list[Rule] = Field(max_length=25)
    behaviours: list[Behaviour] = Field(max_length=30)
    data_meaning: list[Note] = Field(max_length=15)  # values that only work with another block
    fields: list[FieldNote] = Field(max_length=30)
    pitfalls: list[Note] = Field(max_length=12)


class AreaRules(BaseModel):
    """A stored rules guide, after the code check."""

    model_config = ConfigDict(extra="forbid")

    area: str
    digest: str  # the area summary's digest it was built from (with the left-out tests cut)
    sources: dict[str, str]  # path -> sha256
    model: str
    prompt_version: str
    built_at: datetime
    left_out: int  # tests cut from the material (the eval's references), so it can't describe them
    input_pieces: list[str]
    input_tokens_estimate: int
    rules: RulesOutput  # after the check
    raw: RulesOutput | None = None  # as written, so the check can be re-run
    removed: list[str] = Field(default_factory=list)  # items or names dropped, with the reason
    usage: Usage | None = None
    cost_usd: float | None = None


# ---- per ticket (Track B): distilled, then reviewed ------------------------------------------


class DistilledRule(_Frozen):
    text: str = Field(max_length=500)
    dimension: Dimension
    cites: str = Field(max_length=120)  # the rules guide item it came from: "<area> rule 3"
    rests_on: list[str] = Field(max_length=8)


class Distilled(_CutLists):
    """The rules of the fetched guides that apply to this ticket (``prompts/rules_distill_v*``)."""

    rules: list[DistilledRule] = Field(max_length=20)


Verdict = Literal["supported", "revised", "unsupported"]


class RuleVerdict(_Frozen):
    number: int  # the distilled rule's number, from 1
    verdict: Verdict
    text: str = Field(max_length=500)  # the rule as it stands after the review ("" if dropped)
    evidence: str = Field(max_length=300)  # which code shown supports or contradicts it


class Added(_Frozen):
    text: str = Field(max_length=500)
    dimension: Dimension
    rests_on: list[str] = Field(max_length=8)


class Review(_CutLists):
    """The review of the distilled rules against the code (``prompts/rules_review_v*``)."""

    verdicts: list[RuleVerdict] = Field(max_length=20)
    added: list[Added] = Field(max_length=8)  # details the code shows and the rules lack


RuleSource = Literal["guide", "revised", "inferred"]


class CheckedRule(_Frozen):
    text: str
    dimension: Dimension
    source: RuleSource  # from the guide as is, revised by the review, or added from the code
    cites: str
    rests_on: list[str]


class TicketRules(BaseModel):
    """Track B's result for one ticket."""

    model_config = ConfigDict(extra="forbid")

    areas: list[str]  # the guides fetched
    rules: list[CheckedRule] = Field(default_factory=list)
    dropped: list[str] = Field(default_factory=list)  # with the reason (unknown name, review)
    llm_calls: int = 0
