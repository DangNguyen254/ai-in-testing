"""Use accepted proposals for a second generation: in memory only, never on disk.

The catalog gets each proposed member (so the validators accept it), and the generator gets the
members' code as context (so it uses them instead of working around the gap). The repo and the
stored index are untouched; the reviewer applies the patch.
"""

from __future__ import annotations

from ticket2test.index.catalog import ChainEntry, Member
from ticket2test.index.indexer import IndexData
from ticket2test.models.proposal import Proposal

NEW_CLASS = "new:"  # owner_class prefix of a helper for the generated test's own new class


def direct_call(proposal: Proposal) -> str | None:
    """The one existing call a new-class helper only forwards to, or None."""
    from ticket2test.proposals.helper_checks import wrapped_call

    if not proposal.ok or not proposal.owner_class.startswith(NEW_CLASS):
        return None
    called = wrapped_call(proposal.code)
    return None if called is None or called == f"self.{proposal.member}" else called


def with_proposals(index: IndexData, proposals: list[Proposal]) -> IndexData:
    """A copy of the index whose catalog has every accepted proposal's member."""
    catalog = index.catalog
    classes = dict(catalog.classes)
    chains = list(catalog.chains)
    for proposal in proposals:
        entry = classes.get(proposal.owner_class)
        if not proposal.ok or proposal.kind is None or entry is None:
            continue
        member = Member(name=proposal.member, kind=proposal.kind, line=entry.line)
        members = {**entry.members, proposal.member: member}
        classes[entry.qualname] = entry.model_copy(update={"members": members})
        chains += [
            ChainEntry(chain=f"{c.chain}.{proposal.member}", kind=proposal.kind, owner=c.type)
            for c in catalog.chains
            if c.type == entry.qualname
        ]
    patched = catalog.model_copy(update={"classes": classes, "chains": chains})
    return index.model_copy(update={"catalog": patched})


def proposal_context(proposals: list[Proposal], wrappers: bool = False) -> str:
    """The accepted members, as text for the generator's context. ``wrappers``
    (``proposals.helper_checks``): a new-class helper that only forwards to one existing call
    is offered as that call, to make in the test itself, not as a helper."""
    direct = {p.member: w for p in proposals if wrappers and (w := direct_call(p))}
    blocks = [
        f"`{p.owner_class.rsplit('.', 1)[-1]}.{p.member}` ({p.kind}), proposed for this ticket "
        f"and pending review. Use it where the test needs it:\n```python\n{p.code.strip()}\n```"
        for p in proposals
        if p.ok and not p.owner_class.startswith(NEW_CLASS)
    ]
    helpers = [
        f"`{p.member}`, for the new test class `{p.owner_class.removeprefix(NEW_CLASS)}`: put "
        f"this method in that class as it is (any import lines at the top of its body go to "
        f"the module's imports instead), and call `self.{p.member}(...)` where the step "
        f"needs it, instead of a NEEDS placeholder:\n```python\n{p.code.strip()}\n```"
        for p in proposals
        if p.ok and p.owner_class.startswith(NEW_CLASS) and p.member not in direct
    ]
    calls = [
        f"For `{p.needed_for or p.member}`: no helper is needed; call `{direct[p.member]}(...)` "
        f"in the test where the step is, as this would have (any import line goes to the "
        f"module's imports):\n```python\n{p.code.strip()}\n```"
        for p in proposals
        if p.ok and p.member in direct
    ]
    parts = []
    if blocks:
        parts.append(
            "New page-object/helper members (not in the suite yet):\n\n" + "\n\n".join(blocks)
        )
    if helpers:
        parts.append(
            "New helpers for your test class (written for this ticket):\n\n" + "\n\n".join(helpers)
        )
    if calls:
        parts.append("Existing calls that do a step:\n" + "\n".join(f"- {c}" for c in calls))
    return "\n\n".join(parts)
