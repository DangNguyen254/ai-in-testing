"""The per-step picker (plan step 5): places from self, short lists of real members, the two
calls with the fake model, code checks, the re-ask, and the text the writer gets."""

from __future__ import annotations

import json
import re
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
            },
            # hard gaps here; test_branches_more_and_soft_gaps turns soft gaps on (the default
            # since 2026-11-25)
            "generate": {"picker": {"soft_gaps": False}},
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


def _scripted(
    route: dict[str, tuple[str, str]],
    picks: dict[str, str],
    pages: dict[str, str] | None = None,
) -> FakeLLMClient:
    """A fake model answering from what each prompt shows: the route sends each line to the
    branch with the given title (or NONE) and guess; the pick chooses, per slot, the candidate
    whose description starts with the given text, MORE while ``"MORE:<text>"`` isn't shown,
    else NONE."""
    from ticket2test.llm.base import LLMRequest, LLMResponse

    class Scripted(FakeLLMClient):
        def complete(self, request: LLMRequest) -> LLMResponse:
            text = request.messages[1].content
            if "<pages>" in text:  # the page step: choose by class name, else NONE
                choices = []
                current = None
                for ln in text.splitlines():
                    head = re.match(r"^([A-Z]\d*\.\d+) \(", ln)
                    if head:
                        current = head.group(1)
                        choices.append({"slot": current, "page": "NONE"})
                    elif current and ln.startswith("  "):
                        lab, rest = ln.strip().split(". ", 1)
                        if rest.startswith((pages or {}).get(current, "?") + " ("):
                            choices[-1]["page"] = lab
                self._responses = [json.dumps({"choices": choices})]
                return super().complete(request)
            if "<places>" in text:
                labels = {
                    m.group(2): m.group(1)
                    for m in re.finditer(r"^(B\d+)\. (.*?) \(\d+ places\)", text, re.M)
                }
                lines = [
                    {"line": line, "calls": [{"place": labels.get(title, "NONE"), "guess": g}]}
                    for line, (title, g) in route.items()
                ]
                self._responses = [json.dumps({"lines": lines})]
            else:
                rows: dict[str, list[str]] = {}
                current = None
                for ln in text.splitlines():
                    head = re.match(r"^([A-Z]\d*\.\d+) \(", ln)
                    if head:
                        current = head.group(1)
                        rows[current] = []
                    elif current and ln.startswith("  "):
                        rows[current].append(ln.strip())
                    else:
                        current = None
                out = []
                for slot, found in rows.items():
                    want = picks[slot]
                    more, want = want.startswith("MORE:"), want.removeprefix("MORE:")
                    choice = next(
                        (
                            r.split(". ", 1)[0]
                            for r in found
                            if r.split(". ", 1)[1].split(": ", 1)[-1].startswith(want)
                            or r.split(". ", 1)[1].startswith(want)
                        ),
                        "MORE" if more else "NONE",
                    )
                    out.append({"slot": slot, "choice": choice})
                self._responses = [json.dumps({"picks": out})]
            return super().complete(request)

    return Scripted(["{}"])


def test_branches_more_and_soft_gaps(built: tuple[SuiteModel, Settings, object]) -> None:
    """2026-11-21 switches: with one place listed, the rest come as branches (nothing cut
    unseen) and a branch's list spans its places; a slot may ask once for its next
    candidates; a gap lets the writer use a member of its own."""
    model, settings, _ = built
    s = settings.model_copy(deep=True)
    cfg = s.generate.picker
    cfg.max_places, cfg.short_list = 1, 2
    cfg.branches = cfg.soft_gaps = True
    cfg.more_rounds = 1
    client = _scripted(
        {"S1": ("self.nav.rules", "open"), "S3": ("self.nav.rules", "save"), "E": ("", "x")},
        {"S1.1": "open(", "S3.1": "MORE:nothing_like_this("},
    )
    result = pick_members(_draft(), model, s, client, ["BaseTest"])
    assert [(p.line, p.chain) for p in result.picked] == [("S1", "self.nav.rules.open")]
    assert sorted(g.line for g in result.gaps) == ["E", "S3"]  # S3: MORE once, then NONE
    assert result.more == 1 and result.llm_calls == 3
    route_prompt = client.requests[0].messages[1].content
    assert "G1. self (" in route_prompt and "\nG2." not in route_prompt
    assert "self.nav.rules (2 places)" in route_prompt  # rules and its editor, not cut
    shown = result.record()["shown"]
    s3 = [x for x in shown if x["slot"] == "S3.1"]  # type: ignore[index]
    assert len(s3) == 2 and s3[0]["candidates"] != s3[1]["candidates"]  # the next two
    assert {c for x in s3 for c in x["on"]} == {  # type: ignore[union-attr]
        "self.nav.rules", "self.nav.rules.editor"
    }  # fmt: skip
    text = result.render({"E": "The rule is exported", "S3": "Save the rule"})
    assert "Use a member from the context" in text and "NEEDS placeholder" in text


def test_pages_no_chain_reaches_are_offered_as_made_by_the_class(
    built: tuple[SuiteModel, Settings, object],
) -> None:
    """A test class that makes its pages in its own setup: no chain from ``self`` reaches
    them, so they come as one branch, and a pick there tells the writer to create the page."""
    model, settings, _ = built
    s = settings.model_copy(deep=True)
    s.generate.picker.made_pages = True
    client = _scripted({"S1": ("pages the test class creates itself", "open")}, {"S1.1": "open("})
    result = pick_members(_draft(), model, s, client, ["Typed"])  # reaches no page
    [p] = result.picked
    assert (p.chain, p.made) == ("RulesPage.open", "RulesPage()")
    text = result.render({})
    assert "the test class creates itself" in text and "self.<name> = RulesPage()" in text


def test_two_level_route_picks_the_page_within_a_branch(
    built: tuple[SuiteModel, Settings, object],
) -> None:
    """A call routed to a branch gets a second route step: the branch's pages, the model picks
    one, and that page's own short list follows (not one list across every page)."""
    model, settings, _ = built
    s = settings.model_copy(deep=True)
    cfg = s.generate.picker
    cfg.max_places, cfg.branches, cfg.two_level = 1, True, True
    client = _scripted(
        {"S3": ("self.nav.rules", "save"), "E": ("self.nav.rules", "export")},
        {"S3.1": "save("},
        {"S3.1": "EditorPage", "E.1": "Nothing"},
    )
    result = pick_members(_draft(), model, s, client, ["BaseTest"])
    assert [(p.line, p.chain) for p in result.picked] == [("S3", "self.nav.rules.editor.save")]
    assert [(g.line, g.place) for g in result.gaps] == [("E", "self.nav.rules")]  # page NONE
    assert result.llm_calls == 3  # route, page, pick
    s3 = next(x for x in result.pages if x["slot"] == "S3.1")
    assert s3["chosen"] == "pages.rules.EditorPage"
    assert set(s3["offered"]) == {"pages.rules.RulesPage", "pages.rules.EditorPage"}  # type: ignore[arg-type]
    shown = next(x for x in result.shown if x["slot"] == "S3.1")
    assert set(shown["on"]) == {"self.nav.rules.editor"}  # type: ignore[arg-type]


def test_two_level_route_into_the_pages_the_class_creates(
    built: tuple[SuiteModel, Settings, object],
) -> None:
    model, settings, _ = built
    s = settings.model_copy(deep=True)
    s.generate.picker.made_pages = s.generate.picker.two_level = True
    client = _scripted(
        {"S1": ("pages the test class creates itself", "open")},
        {"S1.1": "open("},
        {"S1.1": "RulesPage"},
    )
    result = pick_members(_draft(), model, s, client, ["Typed"])
    [p] = result.picked
    assert (p.chain, p.made) == ("RulesPage.open", "RulesPage()")
    page_prompt = client.requests[1].messages[1].content
    assert "RulesPage (created by the test class)" in page_prompt


OUTSIDE_FILES = {
    "framework/__init__.py": "",
    "framework/base.py": (
        "import outside_lib\n\n\n"
        "class Browser:\n"
        "    def __getattr__(self, name):\n"
        "        return getattr(outside_lib.Browser(), name)\n\n"
        "    def close(self):\n"
        "        pass\n\n\n"
        "class BaseTest:\n"
        "    def setup(self):\n"
        "        self.driver = outside_lib.Driver()\n"
        "        self.browser = Browser()\n"
    ),
    "tests/__init__.py": "",
    "tests/test_a.py": (
        "from framework.base import BaseTest\n\n\n"
        "class TestA(BaseTest):\n"
        "    def test_one(self):\n"
        "        self.driver.refresh()\n"
        "        self.driver.get('x')\n\n"
        "    def test_two(self):\n"
        "        self.driver.refresh()\n"
        "        self.driver.refresh()\n"
        "        self.browser.back()\n"
        "        self.browser.close()\n"
    ),
}


def test_an_attribute_typed_outside_the_suite_gets_members_from_its_usage(
    tmp_path: Path,
) -> None:
    """2026-11-22: R1's unresolved real misses go through one attribute whose type is outside
    the repo; the suite's own calls on it give it members, the most used ranked first."""
    root = tmp_path / "repo"
    for path, text in OUTSIDE_FILES.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text, encoding="utf-8")
    settings = Settings.model_validate(
        {"paths": {"cache_dir": str(tmp_path / "cache"), "prompts_dir": str(PROJECT / "prompts")}}
    )
    index = update_index(root, settings)[0]
    assert index is not None
    model = model_for(index, settings)
    graph = Graph.of(model)
    starts = start_classes(model, graph, ["BaseTest"])
    assert "self.driver" not in {p.chain for p in places(graph, starts, [], "", 60, 4)}

    from ticket2test.generate.picker import outside_members

    facts = Facts.of(model, graph)
    weight = outside_members(model, graph, facts, starts, 1)
    stand_in = "outside.framework.base.BaseTest.driver"
    assert graph.own[stand_in] == ["get", "refresh"]
    assert {k: v for k, v in weight.items() if k.startswith(stand_in)} == {
        f"{stand_in}.refresh": 1.0,
        f"{stand_in}.get": 1 / 3,
    }
    assert "called 3 times in the suite on self.driver" in facts.describe(f"{stand_in}.refresh")
    assert {p.chain: p.cls for p in places(graph, starts, [], "", 60, 4)}["self.driver"] == stand_in

    s = settings.model_copy(deep=True)
    s.generate.picker.outside_members = True
    # the route sees self.driver as a place; send the line there by its label
    from ticket2test.llm.base import LLMRequest, LLMResponse

    class Route(FakeLLMClient):
        def complete(self, request: LLMRequest) -> LLMResponse:
            text = request.messages[1].content
            if "<places>" in text:
                label = re.search(r"^(G\d+)\. self\.driver ", text, re.M)
                assert label is not None, text
                self._responses = [
                    json.dumps(
                        {
                            "lines": [
                                {
                                    "line": "S1",
                                    "calls": [{"place": label.group(1), "guess": "reload"}],
                                }
                            ]
                        }
                    )
                ]
            else:
                rows = [ln.strip() for ln in text.splitlines() if ln.startswith("  ")]
                assert rows[0].startswith("a. refresh"), rows  # the most used first
                self._responses = [json.dumps({"picks": [{"slot": "S1.1", "choice": "a"}]})]
            return super().complete(request)

    result = pick_members(_draft(), model, s, Route(["{}"]), ["BaseTest"])
    assert [(p.line, p.chain, p.kind) for p in result.picked] == [
        ("S1", "self.driver.refresh", "method")
    ]
    assert result.outside == 3 and result.record()["outside"] == 3


def test_a_wrapper_passing_calls_on_gets_the_members_the_suite_calls_through_it(
    tmp_path: Path,
) -> None:
    root = tmp_path / "repo"
    for path, text in OUTSIDE_FILES.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text, encoding="utf-8")
    settings = Settings.model_validate({"paths": {"cache_dir": str(tmp_path / "cache")}})
    index = update_index(root, settings)[0]
    assert index is not None
    model = model_for(index, settings)
    graph = Graph.of(model)
    facts = Facts.of(model, graph)
    from ticket2test.generate.picker import outside_members

    weight = outside_members(model, graph, facts, [], 1)
    assert "framework.base.Browser.back" in weight  # used through it, not defined on it
    assert "framework.base.Browser.close" not in weight  # defined: nothing to add
    assert "back" in graph.own["framework.base.Browser"]
    assert "not defined on this class" in facts.describe("framework.base.Browser.back")


def test_a_none_answer_gets_a_list_ranked_by_co_use_with_the_picks(
    built: tuple[SuiteModel, Settings, object],
) -> None:
    """2026-11-23: a slot answered NONE gets one more list, of the members the suite's tests
    call together with the members already picked; a pick there replaces the gap."""
    from ticket2test.generate.picker import couse_ranked
    from ticket2test.llm.base import LLMRequest, LLMResponse

    model, settings, _ = built
    s = settings.model_copy(deep=True)
    s.generate.picker.short_list = 2
    s.generate.picker.couse_round = True

    class Scripted(FakeLLMClient):
        def complete(self, request: LLMRequest) -> LLMResponse:
            text = request.messages[1].content
            if "<places>" in text:
                label = {
                    m.group(2): m.group(1) for m in re.finditer(r"^(G\d+)\. (\S+) ", text, re.M)
                }
                calls = {
                    "S1": [{"place": label["self.nav.rules"], "guess": "open"}],
                    "S3": [{"place": label["self.nav.rules.editor"], "guess": "zzz"}],
                }
                out = [{"line": ln, "calls": c} for ln, c in calls.items()]
                self._responses = [json.dumps({"lines": out})]
            else:
                picks = []
                for slot, want in (("S1.1", "open("), ("S3.1", "save(")):
                    block = text.split(f"{slot} (", 1)
                    if len(block) < 2:
                        continue
                    rows = [r.strip() for r in block[1].splitlines()[1:] if r.startswith("  ")]
                    lab = next(
                        (r.split(". ", 1)[0] for r in rows if r.split(". ", 1)[1].startswith(want)),
                        "NONE",
                    )
                    picks.append({"slot": slot, "choice": lab})
                self._responses = [json.dumps({"picks": picks})]
            return super().complete(request)

    draft = _draft(steps=["Open the rule", "Set the rule name", "Finish the edit"])
    result = pick_members(draft, model, s, Scripted(["{}"]), ["BaseTest"])
    assert [(p.line, p.chain) for p in result.picked] == [
        ("S1", "self.nav.rules.open"),
        ("S3", "self.nav.rules.editor.save"),
    ]
    assert result.gaps == [] and result.couse == 1 and result.couse_picked == 1
    assert result.llm_calls == 3  # route, pick, the co-use round
    first, again = [x for x in result.shown if x["slot"] == "S3.1"]
    assert "pages.rules.EditorPage.save" not in first["candidates"]  # type: ignore[operator]
    assert again["candidates"] == ["pages.rules.EditorPage.save"] and again["round"] == "couse"
    # nothing co-used with nothing picked
    assert couse_ranked(model, (), set(), set(), 10) == ()


def test_the_model_cache_key_follows_the_files_not_the_index_time(tmp_path: Path) -> None:
    """2026-11-23: the eval updated each copy's index every run, which stamps a new time, so
    the suite model was rebuilt every run (about 12 minutes on the real suite)."""
    from ticket2test.suitemodel.cache import model_source

    root = tmp_path / "repo"
    for path, text in OUTSIDE_FILES.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text, encoding="utf-8")
    settings = Settings.model_validate({"paths": {"cache_dir": str(tmp_path / "cache")}})
    first = update_index(root, settings)[0]
    again = update_index(root, settings)[0]
    assert first is not None and again is not None
    assert model_source(first) == model_source(again)
    (root / "tests/test_a.py").write_text(OUTSIDE_FILES["tests/test_a.py"] + "\n# changed\n")
    changed = update_index(root, settings)[0]
    assert changed is not None and model_source(changed) != model_source(first)


def test_a_model_saved_under_the_old_key_is_reused_when_it_still_matches(tmp_path: Path) -> None:
    from ticket2test.suitemodel import cache
    from ticket2test.suitemodel.store import load_model, save_model

    root = tmp_path / "repo"
    for path, text in OUTSIDE_FILES.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text, encoding="utf-8")
    settings = Settings.model_validate({"paths": {"cache_dir": str(tmp_path / "cache")}})
    index = update_index(root, settings)[0]
    assert index is not None
    model = cache.model_for(index, settings)
    path = cache.model_path(index, settings)
    save_model(model, path, "old-key")  # as saved before 2026-11-23
    built = []
    real_build = cache.build_suite_model
    cache.build_suite_model = lambda *a: built.append(1) or real_build(*a)  # type: ignore[assignment]
    try:
        again = cache.model_for(index, settings)
        assert not built and len(again.members) == len(model.members)  # reused, not rebuilt
        assert load_model(path, cache.model_source(index)) is not None  # re-saved, new key
        (root / "framework/base.py").write_text(
            OUTSIDE_FILES["framework/base.py"] + "\n\nclass Extra:\n    pass\n"
        )
        changed = update_index(root, settings)[0]
        assert changed is not None
        save_model(model, cache.model_path(changed, settings), "old-key")
        cache.model_for(changed, settings)
        assert built  # a class more: the old model doesn't match, built again
    finally:
        cache.build_suite_model = real_build  # type: ignore[assignment]


def test_new_area_only_picks_only_where_the_area_folder_has_no_tests(
    built: tuple[SuiteModel, Settings, object],
) -> None:
    """picker.new_area_only (2026-11-24): the picker runs only for a confirmed area whose
    folder holds no test; an unconfirmed area counts as having tests (the picker stays out)."""
    from ticket2test.eval.generation import area_has_tests

    _, _, index = built
    with_tests = DraftArea(folder="tests", base_class="BaseTest", confirmed=True)
    empty = DraftArea(folder="tests/brand_new", base_class="BaseTest", confirmed=True)
    guessed = DraftArea(folder="tests/brand_new", base_class="BaseTest", confirmed=False)
    assert area_has_tests(_draft(area=with_tests), index)  # type: ignore[arg-type]
    assert not area_has_tests(_draft(area=empty), index)  # type: ignore[arg-type]
    assert area_has_tests(_draft(area=guessed), index)  # type: ignore[arg-type]
    assert area_has_tests(_draft(), index)  # type: ignore[arg-type]


def test_a_test_in_a_subfolder_does_not_make_the_area_non_empty() -> None:
    """The area's own folder decides; a subfolder is another area (the pilot, 2026-11-24)."""
    from types import SimpleNamespace

    from ticket2test.eval.generation import area_has_tests

    index = SimpleNamespace(chunks=[SimpleNamespace(kind="test", file_path="tests/sub/test_x.py")])
    area = DraftArea(folder="tests", base_class="BaseTest", confirmed=True)
    assert not area_has_tests(_draft(area=area), index)  # type: ignore[arg-type]
    sub = DraftArea(folder="tests/sub/", base_class="BaseTest", confirmed=True)
    assert area_has_tests(_draft(area=sub), index)  # type: ignore[arg-type]


def test_given_pages_come_first_by_chain_or_as_made(
    built: tuple[SuiteModel, Settings, object],
) -> None:
    """eval.oracle_pages: a given class no chain reaches is offered as a page the test class
    creates; one a chain reaches is offered by its chain; both before the ranked places."""
    model, settings, _ = built
    call = {"place": "G1", "guess": "export_all"}
    route = json.dumps({"lines": [{"line": "S1", "calls": [call]}]})
    client = FakeLLMClient([route, json.dumps({"picks": [{"slot": "S1.1", "choice": "a"}]})])
    given = ["pages.lists.GroupsList", "pages.rules.RulesPage"]
    result = pick_members(_draft(), model, settings, client, ["BaseTest"], given)
    places_text = client.requests[0].messages[1].content
    assert "G1. GroupsList (created by the test class itself):" in places_text
    assert "G2. self.nav.rules (RulesPage):" in places_text
    [p] = result.picked
    assert (p.chain, p.made) == ("GroupsList.export_all", "GroupsList()")
    assert result.record()["given"] == given
