"""Reuse first: decide how a draft becomes code, then build that, falling back when it can't.

1. the domain (a folder) and the decision (``generate/domain.py``, ``generate/reuse.py``);
   ``mode`` forces a kind instead (the CLI's ``--as``);
2. **covered**: nothing is generated; the existing test id is reported (**out_of_scope**, a
   legacy area: nothing is generated either);
3. **variant**: a new case of the target test (``generate/patch.py``; code first, one small LLM
   call only when the draft's inputs don't say which values change);
4. **method**: the generator writes the test with the target class as template, and its methods
   are spliced into that class;
5. **module**: a new test file, scaffolded from the decision's class when it has one.

A variant that can't be patched falls back to a method in the same class, and a method that
can't be spliced is kept as the new module the generator already wrote (no second LLM call).
Each fallback is recorded in the output's reasons.
"""

from __future__ import annotations

import dataclasses
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from ticket2test.config import Settings
from ticket2test.gaps import check_pieces, from_generated, from_hints
from ticket2test.generate.coverage import judge_coverage
from ticket2test.generate.domain import choose_domain
from ticket2test.generate.generator import area_in_prompt
from ticket2test.generate.newarea import area_context
from ticket2test.generate.patch import (
    PatchError,
    method_patch,
    method_retrieval,
    validate_patch,
    variant_patch,
)
from ticket2test.generate.planner import make_plan, plan_context, unmade
from ticket2test.generate.reuse import ReuseDecision, decide
from ticket2test.guides.context import area_guide_text
from ticket2test.index.catalog import ClassEntry
from ticket2test.index.indexer import IndexData
from ticket2test.llm.base import LLMClient, LLMError
from ticket2test.llm.structured import StructuredOutputError
from ticket2test.models.draft import TestCaseDraft
from ticket2test.models.gaps import GapVerdict, MissingPiece
from ticket2test.models.generated import GeneratedTest, ReuseKind
from ticket2test.models.plan import Plan
from ticket2test.models.proposal import Proposal
from ticket2test.models.retrieval import RetrievalResult
from ticket2test.proposals import propose_gaps, use_kind
from ticket2test.proposals.apply import (
    NEW_CLASS,
    direct_call,
    proposal_context,
    with_proposals,
)
from ticket2test.proposals.helpers import propose_helpers, split_helper_rows
from ticket2test.validate.repair import generate_with_repair
from ticket2test.validate.report import ValidationReport
from ticket2test.validate.suite import file_findings

Mode = Literal["auto", "variant", "method", "module"]


@dataclass
class ReuseOutcome:
    kind: ReuseKind  # what was produced (after fallbacks)
    decision: ReuseDecision  # what was decided
    generated: GeneratedTest | None = None  # None when covered
    report: ValidationReport | None = None
    notes: list[str] = field(default_factory=list)  # fallbacks taken
    guide: str = ""  # the area guide put into the context ("" when none), "(stale)" if so
    missing: list[GapVerdict] = field(default_factory=list)  # checked missing-piece candidates
    attempt_pieces: list[MissingPiece] = field(default_factory=list)  # from every attempt
    proposals: list[Proposal] = field(default_factory=list)  # agent 2 patches (opt-in)
    uses_proposals: list[Proposal] = field(default_factory=list)  # the final test uses these
    first_generated: GeneratedTest | None = None  # the test before regenerating, if replaced
    plan: Plan | None = None  # the planning step's plan (generate.planner), when it ran
    plan_unmade: list[str] = field(default_factory=list)  # planned members the test lacks


def _check_coverage(
    outcome: ReuseOutcome,
    draft: TestCaseDraft,
    index: IndexData,
    settings: Settings,
    client: LLMClient,
    conventions: str | None,
) -> tuple[ReuseKind, str | None]:
    """The model's look at whether the closest existing test already does it (when on):
    covered stops generation; partial adds what that test lacks to the context and the
    checklist. A failed call changes nothing (noted)."""
    decision = outcome.decision
    if not settings.generate.reuse.coverage_check:
        return outcome.kind, conventions
    try:
        coverage = judge_coverage(draft, decision, index, settings, client)
    except (LLMError, StructuredOutputError) as exc:
        outcome.notes.append(f"coverage check failed ({exc}); generating")
        return outcome.kind, conventions
    if coverage is None or coverage.verdict == "not_covered" or coverage.candidate is None:
        if coverage is not None:
            decision.reasons.append(f"coverage check: not covered ({coverage.reason})")
        return outcome.kind, conventions
    found = coverage.candidate
    if coverage.verdict == "covered":
        decision.kind, decision.target, decision.target_file = (
            "covered",
            found.chunk_id,
            found.file_path,
        )
        decision.test_id = found.test
        decision.reasons.append(
            f"covered by {found.test} (coverage check: {coverage.reason}); run with --as to "
            "generate anyway"
        )
        outcome.kind = "covered"
        return "covered", conventions
    missing = "; ".join(coverage.missing) or "(not named)"
    decision.reasons.append(f"partly covered by {found.test}: lacks {missing}")
    decision.review_notes.append(
        f"{found.test} already does most of this scenario ({coverage.reason}). The new test "
        f"should add what it lacks: {missing}. Consider extending {found.test} instead."
    )
    text = (
        f"## Already partly covered\n\nThe existing test {found.test} ({found.file_path}) "
        f"already does most of this draft. The new test must add what it lacks: {missing}."
    )
    return outcome.kind, f"{conventions}\n\n{text}" if conventions else text


def _generate_reusing(
    draft: TestCaseDraft,
    retrieval: RetrievalResult,
    index: IndexData,
    settings: Settings,
    client: LLMClient,
    provider: str,
    model: str,
    repo_root: Path,
    conventions: str | None = None,
    mode: Mode = "auto",
) -> ReuseOutcome:
    choice = choose_domain(retrieval, index, settings, None, draft)
    decision = decide(draft, retrieval, index, settings, choice)
    kind: ReuseKind = decision.kind if mode == "auto" else mode
    outcome = ReuseOutcome(kind=kind, decision=decision)
    if choice.domain is not None and settings.guides.use_in_generation:
        files = [f for f in (decision.target_file, (decision.target or "").split("::")[0]) if f]
        text, outcome.guide = area_guide_text(
            choice.domain.name, repo_root, index, settings, files=files
        )
        if text:
            conventions = f"{conventions}\n\n{text}" if conventions else text
    if mode != "auto" and mode != decision.kind:
        outcome.notes.append(f"--as {mode} (decided: {decision.kind})")
    if mode == "auto" and kind not in ("covered", "out_of_scope") and not choice.uncertain:
        kind, conventions = _check_coverage(outcome, draft, index, settings, client, conventions)
    if kind in ("covered", "out_of_scope"):  # nothing to generate
        return outcome

    if kind == "variant":
        target = _variant_target(decision)
        try:
            if target is None:
                raise PatchError("no parametrized test in the domain to add a case to")
            generated = variant_patch(
                draft,
                dataclasses.replace(decision, kind="variant", target=target),
                index,
                settings,
                repo_root,
                client,
                provider,
                model,
            )
            return _done(outcome, "variant", generated, index, settings, repo_root, draft)
        except PatchError as exc:
            outcome.notes.append(f"variant not possible: {exc}; trying a new method")
            kind = "method"

    area = _confirmed_area(draft, index, settings) if kind in ("method", "module") else None
    if area is not None:  # a confirmed new area: a module there, on the area's base
        outcome.notes.append(f"new area: a module in its folder on its base {area[0].name}")
        kind = "module"
        if not area_in_prompt(settings):  # older prompts read the area as instruction text
            text = area_context(area[0], index, area[1])
            conventions = f"{conventions}\n\n{text}" if conventions else text

    if settings.generate.planner.enabled and kind in ("method", "module"):
        outcome.plan = _plan(
            outcome, draft, decision, kind, retrieval, index, settings, client, repo_root, area
        )
        text = plan_context(outcome.plan, draft) if outcome.plan is not None else ""
        if text:
            conventions = f"{conventions}\n\n{text}" if conventions else text

    if kind == "method" and area is None:
        method = _method_target(decision)
        if method is None:
            outcome.notes.append("no class to add a method to; writing a new module")
        else:
            class_name, file_path = method
            chosen = dataclasses.replace(
                decision, kind="method", target=class_name, target_file=file_path
            )
            try:
                steered = method_retrieval(retrieval, index, class_name, file_path)
            except PatchError as exc:
                outcome.notes.append(f"method not possible: {exc}; writing a new module")
            else:

                def in_class(
                    attempt: GeneratedTest,
                ) -> tuple[GeneratedTest, ValidationReport] | None:
                    """Each attempt judged where it will live: inside the existing class, whose
                    own helpers it may call (as a module, they would look missing)."""
                    try:
                        patched = method_patch(attempt, chosen, index, settings, repo_root)
                    except PatchError:
                        return None
                    return patched, validate_patch(patched, index, settings, repo_root, draft)

                # the class exists and keeps its shell: only the methods are spliced in, so the
                # skeleton (which moves markers off the methods into a new shell) stays out
                no_shell = settings.model_copy(
                    update={"generate": settings.generate.model_copy(update={"skeleton": False})}
                )
                repaired = generate_with_repair(
                    draft, steered, index, no_shell, client, provider, model, conventions,
                    check=in_class,
                )  # fmt: skip
                outcome.attempt_pieces = list(repaired.attempt_pieces)
                try:
                    generated = method_patch(repaired.generated, chosen, index, settings, repo_root)
                except PatchError as exc:
                    outcome.notes.append(
                        f"method not possible: {exc}; keeping the generated test as a new module"
                    )
                    return _module(outcome, repaired.generated, repaired.report)
                outcome = _done(outcome, "method", generated, index, settings, repo_root, draft)
                if outcome.report is not None:  # carry the generator's repair history over
                    outcome.report.repairs = repaired.report.repairs
                    outcome.report.history = repaired.report.history
                return outcome

    steered = retrieval
    if decision.kind == "module" and decision.target and decision.target_file:
        try:  # the scaffold and base class of the sibling the decision chose
            steered = method_retrieval(retrieval, index, decision.target, decision.target_file)
        except PatchError:
            steered = retrieval
    repaired = generate_with_repair(
        draft, steered, index, settings, client, provider, model, conventions, area=area
    )
    outcome.attempt_pieces = list(repaired.attempt_pieces)
    return _module(outcome, repaired.generated, repaired.report)


def generate_reusing(
    draft: TestCaseDraft,
    retrieval: RetrievalResult,
    index: IndexData,
    settings: Settings,
    client: LLMClient,
    provider: str,
    model: str,
    repo_root: Path,
    conventions: str | None = None,
    mode: Mode = "auto",
) -> ReuseOutcome:
    """Generate (or patch) the test, then check what it needed and the suite lacks: names the
    final test uses that don't exist, and the investigator's hints, each checked by code. With
    ``proposals.enabled``, each class-owned gap also gets a proposed member as a separate patch."""
    outcome = _generate_reusing(
        draft, retrieval, index, settings, client, provider, model, repo_root, conventions, mode
    )
    if outcome.plan is not None and outcome.generated is not None:
        outcome.plan_unmade = unmade(outcome.plan, outcome.generated)
        if outcome.plan_unmade:  # where the reviewer looks: the plan said so, the test doesn't
            lines = [f"Planned, but not in the test: `{m}`" for m in outcome.plan_unmade]
            checklist = [*outcome.generated.review_checklist, *lines]
            outcome.generated = outcome.generated.model_copy(update={"review_checklist": checklist})
    pieces = from_generated(outcome.generated, index, settings) if outcome.generated else []
    seen = {(p.owner, p.name) for p in pieces}
    pieces += [p for p in outcome.attempt_pieces if (p.owner, p.name) not in seen]
    if retrieval.investigation is not None:
        pieces += from_hints(retrieval.investigation.missing)
    helper_rows: list[tuple[str, MissingPiece]] = []
    if outcome.generated is not None:  # what the model said it needed and left out
        seen = {(p.owner, p.name) for p in pieces}
        noted = from_hints(outcome.generated.noted_missing, source="noted")
        if settings.proposals.enabled and settings.proposals.new_class_helpers:
            noted, helper_rows = split_helper_rows(noted, outcome.generated, index)
        noted = _owned_in_repo(noted, outcome.generated, index)
        pieces += [p for p in noted if (p.owner, p.name) not in seen]
    outcome.missing = check_pieces(pieces, index, settings)
    gaps = [v for v in outcome.missing if v.status in ("missing", "close_match")]
    if (gaps or helper_rows) and settings.proposals.enabled:
        code = outcome.generated.code if outcome.generated else ""
        outcome.proposals = (
            propose_gaps(gaps, code, index, settings, client, repo_root) if gaps else []
        )
        if helper_rows and outcome.generated is not None:  # lever B: on the new class
            outcome.proposals += propose_helpers(
                helper_rows, outcome.generated, index, settings, client
            )
        accepted = [p for p in outcome.proposals if p.ok]
        if accepted and settings.proposals.regenerate and outcome.generated is not None:
            _regenerate(
                outcome, accepted, draft, retrieval, index, settings, client, provider, model,
                repo_root, conventions,
            )  # fmt: skip
    if gaps and outcome.generated is not None:  # put the warning where the reviewer looks
        used = {(p.owner_class, p.member): p for p in outcome.uses_proposals}
        notes = [
            _apply_note(used[key]) if key in used else _gap_note(v)
            for v in gaps
            for key in [(v.owner_class or "", v.piece.name)]
        ]
        checklist = [*outcome.generated.review_checklist, *notes]
        outcome.generated = outcome.generated.model_copy(update={"review_checklist": checklist})
    if outcome.generated is not None and outcome.decision.review_notes:
        checklist = [*outcome.generated.review_checklist, *outcome.decision.review_notes]
        outcome.generated = outcome.generated.model_copy(update={"review_checklist": checklist})
    if outcome.generated is not None:
        neighbours = _neighbour_notes(outcome.decision, index, settings, repo_root)
        if neighbours:
            checklist = [*outcome.generated.review_checklist, *neighbours]
            update = {"review_checklist": checklist}
            outcome.generated = outcome.generated.model_copy(update=update)
    return outcome


def _owned_in_repo(
    pieces: list[MissingPiece], generated: GeneratedTest, index: IndexData
) -> list[MissingPiece]:
    """A member the model says its own new class needs belongs on a class that exists: the
    class the method went into (a method patch; the model names the class it wrote), else the
    new class's first base class. The new class's name isn't in the repo, so as owner it could
    never be checked or proposed. Owners the repo has, and chains, stay as they are."""
    import ast

    repo = {c.name for c in index.catalog.classes.values()}
    try:
        tree = ast.parse(generated.code)
    except SyntaxError:
        return pieces
    classes = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)}
    fixed: list[MissingPiece] = []
    for piece in pieces:
        name = piece.owner.rsplit(".", 1)[-1] if piece.owner else ""
        if not name or "." in piece.owner or name in repo:
            fixed.append(piece)
            continue
        owner = ""
        if generated.reuse_kind == "method" and generated.reuse_target:
            owner = generated.reuse_target
        elif name in classes:
            bases = [ast.unparse(b) for b in classes[name].bases]
            owner = next((b for b in bases if b.rsplit(".", 1)[-1] not in classes), "")
        fixed.append(piece.model_copy(update={"owner": owner}) if owner else piece)
    return fixed


_DEVIATION_WORDS = {
    "raw_driver": "drive the browser directly",
    "page_locators": "use page locators directly",
    "constructed_pages": "build pages with constructors",
    "star_imports": "use a star import",
}


def _neighbour_notes(
    decision: ReuseDecision, index: IndexData, settings: Settings, repo_root: Path
) -> list[str]:
    """Correctness rules the new test follows but the tests next to it don't: a reviewer note
    per rule, since the usual way there may matter for how the page behaves."""
    path = decision.target_file
    if not path or not (repo_root / path).is_file():
        return []
    try:
        report = file_findings(repo_root, path, index, settings)
    except (OSError, ValueError):
        return []
    tests: dict[str, set[str]] = {}
    for finding in report.findings:
        if finding.severity == "error" and finding.check in settings.validation.deviation_checks:
            tests.setdefault(finding.check, set()).add(finding.test or "")
    notes = []
    for check, found in sorted(tests.items()):
        named = sorted(t for t in found if t)
        words = _DEVIATION_WORDS.get(check, f"break the {check} rule")
        who = f"{len(named)} test(s) in {path} {words}"
        if not named:  # a file-level finding (e.g. an import) has no test
            who = f"{path} breaks the {check} rule"
        notes.append(
            f"{who}; this test follows the rule instead. Confirm in a real run that it reaches "
            "the same state."
        )
    return notes


def _regenerate(
    outcome: ReuseOutcome,
    accepted: list[Proposal],
    draft: TestCaseDraft,
    retrieval: RetrievalResult,
    index: IndexData,
    settings: Settings,
    client: LLMClient,
    provider: str,
    model: str,
    repo_root: Path,
    conventions: str | None,
) -> None:
    """Generate again with the accepted members in the catalog and the context. The new test
    replaces the first only if it passes validation and uses at least one of them."""
    extra = proposal_context(accepted, settings.proposals.helper_checks)
    second = _generate_reusing(
        draft,
        retrieval,
        with_proposals(index, accepted),
        settings,
        client,
        provider,
        model,
        repo_root,
        f"{conventions}\n\n{extra}" if conventions else extra,
        outcome.kind if outcome.kind in ("variant", "method", "module") else "auto",
    )
    generated, report = second.generated, second.report
    used = [
        p
        for p in accepted
        if generated
        and (
            use_kind(generated.code, p.member)
            or (settings.proposals.helper_checks and _makes_call(generated.code, direct_call(p)))
        )
    ]
    if generated is None or report is None or not report.ok or not used:
        why = (
            "it failed validation"
            if report is not None and not report.ok
            else ("it didn't use them" if generated is not None else "nothing was generated")
        )
        outcome.notes.append(f"generated again with the proposed members; kept the first: {why}")
        return
    outcome.first_generated = first = outcome.generated
    if first is not None:  # the first pass's reasons (e.g. why a method became a module) stay
        reasons = [*first.reuse_reasons]
        reasons += [r for r in generated.reuse_reasons if r not in reasons]
        generated = generated.model_copy(update={"reuse_reasons": reasons})
    outcome.generated, outcome.report, outcome.kind = generated, report, second.kind
    outcome.uses_proposals = used
    helpers = [
        p
        for p in used
        if p.owner_class.startswith(NEW_CLASS) and use_kind(generated.code, p.member)
    ]
    if helpers:  # new code a person reviews: name it in the checklist
        lines = [
            f"New helper `{p.member}` written by the tool for this test (from existing members: "
            f"{p.rationale or 'see its code'}): check it."
            for p in helpers
        ]
        generated = outcome.generated
        if generated is not None:
            outcome.generated = generated.model_copy(
                update={"review_checklist": [*generated.review_checklist, *lines]}
            )
    names = ", ".join(p.member for p in used)
    outcome.notes.append(f"generated again with the proposed members; the test uses {names}")


def _makes_call(code: str, called: str | None) -> bool:
    """The test makes the call a wrapper helper forwarded to (its last name, called)."""
    if not called:
        return False
    name = re.escape(called.rsplit(".", 1)[-1])
    return re.search(rf"\b{name}\(", code) is not None


def _apply_note(proposal: Proposal) -> str:
    owner = proposal.owner_class.rsplit(".", 1)[-1]
    return (
        f"This test uses {owner}.{proposal.member}, which the suite doesn't have yet: it is "
        f"proposed in proposal_{proposal.member}.diff. Review and apply that patch first."
    )


def _gap_note(verdict: GapVerdict) -> str:
    piece = verdict.piece
    owner = (verdict.owner_class or piece.owner).rsplit(".", 1)[-1]
    where = f"{owner}.{piece.name}" if owner else piece.name
    close = f" (similar: {', '.join(verdict.close)})" if verdict.close else ""
    return (
        f"The ticket needs {where}, which the suite doesn't have{close}. This test may work "
        "around it, so it doesn't fully test the ticket until that exists."
    )


def _variant_target(decision: ReuseDecision) -> str | None:
    if decision.kind == "variant":
        return decision.target
    return next((c.chunk_id for c in decision.candidates if c.param_ids), None)


def placement(decision: ReuseDecision) -> dict[str, Any]:
    """What the golden C1 diagnosis reads (``eval.reference.c1_why``)."""
    return {
        "domain": decision.domain,
        "domain_folders": list(decision.domain_folders),
        "class_scores": dict(decision.class_scores),
        "excluded": dict(decision.excluded),
        "home": decision.home,
        "decided": decision.kind,  # before fallbacks; the output's reuse_kind is after them
        "decided_class": (
            f"{decision.target_file}::{decision.target}"
            if decision.kind == "method" and decision.target_file
            else None
        ),
    }


def _plan(
    outcome: ReuseOutcome,
    draft: TestCaseDraft,
    decision: ReuseDecision,
    kind: ReuseKind,
    retrieval: RetrievalResult,
    index: IndexData,
    settings: Settings,
    client: LLMClient,
    repo_root: Path,
    area: tuple[ClassEntry, str] | None = None,
) -> Plan | None:
    """The planning step, for the class the test goes into (a method), is built like (a new
    module), or is built on (a confirmed new area: its base class). A plan that can't be made
    is a note, never a failed run: the test is then written as without the planner."""
    from ticket2test.generate.generator import GenerationError, _template

    try:
        template = _template(retrieval, {c.id: c for c in index.chunks})[0]
    except GenerationError:
        template = None
    method = _method_target(decision) if kind == "method" else None
    class_name = (
        method[0]
        if method is not None
        else decision.target
        if decision.kind == "module" and decision.target
        else (template.class_name if template is not None else None)
    )
    if area is not None:  # a new area: its tests will be built on the confirmed base
        class_name, class_file = area[0].name, area[0].file_path
    if not class_name:
        outcome.notes.append("planner: no class to plan in")
        return None
    class_file = (
        class_file
        if area is not None
        else method[1]
        if method is not None
        else decision.target_file or (template.file_path if template is not None else "")
    )
    try:
        plan = make_plan(
            draft, template, class_name, class_file, index, settings, client, repo_root
        )
    except (LLMError, StructuredOutputError) as exc:
        outcome.notes.append(f"planner failed: {type(exc).__name__}")
        return None
    outcome.notes.append(f"plan: {plan.summary()}")
    return plan


def _confirmed_area(
    draft: TestCaseDraft, index: IndexData, settings: Settings
) -> tuple[ClassEntry, str] | None:
    """The draft's confirmed area when ``generate.area_scaffold`` is on, its base class is in the
    catalog, and its folder has no test yet (an area with tests keeps the template path)."""
    area = draft.area
    if not settings.generate.area_scaffold or area is None or not area.confirmed:
        return None
    base = index.catalog.class_named(area.base_class)
    if base is None:
        return None
    folder = area.folder.strip("/")
    if any(c.kind == "test" and c.file_path.rpartition("/")[0] == folder for c in index.chunks):
        return None
    return base, folder


def _method_target(decision: ReuseDecision) -> tuple[str, str] | None:
    if decision.kind == "method" and decision.target and decision.target_file:
        return decision.target, decision.target_file
    best = next((c for c in decision.candidates if c.class_name), None)
    return (best.class_name or "", best.file_path) if best else None


def _done(
    outcome: ReuseOutcome,
    kind: ReuseKind,
    generated: GeneratedTest,
    index: IndexData,
    settings: Settings,
    repo_root: Path,
    draft: TestCaseDraft,
) -> ReuseOutcome:
    report = validate_patch(generated, index, settings, repo_root, draft)
    outcome.kind, outcome.report = kind, report
    outcome.generated = generated.model_copy(
        update={
            "reuse_reasons": [*generated.reuse_reasons, *outcome.notes],
            "reuse_placement": placement(outcome.decision),
            "validation_report": report.model_dump(mode="json"),
        }
    )
    return outcome


def _module(
    outcome: ReuseOutcome, generated: GeneratedTest, report: ValidationReport
) -> ReuseOutcome:
    outcome.kind, outcome.report = "module", report
    outcome.generated = generated.model_copy(
        update={
            "reuse_kind": "module",
            "reuse_target": outcome.decision.target,
            "reuse_reasons": [*outcome.decision.reasons, *outcome.notes],
            "reuse_placement": placement(outcome.decision),
        }
    )
    return outcome
