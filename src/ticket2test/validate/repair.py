"""Generate a test, validate it, and repair it from validator errors (capped).

The repair continues the generation conversation: the previous reply goes back as the
assistant's turn, followed by the validator findings (prompt ``repair_v2``). Errors start a
repair; so do warnings of ``repair.warning_checks`` (an expected outcome no check covers), at
most ``repair.max_warning_rounds`` times, and a round started by warnings alone that brings
errors back is undone. Other warnings are listed for the model but never block. The loop runs
at most ``repair.max_attempts`` rounds, then returns the last version with its report.
"""

from __future__ import annotations

import ast
import fnmatch
import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from ticket2test.config import Settings
from ticket2test.generate.generator import (
    GenerationSetup,
    assemble,
    first_party,
    prepare_generation,
)
from ticket2test.index.catalog import ClassEntry
from ticket2test.index.indexer import IndexData
from ticket2test.llm.base import LLMClient, Message
from ticket2test.llm.masking import masker_of
from ticket2test.llm.structured import StructuredOutputError, complete_structured
from ticket2test.models.draft import TestCaseDraft
from ticket2test.models.gaps import MissingPiece
from ticket2test.models.generated import GeneratedTest, GenerationResponse
from ticket2test.models.retrieval import RetrievalResult
from ticket2test.prompts import PromptTemplate, load_prompt
from ticket2test.security import scrub_text
from ticket2test.style import format_entries
from ticket2test.validate.code import dotted
from ticket2test.validate.report import Finding, ValidationReport
from ticket2test.validate.validator import module_imports, validate_generated


@dataclass(frozen=True)
class RepairResult:
    generated: GeneratedTest  # with validation_report filled in
    report: ValidationReport
    llm_calls: int  # generation + repairs, retries included
    # Missing-piece candidates from every attempt: repair may drop a call to a member the suite
    # lacks to make the validators pass, which hides the gap from the final code.
    attempt_pieces: tuple[MissingPiece, ...] = ()


def validate_test(
    generated: GeneratedTest, setup: GenerationSetup, settings: Settings
) -> ValidationReport:
    data_text = format_entries(
        generated.data_entries, settings.data, settings.style.json_files, generated.data_format
    )
    return validate_generated(
        generated,
        setup.index.catalog,
        settings,
        first_party(setup.index, settings),
        setup.draft,
        data_text,
        module_imports(setup.index),
        setup.index,
    )


def generate_with_repair(
    draft: TestCaseDraft,
    retrieval: RetrievalResult,
    index: IndexData,
    settings: Settings,
    client: LLMClient,
    provider: str,
    model: str,
    conventions: str | None = None,
    check: Callable[[GeneratedTest], tuple[GeneratedTest, ValidationReport] | None] | None = None,
    area: tuple[ClassEntry, str] | None = None,
) -> RepairResult:
    """``check``: how each attempt is judged, when not as a new module. A new method in an
    existing class is judged inside that class (the patched file), so the class's own helpers
    resolve; ``None`` from it falls back to judging the attempt as a module."""
    setup = prepare_generation(draft, retrieval, index, settings, conventions, area)

    def judged(attempt: GeneratedTest) -> tuple[GeneratedTest, ValidationReport]:
        found = check(attempt) if check is not None else None
        return found if found is not None else (attempt, validate_test(attempt, setup, settings))

    max_retries = settings.llm.max_retries_on_bad_json
    result = complete_structured(
        client,
        setup.request,
        GenerationResponse,
        max_retries=max_retries,
        context=setup.validation_context,
    )
    calls = result.attempts
    generated = assemble(setup, result.value, calls, provider, model, masker_of(client))
    as_checked, report = judged(generated)
    pieces = _pieces(as_checked, index, settings, {})

    prompt = load_prompt(settings.repair.prompt_version, settings.paths.prompts_dir)
    messages = list(setup.request.messages)
    last_reply = result.response.text
    history: list[list[str]] = []
    warning_rounds = 0
    while len(history) < settings.repair.max_attempts:
        required = _required(report, settings)
        if report.ok and (not required or warning_rounds >= settings.repair.max_warning_rounds):
            break
        if report.ok:
            warning_rounds += 1
        before = (generated, as_checked, report, last_reply)
        history.append([f.render() for f in [*report.errors, *required]])
        messages += [
            Message(role="assistant", content=last_reply),
            Message(role="user", content=_repair_turn(prompt, report, required, index)),
        ]
        request = setup.request.model_copy(update={"messages": tuple(messages)})
        try:
            result = complete_structured(
                client,
                request,
                GenerationResponse,
                max_retries=max_retries,
                context=setup.validation_context,
            )
        except StructuredOutputError as exc:
            calls += exc.attempts
            break  # keep the last valid version and its report
        calls += result.attempts
        last_reply = result.response.text
        generated = assemble(setup, result.value, calls, provider, model, masker_of(client))
        as_checked, report = judged(generated)
        pieces = _pieces(as_checked, index, settings, pieces)
        if settings.repair.keep_checks:
            lost = lost_checks(
                check_profile(before[0], settings), check_profile(generated, settings)
            )
            if lost:  # the round weakened the test: keep the version before it
                history[-1].append("round refused: " + "; ".join(lost))
                generated, as_checked, report, last_reply = before
                break
        if before[2].ok and not report.ok:  # a round for warnings broke it: keep the last one
            generated, as_checked, report, last_reply = before
            break

    report.repairs = len(history)
    report.history = history
    final = generated.model_copy(
        update={"attempts": calls, "validation_report": report.model_dump(mode="json")}
    )
    return RepairResult(
        generated=final, report=report, llm_calls=calls, attempt_pieces=tuple(pieces.values())
    )


def _pieces(
    generated: GeneratedTest,
    index: IndexData,
    settings: Settings,
    found: dict[tuple[str, str], MissingPiece],
) -> dict[tuple[str, str], MissingPiece]:
    """Add this attempt's missing-piece candidates (first sighting wins)."""
    from ticket2test.gaps.collect import from_generated

    merged = dict(found)
    for piece in from_generated(generated, index, settings):
        merged.setdefault((piece.owner, piece.name), piece)
    return merged


def _required(report: ValidationReport, settings: Settings) -> list[Finding]:
    """Warnings that start a repair round (``repair.warning_checks``)."""
    return [f for f in report.warnings if f.check in settings.repair.warning_checks]


def _repair_turn(
    prompt: PromptTemplate,
    report: ValidationReport,
    required: list[Finding] | None = None,
    index: IndexData | None = None,
) -> str:
    required = required or []
    errors = "\n".join(f"- {f.render()}" for f in report.errors) or "(none)"
    must = "\n".join(f"- {f.render()}" for f in required) or "(none)"
    others = [f for f in report.warnings if f not in required]
    warnings = "\n".join(f"- {f.render()}" for f in others) or "(none)"
    values = {"errors": scrub_text(errors), "warnings": scrub_text(warnings)}
    if "{{members}}" in prompt.user:  # from repair_v3 on: precise feedback on missing members
        values["members"] = scrub_text(members_text(report, index))
    if "{{required}}" in prompt.user:
        values["required"] = scrub_text(must)
    elif required:  # an older prompt: the findings go with the warnings
        values["warnings"] = scrub_text("\n".join(x for x in (must, warnings) if x != "(none)"))
    user = prompt.render_user(**values)
    return f"{prompt.system}\n\n{user}"


_NO_MEMBER = re.compile(r"\((\w+)\) has no member '")
MAX_LISTED_MEMBERS = 60


def members_text(report: ValidationReport, index: IndexData | None) -> str:
    """The public members (name: kind, inherited ones too) of each class an error says has no
    such member, so a repair can use the real one or declare a gap instead of guessing."""
    if index is None:
        return "(none)"
    owners = dict.fromkeys(
        m.group(1) for f in report.errors if (m := _NO_MEMBER.search(f.message)) is not None
    )
    lines: list[str] = []
    for name in owners:
        entry = index.catalog.class_named(name)
        if entry is None:
            continue
        found: dict[str, str] = {}
        for owner in index.catalog.mro(entry.qualname):
            for member, info in owner.members.items():
                if not member.startswith("_"):
                    found.setdefault(member, info.kind)
        listed = sorted(found.items())[:MAX_LISTED_MEMBERS]
        more = " ..." if len(found) > MAX_LISTED_MEMBERS else ""
        lines.append(f"{name}: " + ", ".join(f"{m}: {k}" for m, k in listed) + more)
    return "\n".join(lines) or "(none)"


def check_profile(
    generated: GeneratedTest, settings: Settings
) -> tuple[Counter[str], dict[str, Any]]:
    """What a test checks, for ``repair.keep_checks``: per kind, how many (assertion-object
    calls by method, bare asserts, validation-helper and check-helper calls by name), and each
    entry's expectation sections (id -> section -> value)."""
    counts: Counter[str] = Counter()
    try:
        tree = ast.parse(generated.code)
    except SyntaxError:
        return counts, {}
    v = settings.validation
    objects = {v.assertion_object, *v.extra_assertion_objects}
    helpers = settings.data.helper_patterns()
    prefix = settings.index.test_function_prefix

    def matches(name: str, patterns: list[str]) -> bool:
        last = name.rsplit(".", 1)[-1]
        return any(fnmatch.fnmatch(name, p) or fnmatch.fnmatch(last, p) for p in patterns)

    tests = [
        n
        for n in ast.walk(tree)
        if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef) and n.name.startswith(prefix)
    ]
    for fn in tests:
        for node in (n for stmt in fn.body for n in ast.walk(stmt)):
            if isinstance(node, ast.Assert):
                counts["assert"] += 1
            elif isinstance(node, ast.Call):
                name = dotted(node.func)
                owner, _, method = name.rpartition(".")
                if owner in objects and method.startswith("assert"):
                    counts[method] += 1
                elif name and matches(name, helpers):
                    counts[f"helper {method or name}"] += 1
                elif name and matches(name, list(v.check_helpers)):
                    counts[f"check {method or name}"] += 1
    sections = settings.data.section_helpers()
    id_field = settings.data.id_field
    expected = {
        str(e.get(id_field)): {k: e[k] for k in sections if k in e}
        for e in generated.data_entries
        if isinstance(e, dict)
    }
    return counts, expected


def lost_checks(
    before: tuple[Counter[str], dict[str, Any]], after: tuple[Counter[str], dict[str, Any]]
) -> list[str]:
    """What a repair round took away: a kind of check now fewer, or an expected value changed
    in an entry both versions have."""
    (was, was_expected), (now, now_expected) = before, after
    lost = [f"{kind}: {was[kind]} -> {now[kind]}" for kind in sorted(was) if now[kind] < was[kind]]
    lost += [
        f"expected values changed in {key}"
        for key in sorted(was_expected)
        if key in now_expected and now_expected[key] != was_expected[key]
    ]
    return lost
