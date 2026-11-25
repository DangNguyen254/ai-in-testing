"""The suite model (plan 9.3, phases 1-2): member kinds and resolved call / write edges."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from ticket2test.config import Settings
from ticket2test.index.indexer import update_index
from ticket2test.suitemodel.build import Edge, SuiteModel, build_suite_model, measures
from ticket2test.suitemodel.store import save_model

FILES = {
    "pages/__init__.py": "",
    "pages/rules.py": (
        "class EditorPage:\n"
        "    def __init__(self):\n"
        "        self.title = None\n"
        "\n"
        "    @property\n"
        "    def name(self):\n"
        '        """The rule name field."""\n'
        "        return ''\n"
        "\n"
        "    @name.setter\n"
        "    def name(self, value):\n"
        "        pass\n"
        "\n"
        "    @property\n"
        "    def count(self):\n"
        "        return 0\n"
        "\n"
        "    def save(self, wait=True):\n"
        '        """Save the rule."""\n'
        "        pass\n"
        "\n"
        "\n"
        "class RulesPage:\n"
        "    @property\n"
        "    def editor(self) -> EditorPage:\n"
        "        return EditorPage()\n"
        "\n"
        "    def open(self, name):\n"
        "        self.editor.save()\n"
    ),
    "pages/lists.py": (
        "class ListBase:\n"
        "    def search(self, text):\n        pass\n\n\n"
        "class UsersList(ListBase):\n"
        "    def search(self, text):\n        pass\n\n"
        "    def clear(self):\n        self._filter = None\n\n"
        "    @property\n    def filter(self):\n        return self._filter\n\n"
        "    @filter.setter\n    def filter(self, value):\n        self._filter = value\n\n\n"
        "class GroupsList(ListBase):\n"
        "    def search(self, text):\n        pass\n\n"
        "    def export_all(self):\n"
        '        """Export every group as a file."""\n        pass\n'
    ),
    "framework/__init__.py": "",
    "framework/store.py": "class Store:\n    def reset(self):\n        pass\n\n\nSTORE = Store()\n",
    "framework/helpers.py": (
        "import requests\n\nfrom framework.store import STORE\n\n\n"
        "def seed(name):\n    STORE.reset()\n    requests.get(name)\n"
    ),
    "framework/api.py": (
        "class ApiClient:\n"
        "    def list(self):\n        pass\n\n"
        "    def create(self):\n        pass\n\n"
        "    def delete(self):\n        pass\n\n\n"
        "class Other:\n    def list(self):\n        pass\n\n\n"
        "class Reads:\n    def fetch(self):\n        pass\n\n\n"
        "class Writes:\n    def push(self):\n        pass\n\n"
        "    def drop(self):\n        pass\n\n\n"
        "class ServiceA(Reads, Writes):\n    pass\n\n\n"
        "class ServiceB(Reads, Writes):\n    pass\n"
    ),
    "framework/base.py": (
        "from framework.api import ApiClient\n"
        "from pages.rules import RulesPage\n\n\n"
        "class Nav:\n    @property\n"
        "    def rules(self) -> RulesPage:\n        return RulesPage()\n\n\n"
        "class Typed:\n    client: ApiClient\n\n\n"
        "class BaseTest(Typed):\n"
        "    def setup(self, api, client):\n"
        "        self.api = api\n"
        "        self.client = client\n"
        "        self.svc = None\n\n"
        "    @property\n    def nav(self) -> Nav:\n        return Nav()\n"
    ),
    "tests/__init__.py": "",
    "tests/test_rules.py": (
        "from framework.base import BaseTest\n"
        "from framework.helpers import seed\n"
        "from pages.lists import UsersList\n"
        "from pages.rules import RulesPage\n"
        "\n"
        "\n"
        "class TestRules(BaseTest):\n"
        "    def test_rules_add(self):\n"
        "        seed('x')\n"
        "        self.nav.rules.open('x')\n"
        "        editor = self.nav.rules.editor\n"
        "        editor.name = 'new'\n"
        "        editor.save()\n"
        "        page = RulesPage()\n"
        "        page.open('y')\n"
        "        self.nav.rules.nothing_here()\n"
        "        self.check.assertEqual(editor.count, 1)\n"
        "\n"
        "    def test_rules_api(self):\n"
        "        self.client.create()\n"
        "        self.api.list()\n"
        "        self.api.create()\n"
        "        self.api.delete()\n"
        "        self.api.made_at_run_time()\n"
        "        self.svc.fetch()\n"
        "        self.svc.push()\n"
        "        self.svc.drop()\n"
        "\n"
        "    def test_lists(self):\n"
        "        users = UsersList()\n"
        "        users.search('a')\n"
        "        users.clear()\n"
        "\n"
        "    def _save_rule(self, name):\n"
        "        self.nav.rules.open(name)\n"
        "        self.nav.rules.editor.save()\n"
    ),
}


@pytest.fixture(scope="module")
def model(tmp_path_factory: pytest.TempPathFactory) -> SuiteModel:
    root = tmp_path_factory.mktemp("repo")
    for path, text in FILES.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text, encoding="utf-8")
    settings = Settings.model_validate(
        {"paths": {"cache_dir": str(tmp_path_factory.mktemp("cache"))}}
    )
    index = update_index(root, settings)[0]
    assert index is not None
    return build_suite_model(index, settings)


def _test_edges(model: SuiteModel) -> dict[str, Edge]:
    return {e.text: e for e in model.edges if e.source_kind == "test"}


def test_member_kinds(model: SuiteModel) -> None:
    kinds = {(m.owner.rsplit(".", 1)[-1], m.name): m for m in model.members}
    assert kinds[("EditorPage", "name")].kind == "settable"
    assert kinds[("EditorPage", "name")].doc == "The rule name field."
    assert kinds[("EditorPage", "count")].kind == "property"
    assert kinds[("EditorPage", "title")].kind == "field"
    assert kinds[("EditorPage", "save")].kind == "method"
    assert kinds[("EditorPage", "save")].signature == "(self, wait=True)"
    assert kinds[("RulesPage", "editor")].type == "pages.rules.EditorPage"


def test_test_call_sites_resolve_through_chains_locals_and_imports(model: SuiteModel) -> None:
    edges = _test_edges(model)
    assert edges["seed"].target == "framework.helpers.seed"
    assert edges["seed"].how == "module"
    assert edges["self.nav.rules.open"].target == "pages.rules.RulesPage.open"
    assert edges["self.nav.rules.open"].how == "self"
    assert edges["editor.save"].target == "pages.rules.EditorPage.save"
    assert edges["editor.save"].how == "local"
    assert edges["editor.name"].kind == "writes"
    assert edges["editor.name"].target == "pages.rules.EditorPage.name"
    assert edges["page.open"].target == "pages.rules.RulesPage.open"
    assert edges["RulesPage"].target == "pages.rules.RulesPage"  # the class built
    missing = edges["self.nav.rules.nothing_here"]
    assert not missing.resolved and missing.reason == "missing"
    assert not any(t.startswith("self.check") for t in edges)  # the assertion object


def test_helper_sites_module_objects_and_external(model: SuiteModel) -> None:
    sites = {e.text: e for e in model.edges if e.source == "framework.helpers.seed"}
    assert sites["STORE.reset"].target == "framework.store.Store.reset"
    assert sites["requests.get"].reason == "external"
    inside = {e.text: e for e in model.edges if e.source == "pages.rules.RulesPage.open"}
    assert inside["self.editor.save"].target == "pages.rules.EditorPage.save"


def test_a_test_class_helper_records_its_calls(model: SuiteModel) -> None:
    """2026-11-25: a test class's own helper is part of the graph like any method; its test
    methods are not added twice (they come in as tests)."""
    inside = {e.text: e for e in model.edges if e.source == "tests.test_rules.TestRules._save_rule"}
    assert inside["self.nav.rules.open"].target == "pages.rules.RulesPage.open"
    assert inside["self.nav.rules.editor.save"].target == "pages.rules.EditorPage.save"
    assert all(e.source_kind == "method" for e in inside.values())
    assert not any(
        e.source == "tests.test_rules.TestRules.test_rules_add" for e in model.edges
    )  # a test method: its edges carry the test's chunk id, not the method's name


def test_inherits_and_measures(model: SuiteModel) -> None:
    assert any(
        e.kind == "inherits" and e.source == "tests.test_rules.TestRules"
        and e.target == "framework.base.BaseTest"
        for e in model.edges
    )  # fmt: skip
    counts = measures(model)
    assert counts["sites in tests"]["calls self resolved"] == 8
    assert counts["sites in tests"]["calls self missing"] == 2  # nothing_here, made_at_run_time
    assert counts["members"]["settable"] == 2


def test_saved_to_sqlite(model: SuiteModel, tmp_path: Path) -> None:
    path = save_model(model, tmp_path / "suite.sqlite")
    with sqlite3.connect(path) as db:
        resolved = db.execute(
            "SELECT count(*) FROM edges WHERE source_kind = 'test' AND resolved = 1"
        ).fetchone()[0]
        kinds = dict(db.execute("SELECT kind, count(*) FROM members GROUP BY kind").fetchall())
    db.close()
    assert resolved == sum(e.resolved for e in model.edges if e.source_kind == "test")
    assert kinds["settable"] == 2


def test_typing_from_a_base_definition_and_from_usage(model: SuiteModel) -> None:
    edges = _test_edges(model)
    # BaseTest sets ``client`` from a parameter; ``Typed`` annotates it
    assert edges["self.client.create"].target == "framework.api.ApiClient.create"
    # ``api`` is typed nowhere: the only class (topmost) covering list, create, delete
    assert edges["self.api.delete"].target == "framework.api.ApiClient.delete"
    assert edges["self.api.list"].target == "framework.api.ApiClient.list"
    # ``svc``: two sibling classes cover what is called; both reach the same definitions
    assert edges["self.svc.fetch"].target == "framework.api.Reads.fetch"
    assert edges["self.svc.drop"].target == "framework.api.Writes.drop"


def test_navigation_edges_and_reach(model: SuiteModel) -> None:
    from ticket2test.suitemodel.query import Graph, navigation_measures, root_entries

    graph = Graph.of(model)
    assert graph.leads["framework.base.BaseTest.nav"] == {"framework.base.Nav"}
    assert graph.leads["pages.rules.RulesPage.editor"] == {"pages.rules.EditorPage"}
    assert graph.leads["framework.base.BaseTest.api"] == {"framework.api.ApiClient"}  # usage
    reached = graph.reachable(root_entries(model, graph, ["nav"]))
    assert {"framework.base.Nav", "pages.rules.RulesPage", "pages.rules.EditorPage"} <= reached
    counts = navigation_measures(model, ["nav"])
    assert counts["reached from where tests start"] == counts["classes tests call into"]
    assert counts["reached from the roots"] < counts["classes tests call into"]  # the API ones


def test_related_members_and_examples(model: SuiteModel) -> None:
    from ticket2test.suitemodel.query import Related

    rel = Related.of(model)
    related = dict((m, tier) for tier, m in rel.related("pages.lists.GroupsList.search"))
    assert related["pages.lists.ListBase.search"] == "override"
    assert related["pages.lists.UsersList.search"] == "sibling"
    # the setter writes the field ``clear`` resets: shared state
    shared = dict((m, tier) for tier, m in rel.related("pages.lists.UsersList.filter"))
    assert shared.get("pages.lists.UsersList.clear") == "shared_state"
    # no test uses GroupsList.search: its example comes from the sibling page
    found = rel.examples("pages.lists.GroupsList.search")
    assert found and found[0].tier == "sibling" and found[0].text == "users.search"
    # own uses come first, unless hidden
    own = rel.examples("pages.lists.UsersList.search")
    assert own[0].tier == "own"
    hidden = rel.examples("pages.lists.UsersList.search", hide={own[0].test})
    assert all(e.tier != "own" for e in hidden)


def test_exists_ranks_by_name_and_docstring(model: SuiteModel) -> None:
    from ticket2test.suitemodel.query import Graph, exists

    graph = Graph.of(model)
    top = exists(model, graph, "export the groups to a file")
    assert top[0][1] == "pages.lists.GroupsList.export_all"
    scoped = exists(model, graph, "save the rule", scope=["pages.rules.RulesPage"])
    assert scoped[0][1] == "pages.rules.EditorPage.save"  # reached through ``editor``
    assert not any(m.startswith("pages.lists.") for _, m in scoped)
