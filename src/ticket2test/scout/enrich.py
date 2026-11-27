"""The ticket enriched (P20): the scout's findings and the area rules, as context for the draft
and the steps after it (the flow: ticket -> analysis -> the tracks -> draft -> retrieval ->
writer; the tracks replace no stage).

``enrich`` runs Track A (``scout.enabled``) and Track B (``rules.use``) for one ticket, caches the
result (both tracks' outputs, by ticket, analysis, prompts, models and the tests left out), and
``enrichment_text`` renders what the draft and the writer read: the kept targets with their role,
what each does for the ticket and which ticket step it serves, the alternatives, and the
reviewed rules with their source. Context, never instructions: the ticket wins.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from ticket2test.config import Settings
from ticket2test.guides.rules import rules_dir
from ticket2test.index.indexer import IndexData
from ticket2test.llm.base import LLMClient
from ticket2test.llm.factory import model_name
from ticket2test.models.draft import TicketAnalysis
from ticket2test.models.rules import TicketRules
from ticket2test.models.scout import ScoutResult
from ticket2test.models.ticket import Ticket
from ticket2test.scout.rules import ticket_rules
from ticket2test.scout.run import scout
from ticket2test.scout.tools import GraphTools
from ticket2test.suitemap import build_map
from ticket2test.suitemodel.cache import model_for


@dataclass
class Enrichment:
    scouted: ScoutResult
    rules: TicketRules | None
    llm_calls: int
    cached: bool

    @property
    def text(self) -> str:
        return enrichment_text(self.scouted, self.rules)


def enrich(
    ticket: Ticket,
    analysis: TicketAnalysis | None,
    index: IndexData,
    repo_root: Path,
    settings: Settings,
    client: LLMClient,
    cache_dir: Path,
    hidden: frozenset[str] | set[str] = frozenset(),
) -> Enrichment:
    """``index``: the suite the ticket is read against (an eval's leave-one-out copy);
    ``repo_root``: the original repo, whose rules folder holds the rules (never a copy);
    ``hidden``: tests to leave out of the graph tools (none needed on a copy without them)."""
    key = _key(ticket, analysis, settings, hidden)
    path = cache_dir / "enrich" / f"{key}.json"
    if path.is_file():
        saved = json.loads(path.read_text(encoding="utf-8"))
        kept = TicketRules.model_validate(saved["rules"]) if saved.get("rules") else None
        return Enrichment(ScoutResult.model_validate(saved["scout"]), kept, 0, True)
    tools = GraphTools(model_for(index, settings), index, settings, hidden)
    scouted = scout(ticket, analysis, tools, settings, client)
    calls = scouted.llm_calls
    rules: TicketRules | None = None
    if settings.rules.use:
        rules = ticket_rules(
            ticket, analysis, scouted, tools, build_map(index, settings),
            rules_dir(repo_root, settings), settings, client,
        )  # fmt: skip
        calls += rules.llm_calls
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "scout": scouted.model_dump(mode="json"),
                "rules": rules.model_dump(mode="json") if rules else None,
            }
        ),
        encoding="utf-8",
    )
    return Enrichment(scouted, rules, calls, False)


def enrichment_text(scouted: ScoutResult, rules: TicketRules | None) -> str:
    """What the draft and the writer read. Empty when the tracks found nothing."""
    blocks: list[str] = []
    kept = sorted(scouted.kept, key=lambda t: (-(t.read.relevance if t.read else 0), t.name))
    tests = [t for t in kept if t.kind == "test"]
    others = [t for t in kept if t.kind != "test"]

    def row(t_kind: str, name: str, role: str, does: str, uses: str) -> str:
        return f"- {t_kind} {name} ({role}): {does}" + (f" Serves: {uses}." if uses else "")

    for title, group in (("Tests of the same kind", tests), ("Members and helpers", others)):
        rows = []
        for t in group:
            read = t.read
            if read is None:
                continue
            uses = "; ".join(f"{u.line} -> {u.member}" for u in read.uses)
            rows.append(row(t.kind, t.name, read.role, read.role_in_ticket, uses))
        if rows:
            blocks.append(f"{title} (found by reading the suite):\n" + "\n".join(rows))
    alternatives = sorted({a for t in kept if t.read for a in t.read.alternatives})
    if alternatives:
        blocks.append(
            "Other readings to keep in mind:\n" + "\n".join(f"- {a}" for a in alternatives[:6])
        )
    if rules is not None and rules.rules:
        label = {
            "guide": "area rule",
            "revised": "area rule, corrected",
            "inferred": "from the code",
        }
        blocks.append(
            "Rules of the area (checked against the code):\n"
            + "\n".join(f"- [{r.dimension}] {r.text} ({label[r.source]})" for r in rules.rules)
        )
    return "\n\n".join(blocks)


def _key(
    ticket: Ticket,
    analysis: TicketAnalysis | None,
    settings: Settings,
    hidden: frozenset[str] | set[str],
) -> str:
    s, r = settings.scout, settings.rules
    parts = [
        ticket.model_dump_json(),
        analysis.model_dump_json() if analysis else "",
        s.model_dump_json(exclude={"enabled", "max_parallel"}),
        r.model_dump_json(exclude={"dir"}) if r.use else "rules off",
        model_name(settings, "investigate"),
        model_name(settings, "rules"),
        "\n".join(sorted(hidden)),
    ]
    return hashlib.sha256("\x00".join(parts).encode()).hexdigest()[:24]
