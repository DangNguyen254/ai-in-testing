"""A test for a new area (generate/newarea.py): the area base found by code, by the draft's
component among the framework's bases no test uses yet; the test class rebased onto it."""

from __future__ import annotations

import ast
import shutil

import pytest

from tests.test_generate import STANDIN, _draft
from ticket2test.config import Settings
from ticket2test.generate.newarea import area_base, area_context, with_area_base, words
from ticket2test.index.indexer import IndexData, update_index


@pytest.fixture(scope="module")
def area(tmp_path_factory: pytest.TempPathFactory) -> tuple[IndexData, Settings]:
    tmp = tmp_path_factory.mktemp("area")
    repo = tmp / "standin"
    shutil.copytree(STANDIN, repo, ignore=shutil.ignore_patterns("__pycache__"))
    (repo / "framework" / "inventory_base.py").write_text(
        "from framework.base_test import BaseTest\n\n\n"
        "class InventoryBase(BaseTest):\n"
        "   def open_inventory(self, name):\n"
        '      """Open the inventory page and the item called name."""\n'
        "      return name\n\n"
        "   def check_stock(self, expected):\n"
        "      return expected\n",
        encoding="utf-8",
    )
    settings = Settings.model_validate({"paths": {"cache_dir": str(tmp / "cache")}})
    return update_index(repo, settings)[0], settings


def _component(name: str):  # type: ignore[no-untyped-def]
    draft = _draft()
    return draft.model_copy(
        update={"markers": draft.markers.model_copy(update={"component": name})}
    )


def test_words_fold_case_camel_and_plurals() -> None:
    assert words("InventoryBase") == {"inventory", "base"}
    assert words("framework.rules_base") == {"framework", "rule", "base"}
    assert words("Rule lists") == {"rule", "list"}


def test_an_area_base_no_test_uses_is_found_by_the_component(
    area: tuple[IndexData, Settings],
) -> None:
    index, settings = area
    found = area_base(_component("inventory"), index, settings)
    assert found is not None and found.name == "InventoryBase"
    # an area whose base tests already use (or no base named by the component): none
    assert area_base(_component("rules"), index, settings) is None
    assert area_base(_component("unknown"), index, settings) is None
    text = area_context(found, index)
    assert "`InventoryBase` (module `framework.inventory_base`)" in text
    assert "- `open_inventory(self, name)`: Open the inventory page" in text


def test_the_test_class_is_rebased_onto_the_area_base(area: tuple[IndexData, Settings]) -> None:
    index, settings = area
    base = area_base(_component("inventory"), index, settings)
    assert base is not None
    code = (
        "import pytest\n\nfrom framework.base_test import BaseTest\n\n\n"
        "@pytest.mark.component('inventory')\n"
        "class TestInventoryAdd(BaseTest):\n"
        "   def test_add(self):\n      self.open_inventory('x')\n"
    )
    out = with_area_base(code, base, "Test")
    tree = ast.parse(out)
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef))
    assert [ast.unparse(b) for b in cls.bases] == ["InventoryBase"]
    assert "from framework.inventory_base import InventoryBase" in out
    assert with_area_base(out, base, "Test") == out  # once is enough
    two = code + "\n\nclass TestOther(BaseTest):\n   pass\n"
    assert with_area_base(two, base, "Test") == two  # not a single test class: left alone
