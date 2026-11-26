"""Agent 2 for a new area (lever B, 2026-11-23): a helper method on the generated test's own new
class, for a step no existing member does.

In a new area the helpers its tests would call don't exist yet (on the cold set, 34 of the 85
calls R1 missed on real tickets were such helpers). When the writer lists a ``helper`` it
needs and leaves a NEEDS placeholder, and the helper belongs on the new class (or on one of
its bases, or on nothing), the model writes that one method for the new class from what
exists: the class's bases' members and the suite's page-object chains. Code checks it the
way agent 2 checks any member (only it is added, only existing names are used), findings go
back to the model at most ``proposals.max_repairs`` times, and the test is then written again
with the helper in its class. Nothing in the repo changes; the review checklist names the
helper as new code.
"""

from __future__ import annotations

import ast
import textwrap

from ticket2test.config import Settings
from ticket2test.index.indexer import IndexData
from ticket2test.index.tokens import tokenize
from ticket2test.llm.base import LLMClient, LLMError, LLMRequest, Message
from ticket2test.llm.factory import model_name
from ticket2test.llm.schema import strict_schema
from ticket2test.llm.structured import StructuredOutputError, complete_structured
from ticket2test.models.gaps import MissingPiece
from ticket2test.models.generated import GeneratedTest
from ticket2test.models.proposal import Proposal, ProposalResponse
from ticket2test.prompts import PromptTemplate, load_prompt
from ticket2test.proposals.apply import NEW_CLASS
from ticket2test.proposals.check import check_patched, insert_member
from ticket2test.proposals.helper_checks import argument_findings, effect_findings, parse_helper
from ticket2test.security.scrubber import scrub_code
from ticket2test.style.python import FormatError, format_python

_MAX_INHERITED = 60
_MAX_CHAINS = 25
STUB_FINDING = "no listed member does the step: the helper would only raise; kept as a gap"


def is_stub(code: str) -> bool:
    """True when the helper does nothing but raise (``NotImplementedError("NEEDS: ...")``):
    accepted, it would only move the test's placeholder into a method (2026-11-24: 42 of 46
    accepted helpers on the cold set were such stubs, and the tests called them instead of
    keeping their steps). A helper with real calls and a NEEDS raise for one part is kept."""
    try:
        tree = ast.parse(textwrap.dedent(code).strip("\n"))
    except SyntaxError:
        return False
    fn = next((n for n in tree.body if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef)), None)
    if fn is None:
        return False
    body = [
        s
        for s in fn.body
        if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))
        and not isinstance(s, ast.Pass)
    ]
    return bool(body) and all(isinstance(s, ast.Raise) for s in body)


def split_helper_rows(
    pieces: list[MissingPiece], generated: GeneratedTest, index: IndexData
) -> tuple[list[MissingPiece], list[tuple[str, MissingPiece]]]:
    """The writer's ``helper`` rows that belong on its new class: owned by that class, by one
    of its bases, or by nothing. Returns the other rows, and (new class, row) pairs."""
    try:
        tree = ast.parse(generated.code)
    except SyntaxError:
        return pieces, []
    repo = {c.name for c in index.catalog.classes.values()}
    new = {
        n.name: {ast.unparse(b).rsplit(".", 1)[-1] for b in n.bases}
        for n in tree.body
        if isinstance(n, ast.ClassDef) and n.name not in repo
    }
    if not new:
        return pieces, []
    first = next(iter(new))
    keep: list[MissingPiece] = []
    helpers: list[tuple[str, MissingPiece]] = []
    for piece in pieces:
        owner = piece.owner.rsplit(".", 1)[-1] if piece.owner else ""
        if piece.kind != "helper" or "." in piece.owner.removeprefix("self."):
            keep.append(piece)
        elif owner in new:
            helpers.append((owner, piece))
        elif owner == "" or any(owner in bases for bases in new.values()):
            target = next((c for c, bases in new.items() if owner in bases), first)
            helpers.append((target, piece))
        else:
            keep.append(piece)
    return keep, helpers


def propose_helpers(
    rows: list[tuple[str, MissingPiece]],
    generated: GeneratedTest,
    index: IndexData,
    settings: Settings,
    client: LLMClient,
) -> list[Proposal]:
    """A helper proposal for each row, at most ``proposals.max_per_ticket``."""
    prompt = load_prompt(settings.proposals.helper_prompt, settings.paths.prompts_dir)
    seen: set[str] = set()
    out: list[Proposal] = []
    for class_name, piece in rows:
        if piece.name in seen or len(out) >= settings.proposals.max_per_ticket:
            continue
        seen.add(piece.name)
        out.append(_one(class_name, piece, generated, index, settings, client, prompt))
    return out


def _bases(tree: ast.Module, class_name: str, index: IndexData) -> tuple[str, frozenset[str]]:
    """The new class's first base the catalog has (qualname, or ""), and its own members."""
    node = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == class_name)
    own = frozenset(
        n.name for n in node.body if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef)
    )
    for base in node.bases:
        entry = index.catalog.class_named(ast.unparse(base).rsplit(".", 1)[-1])
        if entry is not None:
            return entry.qualname, own
    return "", own


def _one(
    class_name: str,
    piece: MissingPiece,
    generated: GeneratedTest,
    index: IndexData,
    settings: Settings,
    client: LLMClient,
    prompt: PromptTemplate,
) -> Proposal:
    model = model_name(settings, "propose")
    proposal = Proposal(
        owner_class=f"{NEW_CLASS}{class_name}",
        member=piece.name,
        kind="method",
        file_path=generated.file_name,
        needed_for=piece.needed_for,
        prompt_version=prompt.version,
        model=model,
    )
    before = generated.code
    try:
        tree = ast.parse(before)
        base, own = _bases(tree, class_name, index)
    except (SyntaxError, StopIteration) as exc:
        proposal.findings = [f"the new class can't be read: {exc}"]
        return proposal
    user = _user_text(prompt, class_name, piece, before, base, index, settings)
    messages = [Message(role="system", content=prompt.system), Message(role="user", content=user)]
    for _ in range(settings.proposals.max_repairs + 1):
        request = LLMRequest(
            messages=tuple(messages),
            temperature=settings.llm.temperature,
            seed=settings.llm.seed,
            json_schema=strict_schema(ProposalResponse),
            model=model,
        )
        try:
            result = complete_structured(
                client, request, ProposalResponse, settings.llm.max_retries_on_bad_json
            )
        except StructuredOutputError as exc:
            proposal.attempts += exc.attempts
            proposal.findings = [f"no valid reply: {exc}"]
            return proposal
        except LLMError as exc:
            proposal.findings = [f"LLM call failed: {exc}"]
            return proposal
        proposal.attempts += result.attempts
        reply = result.value
        proposal.code, proposal.rationale = reply.code, reply.rationale
        if is_stub(reply.code):  # nothing listed does the step: the row stays a gap
            proposal.findings = [STUB_FINDING]
            return proposal
        findings = _check(reply.code, proposal, before, class_name, base, own, index, settings)
        if not findings and settings.proposals.helper_checks:
            findings = helper_findings(proposal.code, before, index, base, settings)
        if reply.kind != "method":
            findings.append("a helper of the test class is a method, called where the step is")
        proposal.findings = findings
        if not findings:
            proposal.ok = True
            return proposal
        messages += [
            Message(role="assistant", content=reply.model_dump_json()),
            Message(
                role="user",
                content="The helper fails these checks; send it again, fixed:\n"
                + "\n".join(f"- {f}" for f in findings),
            ),
        ]
    return proposal


def helper_findings(
    code: str, test_code: str, index: IndexData, base: str, settings: Settings
) -> list[str]:
    """``proposals.helper_checks``: the helper's calls against the suite's definitions, and
    whether the test can observe it (``proposals.helper_checks`` module)."""
    fn = parse_helper(code)
    if fn is None:
        return []
    v = settings.validation
    return [
        *argument_findings(fn, test_code, index, base),
        *effect_findings(fn, test_code, [v.assertion_object, *v.extra_assertion_objects]),
    ]


def _check(
    code: str,
    proposal: Proposal,
    before: str,
    class_name: str,
    base: str,
    own: frozenset[str],
    index: IndexData,
    settings: Settings,
) -> list[str]:
    member = scrub_code(textwrap.dedent(code).strip("\n")).text
    try:
        member = format_python(member + "\n", settings.style.python, []).rstrip("\n")
        after = insert_member(before, class_name, member)
    except (SyntaxError, ValueError, FormatError) as exc:
        return [f"the helper does not parse on its own: {exc}"]
    proposal.code = member
    return check_patched(
        before, after, class_name, proposal.member, "method", index.catalog, base, own
    )


def _user_text(
    prompt: PromptTemplate,
    class_name: str,
    piece: MissingPiece,
    source: str,
    base: str,
    index: IndexData,
    settings: Settings | None = None,
) -> str:
    catalog = index.catalog
    inherited = [
        f"- {name} ({member.kind}, from {owner.name})"
        for name, (owner, member) in sorted(catalog.members_of(base).items())
        if not name.startswith("_")
    ] if base else []  # fmt: skip
    if len(inherited) > _MAX_INHERITED:
        rest = len(inherited) - _MAX_INHERITED
        inherited = [*inherited[:_MAX_INHERITED], f"- ... and {rest} more"]
    words = set(tokenize(f"{piece.name} {piece.needed_for}"))
    chains = sorted(
        catalog.chains,
        key=lambda c: (-len(words & set(tokenize(c.chain))), c.chain.count("."), c.chain),
    )[:_MAX_CHAINS]
    values = {
        "class_name": class_name,
        "test_code": scrub_code(source).text,
        "inherited": "\n".join(inherited) or "(none)",
        "chains": "\n".join(f"- self.{c.chain} ({c.kind})" for c in chains) or "(none)",
        "member": piece.name,
        "needed_for": piece.needed_for or "(not given)",
    }
    if "{{framework}}" in prompt.user:
        values["framework"] = framework_text(piece, base, index, settings)
    return prompt.render_user(**values)


def framework_text(
    piece: MissingPiece, base: str, index: IndexData, settings: Settings | None
) -> str:
    """The framework code near the base for this gap (``proposals.helper_candidates:
    near_base``), one line each; "(none)" otherwise."""
    if settings is None or settings.proposals.helper_candidates != "near_base" or not base:
        return "(none)"
    from ticket2test.proposals.nearbase import near_base
    from ticket2test.suitemodel.cache import model_for

    model = model_for(index, settings)
    gap = f"{piece.name} {piece.needed_for}"
    found = near_base(model, base, gap, settings.proposals.helper_candidate_count)
    return "\n".join(c.line() for c in found) or "(none)"
