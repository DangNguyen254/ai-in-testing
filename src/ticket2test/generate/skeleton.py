"""The class shell a new test module gets, from the suite's own conventions rather than a
borrowed test's class (docs/plan-2026-11-19.md, step 3).

A test class's shell: its bases, its class decorators other than markers, where each marker
sits (module ``pytestmark``, class, or test method), and its setup/teardown methods.
``class_shape`` reads it from a module's code; ``SuiteConventions`` counts the shapes of the
suite's test classes, so a shell can follow what most classes of a scope do; ``build_shell``
writes one; ``with_skeleton`` puts a generated module's test methods into it.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
from pathlib import Path

from ticket2test.config import Settings
from ticket2test.index.indexer import IndexData
from ticket2test.validate.code import dotted

Level = str  # "module" | "class" | "method"


def decorator_name(node: ast.expr) -> str:
    return dotted(node.func if isinstance(node, ast.Call) else node)


def marker_name(node: ast.expr) -> str | None:
    """``pytest.mark.priority("p1")`` -> "priority"; None for any other decorator."""
    name = decorator_name(node)
    return name.rsplit("mark.", 1)[1] if "mark." in name else None


def module_marks(tree: ast.Module) -> list[ast.expr]:
    """The marks of a module's ``pytestmark = [...]`` (or a single mark)."""
    found: list[ast.expr] = []
    for node in tree.body:
        if (
            isinstance(node, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id == "pytestmark" for t in node.targets)
        ):
            value = node.value
            found += list(value.elts) if isinstance(value, ast.List | ast.Tuple) else [value]
    return found


@dataclass
class ClassShape:
    """A test class's shell, by name (never by value)."""

    bases: tuple[str, ...] = ()
    decorators: tuple[str, ...] = ()  # class decorators other than markers, in order
    markers: dict[str, set[Level]] = field(default_factory=dict)  # marker -> where it sits
    scaffold: frozenset[str] = frozenset()  # setup/teardown methods it defines


def class_shape(code: str, class_name: str | None, settings: Settings) -> ClassShape | None:
    """The shape of ``class_name`` in a module (the first test class when None)."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return None
    prefix = settings.index.test_class_prefix
    cls = next(
        (
            n
            for n in tree.body
            if isinstance(n, ast.ClassDef)
            and (n.name == class_name if class_name else n.name.startswith(prefix))
        ),
        None,
    )
    if cls is None:
        return None
    markers: dict[str, set[Level]] = {}
    for node in module_marks(tree):
        if (name := marker_name(node)) is not None:
            markers.setdefault(name, set()).add("module")
    for node in cls.decorator_list:
        if (name := marker_name(node)) is not None:
            markers.setdefault(name, set()).add("class")
    tests = [
        n
        for n in cls.body
        if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef)
        and n.name.startswith(settings.index.test_function_prefix)
    ]
    for fn in tests:
        for node in fn.decorator_list:
            if (name := marker_name(node)) is not None and name != "parametrize":
                markers.setdefault(name, set()).add("method")
    scaffold = set(settings.generate.scaffold_methods)
    return ClassShape(
        bases=tuple(ast.unparse(b) for b in cls.bases),
        decorators=tuple(decorator_name(d) for d in cls.decorator_list if marker_name(d) is None),
        markers=markers,
        scaffold=frozenset(
            n.name for n in cls.body if isinstance(n, ast.FunctionDef) and n.name in scaffold
        ),
    )


def shape_match(output: ClassShape | None, reference: ClassShape | None) -> float:
    """How far an output's shell matches the reference class's, 0..1: the mean of four items:
    the same bases; the same non-marker class decorators; each of the reference's markers at
    the same level(s) (the share of them); the same setup/teardown methods."""
    if output is None or reference is None:
        return 0.0
    markers = (
        sum(output.markers.get(m) == levels for m, levels in reference.markers.items())
        / len(reference.markers)
        if reference.markers
        else float(not output.markers)
    )
    items = [
        float(output.bases == reference.bases),
        float(set(output.decorators) == set(reference.decorators)),
        markers,
        float(output.scaffold == reference.scaffold),
    ]
    return round(sum(items) / len(items), 3)


def read_module(index: IndexData, path: str) -> str | None:
    try:
        return (Path(index.repo_root) / path).read_text(encoding="utf-8")
    except OSError:
        return None
