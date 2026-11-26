"""Checks on a helper written for the new test class, from the helper verdict (2026-11-26).

The suite-reading session judged the 16 helpers the tool wrote (``docs/MEASUREMENTS.md`` 3.16):
the tests read and mean better with them, but a third of the helpers were wrong, for three
reasons code can see. Each is a finding sent back to the helper writer, so it can fix the helper
(the proposal stays a gap when it can't):

- **Arguments**: a call inside the helper doesn't fit the definition it calls (too many
  positional arguments, a keyword the definition doesn't take, a required one missing, an
  instance method called on its class). Read from the suite's own code; a call whose definition
  can't be found, or with ``*args`` / ``**kwargs`` at the call, is not judged.
- **Effect**, for a helper the test relies on (a check helper, ``verify_``, ``check_``, ...,
  or one whose value the test reads): it can't finish (an unconditional ``raise`` among its
  steps), returns nothing where the test reads a value, a check that neither asserts nor
  returns, or builds a value and drops it. An action helper that does its steps and leaves one
  part as a NEEDS is a visible gap and passes (narrowed after the free replay, 3.16/3.18: the
  unconditional-raise rule flagged 5 of the 10 helpers the judge found sound, and "drops a
  value" was the one false alarm on the references' own 29 helpers).
- **Wrapper**: a helper that only forwards to one existing call is not a helper; the test should
  make that call itself (``wrapped_call``; the writer is told so, ``proposals.apply``).
"""

from __future__ import annotations

import ast
import textwrap

from ticket2test.index.indexer import IndexData

CHECK_WORDS = ("verify", "check", "assert", "validate", "expect", "ensure", "confirm")


def parse_helper(code: str) -> ast.FunctionDef | None:
    try:
        tree = ast.parse(textwrap.dedent(code).strip("\n"))
    except SyntaxError:
        return None
    return next((n for n in tree.body if isinstance(n, ast.FunctionDef)), None)


# --- arguments --------------------------------------------------------------------------------


def _function_args(code: str) -> tuple[ast.arguments, list[str]] | None:
    """A definition's arguments and its decorators' last names, from its source."""
    fn = parse_helper(code)
    if fn is None:
        return None
    decorators = [ast.unparse(d).split("(")[0].rsplit(".", 1)[-1] for d in fn.decorator_list]
    return fn.args, decorators


class _Defs:
    """Definitions in the suite, looked up by what a helper's calls name."""

    def __init__(self, index: IndexData, test_code: str) -> None:
        self.index = index
        self.catalog = index.catalog
        self.functions: dict[str, str] = {}  # module.function -> code
        self.methods: dict[str, str] = {}  # module.Class.method -> code
        for record in index.files.values():
            info = record.info
            if info is None:
                continue
            for f in info.functions:
                self.functions[f"{info.module}.{f.name}"] = f.code
            for c in info.classes:
                for m in c.methods:
                    self.methods[f"{info.module}.{c.name}.{m.name}"] = m.code
        self.test_names: dict[str, str] = {}  # what the test module's imports bind
        try:
            tree = ast.parse(test_code)
        except SyntaxError:
            tree = ast.Module(body=[], type_ignores=[])
        for node in tree.body:
            if isinstance(node, ast.ImportFrom) and node.module:
                for alias in node.names:
                    self.test_names[alias.asname or alias.name] = self._target(
                        node.module, alias.name
                    )

    def _target(self, module: str, name: str) -> str:
        found = self.catalog.imported(module, name)
        return found or f"{module}.{name}"

    def method(self, cls: str, name: str) -> tuple[ast.arguments, list[str]] | None:
        for entry in self.catalog.mro(cls):
            code = self.methods.get(f"{entry.module}.{entry.name}.{name}")
            if code is not None:
                return _function_args(code)
        return None

    def callable_named(self, qualname: str) -> tuple[str, tuple[ast.arguments, list[str]] | None]:
        """("class", its ``__init__``) or ("function", its arguments) or ("", None)."""
        if qualname in self.catalog.classes:
            return "class", self.method(qualname, "__init__")
        code = self.functions.get(qualname)
        return ("function", _function_args(code)) if code is not None else ("", None)


def _mismatch(args: ast.arguments, call: ast.Call, bound: bool) -> str:
    """What doesn't fit, or ""; ``bound``: the first parameter is filled by the instance."""
    if any(isinstance(a, ast.Starred) for a in call.args) or any(
        k.arg is None for k in call.keywords
    ):
        return ""
    positional = [*args.posonlyargs, *args.args]
    if bound and positional:
        positional = positional[1:]
    names = [a.arg for a in positional]
    kwonly = [a.arg for a in args.kwonlyargs]
    if args.vararg is None and len(call.args) > len(names):
        return f"{len(call.args)} positional arguments, it takes at most {len(names)}"
    given = {k.arg for k in call.keywords if k.arg is not None}
    if args.kwarg is None:
        unknown = sorted(g for g in given if g not in names[len(call.args) :] and g not in kwonly)
        if unknown:
            return f"no parameter named {', '.join(unknown)}"
    first_default = len(names) - len(args.defaults)
    missing = [
        n
        for i, n in enumerate(names)
        if i >= len(call.args) and i < first_default and n not in given
    ]
    missing += [
        a.arg
        for a, d in zip(args.kwonlyargs, args.kw_defaults, strict=False)
        if d is None and a.arg not in given
    ]
    return f"missing {', '.join(missing)}" if missing else ""


def _signature(args: ast.arguments) -> str:
    return f"({ast.unparse(args)})"


def argument_findings(
    fn: ast.FunctionDef, test_code: str, index: IndexData, base: str
) -> list[str]:
    """Calls inside the helper that don't fit the suite's definitions."""
    defs = _Defs(index, test_code)
    local: dict[str, str] = {}  # names the helper's own imports bind
    for node in ast.walk(fn):
        if isinstance(node, ast.ImportFrom) and node.module:
            for alias in node.names:
                local[alias.asname or alias.name] = defs._target(node.module, alias.name)
    own: dict[str, ast.FunctionDef] = {}
    try:
        for node in ast.parse(test_code).body:
            if isinstance(node, ast.ClassDef):
                own |= {m.name: m for m in node.body if isinstance(m, ast.FunctionDef)}
    except SyntaxError:
        pass

    def named(name: str) -> str | None:
        return local.get(name) or defs.test_names.get(name)

    out: list[str] = []
    for call in (n for n in ast.walk(fn) if isinstance(n, ast.Call)):
        f = call.func
        text = ast.unparse(f)
        found: tuple[ast.arguments, list[str]] | None = None
        bound = True
        if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == "self":
            if f.attr in own and f.attr != fn.name:
                decorators = [
                    ast.unparse(d).split("(")[0].rsplit(".", 1)[-1]
                    for d in own[f.attr].decorator_list
                ]
                found = (own[f.attr].args, decorators)
            elif base:
                found = defs.method(base, f.attr)
        elif isinstance(f, ast.Name) and named(f.id):
            kind, found = defs.callable_named(named(f.id) or "")
            bound = kind == "class"
        elif isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and named(f.value.id):
            owner = named(f.value.id) or ""
            if owner in index.catalog.classes:
                found = defs.method(owner, f.attr)
                if found is not None:
                    decorators = found[1]
                    if "staticmethod" in decorators:
                        bound = False
                    elif "classmethod" not in decorators:
                        out.append(
                            f"`{text}` is an instance method: call it on an instance "
                            f"(`{f.value.id}(...).{f.attr}(...)`), not on the class"
                        )
                        continue
        elif (
            isinstance(f, ast.Attribute)
            and isinstance(f.value, ast.Call)
            and isinstance(f.value.func, ast.Name)
            and named(f.value.func.id) in index.catalog.classes
        ):
            found = defs.method(named(f.value.func.id) or "", f.attr)
        if found is None:
            continue
        args, decorators = found
        if "property" in decorators:
            continue
        if "staticmethod" in decorators:
            bound = False
        problem = _mismatch(args, call, bound)
        if problem:
            out.append(
                f"`{ast.unparse(call)}` doesn't fit its definition `{text}{_signature(args)}`: "
                f"{problem}"
            )
    return out


# --- effect -----------------------------------------------------------------------------------


def _own_nodes(fn: ast.FunctionDef) -> list[ast.AST]:
    """The helper's nodes, without nested functions and classes."""
    out: list[ast.AST] = []
    todo: list[ast.AST] = list(fn.body)
    while todo:
        node = todo.pop()
        out.append(node)
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef | ast.Lambda):
            continue
        todo.extend(ast.iter_child_nodes(node))
    return out


def _asserts(nodes: list[ast.AST], assertion_objects: list[str]) -> bool:
    for node in nodes:
        if isinstance(node, ast.Assert):
            return True
        if isinstance(node, ast.Call):
            text = ast.unparse(node.func)
            last = text.rsplit(".", 1)[-1]
            if any(text.startswith(f"{o}.") for o in assertion_objects):
                return True
            if last.startswith(CHECK_WORDS) or last == "fail":
                return True  # passes the check on to a member that does it
        if isinstance(node, ast.If | ast.While) and any(
            isinstance(s, ast.Raise) for s in ast.walk(node)
        ):
            return True
    return False


def effect_findings(fn: ast.FunctionDef, test_code: str, assertion_objects: list[str]) -> list[str]:
    """A helper the test can't observe: see the module docstring."""
    nodes = _own_nodes(fn)
    returns = any(isinstance(n, ast.Return) and n.value is not None for n in nodes)
    out: list[str] = []
    body = [
        s for s in fn.body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))
    ]
    try:
        tree = ast.parse(test_code)
    except SyntaxError:
        tree = ast.Module(body=[], type_ignores=[])
    statements = {
        id(s.value) for s in ast.walk(tree) if isinstance(s, ast.Expr)
    }  # calls whose value nobody reads
    used_for_value = any(
        isinstance(n, ast.Call)
        and isinstance(n.func, ast.Attribute)
        and n.func.attr == fn.name
        and id(n) not in statements
        for n in ast.walk(tree)
    )
    is_check = fn.name.startswith(CHECK_WORDS)
    # An action helper that does its steps and leaves one part as a NEEDS is a visible gap the
    # judge kept (MEASUREMENTS 3.16); a check or a value the test reads that never comes is not.
    depends = is_check or used_for_value
    if depends and any(isinstance(s, ast.Raise) for s in body):
        out.append(
            "it always raises, so the test that relies on it can never pass: do every part "
            "with listed members, or leave the whole step as the test's NEEDS"
        )
    if used_for_value and not returns:
        out.append("the test uses its value, but it returns nothing: return what the test reads")
    checks = _asserts(nodes, assertion_objects)
    if is_check and not checks and not returns:
        out.append(
            "it is a check by its name but neither asserts (with the assertion object) nor "
            "returns what the test asserts, so it can't fail"
        )
    stored = {
        n.id
        for n in nodes
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) and not n.id.startswith("_")
    }
    read = {n.id for n in nodes if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
    dropped = sorted(stored - read)
    if depends and dropped and not returns and not checks:
        out.append(
            f"it builds {', '.join(dropped)} and never uses it: return it, check it, or drop it"
        )
    return out


# --- wrapper ----------------------------------------------------------------------------------


def wrapped_call(code: str) -> str | None:
    """The one call a helper only forwards to (its parameters and constants passed on), as
    written; None when it does more."""
    fn = parse_helper(code)
    if fn is None:
        return None
    body = [
        s
        for s in fn.body
        if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))
        and not isinstance(s, ast.Import | ast.ImportFrom)
    ]
    if len(body) != 1:
        return None
    stmt = body[0]
    value = stmt.value if isinstance(stmt, ast.Expr | ast.Return) else None
    if not isinstance(value, ast.Call):
        return None
    params = {a.arg for a in [*fn.args.posonlyargs, *fn.args.args, *fn.args.kwonlyargs]}
    params.discard("self")
    passed = [*value.args, *(k.value for k in value.keywords)]
    if not all(
        isinstance(a, ast.Constant) or (isinstance(a, ast.Name) and a.id in params) for a in passed
    ):
        return None
    if isinstance(value.func, ast.Attribute) and isinstance(value.func.value, ast.Call):
        return None  # builds an object first: more than forwarding
    return ast.unparse(value.func)
