"""Framework code near the area's base for the helper writer (2026-11-25), and the in-method
imports a helper may use."""

from __future__ import annotations

from pathlib import Path

import pytest

from ticket2test.config import Settings
from ticket2test.index.indexer import IndexData, update_index
from ticket2test.models.gaps import MissingPiece
from ticket2test.proposals.check import check_patched
from ticket2test.proposals.helpers import framework_text
from ticket2test.proposals.nearbase import near_base, words
from ticket2test.suitemodel.build import SuiteModel, build_suite_model

FILES = {
    "framework/__init__.py": "",
    "framework/store.py": (
        "class StockManager:\n"
        "    def add_item(self, name, count):\n"
        '        """Add an item to the stock."""\n'
        "        pass\n\n"
        "    def remove_item(self, name):\n"
        '        """Remove an item from the stock."""\n'
        "        pass\n\n"
        "    def reset(self):\n"
        "        pass\n\n\n"
        "def wait_for_sync(timeout=10):\n"
        '    """Wait until the stock is synced."""\n'
        "    pass\n"
    ),
    "framework/far.py": (
        "class Unrelated:\n"
        "    def add_item(self, name):\n"
        '        """Add an item somewhere else."""\n'
        "        pass\n"
    ),
    "framework/base.py": (
        "from framework.store import StockManager, wait_for_sync\n\n\n"
        "class BaseTest:\n"
        "    def base_setup(self):\n"
        "        StockManager().reset()\n"
        "        wait_for_sync()\n\n"
        "    def open_home(self):\n"
        "        pass\n\n\n"
        "class StockBase(BaseTest):\n"
        "    def clean(self):\n"
        "        StockManager().reset()\n"
    ),
    "tests/__init__.py": "",
    "tests/test_other.py": (
        "from framework.base import StockBase\n\n\n"
        "class TestOther(StockBase):\n"
        "    def test_other(self):\n"
        "        self.open_home()\n"
    ),
}


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> tuple[SuiteModel, IndexData, Settings]:
    root = tmp_path_factory.mktemp("repo")
    for path, text in FILES.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text, encoding="utf-8")
    settings = Settings.model_validate(
        {
            "paths": {"cache_dir": str(tmp_path_factory.mktemp("cache"))},
            "proposals": {"helper_candidates": "near_base", "helper_candidate_count": 5},
        }
    )
    index = update_index(root, settings)[0]
    assert index is not None
    return build_suite_model(index, settings), index, settings


def test_words_split_names() -> None:
    assert words("addItemToStock wait_for_sync") == ["add", "item", "stock", "wait", "sync"]


def test_near_base_offers_what_the_base_uses_ranked_by_the_gap(
    built: tuple[SuiteModel, IndexData, Settings],
) -> None:
    model, _, _ = built
    found = near_base(model, "framework.base.StockBase", "add_stock_item add an item", 5)
    names = [c.qualname for c in found]
    # the manager's members come in through the base's own calls; the unrelated class doesn't
    assert "framework.store.StockManager.add_item" in names
    assert "framework.far.Unrelated.add_item" not in names
    assert names.index("framework.store.StockManager.add_item") < names.index(
        "framework.store.StockManager.remove_item"
    )
    assert "framework.store.wait_for_sync" in names
    line = next(c for c in found if c.member == "add_item").line()
    assert "`StockManager.add_item(name, count)`" in line
    assert "`from framework.store import StockManager`" in line
    assert near_base(model, "framework.base.Missing", "x", 5) == []


def test_framework_text_follows_the_switch(
    built: tuple[SuiteModel, IndexData, Settings],
) -> None:
    _, index, settings = built
    piece = MissingPiece(
        kind="helper", owner="", name="add_stock_item", needed_for="add an item", source="noted"
    )
    text = framework_text(piece, "framework.base.StockBase", index, settings)
    assert "StockManager.add_item" in text
    off = settings.model_copy(
        update={"proposals": settings.proposals.model_copy(update={"helper_candidates": "chains"})}
    )
    assert framework_text(piece, "framework.base.StockBase", index, off) == "(none)"


def test_a_helper_may_import_what_the_suite_defines(
    built: tuple[SuiteModel, IndexData, Settings],
) -> None:
    _, index, _ = built
    before = (
        "from framework.base import StockBase\n\n\n"
        "class TestStockAdd(StockBase):\n"
        "    def test_add(self):\n"
        "        self.add_stock_item('x')\n"
    )
    good = (
        "    def add_stock_item(self, name):\n"
        "        from framework.store import StockManager\n"
        "        StockManager().add_item(name, 1)\n"
    )
    bad = good.replace("StockManager\n", "StockMaker\n").replace("StockManager()", "StockMaker()")
    for helper, ok in ((good, True), (bad, False)):
        after = before + "\n" + helper
        findings = check_patched(
            before, after, "TestStockAdd", "add_stock_item", "method", index.catalog,
            "framework.base.StockBase",
        )  # fmt: skip
        assert (not findings) == ok, findings
    assert Path  # keeps the import used for the fixture's paths
