"""The class shell (generate/skeleton.py): read by name, matched against a reference."""

from __future__ import annotations

from ticket2test.config import Settings
from ticket2test.generate.skeleton import class_shape, shape_match

REFERENCE = """
import pytest

from framework.base_test import BaseTest
from framework.decorators import data_driven

pytestmark = [pytest.mark.suite("regression"), pytest.mark.project("example")]


@data_driven
@pytest.mark.component("rules")
class TestRulesAdd(BaseTest):
   def setup(self):
      super().setup()

   @pytest.mark.priority("p1")
   @pytest.mark.parametrize("n", [1, 2])
   def test_rules_add(self, n):
      pass
"""


def test_the_shape_is_read_by_name_and_level() -> None:
    shape = class_shape(REFERENCE, None, Settings())
    assert shape is not None
    assert shape.bases == ("BaseTest",) and shape.decorators == ("data_driven",)
    assert shape.markers == {
        "suite": {"module"},
        "project": {"module"},
        "component": {"class"},
        "priority": {"method"},
    }
    assert shape.scaffold == frozenset({"setup"})
    assert shape_match(shape, shape) == 1.0


def test_a_shell_with_markers_on_each_method_matches_less() -> None:
    reference = class_shape(REFERENCE, None, Settings())
    moved = REFERENCE.replace(
        'pytestmark = [pytest.mark.suite("regression"), pytest.mark.project("example")]\n', ""
    ).replace(
        '   @pytest.mark.priority("p1")\n',
        '   @pytest.mark.priority("p1")\n   @pytest.mark.suite("regression")\n'
        '   @pytest.mark.project("example")\n',
    )
    output = class_shape(moved, None, Settings())
    assert output is not None and output.markers["suite"] == {"method"}
    # bases, decorators and setup match; 2 of 4 markers at the same level
    assert shape_match(output, reference) == round((1 + 1 + 0.5 + 1) / 4, 3)
    assert shape_match(None, reference) == 0.0


def _seen(folder: str, bases: tuple[str, ...], scaffold: dict[str, str], **habits: int):  # type: ignore[no-untyped-def]
    from collections import Counter

    from ticket2test.generate.skeleton import ClassShape, _Seen

    return _Seen(
        folder=folder,
        shape=ClassShape(bases=bases, scaffold=frozenset(scaffold)),
        decorators={},
        marks={},
        scaffold=scaffold,
        imports={},
        habits=Counter(habits),
    )


def test_setup_follows_the_scopes_classes_on_the_same_base_none_counting() -> None:
    """2026-11-24: setup/teardown is what most classes on the same bases do, the folder's
    first, and "no setup" is a form too (counting only classes that have one, suite-wide,
    gave every shell a setup)."""
    from ticket2test.generate.skeleton import conventions_shell

    setup = {"setup": "def setup(self):\n   super().setup()"}
    seen = [
        _seen("tests/rules", ("BaseTest",), {}),
        _seen("tests/rules", ("BaseTest",), {}),
        _seen("tests/rules", ("BaseTest",), setup),
        _seen("tests/other", ("BaseTest",), setup),
        _seen("tests/other", ("BaseTest",), setup),
        _seen("tests/other", ("BaseTest",), setup),
    ]
    shell = conventions_shell(seen, "tests/rules", ("BaseTest",))
    assert shell is not None and shell.scaffold == [] and shell.scaffold_from == "none"
    shell = conventions_shell(seen, "tests/new", ("BaseTest",))  # no tests there: the suite
    assert shell is not None and shell.scaffold == [setup["setup"]]


def test_the_habit_line_follows_the_folder_else_the_suite() -> None:
    """generate_v8 (2026-11-24): the writer is told how the area's tests use docstrings and
    comments; with no tests in the folder, the suite's habit."""
    from ticket2test.generate.skeleton import habits_text

    seen = [
        _seen("tests/rules", ("B",), {}, tests=4, docstring=3, numbered=2, commented=3),
        _seen("tests/other", ("B",), {}, tests=16, docstring=1, numbered=0, commented=0),
    ]
    rules = habits_text(seen, "tests/rules")
    assert "this area's 4 tests, 75% have a docstring" in rules
    assert "numbered list of the steps" in rules and "a short comment before each" in rules
    suite = habits_text(seen, "tests/new")
    assert "the suite's 20 tests" in suite
    assert "no docstring unless" in suite and "no comments unless" in suite
    assert "no tests to follow" in habits_text([], None)


def test_suite_classes_count_docstrings_and_comments(tmp_path) -> None:  # type: ignore[no-untyped-def]
    import ast

    from ticket2test.generate.skeleton import _comment_lines, _habits

    code = (
        "class TestA:\n"
        "   def test_one(self):\n"
        '      """1. open\n      2. save"""\n'
        "      # open the page\n"
        "      self.a()\n\n"
        "   def test_two(self):\n"
        "      self.b()  # inline\n\n"
        "   def test_three(self):\n"
        "      self.c()\n"
    )
    tree = ast.parse(code)
    tests = [n for n in tree.body[0].body if isinstance(n, ast.FunctionDef)]  # type: ignore[attr-defined]
    c = _habits(tests, _comment_lines(code))
    assert (c["tests"], c["docstring"], c["commented"]) == (3, 1, 2)


def test_the_shell_imports_the_names_its_decorator_arguments_use() -> None:
    """2026-11-24 (the pilot): a decorator's argument may use a name of its own module
    (``@platforms(Platform.WEB)``); the shell imports it too."""
    from ticket2test.generate.skeleton import conventions_shell

    s = _seen("tests/rules", ("BaseTest",), {})
    s.decorators = {"platforms": "@platforms(Platform.WEB)"}
    s.shape.decorators = ("platforms",)
    s.imports = {
        "platforms": "from framework.decorators import platforms",
        "Platform": "from framework.enums import Platform",
        "BaseTest": "from framework.base_test import BaseTest",
    }
    shell = conventions_shell([s], "tests/rules", ("BaseTest",))
    assert shell is not None
    assert "from framework.enums import Platform" in shell.imports
