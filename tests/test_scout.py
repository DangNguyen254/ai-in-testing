"""The scout (P20 Track A): graph tools, the scoping conversation, the reads and the cut.
The LLM is always a fake."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from tests.conftest import REPO_ROOT
from tests.test_draft import _ticket
from ticket2test.config import Settings
from ticket2test.index.indexer import IndexData, update_index
from ticket2test.llm import FakeLLMClient
from ticket2test.scout.run import scout
from ticket2test.scout.tools import GraphTools
from ticket2test.suitemodel.build import SuiteModel, build_suite_model

STANDIN = REPO_ROOT / "standin"
PAGE = "framework.pages.rules.RuleEditorPage"


def _settings(tmp_path: Path, **scout_cfg: Any) -> Settings:
    return Settings.model_validate(
        {
            "paths": {"cache_dir": str(tmp_path / "cache")},
            "scout": {"max_parallel": 1, "min_lookups": 0, **scout_cfg},
        }
    )


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> tuple[IndexData, SuiteModel]:
    settings = _settings(tmp_path_factory.mktemp("idx"))
    index, _, _ = update_index(STANDIN, settings)
    assert index is not None
    return index, build_suite_model(index, settings)


def test_the_tools_answer_from_the_graph_and_hide_hidden_tests(
    built: tuple[IndexData, SuiteModel], tmp_path: Path
) -> None:
    index, model = built
    settings = _settings(tmp_path)
    tools = GraphTools(model, index, settings)
    assert PAGE in tools.find("page", "ruleeditor")
    assert tools.resolve("RuleEditorPage") == (PAGE, "page", "framework/pages")
    member = next(m.name for m in tools.members[PAGE])
    assert tools.resolve(f"RuleEditorPage.{member}")[1] == "member"  # type: ignore[index]
    assert tools.resolve("NoSuchPage") is None
    test = next(t for t in tools.tests if t.startswith("tests/rules/"))
    outline = tools.run("outline", "any", test)
    assert outline.startswith(f"test {test}") and "steps" in outline
    assert "not in the graph" in tools.run("outline", "any", "Nope")
    # a cold eval hides a whole folder: its tests and its files' classes are gone
    hidden = {t.id for t in model.tests if t.file_path.startswith("tests/rules/")}
    cold = GraphTools(model, index, settings, hidden)
    assert not any(t.startswith("tests/rules/") for t in cold.tests)
    assert "tests/rules" not in cold.find("test", "rules")
    assert not any(c.file_path.startswith("tests/rules/") for c in cold.classes.values())
    assert "tests/rules (" not in cold.run("areas", "any", "")


def _turn(**kw: Any) -> str:
    base: dict[str, Any] = {"thought": "t", "lookup": [], "done": False, "targets": []}
    base.update(kw)
    return json.dumps(base)


def _read(relevance: int, uses: list[dict[str, str]], explore: list[str]) -> str:
    return json.dumps(
        {
            "relevance": relevance,
            "role": "step",
            "role_in_ticket": "r",
            "uses": uses,
            "explore": explore,
            "alternatives": [],
        }
    )


def test_scoping_reads_and_the_cut(built: tuple[IndexData, SuiteModel], tmp_path: Path) -> None:
    index, model = built
    settings = _settings(tmp_path)
    tools = GraphTools(model, index, settings)
    member = next(m.name for m in tools.members[PAGE])
    other = "framework.pages.rules.RuleListPage"
    client = FakeLLMClient(
        [
            _turn(lookup=[{"tool": "find", "kind": "page", "arg": "rule"}]),
            _turn(
                done=True,
                targets=[
                    {"name": "RuleEditorPage", "why": "edits the rule"},
                    {"name": "NoSuchPage", "why": "made up"},
                    {"name": PAGE, "why": "twice"},
                ],
            ),
            _read(
                3,
                [
                    {"line": "S1", "member": f"RuleEditorPage.{member}"},
                    {"line": "S2", "member": "RuleEditorPage.invented"},
                ],
                ["RuleListPage"],
            ),
            _read(1, [], []),  # the explored one: below the threshold
        ]
    )
    result = scout(_ticket(), None, tools, settings, client)
    assert (
        result.stopped == "done" and result.turns == 2 and result.lookups == ["find(page, 'rule')"]
    )
    assert result.unknown == ["NoSuchPage"]
    assert [(t.name, t.found_by, t.kept) for t in result.targets] == [
        (PAGE, "scope", True),
        (other, "explore", False),
    ]
    first = result.targets[0]
    assert first.uses_unknown == 1 and first.read is not None and len(first.read.uses) == 1
    assert result.areas() == ["framework/pages"] and result.llm_calls == 4
    # the tool output went back to the model in the conversation
    second = client.requests[1].messages
    assert second[-1].content.startswith("find(page, 'rule'):") and PAGE in second[-1].content


def test_the_turn_budget_asks_for_the_targets_on_the_last_turn(
    built: tuple[IndexData, SuiteModel], tmp_path: Path
) -> None:
    index, model = built
    settings = _settings(tmp_path, max_turns=2, max_targets=1)
    tools = GraphTools(model, index, settings)
    client = FakeLLMClient(
        [
            _turn(
                lookup=[{"tool": "areas", "kind": "any", "arg": ""}],
                targets=[{"name": PAGE, "why": "early"}],
            ),
            _turn(lookup=[{"tool": "find", "kind": "any", "arg": "x"}]),  # never stops itself
            _read(2, [], []),
        ]
    )
    result = scout(_ticket(), None, tools, settings, client)
    assert result.stopped == "turn_budget" and result.turns == 2
    assert "last turn" in client.requests[1].messages[-1].content
    assert [t.name for t in result.kept] == [PAGE]  # the last targets it named


def test_the_lookup_accepts_the_usual_ways_to_write_a_name(
    built: tuple[IndexData, SuiteModel], tmp_path: Path
) -> None:
    index, model = built
    tools = GraphTools(model, index, _settings(tmp_path))
    tid = "tests/rules/test_rules.py::TestRules.test_rules_add_with_condition"
    for written in (
        tid,
        "tests/rules/test_rules.py::TestRules::test_rules_add_with_condition",  # pytest's way
        "TestRules.test_rules_add_with_condition",
        "test_rules_add_with_condition",
        f"test {tid}  (area tests/rules)",  # copied from a find line
    ):
        assert tools.resolve(written) == (tid, "test", "tests/rules"), written
    assert tools.resolve(f"page {PAGE}  (page)") == (PAGE, "page", "framework/pages")
    member = tools.resolve("verify_interactions")  # a bare name that names one member
    assert member is not None and member[0].endswith("ValidationMixin.verify_interactions")
    assert tools.resolve("save") is None  # many members are called save: no guess


def test_targets_before_enough_lookups_are_sent_back(
    built: tuple[IndexData, SuiteModel], tmp_path: Path
) -> None:
    index, model = built
    settings = _settings(tmp_path, min_lookups=2)
    tools = GraphTools(model, index, settings)
    early = _turn(done=True, targets=[{"name": PAGE, "why": "w"}])
    look = _turn(lookup=[{"tool": "find", "kind": "page", "arg": "rule"}])
    client = FakeLLMClient([early, look, look, early, _read(2, [], [])])
    result = scout(_ticket(), None, tools, settings, client)
    assert result.sent_back == 1 and result.stopped == "done" and len(result.lookups) == 2
    assert "Not accepted yet" in client.requests[1].messages[-1].content


def test_the_ticket_steps_come_from_the_analysis_else_the_ticket() -> None:
    from ticket2test.models.draft import TicketAnalysis
    from ticket2test.scout.run import ticket_steps

    ticket = _ticket()
    plain = ticket_steps(ticket, None)
    assert plain.startswith("A1. ") or plain == "(the ticket gives no steps)"
    clue = {"text": "open the list", "source": "quoted", "quote": "open"}
    analysis = TicketAnalysis.model_validate(
        {
            "action": [clue, clue], "expected": [clue], "preconditions": [clue], "literals": [],
            "feature_words": [], "mechanism": {"operation": clue, "object_kind": clue,
            "check_kind": clue, "outcome": "positive"}, "area": clue, "where": [], "context": [],
            "data": [], "links": [], "strength": [], "questions": [],
        }
    )  # fmt: skip
    lines = ticket_steps(ticket, analysis).splitlines()
    assert [ln.split(".")[0] for ln in lines] == ["P1", "A1", "A2", "E1"]
