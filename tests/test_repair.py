"""Repair loop (Phase 7) with the fake LLM: validator errors go back, capped by config."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from ticket2test.index.indexer import IndexData
from ticket2test.llm.fake import FakeLLMClient
from ticket2test.models.draft import TestCaseDraft
from ticket2test.models.retrieval import RetrievalResult
from ticket2test.validate.repair import generate_with_repair

from .test_generate import CONVENTIONS, GOOD_CODE, _draft, _reply, _settings
from .test_generate import index as index
from .test_generate import retrieval as retrieval

# The page object has no ``rule_count``: an invented name the validators catch.
BAD_CODE = GOOD_CODE.replace(
    "self.check.assertEqual(0, rules.total_count)", "self.check.assertEqual(0, rules.rule_count)"
)


def _run(
    index: IndexData,
    retrieval: RetrievalResult,
    tmp_path: Path,
    replies: list[str],
    draft: TestCaseDraft | None = None,
    **settings: Any,
) -> tuple[Any, FakeLLMClient]:
    base = _settings(tmp_path)
    config = base.model_copy(
        update={"repair": base.repair.model_copy(update=settings)} if settings else {}
    )
    fake = FakeLLMClient(replies)
    result = generate_with_repair(
        draft or _draft(), retrieval, index, config, fake, "fake", "fake-model", CONVENTIONS
    )
    return result, fake


def test_bad_code_is_caught_and_repaired(
    index: IndexData,
    retrieval: RetrievalResult,
    tmp_path: Path,
) -> None:
    assert "rule_count" in BAD_CODE
    result, fake = _run(index, retrieval, tmp_path, [_reply(BAD_CODE), _reply()])

    assert result.report.ok and result.report.repairs == 1 and result.llm_calls == 2
    assert result.generated.attempts == 2
    assert "rules.total_count" in result.generated.code
    # The history records what was sent, and the report is stored on the test.
    assert any("no member 'rule_count'" in e for e in result.report.history[0])
    stored = result.generated.validation_report
    assert stored is not None and stored["repairs"] == 1 and stored["findings"] == []

    # The repair continues the conversation: the bad reply, then the errors.
    repair_request = fake.requests[1]
    roles = [m.role for m in repair_request.messages]
    assert roles == ["system", "user", "assistant", "user"]
    assert repair_request.messages[2].content == _reply(BAD_CODE)
    turn = repair_request.messages[3].content
    assert "Validator errors:" in turn and "no member 'rule_count'" in turn


def test_repair_stops_at_the_configured_cap(
    index: IndexData,
    retrieval: RetrievalResult,
    tmp_path: Path,
) -> None:
    result, fake = _run(index, retrieval, tmp_path, [_reply(BAD_CODE)] * 10, max_attempts=3)
    assert not result.report.ok
    assert result.report.repairs == 3 and len(result.report.history) == 3
    assert len(fake.requests) == 4  # 1 generation + exactly 3 repairs
    assert fake.remaining == 6


@pytest.mark.parametrize("cap", [0, 1])
def test_small_caps(
    index: IndexData,
    retrieval: RetrievalResult,
    tmp_path: Path,
    cap: int,
) -> None:
    result, fake = _run(index, retrieval, tmp_path, [_reply(BAD_CODE)] * 5, max_attempts=cap)
    assert len(fake.requests) == 1 + cap and result.report.repairs == cap


def test_a_good_first_reply_needs_no_repair(
    index: IndexData,
    retrieval: RetrievalResult,
    tmp_path: Path,
) -> None:
    result, fake = _run(index, retrieval, tmp_path, [_reply()])
    assert result.report.ok and result.report.repairs == 0 and len(fake.requests) == 1


def test_warnings_outside_the_repair_checks_never_trigger_a_repair(
    index: IndexData,
    retrieval: RetrievalResult,
    tmp_path: Path,
) -> None:
    draft = _draft(expected_outcome="An audit entry is written for the delete.")
    result, fake = _run(
        index, retrieval, tmp_path, [_reply(), _reply()], draft=draft, warning_checks=[]
    )
    assert result.report.ok and result.report.warnings and len(fake.requests) == 1


def test_an_unusable_repair_reply_keeps_the_last_version(
    index: IndexData,
    retrieval: RetrievalResult,
    tmp_path: Path,
) -> None:
    # Generation is bad; every repair reply is invalid JSON (3 tries: 1 + 2 retries).
    result, fake = _run(index, retrieval, tmp_path, [_reply(BAD_CODE), "{", "{", "{"])
    assert not result.report.ok and result.report.repairs == 1
    assert "rules.rule_count" in result.generated.code
    assert result.llm_calls == 4 and len(fake.requests) == 4


def test_an_outcome_no_check_covers_gets_one_repair_round(
    index: IndexData,
    retrieval: RetrievalResult,
    tmp_path: Path,
) -> None:
    """Found in the real trial: "page content still delivered" was never checked, and as a
    warning it never reached a repair round. Warnings of ``repair.warning_checks`` start one
    round (``max_warning_rounds``); a round that brings errors back is undone."""
    draft = _draft(expected_outcome="An audit entry is written for the delete.")
    result, fake = _run(index, retrieval, tmp_path, [_reply(), _reply(), _reply()], draft)
    assert result.report.ok and result.llm_calls == 2 and result.report.repairs == 1
    turn = fake.requests[1].messages[-1].content
    assert "Findings to address" in turn and "audit entry" in turn
    assert "Validator errors:\n(none)" in turn
    # off: no round for warnings
    result, fake = _run(index, retrieval, tmp_path, [_reply()], draft, warning_checks=[])
    assert result.llm_calls == 1 and result.report.repairs == 0
    # the round breaks the test: the version before it is kept
    result, fake = _run(index, retrieval, tmp_path, [_reply(), _reply(BAD_CODE)], draft)
    assert result.report.ok and "rules.total_count" in result.generated.code
    assert result.llm_calls == 2


def test_repair_v3_lists_the_real_members_and_keep_checks_refuses_a_weaker_round(
    index: IndexData,
    retrieval: RetrievalResult,
    tmp_path: Path,
) -> None:
    """repair_v3 (2026-11-19): the turn lists the members of the class an error names, so the
    model can use the real one or declare a gap. ``keep_checks``: a round that drops a check is
    refused and the version before it kept."""
    result, fake = _run(
        index, retrieval, tmp_path, [_reply(BAD_CODE), _reply()], prompt_version="repair_v3"
    )
    turn = fake.requests[1].messages[-1].content
    assert "Members of the classes the errors name" in turn and "total_count: property" in turn
    assert "Never remove or weaken a check" in turn
    assert result.report.ok

    weaker = "\n".join(ln for ln in BAD_CODE.splitlines() if "rules.rule_count" not in ln) + "\n"
    assert weaker != BAD_CODE
    result, _ = _run(
        index, retrieval, tmp_path, [_reply(BAD_CODE), _reply(weaker)], keep_checks=True
    )
    assert "rules.rule_count" in result.generated.code  # the weaker round was refused
    assert any("round refused" in line for line in result.report.history[-1])
    # off: the weaker round is taken
    result, _ = _run(index, retrieval, tmp_path, [_reply(BAD_CODE), _reply(weaker)], max_attempts=1)
    assert "rules.rule_count" not in result.generated.code


def test_lost_checks_counts_kinds_and_expected_values() -> None:
    from collections import Counter

    from ticket2test.validate.repair import lost_checks

    before = (Counter({"assertEqual": 2, "helper verify_targets": 1}), {"t1": {"targets": [1]}})
    same = (
        Counter({"assertEqual": 2, "helper verify_targets": 1, "assertTrue": 1}),
        {"t1": {"targets": [1]}},
    )
    assert lost_checks(before, same) == []
    fewer = (Counter({"assertEqual": 1, "helper verify_targets": 1}), {"t1": {"targets": [1]}})
    assert lost_checks(before, fewer) == ["assertEqual: 2 -> 1"]
    changed = (before[0], {"t1": {"targets": [2]}})
    assert lost_checks(before, changed) == ["expected values changed in t1"]


def test_generate_v7_renders_with_no_area(
    index: IndexData,
    retrieval: RetrievalResult,
    tmp_path: Path,
) -> None:
    base = _settings(tmp_path)
    config = base.model_copy(
        update={"generate": base.generate.model_copy(update={"prompt_version": "generate_v7"})}
    )
    fake = FakeLLMClient([_reply()])
    result = generate_with_repair(
        _draft(), retrieval, index, config, fake, "fake", "fake-model", CONVENTIONS
    )
    user = fake.requests[0].messages[1].content
    assert "<area>\n(none confirmed" in user and "use it for style only" in user
    assert "NotImplementedError" in fake.requests[0].messages[0].content
    assert result.report.ok


def test_the_skeleton_writes_the_shell_from_the_suites_conventions(
    index: IndexData,
    retrieval: RetrievalResult,
    tmp_path: Path,
) -> None:
    """generate.skeleton (2026-11-19): the class's decorators, markers and setup come from
    what most test classes of the scope do; markers go where the suite keeps them (the
    stand-in: project and component on the class, priority and suite on each method), and
    the prompt lists only the method-level ones."""
    from ticket2test.generate.skeleton import class_shape

    base = _settings(tmp_path)
    on = base.model_copy(update={"generate": base.generate.model_copy(update={"skeleton": True})})
    fake = FakeLLMClient([_reply()])
    result = generate_with_repair(_draft(), retrieval, index, on, fake, "f", "f", CONVENTIONS)
    shape = class_shape(result.generated.code, None, on)
    assert shape is not None
    assert shape.markers["project"] == {"class"} and shape.markers["component"] == {"class"}
    assert shape.markers["priority"] == {"method"} and shape.markers["suite"] == {"method"}
    assert "class shell from the" in result.generated.notes
    assert result.report.ok, [f.render() for f in result.report.errors]
    line = fake.requests[0].messages[1].content.split("Markers for each test method:")[1]
    assert "component" not in line.split("\n")[0] and "priority" in line.split("\n")[0]


def test_generate_v8_tells_the_writer_the_areas_docstring_and_comment_habit(
    index: IndexData,
    retrieval: RetrievalResult,
    tmp_path: Path,
) -> None:
    """generate_v8 (2026-11-24): one line with how the folder's tests (else the suite's) use
    docstrings and comments, so the test reads like its neighbours."""
    base = _settings(tmp_path)
    v8 = base.model_copy(
        update={"generate": base.generate.model_copy(update={"prompt_version": "generate_v8"})}
    )
    fake = FakeLLMClient([_reply()])
    generate_with_repair(_draft(), retrieval, index, v8, fake, "f", "f", CONVENTIONS)
    user = fake.requests[0].messages[1].content
    line = user.split("Docstrings and comments: ", 1)[1].split("\n", 1)[0]
    assert "tests," in line and "% have a docstring" in line and "{{" not in user


def test_the_skeleton_keeps_the_writers_setup_where_the_area_has_tests(
    index: IndexData,
    retrieval: RetrievalResult,
    tmp_path: Path,
) -> None:
    """2026-11-24: where the folder has tests the writer saw how they set up, and its setup
    matched the reference more often than the shell's (11 of 18 against 0 of 9 real pairs):
    the shell keeps the writer's setup/teardown and still places the markers."""
    base = _settings(tmp_path)
    on = base.model_copy(update={"generate": base.generate.model_copy(update={"skeleton": True})})
    own = GOOD_CODE.replace(
        "self.base_setup(fresh_driver=False, policy_wait=True)",
        "self.base_setup(fresh_driver=True, policy_wait=False)",
    )
    fake = FakeLLMClient([_reply(own)])
    result = generate_with_repair(_draft(), retrieval, index, on, fake, "f", "f", CONVENTIONS)
    assert "the folder's conventions" in result.generated.notes
    assert "fresh_driver=True, policy_wait=False" in result.generated.code
    assert "from the writer" in result.generated.notes


def test_the_skeleton_leaves_an_existing_class_and_keeps_the_writers_extra_bases(
    index: IndexData,
    retrieval: RetrievalResult,
    tmp_path: Path,
) -> None:
    """The pilot (2026-11-24): a test added to a class the suite has keeps that class's shell
    (the skeleton is for a new class); a new class whose writer kept the shell's base and
    added another keeps both."""
    base = _settings(tmp_path)
    on = base.model_copy(update={"generate": base.generate.model_copy(update={"skeleton": True})})
    existing = GOOD_CODE.replace("class TestRulesDelete(BaseTest)", "class TestRules(BaseTest)")
    fake = FakeLLMClient([_reply(existing)])
    result = generate_with_repair(_draft(), retrieval, index, on, fake, "f", "f", CONVENTIONS)
    assert "class shell from the" not in result.generated.notes
    extra = GOOD_CODE.replace(
        "class TestRulesDelete(BaseTest)", "class TestRulesDelete(BaseTest, Path)"
    )
    fake = FakeLLMClient([_reply(extra)])
    result = generate_with_repair(_draft(), retrieval, index, on, fake, "f", "f", CONVENTIONS)
    assert "class shell from the" in result.generated.notes
    assert "TestRulesDelete(BaseTest, Path)" in result.generated.code
    assert "from pathlib import Path" in result.generated.code  # the kept base's import


def test_a_kept_setup_brings_the_import_it_uses(
    index: IndexData,
    retrieval: RetrievalResult,
    tmp_path: Path,
) -> None:
    """2026-11-25 (the bundle run): the writer's setup kept by the skeleton used a name only
    the writer's module imported; the shell now carries that import too."""
    base = _settings(tmp_path)
    on = base.model_copy(update={"generate": base.generate.model_copy(update={"skeleton": True})})
    own = GOOD_CODE.replace(
        "self.base_setup(fresh_driver=False, policy_wait=True)",
        "self.base_setup(fresh_driver=bool(Path('.')), policy_wait=True)",
    )
    fake = FakeLLMClient([_reply(own)])
    result = generate_with_repair(_draft(), retrieval, index, on, fake, "f", "f", CONVENTIONS)
    assert "from the writer" in result.generated.notes
    assert "bool(Path('.'))" in result.generated.code.replace('"', "'")
    assert "from pathlib import Path" in result.generated.code
