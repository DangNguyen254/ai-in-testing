"""The class shell a new test module gets, from the suite's own conventions rather than a
borrowed test's class (docs/archive/plan-2026-11-19.md, step 3).

A test class's shell: its bases, its class decorators other than markers, where each marker
sits (module ``pytestmark``, class, or test method), and its setup/teardown methods.
``class_shape`` reads it from a module's code; ``SuiteConventions`` counts the shapes of the
suite's test classes, so a shell can follow what most classes of a scope do; ``build_shell``
writes one; ``with_skeleton`` puts a generated module's test methods into it.
"""

from __future__ import annotations

import ast
import contextlib
import io
import re
import tokenize
from collections import Counter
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
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "pytestmark" for t in node.targets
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


# --- the suite's conventions -----------------------------------------------------------------


@dataclass
class _Seen:
    """One test class of the suite, as the conventions count it."""

    folder: str
    shape: ClassShape
    decorators: dict[str, str]  # name -> source text (non-marker class decorators)
    marks: dict[str, str]  # marker -> source text, wherever it sits
    scaffold: dict[str, str]  # setup/teardown name -> source, as written in the class
    imports: dict[str, str]  # bound name -> import statement of the module
    where: str = ""  # "path::Class", to leave one class out
    habits: Counter[str] = field(default_factory=Counter)  # its test methods' docs/comments


@dataclass
class Shell:
    """What a new test class's shell carries, from the conventions of a scope."""

    scope: str  # "folder" | "suite"
    classes: int  # test classes counted
    bases: tuple[str, ...]
    decorators: list[str]  # source texts, in order
    markers: dict[str, Level]  # marker -> its level in the scope
    marker_texts: dict[str, str]  # marker -> the scope's most common source text
    scaffold: list[str]  # setup/teardown sources (or [] for none)
    scaffold_from: str  # "same base" | "scope" | "none"
    imports: list[str]  # import statements the shell's own names need


def _imports_by_name(tree: ast.Module, code: str) -> dict[str, str]:
    found: dict[str, str] = {}
    for node in tree.body:
        if isinstance(node, ast.Import | ast.ImportFrom):
            text = ast.get_source_segment(code, node) or ""
            for alias in node.names:
                found.setdefault((alias.asname or alias.name).split(".")[0], text)
    return found


def suite_classes(index: IndexData, settings: Settings) -> list[_Seen]:
    """Every test class of the suite with its shell (read from the files)."""
    from pathlib import PurePosixPath

    from ticket2test.index.chunks import is_test_file

    tprefix, cprefix = settings.index.test_function_prefix, settings.index.test_class_prefix
    scaffold = set(settings.generate.scaffold_methods)
    seen: list[_Seen] = []
    for path, record in sorted(index.files.items()):
        if record.info is None or not is_test_file(path, settings.index):
            continue
        code = read_module(index, path)
        if code is None:
            continue
        try:
            tree = ast.parse(code)
        except SyntaxError:
            continue
        imports = _imports_by_name(tree, code)
        comment_lines = _comment_lines(code)
        module_texts = {
            name: ast.get_source_segment(code, node) or ""
            for node in module_marks(tree)
            if (name := marker_name(node)) is not None
        }
        for cls in tree.body:
            if not (isinstance(cls, ast.ClassDef) and cls.name.startswith(cprefix)):
                continue
            methods = [n for n in cls.body if isinstance(n, ast.FunctionDef)]
            if not any(m.name.startswith(tprefix) for m in methods):
                continue
            shape = class_shape(code, cls.name, settings)
            if shape is None:
                continue
            marks = dict(module_texts)
            for node in [*cls.decorator_list, *(d for m in methods for d in m.decorator_list)]:
                name = marker_name(node)
                if name is not None and name != "parametrize":
                    marks.setdefault(name, ast.get_source_segment(code, node) or "")
            seen.append(
                _Seen(
                    folder=str(PurePosixPath(path).parent),
                    shape=shape,
                    decorators={
                        decorator_name(d): ast.get_source_segment(code, d) or ""
                        for d in cls.decorator_list
                        if marker_name(d) is None
                    },
                    marks=marks,
                    scaffold={m.name: _method_text(code, m) for m in methods if m.name in scaffold},
                    imports=imports,
                    where=f"{path}::{cls.name}",
                    habits=_habits(
                        [m for m in methods if m.name.startswith(tprefix)], comment_lines
                    ),
                )
            )
    return seen


_NUMBERED = re.compile(r"^\s*\d+[.)]\s", re.M)


def _comment_lines(code: str) -> set[int]:
    """The line numbers holding a comment."""
    try:
        toks = tokenize.generate_tokens(io.StringIO(code).readline)
        return {t.start[0] for t in toks if t.type == tokenize.COMMENT}
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return set()


def _habits(tests: list[ast.FunctionDef], comment_lines: set[int]) -> Counter[str]:
    """How a class's test methods are written for a reader: docstrings, numbered docstrings,
    comments inside the body."""
    c: Counter[str] = Counter()
    for fn in tests:
        doc = ast.get_docstring(fn) or ""
        c["tests"] += 1
        c["docstring"] += bool(doc)
        c["numbered"] += bool(_NUMBERED.search(doc))
        c["commented"] += any(fn.lineno < n <= (fn.end_lineno or fn.lineno) for n in comment_lines)
    return c


def habits_text(seen: list[_Seen], folder: str | None) -> str:
    """How the tests of ``folder`` (the suite's, when it has none) use docstrings and comments,
    as a line for the writer: the area's habit is the style to follow, for a reader who
    maintains the test (the human, 2026-11-24: style includes being easy to read and keep)."""
    scope = [s for s in seen if folder is not None and s.folder == folder]
    where = "this area's"
    if not scope:
        scope, where = list(seen), "the suite's"
    c: Counter[str] = Counter()
    for s in scope:
        c.update(s.habits)
    n = c["tests"]
    if not n:
        return "no tests to follow: a short docstring only when the steps are not obvious"
    doc = (
        "write a docstring" if c["docstring"] * 2 > n else "no docstring unless the test needs one"
    )
    if c["docstring"] * 2 > n and c["numbered"] * 2 > c["docstring"]:
        doc = "write a docstring as a short numbered list of the steps"
    comment = (
        "a short comment before each group of steps"
        if c["commented"] * 2 > n
        else "no comments unless a step needs explaining"
    )
    pct = {k: round(100 * c[k] / n) for k in ("docstring", "numbered", "commented")}
    return (
        f"of {where} {n} tests, {pct['docstring']}% have a docstring "
        f"({pct['numbered']}% a numbered list of steps) and {pct['commented']}% have "
        f"comments in the body: {doc}; {comment}."
    )


def _method_text(code: str, fn: ast.FunctionDef) -> str:
    """A method with its decorators, dedented to the left margin."""
    import textwrap

    lines = code.splitlines()
    start = min([fn.lineno, *(d.lineno for d in fn.decorator_list)])
    return textwrap.dedent("\n".join(lines[start - 1 : fn.end_lineno]))


def _most(values: list[str]) -> str | None:
    from collections import Counter

    counted = Counter(v for v in values if v)
    return counted.most_common(1)[0][0] if counted else None


def conventions_shell(
    seen: list[_Seen], folder: str | None, bases: tuple[str, ...] | None
) -> Shell | None:
    """The shell a new test class in ``folder`` gets: what most test classes of the folder do
    (the whole suite when the folder has none), on ``bases`` (else the scope's most common).
    A decorator or marker is carried when more than half the scope's classes carry it; each
    marker at the level most of those classes put it; setup/teardown from the classes on the
    same bases, else from the scope."""
    from collections import Counter

    scope = [s for s in seen if folder is not None and s.folder == folder]
    where = "folder"
    if not scope:
        scope, where = list(seen), "suite"
    if not scope:
        return None
    half = len(scope) / 2
    chosen_bases = bases or tuple(Counter(s.shape.bases for s in scope).most_common(1)[0][0])
    names = Counter(n for s in scope for n in s.decorators)
    decorator_names = [n for n, k in names.items() if k > half]
    orders = Counter(
        tuple(n for n in s.shape.decorators if n in decorator_names)
        for s in scope
        if set(decorator_names) <= set(s.shape.decorators)
    )
    ordered = list(orders.most_common(1)[0][0]) if orders else decorator_names
    decorators = [_most([s.decorators.get(n, "") for s in scope]) or n for n in ordered]
    marker_count = Counter(m for s in scope for m in s.shape.markers)
    markers: dict[str, Level] = {}
    for marker, k in marker_count.items():
        if k <= half:
            continue
        levels = Counter(
            lvl
            for s in scope
            if marker in s.shape.markers
            for lvl in s.shape.markers[marker]
            if not (lvl == "method" and len(s.shape.markers[marker]) > 1)
        )
        markers[marker] = levels.most_common(1)[0][0]
    texts = {m: _most([s.marks.get(m, "") for s in scope]) or "" for m in markers}
    # Setup/teardown: what most classes on the same bases do, those of the scope first, and
    # "none" counts as a form (2026-11-24: counting only classes that have one, suite-wide,
    # gave every shell a setup; the shell's setup matched the reference on 0 of 9 real pairs).
    in_scope = [s for s in scope if s.shape.bases == chosen_bases]
    on_base = in_scope or [s for s in seen if s.shape.bases == chosen_bases]
    source, from_ = (on_base, "same base") if on_base else (scope, "scope")
    forms = Counter(tuple(sorted(s.scaffold)) for s in source)
    scaffold: list[str] = []
    if forms and forms.most_common(1)[0][0]:
        wanted = forms.most_common(1)[0][0]
        scaffold = [
            _most([s.scaffold.get(n, "") for s in source if tuple(sorted(s.scaffold)) == wanted])
            or ""
            for n in wanted
        ]
    else:
        from_ = "none"
    roots = {d.split("(", 1)[0].split(".")[0].lstrip("@") for d in decorators}
    for text in [*decorators, *texts.values()]:  # names in their arguments too (2026-11-24)
        with contextlib.suppress(SyntaxError):
            roots |= {
                n.id for n in ast.walk(ast.parse(text.lstrip("@"))) if isinstance(n, ast.Name)
            }
    roots |= {"pytest"} if markers else set()
    roots |= {b.split(".")[0] for b in chosen_bases}
    for method in scaffold:  # names the setup/teardown use
        with contextlib.suppress(SyntaxError):
            roots |= {n.id for n in ast.walk(ast.parse(method)) if isinstance(n, ast.Name)}
    sources = [*scope, *on_base]
    imports = [
        line
        for root in sorted(roots)
        if (line := _most([s.imports.get(root, "") for s in sources])) is not None
    ]
    return Shell(
        scope=where,
        classes=len(scope),
        bases=chosen_bases,
        decorators=decorators,
        markers=markers,
        marker_texts=texts,
        scaffold=[s for s in scaffold if s],
        scaffold_from=from_,
        imports=list(dict.fromkeys(imports)),
    )


def mark_text(name: str, scope_text: str, values: dict[str, str]) -> str:
    """A marker's source: the scope's own spelling, with the value chosen for this test when
    there is one (``marker_values``)."""
    if name not in values:
        return scope_text or f"pytest.mark.{name}"
    prefix = scope_text.split("mark.", 1)[0] + "mark." if "mark." in scope_text else "pytest.mark."
    return f'{prefix}{name}("{values[name]}")'


def render_shell(shell: Shell, class_name: str, values: dict[str, str], indent: int) -> str:
    """The module head and the class shell (no test methods; a ``pass`` body when it has no
    setup/teardown): imports, module-level markers, class decorators and class-level markers,
    the class line, setup/teardown."""
    import textwrap

    pad = " " * indent
    module = [m for m, lvl in shell.markers.items() if lvl == "module"]
    on_class = [m for m, lvl in shell.markers.items() if lvl == "class"]
    lines = [*shell.imports, "", ""]
    if module:
        marks = ", ".join(mark_text(m, shell.marker_texts.get(m, ""), values) for m in module)
        lines += [f"pytestmark = [{marks}]", "", ""]
    lines += [f"@{d}" for d in shell.decorators]
    lines += [f"@{mark_text(m, shell.marker_texts.get(m, ''), values)}" for m in on_class]
    bases = f"({', '.join(shell.bases)})" if shell.bases else ""
    lines.append(f"class {class_name}{bases}:")
    body = [textwrap.indent(m, pad) for m in shell.scaffold]
    lines.append("\n\n".join(body) if body else f"{pad}pass")
    return "\n".join(lines) + "\n"


def place_markers(code: str, shell: Shell, values: dict[str, str], settings: Settings) -> str:
    """The generated test class's methods with markers where the shell keeps them: a marker
    the shell puts at module or class level is taken off the methods; a method-level marker
    with a value chosen for this test is set to that value. The class's own decorators go
    (the shell has its own). Code that doesn't parse is returned as it is."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return code
    prefix = settings.index.test_function_prefix
    lines = code.splitlines()
    drop: set[int] = set()  # line numbers (1-based) of decorators to remove
    edits: dict[int, str] = {}
    before: dict[int, list[str]] = {}  # line number -> lines to insert before it
    on_methods = [m for m, lvl in shell.markers.items() if lvl == "method" and m in values]
    for cls in (n for n in tree.body if isinstance(n, ast.ClassDef)):
        for d in cls.decorator_list:
            drop.update(range(d.lineno, (d.end_lineno or d.lineno) + 1))
        for fn in cls.body:
            if not (isinstance(fn, ast.FunctionDef) and fn.name.startswith(prefix)):
                continue
            present = {marker_name(d) for d in fn.decorator_list}
            first = min([fn.lineno, *(d.lineno for d in fn.decorator_list)])
            lead = lines[first - 1][: len(lines[first - 1]) - len(lines[first - 1].lstrip())]
            before[first] = [
                f"{lead}@{mark_text(m, shell.marker_texts.get(m, ''), values)}"
                for m in on_methods
                if m not in present
            ]
            for d in fn.decorator_list:
                name = marker_name(d)
                if name is None or name == "parametrize":
                    continue
                level = shell.markers.get(name)
                if level in ("module", "class"):
                    drop.update(range(d.lineno, (d.end_lineno or d.lineno) + 1))
                elif name in values and d.lineno == d.end_lineno:
                    old = lines[d.lineno - 1]
                    lead = old[: len(old) - len(old.lstrip())]
                    edits[d.lineno] = f"{lead}@{mark_text(name, ast.unparse(d), values)}"
    kept: list[str] = []
    for n, line in enumerate(lines, 1):
        kept += before.get(n, [])
        if n not in drop:
            kept.append(edits.get(n, line))
    return "\n".join(kept) + "\n"
