"""Generation eval: ticket -> draft -> retrieval -> generate + repair -> validate -> collect.

For pair sets whose ground truth is the ticket's linked tests (the stand-in). Measured per
ticket: whether drafting worked, the validator result on the first attempt and after repair,
invented names on the first attempt (``names`` / ``imports`` errors), repair rounds, whether the
module collects in the sandbox, LLM calls, and time.

Leave-one-out (default): the ticket's own linked tests are removed from the index before
retrieval and generation, so the generator can't copy the answer.

Drafts can be reused from a cache (``<cache_dir>/eval/drafts``, keyed by ticket content, draft
prompt version, and model) to save LLM calls on repeated runs; each result says whether its
draft came from the cache.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import shutil
import time
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from ticket2test.config import Settings
from ticket2test.draft import generate_drafts
from ticket2test.eval.judge import JudgeVerdict, judge_draft
from ticket2test.eval.pairs import EvalCache, EvalPair, PairSet
from ticket2test.eval.retrieval import manifest_test_to_chunk_id
from ticket2test.generate.generator import first_party
from ticket2test.generate.pipeline import generate_reusing
from ticket2test.generate.reuse import draft_words, words_of_test
from ticket2test.index.datafile import layout_of
from ticket2test.index.indexer import IndexData, update_index
from ticket2test.index.tokens import split_identifier
from ticket2test.llm.base import LLMClient, LLMError, LLMRequest, LLMResponse
from ticket2test.llm.factory import model_name
from ticket2test.llm.meter import Usage, usage_of
from ticket2test.models.chunk import Chunk
from ticket2test.models.draft import DraftArea, DraftResult, TestCaseDraft
from ticket2test.models.gaps import GapVerdict
from ticket2test.models.retrieval import RetrievalResult, TemplateRef
from ticket2test.models.ticket import Ticket
from ticket2test.normalize import normalize
from ticket2test.retrieve.pipeline import retrieve
from ticket2test.sandbox.runner import SandboxError, collect_generated
from ticket2test.scout.enrich import enrich
from ticket2test.style import FormatError, format_entries, format_python
from ticket2test.style.local import detect_json_style
from ticket2test.validate.claims import norm
from ticket2test.validate.suite import read_suite_data

_INVENTED = ("[names]", "[imports]")


class GenerationPairResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pair_id: str
    ticket: str
    status: str  # "generated", "covered", "out_of_scope", "insufficient_info", "failed"
    error: str = ""
    reuse_kind: str | None = None  # covered / variant / method / module (after fallbacks)
    decided: str | None = None  # the decision before fallbacks
    reuse_target: str | None = None
    reuse_notes: list[str] = Field(default_factory=list)  # fallbacks taken
    expected: str = "test"  # what a correct run produces (see EvalPair.expect)
    gaps_found: list[str] = Field(default_factory=list)  # reported gaps matching the expected
    expectation_met: bool | None = None  # gap, insufficient-info and out-of-scope pairs only
    guide: str = ""  # the area guide in the context ("" when none)
    scout_kept: int = 0  # P20: the scout's kept targets (0 when the scout is off)
    rules_kept: int = 0  # P20: the area rules kept for the ticket
    # The planning step, counts only: how it stopped, turns, rounds, rows by kind ("" = off).
    plan: str = ""
    plan_near_cap: bool = False
    plan_unmade: int = 0  # planned calls and checks the test doesn't make
    missing: list[str] = Field(default_factory=list)  # "<status> <owner>.<name>" per candidate
    proposals: list[str] = Field(default_factory=list)  # "<ok|rejected> <Owner>.<member>"
    fixed_in_code: str = ""  # fixes made in code instead of an LLM retry (from notes)
    draft_cached: bool = False
    test_kind: str | None = None
    file_name: str | None = None
    test_ids: list[str] = Field(default_factory=list)
    template: str | None = None
    leave_one_out_ok: bool | None = None  # the linked test stayed out of the context
    first_errors: list[str] = Field(default_factory=list)  # validator errors, first attempt
    invented_names: int = 0  # names / imports errors on the first attempt
    final_ok: bool = False
    final_errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    repairs: int = 0
    collect_ok: bool | None = None  # None: not run
    collect_note: str = ""
    llm_calls: int = 0
    usage: Usage | None = None  # metered clients only
    seconds: float = 0.0
    # Seconds per stage of the run (2026-11-23): draft, retrieval, suite model, picker,
    # generate (writing, validation, repair, proposals), collect; "model calls" is the time
    # spent waiting on the model across them; "copy index (eval only)" is the eval's own
    # setup, on a pair's first run (a real run has no leave-one-out copy to index).
    timings: dict[str, float] = Field(default_factory=dict)
    judge: JudgeVerdict | None = None


class GenerationReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    set_name: str
    created_at: datetime
    leave_one_out: bool
    collect: bool
    judge: bool
    models: dict[str, str] = Field(default_factory=dict)
    pairs: list[GenerationPairResult] = Field(default_factory=list)
    llm_calls: int = 0
    usage: Usage | None = None
    elapsed_seconds: float = 0.0

    def _rate(self, values: list[bool]) -> float | None:
        return round(sum(values) / len(values), 4) if values else None

    @property
    def generated(self) -> list[GenerationPairResult]:
        return [p for p in self.pairs if p.status == "generated"]

    def metrics(self) -> dict[str, Any]:
        gen = self.generated
        collected = [p.collect_ok for p in gen if p.collect_ok is not None]
        return {
            "pairs": len(self.pairs),
            "generated": len(gen),
            "covered": sum(p.status == "covered" for p in self.pairs),
            "out_of_scope": sum(p.status == "out_of_scope" for p in self.pairs),
            "reuse_kinds": {
                k: sum(p.reuse_kind == k for p in self.pairs)
                for k in ("covered", "variant", "method", "module")
            },
            "fallbacks": sum(bool(p.reuse_notes) for p in self.pairs),
            "fixed_in_code": sum(bool(p.fixed_in_code) for p in gen),
            "insufficient_info": sum(p.status == "insufficient_info" for p in self.pairs),
            "failed": sum(p.status == "failed" for p in self.pairs),
            "first_attempt_pass_rate": self._rate([not p.first_errors for p in gen]),
            "final_pass_rate": self._rate([p.final_ok for p in gen]),
            "invented_name_rate": self._rate([p.invented_names > 0 for p in gen]),
            "invented_names_total": sum(p.invented_names for p in gen),
            "collect_pass_rate": self._rate(collected),
            "collect_runs": len(collected),
            "mean_repairs": round(sum(p.repairs for p in gen) / len(gen), 2) if gen else None,
            "warnings_per_test": round(sum(len(p.warnings) for p in gen) / len(gen), 2)
            if gen
            else None,
            "leave_one_out_violations": sum(p.leave_one_out_ok is False for p in gen),
            "gap_pairs": sum(p.expected == "gap" for p in self.pairs),
            "gaps_found": sum(p.expected == "gap" and bool(p.expectation_met) for p in self.pairs),
            "proposals": sum(len(p.proposals) for p in self.pairs),
            "proposals_ok": sum(x.startswith("ok ") for p in self.pairs for x in p.proposals),
            "proposals_used": sum(
                x.endswith("(used by the test)") for p in self.pairs for x in p.proposals
            ),
            "vague_pairs": sum(p.expected == "insufficient_info" for p in self.pairs),
            "vague_recognized": sum(
                p.expected == "insufficient_info" and bool(p.expectation_met) for p in self.pairs
            ),
        }


def index_without(index: IndexData, chunk_ids: set[str]) -> IndexData:
    """A copy of the index without these chunks (for leave-one-out)."""
    return index.model_copy(
        update={
            "chunks": [c for c in index.chunks if c.id not in chunk_ids],
            "tokens": {k: v for k, v in index.token_map().items() if k not in chunk_ids},
        }
    )


def _copy_indexed(repo: Path, dest: Path, settings: Settings) -> None:
    """Copy the repo's Python and data files (the index's ignore rules apply, folders are
    walked without following links), as plain files."""
    from ticket2test.adapters.repo.local_path import LocalPathRepoSource

    source = LocalPathRepoSource(
        repo, ignore=settings.index.ignore, max_file_bytes=settings.index.max_file_bytes
    )
    for rel in source.list_files((".py", settings.index.data_file_suffix)):
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(repo / rel, target)


def leave_one_out_repo(
    repo: Path,
    index: IndexData,
    chunk_ids: set[str],
    settings: Settings,
    dest: Path,
    only_indexed: bool = False,
) -> Path:
    """A copy of the repo without these tests: their code and their data entries are cut, so
    the index, patches (which read files) and the sandbox collect all see the same suite.

    The copy goes to ``dest`` (inside the git-ignored cache); the target repo is only read.
    A class left without methods gets ``pass``.
    """
    if dest.exists():
        shutil.rmtree(dest)
    if only_indexed:  # what the index, generation and patches read: Python and data files
        _copy_indexed(repo, dest, settings)
    else:  # links stay links: a repo may hold links that loop back into itself
        ignore = shutil.ignore_patterns(".git", "__pycache__")
        shutil.copytree(repo, dest, symlinks=True, ignore=ignore)
    chunks = [c for c in index.chunks if c.id in chunk_ids and not c.inherited_from]
    by_file: dict[str, list[Chunk]] = {}
    for chunk in chunks:
        by_file.setdefault(chunk.file_path, []).append(chunk)
    id_field = settings.data.id_field
    for file_path, cut in by_file.items():
        path = dest / file_path
        lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
        for chunk in sorted(cut, key=lambda c: -c.start_line):
            start, end = chunk.start_line - 1, chunk.end_line
            while end < len(lines) and not lines[end].strip():  # the blank lines after it
                end += 1
            del lines[start:end]
        text = _fill_empty_classes("".join(lines), settings)
        if not settings.style.follow_local:  # else the file keeps its own style (a patch target)
            with contextlib.suppress(FormatError):  # the cut leaves blank lines: restyle it
                text = format_python(text, settings.style.python, first_party(index, settings))
        path.write_text(text, encoding="utf-8", newline="\n")
        removed = {i for c in cut for i in c.test_ids}
        for chunk in cut:  # a test with its own data file: the file goes with it
            own = layout_of(chunk.file_path, chunk.symbol_name, chunk.data_file, settings.index)
            if own == "function" and chunk.data_file:
                (dest / chunk.data_file).unlink(missing_ok=True)
        entries, layout, data_text = read_suite_data(dest, file_path, settings)
        if data_text is not None:
            kept = [e for e in entries if str(e.get(id_field)) not in removed]
            data_path = dest / PurePosixPath(file_path).with_suffix(settings.index.data_file_suffix)
            json_style = settings.style.json_files
            if settings.style.follow_local:  # the data file keeps its own style too
                json_style = detect_json_style(data_text, json_style)
            data_path.write_text(
                format_entries(kept, settings.data, json_style, layout),
                encoding="utf-8",
                newline="\n",
            )
    return dest


def _fill_empty_classes(text: str, settings: Settings) -> str:
    """``pass`` in a class whose last method was cut (so the module still parses)."""
    import ast

    try:
        ast.parse(text)
        return text
    except SyntaxError:
        pass
    lines = text.splitlines(keepends=True)
    out: list[str] = []
    indent = " " * settings.style.python.indent_width
    for n, line in enumerate(lines):
        out.append(line)
        nxt = next((ln for ln in lines[n + 1 :] if ln.strip()), "")
        if (
            line.lstrip().startswith("class ")
            and line.rstrip().endswith(":")
            and (not nxt or not nxt.startswith((" ", "\t")))
        ):
            out.append(f"{indent}pass\n")
    return "".join(out)


def evaluate_generation(
    pair_set: PairSet,
    project_root: Path,
    settings: Settings,
    client: LLMClient,
    cache: EvalCache | None = None,
    leave_one_out: bool = True,
    collect: bool = True,
    judge: bool = False,
    reuse_drafts: bool = True,
    keep_dir: Path | None = None,
) -> GenerationReport:
    """Run the generation pipeline for each pair. ``keep_dir``: write each generated pair."""
    if pair_set.ground_truth != "tests":
        raise ValueError(f"{pair_set.name}: generation needs a pair set with linked tests")
    repo = project_root / pair_set.repo_path
    index, _, _ = update_index(repo, settings)
    cache = cache or EvalCache(settings)
    conventions = (
        (project_root / pair_set.conventions_doc).read_text(encoding="utf-8")
        if pair_set.conventions_doc
        else None
    )
    report = GenerationReport(
        set_name=pair_set.name,
        created_at=datetime.now(UTC),
        leave_one_out=leave_one_out,
        collect=collect,
        judge=judge,
        models={
            step: model_name(settings, step) for step in ("draft", "query_rewrite", "generate")
        },
    )
    started = time.monotonic()
    before = usage_of(client)
    for pair in pair_set.pairs:
        pair_before = usage_of(client)
        report.pairs.append(
            _one(
                pair, pair_set, project_root, repo, index, settings, client, cache,
                conventions, leave_one_out, collect, judge, reuse_drafts, keep_dir,
            )
        )  # fmt: skip
        pair_after = usage_of(client)
        if pair_before is not None and pair_after is not None:
            report.pairs[-1].usage = pair_after.minus(pair_before)
    report.llm_calls = sum(p.llm_calls for p in report.pairs)
    after = usage_of(client)
    if before is not None and after is not None:
        report.usage = after.minus(before)
    report.elapsed_seconds = round(time.monotonic() - started, 1)
    return report


def pin_template(
    retrieval: RetrievalResult,
    index: IndexData,
    pin_class: tuple[str, str],
    draft: TestCaseDraft,
    settings: Settings,
) -> RetrievalResult | None:
    """The retrieval with the nearest test of the class ``(file path, class name)`` first among
    its templates; None when the index has no test of that class. Nearest: a test with data
    before one without, then the most words shared with the draft, then the search score."""
    file_path, class_name = pin_class
    tests = [
        c
        for c in index.chunks
        if c.kind == "test" and c.file_path == file_path and c.class_name == class_name
    ]
    if not tests:
        return None
    words = draft_words(draft)
    scores = {h.chunk_id: h.score for h in retrieval.hits}

    def key(chunk: Chunk) -> tuple[bool, int, float, str]:
        keyed = any(i in chunk.data_entries for i in chunk.test_ids)
        shared = len(words & words_of_test(chunk, settings))
        return not keyed, -shared, -scores.get(chunk.id, 0.0), chunk.id

    nearest = min(tests, key=key)
    entry_key = next((i for i in nearest.test_ids if i in nearest.data_entries), None)
    first = TemplateRef(
        chunk_id=nearest.id,
        entry_key=entry_key,
        why="the reference class's nearest test (eval.oracle_template)",
    )
    rest = [t for t in retrieval.templates if t.chunk_id != nearest.id]
    return retrieval.model_copy(update={"templates": [first, *rest]})


def steps_context(calls: list[str]) -> str:
    """The reference's calls as text for the generator's context (``eval.oracle_steps``): the
    members only, as the reference writes them, in no order and with no arguments. A call on
    ``self`` reads ``self.<chain>``; one through a module-level name (the scorer's ``::``
    prefix) reads as that name (``open_rule``, ``RulesPage().open``)."""
    from ticket2test.eval.reference import MODULE

    def shown(call: str) -> str:
        return call.removeprefix(MODULE) if call.startswith(MODULE) else f"self.{call}"

    lines = "\n".join(f"- `{shown(call)}`" for call in calls)
    return (
        "Calls the new test makes (given for this ticket; a correct test for the draft makes "
        "every one of them, also when the template doesn't; choose the order and the "
        "arguments from the draft and the data):\n" + lines
    )


def area_has_tests(draft: TestCaseDraft, index: IndexData) -> bool:
    """True when the draft's confirmed area folder holds a test (``picker.new_area_only``);
    with no confirmed area, unknown: True, so the picker stays out."""
    area = draft.area
    if area is None or not area.confirmed or not area.folder:
        return True
    folder = PurePosixPath(area.folder.rstrip("/"))
    return any(  # the folder itself; a subfolder is another area
        c.kind == "test" and PurePosixPath(c.file_path).parent == folder for c in index.chunks
    )


def _run_picker(
    draft: TestCaseDraft,
    retrieval: RetrievalResult,
    index: IndexData,
    settings: Settings,
    client: LLMClient,
    keep_dir: Path | None,
    pair_id: str,
    timings: dict[str, float] | None = None,
    given: list[str] | None = None,
) -> tuple[str, int]:
    """The picker's text for the writer and its model calls; its record kept with the run.
    ``timings`` gets the seconds to load or build the suite model and to pick; ``given``: the
    pages offered first (``eval.oracle_pages``)."""
    from ticket2test.generate.picker import pick_members, picker_starts
    from ticket2test.generate.planner import draft_lines
    from ticket2test.suitemodel.cache import model_for

    started = time.monotonic()
    model = model_for(index, settings)
    loaded = time.monotonic()
    template = retrieval.templates[0].chunk_id if retrieval.templates else None
    picked = pick_members(
        draft, model, settings, client, picker_starts(draft, model, template), given
    )
    if timings is not None:
        timings["suite model"] = round(loaded - started, 1)
        timings["picker"] = round(time.monotonic() - loaded, 1)
    if keep_dir is not None:
        (keep_dir / pair_id).mkdir(parents=True, exist_ok=True)
        (keep_dir / pair_id / "picker.json").write_text(
            json.dumps(picked.record(), indent=2), encoding="utf-8"
        )
    return picked.render(dict(draft_lines(draft))), picked.llm_calls


def _one(
    pair: EvalPair,
    pair_set: PairSet,
    project_root: Path,
    repo: Path,
    index: IndexData,
    settings: Settings,
    client: LLMClient,
    cache: EvalCache,
    conventions: str | None,
    leave_one_out: bool,
    collect: bool,
    judge: bool,
    reuse_drafts: bool,
    keep_dir: Path | None,
    capture: dict[str, Any] | None = None,
    prepared: tuple[Path, IndexData, set[str]] | None = None,
    pin_class: tuple[str, str] | None = None,
    oracle_steps: list[str] | None = None,
    oracle_area: tuple[str, str] | None = None,
    oracle_pages: list[str] | None = None,
) -> GenerationPairResult:
    """``capture``: receives the generated test (``"generated"``) and the index it was
    generated against (``"index"``), for scorers. ``prepared``: the leave-one-out copy, its
    index and the hidden chunk ids, built once by the caller (``loo_copy``) for several runs."""
    started = time.monotonic()
    result = GenerationPairResult(
        pair_id=pair.id, ticket=pair.ticket, status="failed", expected=pair.expect
    )
    timed = TimedClient(client)
    client = timed
    stage = _Stages(result)
    if prepared is not None:
        used_repo, used_index, linked = prepared
        leave_one_out = True
    else:
        linked = {manifest_test_to_chunk_id(t) for t in pair.tests}
        linked |= hidden_tests(pair.hide, index)
        used_repo, used_index = repo, index
    # A ticket whose right outcome is "out of scope" has no answer to copy, and hiding the
    # linked test can remove its (small) legacy area altogether: keep the suite whole.
    leave_one_out = leave_one_out and pair.expect != "out_of_scope"
    if leave_one_out and prepared is None:  # a copy without the linked tests: files, index agree
        used_repo = loo_copy(pair, repo, index, linked, settings, whole=collect)
        used_index, _, _ = update_index(used_repo, loo_settings(settings))
        stage.done("copy index (eval only)")
    try:
        ticket = normalize(cache.raw_ticket(pair_set, pair, project_root), settings)
        if pair.draft_file:  # reviewed by a person: the same draft every run
            path = project_root / pair.draft_file
            drafts, cached, calls = (
                DraftResult.model_validate_json(path.read_text(encoding="utf-8")),
                True,
                0,
            )
        else:
            codebase = analysis_codebase(used_index, settings) if settings.draft.analysis else None
            drafts, cached, calls = _drafts(ticket, client, settings, cache, reuse_drafts, codebase)
            if settings.scout.enabled and drafts.status == "ok":  # P20: the ticket enriched
                stage.done("draft")  # the analysis draft; the second draft counts as enrich
                found = enrich(
                    ticket, drafts.analysis, used_index, repo, settings, client,
                    settings.paths.cache_dir / "eval", linked,
                )  # fmt: skip
                calls += found.llm_calls
                result.scout_kept = len(found.scouted.kept)
                result.rules_kept = len(found.rules.rules) if found.rules else 0
                text = found.text
                if text:
                    analysis = drafts.analysis
                    drafts, again, more = _drafts(
                        ticket, client, settings, cache, reuse_drafts, None, text
                    )
                    drafts = drafts.model_copy(update={"analysis": analysis})
                    cached, calls = cached and again, calls + more
                    given = f"What the suite holds for this ticket (context):\n{text}"
                    conventions = f"{conventions}\n\n{given}" if conventions else given
                stage.done("enrich")
        result.draft_cached, result.llm_calls = cached, calls
        if judge:
            verdict, judge_calls = judge_draft(ticket, drafts, client, settings)
            result.judge, result.llm_calls = verdict, result.llm_calls + judge_calls
        stage.done("draft")
        if drafts.status != "ok":
            result.status = "insufficient_info"
            return _finish(result, started, timed)
        primary = next(d for d in drafts.drafts if d.kind == "primary")
        if oracle_area is not None:  # eval.oracle_area: the reviewed draft confirms the area
            primary = primary.model_copy(
                update={
                    "area": DraftArea(
                        folder=oracle_area[0],
                        base_class=oracle_area[1],
                        confirmed=True,
                        why="eval.oracle_area",
                    )
                }
            )
        result.test_kind = primary.test_kind
        retrieval = retrieve(ticket, used_index, settings, client, primary)
        result.llm_calls += retrieval.llm_calls
        stage.done("retrieval")
        if pin_class is not None:  # eval.oracle_template: the reference class's nearest test
            pinned = pin_template(retrieval, used_index, pin_class, primary, settings)
            if capture is not None:
                capture["pinned"] = "yes" if pinned is not None else "no test left in the class"
            retrieval = pinned or retrieval
        if keep_dir is not None:  # kept whatever comes next: placement can be replayed from it
            (keep_dir / pair.id).mkdir(parents=True, exist_ok=True)
            (keep_dir / pair.id / "retrieval.json").write_text(
                retrieval.model_dump_json(indent=2), encoding="utf-8"
            )
        if oracle_steps:  # eval.oracle_steps: with the conventions, a piece that is always kept
            given = steps_context(oracle_steps)
            conventions = f"{conventions}\n\n{given}" if conventions else given
        elif settings.generate.picker.enabled and (
            not settings.generate.picker.new_area_only or not area_has_tests(primary, used_index)
        ):  # the per-step picker, from the copy's model
            picked_text, picker_calls = _run_picker(
                primary, retrieval, used_index, settings, client, keep_dir, pair.id,
                result.timings, oracle_pages,
            )  # fmt: skip
            stage.last = time.monotonic()
            result.llm_calls += picker_calls
            if picked_text:
                conventions = f"{conventions}\n\n{picked_text}" if conventions else picked_text
        outcome = generate_reusing(
            primary,
            retrieval,
            used_index,
            settings,
            client,
            provider=settings.llm.provider,
            model=model_name(settings, "generate"),
            repo_root=used_repo,
            conventions=conventions,
        )
        stage.done("generate")
    except LLMError as exc:
        result.error = str(exc)[:500]
        return _finish(result, started, timed)
    except Exception as exc:  # one ticket's bug must not lose the whole run
        result.error = f"unexpected {type(exc).__name__}: {exc}"[:500]
        return _finish(result, started, timed)

    result.reuse_kind, result.decided = outcome.kind, outcome.decision.kind
    result.reuse_target, result.reuse_notes = outcome.decision.target, list(outcome.notes)
    result.guide = outcome.guide
    if outcome.plan is not None:
        result.plan, result.plan_near_cap = outcome.plan.summary(), outcome.plan.near_cap
        result.plan_unmade = len(outcome.plan_unmade)
    result.gaps_found = _matching_gaps(pair, outcome.missing, used_index)
    result.missing = [
        f"{v.status} {v.piece.owner + '.' if v.piece.owner else ''}{v.piece.name}"
        for v in outcome.missing
    ]
    used = {id(x) for x in outcome.uses_proposals}
    result.proposals = [
        f"{'ok' if x.ok else 'rejected'} {x.owner_class.rsplit('.', 1)[-1]}.{x.member}"
        + (" (used by the test)" if id(x) in used else "")
        for x in outcome.proposals
    ]
    if outcome.kind == "out_of_scope":  # a legacy area: nothing generated
        result.status = "out_of_scope"
        return _finish(result, started, timed)
    if outcome.generated is None or outcome.report is None:  # covered: nothing generated
        result.status = "covered"
        result.test_ids = [outcome.decision.test_id or ""]
        return _finish(result, started, timed)
    generated, final = outcome.generated, outcome.report
    result.status = "generated"
    result.llm_calls += generated.attempts  # generation + repairs, or the variant plan
    fixed = generated.notes.partition("Fixed in code:")[2].strip()
    result.fixed_in_code = fixed
    result.file_name = generated.file_name
    result.test_ids = generated.new_test_ids or generated.test_ids
    ref = generated.template_entry_ref
    result.template = ref.entry_key if ref else None
    if leave_one_out:  # off: the linked test is meant to be used (e.g. to add a case to it)
        result.leave_one_out_ok = not (
            linked & set(generated.retrieved_chunk_ids) or (ref and ref.chunk_id in linked)
        )
    result.first_errors = final.history[0] if final.history else [f.render() for f in final.errors]
    result.invented_names = sum(e.startswith(_INVENTED) for e in result.first_errors)
    result.final_ok = final.ok
    result.final_errors = [f.render() for f in final.errors]
    result.warnings = [f.render() for f in final.warnings]
    result.repairs = final.repairs
    if collect:
        try:
            collected = collect_generated(generated, used_repo, settings)
        except SandboxError as exc:
            result.collect_note = f"not run: {exc}"
        else:
            result.collect_ok = collected.ok
            if not collected.ok:
                result.collect_note = (
                    "timed out" if collected.timed_out else collected.output_tail[-400:]
                )
            generated = generated.model_copy(
                update={"collect_report": collected.model_dump(mode="json")}
            )
        stage.done("collect")
    if capture is not None:
        capture["generated"], capture["index"] = generated, used_index
    if keep_dir is not None:
        _keep(keep_dir / pair.id, generated, settings)
        if outcome.plan is not None:  # the plan the writer was given, for review
            (keep_dir / pair.id / "plan.json").write_text(
                outcome.plan.model_dump_json(indent=2), encoding="utf-8"
            )
        if outcome.proposals:  # agent 2's patches, for review
            (keep_dir / pair.id / "proposals.json").write_text(
                json.dumps([p.model_dump(mode="json") for p in outcome.proposals], indent=2),
                encoding="utf-8",
            )
    return _finish(result, started, timed)


def loo_copy(
    pair: EvalPair,
    repo: Path,
    index: IndexData,
    linked: set[str],
    settings: Settings,
    whole: bool = False,
) -> Path:
    """The pair's leave-one-out copy of the repo (in the cache): the linked tests cut, the
    pair's hidden files removed. Only the files the tool reads are copied, unless ``whole``
    (a sandbox collect needs the rest of the repo too)."""
    dest = settings.paths.cache_dir / "eval" / "loo" / pair.id
    copy = leave_one_out_repo(repo, index, linked, settings, dest, only_indexed=not whole)
    hide_files(copy, [h for h in pair.hide if _is_file(h)], index, settings)
    return copy


def loo_settings(settings: Settings) -> Settings:
    """The settings the leave-one-out copies are indexed with (their own index cache)."""
    return settings.model_copy(
        update={
            "paths": settings.paths.model_copy(
                update={"cache_dir": settings.paths.cache_dir / "eval" / "loo-index"}
            )
        }
    )


def _is_file(hidden: str) -> bool:
    return hidden.strip().endswith(".py") and "::" not in hidden


def hidden_tests(hide: list[str], index: IndexData) -> set[str]:
    """Chunk ids of the tests named in ``hide`` (pytest ids or method names; files aside).
    Raises ``ValueError`` for a name that matches no test."""
    tests = [c for c in index.chunks if c.kind == "test" and not c.inherited_from]
    found: set[str] = set()
    for wanted in hide:
        if _is_file(wanted):
            if wanted.strip().lstrip("./") not in index.files:
                raise ValueError(f"no indexed file {wanted!r} to hide")
            continue
        exact = manifest_test_to_chunk_id(wanted) if "::" in wanted else None
        ids = {c.id for c in tests if c.id == exact or (exact is None and c.symbol_name == wanted)}
        if not ids:
            raise ValueError(f"no test matches {wanted!r} to hide")
        found |= ids
    return found


def hide_files(copy: Path, files: list[str], index: IndexData, settings: Settings) -> None:
    """Remove whole test files and their data files from a repo copy."""
    for raw in files:
        path = raw.strip().lstrip("./")
        data = {
            c.data_file
            for c in index.chunks
            if c.kind == "test" and c.file_path == path and c.data_file
        }
        data.add(str(PurePosixPath(path).with_suffix(settings.index.data_file_suffix)))
        for name in [path, *data]:
            (copy / name).unlink(missing_ok=True)


def analysis_codebase(index: IndexData, settings: Settings) -> str:
    """The codebase summary for the ticket analysis, from the suite model of ``index`` (in the
    eval, the run's own copy: a cold copy has no tests of the hidden area to show)."""
    from ticket2test.suitemodel.cache import model_for
    from ticket2test.suitemodel.summary import codebase_summary

    model = model_for(index, settings)
    return codebase_summary(model, index, settings, max_chars=settings.draft.codebase_max_chars)


def _drafts(
    ticket: Ticket,
    client: LLMClient,
    settings: Settings,
    cache: EvalCache,
    reuse: bool,
    codebase: str | None = None,
    enrichment: str | None = None,
) -> tuple[DraftResult, bool, int]:
    """``codebase``: the summary the analysis reads the ticket against (``draft.analysis``);
    part of the cache key, so a cold copy's drafts never mix with a warm one's. ``enrichment``:
    the P20 tracks' findings; the draft is then written again with them (its own cache key)."""
    model = model_name(settings, "draft")
    version = settings.draft.prompt_version
    if enrichment:
        digest = hashlib.sha256(enrichment.encode()).hexdigest()[:12]
        version = f"{settings.draft.enriched_prompt}+{digest}"
    elif settings.draft.analysis:
        digest = hashlib.sha256((codebase or "").encode()).hexdigest()[:12]
        version = f"{settings.draft.analysis_prompt}+{digest}"
    key = hashlib.sha256(f"{ticket.model_dump_json()}|{version}|{model}".encode()).hexdigest()[:24]
    path = cache.root / "drafts" / f"{key}.json"
    if reuse and path.is_file():
        return DraftResult.model_validate_json(path.read_text(encoding="utf-8")), True, 0
    no_skeleton = settings.model_copy(  # the eval measures drafts and generation only
        update={"draft": settings.draft.model_copy(update={"skeleton": "never"})}
    )
    drafts = generate_drafts(
        ticket, client, no_skeleton, provider=settings.llm.provider, model=model,
        codebase=codebase, enrichment=enrichment,
    )  # fmt: skip
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(drafts.model_dump_json(indent=2), encoding="utf-8")
    return drafts, False, drafts.attempts


def _keep(folder: Path, generated: Any, settings: Settings) -> None:
    (folder / Path(generated.file_name).parent).mkdir(parents=True, exist_ok=True)
    (folder / generated.file_name).write_text(generated.code, encoding="utf-8", newline="\n")
    if generated.data_file_name:  # none for a test whose class keeps no data
        data = format_entries(
            generated.data_entries, settings.data, settings.style.json_files, generated.data_format
        )
        (folder / generated.data_file_name).write_text(data, encoding="utf-8", newline="\n")
    (folder / "generated.json").write_text(generated.model_dump_json(indent=2), encoding="utf-8")


class TimedClient(LLMClient):
    """Passes calls on and counts the seconds spent waiting on them."""

    def __init__(self, inner: LLMClient) -> None:
        self.inner = inner
        self.seconds = 0.0

    def complete(self, request: LLMRequest) -> LLMResponse:
        started = time.monotonic()
        try:
            return self.inner.complete(request)
        finally:
            self.seconds += time.monotonic() - started


class _Stages:
    """Times the stages of one run into ``result.timings``."""

    def __init__(self, result: GenerationPairResult) -> None:
        self.result = result
        self.last = time.monotonic()

    def done(self, stage: str) -> None:
        now = time.monotonic()
        self.result.timings[stage] = round(self.result.timings.get(stage, 0.0) + now - self.last, 1)
        self.last = now


def _finish(
    result: GenerationPairResult, started: float, timed: TimedClient | None = None
) -> GenerationPairResult:
    result.seconds = round(time.monotonic() - started, 1)
    if timed is not None:
        result.timings["model calls"] = round(timed.seconds, 1)
    if result.expected == "insufficient_info":
        result.expectation_met = result.status == "insufficient_info"
    elif result.expected == "gap":
        result.expectation_met = bool(result.gaps_found)
    elif result.expected == "out_of_scope":
        result.expectation_met = result.status == "out_of_scope"
    return result


def _matching_gaps(pair: EvalPair, missing: list[GapVerdict], index: IndexData) -> list[str]:
    """Reported gaps (missing or close match) on the expected owner whose name has the expected
    words. The owner matches when it is the expected class or related to it by inheritance."""
    catalog = index.catalog
    found: list[str] = []
    for expected in pair.gaps:
        resolution = (
            catalog.resolve_chain_from_roots(expected.owner)
            if expected.owner.split(".")[0] in catalog.chain_roots
            else None
        )
        if resolution is not None:
            want = resolution.types[-1] if resolution.ok and resolution.types else None
        else:
            entry = catalog.class_named(expected.owner)
            want = entry.qualname if entry else None
        related = {want} | {e.qualname for e in catalog.mro(want)} if want else set()
        words = {norm(w) for w in expected.words}
        for verdict in missing:
            if verdict.status not in ("missing", "close_match"):
                continue
            owner = verdict.owner_class
            owner_line = {owner} | {e.qualname for e in catalog.mro(owner)} if owner else set()
            name_words = {norm(w) for w in split_identifier(verdict.piece.name)}
            if related & owner_line and words <= name_words:
                found.append(f"{verdict.status} {verdict.piece.owner}.{verdict.piece.name}")
    return found
