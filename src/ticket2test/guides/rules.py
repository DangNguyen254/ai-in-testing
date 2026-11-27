"""Area rules (``guide_v4``, P20 Track B): build once per area, check against the code, render.

The material is what ``pick_material`` picks for the old guides (the area summary, typical tests
with an entry, the class scaffold, helpers and what they call, page objects), taken from an
index with the ``left_out`` tests cut (an eval's references), so a rules guide can't describe
them. The model writes meaning only (``models/rules.py``); code drops every name the index
lacks: an item that rested only on unknown names goes, a behaviour of an unknown member goes,
a field whose first key no entry has goes.

Stored as ``<area>.json`` (and ``.md``) in ``rules.dir``, by default ``<the guides folder>/rules``
of the original repo (an eval's repo copy has another folder name: look the folder up from the
original repo, never the copy).
"""

from __future__ import annotations

import hashlib
import re
import time
from datetime import UTC, datetime
from pathlib import Path

from ticket2test.config import Settings
from ticket2test.generate.context import estimate_tokens
from ticket2test.guides.budget import (
    BudgetExceeded,
    BudgetGuard,
    CostUnknown,
    call_cost,
    load_calibration,
    save_calibration,
)
from ticket2test.guides.check import _Known
from ticket2test.guides.inputs import pick_material
from ticket2test.guides.run import BudgetError, guide_path, guides_dir
from ticket2test.index.indexer import IndexData
from ticket2test.llm.base import LLMClient, LLMError, LLMRequest, Message
from ticket2test.llm.factory import model_name
from ticket2test.llm.meter import UsageMeter
from ticket2test.llm.schema import strict_schema
from ticket2test.llm.structured import StructuredOutputError, complete_structured
from ticket2test.models.guide import GuidePlanItem, GuideRun
from ticket2test.models.rules import AreaRules, Behaviour, FieldNote, Note, Rule, RulesOutput
from ticket2test.prompts import load_prompt
from ticket2test.suitemap import build_map


def rules_dir(repo_root: Path, settings: Settings) -> Path:
    """The rules folder of the original repo (pass the repo, never an eval's copy)."""
    return settings.rules.dir or guides_dir(repo_root, settings) / "rules"


def load_rules(folder: Path, area: str) -> AreaRules | None:
    try:
        return AreaRules.model_validate_json(guide_path(folder, area).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def without(index: IndexData, left_out: set[str] | frozenset[str]) -> IndexData:
    """The index with these tests cut (their chunks, so their code and entries)."""
    if not left_out:
        return index
    return index.model_copy(update={"chunks": [c for c in index.chunks if c.id not in left_out]})


def run_rules(
    index: IndexData,
    settings: Settings,
    client: LLMClient | None,
    folder: Path,
    budget_usd: float | None = None,
    estimate_only: bool = False,
    force: bool = False,
    areas: list[str] | None = None,
    left_out: set[str] | frozenset[str] = frozenset(),
) -> GuideRun:
    """Build the rules guides of ``areas`` (all when None), largest first, within the budget
    (the ``guides`` section's ceiling and calibration; the ``guide`` step's model)."""
    cfg = settings.guides
    budget = cfg.max_budget_usd if budget_usd is None else budget_usd
    if budget > cfg.max_budget_usd:
        raise BudgetError(
            f"budget ${budget:.2f} is above guides.max_budget_usd (${cfg.max_budget_usd:.2f})"
        )
    prompt = load_prompt(settings.rules.prompt, settings.paths.prompts_dir)
    model = model_name(settings, "guide")
    cut = without(index, left_out)
    suite_map = build_map(cut, settings)
    left_key = hashlib.sha256("\n".join(sorted(left_out)).encode()).hexdigest()[:12]
    run = GuideRun(
        repo_root=suite_map.repo_root,
        created_at=datetime.now(UTC),
        model=model,
        prompt_version=prompt.version,
        estimate_only=estimate_only,
        budget_usd=budget,
        ceiling_usd=cfg.max_budget_usd,
        prices_known=model in cfg.prices,
        items=[],
    )
    calibration = load_calibration(folder, model, settings)
    run.overhead_tokens = calibration.overhead_tokens
    run.output_allowance_tokens = calibration.output_tokens
    meter = UsageMeter(client) if client is not None and not estimate_only else None
    guard = BudgetGuard(meter, model, settings, budget, calibration) if meter is not None else None
    wanted = [a for a in suite_map.areas if areas is None or a.name in areas]
    built = 0
    for summary in sorted(wanted, key=lambda a: (-a.tests, a.name)):
        material = pick_material(summary, cut, settings)
        user = prompt.render_user(area=summary.name, material=material.text)
        tokens_in = estimate_tokens(prompt.system + user, settings.context.chars_per_token)
        item = GuidePlanItem(
            area=summary.name,
            tests=summary.tests,
            status="planned",
            input_tokens_estimate=tokens_in,
            max_output_tokens=calibration.output_tokens,
            cost_estimate_usd=call_cost(
                tokens_in + calibration.overhead_tokens, calibration.output_tokens, model, settings
            ),
        )
        run.items.append(item)
        digest = f"{summary.digest}+{left_key}"
        stored = load_rules(folder, summary.name)
        if (
            not force
            and stored is not None
            and stored.digest == digest
            and stored.prompt_version == prompt.version
            and stored.model == model
        ):
            item.status = "up_to_date"
            continue
        if estimate_only:
            continue
        if run.stopped:
            item.status = "stopped"
            continue
        if built >= cfg.max_areas_per_run:
            item.status = "over_limit"
            continue
        assert meter is not None and guard is not None
        started = time.monotonic()
        before, spent_before = meter.usage, guard.spent_usd
        try:
            reply = complete_structured(
                guard,
                LLMRequest(
                    messages=(
                        Message(role="system", content=prompt.system),
                        Message(role="user", content=user),
                    ),
                    temperature=settings.llm.temperature,
                    seed=settings.llm.seed,
                    max_output_tokens=cfg.max_output_tokens,
                    json_schema=strict_schema(RulesOutput),
                    model=model,
                ),
                RulesOutput,
                max_retries=settings.llm.max_retries_on_bad_json,
            )
        except BudgetExceeded as exc:
            item.status = "over_budget" if meter.usage == before else "failed"
            item.note = str(exc)[:300]
            run.stopped = item.note
        except CostUnknown as exc:
            item.status = "failed"
            item.note = f"{exc}: stopping"
            run.stopped = item.note
        except (LLMError, StructuredOutputError) as exc:
            item.status = "failed"
            item.note = str(exc)[:300]
        else:
            checked, removed = check_rules(reply.value, cut)
            save_rules(
                folder,
                AreaRules(
                    area=summary.name,
                    digest=digest,
                    sources=summary.sources,
                    model=model,
                    prompt_version=prompt.version,
                    built_at=datetime.now(UTC),
                    left_out=len(left_out),
                    input_pieces=material.pieces,
                    input_tokens_estimate=tokens_in,
                    rules=checked,
                    raw=reply.value,
                    removed=removed,
                    usage=meter.usage.minus(before),
                    cost_usd=round(guard.spent_usd - spent_before, 6),
                ),
            )
            built += 1
            item.status = "built"
            item.removed = len(removed)
        item.usage = meter.usage.minus(before)
        item.cost_usd = round(guard.spent_usd - spent_before, 6)
        item.seconds = round(time.monotonic() - started, 1)
        run.spent_usd = guard.spent_usd
    if guard is not None and guard.calibration.calls:
        save_calibration(folder, model, guard.calibration)
    return run


def check_rules(output: RulesOutput, index: IndexData) -> tuple[RulesOutput, list[str]]:
    """Drop what the code doesn't have. Returns (checked, removed with reasons)."""
    known = _Known(index)
    removed: list[str] = []

    def ok(name: str) -> bool:
        return known.code_name(name) or known.mention(name)

    def anchored(item: Rule | Note, label: str) -> Rule | Note | None:
        good = [n for n in item.rests_on if ok(n)]
        removed.extend(f"{label}: unknown name {n!r}" for n in item.rests_on if n not in good)
        if item.rests_on and not good:
            removed.append(f"{label} dropped: rests only on unknown names")
            return None
        return item.model_copy(update={"rests_on": good})

    rules = [r for i, x in enumerate(output.rules, 1) if (r := anchored(x, f"rule {i}"))]
    data = [n for i, x in enumerate(output.data_meaning, 1) if (n := anchored(x, f"data {i}"))]
    pitfalls = [n for i, x in enumerate(output.pitfalls, 1) if (n := anchored(x, f"pitfall {i}"))]
    behaviours: list[Behaviour] = []
    for b in output.behaviours:
        if ok(b.name):
            behaviours.append(b)
        else:
            removed.append(f"behaviour dropped: unknown name {b.name!r}")
    fields: list[FieldNote] = []
    for f in output.fields:
        head = re.split(r"[.\[]", f.key, maxsplit=1)[0]
        if head and head in known.words:
            fields.append(f)
        else:
            removed.append(f"field dropped: no entry has the key {f.key!r}")
    checked = output.model_copy(
        update={
            "rules": rules,
            "data_meaning": data,
            "pitfalls": pitfalls,
            "behaviours": behaviours,
            "fields": fields,
        }
    )
    return checked, removed


def save_rules(folder: Path, rules: AreaRules) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    path = guide_path(folder, rules.area)
    path.write_text(rules.model_dump_json(indent=2), encoding="utf-8")
    path.with_suffix(".md").write_text(render_rules(rules), encoding="utf-8")


def rules_text(r: AreaRules) -> str:
    """One area's rules as numbered items, for distilling (``<area> rule 3`` is citable)."""
    o = r.rules
    rows = [f"## Area {r.area}", f"purpose: {o.purpose}"]

    def on(names: list[str]) -> str:
        return f" (rests on: {', '.join(names)})" if names else ""

    rows += [
        f"rule {i} [{x.dimension}]: {x.text}{on(x.rests_on)}" for i, x in enumerate(o.rules, 1)
    ]
    rows += [
        f"behaviour {i}: {b.name}: {b.does}"
        + (f"; also {b.side_effects}" if b.side_effects else "")
        for i, b in enumerate(o.behaviours, 1)
    ]
    rows += [f"data {i}: {x.text}{on(x.rests_on)}" for i, x in enumerate(o.data_meaning, 1)]
    rows += [f"field {i}: {f.key} is {f.role}: {f.why}" for i, f in enumerate(o.fields, 1)]
    rows += [f"pitfall {i}: {x.text}{on(x.rests_on)}" for i, x in enumerate(o.pitfalls, 1)]
    return "\n".join(rows)


def render_rules(r: AreaRules) -> str:
    cost = f"${r.cost_usd:.4f}" if r.cost_usd is not None else "unknown"
    lines = [
        f"# Area rules: {r.area}",
        "",
        f"Written by `{r.model}` (prompt `{r.prompt_version}`) on {r.built_at:%Y-%m-%d %H:%M UTC}; "
        f"{r.left_out} test(s) left out of its material; cost {cost}.",
        "",
        rules_text(r),
        "",
        "## Check",
        "",
    ]
    lines += [f"- Removed: {x}" for x in r.removed] or ["- Removed: nothing"]
    return "\n".join(lines) + "\n"
