"""A test for a new area: its scaffold from the framework, not from another area's test.

Found on the golden set's no-template version (docs/design-step-status.md, 2026-11-17): with
no test in the reference's folder, the tool adapted another area's test and brought that
area's class scaffold (the reference's base class in 2 of 30 runs), although the base was in
the framework for 18 of 19 references, and 9 of them were an area base that no remaining test
used, named by a word of the draft's component.

So, by code: an **area base** is a class outside the tests that leads to one of the suite's
base classes, that no test class uses as its base yet, and whose name or module shares a word
with the draft's component. When there is one, the area has no tests: the new test is a new
module whose class inherits that base, and the base's own methods are the area's helpers.
"""

from __future__ import annotations

import ast
import re
from collections import Counter

from ticket2test.config import Settings
from ticket2test.index.catalog import ClassEntry
from ticket2test.index.chunks import is_test_file
from ticket2test.index.indexer import IndexData
from ticket2test.models.draft import TestCaseDraft
from ticket2test.validate.validator import suite_base_classes

_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")


def words(text: str) -> set[str]:
    """``RulesListBase`` / ``framework.rules_base`` / "rule lists" -> lower-case words, plurals
    folded (``rules`` -> ``rule``), three letters or more."""
    out = set()
    for w in re.split(r"[^A-Za-z0-9]+", _CAMEL.sub(" ", text)):
        w = w.lower()
        if len(w) < 3:
            continue
        out.add(w[:-1] if w.endswith("s") and len(w) > 3 else w)
    return out


def used_bases(index: IndexData, settings: Settings) -> set[str]:
    """Qualnames of the classes some test class names as its direct base."""
    catalog = index.catalog
    found: set[str] = set()
    prefix = settings.index.test_class_prefix
    for path, record in index.files.items():
        if record.info is None or not is_test_file(path, settings.index):
            continue
        for cls in record.info.classes:
            if not cls.name.startswith(prefix):
                continue
            for written in cls.bases:
                base = catalog.resolve_type(written, record.info.module)
                if base is not None:
                    found.add(base.qualname)
    return found


def area_base(draft: TestCaseDraft, index: IndexData, settings: Settings) -> ClassEntry | None:
    """The new area's base class, or None when the area has tests (or nothing points to one)."""
    component = draft.markers.component
    if not component or component == "unknown":
        return None
    wanted = words(component)
    catalog = index.catalog
    allowed = set(suite_base_classes(catalog, settings))
    if not allowed or not wanted:
        return None
    used = used_bases(index, settings)
    prefix = settings.index.test_class_prefix
    best: tuple[int, int, str] | None = None
    chosen: ClassEntry | None = None
    for entry in catalog.classes.values():
        if (
            entry.name.startswith(prefix)
            or entry.name in allowed
            or entry.qualname in used
            or is_test_file(entry.file_path, settings.index)
        ):
            continue
        lineage = catalog.mro(entry.qualname)[1:]
        if not any(e.name in allowed for e in lineage):
            continue
        score = len(wanted & (words(entry.name) | words(entry.module)))
        if score == 0:
            continue
        key = (-score, len(entry.name), entry.qualname)
        if best is None or key < best:
            best, chosen = key, entry
    return chosen


def import_line(base: ClassEntry, index: IndexData) -> str | None:
    """How the suite imports the area base: the ``from M import Name`` its own files write most
    often (a module path can hold a folder name that isn't a Python name, e.g. with a hyphen,
    and the suite then imports from a root on its path); else the module path when it is a
    dotted name; else None."""
    seen: Counter[str] = Counter()
    for record in index.files.values():
        for statement in record.info.imports if record.info else []:
            try:
                tree = ast.parse(statement.strip())
            except SyntaxError:
                continue
            for node in tree.body:
                if (
                    isinstance(node, ast.ImportFrom)
                    and node.level == 0
                    and node.module
                    and any(a.name == base.name and a.asname is None for a in node.names)
                ):
                    seen[node.module] += 1
    if seen:
        module = min(seen, key=lambda m: (-seen[m], m))
        return f"from {module} import {base.name}"
    if all(part.isidentifier() for part in base.module.split(".")):
        return f"from {base.module} import {base.name}"
    return None


def area_context(base: ClassEntry, index: IndexData) -> str:
    """What the writer needs to know about the area base: what it is, and its own methods
    (the area's helpers), with their signatures and the first line of their docstrings."""
    record = index.files.get(base.file_path)
    info = record.info if record else None
    cls = next((c for c in info.classes if c.name == base.name), None) if info else None
    line = import_line(base, index)
    where = f"imported with `{line}`" if line else f"module `{base.module}`"
    lines = [
        f"This feature's area has no tests yet. Its base class in the framework is "
        f"`{base.name}` ({where}): the new test class inherits it, not the "
        "template's base class. Use its methods for the steps they cover; the template shows "
        "the suite's style, not this area's steps."
    ]
    if cls is not None and cls.methods:
        lines.append(f"Methods of `{base.name}`:")
        for m in cls.methods:
            args = ", ".join(p.name for p in m.params)
            doc = (m.docstring or "").strip().splitlines()
            lines.append(f"- `{m.name}({args})`" + (f": {doc[0][:120]}" if doc else ""))
    return "\n".join(lines)


def with_area_base(code: str, base: ClassEntry, test_prefix: str, line: str | None) -> str:
    """The generated module's test class inherits the area base (and imports it with ``line``,
    from ``import_line``). Code that doesn't parse, has no single test class, or would need an
    import with no ``line`` to write, is left as written."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return code
    classes = [
        n for n in tree.body if isinstance(n, ast.ClassDef) and n.name.startswith(test_prefix)
    ]
    if len(classes) != 1:
        return code
    cls = classes[0]
    if [ast.unparse(b) for b in cls.bases] == [base.name]:
        return code
    if any((b.end_lineno or b.lineno) != cls.lineno for b in cls.bases) or cls.keywords:
        return code  # bases over several lines, or a metaclass: left as written
    imported = any(
        isinstance(n, ast.ImportFrom) and any((a.asname or a.name) == base.name for a in n.names)
        for n in tree.body
    )
    if not imported and line is None:
        return code
    lines = code.split("\n")
    head = lines[cls.lineno - 1]
    start = head.index(f"class {cls.name}")
    tail = (
        head[head.index(":", start + len(f"class {cls.name}")) :]
        if "(" not in head[start:]
        else head[head.index(")", start) + 1 :]
    )
    lines[cls.lineno - 1] = f"{head[:start]}class {cls.name}({base.name}){tail}"
    if not imported and line is not None:
        after = max(
            (
                n.end_lineno or n.lineno
                for n in tree.body
                if isinstance(n, ast.Import | ast.ImportFrom)
            ),
            default=0,
        )
        lines.insert(after, line)
    return "\n".join(lines)
