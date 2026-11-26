"""The golden set's yardstick (design step 1): the reference scorer, pass@1 / pass^k, the
sheets, and the context report the C8 criterion reads."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from ticket2test.config import Settings
from ticket2test.eval.generation import GenerationPairResult
from ticket2test.eval.golden import GoldenReport, GoldenRun, merge_c6, render_report, write_sheets
from ticket2test.eval.reference import block_paths, reference_facts, score
from ticket2test.index.indexer import IndexData
from ticket2test.models.generated import GeneratedTest, TemplateEntryRef
from ticket2test.models.retrieval import RetrievalResult

from .test_generate import STANDIN, TEMPLATE_CHUNK, TEMPLATE_ID
from .test_generate import index as index
from .test_generate import retrieval as retrieval

REFERENCE = "tests/rules/test_rules.py::TestRules::test_rules_delete_single"


def _as_generated(index: IndexData, code: str, names: list[str]) -> GeneratedTest:
    """The reference file itself as a "generated" patch adding the reference test."""
    chunk = next(c for c in index.chunks if c.id == TEMPLATE_CHUNK)
    entry = chunk.data_entries[TEMPLATE_ID]
    return GeneratedTest(
        code=code,
        file_name=chunk.file_path,
        data_file_name=chunk.data_file or "x.json",
        data_entries=[entry],
        data_format="array",
        test_ids=[TEMPLATE_ID],
        new_test_ids=[TEMPLATE_ID],
        template_entry_ref=TemplateEntryRef(chunk_id=TEMPLATE_CHUNK, entry_key=TEMPLATE_ID),
        ticket_id="X",
        draft_ref="X/d1",
        retrieved_chunk_ids=[],
        prompt_version="t",
        provider="fake",
        model="fake",
        attempts=1,
        context_tokens=0,
        context_names=names,
    )


def test_the_reference_scored_against_itself_passes_and_a_dropped_call_fails(
    index: IndexData,
) -> None:
    settings = Settings()
    chunk = next(c for c in index.chunks if c.id == TEMPLATE_CHUNK)
    source = index.files[chunk.file_path].info
    assert source is not None
    code = (STANDIN / chunk.file_path).read_text(encoding="utf-8")
    names = sorted({*code.replace("(", " ").replace(".", " ").split(), "policy", "targets"})
    names += [  # the context's identifiers include the entry's keys
        part
        for e in chunk.data_entries.values()
        for path in block_paths(e, "test_id")
        for part in path.replace("[]", ".").split(".")
    ]
    facts = reference_facts([REFERENCE], index, settings)
    same = score(_as_generated(index, code, names), facts, settings, [], True, None)
    assert (same.c1, same.c2, same.c3, same.c5, same.c7) == (True, True, True, True, True), same
    assert same.c2_recall == 1.0 and same.c3_recall == 1.0 and same.c8

    body = chunk.code
    first_call = next(line for line in body.splitlines() if "self." in line and "(" in line)
    dropped = code.replace(body, body.replace(first_call + "\n", "", 1), 1)  # in this test only
    assert dropped != code
    worse = score(_as_generated(index, dropped, names), facts, settings, [], True, None)
    assert not worse.c2 and worse.c2_recall < 1.0 and worse.missing_helpers
    made_up = ["[unsupported_values] payload: not from the ticket"]
    flagged = score(_as_generated(index, code, names), facts, settings, made_up, False, None)
    assert not flagged.c4 and not flagged.c7
    blind = score(_as_generated(index, code, []), facts, settings, [], True, None)
    assert not blind.c8 and blind.c8_helpers == 0.0


def test_block_paths_go_two_levels_deep() -> None:
    entry = {
        "test_id": "t",
        "policy": {"rules": [1], "agents": []},
        "targets": [{"url": "u", "expected": {"a": 1}}],
        "user": "x",
    }
    assert block_paths(entry, "test_id") == {
        "policy",
        "policy.rules",
        "policy.agents",
        "targets",
        "targets[].url",
        "targets[].expected",
        "user",
    }


def _run(pair: str, run: int, c1: bool, status: str = "generated") -> GoldenRun:
    result = GenerationPairResult(pair_id=pair, ticket=pair, status=status)
    return GoldenRun(pair_id=pair, run=run, result=result, scores={"c1": c1}, kept=f"/k/{pair}")


def test_pass_at_1_and_pass_hat_k(tmp_path: Path) -> None:
    report = GoldenReport(
        label="baseline-0",
        set_name="golden",
        created_at=datetime.now(UTC),
        repeat=3,
        runs=[
            _run("a", 1, True),
            _run("a", 2, True),
            _run("a", 3, True),
            _run("b", 1, True),
            _run("b", 2, False),
            _run("b", 3, True, status="failed"),
        ],
    )
    summary = report.summary()
    assert summary["c1"] == {"pass@1": round(4 / 6, 3), "pass^k": 0.5}
    assert summary["c6"] == {"pass@1": None, "pass^k": None}
    written = write_sheets(report, tmp_path)
    assert {p.name for p in written} == {"c6.csv", "open-coding.md"}
    sheet = tmp_path / "c6.csv"
    rows = sheet.read_text(encoding="utf-8").splitlines()
    assert len(rows) == 1 + 5  # header + the generated runs
    sheet.write_text(
        "\n".join([rows[0], *(r + ("yes" if i % 2 else "no") for i, r in enumerate(rows[1:]))])
        + "\n",
        encoding="utf-8",
    )
    assert merge_c6(report, sheet) == 5
    assert report.summary()["c6"]["pass@1"] is not None
    assert "| C6 checks cover the outcome (person) |" in render_report(report)
    assert write_sheets(report, tmp_path) == []  # never overwrites a person's answers


def test_a_generation_records_what_its_context_held(
    index: IndexData, retrieval: RetrievalResult, tmp_path: Path
) -> None:
    """C8 reads it: every piece offered with its tokens and whether it was kept, and the
    identifiers of the kept pieces."""
    from ticket2test.llm import FakeLLMClient

    from .test_generate import _generate, _reply

    generated = _generate(index, retrieval, tmp_path, FakeLLMClient([_reply()]))
    titles = [p.title for p in generated.context_report]
    assert any(t.startswith("Template test:") for t in titles)
    assert all(p.tokens > 0 for p in generated.context_report)
    assert any(p.kept and p.required for p in generated.context_report)
    assert "verify_targets" in generated.context_names


def test_a_golden_run_repeats_each_ticket_and_scores_every_run(tmp_path: Path) -> None:
    """The stand-in ticket twice, its reference hidden: two scored runs, the draft made once
    (cached for the second run), each run's output kept in its own folder."""
    from ticket2test.eval.golden import run_golden
    from ticket2test.llm.fake import FakeLLMClient

    from .test_eval_harness import (
        _DRAFT,
        _STND104,
        ROOT,
        _draft_reply,
        _generation_reply,
        _rewrite,
        _settings,
    )

    replies = [
        _draft_reply(_DRAFT),
        _rewrite(["delete", "rule"], []),
        _generation_reply(),
        _rewrite(["delete", "rule"], []),
        _generation_reply(),
    ]
    # another test as the reference: hiding it leaves the canned reply's template in place
    pair = _STND104.pairs[0].model_copy(
        update={"tests": ["tests/rules/test_rules.py::TestRules::test_rules_add_with_condition"]}
    )
    golden_set = _STND104.model_copy(update={"pairs": [pair]})
    lines: list[str] = []
    report = run_golden(
        golden_set,
        ROOT,
        _settings(tmp_path),
        FakeLLMClient(replies),
        2,
        "smoke",
        tmp_path / "runs",
        progress=lines.append,
    )
    assert any(line.startswith("run 2/2 standin-104 r2: generated") for line in lines), lines
    assert [(r.pair_id, r.run) for r in report.runs] == [("standin-104", 1), ("standin-104", 2)]
    assert all(r.result.status == "generated" for r in report.runs), report.runs[0].result.error
    assert all(Path(r.kept, "generated.json").is_file() for r in report.runs)
    first = report.runs[0].scores
    assert {"c1", "c2", "c3", "c8", "c2_recall"} <= set(first) and first["note"] == ""
    assert report.summary()["c7"]["pass^k"] is not None
    assert report.config["generate.context_helpers"] is True


def test_the_oracle_template_pins_the_reference_class_nearest_test(
    tmp_path: Path, index: IndexData, retrieval: RetrievalResult
) -> None:
    """``eval.oracle_template`` (a diagnostic): the reference class's nearest remaining test goes
    first among the templates, whatever search ranked; a class with no test left pins nothing."""
    from ticket2test.eval.generation import pin_template
    from ticket2test.eval.golden import config_snapshot, run_golden
    from ticket2test.llm.fake import FakeLLMClient
    from ticket2test.models.retrieval import TemplateRef

    from .test_eval_harness import _DRAFT, ROOT, _draft_reply, _settings
    from .test_generate import _draft

    settings = _settings(tmp_path)
    assert config_snapshot(settings)["eval.oracle_template"] is False
    golden_set, _, one_run = _golden_smoke(tmp_path)
    settings.eval.oracle_template = True
    lines: list[str] = []
    report = run_golden(
        golden_set, ROOT, settings, FakeLLMClient([_draft_reply(_DRAFT), *one_run]), 1, "pin",
        tmp_path / "runs", progress=lines.append,
    )  # fmt: skip
    assert any(line.endswith("template pinned: yes") for line in lines), lines
    assert report.config["eval.oracle_template"] is True

    draft = _draft()
    other = next(c for c in index.chunks if c.kind == "test" and c.class_name != "TestRules")
    search = TemplateRef(chunk_id=other.id, entry_key=None, why="search")
    found = retrieval.model_copy(update={"templates": [search]})
    pinned = pin_template(found, index, ("tests/rules/test_rules.py", "TestRules"), draft, settings)
    assert pinned is not None and pinned.templates[1].chunk_id == other.id
    first = next(c for c in index.chunks if c.id == pinned.templates[0].chunk_id)
    assert first.class_name == "TestRules" and pinned.templates[0].entry_key in first.data_entries
    assert (
        pin_template(found, index, ("tests/rules/test_rules.py", "Gone"), draft, settings) is None
    )


def test_the_oracle_steps_give_the_generator_the_reference_calls(tmp_path: Path) -> None:
    """``eval.oracle_steps`` (a diagnostic): the calls the reference test makes are in the
    generator's prompt, and nowhere when the switch is off."""
    from ticket2test.eval.generation import steps_context
    from ticket2test.eval.golden import config_snapshot, run_golden
    from ticket2test.llm.fake import FakeLLMClient

    from .test_eval_harness import _DRAFT, ROOT, _draft_reply, _settings

    marker = steps_context([])[:40]
    assert config_snapshot(_settings(tmp_path))["eval.oracle_steps"] is False
    for on in (False, True):
        folder = tmp_path / f"on-{on}"
        folder.mkdir()
        golden_set, settings, one_run = _golden_smoke(folder)
        settings.eval.oracle_steps = on
        client = FakeLLMClient([_draft_reply(_DRAFT), *one_run])
        lines: list[str] = []
        report = run_golden(
            golden_set, ROOT, settings, client, 1, "steps", folder / "runs", progress=lines.append
        )
        prompts = [m.content for r in client.requests for m in r.messages]
        assert any(marker in p for p in prompts) is on
        assert any("calls given:" in line for line in lines) is on
        assert report.config["eval.oracle_steps"] is on
        if on:
            assert any("- `self." in p for p in prompts if marker in p)


def test_a_page_action_reached_another_way_counts_as_called(index: IndexData) -> None:
    """Found in the first real baseline: a third of the "missing" calls were in the new test,
    reached through another local or chain spelling. Calls compare by what they resolve to:
    the class the chain leads to and the member."""
    from ticket2test.eval.reference import call_key

    settings = Settings()
    chunk = next(c for c in index.chunks if c.id == TEMPLATE_CHUNK)
    code = (STANDIN / chunk.file_path).read_text(encoding="utf-8")
    facts = reference_facts([REFERENCE], index, settings)
    assert facts is not None
    resolved = call_key("nav.rules.list.open", "TestRules", index)
    assert resolved.endswith(".open") and not resolved.startswith("nav.")
    body = chunk.code
    new_body = body.replace(
        "      rules = self.nav.rules.list\n",
        "      nav = self.nav\n      rules = nav.rules.list\n",
        1,
    )
    assert new_body != body  # the reference test itself is respelled
    respelled = code.replace(body, new_body, 1)
    assert respelled != code
    names = sorted(set(code.replace("(", " ").replace(".", " ").split()))
    generated = _as_generated(index, respelled, names)
    found = score(generated, facts, settings, [], True, None, index)
    assert found.c2 and found.c2_recall == 1.0, found.missing_helpers


def test_only_the_named_pairs_run() -> None:
    import pytest

    from ticket2test.eval.golden import select_pairs

    from .test_eval_harness import _STND104

    two = _STND104.model_copy(
        update={"pairs": [*_STND104.pairs, _STND104.pairs[0].model_copy(update={"id": "g2"})]}
    )
    assert [p.id for p in select_pairs(two, None).pairs] == ["standin-104", "g2"]
    assert [p.id for p in select_pairs(two, ["g2"]).pairs] == ["g2"]
    assert [p.id for p in select_pairs(two, ["g2,standin-104"]).pairs] == ["standin-104", "g2"]
    with pytest.raises(ValueError, match="no pair g3"):
        select_pairs(two, ["g3"])


def test_a_new_file_is_right_when_the_reference_was_its_class_s_only_test(
    index: IndexData,
) -> None:
    """Found in the first real baseline: two references were the only tests of their classes,
    so hiding them left nothing to point the tool there; a new file next to them is the right
    placement, not a miss."""
    settings = Settings()
    chunk = next(c for c in index.chunks if c.id == TEMPLATE_CHUNK)
    others = {
        c.id
        for c in index.chunks
        if c.kind == "test" and c.file_path == chunk.file_path and c.class_name == chunk.class_name
    }
    alone = reference_facts([REFERENCE], index, settings, others)
    with_siblings = reference_facts([REFERENCE], index, settings, set())
    assert alone is not None and alone.new_class_expected
    assert with_siblings is not None and not with_siblings.new_class_expected
    code = (STANDIN / chunk.file_path).read_text(encoding="utf-8")
    folder = chunk.file_path.rsplit("/", 1)[0]
    module = _as_generated(index, code, []).model_copy(
        update={"reuse_kind": "module", "file_name": f"{folder}/test_new_area.py"}
    )
    assert score(module, alone, settings, [], True, None).c1
    assert not score(module, with_siblings, settings, [], True, None).c1
    elsewhere = module.model_copy(update={"file_name": "tests/other/test_new_area.py"})
    assert not score(elsewhere, alone, settings, [], True, None).c1


def test_a_misplaced_run_says_why_without_names(index: IndexData) -> None:
    """From experiment 1: the reasons alone didn't show whether the reference's class lost the
    class match or was never in the chosen area; the run records the decision, C1 reads it."""
    settings = Settings()
    facts = reference_facts([REFERENCE], index, settings)
    assert facts is not None
    key = f"{facts.file_path}::{facts.class_name}"
    folder = facts.file_path.rsplit("/", 1)[0]
    wrong = _as_generated(index, "x = 1\n", []).model_copy(
        update={"file_name": "tests/other/test_x.py"}
    )

    def why(placement: dict[str, object] | None) -> str:
        g = wrong.model_copy(update={"reuse_placement": placement})
        return score(g, facts, settings, [], True, None).c1_why

    assert why(None) == "no placement recorded"
    assert why({"domain_folders": ["tests/other"]}) == "area"
    base = {"domain_folders": [folder]}
    assert why({**base, "excluded": {key: "gated"}}) == "excluded"
    assert why({**base, "class_scores": {"a::B": 0.5}}) == "not a candidate"
    assert why({**base, "class_scores": {"a::B": 0.5, key: 0.2}}) == (
        "rank 2/2 (0.20 vs 0.50); no template in the area"
    )


def _golden_smoke(tmp_path: Path) -> tuple[Any, Settings, list[str]]:
    """The stand-in ticket as a golden set, its settings, and one run's model replies."""
    from .test_eval_harness import _STND104, _generation_reply, _rewrite, _settings

    pair = _STND104.pairs[0].model_copy(
        update={"tests": ["tests/rules/test_rules.py::TestRules::test_rules_add_with_condition"]}
    )
    one_run = [_rewrite(["delete", "rule"], []), _generation_reply()]
    return _STND104.model_copy(update={"pairs": [pair]}), _settings(tmp_path), one_run


def test_a_tickets_runs_can_be_made_at_the_same_time(tmp_path: Path) -> None:
    """``eval.golden_parallel``: a ticket's runs go to the model together, each kept in its own
    folder, scored and counted like runs made in turn."""
    import threading
    import time

    from ticket2test.eval.golden import run_golden
    from ticket2test.llm.base import LLMClient, LLMRequest, LLMResponse

    from .test_eval_harness import _DRAFT, ROOT, _draft_reply

    golden_set, settings, (rewrite, generation) = _golden_smoke(tmp_path)
    settings.eval.golden_parallel = 2

    class ByKind(LLMClient):
        """Answers by what is asked (runs made together ask in no fixed order)."""

        def __init__(self) -> None:
            self.lock = threading.Lock()
            self.now = self.most = self.calls = 0

        def complete(self, request: LLMRequest) -> LLMResponse:
            with self.lock:
                self.now += 1
                self.calls += 1
                self.most = max(self.most, self.now)
            time.sleep(0.2)  # long enough for the other run's call to overlap
            with self.lock:
                self.now -= 1
            fields = set((request.json_schema or {}).get("properties", {}))
            text = generation if "code" in fields else _draft_reply(_DRAFT)
            if "drafts" not in fields and "code" not in fields:
                text = rewrite
            return LLMResponse(text=text, model="fake-model", cost_usd=0.01)

    client = ByKind()
    report = run_golden(golden_set, ROOT, settings, client, 2, "together", tmp_path / "runs")
    assert client.most == 2  # two calls were in flight at once
    assert [(r.pair_id, r.run) for r in report.runs] == [("standin-104", 1), ("standin-104", 2)]
    assert all(r.result.status == "generated" for r in report.runs)
    kept = [Path(r.kept) for r in report.runs]
    assert kept[0] != kept[1] and all((k / "generated.json").is_file() for k in kept)
    assert all((k / "retrieval.json").is_file() for k in kept)
    assert not list((tmp_path / "runs").rglob(".stage-*"))
    assert report.usage is not None and report.usage.calls == client.calls  # none lost
    assert report.runs[0].scores == report.runs[1].scores


def test_a_stopped_golden_run_continues_from_its_report(tmp_path: Path) -> None:
    """A run cut short in its second run (a lost connection, Ctrl+C): the report on disk holds
    the first, and resuming makes only the second; the totals add up over both sessions. Each
    run's retrieval is kept next to its output."""
    from ticket2test.eval.golden import GoldenReport, run_golden
    from ticket2test.llm.base import LLMRequest, LLMResponse
    from ticket2test.llm.fake import FakeLLMClient

    from .test_eval_harness import _DRAFT, ROOT, _draft_reply

    golden_set, settings, one_run = _golden_smoke(tmp_path)

    class Cut(FakeLLMClient):
        def complete(self, request: LLMRequest) -> LLMResponse:
            if not self.remaining:
                raise KeyboardInterrupt
            return super().complete(request)

    checkpoint = tmp_path / "report.json"
    with pytest.raises(KeyboardInterrupt):
        run_golden(
            golden_set, ROOT, settings, Cut([_draft_reply(_DRAFT), *one_run]), 2, "smoke",
            tmp_path / "runs", checkpoint=checkpoint,
        )  # fmt: skip
    saved = GoldenReport.model_validate_json(checkpoint.read_text(encoding="utf-8"))
    assert [(r.pair_id, r.run) for r in saved.runs] == [("standin-104", 1)]
    assert saved.runs[0].result.status == "generated" and saved.llm_calls == 3
    assert Path(saved.runs[0].kept, "retrieval.json").is_file()

    lines: list[str] = []
    rest = FakeLLMClient(one_run)  # the draft is cached, run 1 isn't made again
    report = run_golden(
        golden_set, ROOT, settings, rest, 2, "ignored", tmp_path / "runs",
        progress=lines.append, checkpoint=checkpoint, resume=saved,
    )  # fmt: skip
    assert rest.remaining == 0 and any(line.startswith("run 2/2 ") for line in lines), lines
    assert [(r.pair_id, r.run) for r in report.runs] == [("standin-104", 1), ("standin-104", 2)]
    assert report.runs[0] == saved.runs[0] and report.label == "smoke"
    assert report.llm_calls == 5 and report.usage is not None and report.usage.calls == 5
    assert report.elapsed_seconds >= saved.elapsed_seconds
    on_disk = GoldenReport.model_validate_json(checkpoint.read_text(encoding="utf-8"))
    assert on_disk == report and not checkpoint.with_name("report.json.partial").exists()
    # nothing left: no model call, no indexing
    again = run_golden(
        golden_set, ROOT, settings, FakeLLMClient([]), 2, "smoke", tmp_path / "runs",
        resume=report,
    )  # fmt: skip
    assert again.runs == report.runs


def test_resuming_runs_again_what_failed_on_a_model_call_and_refuses_another_config(
    tmp_path: Path,
) -> None:
    """A run that failed on a model call (the fake ran out of replies, as a lost connection
    would) is made again on resume; a run that failed on a bug of ours is kept. A report never
    continues under another configuration."""
    from ticket2test.eval.golden import _retry, run_golden
    from ticket2test.llm.fake import FakeLLMClient

    from .test_eval_harness import _DRAFT, ROOT, _draft_reply

    golden_set, settings, one_run = _golden_smoke(tmp_path)
    first = run_golden(
        golden_set, ROOT, settings, FakeLLMClient([_draft_reply(_DRAFT), *one_run]), 2, "smoke",
        tmp_path / "runs",
    )  # fmt: skip
    assert [r.result.status for r in first.runs] == ["generated", "failed"]
    assert _retry(first.runs[1]) and not _retry(first.runs[0])
    bug = first.runs[1].model_copy(deep=True)
    bug.result.error = "unexpected KeyError: 'x'"
    assert not _retry(bug)

    report = run_golden(
        golden_set, ROOT, settings, FakeLLMClient(one_run), 2, "smoke", tmp_path / "runs",
        resume=first,
    )  # fmt: skip
    assert [r.result.status for r in report.runs] == ["generated", "generated"]

    changed = settings.model_copy(
        update={"context": settings.context.model_copy(update={"max_tokens": 8000})}
    )
    with pytest.raises(ValueError, match=r"configuration changed.*context\.max_tokens"):
        run_golden(
            golden_set, ROOT, changed, FakeLLMClient([]), 2, "smoke", tmp_path / "runs",
            resume=first,
        )  # fmt: skip
    other = golden_set.model_copy(update={"name": "another-set"})
    with pytest.raises(ValueError, match="not resumed"):
        run_golden(
            other, ROOT, settings, FakeLLMClient([]), 2, "smoke", tmp_path / "runs", resume=first
        )


def test_property_writes_count_in_the_write_aware_helper_score(index: IndexData) -> None:
    """The design review (2026-11-17): C2 counts calls only, while UI tests set page fields by
    assignment. ``c2w_recall`` counts both; C2 itself is unchanged."""
    from ticket2test.eval.reference import _function, _writes

    settings = Settings()
    ref = "tests/rules/test_rules.py::TestRules::test_rules_add_with_condition"
    chunk = next(
        c for c in index.chunks if c.id.endswith("TestRules.test_rules_add_with_condition")
    )
    writes = _writes(_function(chunk.code))
    assert "nav.rules.wizard.name=" in writes and "nav.rules.wizard.action=" in writes
    assert not any(w.count(".") < 2 for w in writes)  # ``self.x = ...`` is not a page write
    facts = reference_facts([ref], index, settings)
    assert facts is not None and facts.writes == frozenset(writes)

    code = (STANDIN / chunk.file_path).read_text(encoding="utf-8")
    key = "test_rules_add_with_condition"

    def as_generated(text: str) -> GeneratedTest:
        return _as_generated(index, text, []).model_copy(
            update={"test_ids": [key], "new_test_ids": [key], "data_entries": []}
        )

    same = score(as_generated(code), facts, settings, [], True, None, index)
    assert same.c2w_recall == 1.0 and not same.missing_writes
    line = '      wizard.description = "Log requests from the north region"\n'
    assert line in chunk.code
    dropped = code.replace(chunk.code, chunk.code.replace(line, "", 1), 1)
    less = score(as_generated(dropped), facts, settings, [], True, None, index)
    assert less.c2_recall == same.c2_recall  # calls unchanged
    assert less.c2w_recall < 1.0 and len(less.missing_writes) == 1


def test_the_review_fixes_new_class_checks_and_precision(index: IndexData) -> None:
    """The review of 2026-11-18: the same calls in a new class still count (they don't resolve
    there); what the reference checks is scored apart; extra calls and extra data blocks lower
    the precisions, not the recalls."""
    from ticket2test.eval.reference import _checked, _function

    settings = Settings()
    chunk = next(c for c in index.chunks if c.id == TEMPLATE_CHUNK)
    facts = reference_facts([REFERENCE], index, settings)
    assert facts is not None
    # a chain read in an assertion, and the validation helper (it reads the expectation
    # section: a check too, 2026-11-19, E3)
    expected = {"nav.rules.confirm.pending", "verify_targets"}
    assert _checked(_function(chunk.code), settings) == expected
    assert facts.checks == frozenset(expected)

    code = (STANDIN / chunk.file_path).read_text(encoding="utf-8")
    same = score(_as_generated(index, code, []), facts, settings, [], True, None, index)
    assert (same.c2_recall, same.c2_precision, same.checks_recall, same.c3_precision) == (
        1.0,
        1.0,
        1.0,
        1.0,
    )

    renamed = code.replace("class TestRules(", "class TestRulesNewArea(", 1)
    assert renamed != code
    moved = score(_as_generated(index, renamed, []), facts, settings, [], True, None, index)
    assert moved.c2_recall == 1.0 and moved.checks_recall == 1.0  # written forms match

    line = '      self.check.assertEqual([self.params["delete_name"]], confirm.pending)\n'
    assert line in chunk.code
    unchecked = code.replace(chunk.code, chunk.code.replace(line, "", 1), 1)
    less = score(_as_generated(index, unchecked, []), facts, settings, [], True, None, index)
    # C2 can't see the check; the validation helper is still there: 1 of the 2 checks
    assert less.c2_recall == 1.0 and less.checks_recall == 0.5
    assert less.missing_checks

    extra = code.replace(
        chunk.code,
        chunk.code.replace(
            "      top_bar.save()\n", "      top_bar.save()\n      top_bar.reset()\n", 1
        ),
        1,
    )
    more = score(_as_generated(index, extra, []), facts, settings, [], True, None, index)
    assert more.c2_recall == 1.0 and more.c2_precision < 1.0

    seeded = _as_generated(index, code, []).model_copy(
        update={
            "data_entries": [
                {**_as_generated(index, code, []).data_entries[0], "extra_block": {"a": 1}}
            ]
        }
    )
    over = score(seeded, facts, settings, [], True, None, index)
    assert over.c3_recall == 1.0 and over.c3_precision < 1.0


def test_module_level_calls_count_and_empty_shares_leave_the_means() -> None:
    """2026-11-18: about 30% of the real references' calls go through module-level names
    (imported helpers and classes), which C2 didn't see. They count now, prefixed ``::``,
    plumbing (stdlib, builtins, pytest, loggers) left out; a local made by a module-level
    class is followed. A share over nothing is left out of the report's means."""
    import ast

    from ticket2test.eval.golden import render_report
    from ticket2test.eval.reference import MODULE, _calls, _checked, _writes

    code = """
@pytest.mark.parametrize("n", [1])
def test_x(self, n):
    page = RulesPage(self.driver)
    page.name = "a"
    page.save()
    open_rules(self.nav, n)
    rows = self.nav.rules.list
    time.sleep(1)
    logger.info("x")
    print(len(rows.items))
    local = n + 1
    self.check.assertTrue(shown(page))
    self.check.assertEqual(page.count, local)
"""
    fn = next(n for n in ast.walk(ast.parse(code)) if isinstance(n, ast.FunctionDef))
    settings = Settings()
    calls = _calls(fn, settings)
    assert {f"{MODULE}RulesPage", f"{MODULE}RulesPage().save", f"{MODULE}open_rules"} <= calls
    assert f"{MODULE}shown" in calls
    assert not any(c.startswith(MODULE + p) for c in calls for p in ("time", "logger", "print"))
    assert not any("pytest" in c for c in calls)  # decorators are not the body
    assert _writes(fn) == {f"{MODULE}RulesPage().name="}
    checks = _checked(fn, settings)
    assert {f"{MODULE}shown", f"{MODULE}RulesPage().count"} <= checks

    runs = [_run("a", 1, True), _run("b", 1, True)]
    runs[0].scores.update(checks_recall=1.0, sizes={"checks_recall": 0})
    runs[1].scores.update(checks_recall=0.5, sizes={"checks_recall": 2})
    report = GoldenReport(
        label="x", set_name="s", created_at=datetime.now(UTC), repeat=1, runs=runs
    )
    table = render_report(report)
    assert "| checks recall | 0.50 | 1 |" in table


def test_a_rescore_saves_after_each_pair_and_skips_the_pairs_done(tmp_path: Path) -> None:
    """A re-score cut short goes on from the pairs it saved: those are not scored again, and
    each pair it finishes is handed to the caller to save. Files are swapped in whole."""
    from ticket2test.eval.golden import rescore_golden, run_golden, write_whole
    from ticket2test.llm.fake import FakeLLMClient

    from .test_eval_harness import _DRAFT, ROOT, _draft_reply

    golden_set, settings, one_run = _golden_smoke(tmp_path)
    report = run_golden(
        golden_set, ROOT, settings, FakeLLMClient([_draft_reply(_DRAFT), *one_run]), 1,
        "smoke", tmp_path / "runs",
    )  # fmt: skip
    before = report.runs[0].scores
    report.runs[0].scores = {}
    saved: list[str] = []
    skipped = rescore_golden(
        report, golden_set, ROOT, settings, skip={"standin-104"}, after_pair=saved.append
    )
    assert skipped == 0 and saved == [] and report.runs[0].scores == {}
    scored = rescore_golden(report, golden_set, ROOT, settings, after_pair=saved.append)
    assert scored == 1 and saved == ["standin-104"] and report.runs[0].scores == before

    target = tmp_path / "out" / "report.json"
    write_whole(target, "one")
    write_whole(target, "two")
    assert target.read_text(encoding="utf-8") == "two"
    assert not target.with_name("report.json.partial").exists()


def test_a_cold_run_resolves_the_reference_in_the_full_index_and_a_new_class_through_its_base(
    index: IndexData,
) -> None:
    """Found 2026-11-20: a cold run's suite copy hides the reference's class, so its calls
    resolved there stayed as written, and a call reaching the same member another way was a
    miss. The reference now resolves in the full index (its facts), a new class through the
    first of its bases the copy holds."""
    import copy
    from dataclasses import replace

    from ticket2test.eval.reference import call_key

    settings = Settings()
    chunk = next(c for c in index.chunks if c.id == TEMPLATE_CHUNK)
    code = (STANDIN / chunk.file_path).read_text(encoding="utf-8")
    facts = reference_facts([REFERENCE], index, settings)
    assert facts is not None and facts.keys
    cold = copy.deepcopy(index)  # the copy a cold run sees: the reference's class is hidden
    for qual in [q for q, c in cold.catalog.classes.items() if c.name == "TestRules"]:
        del cold.catalog.classes[qual]
    assert call_key("nav.rules.list.open", "TestRules", cold) == "nav.rules.list.open"

    body = chunk.code
    respelled = body.replace(
        "      rules = self.nav.rules.list\n",
        "      nav = self.nav\n      rules = nav.rules.list\n",
        1,
    )
    assert respelled != body
    new_class = code.replace(body, respelled, 1).replace("class TestRules(", "class TestRulesNew(")
    assert "class TestRulesNew(BaseTest)" in new_class
    names = sorted(set(code.replace("(", " ").replace(".", " ").split()))
    found = score(_as_generated(index, new_class, names), facts, settings, [], True, None, cold)
    assert found.c2_recall == 1.0, found.missing_helpers

    first_call = next(line for line in body.splitlines() if "self." in line and "(" in line)
    dropped = new_class.replace(first_call + "\n", "", 1)
    worse = score(_as_generated(index, dropped, names), facts, settings, [], True, None, cold)
    assert worse.c2_recall < 1.0
    # missed calls are named by what they resolve to, not as written
    assert all(not k.startswith(("nav.", "self.")) for k in worse.missing_helpers), worse
    old_way = replace(facts, keys=())  # before the fix: the reference resolved in the copy
    before = score(_as_generated(index, dropped, names), old_way, settings, [], True, None, cold)
    assert any(k.startswith("nav.") for k in before.missing_helpers), before.missing_helpers
    # a new class's own calls resolve through its base the copy holds
    from ticket2test.eval.reference import _resolution_classes

    assert _resolution_classes(new_class, cold).get("TestRulesNew", "").endswith(".BaseTest")

    # a page the new class makes itself (``self.page = Page()`` in its setup) resolves through
    # that page's class (2026-11-26: such calls stayed as written and never matched)
    page = call_key("nav.rules.list.open", "TestRules", index).split(".")[0]
    entry = index.catalog.class_named(page)
    assert entry is not None
    made = respelled.replace("      nav = self.nav\n      rules = nav.rules.list\n",
                             "      rules = self.rules_page\n", 1)  # fmt: skip
    assert made != respelled
    own_page = (
        f"from {entry.module} import {page}\n"
        + code.replace(body, made, 1).replace(
            "class TestRules(", "class TestRulesNew(", 1
        ).replace("class TestRulesNew(BaseTest):\n",
                  f"class TestRulesNew(BaseTest):\n   def setup_pages(self):\n"
                  f"      self.rules_page = {page}()\n\n", 1)
    )  # fmt: skip
    assert "self.rules_page = " in own_page
    found = score(_as_generated(index, own_page, names), facts, settings, [], True, None, cold)
    assert found.c2_recall == 1.0, found.missing_helpers


def test_runs_record_their_stage_times_and_the_report_shows_them(tmp_path: Path) -> None:
    """2026-11-23: where a run's minutes go. Each run records seconds per stage and the
    time spent waiting on the model; the eval's own copy setup only on a pair's first run."""
    from ticket2test.eval.golden import render_report, run_golden, time_table
    from ticket2test.llm.fake import FakeLLMClient

    from .test_eval_harness import _DRAFT, ROOT, _draft_reply

    golden_set, settings, one_run = _golden_smoke(tmp_path)
    report = run_golden(
        golden_set, ROOT, settings, FakeLLMClient([_draft_reply(_DRAFT), *one_run, *one_run]),
        2, "timed", tmp_path / "runs",
    )  # fmt: skip
    first, second = (r.result.timings for r in report.runs)
    assert {"draft", "retrieval", "generate", "model calls"} <= set(first)
    assert "copy index (eval only)" in first and "copy index (eval only)" not in second
    assert all(v >= 0 for v in first.values())
    table = time_table(report.runs)
    assert any(line.startswith("| model calls |") for line in table)
    assert "Time per run" in render_report(report)


def test_c2_one_level_down_counts_a_helper_the_output_wrote_by_its_calls(
    index: IndexData,
) -> None:
    """2026-11-23, lever B: the output moves the reference test's steps into a helper of its
    own class under another name and calls it. C2 misses the steps; C2 one level down counts
    them, since the helper makes the same calls."""
    import ast
    import textwrap

    from ticket2test.eval.reference import _unfold

    settings = Settings()
    chunk = next(c for c in index.chunks if c.id == TEMPLATE_CHUNK)
    code = (STANDIN / chunk.file_path).read_text(encoding="utf-8")
    facts = reference_facts([REFERENCE], index, settings)
    assert facts is not None and facts.unfolded >= facts.calls - set()
    tree = ast.parse(code)
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "TestRules")
    test = next(
        f for f in cls.body if isinstance(f, ast.FunctionDef) and f.name == chunk.symbol_name
    )
    helper = ast.FunctionDef(
        name="do_the_steps", args=test.args, body=test.body, decorator_list=[], returns=None,
        type_comment=None, type_params=[],
    )  # fmt: skip
    test.body = [ast.parse("self.do_the_steps()").body[0]]
    cls.body.append(helper)
    moved = ast.unparse(ast.fix_missing_locations(tree))
    names = sorted(set(code.replace("(", " ").replace(".", " ").split()))
    found = score(_as_generated(index, moved, names), facts, settings, [], True, None, index)
    assert found.c2_recall < 1.0  # the test itself only calls the helper
    assert found.c2u_recall == 1.0, found  # its calls, one level down, are all there
    same = score(_as_generated(index, code, names), facts, settings, [], True, None, index)
    assert same.c2u_recall == 1.0 and same.c2_recall == 1.0

    fn = ast.parse(textwrap.dedent("def h(self):\n    self.nav.a.open()\n    self.b()\n")).body[0]
    assert isinstance(fn, ast.FunctionDef)
    assert _unfold({"h", "x.y"}, {"h": fn}, settings) == {"nav.a.open", "b", "x.y"}
