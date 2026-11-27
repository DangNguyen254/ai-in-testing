"""The scout (P20 Track A): scoping over the graph, then one read per target, then the cut.

The tracks enrich the ticket before the draft (P20's flow: ticket -> analysis -> the tracks ->
draft -> retrieval -> writer), so they read the ticket, its analysis and the ticket's steps
(``ticket_steps``), never a draft.

1. Scoping (agent 1, one conversation): the ticket, its analysis, the ticket's steps and the
   areas; one read-only lookup a turn (``GraphTools``); at least ``scout.min_lookups``
   lookups before the targets are accepted; at most ``scout.max_turns`` turns, the last
   asking for the targets. Code resolves every target in the graph; a name it lacks is
   dropped and counted.
2. Reads (one call each, ``scout.max_parallel`` at once): the target's code sliced out; a
   relevance score, a role, which member serves which ticket step (code checks each exists),
   names to open next (resolved by code and read once, within ``scout.max_targets``), and
   alternatives.
3. The cut: a target scored below ``scout.relevance_threshold`` is dropped.
Everything goes through ``LLMClient``; the scout writes no code and changes nothing.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from ticket2test.config import Settings
from ticket2test.draft.generator import ticket_prompt_json
from ticket2test.generate.planner import _fit
from ticket2test.llm.base import LLMClient, LLMError, LLMRequest, Message
from ticket2test.llm.factory import model_name
from ticket2test.llm.schema import strict_schema
from ticket2test.llm.structured import StructuredOutputError, complete_structured
from ticket2test.models.draft import Clue, TicketAnalysis
from ticket2test.models.scout import ScoutResult, ScoutTurn, Target, TargetRead
from ticket2test.models.ticket import Ticket
from ticket2test.prompts import load_prompt
from ticket2test.scout.tools import GraphTools
from ticket2test.security import scrub


def analysis_text(analysis: TicketAnalysis | None) -> str:
    """The analysis as short lines, each clue with its source (quoted / inferred / missing)."""
    if analysis is None:
        return "(no analysis)"

    def clue(c: Clue) -> str:
        quote = f' "{c.quote}"' if c.source == "quoted" and c.quote else ""
        return f"{c.text} [{c.source}{quote}]"

    a = analysis
    m = a.mechanism
    rows = [
        f"mechanism: {clue(m.operation)}; object {clue(m.object_kind)}; check "
        f"{clue(m.check_kind)}; outcome {m.outcome}",
        f"area: {clue(a.area)}",
    ]
    for label, clues in (
        ("action", a.action), ("expected", a.expected), ("preconditions", a.preconditions),
        ("where", a.where), ("context", a.context), ("data", a.data), ("literals", a.literals),
        ("strength", a.strength),
    ):  # fmt: skip
        rows += [f"{label}: {clue(c)}" for c in clues]
    if a.feature_words:
        rows.append("feature words: " + ", ".join(a.feature_words))
    return "\n".join(rows)


def ticket_steps(ticket: Ticket, analysis: TicketAnalysis | None) -> str:
    """The ticket's steps, labelled for the reads' uses: the analysis' preconditions (P1..),
    actions (A1..) and expected results (E1..); without an analysis, the ticket's own steps to
    reproduce and expected result."""
    rows: list[str] = []
    if analysis is not None:
        for prefix, clues in (("P", analysis.preconditions), ("A", analysis.action),
                              ("E", analysis.expected)):  # fmt: skip
            rows += [f"{prefix}{i}. {c.text}" for i, c in enumerate(clues, 1)]
    if not rows:
        rows = [f"A{i}. {step}" for i, step in enumerate(ticket.steps_to_reproduce, 1)]
        if (ticket.expected or "").strip():
            rows.append(f"E1. {ticket.expected}")
    return "\n".join(rows) or "(the ticket gives no steps)"


def scout(
    ticket: Ticket,
    analysis: TicketAnalysis | None,
    tools: GraphTools,
    settings: Settings,
    client: LLMClient,
) -> ScoutResult:
    cfg = settings.scout
    result = ScoutResult()
    ticket_json = scrub(ticket_prompt_json(ticket, settings.draft.max_comment_chars)).text
    brief = scrub(analysis_text(analysis)).text
    lines = scrub(ticket_steps(ticket, analysis)).text
    picks = _scope(ticket_json, brief, lines, tools, settings, client, result)
    targets: list[Target] = []
    seen: set[str] = set()
    for name, why in picks:
        found = tools.resolve(name)
        if found is None:
            result.unknown.append(name)
            continue
        canonical, kind, area = found
        if canonical in seen or len(targets) >= cfg.max_targets:
            continue
        seen.add(canonical)
        targets.append(
            Target(
                name=canonical,
                kind=kind,
                area=area,
                file_path=tools.file_of(canonical, kind),
                why=why,
                found_by="scope",
            )
        )
    _read_all(targets, ticket_json, brief, lines, tools, settings, client, result)
    explored: list[Target] = []
    for t in targets:  # one wave of the names the reads asked to open
        for name in t.read.explore if t.read else []:
            found = tools.resolve(name)
            if found is None or found[0] in seen or len(targets) + len(explored) >= cfg.max_targets:
                continue
            seen.add(found[0])
            explored.append(
                Target(
                    name=found[0],
                    kind=found[1],
                    area=found[2],
                    file_path=tools.file_of(found[0], found[1]),
                    why=f"opened from {t.name}",
                    found_by="explore",
                )
            )
    _read_all(explored, ticket_json, brief, lines, tools, settings, client, result)
    result.targets = targets + explored
    return result


def _scope(
    ticket_json: str,
    brief: str,
    lines: str,
    tools: GraphTools,
    settings: Settings,
    client: LLMClient,
    result: ScoutResult,
) -> list[tuple[str, str]]:
    cfg = settings.scout
    prompt = load_prompt(cfg.scope_prompt, settings.paths.prompts_dir)
    messages = [
        Message(role="system", content=prompt.system),
        Message(
            role="user",
            content=prompt.render_user(
                ticket_json=ticket_json,
                analysis=brief,
                ticket_steps=lines,
                areas=tools.run("areas", "any", ""),
                max_targets=str(cfg.max_targets),
                max_turns=str(cfg.max_turns),
            ),
        ),
    ]
    tool_turns: list[int] = []
    last_targets: list[tuple[str, str]] = []
    while result.turns < cfg.max_turns:
        result.turns += 1
        _fit(messages, tool_turns, cfg.max_transcript_chars)
        reply = complete_structured(
            client,
            LLMRequest(
                messages=tuple(messages),
                temperature=settings.llm.temperature,
                seed=settings.llm.seed,
                max_output_tokens=min(settings.llm.max_output_tokens, 4000),
                json_schema=strict_schema(ScoutTurn),
                model=model_name(settings, "investigate"),
            ),
            ScoutTurn,
            max_retries=settings.llm.max_retries_on_bad_json,
        )
        result.llm_calls += reply.attempts
        turn = reply.value
        messages.append(Message(role="assistant", content=turn.model_dump_json()))
        if turn.targets:
            last_targets = [(p.name, p.why) for p in turn.targets]
        left = cfg.max_turns - result.turns
        last = (
            "\n\nThis is your last turn: return the targets now (done true)." if left == 1 else ""
        )
        if turn.done:
            looked = len(result.lookups)
            if looked < cfg.min_lookups and left > 0:
                result.sent_back += 1
                messages.append(
                    Message(
                        role="user",
                        content=f"Not accepted yet: the targets came after {looked} lookup(s); "
                        f"make at least {cfg.min_lookups}. Check the area and look for the tests "
                        "that do the same kind of thing, then return the targets." + last,
                    )
                )
                continue
            result.stopped = "done"
            return last_targets
        if not turn.lookup:
            messages.append(
                Message(role="user", content="Ask for one lookup, or return the targets." + last)
            )
            continue
        look = turn.lookup[0]
        call = f"{look.tool}({look.kind}, {look.arg!r})"
        result.lookups.append(call)
        tool_turns.append(len(messages))
        messages.append(
            Message(
                role="user", content=f"{call}:\n{tools.run(look.tool, look.kind, look.arg)}" + last
            )
        )
    return last_targets


def _read_all(
    targets: list[Target],
    ticket_json: str,
    brief: str,
    lines: str,
    tools: GraphTools,
    settings: Settings,
    client: LLMClient,
    result: ScoutResult,
) -> None:
    if not targets:
        return
    cfg = settings.scout
    prompt = load_prompt(cfg.read_prompt, settings.paths.prompts_dir)

    def one(t: Target) -> tuple[TargetRead | None, int]:
        user = prompt.render_user(
            ticket_json=ticket_json,
            analysis=brief,
            ticket_steps=lines,
            kind=t.kind,
            name=t.name,
            why=scrub(t.why).text,
            code=tools.snippet(t.name, t.kind),
        )
        try:
            reply = complete_structured(
                client,
                LLMRequest(
                    messages=(
                        Message(role="system", content=prompt.system),
                        Message(role="user", content=user),
                    ),
                    temperature=settings.llm.temperature,
                    seed=settings.llm.seed,
                    max_output_tokens=min(settings.llm.max_output_tokens, 3000),
                    json_schema=strict_schema(TargetRead),
                    model=model_name(settings, "investigate"),
                ),
                TargetRead,
                max_retries=settings.llm.max_retries_on_bad_json,
            )
        except (LLMError, StructuredOutputError):
            return None, 1
        return reply.value, reply.attempts

    with ThreadPoolExecutor(max_workers=cfg.max_parallel) as pool:
        reads = list(pool.map(one, targets))
    for t, (read, calls) in zip(targets, reads, strict=True):
        result.llm_calls += calls
        if read is None:
            result.read_failures += 1
            continue
        good = [u for u in read.uses if tools.exists(u.member)]
        t.uses_unknown = len(read.uses) - len(good)
        t.read = read.model_copy(update={"uses": good})
        t.kept = read.relevance >= cfg.relevance_threshold
