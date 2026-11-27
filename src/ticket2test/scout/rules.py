"""Track B per ticket (P20): the rules of the scout's areas, distilled for the ticket and
reviewed against the code (TrajSpec's evidence abstraction and repository-based review).

1. Fetch (code): the rules guides of the areas the scout kept (the suite-map areas holding the
   kept targets' folders), from the original repo's rules folder. An area with no guide adds
   nothing; a cold eval's hidden area has none (its guide is never built or fetched).
2. Distill (one call): the rules that apply to this ticket, each citing its item. Code drops a
   rule whose names are all unknown to the graph.
3. Review (code, then one call): the kept targets' code shown; each rule supported, revised or
   unsupported (dropped); details the code shows and the rules lack are added, marked inferred,
   their names checked. Without kept targets there is no code to review against: the rules
   stay as distilled, marked so.
"""

from __future__ import annotations

from pathlib import Path
from typing import TypeVar

from ticket2test.config import Settings
from ticket2test.draft.generator import ticket_prompt_json
from ticket2test.generate.planner import draft_lines
from ticket2test.guides.rules import load_rules, rules_text
from ticket2test.llm.base import LLMClient, LLMError, LLMRequest, Message
from ticket2test.llm.factory import model_name
from ticket2test.llm.schema import strict_schema
from ticket2test.llm.structured import StructuredOutputError, complete_structured
from ticket2test.models.draft import TestCaseDraft, TicketAnalysis
from ticket2test.models.rules import CheckedRule, Distilled, DistilledRule, Review, TicketRules
from ticket2test.models.scout import ScoutResult
from ticket2test.models.suite_map import SuiteMap
from ticket2test.models.ticket import Ticket
from ticket2test.prompts import load_prompt
from ticket2test.scout.run import analysis_text
from ticket2test.scout.tools import GraphTools
from ticket2test.security import scrub

T = TypeVar("T", Distilled, Review)


def areas_for(paths: list[str], suite_map: SuiteMap) -> list[str]:
    """The suite-map areas holding these paths (files or folders), in the paths' order. A split
    area's sub-areas hold one file each, so pass files where they are known."""
    out: list[str] = []
    for path in paths:
        for a in suite_map.areas:
            if a.name in out:
                continue
            if any(path == f or path.startswith(f + "/") for f in a.folders):
                out.append(a.name)
    return out


def ticket_rules(
    ticket: Ticket,
    draft: TestCaseDraft,
    analysis: TicketAnalysis | None,
    scouted: ScoutResult,
    tools: GraphTools,
    suite_map: SuiteMap,
    folder: Path,
    settings: Settings,
    client: LLMClient,
) -> TicketRules:
    cfg = settings.rules
    names = areas_for(scouted.files(), suite_map)
    guides = [g for n in names if (g := load_rules(folder, n)) is not None]
    result = TicketRules(areas=[g.area for g in guides])
    if not guides:
        return result
    text, used = "", 0
    for g in guides:  # whole areas, the scout's strongest first, within the budget
        block = rules_text(g)
        if used and used + len(block) > cfg.max_rules_chars:
            break
        text += ("\n\n" if text else "") + block
        used += len(block)
    lines = scrub("\n".join(f"{label}. {t}" for label, t in draft_lines(draft))).text
    distilled = _call(
        cfg.distill_prompt,
        Distilled,
        settings,
        client,
        result,
        ticket_json=scrub(ticket_prompt_json(ticket, settings.draft.max_comment_chars)).text,
        analysis=scrub(analysis_text(analysis)).text,
        draft_lines=lines,
        rules=scrub(text).text,
    )
    if distilled is None:
        result.dropped.append("distill failed")
        return result
    picked: list[DistilledRule] = []
    for i, r in enumerate(distilled.rules, 1):
        good = [n for n in r.rests_on if tools.exists(n)]
        if r.rests_on and not good:
            result.dropped.append(f"rule {i}: rests only on names the graph lacks")
            continue
        picked.append(r.model_copy(update={"rests_on": good}))
    code = _kept_code(scouted, tools, cfg.max_code_chars)
    if not picked or not code:
        result.rules = [
            CheckedRule(text=r.text, dimension=r.dimension, source="guide", cites=r.cites,
                        rests_on=list(r.rests_on))
            for r in picked
        ]  # fmt: skip
        if picked:
            result.dropped.append("not reviewed: no kept target's code")
        return result
    numbered = "\n".join(
        f"{i}. [{r.dimension}] {r.text} ({r.cites})" for i, r in enumerate(picked, 1)
    )
    review = _call(
        cfg.review_prompt,
        Review,
        settings,
        client,
        result,
        draft_lines=lines,
        rules=scrub(numbered).text,
        code=code,
    )
    if review is None:
        result.dropped.append("review failed: rules kept as distilled")
        result.rules = [
            CheckedRule(text=r.text, dimension=r.dimension, source="guide", cites=r.cites,
                        rests_on=list(r.rests_on))
            for r in picked
        ]  # fmt: skip
        return result
    verdicts = {v.number: v for v in review.verdicts}
    for i, r in enumerate(picked, 1):
        v = verdicts.get(i)
        if v is not None and v.verdict == "unsupported":
            result.dropped.append(f"rule {i}: unsupported by the code ({v.evidence[:120]})")
            continue
        revised = v is not None and v.verdict == "revised" and bool(v.text.strip())
        result.rules.append(
            CheckedRule(
                text=v.text if revised and v is not None else r.text,
                dimension=r.dimension,
                source="revised" if revised else "guide",
                cites=r.cites,
                rests_on=list(r.rests_on),
            )
        )
    for a in review.added:
        good = [n for n in a.rests_on if tools.exists(n)]
        if a.rests_on and not good:
            result.dropped.append("an added detail rests only on names the graph lacks")
            continue
        result.rules.append(
            CheckedRule(text=a.text, dimension=a.dimension, source="inferred", cites="the code",
                        rests_on=good)
        )  # fmt: skip
    return result


def _kept_code(scouted: ScoutResult, tools: GraphTools, limit: int) -> str:
    blocks: list[str] = []
    used = 0
    for t in sorted(scouted.kept, key=lambda t: -(t.read.relevance if t.read else 0)):
        block = f"### {t.kind} {t.name}\n{tools.snippet(t.name, t.kind)}"
        if used + len(block) > limit:
            continue
        blocks.append(block)
        used += len(block)
    return "\n\n".join(blocks)


def _call(
    version: str,
    reply: type[T],
    settings: Settings,
    client: LLMClient,
    result: TicketRules,
    **values: str,
) -> T | None:
    prompt = load_prompt(version, settings.paths.prompts_dir)
    try:
        out = complete_structured(
            client,
            LLMRequest(
                messages=(
                    Message(role="system", content=prompt.system),
                    Message(role="user", content=prompt.render_user(**values)),
                ),
                temperature=settings.llm.temperature,
                seed=settings.llm.seed,
                max_output_tokens=min(settings.llm.max_output_tokens, 4000),
                json_schema=strict_schema(reply),
                model=model_name(settings, "rules"),
            ),
            reply,
            max_retries=settings.llm.max_retries_on_bad_json,
        )
    except (LLMError, StructuredOutputError):
        result.llm_calls += 1
        return None
    result.llm_calls += out.attempts
    return out.value
