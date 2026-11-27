"""The golden set: real tickets with the test a person wrote, run k times each and scored against
that test (docs/archive/design-step-plan.md, Step 1).

Each run is the generation eval for one pair (leave-one-out, the pair's reviewed draft when it has
one), scored by ``eval.reference``. The report gives, per criterion, **pass@1** (the share of all
runs that pass) and **pass^k** (the share of tickets whose k runs all pass): one lucky run no
longer looks like a fix, and an old problem coming back shows as a low pass^k.

The report is saved after every run (``checkpoint``), so a run that stops, by a crash, a lost
connection or Ctrl+C, loses at most the run in progress and continues from its report
(``resume``): the runs it holds are skipped, except those that failed on a model call.

Written next to the report: ``c6.csv`` (a person's yes/no per run: do the checks cover the
expected outcome?), merged back with ``golden-report --c6``, and ``open-coding.md`` (one line
per run for the error analysis: the first failure, in a person's words).
"""

from __future__ import annotations

import csv
import gc
import shutil
import time
from collections import Counter
from collections.abc import Callable, Collection
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from ticket2test.config import Settings
from ticket2test.eval.generation import (
    GenerationPairResult,
    _one,
    hidden_tests,
    loo_copy,
    loo_settings,
)
from ticket2test.eval.pairs import EvalCache, EvalPair, PairSet
from ticket2test.eval.reference import CRITERIA, ReferenceFacts, reference_facts, score
from ticket2test.eval.retrieval import manifest_test_to_chunk_id
from ticket2test.index.callnames import MODULE
from ticket2test.index.chunks import is_test_file
from ticket2test.index.indexer import IndexData, update_index
from ticket2test.llm.base import LLMClient
from ticket2test.llm.factory import model_name
from ticket2test.llm.meter import Usage, UsageMeter, usage_of
from ticket2test.validate.validator import clear_index_caches


class GoldenRun(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pair_id: str
    run: int
    result: GenerationPairResult
    scores: dict[str, Any]
    c6: bool | None = None  # a person's answer, merged from c6.csv
    kept: str = ""  # where the run's output was written


class GoldenReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str
    set_name: str
    created_at: datetime
    repeat: int
    config: dict[str, Any] = Field(default_factory=dict)
    runs: list[GoldenRun] = Field(default_factory=list)
    llm_calls: int = 0
    usage: Usage | None = None
    elapsed_seconds: float = 0.0

    def summary(self) -> dict[str, dict[str, float | None]]:
        """Per criterion: pass@1 over all runs, pass^k over tickets (all runs pass)."""
        criteria = [*CRITERIA, "c6"]
        by_pair: dict[str, list[GoldenRun]] = {}
        for run in self.runs:
            by_pair.setdefault(run.pair_id, []).append(run)
        out: dict[str, dict[str, float | None]] = {}
        for name in criteria:
            values = [_value(r, name) for r in self.runs]
            known = [v for v in values if v is not None]
            pairs = [
                [_value(r, name) for r in runs]
                for runs in by_pair.values()
                if all(_value(r, name) is not None for r in runs)
            ]
            out[name] = {
                "pass@1": round(sum(known) / len(known), 3) if known else None,
                "pass^k": round(sum(all(p) for p in pairs) / len(pairs), 3) if pairs else None,
            }
        return out


def _value(run: GoldenRun, name: str) -> bool | None:
    if name == "c6":
        return run.c6
    if run.result.status != "generated":
        return False
    return bool(run.scores.get(name))


def reference_area(facts: ReferenceFacts, index: IndexData) -> tuple[str, str] | None:
    """The reference's folder and the first base class of its class (eval.oracle_area)."""
    record = index.files.get(facts.file_path)
    info = record.info if record else None
    cls = next((c for c in info.classes if c.name == facts.class_name), None) if info else None
    if cls is None or not cls.bases:
        return None
    base = index.catalog.resolve_type(cls.bases[0], info.module) if info else None
    if base is None:
        return None
    return facts.file_path.rpartition("/")[0], base.name


def reference_pages(
    facts: ReferenceFacts, index: IndexData, settings: Settings, limit: int
) -> list[str]:
    """eval.oracle_pages: the classes holding the reference's resolved calls, writes and
    checks (its own helpers unfolded), outside test files and the reference class's own
    lineage, most first, up to ``limit`` (class qualnames)."""
    catalog = index.catalog
    record = index.files.get(facts.file_path)
    module = record.info.module if record is not None and record.info is not None else None
    own = catalog.class_named(facts.class_name, module) if facts.class_name else None
    lineage = {e.qualname for e in catalog.mro(own.qualname)} if own is not None else set()
    count: Counter[str] = Counter()
    for written, key in facts.keys:
        if key == written or "." not in key or key.startswith(("self.", MODULE)):
            continue  # unresolved
        entry = catalog.class_named(key.rsplit(".", 1)[0], module)
        if (
            entry is None
            or entry.qualname in lineage
            or is_test_file(entry.file_path, settings.index)
        ):
            continue
        count[entry.qualname] += 1
    return [q for q, _ in sorted(count.items(), key=lambda x: (-x[1], x[0]))[:limit]]


def run_golden(
    pair_set: PairSet,
    project_root: Path,
    settings: Settings,
    client: LLMClient,
    repeat: int,
    label: str,
    keep_dir: Path,
    collect: bool = False,
    progress: Callable[[str], None] | None = None,
    checkpoint: Path | None = None,
    resume: GoldenReport | None = None,
) -> GoldenReport:
    """Two phases, so at most one index is in memory at a time (a large suite's index is over a
    gigabyte): first, with the full index, each pair's reference facts and leave-one-out copy;
    then, pair by pair, the copy's index and its runs.

    ``checkpoint``: the report so far is written there after every run. ``resume``: an earlier,
    unfinished report of the same set and configuration (``ValueError`` otherwise): its runs
    are kept, and only the missing ones, and those that failed on a model call, are run."""
    say = progress or (lambda _: None)
    repeat = max(1, min(repeat, settings.eval.max_golden_repeat))
    config = config_snapshot(settings)
    report = GoldenReport(
        label=label,
        set_name=pair_set.name,
        created_at=datetime.now(UTC),
        repeat=repeat,
        config=config,
    )
    if resume is not None:
        _check_resumable(resume, pair_set, config)
        kept_runs = [r for r in resume.runs if not _retry(r)]
        report = resume.model_copy(update={"repeat": repeat, "runs": kept_runs})
        say(
            f"resuming {resume.label}: {len(kept_runs)} run(s) kept, "
            f"{len(resume.runs) - len(kept_runs)} failed on a model call and run again"
        )
    have = {(r.pair_id, r.run) for r in report.runs}
    order = {p.id: n for n, p in enumerate(pair_set.pairs)}
    todo = [p for p in pair_set.pairs if any((p.id, n) not in have for n in range(1, repeat + 1))]
    if not todo:
        say("nothing left to run")
        return report
    repo = project_root / pair_set.repo_path
    say(f"indexing the suite: {repo}")
    index: IndexData | None = update_index(repo, settings)[0]
    assert index is not None
    prepared: list[tuple[EvalPair, ReferenceFacts | None, Path, set[str]]] = []
    areas: dict[str, tuple[str, str]] = {}  # eval.oracle_area: the reference's folder and base
    pages: dict[str, list[str]] = {}  # eval.oracle_pages: the classes the reference works on
    copy_made: dict[str, float] = {}  # seconds to make each pair's copy (eval only)
    for number, pair in enumerate(todo, start=1):
        linked = {manifest_test_to_chunk_id(t) for t in pair.tests} | hidden_tests(pair.hide, index)
        facts = reference_facts(pair.tests, index, settings, linked)
        if settings.eval.oracle_area and facts is not None:
            found = reference_area(facts, index)
            if found is not None:
                areas[pair.id] = found
        if settings.eval.oracle_pages and facts is not None:
            pages[pair.id] = reference_pages(facts, index, settings, settings.eval.oracle_pages)
        made_started = time.monotonic()
        copy = loo_copy(pair, repo, index, linked, settings, whole=collect)
        copy_made[pair.id] = time.monotonic() - made_started
        say(f"[{number}/{len(todo)}] {pair.id}: copy without {len(linked)} test(s) ready")
        prepared.append((pair, facts, copy, linked))
    index = None  # the full index isn't needed again: free it before the copies are indexed
    clear_index_caches()
    gc.collect()
    metered = UsageMeter(client)
    cache = EvalCache(settings)
    conventions = (
        (project_root / pair_set.conventions_doc).read_text(encoding="utf-8")
        if pair_set.conventions_doc
        else None
    )
    started = time.monotonic()
    before = usage_of(metered)
    earlier_usage, earlier_seconds = report.usage, report.elapsed_seconds

    def save() -> None:
        """The totals so far (earlier sessions included), and the report on disk."""
        report.runs.sort(key=lambda r: (order.get(r.pair_id, len(order)), r.run))
        report.llm_calls = sum(r.result.llm_calls for r in report.runs)
        after = usage_of(metered)
        if before is not None and after is not None:
            spent = after.minus(before)
            report.usage = earlier_usage.plus(spent) if earlier_usage else spent
        report.elapsed_seconds = round(earlier_seconds + time.monotonic() - started, 1)
        if checkpoint is not None:  # written whole, then swapped in: a crash can't cut it short
            checkpoint.parent.mkdir(parents=True, exist_ok=True)
            partial = checkpoint.with_name(checkpoint.name + ".partial")
            partial.write_text(report.model_dump_json(indent=2), encoding="utf-8")
            partial.replace(checkpoint)

    total = len(pair_set.pairs) * repeat
    done = len(have)
    for pair, facts, copy, linked in prepared:
        say(f"{pair.id}: indexing its copy")
        copy_started = time.monotonic()
        used_index = update_index(copy, loo_settings(settings))[0]
        copy_seconds = time.monotonic() - copy_started + copy_made.get(pair.id, 0.0)
        pin = (
            (facts.file_path, facts.class_name)
            if settings.eval.oracle_template and facts is not None and facts.class_name
            else None
        )
        steps = sorted(facts.calls) if settings.eval.oracle_steps and facts is not None else None
        area = areas.get(pair.id)
        given = pages.get(pair.id)
        pending = [run for run in range(1, repeat + 1) if (pair.id, run) not in have]

        def make(
            run: int,
            pair: EvalPair = pair,
            copy: Path = copy,
            linked: set[str] = linked,
            used_index: IndexData = used_index,
            pin: tuple[str, str] | None = pin,
            steps: list[str] | None = steps,
            area: tuple[str, str] | None = area,
            given: list[str] | None = given,
        ) -> tuple[int, Any, dict[str, Any], float]:
            """One run, kept in its own staging folder so runs made together don't collide."""
            stage = keep_dir / pair.id / f".stage-r{run}"
            if stage.exists():  # a run that was cut short
                shutil.rmtree(stage)
            capture: dict[str, Any] = {}
            run_started = time.monotonic()
            result = _one(
                pair, pair_set, project_root, copy, used_index, settings, metered, cache,
                conventions, True, collect, False, True, stage, capture,
                prepared=(copy, used_index, linked),
                pin_class=pin,
                oracle_steps=steps,
                oracle_area=area,
                oracle_pages=given,
            )  # fmt: skip
            return run, result, capture, time.monotonic() - run_started

        workers = min(settings.eval.golden_parallel, len(pending))
        pool = ThreadPoolExecutor(max_workers=workers) if workers > 1 else None
        try:
            outcomes = pool.map(make, pending) if pool is not None else map(make, pending)
            for run, result, capture, seconds in outcomes:  # in run order, each as it ends
                folder = keep_dir / pair.id / f"r{run}"
                stage = keep_dir / pair.id / f".stage-r{run}"
                done += 1
                say(
                    f"run {done}/{total} {pair.id} r{run}: {result.status}, "
                    f"{result.llm_calls} call(s), {seconds:.0f} s"
                    + (f" ({result.error[:120]})" if result.error else "")
                    + (f", template pinned: {capture['pinned']}" if "pinned" in capture else "")
                    + (f", calls given: {len(steps)}" if steps is not None else "")
                    + (f", plan: {result.plan}" if result.plan else "")
                    + (", area given" if area is not None else "")
                )
                kept = stage / pair.id
                if kept.exists():  # _one writes <stage>/<pair id>: move it to the run's folder
                    folder.parent.mkdir(parents=True, exist_ok=True)
                    if folder.exists():
                        shutil.rmtree(folder)
                    kept.rename(folder)
                shutil.rmtree(stage, ignore_errors=True)
                scores = score(
                    capture.get("generated"),
                    facts,
                    settings,
                    result.warnings,
                    result.final_ok,
                    result.collect_ok,
                    used_index,
                )
                if copy_seconds:  # the eval's own setup, on the pair's first run made
                    result.timings["copy index (eval only)"] = round(
                        result.timings.get("copy index (eval only)", 0.0) + copy_seconds, 1
                    )
                    copy_seconds = 0.0
                report.runs.append(
                    GoldenRun(
                        pair_id=pair.id,
                        run=run,
                        result=result,
                        scores=scores.as_dict(),
                        kept=str(folder) if folder.exists() else "",
                    )
                )
                save()
        finally:
            if pool is not None:
                pool.shutdown(wait=True)
        del used_index  # one copy's index at a time
        clear_index_caches()
        gc.collect()
    save()
    return report


STAGES = [
    "copy index (eval only)", "draft", "enrich", "retrieval", "suite model", "picker", "generate",
    "collect", "model calls",
]  # fmt: skip


def time_table(runs: list[GoldenRun]) -> list[str]:
    """Mean seconds per stage over the runs that recorded timings, a pair's first run apart
    from its later ones (the eval's setup and the caches fill on the first)."""
    timed = [r for r in runs if r.result.timings]
    if not timed:
        return []
    groups = {
        "first run": [r for r in timed if r.run == 1],
        "later runs": [r for r in timed if r.run > 1],
    }
    lines = [
        "",
        "Time per run, mean seconds (model calls: the waiting on the model, inside the stages):",
        "",
        "| Stage | " + " | ".join(f"{g} ({len(rs)})" for g, rs in groups.items()) + " |",
        "|---|" + "---|" * len(groups),
    ]
    for stage in [*STAGES, "total"]:
        cells = []
        for rs in groups.values():
            values = [
                r.result.seconds if stage == "total" else r.result.timings.get(stage, 0.0)
                for r in rs
            ]
            cells.append(f"{sum(values) / len(values):.0f}" if values else "-")
        lines.append(f"| {stage} | " + " | ".join(cells) + " |")
    return lines


def _retry(run: GoldenRun) -> bool:
    """A run to make again on resume: it failed on a model call (a lost connection, a timeout,
    a reply that never parsed), not on a bug of ours, which would only fail again."""
    result = run.result
    return result.status == "failed" and not result.error.startswith("unexpected ")


def _check_resumable(earlier: GoldenReport, pair_set: PairSet, config: dict[str, Any]) -> None:
    """A report continues only with the set and the configuration it began with: one report
    never mixes two. Raises ``ValueError`` naming what differs."""
    if earlier.set_name != pair_set.name:
        raise ValueError(
            f"the report is of the set {earlier.set_name!r}, not {pair_set.name!r}: not resumed"
        )
    known = {p.id for p in pair_set.pairs}
    gone = sorted({r.pair_id for r in earlier.runs} - known)
    if gone:
        raise ValueError(f"the report has runs of pairs not in this set ({gone}): not resumed")
    differing = sorted(k for k in earlier.config.keys() | config.keys()
                       if earlier.config.get(k) != config.get(k))  # fmt: skip
    if differing:
        raise ValueError(
            "the configuration changed since the report began ("
            + ", ".join(differing)
            + "): not resumed. Start a new run, or restore the configuration."
        )


def select_pairs(pair_set: PairSet, wanted: list[str] | None) -> PairSet:
    """The pair set with only the pairs named (ids, repeatable or comma-separated); all of
    them when none is named. An unknown id is an error, so a typo doesn't silently run less."""
    if not wanted:
        return pair_set
    ids = [i.strip() for raw in wanted for i in raw.split(",") if i.strip()]
    known = {p.id for p in pair_set.pairs}
    unknown = [i for i in ids if i not in known]
    if unknown:
        raise ValueError(f"no pair {', '.join(unknown)} in {pair_set.name} (has {len(known)})")
    keep = set(ids)
    return pair_set.model_copy(update={"pairs": [p for p in pair_set.pairs if p.id in keep]})


def rescore_golden(
    report: GoldenReport,
    pair_set: PairSet,
    project_root: Path,
    settings: Settings,
    progress: Callable[[str], None] | None = None,
    skip: Collection[str] = (),
    after_pair: Callable[[str], None] | None = None,
) -> int:
    """Score a finished run again from its kept outputs (after a scorer fix): no model calls.
    The reference facts come from the full index, each run's calls resolve against its pair's
    leave-one-out copy (left in the cache by the run, rebuilt if gone). The C6 answers stay.
    ``skip``: pairs already re-scored (a resumed re-score); ``after_pair`` is called with each
    pair's id once its runs are scored, so the caller can save. Returns how many runs were
    scored."""
    from ticket2test.models.generated import GeneratedTest

    say = progress or (lambda _: None)
    repo = project_root / pair_set.repo_path
    say(f"indexing the suite: {repo}")
    index: IndexData | None = update_index(repo, settings)[0]
    assert index is not None
    pairs = {p.id: p for p in pair_set.pairs}
    facts: dict[str, tuple[ReferenceFacts | None, Path]] = {}
    for pair_id in dict.fromkeys(r.pair_id for r in report.runs):
        pair = pairs.get(pair_id)
        if pair is None or pair_id in skip:
            continue
        linked = {manifest_test_to_chunk_id(t) for t in pair.tests} | hidden_tests(pair.hide, index)
        copy = settings.paths.cache_dir / "eval" / "loo" / pair.id
        if not copy.is_dir():
            copy = loo_copy(pair, repo, index, linked, settings)
        facts[pair_id] = (reference_facts(pair.tests, index, settings, linked), copy)
    index = None
    clear_index_caches()
    gc.collect()
    scored = 0
    for pair_id, (pair_facts, copy) in facts.items():
        say(f"{pair_id}: indexing its copy")
        used_index = update_index(copy, loo_settings(settings))[0]
        for run in report.runs:
            if run.pair_id != pair_id or not run.kept:
                continue
            path = Path(run.kept) / "generated.json"
            generated = (
                GeneratedTest.model_validate_json(path.read_text(encoding="utf-8"))
                if path.is_file()
                else None
            )
            result = run.result
            run.scores = score(
                generated,
                pair_facts,
                settings,
                result.warnings,
                result.final_ok,
                result.collect_ok,
                used_index,
            ).as_dict()
            scored += 1
        del used_index
        clear_index_caches()
        gc.collect()
        if after_pair is not None:
            after_pair(pair_id)
    return scored


def write_whole(path: Path, text: str) -> None:
    """Write ``text`` to a side file, then swap it in: a crash or a lost connection leaves the
    old file or the new one, never half of one."""
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".partial")
    partial.write_text(text, encoding="utf-8")
    partial.replace(path)


def config_snapshot(settings: Settings) -> dict[str, Any]:
    """The switches an ablation changes, so two reports can be compared."""
    g, k = settings.generate, settings.knowledge
    return {
        "models": {s: model_name(settings, s) for s in ("draft", "query_rewrite", "generate")},
        "prompts": {
            "draft": settings.draft.prompt_version,
            "generate": g.prompt_version,
            "repair": settings.repair.prompt_version,
        },
        "context.max_tokens": settings.context.max_tokens,
        "guides.use_in_generation": settings.guides.use_in_generation,
        "scout.enabled": settings.scout.enabled,
        "scout.scope_prompt": settings.scout.scope_prompt,
        "rules.use": settings.rules.use,
        "draft.enriched_prompt": settings.draft.enriched_prompt,
        "guides.framework": settings.guides.framework,
        "knowledge.use_in_draft": k.use_in_draft,
        "knowledge.use_in_generation": k.use_in_generation,
        "knowledge.use_in_templates": k.use_in_templates,
        "knowledge.search_named_classes": k.search_named_classes,
        "knowledge.glossary": str(k.glossary) if k.glossary else None,
        "generate.reuse.coverage_check": g.reuse.coverage_check,
        "generate.reuse.both_means_unspecified": g.reuse.both_means_unspecified,
        "generate.reuse.kind_fallback": g.reuse.kind_fallback,
        "generate.reuse.classes_from_domain": g.reuse.classes_from_domain,
        "generate.reuse.template_class_wins": g.reuse.template_class_wins,
        "generate.reuse.glossary_class_wins": g.reuse.glossary_class_wins,
        "generate.context_helpers": g.context_helpers,
        "generate.seed_floor": g.seed_floor,
        "generate.planner.enabled": g.planner.enabled,
        "generate.picker.enabled": g.picker.enabled,
        "generate.picker.new_area_only": g.picker.new_area_only,
        "generate.picker.soft_gaps": g.picker.soft_gaps,
        "generate.picker.more_rounds": g.picker.more_rounds,
        "generate.picker.branches": g.picker.branches,
        "generate.picker.made_pages": g.picker.made_pages,
        "generate.picker.two_level": g.picker.two_level,
        "generate.picker.outside_members": g.picker.outside_members,
        "generate.picker.couse_round": g.picker.couse_round,
        "generate.context_entry_list": g.context_entry_list,
        "generate.base_entry_from_class": g.base_entry_from_class,
        "repair.max_attempts": settings.repair.max_attempts,
        "repair.warning_checks": list(settings.repair.warning_checks),
        "proposals.enabled": settings.proposals.enabled,
        "proposals.new_class_helpers": settings.proposals.new_class_helpers,
        "proposals.helper_prompt": settings.proposals.helper_prompt,
        "proposals.helper_candidates": settings.proposals.helper_candidates,
        "proposals.helper_checks": settings.proposals.helper_checks,
        "generate.skeleton": g.skeleton,
        "eval.oracle_template": settings.eval.oracle_template,
        "eval.oracle_area": settings.eval.oracle_area,
        "generate.area_scaffold": settings.generate.area_scaffold,
        "eval.oracle_steps": settings.eval.oracle_steps,
        "eval.oracle_pages": settings.eval.oracle_pages,
        "draft.analysis": settings.draft.analysis,
    }


# --- files next to the report ----------------------------------------------------------------


def write_sheets(report: GoldenReport, folder: Path) -> list[Path]:
    """``c6.csv`` (a person's yes/no per run) and ``open-coding.md`` (the first failure per
    run, in a person's words), unless they exist already (they hold a person's answers)."""
    folder.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    sheet = folder / "c6.csv"
    if not sheet.exists():
        with sheet.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["pair_id", "run", "output", "checks_cover_expected_outcome (yes/no)"])
            for run in report.runs:
                if run.result.status == "generated":
                    writer.writerow([run.pair_id, run.run, run.kept, ""])
        written.append(sheet)
    coding = folder / "open-coding.md"
    if not coding.exists():
        lines = [
            f"# Open coding: {report.label}",
            "",
            "One line per run: the first thing that's wrong, in your own words (not a category).",
            "Group the lines into fewer than 10 failure modes afterwards and count them.",
            "",
        ]
        for run in report.runs:
            s = run.scores
            hints = []
            if s.get("missing_helpers"):
                hints.append(f"helpers not called: {len(s['missing_helpers'])}")
            if s.get("inlined"):
                hints.append(f"inlined: {len(s['inlined'])}")
            if s.get("missing_blocks"):
                hints.append(f"blocks missing: {len(s['missing_blocks'])}")
            hint = f" ({'; '.join(hints)})" if hints else ""
            lines += [
                f"- **{run.pair_id} r{run.run}** [{run.result.status}]{hint} `{run.kept}`",
                "  - first failure: ",
            ]
        coding.write_text("\n".join(lines) + "\n", encoding="utf-8")
        written.append(coding)
    return written


def merge_c6(report: GoldenReport, sheet: Path) -> int:
    """Answers from ``c6.csv`` into the report; returns how many were read."""
    answers: dict[tuple[str, int], bool] = {}
    with sheet.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            raw = (row.get("checks_cover_expected_outcome (yes/no)") or "").strip().lower()
            if raw in ("yes", "y", "no", "n"):
                answers[(row["pair_id"], int(row["run"]))] = raw.startswith("y")
    for run in report.runs:
        run.c6 = answers.get((run.pair_id, run.run), run.c6)
    return len(answers)


def render_report(report: GoldenReport) -> str:
    summary = report.summary()
    names = {
        "c1": "C1 placement (file and class)",
        "c2": "C2 helpers called, none inlined",
        "c3": "C3 data blocks present",
        "c4": "C4 no made-up values",
        "c5": "C5 number of cases",
        "c6": "C6 checks cover the outcome (person)",
        "c7": "C7 validators (and collect) pass",
        "c8": "C8 context held the helpers and blocks",
    }
    lines = [
        f"# Golden set: {report.label}",
        "",
        f"- Set `{report.set_name}`, {len({r.pair_id for r in report.runs})} tickets x "
        f"{report.repeat} runs, {report.created_at:%Y-%m-%d %H:%M} UTC",
        f"- LLM calls: {report.llm_calls}"
        + (f", ${report.usage.cost_usd:.2f}" if report.usage and report.usage.cost_usd else ""),
        "",
        "| Criterion | pass@1 | pass^k |",
        "|---|---|---|",
    ]
    for key in ["c1", "c2", "c3", "c4", "c5", "c6", "c7", "c8"]:
        row = summary[key]
        lines.append(f"| {names[key]} | {_fmt(row['pass@1'])} | {_fmt(row['pass^k'])} |")
    made = [r.scores for r in report.runs if r.result.status == "generated"]
    means = {
        "calls recall (C2)": "c2_recall",
        "calls recall, one level down": "c2u_recall",
        "calls and writes recall": "c2w_recall",
        "checks recall": "checks_recall",
        "calls precision": "c2_precision",
        "data blocks recall (C3)": "c3_recall",
        "data blocks precision": "c3_precision",
        "class shell (scaffold)": "scaffold",
    }
    lines += [
        "",
        f"Means over the {len(made)} generated runs (runs whose reference, or output for a "
        "precision, has nothing of that kind are left out; Runs says how many count):",
        "",
        "| Score | Mean | Runs |",
        "|---|---|---|",
    ]
    for label, key in means.items():
        values = [
            float(s[key]) for s in made if key in s and (s.get("sizes") or {}).get(key, 1) > 0
        ]
        lines.append(
            f"| {label} | {sum(values) / len(values):.2f} | {len(values)} |"
            if values
            else f"| {label} | - | 0 |"
        )
    lines += time_table(report.runs)
    lines += [
        "",
        "Reading C8 with C2/C3: C8 fails -> retrieval missed it; C8 passes but C2/C3 fail -> "
        "the model had it and didn't use it.",
        "",
        "## Runs",
        "",
        "| Ticket | Run | Status | C1 | C2 (recall) | C3 (recall) | C4 | C5 | C6 | C7 "
        "| C8 (helpers/blocks) |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for run in report.runs:
        if run.result.status != "generated":
            lines.append(f"| {run.pair_id} | {run.run} | {run.result.status} |" + " - |" * 8)
            continue
        s = run.scores
        m = {key: "yes" if s.get(key) else "**no**" for key in CRITERIA}
        c6 = "-" if run.c6 is None else ("yes" if run.c6 else "**no**")
        lines.append(
            f"| {run.pair_id} | {run.run} | generated | {m['c1']}"
            f"{' (' + s['c1_why'] + ')' if s.get('c1_why') else ''} | "
            f"{m['c2']} ({s.get('c2_recall', 0):.2f}) | {m['c3']} ({s.get('c3_recall', 0):.2f}) "
            f"| {m['c4']} | {m['c5']} | {c6} | {m['c7']} | "
            f"{m['c8']} ({s.get('c8_helpers', 0):.2f}/{s.get('c8_blocks', 0):.2f}) |"
        )
    lines += ["", "## Config", "", "```json", _json(report.config), "```", ""]
    return "\n".join(lines)


def _fmt(value: float | None) -> str:
    return "-" if value is None else f"{value:.0%}"


def _json(value: Any) -> str:
    import json

    return json.dumps(value, indent=2)
