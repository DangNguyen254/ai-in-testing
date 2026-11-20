"""The per-step picker (plan step 5): places from self, short lists of real members, the two
calls with the fake model, code checks, the re-ask, and the text the writer gets."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.test_suitemodel import FILES
from ticket2test.config import Settings
from ticket2test.generate.picker import (
    PickerResult,
    pick_members,
    picker_starts,
    places,
    short_list,
    start_classes,
)
from ticket2test.index.indexer import update_index
from ticket2test.llm.fake import FakeLLMClient
from ticket2test.models.draft import DraftArea, TestCaseDraft
from ticket2test.suitemodel.build import SuiteModel
from ticket2test.suitemodel.cache import model_for, model_path
from ticket2test.suitemodel.query import Facts, Graph
from ticket2test.suitemodel.store import load_model, save_model

PROJECT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> tuple[SuiteModel, Settings, object]:
    root = tmp_path_factory.mktemp("repo")
    for path, text in FILES.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text, encoding="utf-8")
    settings = Settings.model_validate(
        {
            "paths": {
                "cache_dir": str(tmp_path_factory.mktemp("cache")),
                "prompts_dir": str(PROJECT / "prompts"),
            }
        }
    )
    index = update_index(root, settings)[0]
    assert index is not None
    return model_for(index, settings), settings, index


def _draft(**extra: object) -> TestCaseDraft:
    base = TestCaseDraft.model_validate(
        {
            "id": "T-1/d1",
            "ticket_id": "T-1",
            "kind": "primary",
            "variants": [],
            "prompt_version": "draft_v6",
            "intent": "Rename a rule and save it",
            "markers": {"priority": "p2", "component": "rules", "suite": "regression"},
            "test_kind": "ui",
            "deployment_type": "both",
            "preconditions": ["A rule exists"],
            "steps": ["Open the rule", "Set the rule name", "Save the rule"],
            "expected_outcome": "The rule is exported",
        }
    )
    return base.model_copy(update=extra)


def test_model_cache_saves_and_reloads(built: tuple[SuiteModel, Settings, object]) -> None:
    model, settings, index = built
    path = model_path(index, settings)  # type: ignore[arg-type]
    assert path.is_file()
    again = load_model(path)
    assert again is not None
    assert len(again.members) == len(model.members) and len(again.edges) == len(model.edges)
    assert {c.bases for c in again.classes} == {c.bases for c in model.classes}
    assert load_model(path, "another source") is None
    save_model(model, path.with_name("other.sqlite"))
    assert load_model(path.with_name("other.sqlite")) is not None


def test_describe_says_what_a_member_does(built: tuple[SuiteModel, Settings, object]) -> None:
    model, _, _ = built
    facts = Facts.of(model)
    assert facts.describe("pages.rules.EditorPage.save") == (
        'save(wait=True): method; "Save the rule."'
    )
    assert facts.describe("pages.rules.RulesPage.open") == (
        "open(name): method; calls EditorPage.save"
    )
    assert facts.describe("pages.rules.RulesPage.editor").startswith(
        "editor: leads to a page object; leads to EditorPage"
    )
    assert "settable field" in facts.describe("pages.rules.EditorPage.name")
    assert "sets UsersList._filter" in facts.describe("pages.lists.UsersList.clear")
    assert facts.describe("nowhere.Nothing.x") == ""


def test_places_from_self_and_short_lists(built: tuple[SuiteModel, Settings, object]) -> None:
    model, _, _ = built
    graph = Graph.of(model)
    starts = start_classes(model, graph, ["BaseTest"])
    assert starts == ["framework.base.BaseTest"]
    found = places(graph, starts, ["nav"], "open the rule editor", 60, 4)
    chains = {p.chain: p.cls for p in found}
    assert found[0].chain == "self"
    assert chains["self.nav.rules"] == "pages.rules.RulesPage"
    assert chains["self.nav.rules.editor"] == "pages.rules.EditorPage"
    assert chains["self.client"] == "framework.api.ApiClient"
    assert [p.label for p in found] == [f"G{n}" for n in range(1, len(found) + 1)]
    # no start class: from the roots
    rooted = places(graph, [], ["nav"], "", 60, 4)
    assert rooted and all(p.chain.startswith("self.nav") for p in rooted)
    facts = Facts.of(model, graph)
    listed = short_list(graph, facts, "pages.rules.EditorPage", "save", "Save the rule", 3)
    assert listed[0] == "pages.rules.EditorPage.save" and len(listed) == 3
    assert short_list(graph, facts, "pages.lists.UsersList", "x", "", 10) == [
        "pages.lists.UsersList.clear",
        "pages.lists.UsersList.filter",
        "pages.lists.UsersList.search",
    ]  # own and inherited, private left out, the subclass's own first


def _route(places_text: str, label_of: dict[str, str]) -> str:
    return json.dumps(
        {
            "lines": [
                {"line": "P1", "calls": []},
                {"line": "S1", "calls": [{"place": label_of["self.nav.rules"], "guess": "open"}]},
                {
                    "line": "S2",
                    "calls": [{"place": label_of["self.nav.rules.editor"], "guess": "rule_name"}],
                },
                {
                    "line": "S3",
                    "calls": [{"place": label_of["self.nav.rules.editor"], "guess": "save"}],
                },
                {"line": "E", "calls": [{"place": "NONE", "guess": "export_rules"}]},
                {"line": "S9", "calls": []},
            ]
        }
    )


def test_pick_members_end_to_end(built: tuple[SuiteModel, Settings, object]) -> None:
    model, settings, _ = built
    graph = Graph.of(model)
    draft = _draft()
    found = places(
        graph, start_classes(model, graph, ["BaseTest"]), ["nav"],
        " ".join([draft.intent, *draft.steps]), 60, 4,
    )  # fmt: skip
    label_of = {p.chain: p.label for p in found}
    facts = Facts.of(model, graph)
    editor = short_list(graph, facts, "pages.rules.EditorPage", "save", "Save the rule", 10)
    rules = short_list(graph, facts, "pages.rules.RulesPage", "open", "Open the rule", 10)
    name_list = short_list(
        graph, facts, "pages.rules.EditorPage", "rule_name", "Set the rule name", 10
    )
    label = {m: chr(ord("a") + i) for i, m in enumerate(rules)}
    label_n = {m: chr(ord("a") + i) for i, m in enumerate(name_list)}
    label_e = {m: chr(ord("a") + i) for i, m in enumerate(editor)}
    first = json.dumps(
        {
            "picks": [
                {"slot": "S1.1", "choice": label["pages.rules.RulesPage.open"]},
                {"slot": "S2.1", "choice": "z"},  # not shown: asked again
                {"slot": "S3.1", "choice": label_e["pages.rules.EditorPage.save"]},
            ]
        }
    )
    assert label_n  # the re-ask shuffles; answer by finding the name's label in the prompt
    client = FakeLLMClient([_route("", label_of), first, "{}"])

    # the third reply is replaced once the re-ask's prompt is known
    def complete(request):  # type: ignore[no-untyped-def]
        n = len(client.requests)
        if n == 2:
            text = request.messages[1].content
            block = text.split("S2.1 (", 1)[1]
            lab = next(
                ln.strip()[0]
                for ln in block.splitlines()[1:]
                if ln.strip().startswith(tuple("abcdefghij"))
                and ln.split(". ", 1)[1].startswith("name:")
            )
            client._responses = [json.dumps({"picks": [{"slot": "S2.1", "choice": lab}]})]
        return FakeLLMClient.complete(client, request)

    client.complete = complete  # type: ignore[method-assign]
    result = pick_members(draft, model, settings, client, ["BaseTest"])
    assert [(p.line, p.chain, p.kind) for p in result.picked] == [
        ("S1", "self.nav.rules.open", "method"),
        ("S2", "self.nav.rules.editor.name", "settable"),
        ("S3", "self.nav.rules.editor.save", "method"),
    ]
    assert [(g.line, g.place, g.guess) for g in result.gaps] == [("E", "", "export_rules")]
    assert result.no_call == ["P1"]
    assert result.invalid == 2  # S9 isn't a draft line; "z" wasn't shown
    assert result.reasked == 1 and result.llm_calls == 3
    text = result.render({"E": "The rule is exported"})
    assert "- S2: `self.nav.rules.editor.name` (assign or read)" in text
    assert "- E: The rule is exported (looked for `export_rules`)" in text
    # every pick in the record names a member the model has
    names = {f"{m.owner}.{m.name}" for m in model.members}
    assert all(p["member"] in names for p in result.record()["picked"])  # type: ignore[index]
    shown = result.record()["shown"]
    assert shown and all(s["candidates"] and s["list_size"] for s in shown)  # type: ignore[index]


def test_unanswered_calls_become_gaps_within_the_budget(
    built: tuple[SuiteModel, Settings, object],
) -> None:
    model, settings, _ = built
    graph = Graph.of(model)
    label_of = {
        p.chain: p.label
        for p in places(graph, start_classes(model, graph, ["BaseTest"]), ["nav"], "", 60, 4)
    }
    route = json.dumps(
        {
            "lines": [
                {
                    "line": "S3",
                    "calls": [{"place": label_of["self.nav.rules.editor"], "guess": "save"}],
                }
            ]
        }
    )
    capped = settings.model_copy(deep=True)
    capped.generate.picker.max_reasks = 1
    client = FakeLLMClient([route, '{"picks": []}', '{"picks": []}'])
    result = pick_members(_draft(), model, capped, client, ["BaseTest"])
    assert result.picked == [] and [g.line for g in result.gaps] == ["S3"]
    assert client.remaining == 0 and result.llm_calls == 3


def test_starts_from_the_area_and_the_template(built: tuple[SuiteModel, Settings, object]) -> None:
    model, _, _ = built
    test_id = next(t.id for t in model.tests if t.name == "test_lists")
    area = DraftArea(folder="tests", base_class="BaseTest", confirmed=True)
    assert picker_starts(_draft(area=area), model, test_id) == [
        "BaseTest",
        "tests.test_rules.TestRules",
    ]
    assert picker_starts(_draft(), model, None) == []
    assert PickerResult().render({}) == ""


def test_eval_hook_writes_the_record_and_the_writer_text(
    built: tuple[SuiteModel, Settings, object], tmp_path: Path
) -> None:
    from ticket2test.eval.generation import _run_picker
    from ticket2test.models.retrieval import RetrievalResult

    model, settings, index = built
    graph = Graph.of(model)
    label_of = {
        p.chain: p.label
        for p in places(graph, start_classes(model, graph, ["BaseTest"]), ["nav"], "", 60, 4)
    }
    route = {
        "lines": [{"line": "S1", "calls": [{"place": label_of["self.nav.rules"], "guess": "open"}]}]
    }
    client = FakeLLMClient(
        [json.dumps(route), json.dumps({"picks": [{"slot": "S1.1", "choice": "a"}]})]
    )
    area = DraftArea(folder="tests", base_class="BaseTest", confirmed=True)
    text, calls = _run_picker(
        _draft(area=area), RetrievalResult.model_construct(templates=[]), index,  # type: ignore[arg-type]
        settings, client, tmp_path, "p1",
    )  # fmt: skip
    assert calls == 2 and "- S1: `self.nav.rules.open` (call)" in text
    record = json.loads((tmp_path / "p1" / "picker.json").read_text(encoding="utf-8"))
    assert record["picked"][0]["member"] == "pages.rules.RulesPage.open"
