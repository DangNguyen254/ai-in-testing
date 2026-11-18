"""The planning step (generate/planner.py) with the fake LLM, on the stand-in: the plan check,
the two capped loops and their counters, and the plan reaching the writer."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from tests.test_generate import GOOD_CODE, STANDIN, TEMPLATE_CHUNK, _draft, _settings
from ticket2test.config import Settings
from ticket2test.generate.planner import (
    check_rows,
    draft_lines,
    make_plan,
    member_verdict,
    plan_context,
    unmade,
)
from ticket2test.index.indexer import IndexData, update_index
from ticket2test.llm import FakeLLMClient
from ticket2test.models.plan import PlanRow


@pytest.fixture(scope="module")
def index(tmp_path_factory: pytest.TempPathFactory) -> IndexData:
    data, _, _ = update_index(STANDIN, _settings(tmp_path_factory.mktemp("idx")))
    return data


def _on(tmp_path: Path, **planner: Any) -> Settings:
    base = _settings(tmp_path)
    return base.model_copy(
        update={
            "generate": base.generate.model_copy(
                update={
                    "planner": base.generate.planner.model_copy(update={"enabled": True, **planner})
                }
            )
        }
    )


def _row(line: str, kind: str, member: str = "", note: str = "read it") -> dict[str, str]:
    return {"line": line, "kind": kind, "member": member, "note": note}


def _step(
    rows: list[dict[str, str]], actions: tuple[tuple[str, str], ...] = (), done: bool = False
) -> str:
    return json.dumps(
        {
            "thought": "looking",
            "actions": [{"tool": t, "arg": a} for t, a in actions],
            "rows": rows,
            "done": done,
        }
    )


FILE = "tests/rules/test_rules.py"
GOOD = [
    _row("P1", "seed"),
    _row("S1", "call", "self.nav.rules.list.select_rule"),
    _row("S2", "call", "self.nav.rules.list.delete_selected"),
    _row("S2", "call", "self.nav.rules.confirm.confirm"),
    _row("S3", "call", "self.nav.top_bar.publish"),
    _row("E", "check", "self.verify_targets"),
]


def test_a_member_is_checked_the_way_a_tests_self_resolves(index: IndexData) -> None:
    assert member_verdict("self.nav.rules.list.delete_selected", "TestRules", index) == "ok"
    assert member_verdict("self.nav.rules.list.delete_selected()", "TestRules", index) == "ok"
    assert member_verdict("self.verify_targets", "TestRules", index) == "ok"  # inherited
    assert member_verdict("self.nav.rules.list.no_such_member", "TestRules", index) == "missing"
    assert member_verdict("self.no_such_helper", "TestRules", index) == "missing"
    # the catalog can't type what a dict returns: not an error
    assert member_verdict("self.params.get", "TestRules", index) == "unknown"
    assert member_verdict("self.nav.rules.list.open", "NoSuchClass", index) == "unknown"
    assert member_verdict("", "TestRules", index) == "no_member"


def test_every_draft_line_gets_a_row_or_a_gap(index: IndexData) -> None:
    lines = draft_lines(_draft())
    assert [label for label, _ in lines] == ["P1", "S1", "S2", "S3", "E"]
    rows = [PlanRow(**r) for r in GOOD if r["line"] != "S3"] + [PlanRow(**_row("S9", "seed"))]
    checked = check_rows(rows, lines, "TestRules", index)
    assert [(r.line, r.verdict) for r in checked if r.verdict != "ok"] == [("S3", "not_planned")]
    assert all(r.line != "S9" for r in checked)  # a line the draft doesn't have is dropped
    assert [r.line for r in checked] == ["P1", "S1", "S2", "S2", "S3", "E"]


def test_a_failing_row_is_sent_back_once_and_counted(index: IndexData, tmp_path: Path) -> None:
    """Round 1: a lookup, then a plan with a member that doesn't exist and a line left out.
    Code sends both back; round 2 fixes them within its small budget."""
    template = next(c for c in index.chunks if c.id == TEMPLATE_CHUNK)
    wrong = [r for r in GOOD if r["line"] not in ("S3", "E")] + [
        _row("E", "check", "self.verify_everything")
    ]
    fake = FakeLLMClient(
        [
            _step([], (("read", "tests/rules/test_rules.py"), ("grep", "def verify_targets"))),
            _step(wrong, done=True),
            _step(GOOD, done=True),
        ]
    )
    plan = make_plan(_draft(), template, "TestRules", FILE, index, _on(tmp_path), fake, STANDIN)
    assert (plan.turns, plan.rounds, plan.stopped) == (3, 2, "done")
    assert plan.sent_back == {"not_planned": 1, "missing": 1} and plan.tool_calls == 2
    assert plan.near_cap  # the last allowed round was used
    assert [r.verdict for r in plan.rows] == ["ok"] * 6
    second, third = (r.messages[1].content for r in fake.requests[1:])
    assert "read('tests/rules/test_rules.py')" in second and "verify_targets" in second
    assert "tests/rules/test_rules.py, lines 1-" in second  # the file itself, numbered
    assert "Its file: tests/rules/test_rules.py" in second
    assert "- E `self.verify_everything`: the class this leads to has no such member" in third
    assert "- S3: no row covers this draft line" in third
    assert "Turn 3 of 8" in third

    text = plan_context(plan, _draft())
    assert "- S1 (Select one rule): call `self.nav.rules.list.select_rule`" in text
    assert "- P1 (A policy with three rules): comes from the entry's data, no call" in text
    assert plan.summary().startswith("done, 3/8 turn(s), 2/2 round(s), near cap yes; call 4")


def test_what_still_fails_after_the_last_round_is_a_gap_not_a_guess(
    index: IndexData, tmp_path: Path
) -> None:
    template = next(c for c in index.chunks if c.id == TEMPLATE_CHUNK)
    wrong = [r for r in GOOD if r["line"] != "E"] + [_row("E", "check", "self.verify_everything")]
    fake = FakeLLMClient([_step(wrong, done=True), _step(wrong, done=True)])
    plan = make_plan(_draft(), template, "TestRules", FILE, index, _on(tmp_path), fake, STANDIN)
    assert (plan.turns, plan.rounds, plan.stopped) == (2, 2, "round_cap")
    last = plan.rows[-1]
    assert (last.line, last.kind, last.verdict) == ("E", "gap", "missing")
    text = plan_context(plan, _draft())
    assert "no member was found for this line (`self.verify_everything` doesn't exist)" in text
    assert "check `self.verify_everything`" not in text


def test_the_turn_budget_is_shared_and_never_exceeded(index: IndexData, tmp_path: Path) -> None:
    """A planner that keeps looking gets ``max_turns`` calls in all, and its last rows count."""
    template = next(c for c in index.chunks if c.id == TEMPLATE_CHUNK)
    looking = [_step(GOOD[:2], (("grep", f"name_{n}"),)) for n in range(10)]
    fake = FakeLLMClient(looking)
    settings = _on(tmp_path, max_turns=3)
    plan = make_plan(_draft(), template, "TestRules", FILE, index, settings, fake, STANDIN)
    assert len(fake.requests) == 3 and plan.turns == 3
    assert plan.stopped == "turn_budget" and plan.near_cap
    assert plan.outputs_dropped == 0 and plan.summary().endswith("3 lookup(s), 0 cut, 0 dropped")
    assert [r.verdict for r in plan.rows].count("not_planned") == 3  # S2, S3, E: gaps


def test_planned_members_the_test_lacks_are_listed(index: IndexData, tmp_path: Path) -> None:
    from ticket2test.models.generated import GeneratedTest

    template = next(c for c in index.chunks if c.id == TEMPLATE_CHUNK)
    rows = [*GOOD, _row("S3", "call", "self.nav.top_bar.reset")]
    fake = FakeLLMClient([_step(rows, done=True)])
    plan = make_plan(_draft(), template, "TestRules", FILE, index, _on(tmp_path), fake, STANDIN)
    assert "publish" in GOOD_CODE and "reset" not in GOOD_CODE
    generated = GeneratedTest.model_construct(
        code=GOOD_CODE, test_ids=["test_rules_delete_keeps_others[first]"], new_test_ids=[]
    )
    assert unmade(plan, generated) == ["self.nav.top_bar.reset"]


def test_the_plan_reaches_the_writer_only_when_switched_on(
    index: IndexData, tmp_path: Path
) -> None:
    from tests.test_patch import _ticketed
    from tests.test_reuse import SCENARIOS
    from ticket2test.generate.pipeline import generate_reusing

    draft = SCENARIOS["method"][0]
    rows = [_row(label, "check", "self.verify_targets") for label, _ in draft_lines(draft)]
    settings = _on(tmp_path)
    fake = FakeLLMClient([_step(rows, done=True)])  # the plan, then generation runs out
    with pytest.raises(Exception, match="exhausted"):
        generate_reusing(
            draft, _ticketed(settings, index, draft), index, settings, fake, "f", "m", STANDIN
        )
    assert "planning one automated test" in fake.requests[0].messages[0].content
    written = "\n".join(m.content for m in fake.requests[-1].messages)
    assert "Plan for the new test" in written and "check `self.verify_targets`" in written

    off = _settings(tmp_path)
    fake = FakeLLMClient([])
    with pytest.raises(Exception, match="exhausted"):
        generate_reusing(draft, _ticketed(off, index, draft), index, off, fake, "f", "m", STANDIN)
    assert len(fake.requests) == 1
    assert all("Plan for the new test" not in m.content for m in fake.requests[-1].messages)


def test_the_tools_read_the_copy_as_text_and_nothing_outside_it(tmp_path: Path) -> None:
    from ticket2test.generate.filetools import FileTools
    from ticket2test.models.plan import PlanAction

    settings = _on(tmp_path, read_lines=20, grep_hits=5)
    tools = FileTools(STANDIN, settings)

    def run(tool: str, arg: str) -> str:
        return tools.run(PlanAction(tool=tool, arg=arg))  # type: ignore[arg-type]

    first = run("read", FILE)
    assert first.startswith(f"{FILE}, lines 1-20 of ") and f"(more: read {FILE}:21-40)" in first
    assert "\n1: " in first and "\n21: " not in first
    part = run("read", f"{FILE}:21-25")
    assert part.startswith(f"{FILE}, lines 21-25 of ") and part.count("\n") == 5
    found = run("grep", "def verify_targets")
    assert "framework/" in found and ": def verify_targets(self" in found
    many = run("grep", "def ")
    assert many.count("\n") == 5 and "more match(es), not shown:" in many.splitlines()[-1]
    only = run("grep", "def test_ @ tests/rules")
    assert all(ln.startswith("tests/rules/") for ln in only.splitlines()[:5])
    assert run("grep", "no_such_thing_anywhere") == "no line matches 'no_such_thing_anywhere'"
    listed = run("list", "tests/rules")
    assert "tests/rules/test_rules.py (" in listed and "__pycache__" not in listed
    assert "tests/" in run("list", ".")
    for outside in ("../README.md", "/etc/passwd", "tests/../../config.yaml"):
        assert run("read", outside).startswith("no such file in the suite")
    assert run("list", "..").startswith("no such folder in the suite")
    assert run("grep", "x @ ../src").startswith("no such folder in the suite")


def test_a_member_the_catalog_cant_type_needs_to_have_been_shown(index: IndexData) -> None:
    lines = draft_lines(_draft())
    rows = [PlanRow(**_row("S1", "call", "self.params.get"))]
    seen = check_rows(rows, lines, "TestRules", index, {"params", "get"})
    assert seen[1].verdict == "unknown"
    unseen = check_rows(rows, lines, "TestRules", index, {"params"})
    assert unseen[1].verdict == "unseen"


def _say(
    rows: list[dict[str, str]] | None = None,
    action: tuple[str, str] | None = None,
    done: bool = False,
) -> str:
    return json.dumps(
        {
            "thought": "noted",
            "action": [{"tool": action[0], "arg": action[1]}] if action else [],
            "done": done,
            "rows": rows or [],
        }
    )


def test_the_conversation_keeps_the_models_own_replies_and_one_lookup_a_turn(
    index: IndexData, tmp_path: Path
) -> None:
    """generate.planner.conversation: each request is the whole conversation so far (API
    messages: the model's earlier replies as assistant turns, each output as a user turn); the
    plan is checked once at the end and failing rows go back in the same conversation."""
    template = next(c for c in index.chunks if c.id == TEMPLATE_CHUNK)
    wrong = [r for r in GOOD if r["line"] != "E"] + [_row("E", "check", "self.verify_everything")]
    fake = FakeLLMClient(
        [
            _say(action=("read", FILE)),
            _say(action=("grep", "def verify_targets")),
            _say(wrong, done=True),
            _say(GOOD, done=True),
        ]
    )
    settings = _on(tmp_path, conversation=True)
    plan = make_plan(_draft(), template, "TestRules", FILE, index, settings, fake, STANDIN)
    assert (plan.turns, plan.rounds, plan.stopped, plan.tool_calls) == (4, 2, "done", 2)
    assert plan.sent_back == {"missing": 1} and [r.verdict for r in plan.rows] == ["ok"] * 6
    first, second, _third, fourth = (r.messages for r in fake.requests)
    assert [m.role for m in first] == ["system", "user"]
    assert "U1: `self." in first[1].content  # the class's usage table is the start
    assert [m.role for m in fourth] == ["system", "user"] + ["assistant", "user"] * 3
    assert fourth[2].content == fake_reply(0) and "tests/rules/test_rules.py" in fourth[3].content
    assert "- E `self.verify_everything`: the class this leads to has no such member" in (
        fourth[-1].content
    )
    assert second[:3] == (*first[:2], second[2])  # the history only grows


def fake_reply(n: int) -> str:
    from ticket2test.models.plan import ConversationStep

    return ConversationStep.model_validate_json(
        _say(action=("read", FILE)) if n == 0 else _say()
    ).model_dump_json()


def test_the_conversation_is_capped_and_its_last_turn_asks_for_the_plan(
    index: IndexData, tmp_path: Path
) -> None:
    template = next(c for c in index.chunks if c.id == TEMPLATE_CHUNK)
    fake = FakeLLMClient([_say(action=("grep", f"name_{n}")) for n in range(10)])
    settings = _on(tmp_path, conversation=True, conversation_turns=3, max_transcript_chars=2000)
    plan = make_plan(_draft(), template, "TestRules", FILE, index, settings, fake, STANDIN)
    assert len(fake.requests) == 3 and (plan.turns, plan.stopped) == (3, "turn_budget")
    assert "This is your last turn" in fake.requests[2].messages[-1].content
    assert all(r.verdict == "not_planned" for r in plan.rows)  # no plan: every line a gap
    assert plan.near_cap


def test_old_outputs_are_cut_first_and_the_models_replies_kept(
    index: IndexData, tmp_path: Path
) -> None:
    template = next(c for c in index.chunks if c.id == TEMPLATE_CHUNK)
    fake = FakeLLMClient(
        [
            _say(action=("read", FILE)),
            _say(action=("read", "framework/base_test.py")),
            _say(GOOD, done=True),
        ]
    )
    settings = _on(tmp_path, conversation=True, max_transcript_chars=2000)
    plan = make_plan(_draft(), template, "TestRules", FILE, index, settings, fake, STANDIN)
    last = fake.requests[-1].messages
    assert last[3].content.startswith("(output removed to fit; what you wrote about it stands)")
    assert last[2].role == "assistant" and "framework/base_test.py" not in last[3].content
    assert "<tool_output>" in last[5].content  # the newest output is never cut
    assert plan.outputs_dropped == 1 and plan.stopped == "done"


def test_with_evidence_required_a_plan_before_looking_goes_back_unread(
    index: IndexData, tmp_path: Path
) -> None:
    template = next(c for c in index.chunks if c.id == TEMPLATE_CHUNK)
    fake = FakeLLMClient(
        [
            _say(GOOD, done=True),  # no lookup yet: not read, no round used
            _say(action=("read", FILE)),
            _say(action=("grep", "def verify_targets")),
            _say(GOOD, done=True),
        ]
    )
    settings = _on(tmp_path, conversation=True, require_evidence=True, min_lookups=2)
    plan = make_plan(_draft(), template, "TestRules", FILE, index, settings, fake, STANDIN)
    assert (plan.turns, plan.rounds, plan.stopped) == (4, 1, "done")
    assert plan.sent_back == {"too_few_lookups": 1}
    assert "Not accepted: the plan came after 0 lookup(s)" in fake.requests[1].messages[-1].content


def test_with_evidence_required_a_gap_needs_a_lookup_about_its_line(
    index: IndexData, tmp_path: Path
) -> None:
    """S3 (publish) planned as a gap with no lookup about it goes back; after a search for
    its words the same gap passes."""
    template = next(c for c in index.chunks if c.id == TEMPLATE_CHUNK)
    lazy = [r for r in GOOD if r["line"] != "S3"] + [_row("S3", "gap", note="not found")]
    fake = FakeLLMClient(
        [
            _say(action=("read", FILE)),
            _say(lazy, done=True),
            _say(action=("grep", "publish")),
            _say(lazy, done=True),
        ]
    )
    settings = _on(tmp_path, conversation=True, require_evidence=True, min_lookups=1)
    plan = make_plan(_draft(), template, "TestRules", FILE, index, settings, fake, STANDIN)
    assert plan.sent_back == {"no_evidence": 1} and plan.stopped == "done"
    assert "- S3: a gap needs a lookup about this line first" in (
        fake.requests[2].messages[-1].content
    )
    assert [r.verdict for r in plan.rows if r.line == "S3"] == ["ok"]


def test_without_evidence_required_a_lazy_gap_passes(index: IndexData, tmp_path: Path) -> None:
    template = next(c for c in index.chunks if c.id == TEMPLATE_CHUNK)
    lazy = [r for r in GOOD if r["line"] != "S3"] + [_row("S3", "gap", note="not found")]
    fake = FakeLLMClient([_say(lazy, done=True)])
    plan = make_plan(
        _draft(),
        template,
        "TestRules",
        FILE,
        index,
        _on(tmp_path, conversation=True),
        fake,
        STANDIN,
    )
    assert (plan.turns, plan.stopped, plan.sent_back) == (1, "done", {})
