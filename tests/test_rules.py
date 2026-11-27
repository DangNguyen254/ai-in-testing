"""Area rules (``guide_v4``, P20 Track B): the build with tests left out, the name check, and
the per-ticket distill and review. The LLM is always a fake."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from tests.conftest import REPO_ROOT
from tests.test_draft import _ticket as draft_ticket
from tests.test_generate import _draft as generate_draft
from tests.test_meter import PricedFake
from ticket2test.config import Settings
from ticket2test.guides.rules import check_rules, load_rules, rules_text, run_rules, without
from ticket2test.index.indexer import IndexData, update_index
from ticket2test.llm import FakeLLMClient
from ticket2test.models.draft import TestCaseDraft
from ticket2test.models.rules import RulesOutput
from ticket2test.models.scout import ScoutResult, Target, TargetRead
from ticket2test.models.ticket import Ticket
from ticket2test.scout.rules import areas_for, ticket_rules
from ticket2test.scout.tools import GraphTools
from ticket2test.suitemap import build_map
from ticket2test.suitemodel.build import build_suite_model

STANDIN = REPO_ROOT / "standin"
ADD = "tests/rules/test_rules.py::TestRules.test_rules_add_with_condition"
PAGE = "framework.pages.rules.RuleEditorPage"


def _settings(tmp_path: Path) -> Settings:
    return Settings.model_validate(
        {
            "paths": {"cache_dir": str(tmp_path / "cache")},
            "guides": {"dir": str(tmp_path / "guides"), "framework": False},
        }
    )


@pytest.fixture(scope="module")
def index(tmp_path_factory: pytest.TempPathFactory) -> IndexData:
    data, _, _ = update_index(STANDIN, _settings(tmp_path_factory.mktemp("idx")))
    return data


def _rules(**changes: Any) -> dict[str, Any]:
    out: dict[str, Any] = {
        "purpose": "Rules tests prove that a rule added in the editor is kept after publishing.",
        "rules": [
            {"text": "A change is kept only after the top bar publishes.", "dimension": "mechanism",
             "rests_on": ["RuleEditorPage"]},
            {"text": "Rests on nothing real.", "dimension": "check", "rests_on": ["NoSuchThing"]},
            {"text": "Product behaviour with no code behind it.", "dimension": "scope",
             "rests_on": []},
        ],
        "behaviours": [
            {"name": "ValidationMixin.verify_interactions", "does": "asserts the recorded calls",
             "side_effects": ""},
            {"name": "Invented.helper", "does": "asserts nothing", "side_effects": ""},
        ],
        "data_meaning": [],
        "fields": [
            {"key": "policy.rules[].name", "role": "scenario", "why": "the rule under test"},
            {"key": "nosuchkey.x", "role": "filler", "why": "made up"},
        ],
        "pitfalls": [],
    }  # fmt: skip
    out.update(changes)
    return out


def test_the_check_drops_what_the_code_lacks(index: IndexData) -> None:
    checked, removed = check_rules(RulesOutput.model_validate(_rules()), index)
    assert [r.text[:6] for r in checked.rules] == ["A chan", "Produc"]  # unanchored kept
    assert [b.name for b in checked.behaviours] == ["ValidationMixin.verify_interactions"]
    assert [f.key for f in checked.fields] == ["policy.rules[].name"]
    assert len(removed) == 4  # an unknown name, its rule, a behaviour, a field


def test_the_build_leaves_the_given_tests_out_and_skips_when_up_to_date(
    index: IndexData, tmp_path: Path
) -> None:
    settings = _settings(tmp_path)
    folder = tmp_path / "rules"
    fake = PricedFake([json.dumps(_rules())], cost=0.02)
    run = run_rules(index, settings, fake, folder, areas=["rules"], left_out={ADD})
    assert [i.status for i in run.items] == ["built"]
    sent = "\n".join(m.content for m in fake.requests[0].messages)
    assert "test_rules_add_with_condition" not in sent  # the left-out test can't be described
    stored = load_rules(folder, "rules")
    assert stored is not None and stored.left_out == 1 and len(stored.rules.rules) == 2
    assert (folder / "rules.md").read_text(encoding="utf-8").startswith("# Area rules: rules")
    again = run_rules(index, settings, PricedFake([], cost=0.0), folder, areas=["rules"],
                      left_out={ADD})  # fmt: skip
    assert [i.status for i in again.items] == ["up_to_date"]
    other = run_rules(index, settings, None, folder, areas=["rules"], estimate_only=True)
    assert [i.status for i in other.items] == ["planned"]  # another leave-out: built again


def _ticket() -> Ticket:
    return draft_ticket(title="Rule name kept", description="Add a rule and publish.")


def _draft() -> TestCaseDraft:
    return generate_draft(steps=["Add a rule", "Publish"])


def test_per_ticket_rules_are_distilled_then_reviewed(index: IndexData, tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    folder = tmp_path / "rules"
    run_rules(index, settings, PricedFake([json.dumps(_rules())], cost=0.01), folder,
              areas=["rules"])  # fmt: skip
    rules = load_rules(folder, "rules")
    assert rules is not None and "rules rule 1" not in rules_text(rules)
    assert rules_text(rules).splitlines()[2].startswith("rule 1 [mechanism]")
    model = build_suite_model(index, settings)
    tools = GraphTools(model, index, settings)
    suite_map = build_map(index, settings)
    assert areas_for(["tests/rules"], suite_map) == ["rules"]
    assert areas_for(["tests/rules/test_rules.py", "framework/pages/rules.py"], suite_map) == [
        "rules"
    ]
    read = TargetRead(relevance=3, role="step", role_in_ticket="adds the rule", uses=[],
                      explore=[], alternatives=[])  # fmt: skip
    scouted = ScoutResult(
        targets=[
            Target(name=PAGE, kind="page", area="framework/pages",
                   file_path="framework/pages/rules.py", why="x", found_by="scope", read=read,
                   kept=True),
            Target(name=ADD, kind="test", area="tests/rules", file_path="tests/rules/test_rules.py",
                   why="the same kind of test", found_by="scope", read=read, kept=True),
        ]
    )  # fmt: skip
    distill = {"rules": [
        {"text": "Publish after saving.", "dimension": "mechanism", "cites": "rules rule 1",
         "rests_on": ["RuleEditorPage"]},
        {"text": "Bad.", "dimension": "check", "cites": "rules rule 2", "rests_on": ["Nope"]},
        {"text": "Wrong for this case.", "dimension": "scope", "cites": "rules rule 3",
         "rests_on": []},
    ]}  # fmt: skip
    review = {
        "verdicts": [
            {"number": 1, "verdict": "revised", "text": "Save the editor, then publish.",
             "evidence": "save()"},
            {"number": 2, "verdict": "unsupported", "text": "", "evidence": "contradicted"},
        ],
        "added": [{"text": "Read the name back.", "dimension": "check", "rests_on": [PAGE]}],
    }  # fmt: skip
    client = FakeLLMClient([json.dumps(distill), json.dumps(review)])
    got = ticket_rules(_ticket(), _draft(), None, scouted, tools, suite_map, folder, settings,
                       client)  # fmt: skip
    assert got.areas == ["rules"] and got.llm_calls == 2
    assert [(r.source, r.text) for r in got.rules] == [
        ("revised", "Save the editor, then publish."),
        ("inferred", "Read the name back."),
    ]
    assert any("rests only on" in d for d in got.dropped)
    assert any("unsupported" in d for d in got.dropped)
    # a cold eval: the hidden area has no guide, so nothing is fetched and no call is made
    none = ticket_rules(_ticket(), _draft(), None, ScoutResult(), tools, suite_map, folder,
                        settings, FakeLLMClient([]))  # fmt: skip
    assert none.areas == [] and none.rules == [] and none.llm_calls == 0


def test_without_cuts_only_the_given_tests(index: IndexData) -> None:
    cut = without(index, {ADD})
    assert ADD not in {c.id for c in cut.chunks}
    assert len(cut.chunks) == len(index.chunks) - 1
    assert without(index, set()) is index


def test_cli_estimate_for_a_sets_areas_with_its_tests_left_out(tmp_path: Path) -> None:
    from typer.testing import CliRunner

    from ticket2test.cli import app

    env = {"T2T_PATHS__CACHE_DIR": str(tmp_path / "cache")}
    pairs = str(REPO_ROOT / "eval_data" / "standin_v7_dev.json")
    out = tmp_path / "rules"
    result = CliRunner().invoke(
        app,
        ["rules", str(STANDIN), "--estimate", "--areas-of", pairs, "--leave-out", pairs,
         "--out", str(out)],
        env=env,
    )  # fmt: skip
    assert result.exit_code == 0, result.output
    assert "| reports |" in result.output and "| rules |" not in result.output
    assert "Left out 2 test(s)" in result.output
    assert list((out / "runs").glob("estimate-*.json"))


def test_a_split_areas_sub_area_is_found_by_its_file(index: IndexData) -> None:
    """A large area is split into one sub-area per module, whose folders are the file itself."""
    settings = Settings.model_validate({"map": {"max_tests_per_area": 5}})
    suite_map = build_map(index, settings)
    found = areas_for(["tests/rules/test_rules.py"], suite_map)
    assert found == ["rules/test_rules"]
    assert areas_for(["tests/rules"], suite_map) == []  # a folder can't name a module
