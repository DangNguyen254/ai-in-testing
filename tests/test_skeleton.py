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
