"""Checks on a helper written for the new test class (2026-11-26, from the helper verdict):
calls that fit the suite's definitions, an effect the test can observe, wrappers replaced by
the call they forward to."""

from __future__ import annotations

from tests.test_nearbase import built  # noqa: F401  (the module fixture)
from ticket2test.config import Settings
from ticket2test.index.indexer import IndexData
from ticket2test.models.proposal import Proposal
from ticket2test.proposals.apply import NEW_CLASS, direct_call, proposal_context
from ticket2test.proposals.helper_checks import (
    argument_findings,
    effect_findings,
    parse_helper,
    wrapped_call,
)
from ticket2test.suitemodel.build import SuiteModel

BASE = "framework.base.StockBase"
TEST = (
    "from framework.base import StockBase\n"
    "from framework.store import wait_for_sync\n\n\n"
    "class TestStockAdd(StockBase):\n"
    "    def test_add(self):\n"
    "        self.add_stock('x')\n"
    "        count = self.stock_count()\n"
    "        self.check.assertEqual(count, 1)\n"
)
CHECK = ["self.check"]


def _args(code: str, index: IndexData) -> list[str]:
    fn = parse_helper(code)
    assert fn is not None
    return argument_findings(fn, TEST, index, BASE)


def test_calls_are_checked_against_their_definitions(
    built: tuple[SuiteModel, IndexData, Settings],  # noqa: F811
) -> None:
    _, index, _ = built
    good = (
        "def add_stock(self, name):\n"
        "    from framework.store import StockManager\n"
        "    StockManager().add_item(name, count=1)\n"
        "    wait_for_sync(timeout=5)\n"
        "    self.clean()\n"
    )
    assert _args(good, index) == []
    [missing] = _args(good.replace("add_item(name, count=1)", "add_item(name)"), index)
    assert "missing count" in missing
    [keyword] = _args(good.replace("timeout=5", "seconds=5"), index)
    assert "no parameter named seconds" in keyword
    [many] = _args(good.replace("self.clean()", "self.clean(1)"), index)
    assert "1 positional arguments, it takes at most 0" in many
    [unbound] = _args(good.replace("StockManager().add_item", "StockManager.add_item"), index)
    assert "instance method" in unbound
    # a call whose definition isn't in the suite, or with *args, isn't judged
    assert (
        _args("def h(self, a):\n    print(*a)\n    len(a)\n    self.unknown(1, 2)\n", index) == []
    )


def _effect(code: str, test: str = TEST) -> list[str]:
    fn = parse_helper(code)
    assert fn is not None
    return effect_findings(fn, test, CHECK)


def test_a_helper_the_test_can_observe() -> None:
    assert _effect("def add_stock(self, name):\n    self.clean()\n") == []
    needs = '    raise NotImplementedError("NEEDS: x")\n'
    # an action helper leaving one part as a NEEDS is a visible gap, kept
    assert _effect("def add_stock(self, name):\n    self.clean()\n" + needs) == []
    # a check, or a value the test reads, that can never come is not
    [raises, _] = _effect("def stock_count(self):\n    self.clean()\n" + needs)
    assert "always raises" in raises
    # raising on a condition is a check, not a dead end
    assert _effect("def add_stock(self, n):\n    if not n:\n        raise ValueError(n)\n") == []
    [no_value] = _effect("def stock_count(self):\n    self.clean()\n")
    assert "returns nothing" in no_value
    assert _effect("def stock_count(self):\n    return 1\n") == []
    verify = "def verify_stock(self, name):\n    rows = self.rows(name)\n"
    found = _effect(verify)
    assert any("can't fail" in f for f in found) and any("builds rows" in f for f in found)
    assert _effect(verify + "    self.check.assertIn(name, rows)\n") == []
    assert _effect(verify + "    self.validate_rows(rows)\n") == []  # passed on to a check
    # an action helper keeping a value it doesn't use is not judged
    assert _effect("def add_stock(self, name):\n    rows = self.rows(name)\n") == []


def test_a_wrapper_is_offered_as_the_call_it_forwards_to() -> None:
    assert (
        wrapped_call("def h(self, name):\n    self.nav.rules.open(name)\n") == "self.nav.rules.open"
    )
    assert wrapped_call("def h(self):\n    return wait_for_sync(timeout=3)\n") == "wait_for_sync"
    assert wrapped_call("def h(self, n):\n    self.a(n)\n    self.b(n)\n") is None
    assert wrapped_call("def h(self, n):\n    StockManager().add_item(n, 1)\n") is None
    assert wrapped_call("def h(self, n):\n    self.a(n.upper())\n") is None
    wrapper = Proposal(
        owner_class=f"{NEW_CLASS}TestStockAdd",
        member="sync_stock",
        kind="method",
        file_path="t.py",
        needed_for="wait for the stock to sync",
        ok=True,
        code="def sync_stock(self):\n    wait_for_sync(timeout=3)\n",
    )
    assert direct_call(wrapper) == "wait_for_sync"
    text = proposal_context([wrapper], wrappers=True)
    assert "no helper is needed; call `wait_for_sync(...)`" in text
    assert "New helpers for your test class" not in text
    assert "New helpers for your test class" in proposal_context([wrapper])
