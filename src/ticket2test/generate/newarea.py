"""A test for a new area: its scaffold from the framework, not from another area's test.

Found on the golden set's no-template version (docs/archive/design-step-status.md, 2026-11-17): with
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
from pathlib import Path, PurePosixPath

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


def import_line(base: ClassEntry, index: IndexData, test_folder: str | None = None) -> str | None:
    """How a new test in ``test_folder`` imports the area base, first that applies:
    - the ``from M import Name`` the suite's own files write most often;
    - pytest's own rule (its default "prepend" import mode): a test file's first folder that
      is not a package (no ``__init__.py``) is put on the import path, so a module there, or
      in a package below it, is imported by its path from that folder;
    - a relative import when the test's folder is a package holding the base;
    - the base's module path with one of the suite's import roots taken off (``import_roots``:
      a module under a folder whose name isn't a Python name, e.g. with a hyphen);
    - the module path itself when it is a dotted name;
    else None."""
    seen: Counter[str] = Counter()
    for node in _absolute_from_imports(index):
        if any(a.name == base.name and a.asname is None for a in node.names):
            seen[node.module or ""] += 1
    if seen:
        module = min(seen, key=lambda m: (-seen[m], m))
        return f"from {module} import {base.name}"
    if test_folder is not None:
        local = _from_test_basedir(base, index, test_folder)
        if local is not None:
            return f"from {local} import {base.name}"
        relative = _relative_in_package(base, index, test_folder)
        if relative is not None:
            return f"from {relative} import {base.name}"
    for root in import_roots(index):
        if base.module.startswith(f"{root}."):
            rest = base.module[len(root) + 1 :]
            if all(part.isidentifier() for part in rest.split(".")):
                return f"from {rest} import {base.name}"
    if all(part.isidentifier() for part in base.module.split(".")):
        return f"from {base.module} import {base.name}"
    return None


def _from_test_basedir(base: ClassEntry, index: IndexData, test_folder: str) -> str | None:
    """The base's module as pytest's prepend mode makes it importable from a test in
    ``test_folder``: relative to the test's basedir (its first folder upwards with no
    ``__init__.py``); None when the base isn't below that folder or the path isn't Python."""
    root = Path(index.repo_root)
    folder = PurePosixPath(test_folder.strip("/"))
    while str(folder) not in ("", ".") and (root / folder / "__init__.py").is_file():
        folder = folder.parent
    base_path = PurePosixPath(base.file_path)
    try:
        rest = base_path.relative_to(folder) if str(folder) not in ("", ".") else base_path
    except ValueError:
        return None
    parts = [*rest.parent.parts, rest.stem] if rest.stem != "__init__" else [*rest.parent.parts]
    if not parts or not all(p.isidentifier() for p in parts):
        return None
    return ".".join(parts)


def _relative_in_package(base: ClassEntry, index: IndexData, test_folder: str) -> str | None:
    """``.module`` when the test's folder is a package and the base sits in it or below it
    (a package whose path above can't be written as a dotted name still imports relatively)."""
    root = Path(index.repo_root)
    folder = PurePosixPath(test_folder.strip("/"))
    if not (root / folder / "__init__.py").is_file():
        return None
    try:
        rest = PurePosixPath(base.file_path).relative_to(folder)
    except ValueError:
        return None
    parts = [*rest.parent.parts, rest.stem]
    if rest.stem == "__init__" or not all(p.isidentifier() for p in parts):
        return None
    return "." + ".".join(parts)


def import_roots(index: IndexData) -> list[str]:
    """The folder prefixes the suite's imports leave out, most used first: ``from a.b import x``
    written where the file is module ``root.a.b`` makes ``root`` an import root."""
    modules = {r.info.module for r in index.files.values() if r.info}
    by_tail: dict[str, list[str]] = {}
    for module in modules:
        parts = module.split(".")
        for i in range(1, len(parts)):
            by_tail.setdefault(".".join(parts[i:]), []).append(".".join(parts[:i]))
    roots: Counter[str] = Counter()
    for node in _absolute_from_imports(index):
        name = node.module or ""
        if name in modules:
            continue  # imported by its full path: no root left out
        for root in by_tail.get(name, []):
            roots[root] += 1
    return sorted(roots, key=lambda r: (-roots[r], r))


def _absolute_from_imports(index: IndexData) -> list[ast.ImportFrom]:
    found: list[ast.ImportFrom] = []
    for record in index.files.values():
        for statement in record.info.imports if record.info else []:
            try:
                tree = ast.parse(statement.strip())
            except SyntaxError:
                continue
            found += [
                n for n in tree.body if isinstance(n, ast.ImportFrom) and n.level == 0 and n.module
            ]
    return found


def area_context(base: ClassEntry, index: IndexData, test_folder: str | None = None) -> str:
    """What the writer needs to know about the area base: what it is, and its own methods
    (the area's helpers), with their signatures and the first line of their docstrings."""
    record = index.files.get(base.file_path)
    info = record.info if record else None
    cls = next((c for c in info.classes if c.name == base.name), None) if info else None
    line = import_line(base, index, test_folder)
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


def area_facts(base: ClassEntry, index: IndexData, test_folder: str | None = None) -> str:
    """The confirmed area as facts only, for a prompt that says what to do with them
    (``{{area}}`` in generate_v7): the base class, how it is imported, the folder, and its own
    methods with their signatures and the first line of their docstrings."""
    record = index.files.get(base.file_path)
    info = record.info if record else None
    cls = next((c for c in info.classes if c.name == base.name), None) if info else None
    line = import_line(base, index, test_folder)
    lines = [
        f"Base class: `{base.name}`",
        f"Import: `{line}`" if line else f"Module: `{base.module}`",
    ]
    if test_folder:
        lines.append(f"Folder of the new test: `{test_folder}`")
    if cls is not None and cls.methods:
        lines.append(f"Methods of `{base.name}`:")
        for m in cls.methods:
            args = ", ".join(p.name for p in m.params)
            doc = (m.docstring or "").strip().splitlines()
            lines.append(f"- `{m.name}({args})`" + (f": {doc[0][:120]}" if doc else ""))
    return "\n".join(lines)


def with_area_base(code: str, base: ClassEntry, test_prefix: str, line: str | None) -> str:
    """Every test class of the generated module inherits the area base (imported with ``line``,
    from ``import_line``, also when a class already names the base without importing it). Code
    that doesn't parse, has nothing to change, or would need an import with no ``line`` to
    write, is left as written; so is a class whose bases span
    lines or carry a keyword (a metaclass)."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return code
    todo = [
        n
        for n in tree.body
        if isinstance(n, ast.ClassDef)
        and n.name.startswith(test_prefix)
        and [ast.unparse(b) for b in n.bases] != [base.name]
        and not n.keywords
        and all((b.end_lineno or b.lineno) == n.lineno for b in n.bases)
    ]
    imported = any(
        isinstance(n, ast.ImportFrom) and any((a.asname or a.name) == base.name for a in n.names)
        for n in tree.body
    )
    # a class that already names the base (the code-built shell sets it) still needs the import
    uses_base = any(
        isinstance(n, ast.ClassDef) and base.name in [ast.unparse(b) for b in n.bases]
        for n in tree.body
    )
    if not todo and (imported or not uses_base or line is None):
        return code
    if not imported and line is None:
        return code
    lines = code.split("\n")
    for cls in todo:  # one line each: the line numbers stay valid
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
