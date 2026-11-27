"""The ticket enriched by the P20 tracks: the findings text, its cache, the draft written again
with it, and the eval's flow (ticket -> analysis -> tracks -> draft -> retrieval -> writer).
The LLM is always a fake."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from tests.test_draft import _reply as _draft_reply
from tests.test_draft import _ticket
from tests.test_eval_harness import _DRAFT, _STND104, ROOT, _fake_collect
from tests.test_generate import _reply as _generation_reply
from tests.test_retrieve import _rewrite
from ticket2test.config import Settings
from ticket2test.draft import generate_drafts
from ticket2test.eval import generation as generation_module
from ticket2test.eval.run import run_eval
from ticket2test.index.indexer import update_index
from ticket2test.llm import FakeLLMClient
from ticket2test.models.rules import CheckedRule, TicketRules
from ticket2test.models.scout import ScoutResult, Target, TargetRead, Use
from ticket2test.scout.enrich import enrich, enrichment_text

STANDIN = ROOT / "standin"
PAGE = "framework.pages.rules.RuleListPage"


def _settings(tmp_path: Path, **scout: Any) -> Settings:
    return Settings.model_validate(
        {
            "paths": {"cache_dir": str(tmp_path / "cache")},
            "retrieval": {"max_followup_rounds": 0},
            "sandbox": {"work_dir": str(tmp_path / "sandbox")},
            "scout": {"enabled": True, "min_lookups": 0, "max_parallel": 1, **scout},
        }
    )


def _turn(**kw: Any) -> str:
    base: dict[str, Any] = {"thought": "t", "lookup": [], "done": False, "targets": []}
    base.update(kw)
    return json.dumps(base)


def _read(relevance: int = 3) -> str:
    return json.dumps(
        {"relevance": relevance, "role": "step", "role_in_ticket": "lists the rules",
         "uses": [{"line": "A1", "member": "RuleListPage"}], "explore": [], "alternatives": ["a"]}
    )  # fmt: skip


def test_the_text_lists_tests_members_and_rules_and_is_empty_without_findings() -> None:
    read = TargetRead(
        relevance=3,
        role="frame",
        role_in_ticket="adds a rule",
        uses=[Use(line="A1", member="RuleListPage.add")],
        explore=[],
        alternatives=["edit, not add"],
    )
    scouted = ScoutResult(
        targets=[
            Target(name="tests/x.py::T.test_a", kind="test", area="tests", why="w",
                   found_by="scope", read=read, kept=True),
            Target(name=PAGE, kind="page", area="framework/pages", why="w", found_by="scope",
                   read=read.model_copy(update={"role": "step"}), kept=True),
            Target(name="Dropped", kind="class", area="x", why="w", found_by="scope",
                   read=read, kept=False),
        ]
    )  # fmt: skip
    rules = TicketRules(areas=["rules"], rules=[
        CheckedRule(text="Publish after saving.", dimension="mechanism", source="revised",
                    cites="rules rule 1", rests_on=[])])  # fmt: skip
    text = enrichment_text(scouted, rules)
    assert "Tests of the same kind" in text and "test tests/x.py::T.test_a (frame)" in text
    assert f"page {PAGE} (step)" in text and "Serves: A1 -> RuleListPage.add." in text
    assert "Dropped" not in text and "edit, not add" in text
    assert "[mechanism] Publish after saving. (area rule, corrected)" in text
    assert enrichment_text(ScoutResult(), None) == ""


def test_enrich_runs_the_scout_once_then_reads_the_cache(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    index, _, _ = update_index(STANDIN, settings)
    replies = [_turn(done=True, targets=[{"name": "RuleListPage", "why": "lists"}]), _read()]
    first = enrich(_ticket(), None, index, STANDIN, settings, FakeLLMClient(replies),
                   tmp_path / "c")  # fmt: skip
    assert (
        not first.cached and first.llm_calls == 2 and [t.name for t in first.scouted.kept] == [PAGE]
    )
    assert first.rules is None  # rules.use off
    again = enrich(_ticket(), None, index, STANDIN, settings, FakeLLMClient([]), tmp_path / "c")
    assert again.cached and again.llm_calls == 0 and again.text == first.text


def test_the_draft_is_written_again_with_the_findings(tmp_path: Path) -> None:
    client = FakeLLMClient([_draft_reply(_DRAFT)])
    result = generate_drafts(_ticket(), client, Settings(), "fake", "fake-model",
                             enrichment="Tests of the same kind:\n- test t (frame)")  # fmt: skip
    assert result.prompt_version == "draft_v9" and result.analysis is None
    sent = client.requests[0].messages[-1].content
    assert "<suite>\nTests of the same kind:\n- test t (frame)\n</suite>" in sent


def test_the_eval_enriches_the_ticket_before_the_draft_and_the_writer_sees_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(generation_module, "collect_generated", _fake_collect(True))
    replies = [
        _draft_reply(_DRAFT),  # the first draft (the analysis, when draft.analysis is on)
        _turn(done=True, targets=[{"name": "RuleListPage", "why": "lists"}]),  # scoping
        _read(),  # the target's read
        _draft_reply(_DRAFT),  # the draft again, with the findings (draft_v9)
        _rewrite(["delete", "rule"], []),
        _generation_reply(),
    ]
    client = FakeLLMClient(replies)
    report = run_eval(
        [_STND104], ROOT, _settings(tmp_path), client, stage="generation", leave_one_out=False,
    ).generation  # fmt: skip
    assert report is not None
    pair = report.pairs[0]
    assert not pair.error, pair.error
    assert pair.status == "generated" and pair.scout_kept == 1 and pair.llm_calls == 6
    assert "enrich" in pair.timings
    second_draft = client.requests[3].messages[-1].content
    assert "<suite>" in second_draft and PAGE in second_draft
    writer = "\n".join(m.content for m in client.requests[5].messages)
    assert "What the suite holds for this ticket (context)" in writer
