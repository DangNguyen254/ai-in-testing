"""Agent 2: a proposed member is inserted, checked by code, repaired at most a few times, and
kept as a patch. Nothing existing may change."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from tests.conftest import REPO_ROOT
from ticket2test.config import Settings
from ticket2test.index.indexer import IndexData, update_index
from ticket2test.llm.fake import FakeLLMClient
from ticket2test.models.gaps import GapVerdict, MissingPiece
from ticket2test.models.proposal import Proposal
from ticket2test.proposals import propose_gaps, use_kind
from ticket2test.proposals.apply import proposal_context, with_proposals
from ticket2test.proposals.check import check_patched, insert_member
from ticket2test.sandbox.runner import SandboxError, SuiteCollect

STANDIN = REPO_ROOT / "standin"
PAGE = "framework/pages/exceptions.py"

CLEAR = "def clear_expiry(self):\n    self.click(self.CLEAR_EXPIRY)\n"


@pytest.fixture(scope="module")
def index(tmp_path_factory: pytest.TempPathFactory) -> IndexData:
    folder = tmp_path_factory.mktemp("idx")
    settings = Settings.model_validate({"paths": {"cache_dir": str(folder / "cache")}})
    built, _, _ = update_index(STANDIN, settings)
    return built


def _settings(tmp_path: Path, **proposals: Any) -> Settings:
    return Settings.model_validate(
        {
            "paths": {"cache_dir": str(tmp_path / "cache")},
            "proposals": {"enabled": True, "collect": False, **proposals},
        }
    )


def _owner(index: IndexData) -> str:
    return next(q for q in index.catalog.classes if q.endswith(".ExceptionEditorPage"))


def _gap(index: IndexData, name: str = "clear_expiry", status: str = "missing") -> GapVerdict:
    piece = MissingPiece(
        kind="page_object_member",
        owner="nav.exceptions.editor",
        name=name,
        needed_for=f"editor.{name}()",
        source="generated",
    )
    return GapVerdict(
        piece=piece,
        status=status,  # type: ignore[arg-type]
        owner_class=_owner(index),
        close=["CLEAR_EXPIRY"],
    )


def _reply(code: str, member: str = "clear_expiry", kind: str = "method") -> str:
    return json.dumps({"member": member, "kind": kind, "code": code, "rationale": "uses click"})


def _source() -> str:
    return (STANDIN / PAGE).read_text(encoding="utf-8")


def _check(index: IndexData, after: str, member: str = "clear_expiry", kind: str = "method"):
    return check_patched(
        _source(), after, "ExceptionEditorPage", member, kind, index.catalog, _owner(index)
    )


def test_a_valid_member_becomes_a_patch(index: IndexData, tmp_path: Path) -> None:
    fake = FakeLLMClient([_reply(CLEAR)])
    test_code = "def test_x(self):\n    self.editor.clear_expiry()\n"
    (proposal,) = propose_gaps([_gap(index)], test_code, index, _settings(tmp_path), fake, STANDIN)
    assert proposal.ok, proposal.findings
    assert proposal.kind == "method" and proposal.attempts == 1
    added = [line for line in proposal.diff.splitlines() if line.startswith("+ ")]
    assert any("def clear_expiry(self):" in line for line in added)
    assert not [line for line in proposal.diff.splitlines() if line.startswith("-   ")]
    assert proposal.prompt_version == "proposal_v1"
    user = fake.requests[0].messages[1].content
    assert "CLEAR_EXPIRY" in user and "click (method, from BasePage)" in user
    assert _source() == (STANDIN / PAGE).read_text(encoding="utf-8")  # repo untouched


def test_insert_keeps_the_class_indent() -> None:
    source = "class A:\n   X = 1\n\n   def a(self):\n      return 1\n\n\nB = 2\n"
    after = insert_member(source, "A", "def b(self):\n    return self.X\n")
    assert "\n   def b(self):\n       return self.X\n" in after
    assert after.endswith("\n\nB = 2\n")


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        # existing code changed
        (lambda s: s.replace("self.click(self.SAVE)", "self.click(self.NAME)"), "existing members"),
        (lambda s: s.replace("from urllib.parse import quote", "import os\nfrom urllib.parse "
                             "import quote"), "outside the class"),
        (lambda s: s.replace("class ExceptionListPage", "class ExceptionListPage2"),
         "outside ExceptionEditorPage"),
    ],
)  # fmt: skip
def test_changes_to_existing_code_are_rejected(
    index: IndexData, change: Any, expected: str
) -> None:
    after = insert_member(change(_source()), "ExceptionEditorPage", CLEAR)
    findings = _check(index, after)
    assert any(expected in f for f in findings), findings


@pytest.mark.parametrize(
    ("code", "member", "kind", "expected"),
    [
        (CLEAR.replace("clear_expiry", "reset_expiry"), "clear_expiry", "method", "must be named"),
        (CLEAR, "clear_expiry", "property", "make it a property"),
        ("@property\ndef clear_expiry(self):\n    return 1\n", "clear_expiry", "method",
         "make it a method"),
        ("def clear_expiry(self):\n    self.click(self.CLEAR_BUTTON)\n", "clear_expiry",
         "method", "self.CLEAR_BUTTON"),
        ("def clear_expiry(self):\n    wait_for(self.CLEAR_EXPIRY)\n", "clear_expiry", "method",
         "wait_for"),
        ("def save(self):\n    self.click(self.SAVE)\n", "save", "method", "already has"),
        ("def clear_expiry(self):\n    pass\n\ndef other(self):\n    pass\n", "clear_expiry",
         "method", "second definition"),
    ],
)  # fmt: skip
def test_member_checks(index: IndexData, code: str, member: str, kind: str, expected: str) -> None:
    after = insert_member(_source(), "ExceptionEditorPage", code)
    findings = _check(index, after, member, kind)
    assert any(expected in f for f in findings), findings


def test_a_property_with_a_setter_passes(index: IndexData) -> None:
    code = (
        "@property\ndef note(self):\n    return self.value_of(self.NAME)\n\n"
        "@note.setter\ndef note(self, value):\n    self.type(self.NAME, value)\n"
    )
    after = insert_member(_source(), "ExceptionEditorPage", code)
    assert _check(index, after, "note", "property") == []


def test_findings_go_back_and_the_loop_is_capped(index: IndexData, tmp_path: Path) -> None:
    bad = _reply("def clear_expiry(self):\n    self.click(self.CLEAR_BUTTON)\n")
    fake = FakeLLMClient([bad] * 10)
    settings = _settings(tmp_path, max_repairs=2)
    (proposal,) = propose_gaps([_gap(index)], "", index, settings, fake, STANDIN)
    assert not proposal.ok and proposal.diff == ""
    assert len(fake.requests) == 3  # the first try and two repairs
    assert "self.CLEAR_BUTTON" in fake.requests[1].messages[-1].content
    assert proposal.attempts == 3


def test_a_repair_that_fixes_it_passes(index: IndexData, tmp_path: Path) -> None:
    bad = _reply("def clear_expiry(self):\n    self.click(self.CLEAR_BUTTON)\n")
    fake = FakeLLMClient([bad, _reply(CLEAR)])
    (proposal,) = propose_gaps([_gap(index)], "", index, _settings(tmp_path), fake, STANDIN)
    assert proposal.ok and proposal.attempts == 2


def test_only_class_owned_gaps_and_the_cap(index: IndexData, tmp_path: Path) -> None:
    gaps = [
        _gap(index, "a_one"),
        _gap(index, "a_one"),  # duplicate
        _gap(index, "a_two", status="close_match"),
        _gap(index, "a_three"),  # over max_per_ticket
        _gap(index, "exists_already", status="exists"),
        GapVerdict(piece=_gap(index, "helper_x").piece, status="missing", owner_class=None),
    ]
    replies = [_reply(f"def {n}(self):\n    self.save()\n", n) for n in ("a_one", "a_two")]
    proposals = propose_gaps(
        gaps, "", index, _settings(tmp_path, max_per_ticket=2), FakeLLMClient(replies), STANDIN
    )
    assert [(p.member, p.ok) for p in proposals] == [("a_one", True), ("a_two", True)]


def test_use_kind() -> None:
    code = "def t(self):\n    p.clear_expiry()\n    p.note = 'x'\n    x = p.count\n"
    assert use_kind(code, "clear_expiry") == "method"
    assert use_kind(code, "note") == "property"
    assert use_kind(code, "count") == "property"
    assert use_kind(code, "absent") is None


def test_sandbox_collect(index: IndexData, tmp_path: Path, monkeypatch: Any) -> None:
    seen: dict[str, str] = {}

    def broken(repo: Path, settings: Settings, overlay: dict[str, str]) -> SuiteCollect:
        seen.update(overlay)
        return SuiteCollect(exit_code=2, timed_out=False, duration_seconds=1.0,
                            output_tail="ImportError: boom")  # fmt: skip

    monkeypatch.setattr("ticket2test.proposals.propose.collect_suite", broken)
    settings = _settings(tmp_path, collect=True, max_repairs=0)
    (proposal,) = propose_gaps(
        [_gap(index)], "", index, settings, FakeLLMClient([_reply(CLEAR)]), STANDIN
    )
    assert not proposal.ok and proposal.collect_ok is False
    assert "ImportError: boom" in proposal.findings[0]
    assert "def clear_expiry" in seen[PAGE]

    def missing(repo: Path, settings: Settings, overlay: dict[str, str]) -> SuiteCollect:
        raise SandboxError("Sandbox image not found")

    monkeypatch.setattr("ticket2test.proposals.propose.collect_suite", missing)
    (proposal,) = propose_gaps(
        [_gap(index)], "", index, settings, FakeLLMClient([_reply(CLEAR)]), STANDIN
    )
    assert proposal.ok and proposal.collect_ok is None


# --- increment 2: generate again with the accepted members ------------------------------------

EDITOR_TEST = "tests/exceptions/test_exceptions.py"


def _accepted(index: IndexData) -> Proposal:
    return Proposal(
        owner_class=_owner(index),
        member="clear_expiry",
        kind="method",
        file_path=PAGE,
        ok=True,
        code=CLEAR,
        diff="--- a\n+++ b\n",
    )


def _uses_clear() -> str:
    source = (STANDIN / EDITOR_TEST).read_text(encoding="utf-8")
    code = source.replace("      editor.enabled = False\n", "      editor.clear_expiry()\n", 1)
    assert code != source
    return code


def test_the_patched_index_knows_the_member(index: IndexData, tmp_path: Path) -> None:
    from tests.test_patch import _generated
    from ticket2test.gaps import from_generated

    settings = _settings(tmp_path)
    generated = _generated(_uses_clear(), [])
    assert [p.name for p in from_generated(generated, index, settings)] == ["clear_expiry"]
    patched = with_proposals(index, [_accepted(index)])
    assert from_generated(generated, patched, settings) == []
    assert "clear_expiry" in patched.catalog.members_of(_owner(index))
    assert "clear_expiry" not in index.catalog.members_of(_owner(index))  # original untouched
    rejected = _accepted(index).model_copy(update={"ok": False})
    assert "clear_expiry" not in with_proposals(index, [rejected]).catalog.members_of(_owner(index))
    text = proposal_context([_accepted(index)])
    assert "ExceptionEditorPage.clear_expiry" in text and "self.click(self.CLEAR_EXPIRY)" in text


@pytest.mark.parametrize("second_ok", [True, False])
def test_the_test_is_generated_again(
    index: IndexData, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, second_ok: bool
) -> None:
    from tests.test_patch import _generated, _ticketed
    from tests.test_reuse import SCENARIOS
    from ticket2test.generate import pipeline
    from ticket2test.generate.reuse import ReuseDecision
    from ticket2test.validate.report import Finding, ValidationReport

    settings = _settings(tmp_path)
    draft = SCENARIOS["method"][0]
    retrieval = _ticketed(settings, index, draft)
    decision = ReuseDecision("module", "exceptions", False, None, None)
    first = _generated(_uses_clear(), []).model_copy(update={"file_name": EDITOR_TEST})
    second = first.model_copy(update={"review_checklist": ["needs a real run"]})
    bad = Finding(check="names", severity="error", message="x")
    calls: list[tuple[IndexData, str | None, str]] = []

    def fake(*args: Any) -> pipeline.ReuseOutcome:
        calls.append((args[2], args[8], args[9]))
        generated, report = (
            (first, ValidationReport())
            if len(calls) == 1
            else (second, ValidationReport(findings=[] if second_ok else [bad]))
        )
        return pipeline.ReuseOutcome("module", decision, generated=generated, report=report)

    monkeypatch.setattr(pipeline, "_generate_reusing", fake)
    monkeypatch.setattr(pipeline, "propose_gaps", lambda *a: [_accepted(index)])
    outcome = pipeline.generate_reusing(
        draft, retrieval, index, settings, FakeLLMClient([]), "f", "m", STANDIN
    )
    assert len(calls) == 2
    patched, conventions, mode = calls[1]
    assert "clear_expiry" in patched.catalog.members_of(_owner(index))
    assert conventions is not None and "self.click(self.CLEAR_EXPIRY)" in conventions
    assert mode == "module"
    assert outcome.generated is not None
    checklist = outcome.generated.review_checklist
    if second_ok:
        assert outcome.generated is not first and outcome.first_generated is first
        assert [p.member for p in outcome.uses_proposals] == ["clear_expiry"]
        assert any("proposal_clear_expiry.diff" in n for n in checklist)
        assert not any("doesn't fully test" in n for n in checklist)
    else:
        assert outcome.generated.code == first.code and outcome.first_generated is None
        assert any("kept the first: it failed validation" in n for n in outcome.notes)
        assert any("doesn't fully test" in n for n in checklist)


NEW_TEST = (
    "from framework.base_test import BaseTest\n\n\n"
    "class TestNewArea(BaseTest):\n"
    "   def test_new_area_rename(self):\n"
    '      raise NotImplementedError("NEEDS: open the rule editor by name")\n'
)


def _new_generated() -> Any:
    from ticket2test.models.generated import GeneratedTest, TemplateEntryRef

    return GeneratedTest(
        code=NEW_TEST,
        file_name="tests/new_area/test_new_area.py",
        data_file_name="tests/new_area/test_new_area.json",
        data_entries=[],
        data_format="array",
        test_ids=["test_new_area_rename"],
        new_test_ids=["test_new_area_rename"],
        template_entry_ref=TemplateEntryRef(chunk_id="x", entry_key="x"),
        ticket_id="X",
        draft_ref="X/d1",
        retrieved_chunk_ids=[],
        prompt_version="t",
        provider="fake",
        model="fake",
        attempts=1,
        context_tokens=0,
    )


def _row(owner: str, kind: str = "helper", name: str = "open_rule_editor") -> MissingPiece:
    return MissingPiece(
        kind=kind,  # type: ignore[arg-type]
        owner=owner,
        name=name,
        needed_for="open the rule editor by name",
        source="noted",
    )


def test_helper_rows_for_the_new_class_are_split_off(index: IndexData) -> None:
    """Lever B: a helper the writer needs goes on its own new class when it names that class,
    one of its bases, or nothing; page members and other classes' members stay as they are."""
    from ticket2test.proposals.helpers import split_helper_rows

    rows = [
        _row("TestNewArea"),
        _row("BaseTest", name="seed_rules"),
        _row("", name="go_to_rules"),
        _row("nav.rules.list", kind="page_object_member", name="open_first"),
        _row("ExceptionEditorPage", name="clear_all"),
    ]
    keep, helpers = split_helper_rows(rows, _new_generated(), index)
    assert [(c, p.name) for c, p in helpers] == [
        ("TestNewArea", "open_rule_editor"),
        ("TestNewArea", "seed_rules"),
        ("TestNewArea", "go_to_rules"),
    ]
    assert [p.name for p in keep] == ["open_first", "clear_all"]


def test_a_helper_for_the_new_class_is_checked_and_repaired(
    index: IndexData, tmp_path: Path
) -> None:
    """The model's first helper calls a member nothing has: the finding goes back; the fixed
    helper passes the same checks as any proposed member and is kept for the new class."""
    from ticket2test.proposals.apply import NEW_CLASS
    from ticket2test.proposals.helpers import propose_helpers

    bad = "def open_rule_editor(self, name):\n   self.open_the_editor(name)\n"
    good = "def open_rule_editor(self, name):\n   self.nav.rules.list.open(name)\n"
    reply = lambda code: json.dumps(  # noqa: E731
        {"member": "open_rule_editor", "kind": "method", "code": code, "rationale": "nav"}
    )
    client = FakeLLMClient([reply(bad), reply(good)])
    settings = _settings(tmp_path, new_class_helpers=True)
    settings = settings.model_copy(
        update={"paths": settings.paths.model_copy(update={"prompts_dir": REPO_ROOT / "prompts"})}
    )
    [proposal] = propose_helpers(
        [("TestNewArea", _row("TestNewArea"))], _new_generated(), index, settings, client
    )
    assert proposal.ok and proposal.owner_class == f"{NEW_CLASS}TestNewArea"
    assert proposal.attempts == 2 and "self.nav.rules.list.open" in proposal.code
    first_prompt = client.requests[0].messages[1].content
    assert "TestNewArea" in first_prompt and "open the rule editor by name" in first_prompt
    assert "open_the_editor" in client.requests[1].messages[-1].content  # the finding went back

    text = proposal_context([proposal])
    assert "New helpers for your test class" in text and "self.open_rule_editor(...)" in text
    assert "New page-object/helper members" not in text


def test_a_helper_that_only_raises_is_not_accepted(index: IndexData, tmp_path: Path) -> None:
    """A helper whose body only raises NotImplementedError("NEEDS: ...") is a placeholder in a
    method: not accepted, no repair round, the row stays a gap. One with real calls and a
    NEEDS raise for one part is still checked as usual."""
    from ticket2test.proposals.helpers import STUB_FINDING, is_stub, propose_helpers

    stub = (
        'def open_rule_editor(self, name):\n    """Open it."""\n'
        '    raise NotImplementedError("NEEDS: open the rule editor")\n'
    )
    part = (
        "def open_rule_editor(self, name):\n    self.nav.rules.list.open(name)\n"
        '    raise NotImplementedError("NEEDS: pick the tab")\n'
    )
    assert is_stub(stub) and not is_stub(part)
    assert not is_stub("def f(self):\n    pass\n")
    reply = json.dumps(
        {"member": "open_rule_editor", "kind": "method", "code": stub, "rationale": "none"}
    )
    client = FakeLLMClient([reply])
    settings = _settings(tmp_path, new_class_helpers=True)
    settings = settings.model_copy(
        update={"paths": settings.paths.model_copy(update={"prompts_dir": REPO_ROOT / "prompts"})}
    )
    [proposal] = propose_helpers(
        [("TestNewArea", _row("TestNewArea"))], _new_generated(), index, settings, client
    )
    assert not proposal.ok and proposal.findings == [STUB_FINDING]
    assert len(client.requests) == 1


def test_the_pipeline_proposes_a_helper_on_the_new_class_and_writes_the_test_again(
    index: IndexData, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Lever B end to end: the writer's helper row goes to a helper on its new class (not to
    the existing base class's proposals), the test is written again with it, and the review
    checklist names it as new code."""
    from tests.test_patch import _ticketed
    from tests.test_reuse import SCENARIOS
    from ticket2test.generate import pipeline
    from ticket2test.generate.reuse import ReuseDecision
    from ticket2test.models.retrieval import MissingHint
    from ticket2test.proposals.apply import NEW_CLASS
    from ticket2test.validate.report import ValidationReport

    settings = _settings(tmp_path, new_class_helpers=True)
    draft = SCENARIOS["method"][0]
    retrieval = _ticketed(settings, index, draft)
    decision = ReuseDecision("module", "rules", False, None, None)
    row = MissingHint(
        kind="helper", owner="TestNewArea", name="open_rule_editor",
        needed_for="open the rule editor by name",
    )  # fmt: skip
    first = _new_generated().model_copy(update={"noted_missing": [row]})
    helper = "def open_rule_editor(self, name):\n   self.nav.rules.list.open(name)\n"
    second = first.model_copy(
        update={
            "code": NEW_TEST.replace(
                '      raise NotImplementedError("NEEDS: open the rule editor by name")\n',
                "      self.open_rule_editor('a')\n\n   " + helper.replace("\n   ", "\n      "),
            ),
            "noted_missing": [],
        }
    )
    calls: list[str | None] = []

    def fake(*args: Any) -> pipeline.ReuseOutcome:
        calls.append(args[8])
        generated = first if len(calls) == 1 else second
        return pipeline.ReuseOutcome(
            "module", decision, generated=generated, report=ValidationReport()
        )

    accepted = Proposal(
        owner_class=f"{NEW_CLASS}TestNewArea", member="open_rule_editor", kind="method",
        file_path=first.file_name, ok=True, code=helper, rationale="nav.rules.list.open",
    )  # fmt: skip
    given: list[Any] = []
    monkeypatch.setattr(pipeline, "_generate_reusing", fake)
    monkeypatch.setattr(pipeline, "propose_gaps", lambda gaps, *a: given.append(gaps) or [])
    monkeypatch.setattr(pipeline, "propose_helpers", lambda rows, *a: [accepted])
    outcome = pipeline.generate_reusing(
        draft, retrieval, index, settings, FakeLLMClient([]), "f", "m", STANDIN
    )
    assert not given  # the row didn't go to a proposal on the existing base class
    assert len(calls) == 2 and calls[1] is not None
    assert "New helpers for your test class" in calls[1]
    assert [p.member for p in outcome.uses_proposals] == ["open_rule_editor"]
    assert outcome.generated is not None and "def open_rule_editor" in outcome.generated.code
    assert any(
        line.startswith("New helper `open_rule_editor`")
        for line in outcome.generated.review_checklist
    )


def test_helper_checks_send_an_unobservable_helper_back(index: IndexData, tmp_path: Path) -> None:
    """proposals.helper_checks: a helper that always raises after its calls is sent back with
    the finding; the fixed one is accepted. Off, the first is accepted as before."""
    from ticket2test.proposals.helpers import propose_helpers

    dead = (
        "def open_rule_editor(self, name):\n    self.nav.rules.list.open(name)\n"
        '    raise NotImplementedError("NEEDS: pick the tab")\n'
    )
    good = "def open_rule_editor(self, name):\n    self.nav.rules.list.open(name)\n"
    reply = lambda code: json.dumps(  # noqa: E731
        {"member": "open_rule_editor", "kind": "method", "code": code, "rationale": "nav"}
    )
    for checks, attempts in ((True, 2), (False, 1)):
        client = FakeLLMClient([reply(dead), reply(good)])
        settings = _settings(tmp_path, new_class_helpers=True, helper_checks=checks)
        settings = settings.model_copy(
            update={
                "paths": settings.paths.model_copy(update={"prompts_dir": REPO_ROOT / "prompts"})
            }
        )
        [proposal] = propose_helpers(
            [("TestNewArea", _row("TestNewArea"))], _new_generated(), index, settings, client
        )
        assert proposal.ok and proposal.attempts == attempts
        if checks:
            assert "always raises" in client.requests[1].messages[-1].content


def test_with_helper_checks_a_wrapper_becomes_the_call_in_the_test(
    index: IndexData, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """proposals.helper_checks: a helper that only forwards to one existing call is offered to
    the writer as that call; the test written again makes it, and no helper is named as new
    code."""
    from tests.test_patch import _ticketed
    from tests.test_reuse import SCENARIOS
    from ticket2test.generate import pipeline
    from ticket2test.generate.reuse import ReuseDecision
    from ticket2test.models.retrieval import MissingHint
    from ticket2test.proposals.apply import NEW_CLASS
    from ticket2test.validate.report import ValidationReport

    settings = _settings(tmp_path, new_class_helpers=True, helper_checks=True)
    draft = SCENARIOS["method"][0]
    retrieval = _ticketed(settings, index, draft)
    decision = ReuseDecision("module", "rules", False, None, None)
    row = MissingHint(
        kind="helper", owner="TestNewArea", name="open_rule_editor",
        needed_for="open the rule editor by name",
    )  # fmt: skip
    first = _new_generated().model_copy(update={"noted_missing": [row]})
    second = first.model_copy(
        update={
            "code": NEW_TEST.replace(
                '      raise NotImplementedError("NEEDS: open the rule editor by name")\n',
                "      self.nav.rules.list.open('a')\n",
            ),
            "noted_missing": [],
        }
    )
    calls: list[str | None] = []

    def fake(*args: Any) -> pipeline.ReuseOutcome:
        calls.append(args[8])
        generated = first if len(calls) == 1 else second
        return pipeline.ReuseOutcome(
            "module", decision, generated=generated, report=ValidationReport()
        )

    helper = "def open_rule_editor(self, name):\n    self.nav.rules.list.open(name)\n"
    accepted = Proposal(
        owner_class=f"{NEW_CLASS}TestNewArea", member="open_rule_editor", kind="method",
        file_path=first.file_name, ok=True, code=helper, rationale="nav.rules.list.open",
    )  # fmt: skip
    monkeypatch.setattr(pipeline, "_generate_reusing", fake)
    monkeypatch.setattr(pipeline, "propose_gaps", lambda gaps, *a: [])
    monkeypatch.setattr(pipeline, "propose_helpers", lambda rows, *a: [accepted])
    outcome = pipeline.generate_reusing(
        draft, retrieval, index, settings, FakeLLMClient([]), "f", "m", STANDIN
    )
    assert calls[1] is not None and "call `self.nav.rules.list.open(...)`" in calls[1]
    assert "New helpers for your test class" not in calls[1]
    assert [p.member for p in outcome.uses_proposals] == ["open_rule_editor"]
    assert outcome.generated is not None and "def open_rule_editor" not in outcome.generated.code
    assert not any(x.startswith("New helper") for x in outcome.generated.review_checklist)
