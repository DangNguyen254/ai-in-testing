"""Names in a function body, resolved the way the scorer and the suite model read them: ``self``
chains, locals bound to one (or to what a module-level name returns), and module-level names
(the ``MODULE`` prefix). Moved here from ``eval/reference.py`` so the suite model shares it."""

from __future__ import annotations

import ast
import builtins
import sys

from ticket2test.validate.code import dotted

# A call or read through a module-level name (an imported helper function or class, or one the
# test's module defines) is written with this prefix: ``::open_rules(page)`` -> "::open_rules",
# ``page = RulesPage(d)`` then ``page.open()`` -> "::RulesPage().open". About 30% of the real
# references' calls go this way (2026-11-18); C2 saw only ``self`` chains before.
MODULE = "::"
# Plumbing left out of the module-level calls: the standard library, builtins, pytest itself,
# and the usual logger names.
_PLUMBING = frozenset({"pytest", "logger", "log", "LOGGER", "LOG", "logging"})


def _body(fn: ast.FunctionDef) -> list[ast.AST]:
    """The nodes of a function's body (its decorators and signature left out)."""
    return [node for stmt in fn.body for node in ast.walk(stmt)]


def _locals(fn: ast.FunctionDef) -> set[str]:
    a = fn.args
    names = {x.arg for x in [*a.posonlyargs, *a.args, *a.kwonlyargs]}
    names |= {x.arg for x in (a.vararg, a.kwarg) if x is not None}
    for node in _body(fn):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store | ast.Del):
            names.add(node.id)
        elif isinstance(
            node, ast.ExceptHandler | ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef
        ):
            names.add(node.name or "")
        elif isinstance(node, ast.Global | ast.Nonlocal):
            names -= set(node.names)
    return names


def _module_name(name: str, local: set[str]) -> bool:
    return (
        bool(name)
        and name != "self"
        and name not in local
        and not hasattr(builtins, name)
        and name not in sys.stdlib_module_names
        and name not in _PLUMBING
    )


class _Names:
    """Resolves dotted names in a test body: ``self`` chains, locals bound to one or to what a
    module-level name returns, and module-level names (``MODULE`` prefix)."""

    def __init__(self, fn: ast.FunctionDef) -> None:
        self.local = _locals(fn)
        self.bound: dict[str, str] = {}
        for node in _body(fn):
            if not (
                isinstance(node, ast.Assign)
                and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
            ):
                continue
            value = node.value
            called = isinstance(value, ast.Call)
            target = value.func if isinstance(value, ast.Call) else value
            if not isinstance(target, ast.Attribute | ast.Name):
                continue
            name = self.chain(dotted(target), whole=False)
            if name.startswith("self.") or (name.startswith(MODULE) and len(name) > 2):
                self.bound[node.targets[0].id] = name + ("()" if called else "")

    def chain(self, name: str, whole: bool) -> str:
        """``name`` with its head resolved: "self.<...>", MODULE + "<...>", or "" (a plain
        local, a builtin, plumbing). ``whole``: a bound local alone resolves too."""
        head, _, rest = name.partition(".")
        if head in self.bound:
            if rest:
                return f"{self.bound[head]}.{rest}"
            return self.bound[head] if whole else ""
        if head == "self":
            return name
        return MODULE + name if _module_name(head, self.local) else ""
