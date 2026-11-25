"""A test for a new area (generate/newarea.py): the area base found by code, by the draft's
component among the framework's bases no test uses yet; the test class rebased onto it."""

from __future__ import annotations

import ast
import shutil

import pytest

from tests.test_generate import STANDIN, _draft
from ticket2test.config import Settings
from ticket2test.generate.newarea import (
    area_base,
    area_context,
    import_line,
    import_roots,
    with_area_base,
    words,
)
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
    (repo / "framework" / "inventory_hooks.py").write_text(  # imports it, as a suite would
        "from framework.inventory_base import InventoryBase\n\n\n"
        "def hook():\n   return InventoryBase\n",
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
    assert "(imported with `from framework.inventory_base import InventoryBase`)" in text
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
    line = import_line(base, index)
    assert line == "from framework.inventory_base import InventoryBase"
    out = with_area_base(code, base, "Test", line)
    tree = ast.parse(out)
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef))
    assert [ast.unparse(b) for b in cls.bases] == ["InventoryBase"]
    assert "from framework.inventory_base import InventoryBase" in out
    assert with_area_base(out, base, "Test", line) == out  # once is enough
    two = code + "\n\nclass TestOther(BaseTest):\n   pass\n"
    both = with_area_base(two, base, "Test", line)  # every test class gets the base
    bases = [
        [ast.unparse(b) for b in n.bases]
        for n in ast.parse(both).body
        if isinstance(n, ast.ClassDef)
    ]
    assert bases == [["InventoryBase"], ["InventoryBase"]]
    assert both.count("from framework.inventory_base import InventoryBase") == 1
    assert with_area_base(code, base, "Test", None) == code  # no import to write: left alone
    # the code-built shell already names the base but its import was lost: it is added
    named = code.replace(
        "class TestInventoryAdd(BaseTest):", "class TestInventoryAdd(InventoryBase):"
    )
    fixed = with_area_base(named, base, "Test", line)
    assert fixed.count("from framework.inventory_base import InventoryBase") == 1
    assert with_area_base(fixed, base, "Test", line) == fixed


def test_the_import_line_is_the_one_the_suite_writes(area: tuple[IndexData, Settings]) -> None:
    """A base under a folder whose name isn't a Python name (a hyphen) is imported from a root
    on the suite's path; the suite's own import is copied, never the module path."""
    index, _settings = area
    base = index.catalog.class_named("InventoryBase")
    assert base is not None
    odd = base.model_copy(update={"module": "ui-tests.framework.inventory_base"})
    assert import_line(odd, index) == "from framework.inventory_base import InventoryBase"
    stranger = odd.model_copy(update={"name": "NobodyImportsThis"})
    assert import_line(stranger, index) is None


def test_a_confirmed_new_area_gives_a_module_there_on_its_base(
    area: tuple[IndexData, Settings],
) -> None:
    """``generate.area_scaffold``: the reviewed draft confirms a folder with no tests and its
    base class; the test is a new module in that folder whose class inherits the base, and the
    writer is told about the base and its methods. Off, or unconfirmed: the template path."""
    from tests.test_generate import TEMPLATE_CHUNK, TEMPLATE_ID, _reply
    from tests.test_patch import _ticketed
    from ticket2test.models.retrieval import TemplateRef

    def pinned(d):  # type: ignore[no-untyped-def]
        ref = TemplateRef(chunk_id=TEMPLATE_CHUNK, entry_key=TEMPLATE_ID, why="pinned for tests")
        return _ticketed(on, index, d).model_copy(update={"templates": [ref]})

    from ticket2test.generate.pipeline import generate_reusing
    from ticket2test.llm import FakeLLMClient
    from ticket2test.models.draft import DraftArea

    index, settings = area
    on = settings.model_copy(
        update={"generate": settings.generate.model_copy(update={"area_scaffold": True})}
    )
    draft = _component("inventory").model_copy(
        update={
            "area": DraftArea(folder="tests/inventory", base_class="InventoryBase", confirmed=True)
        }
    )
    fake = FakeLLMClient([_reply()] * 4)
    outcome = generate_reusing(draft, pinned(draft), index, on, fake, "f", "m", STANDIN)
    generated = outcome.generated
    assert generated is not None and generated.file_name.startswith("tests/inventory/")
    tree = ast.parse(generated.code)
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef))
    assert [ast.unparse(b) for b in cls.bases] == ["InventoryBase"]
    assert "from framework.inventory_base import InventoryBase" in generated.code
    asked = "\n".join(m.content for m in fake.requests[0].messages)
    assert "Base class: `InventoryBase`" in asked  # the area as facts (generate_v7 and later)
    assert any(n.startswith("new area:") for n in outcome.notes)

    unconfirmed = draft.model_copy(
        update={"area": draft.area.model_copy(update={"confirmed": False})}  # type: ignore[union-attr]
    )
    fake = FakeLLMClient([_reply()] * 4)
    plain = generate_reusing(unconfirmed, pinned(unconfirmed), index, on, fake, "f", "m", STANDIN)
    assert plain.generated is not None and "InventoryBase" not in plain.generated.code


def test_a_base_nobody_imports_yet_gets_the_suites_import_root(
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    """A new area's base under a folder that isn't a Python name: no file imports it yet, so
    the import root is learnt from how the suite imports its other modules."""
    repo = tmp_path_factory.mktemp("roots") / "suite"
    fw = repo / "ui-tests" / "framework"
    fw.mkdir(parents=True)
    (fw / "__init__.py").write_text("", encoding="utf-8")
    (fw / "base.py").write_text("class SuiteBase:\n    pass\n", encoding="utf-8")
    (fw / "area_base.py").write_text(
        "from framework.base import SuiteBase\n\n\nclass AreaBase(SuiteBase):\n    pass\n",
        encoding="utf-8",
    )
    tests = repo / "ui-tests" / "tests"
    tests.mkdir()
    (tests / "test_other.py").write_text(
        "from framework.base import SuiteBase\n\n\nclass TestOther(SuiteBase):\n"
        "    def test_one(self):\n        pass\n",
        encoding="utf-8",
    )
    settings = Settings.model_validate({"paths": {"cache_dir": str(repo.parent / "cache")}})
    index = update_index(repo, settings)[0]
    assert index is not None
    base = index.catalog.class_named("AreaBase")
    assert base is not None and not base.module.split(".")[0].isidentifier()
    assert import_roots(index) == [base.module.split(".")[0]]
    assert import_line(base, index) == "from framework.area_base import AreaBase"


def test_a_base_in_the_tests_own_folder_is_imported_as_pytest_would(
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    """pytest's prepend mode puts a test's first non-package folder on the import path: a base
    in that folder that nothing imports yet is imported by its file name."""
    repo = tmp_path_factory.mktemp("basedir") / "suite"
    area = repo / "new-area"
    area.mkdir(parents=True)
    (area / "area_base.py").write_text("class AreaBase:\n    pass\n", encoding="utf-8")
    (repo / "other").mkdir()
    (repo / "other" / "test_other.py").write_text(
        "class TestOther:\n    def test_one(self):\n        pass\n", encoding="utf-8"
    )
    settings = Settings.model_validate({"paths": {"cache_dir": str(repo.parent / "cache")}})
    index = update_index(repo, settings)[0]
    assert index is not None
    base = index.catalog.class_named("AreaBase")
    assert base is not None
    assert import_line(base, index) is None  # nothing to copy, and the path isn't Python
    assert import_line(base, index, "new-area") == "from area_base import AreaBase"
    assert import_line(base, index, "other") is None  # not below that test's folder


def test_a_base_in_the_tests_package_is_imported_relatively(
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    repo = tmp_path_factory.mktemp("package") / "suite"
    area = repo / "ui-tests" / "area"
    area.mkdir(parents=True)
    for folder in (repo / "ui-tests", area):
        (folder / "__init__.py").write_text("", encoding="utf-8")
    (area / "area_base.py").write_text("class AreaBase:\n    pass\n", encoding="utf-8")
    settings = Settings.model_validate({"paths": {"cache_dir": str(repo.parent / "cache")}})
    index = update_index(repo, settings)[0]
    assert index is not None
    base = index.catalog.class_named("AreaBase")
    assert base is not None
    assert import_line(base, index, "ui-tests/area") == "from .area_base import AreaBase"


def test_generate_v7_takes_the_area_as_facts(area: tuple[IndexData, Settings]) -> None:
    """generate_v7 (2026-11-19): the confirmed area arrives as facts in its own section, and the
    pipeline no longer adds the instruction text; older prompts keep the old way."""
    from ticket2test.generate.generator import NO_AREA, area_in_prompt
    from ticket2test.generate.newarea import area_facts

    index, settings = area
    base = area_base(_component("inventory"), index, settings)
    assert base is not None
    facts = area_facts(base, index, "tests/inventory")
    assert "Base class: `InventoryBase`" in facts
    assert "Import: `from framework.inventory_base import InventoryBase`" in facts
    assert "Folder of the new test: `tests/inventory`" in facts
    assert "- `open_inventory(self, name)`: Open the inventory page" in facts
    assert "inherits" not in facts and "template" not in facts  # facts only, no instructions
    v6 = settings.model_copy(
        update={"generate": settings.generate.model_copy(update={"prompt_version": "generate_v6"})}
    )
    assert not area_in_prompt(v6)  # an older prompt (generate_v6)
    v7 = settings.model_copy(
        update={"generate": settings.generate.model_copy(update={"prompt_version": "generate_v7"})}
    )
    assert area_in_prompt(v7) and NO_AREA.startswith("(none")
