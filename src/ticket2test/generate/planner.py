"""The planning step (bounded agent 5): before the test is written, the model looks members up
in the suite's code and returns a plan, one row per draft line. It writes no code.

Two capped loops on one budget. **Turns**: the model asks for read-only lookups (the repo
copy read as text: generate/filetools.py) or returns the plan. **Rounds**: code checks the
plan and sends back the rows that fail (a member the class it leads to doesn't have, a call
without a member, a draft line no row covers). The first round may use the whole turn
budget, later rounds a small one.
What still fails after the last round becomes a gap: a gap is a valid row, a guess is not.

A member the catalog can't type (a chain through a class outside the repo, a dynamic
attribute) is ``unknown``, not an error, when a tool output showed its name: the lookups read
code the catalog can't resolve. One that no output showed is ``unseen`` and goes back.
"""

from __future__ import annotations

import ast
import re
from collections import Counter
from pathlib import Path

from ticket2test.config import Settings
from ticket2test.generate.entries import function_of
from ticket2test.generate.filetools import FileTools
from ticket2test.index.indexer import IndexData
from ticket2test.index.usage import render_scope
from ticket2test.llm.base import LLMClient, LLMRequest, Message
from ticket2test.llm.factory import model_name
from ticket2test.llm.schema import strict_schema
from ticket2test.llm.structured import complete_structured
from ticket2test.models.chunk import Chunk
from ticket2test.models.draft import TestCaseDraft
from ticket2test.models.generated import GeneratedTest
from ticket2test.models.plan import (
    CheckedRow,
    ConversationStep,
    Plan,
    PlannerStep,
    PlanRow,
    PlanStop,
    RowVerdict,
)
from ticket2test.prompts import load_prompt
from ticket2test.retrieve.investigator import _Transcript
from ticket2test.security import scrub_text

_SENT_BACK: tuple[RowVerdict, ...] = (
    "missing",
    "no_member",
    "not_planned",
    "unseen",
    "no_evidence",
)
_WORD = re.compile(r"[A-Za-z_]\w*")


def draft_lines(draft: TestCaseDraft) -> list[tuple[str, str]]:
    """The draft as labelled lines: P1.. preconditions, S1.. steps, E the expected outcome."""
    lines = [(f"P{n}", text) for n, text in enumerate(draft.preconditions, 1)]
    lines += [(f"S{n}", text) for n, text in enumerate(draft.steps, 1)]
    if draft.expected_outcome.strip():
        lines.append(("E", draft.expected_outcome))
    return lines


def member_verdict(member: str, class_name: str, index: IndexData) -> RowVerdict:
    """Does the member exist, resolved from ``class_name`` the way a test's ``self`` is?"""
    written = member.strip().removeprefix("self.").removesuffix("()")
    if not written:
        return "no_member"
    catalog = index.catalog
    *steps, name = written.split(".")
    if not steps:
        owner = catalog.class_named(class_name)
    else:
        resolution = catalog.resolve_chain(class_name, [s.removesuffix("()") for s in steps])
        if resolution.status == "missing":
            return "missing"
        last = resolution.types[-1] if resolution.ok and resolution.types else None
        owner = catalog.classes.get(last) if last else None
    if owner is None:
        return "unknown"
    if catalog.member(owner.qualname, name) is not None:
        return "ok"
    return "unknown" if catalog.external_bases(owner.qualname) else "missing"


def check_rows(
    rows: list[PlanRow],
    lines: list[tuple[str, str]],
    class_name: str,
    index: IndexData,
    shown: set[str] | None = None,
) -> list[CheckedRow]:
    """Every row with its verdict, rows for lines the draft doesn't have dropped, and a
    ``not_planned`` gap for every draft line without a row. In the draft's order.
    ``shown``: the identifiers the tool outputs held; an ``unknown`` member whose name isn't
    among them is ``unseen`` (None: not checked)."""
    labels = [label for label, _ in lines]
    checked: list[CheckedRow] = []
    for label in labels:
        mine = [r for r in rows if r.line.strip().upper() == label]
        for row in mine:
            verdict: RowVerdict = (
                member_verdict(row.member, class_name, index)
                if row.kind in ("call", "check")
                else "ok"
            )
            name = row.member.removesuffix("()").rpartition(".")[2]
            if verdict == "unknown" and shown is not None and name not in shown:
                verdict = "unseen"
            checked.append(
                CheckedRow(
                    line=label, kind=row.kind, member=row.member, note=row.note, verdict=verdict
                )
            )
        if not mine:
            checked.append(
                CheckedRow(line=label, kind="gap", member="", note="", verdict="not_planned")
            )
    return checked


def _feedback(failing: list[CheckedRow]) -> str:
    why = {
        "missing": "the class this leads to has no such member (open the class and look)",
        "no_member": "a call or check row needs a member",
        "not_planned": "no row covers this draft line",
        "unseen": "no tool output shows a member of this name (read where it is defined)",
        "no_evidence": "a gap needs a lookup about this line first: search for its words or "
        "read where it would be done, then say where you looked",
    }
    return "\n".join(
        f"- {r.line}" + (f" `{r.member}`" if r.member else "") + f": {why[r.verdict]}"
        for r in failing
    )


def _render_rows(rows: list[PlanRow]) -> str:
    if not rows:
        return "(no rows yet)"
    return "\n".join(
        f"- {r.line} {r.kind}" + (f" `{r.member}`" if r.member else "") + f": {r.note}"
        for r in rows
    )


def make_plan(
    draft: TestCaseDraft,
    template: Chunk | None,
    class_name: str,
    class_file: str,
    index: IndexData,
    settings: Settings,
    client: LLMClient,
    repo_root: Path,
) -> Plan:
    """``class_name``, ``class_file``: the class the new test goes into, or the one its new
    class is built like, and its file. ``template``: the closest existing test, named as a
    second place to read. ``repo_root``: the copy of the suite the tools read."""
    cfg = settings.generate.planner
    if cfg.conversation:
        return converse(draft, template, class_name, class_file, index, settings, client, repo_root)
    prompt = load_prompt(cfg.prompt, settings.paths.prompts_dir)
    tools = FileTools(repo_root, settings)
    transcript = _Transcript(cfg.max_transcript_chars)
    shown: set[str] = set()
    lines = draft_lines(draft)
    seen: set[tuple[str, str]] = set()
    sent_back: Counter[str] = Counter()
    rows: list[PlanRow] = []
    checked: list[CheckedRow] = []
    feedback = "(none)"
    turns = rounds = llm_calls = tool_calls = outputs_cut = 0
    stopped: PlanStop = "turn_budget"
    start = (
        f"{template.file_path}, lines {template.start_line}-{template.end_line} "
        f"({template.symbol_name})"
        if template is not None
        else "(none)"
    )
    for rounds in range(1, cfg.max_rounds + 1):
        budget = cfg.max_turns - turns
        if rounds > 1:
            budget = min(budget, cfg.fix_turns)
        if budget <= 0:
            stopped = "turn_budget"
            break
        inner: PlanStop = "turn_budget"
        for left in range(budget, 0, -1):
            turns += 1
            user = prompt.render_user(
                intent=scrub_text(draft.intent),
                draft_lines=scrub_text("\n".join(f"{label}. {text}" for label, text in lines)),
                class_name=class_name,
                class_file=class_file or "(not known)",
                starting_point=scrub_text(start),
                transcript=transcript.render(),
                rows=scrub_text(_render_rows(rows)),
                feedback=feedback,
                turn=str(turns),
                max_turns=str(cfg.max_turns),
                turns_left=str(left - 1),
                max_actions=str(cfg.max_actions_per_turn),
            )
            result = complete_structured(
                client,
                LLMRequest(
                    messages=(
                        Message(role="system", content=prompt.system),
                        Message(role="user", content=user),
                    ),
                    temperature=settings.llm.temperature,
                    seed=settings.llm.seed,
                    max_output_tokens=min(settings.llm.max_output_tokens, 4000),
                    json_schema=strict_schema(PlannerStep),
                    model=model_name(settings, "plan"),
                ),
                PlannerStep,
                max_retries=settings.llm.max_retries_on_bad_json,
            )
            llm_calls += result.attempts
            step = result.value
            rows = list(step.rows) or rows  # an empty list never erases a plan
            if step.done:
                inner = "done"
                break
            if not step.actions:
                inner = "no_actions"
                break
            for action in step.actions[: cfg.max_actions_per_turn]:
                call = f"{action.tool}({action.arg!r})"
                if (action.tool, action.arg) in seen:
                    transcript.add(call, "(already run; see its output above)")
                    continue
                seen.add((action.tool, action.arg))
                output = tools.run(action)
                tool_calls += 1
                outputs_cut += "... (cut at " in output[-60:]
                shown |= set(_WORD.findall(output))
                transcript.add(call, output)
        checked = check_rows(rows, lines, class_name, index, shown)
        failing = [r for r in checked if r.verdict in _SENT_BACK]
        stopped = inner
        if not failing:
            break
        if rounds == cfg.max_rounds:
            stopped = "round_cap"
            break
        sent_back.update(r.verdict for r in failing)
        feedback = _feedback(failing)
    final = [
        row
        if row.verdict not in ("missing", "no_member", "unseen")
        else CheckedRow(  # a member that isn't there is a gap, named, never a guess
            line=row.line,
            kind="gap",
            member=row.member,
            note=row.note,
            verdict=row.verdict,
        )
        for row in checked
    ]
    return Plan(
        class_name=class_name,
        rows=final,
        turns=turns,
        max_turns=cfg.max_turns,
        rounds=rounds,
        max_rounds=cfg.max_rounds,
        stopped=stopped,
        near_cap=turns >= cfg.max_turns - 1 or (cfg.max_rounds > 1 and rounds >= cfg.max_rounds),
        sent_back=dict(sent_back),
        tool_calls=tool_calls,
        outputs_cut=outputs_cut,
        outputs_dropped=transcript.render().count("(output removed to fit the budget"),
        llm_calls=llm_calls,
    )


def plan_context(plan: Plan, draft: TestCaseDraft) -> str:
    """The plan as the writer reads it. Empty when the plan has no call or check to give."""
    if not any(r.kind in ("call", "check") for r in plan.rows):
        return ""
    text = dict(draft_lines(draft))
    out = [
        "Plan for the new test (each member was looked up in the suite's code for this draft; "
        "a correct test makes every call and check listed, in this order, also when the "
        "template doesn't; choose the arguments from the draft and the data). The plan adds "
        "to what the template shows, it doesn't replace it:"
    ]
    for row in plan.rows:
        head = f"- {row.line} ({text.get(row.line, '')[:120]}): "
        if row.kind in ("call", "check"):
            out.append(head + f"{row.kind} `{row.member}`")
        elif row.kind == "seed":
            out.append(head + "comes from the entry's data, no call")
        else:
            out.append(
                head
                + "no member was found for this line"
                + (f" (`{row.member}` doesn't exist)" if row.member else "")
                + ": write it the way the template and the class's other tests do it; if "
                "nothing there does it, don't put the closest call in its place: leave it "
                "out and name it under noted_missing"
            )
    return "\n".join(out)


def unmade(plan: Plan, generated: GeneratedTest) -> list[str]:
    """Planned calls and checks the new test doesn't make (by the member's name)."""
    wanted = {function_of(i) for i in (generated.new_test_ids or generated.test_ids)}
    try:
        tree = ast.parse(generated.code)
    except SyntaxError:
        return []
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name in wanted:
            names |= {n.attr for n in ast.walk(node) if isinstance(n, ast.Attribute)}
    return [
        r.member
        for r in plan.rows
        if r.kind in ("call", "check")
        and r.member.removesuffix("()").rpartition(".")[2] not in names
    ]


_STOP = {"that", "this", "with", "from", "into", "then", "when", "have", "been", "will", "should"}


def _words(text: str) -> set[str]:
    """Lower-case words of four letters or more, split at case and underscores, plurals
    folded: how a draft line and a lookup are compared."""
    out = set()
    for w in re.split(r"[^A-Za-z0-9]+", re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", text)):
        w = w.lower()
        if len(w) >= 4 and w not in _STOP:
            out.add(w[:-1] if w.endswith("s") and len(w) > 4 else w)
    return out


def gap_has_evidence(row: CheckedRow, line_text: str, lookups: list[tuple[str, str]]) -> bool:
    """A gap is backed when a lookup of this conversation was about its line (a search pattern
    or a path that shares a word with the line), or its note names something looked up."""
    wanted = _words(line_text)
    note = row.note.lower()
    for _tool, arg in lookups:
        target = arg.split(" @ ")[0].split(":")[0].strip()
        if wanted & _words(arg) or (len(target) >= 4 and target.lower() in note):
            return True
    return False


def _final(checked: list[CheckedRow]) -> list[CheckedRow]:
    """A member that isn't there is a gap, named, never a guess."""
    return [
        row
        if row.verdict not in ("missing", "no_member", "unseen")
        else row.model_copy(update={"kind": "gap"})
        for row in checked
    ]


def _usage(index: IndexData, settings: Settings, class_name: str, class_file: str) -> str:
    """The class's usage table (its tests' calls, then its folder's), for the first message."""
    from ticket2test.generate.pick import table_rows  # pick imports this module

    limit = settings.generate.planner.usage_rows
    if not class_file or limit == 0:
        return "(not shown)"
    rows = table_rows(index, settings, class_file, class_name)
    return render_scope(rows, limit) if rows else "(no tests here yet: nothing to start from)"


def _fit(messages: list[Message], tool_turns: list[int], budget: int) -> int:
    """Cut the oldest tool outputs (never the model's own replies, never the first message)
    until the tool outputs fit ``budget`` characters. Returns how many are cut so far."""
    total = sum(len(messages[i].content) for i in tool_turns)
    cut = 0
    for i in tool_turns:
        text = messages[i].content
        if text.startswith("(output removed"):
            cut += 1
            continue
        if total <= budget or i == tool_turns[-1]:
            break
        head = text.split("\n", 1)[0]
        short = f"(output removed to fit; what you wrote about it stands) {head}"
        total -= len(text) - len(short)
        messages[i] = Message(role="user", content=short)
        cut += 1
    return cut


def converse(
    draft: TestCaseDraft,
    template: Chunk | None,
    class_name: str,
    class_file: str,
    index: IndexData,
    settings: Settings,
    client: LLMClient,
    repo_root: Path,
) -> Plan:
    """The planner as one conversation (``generate.planner.conversation``): the model's own
    replies stay in the history, it asks for one lookup a turn and returns the plan once; code
    checks the plan and sends failing rows back in the same conversation. Capped by
    ``conversation_turns`` over all rounds (the last turn asks for the plan) and
    ``max_rounds``; tool outputs beyond ``max_transcript_chars`` are cut, oldest first."""
    cfg = settings.generate.planner
    prompt = load_prompt(cfg.conversation_prompt, settings.paths.prompts_dir)
    tools = FileTools(repo_root, settings)
    lines = draft_lines(draft)
    start = (
        f"{template.file_path}, lines {template.start_line}-{template.end_line} "
        f"({template.symbol_name})"
        if template is not None
        else "(none)"
    )
    messages: list[Message] = [
        Message(role="system", content=prompt.system),
        Message(
            role="user",
            content=prompt.render_user(
                intent=scrub_text(draft.intent),
                draft_lines=scrub_text("\n".join(f"{label}. {text}" for label, text in lines)),
                class_name=class_name,
                class_file=class_file or "(not known)",
                starting_point=scrub_text(start),
                usage=scrub_text(_usage(index, settings, class_name, class_file)),
                max_turns=str(cfg.conversation_turns),
            ),
        ),
    ]
    tool_turns: list[int] = []  # positions of the messages that carry a tool output
    looked: list[tuple[str, str]] = []  # the lookups run, for a gap's evidence
    shown: set[str] = set()
    seen: set[tuple[str, str]] = set()
    sent_back: Counter[str] = Counter()
    checked: list[CheckedRow] = []
    turns = rounds = llm_calls = tool_calls = outputs_cut = dropped = 0
    stopped: PlanStop = "turn_budget"
    planned = False
    while turns < cfg.conversation_turns:
        turns += 1
        dropped = _fit(messages, tool_turns, cfg.max_transcript_chars)
        result = complete_structured(
            client,
            LLMRequest(
                messages=tuple(messages),
                temperature=settings.llm.temperature,
                seed=settings.llm.seed,
                max_output_tokens=min(settings.llm.max_output_tokens, 4000),
                json_schema=strict_schema(ConversationStep),
                model=model_name(settings, "plan"),
            ),
            ConversationStep,
            max_retries=settings.llm.max_retries_on_bad_json,
        )
        llm_calls += result.attempts
        step = result.value
        messages.append(Message(role="assistant", content=step.model_dump_json()))
        left = cfg.conversation_turns - turns
        last = "\n\nThis is your last turn: return the plan now (done true)." if left == 1 else ""
        if step.done:
            if cfg.require_evidence and tool_calls < cfg.min_lookups and left > 0:
                sent_back["too_few_lookups"] += 1  # not read, no round used: look first
                messages.append(
                    Message(
                        role="user",
                        content=f"Not accepted: the plan came after {tool_calls} lookup(s); at "
                        f"least {cfg.min_lookups} are needed. Look up the draft's lines in the "
                        "suite first (one lookup a turn), then return the whole plan." + last,
                    )
                )
                continue
            rounds += 1
            planned = True
            checked = check_rows(list(step.rows), lines, class_name, index, shown)
            if cfg.require_evidence:
                text = dict(lines)
                checked = [
                    r.model_copy(update={"verdict": "no_evidence"})
                    if r.kind == "gap"
                    and r.verdict == "ok"
                    and not gap_has_evidence(r, text.get(r.line, ""), looked)
                    else r
                    for r in checked
                ]
            failing = [r for r in checked if r.verdict in _SENT_BACK]
            if not failing:
                stopped = "done"
                break
            if rounds >= cfg.max_rounds or left == 0:
                stopped = "round_cap" if rounds >= cfg.max_rounds else "turn_budget"
                break
            sent_back.update(r.verdict for r in failing)
            messages.append(
                Message(
                    role="user",
                    content="The check sent these rows back:\n"
                    + _feedback(failing)
                    + "\nLook up what you need (one lookup a turn), then return the whole plan."
                    + last,
                )
            )
            continue
        if not step.action:
            messages.append(
                Message(
                    role="user",
                    content="Ask for one lookup, or return the plan with done true." + last,
                )
            )
            continue
        action = step.action[0]
        call = f"{action.tool}({action.arg!r})"
        if (action.tool, action.arg) in seen:
            output = "(already run; its output is earlier in this conversation)"
        else:
            seen.add((action.tool, action.arg))
            output = tools.run(action)
            tool_calls += 1
            looked.append((action.tool, action.arg))
            outputs_cut += "... (cut at " in output[-60:]
            shown |= set(_WORD.findall(output))
        tool_turns.append(len(messages))
        messages.append(
            Message(role="user", content=f"> {call}\n<tool_output>\n{output}\n</tool_output>{last}")
        )
    if not planned:
        checked = check_rows([], lines, class_name, index, shown)
    return Plan(
        class_name=class_name,
        rows=_final(checked),
        turns=turns,
        max_turns=cfg.conversation_turns,
        rounds=rounds,
        max_rounds=cfg.max_rounds,
        stopped=stopped,
        near_cap=turns >= cfg.conversation_turns - 1 or rounds >= cfg.max_rounds > 1,
        sent_back=dict(sent_back),
        tool_calls=tool_calls,
        outputs_cut=outputs_cut,
        outputs_dropped=dropped,
        llm_calls=llm_calls,
    )
