"""eval.oracle_pages (2026-11-26): the classes a reference test works on, for the picker."""

from __future__ import annotations

import pytest

from tests.test_suitemodel import FILES
from ticket2test.config import Settings
from ticket2test.eval.golden import config_snapshot, reference_pages
from ticket2test.eval.reference import reference_facts
from ticket2test.index.indexer import update_index


def test_reference_pages_are_the_classes_its_calls_land_on(
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    root = tmp_path_factory.mktemp("repo")
    for path, text in FILES.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text, encoding="utf-8")
    settings = Settings.model_validate({"paths": {"cache_dir": str(tmp_path_factory.mktemp("c"))}})
    index = update_index(root, settings)[0]
    assert index is not None
    facts = reference_facts(["tests/test_rules.py::TestRules::test_rules_add"], index, settings)
    assert facts is not None
    # the editor holds three of its calls, writes and checks, the rules page two; the base
    # (``self.nav``) and unresolved calls don't count
    assert reference_pages(facts, index, settings, 3) == [
        "pages.rules.EditorPage",
        "pages.rules.RulesPage",
    ]
    assert reference_pages(facts, index, settings, 1) == ["pages.rules.EditorPage"]
    assert config_snapshot(settings)["eval.oracle_pages"] == 0
