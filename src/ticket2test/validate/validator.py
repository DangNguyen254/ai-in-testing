"""Deterministic validators for a generated test (code + data entries).

Each check returns findings; ``error`` findings block the test (and feed the repair loop),
``warning`` findings are heuristics for the reviewer. Nothing here runs the generated code.
"""

from __future__ import annotations

import ast
import fnmatch
import json
import re
import sys
import textwrap
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Any, TypeVar

from ticket2test.config import Settings
from ticket2test.generate.conventions import convention_sections
from ticket2test.generate.entries import function_of
from ticket2test.generate.inspect import DataUse, computed_test_ids, data_use
from ticket2test.index.catalog import ClassEntry, SymbolCatalog, import_map
from ticket2test.index.chunks import is_test_file
from ticket2test.index.datafile import merged, split_defaults
from ticket2test.index.extract import module_name
from ticket2test.index.indexer import IndexData
from ticket2test.index.tokens import split_identifier
from ticket2test.models.chunk import Chunk
from ticket2test.models.draft import TestCaseDraft
from ticket2test.models.generated import GeneratedTest, _name_problems, _unconsumed_keys
from ticket2test.security.masking import TOKEN
from ticket2test.security.private import MARK, PrivateTerms
from ticket2test.style import format_entries
from ticket2test.style.local import detect_json_style, detect_python_style
from ticket2test.style.python import (
    FormatError,
    format_python,
    strip_annotations,
    target_syntax_error,
)
from ticket2test.validate import claims
from ticket2test.validate.code import (
    ChainResolver,
    CheckCall,
    FunctionChains,
    bound_names,
    check_calls,
    class_local_members,
    docstring,
    dotted,
    function_chains,
    markers,
    pytestmark_nodes,
    test_classes,
    test_functions,
)
from ticket2test.validate.datause import Resolver, WaitChecks, fails_itself
from ticket2test.validate.report import Finding, Severity, ValidationReport


@dataclass
class Subject:
    """Everything the checks look at, parsed once."""

    generated: GeneratedTest
    settings: Settings
    catalog: SymbolCatalog
    first_party: list[str]
    draft: TestCaseDraft | None
    data_text: str | None
    module_imports: dict[str, list[str]] = field(default_factory=dict)  # module -> imports
    tree: ast.Module | None = None
    tests: list[tuple[ast.ClassDef | None, ast.FunctionDef]] = field(default_factory=list)
    chains: dict[str, FunctionChains] = field(default_factory=dict)  # by function name
    checks: dict[str, list[CheckCall]] = field(default_factory=dict)
    base: ClassEntry | None = None
    index: IndexData | None = None
    resolver: Resolver | None = None
    uses: dict[str, DataUse] = field(default_factory=dict)  # by test function name
    inherited_ids: list[str] = field(default_factory=list)  # ids of inherited tests
    deep_checks: dict[str, bool] = field(default_factory=dict)  # checks via called methods

    @property
    def code(self) -> str:
        return self.generated.code

    @property
    def module(self) -> str:
        """The module name the file has in the repo."""
        return module_name(self.generated.file_name, self.settings.index.import_roots)

    @property
    def entries(self) -> list[dict[str, Any]]:
        """The test entries, without a defaults row."""
        return split_defaults(self.generated.data_entries, self.settings.data)[1]

    @property
    def defaults(self) -> dict[str, Any] | None:
        """The data file's defaults row: in the written entries (a patched file), or in the
        indexed file the generated test writes to."""
        own, _ = split_defaults(self.generated.data_entries, self.settings.data)
        if own is not None or self.index is None:
            return own
        name = self.generated.data_file_name
        if not name:  # no data file
            return None
        found = next(
            (c for c in self.index.chunks if c.data_file == name and c.data_defaults), None
        )
        return found.data_defaults if found else None

    def entries_for(self, function: str) -> list[dict[str, Any]]:
        id_field = self.settings.data.id_field
        return [e for e in self.entries if function_of(str(e.get(id_field, ""))) == function]


Check = Callable[[Subject], Iterator[Finding]]


def _f(check: str, message: str, severity: Severity = "error", **where: Any) -> Finding:
    return Finding(check=check, severity=severity, message=message, **where)


# --- code -----------------------------------------------------------------------------------


def check_syntax(s: Subject) -> Iterator[Finding]:
    try:
        s.tree = ast.parse(s.code)
    except SyntaxError as exc:
        yield _f("syntax", f"the code does not parse: {exc.msg}", line=exc.lineno)
        return
    target = s.settings.style.python.target_version
    problem = target_syntax_error(s.code, target)
    if problem:  # the tree stays: the other checks still run
        yield _f(
            "syntax",
            f"the code uses syntax newer than the suite's Python {target} ({problem}); "
            f"write it the way Python {target} accepts",
        )


def check_imports(s: Subject) -> Iterator[Finding]:
    assert s.tree is not None
    modules = {sym.qualname for sym in s.catalog.symbols if sym.kind == "module"}
    external = set(s.settings.validation.external_modules) | set(sys.stdlib_module_names)
    package = s.module.rpartition(".")[0]  # a sibling module: pytest puts the test's folder
    fallbacks = _import_fallbacks(s.tree)  # on the import path when it isn't a package

    def own(name: str) -> str:
        """The module's name in the repo: as written, or as a sibling of this file."""
        sibling = f"{package}.{name}" if package else name
        return sibling if name not in modules and sibling in modules else name

    for node in ast.walk(s.tree):
        if id(node) in fallbacks:
            continue  # inside try/except ImportError: an alternative, maybe for another Python
        if isinstance(node, ast.Import):
            for alias in node.names:
                if not _known_module(own(alias.name), modules, external):
                    yield _f("imports", f"unknown module {alias.name!r}", line=node.lineno)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                if not s.settings.validation.relative_imports:
                    yield _f(
                        "imports", "relative imports are not used in the suite", line=node.lineno
                    )
                continue
            module = own(node.module or "")
            if module in modules:
                for alias in node.names:
                    if alias.name == "*":  # binds what the module defines (check_names)
                        continue
                    name = f"{module}.{alias.name}"
                    reexported = _reexports(s.module_imports.get(module, []), alias.name)
                    if not (s.catalog.find(name) or name in modules or reexported):
                        yield _f(
                            "imports", f"{module} has no name {alias.name!r}", line=node.lineno
                        )
            elif not _known_module(module, modules, external):
                yield _f("imports", f"unknown module {module!r}", line=node.lineno)


def _import_fallbacks(tree: ast.Module) -> set[int]:
    """Imports inside a ``try`` whose ``except`` catches import errors (``ImportError``,
    ``ModuleNotFoundError``, ``Exception`` or a bare ``except``): one of the alternatives may
    not exist on this Python, e.g. a Python 2 module name."""
    catching = {"ImportError", "ModuleNotFoundError", "Exception", "BaseException"}
    found: set[int] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Try):
            continue
        names = set()
        for handler in node.handlers:
            if handler.type is None:
                names.add("Exception")
            else:
                kinds = handler.type.elts if isinstance(handler.type, ast.Tuple) else [handler.type]
                names |= {dotted(k).rsplit(".", 1)[-1] for k in kinds}
        if names & catching:
            for part in [*node.body, *(s for h in node.handlers for s in h.body)]:
                found |= {
                    id(n) for n in ast.walk(part) if isinstance(n, ast.Import | ast.ImportFrom)
                }
    return found


def _reexports(imports: list[str], name: str) -> bool:
    """The module imports ``name`` itself (e.g. a package ``__init__`` re-exporting it)."""
    word = re.compile(rf"\b{re.escape(name)}\b")
    return any(
        " import " in f" {line} " and word.search(line.split("import", 1)[1]) for line in imports
    )


def module_imports(index: IndexData) -> dict[str, list[str]]:
    """Top-level import statements per module of the indexed repo."""
    return {
        record.info.module: record.info.imports
        for record in index.files.values()
        if record.info is not None
    }


def _known_module(name: str, modules: set[str], external: set[str]) -> bool:
    return name in modules or name.split(".")[0] in external


def check_names(s: Subject) -> Iterator[Finding]:
    """Plain names must be bound somewhere in the module (imports, definitions, locals). A
    star import binds what its module defines; from a module outside the repo it could bind
    anything, so a name not found is then only a warning."""
    assert s.tree is not None
    bound = bound_names(s.tree)
    unknown_star = ""
    for star in _star_modules(s):
        names, known = s.catalog.star_names(star)
        bound |= names
        if not known:
            unknown_star = unknown_star or star
    for node in ast.walk(s.tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and node.id not in bound:
            if unknown_star:
                yield _f(
                    "names",
                    f"name {node.id!r} isn't defined here; it may come from "
                    f"'from {unknown_star} import *', which can't be checked",
                    "warning",
                    line=node.lineno,
                )
            else:
                yield _f("names", f"undefined name {node.id!r}", line=node.lineno)


_HOOK_UNSAFE = re.compile(r"""['"\\\n{}]""")


def check_risky_patterns(s: Subject) -> Iterator[Finding]:
    """Reviewer warnings for patterns static checks can't judge but real suites trip on: a
    test calling another test, state shared between tests, broad ``except`` (it can hide the
    failure the test is for), marker or per-entry values with characters hooks that build code
    from them choke on, and new entries identical to their template (copied values)."""
    assert s.tree is not None
    prefix = s.settings.index.test_function_prefix
    for _, fn in s.tests:
        for node in ast.walk(fn):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if (
                    isinstance(node.func.value, ast.Name)
                    and node.func.value.id == "self"
                    and node.func.attr.startswith(prefix)
                ):
                    yield _f(
                        "risky",
                        f"calls another test, self.{node.func.attr}(): it then depends on that "
                        "test's state and order; call the shared steps through a helper",
                        "warning",
                        test=fn.name,
                        line=node.lineno,
                    )
            elif isinstance(node, ast.Global):
                yield _f(
                    "risky",
                    f"changes module globals ({', '.join(node.names)}): state shared between "
                    "tests makes them depend on run order",
                    "warning",
                    test=fn.name,
                    line=node.lineno,
                )
            elif isinstance(node, ast.Assign) and any(_is_class_state(t) for t in node.targets):
                yield _f(
                    "risky",
                    "sets class-level state from a test: later tests in the class see it",
                    "warning",
                    test=fn.name,
                    line=node.lineno,
                )
            elif isinstance(node, ast.ExceptHandler) and _broad(node):
                yield _f(
                    "risky",
                    "a broad except can hide the very failure this test should report; catch "
                    "the specific exception, or let it fail",
                    "warning",
                    test=fn.name,
                    line=node.lineno,
                )
    for cls, fn in s.tests:
        for decorator in [*(cls.decorator_list if cls else []), *fn.decorator_list]:
            if not isinstance(decorator, ast.Call) or not dotted(decorator.func).startswith(
                "pytest.mark."
            ):
                continue
            for arg in decorator.args:
                if (
                    isinstance(arg, ast.Constant)
                    and isinstance(arg.value, str)
                    and _HOOK_UNSAFE.search(arg.value)
                ):
                    yield _f(
                        "risky",
                        f"marker value {arg.value!r} has quotes, braces or backslashes; hooks "
                        "that build code from marker values can break on it",
                        "warning",
                        line=decorator.lineno,
                    )
    d = s.settings.data
    for entry in s.entries:
        for key in d.per_entry_keys:
            value = entry.get(key)
            if isinstance(value, str) and _HOOK_UNSAFE.search(value):
                yield _f(
                    "risky",
                    f"{key!r} value {value!r} has quotes, braces or backslashes; hooks that "
                    "build code from entry values can break on it",
                    "warning",
                    test=str(entry.get(d.id_field, "")),
                )
    yield from _copied_entries(s)


def _is_class_state(target: ast.expr) -> bool:
    """``self.__class__.x = ...``, ``type(self).x = ...``, ``cls.x = ...``."""
    if not isinstance(target, ast.Attribute):
        return False
    owner = target.value
    if isinstance(owner, ast.Attribute) and owner.attr == "__class__":
        return True
    if isinstance(owner, ast.Call) and dotted(owner.func) == "type":
        return True
    return isinstance(owner, ast.Name) and owner.id == "cls"


def _broad(handler: ast.ExceptHandler) -> bool:
    if handler.type is None:
        return True
    names = [handler.type] if not isinstance(handler.type, ast.Tuple) else handler.type.elts
    return any(dotted(n) in ("Exception", "BaseException") for n in names)


def _copied_entries(s: Subject) -> Iterator[Finding]:
    """A new entry equal to its template entry except for the id: its values were copied, not
    chosen for the ticket."""
    ref = s.generated.template_entry_ref
    if ref is None or s.index is None:
        return
    chunk = next((c for c in s.index.chunks if c.id == ref.chunk_id), None)
    template = chunk.data_entries.get(ref.entry_key) if chunk else None
    if not isinstance(template, dict):
        return
    id_field = s.settings.data.id_field
    new = set(s.generated.new_test_ids) or set(s.generated.test_ids)
    plain = {k: v for k, v in template.items() if k != id_field}
    for entry in s.entries:
        test_id = str(entry.get(id_field, ""))
        same = {k: v for k, v in entry.items() if k != id_field} == plain
        if test_id in new and test_id != ref.entry_key and same:
            yield _f(
                "risky",
                f"the entry is a copy of {ref.entry_key} apart from its id: check that its "
                "values fit this ticket",
                "warning",
                test=test_id,
            )


def check_star_imports(s: Subject) -> Iterator[Finding]:
    """New code imports the names it uses: a star import hides them from every name check."""
    assert s.tree is not None
    for node in s.tree.body:
        if isinstance(node, ast.ImportFrom) and any(a.name == "*" for a in node.names):
            yield _f(
                "star_imports",
                f"'from {node.module or '.'} import *': import the names you use instead",
                line=node.lineno,
            )


def _star_modules(s: Subject) -> list[str]:
    return s.catalog.star_imports.get(s.module, [])


def suite_base_classes(catalog: SymbolCatalog, settings: Settings) -> list[str]:
    """The configured base classes, or the in-repo classes the suite's test classes directly
    inherit (discovered; a class inheriting one of those inherits its whole lineage, while a
    mixin further up doesn't count on its own)."""
    v = settings.validation
    if v.base_classes or not v.discover_base_classes:
        return list(v.base_classes)
    prefix = settings.index.test_class_prefix
    found: dict[str, int] = {}
    for entry in catalog.classes.values():
        if entry.name.startswith(prefix) and is_test_file(entry.file_path, settings.index):
            for written in entry.bases:
                base = catalog.resolve_type(written, entry.module)
                if base is not None and not base.name.startswith(prefix):
                    found[base.name] = found.get(base.name, 0) + 1
    return sorted(found, key=lambda name: (-found[name], name))  # most used first


def check_base_class(s: Subject) -> Iterator[Finding]:
    assert s.tree is not None
    allowed = suite_base_classes(s.catalog, s.settings)
    if not allowed:
        return
    known = [b for b in allowed if s.catalog.class_named(b) is not None]
    if not known:
        yield _f(
            "base_class", f"none of the base classes {allowed} is in the target repo's catalog"
        )
        return
    for cls in test_classes(s.tree, s.settings.index.test_class_prefix):
        names = [dotted(b) for b in cls.bases]
        if "type" in names:  # a metaclass named like a test class (audit, pattern B2)
            continue
        if s.settings.validation.baseless_classes and (
            names in ([], ["object"]) or _plain_lineage(s.catalog, names, allowed)
        ):
            continue
        inherits = any(
            n.rsplit(".", 1)[-1] in allowed
            or any(e.name in allowed for e in _mro_by_name(s.catalog, n))
            for n in names
        )
        if not inherits:
            shown = allowed if len(allowed) <= 6 else [*allowed[:6], "..."]
            wanted = allowed[0] if len(allowed) == 1 else f"one of {', '.join(shown)}"
            yield _f("base_class", f"class {cls.name} must inherit {wanted}", line=cls.lineno)


_SPLIT_ON_DOT = re.compile(r"""\.split\(\s*["']\.["']\s*\)""")


T = TypeVar("T")
_PER_INDEX: dict[Any, tuple[object, Any]] = {}


def clear_index_caches() -> None:
    """Forget the per-index results: they hold on to the last index's chunks, which keeps a
    whole index in memory after it is no longer used (a run that builds index after index)."""
    _PER_INDEX.clear()


def _per_index(index: IndexData, key: Any, build: Callable[[], T]) -> T:
    """``build()`` once per index (and key), not once per file: check-suite validates every
    file of a large suite against the same index. A new index (another list of chunks) rebuilds."""
    hit = _PER_INDEX.get(key)
    if hit is not None and hit[0] is index.chunks:
        return hit[1]  # type: ignore[no-any-return]
    value = build()
    _PER_INDEX[key] = (index.chunks, value)
    return value


def path_string_helpers(index: IndexData | None, settings: Settings) -> set[str]:
    """Helper names that resolve a dotted page-object path string with getattr."""
    v = settings.validation
    found = set(v.path_string_helpers)
    if v.discover_path_string_helpers and index is not None:
        found |= _per_index(index, "path_string_helpers", lambda: _discovered_helpers(index))
    return found


def _discovered_helpers(index: IndexData) -> set[str]:
    return {
        chunk.symbol_name
        for chunk in index.chunks
        if chunk.kind == "function"
        and "getattr(" in chunk.code
        and _SPLIT_ON_DOT.search(chunk.code)
    }


def check_path_strings(s: Subject) -> Iterator[Finding]:
    """A dotted page-object path passed as a string (``navigate("rules.list")``) must resolve
    through the catalog, from a chain root, like a property chain does."""
    helpers = path_string_helpers(s.index, s.settings)
    roots = list(s.catalog.chain_roots)
    if not helpers or not roots:
        return
    for _, fn in s.tests:
        for node in ast.walk(fn):
            if not isinstance(node, ast.Call) or not node.args:
                continue
            if dotted(node.func).rsplit(".", 1)[-1] not in helpers:
                continue
            arg = node.args[0]
            if not isinstance(arg, ast.Constant) or not isinstance(arg.value, str):
                continue  # built at run time: can't be checked statically
            text = arg.value.strip().strip(".")
            if not text:
                continue
            tries = [text] if text.split(".")[0] in roots else [f"{r}.{text}" for r in roots]
            results = [s.catalog.resolve_chain_from_roots(t) for t in tries]
            # Like chains: only a member that is missing is an error; a type that can't be
            # followed statically ("unknown_type") is not.
            if all(r.status in ("missing", "no_root") for r in results):
                yield _f(
                    "names",
                    f"page path {arg.value!r} doesn't resolve: {results[0].message}",
                    test=fn.name,
                    line=node.lineno,
                )


_UNITTEST_HOOKS = {"setUp": "setup", "tearDown": "teardown", "setUpClass": "setup",
                   "tearDownClass": "teardown"}  # fmt: skip
_FRAMEWORK_HOOKS = ("setup", "teardown")


def check_hooks(s: Subject) -> Iterator[Finding]:
    """A setup/teardown hook nothing will call, so the class's setup silently doesn't run
    (real suites mix setup, setup_method and setUp). pytest always calls setup_method /
    setup_class; unittest's setUp runs only in a ``unittest.TestCase`` class; a plain
    ``setup`` runs only when something up the lineage calls it (a base defines it)."""
    if s.resolver is None or s.tree is None:
        return
    v = s.settings.validation
    for cls in test_classes(s.tree, s.settings.index.test_class_prefix):
        bases = s.resolver.repo_bases(cls)
        defined = {n for b in bases for n in b.members}
        testcase = _is_testcase(cls, bases, v.testcase_bases)
        for node in cls.body:
            if not isinstance(node, ast.FunctionDef):
                continue
            name, role = node.name, _UNITTEST_HOOKS.get(node.name)
            if role and not testcase:
                instead = role if role in defined else f"{role}_method"
                yield _f(
                    "hooks",
                    f"{cls.name}.{name} runs only in a unittest.TestCase class, and this class "
                    f"isn't one: define {instead} instead",
                    "warning",
                    line=node.lineno,
                )
            elif name in _FRAMEWORK_HOOKS and name not in defined:
                yield _f(
                    "hooks",
                    f"{cls.name}.{name}: nothing up the class's lineage calls {name}; "
                    f"define {name}_method instead (pytest calls it)",
                    "warning",
                    line=node.lineno,
                )


def _plain_lineage(catalog: SymbolCatalog, names: list[str], allowed: list[str]) -> bool:
    """Every base is a repo class whose whole lineage is plain classes ending in ``object``:
    no allowed base and nothing from outside the repo (validator audit, pattern B1: a command
    line runner built on a local plain class needs no browser base)."""
    if not names:
        return False
    for name in names:
        if name == "object":
            continue
        lineage = _mro_by_name(catalog, name)
        if not lineage or any(e.name in allowed for e in lineage):
            return False
        if any(b != "object" and catalog.class_named(b) is None for e in lineage for b in e.bases):
            return False
    return True


def _mro_by_name(catalog: SymbolCatalog, name: str) -> list[ClassEntry]:
    entry = catalog.class_named(name)
    return catalog.mro(entry.qualname) if entry else []


def check_chains(s: Subject) -> Iterator[Finding]:
    """Page-object chains exist; properties are read or assigned, actions are called."""
    page_objects = set(s.catalog.page_objects)
    for function, found in s.chains.items():
        for use in found.uses:
            if use.status == "missing":
                yield _f("names", f"{use.message} (in {use.text})", test=function, line=use.line)
                continue
            for index, step in enumerate(use.steps):
                last = index == len(use.steps) - 1
                if step.kind == "property" and step.called:
                    yield _f(
                        "page_objects",
                        f"{step.name} is a property: read or assign it, don't call it",
                        test=function,
                        line=use.line,
                    )
                elif (
                    step.kind == "method"
                    and not step.called
                    and not (last and use.store)
                    and not (last and use.argument)  # a callback: ``on_done=panel.confirm``
                ):
                    yield _f(
                        "page_objects",
                        f"{step.name} is an action method: call it ({use.text})",
                        test=function,
                        line=use.line,
                    )
                elif step.kind == "method" and last and use.store:
                    yield _f(
                        "page_objects",
                        f"{step.name} is an action method; it can't be assigned",
                        test=function,
                        line=use.line,
                    )
                if (
                    step.called
                    and not last
                    and step.owner in page_objects
                    # what it returns is a page (a class of the catalog), or the next step is one
                    # of the same page's members; else it is an element or text (``.split()``)
                    and (
                        use.steps[index + 1].kind is not None
                        or s.catalog.member(step.owner, use.steps[index + 1].name) is not None
                    )
                ):
                    yield _f(
                        "page_objects",
                        f"no chaining: keep the page in a variable and call {step.name}() "
                        f"on its own line ({use.text})",
                        test=function,
                        line=use.line,
                    )


_CONSTANT = re.compile(r"^[A-Z][A-Z0-9_]*$")


def _text_constants(index: IndexData, page_objects: set[str]) -> set[str]:
    """ALL_CAPS class attributes of the page objects whose value is visible text
    (``ERR_NAME_REQUIRED = "Name is required"``), not a locator: a string literal with a space
    and no locator syntax. Read from the classes' code (the catalog keeps no values)."""
    found: set[str] = set()
    for qualname in page_objects:
        entry = index.catalog.classes.get(qualname)
        record = index.files.get(entry.file_path) if entry else None
        info = record.info if record else None
        cls = (
            next((c for c in info.classes if c.name == entry.name), None)
            if info and entry
            else None
        )
        if cls is None:
            continue
        try:
            tree = ast.parse(textwrap.dedent(cls.header_code))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Assign)
                and isinstance(node.value, ast.Constant)
                and isinstance(node.value.value, str)
                and " " in node.value.value
                and not any(c in node.value.value for c in "#[]/>=()")
            ):
                found |= {t.id for t in node.targets if isinstance(t, ast.Name)}
    return found


def check_page_locators(s: Subject) -> Iterator[Finding]:
    """Tests use page-object actions and properties, never the page objects' locator constants
    (``editor.click(editor.CLEAR_EXPIRY)``). A test that needs an action the page object lacks
    should call it by name: the name check then reports it, and the gap finder records it."""
    if not s.settings.validation.forbid_page_locators:
        return
    page_objects = set(s.catalog.page_objects)
    constants = {
        name
        for q in page_objects
        if (entry := s.catalog.classes.get(q)) is not None
        for name, member in entry.members.items()
        if member.kind == "attribute" and _CONSTANT.match(name)
    }
    if s.index is not None:  # constants holding visible text aren't locators (audit, L1)
        index = s.index
        constants -= _per_index(
            index, ("text_constants", tuple(sorted(page_objects))),
            lambda: _text_constants(index, page_objects),
        )  # fmt: skip
    if not constants:
        return
    for _, fn in s.tests:
        reported: set[str] = set()
        for node in ast.walk(fn):
            if isinstance(node, ast.Attribute) and node.attr in constants:
                text = dotted(node)
                if text in reported:
                    continue
                reported.add(text)
                yield _f(
                    "page_locators",
                    f"{text} is a page object's locator: use the page's actions and "
                    "properties; if the action you need doesn't exist, call it by the name it "
                    "would have (it is then reported as a missing piece)",
                    test=fn.name,
                    line=node.lineno,
                )


def check_raw_driver(s: Subject) -> Iterator[Finding]:
    """UI tests drive the browser through page objects, never the raw driver
    (``self.driver.get(url)``): a second way around a missing page action, found on the held-out
    v6 set. As with locators, the action should be called by name so the gap is reported."""
    raw = s.settings.validation.raw_driver_access
    if not raw:
        return
    for _, fn in s.tests:
        reported: set[str] = set()
        for node in ast.walk(fn):
            if not isinstance(node, ast.Attribute):
                continue
            text = dotted(node)
            base = next((r for r in raw if _reaches(text, r)), None)
            if base is None or base in reported:
                continue
            reported.add(base)
            yield _f(
                "raw_driver",
                f"{text} uses the browser driver directly: go through the page objects; if the "
                "action or value you need doesn't exist, call it by the name it would have (it "
                "is then reported as a missing piece)",
                test=fn.name,
                line=node.lineno,
            )


def check_constructed_pages(s: Subject) -> Iterator[Finding]:
    """Pages come from the chain root or a path-string helper. Building one with its
    constructor (``LoginPage(driver)``) is allowed only where the test's existing class already
    builds that page, and is then flagged for the reviewer; anywhere else it is an error."""
    simple = {q.rsplit(".", 1)[-1] for q in s.catalog.page_objects}
    if not simple:
        return
    for cls, fn in s.tests:
        existing = _class_code(s, cls)
        for node in ast.walk(fn):
            if not isinstance(node, ast.Call):
                continue
            name = dotted(node.func).rsplit(".", 1)[-1]
            if name not in simple:
                continue
            if existing and re.search(rf"\b{re.escape(name)}\(", existing):
                yield _f(
                    "constructed_pages",
                    f"{name}(...) builds the page directly, as {cls.name if cls else 'the class'} "
                    "already does: confirm it is the same page state the chain root would give",
                    severity="warning",
                    test=fn.name,
                    line=node.lineno,
                )
            else:
                yield _f(
                    "constructed_pages",
                    f"{name}(...) builds a page directly: reach it through the chain root or a "
                    "path-string helper (a constructor is allowed only where the existing class "
                    "already builds that page)",
                    test=fn.name,
                    line=node.lineno,
                )


def _class_code(s: Subject, cls: ast.ClassDef | None) -> str:
    """The indexed (existing) source of the test's class, "" for a new class."""
    record = s.index.files.get(s.generated.file_name) if s.index and cls else None
    if record is None or record.info is None or cls is None:
        return ""
    return next((c.code for c in record.info.classes if c.name == cls.name), "")


def _reaches(text: str, expression: str) -> bool:
    """``text`` (a dotted attribute) is ``expression`` or goes through it. ``*`` in the
    expression is a wildcard: ``self.driver.find_element*`` matches ``find_elements`` and
    ``find_element_by_id``, but not ``self.driver.get`` (a framework wrapper)."""
    if "*" in expression:
        return fnmatch.fnmatchcase(text, expression) or fnmatch.fnmatchcase(text, expression + ".*")
    return text == expression or text.startswith(expression + ".")


def check_assertions(s: Subject) -> Iterator[Finding]:
    v = s.settings.validation
    allowed = set(v.assertion_methods)
    for _, fn in s.tests:
        if any(isinstance(n, ast.Assert) for n in ast.walk(fn)):
            yield _f(
                "assertions",
                f"use the suite's assertion object ({v.assertion_object}), not a bare assert",
                test=fn.name,
                line=fn.lineno,
            )
        calls = s.checks.get(fn.name, [])
        for call in calls:
            if not call.helper and call.method not in allowed:
                yield _f(
                    "assertions",
                    f"{v.assertion_object}.{call.method} is not an allowed assertion "
                    f"(allowed: {', '.join(sorted(allowed))})",
                    test=fn.name,
                    line=call.line,
                )
        if not calls and not s.deep_checks.get(fn.name):
            yield _f(
                "assertions",
                "the test checks nothing: add an assertion or call the validation helper",
                test=fn.name,
                line=fn.lineno,
            )
            continue
        static = [c for c in calls if not c.helper and _cannot_fail(c.node, fn, s)]
        if not static:
            continue
        real = len(static) < len([c for c in calls if not c.helper]) or any(c.helper for c in calls)
        for call in static:
            yield _f(
                "assertions",
                f"{call.method} can't fail: both sides come from the test's own data or "
                "constants, so it never reads the product. Compare with a value read from the "
                "page or the backend",
                severity="warning" if real or s.deep_checks.get(fn.name) else "error",
                test=fn.name,
                line=call.line,
            )


_ONE_ARG = {"assertTrue", "assertFalse", "assertIsNone", "assertIsNotNone"}
_PURE = {"len", "str", "int", "float", "bool", "list", "tuple", "set", "sorted", "dict"}


def _cannot_fail(call: ast.Call, fn: ast.FunctionDef, s: Subject) -> bool:
    """The assertion's operands come only from constants and the test's own data entry (or are
    the same expression), so its outcome never depends on the product."""
    method = dotted(call.func).rsplit(".", 1)[-1]
    if (  # ``assertTrue(False)``: an unconditional failure (after a loop gives up), a real check
        method in ("assertTrue", "assertFalse")
        and call.args
        and isinstance(call.args[0], ast.Constant)
        and bool(call.args[0].value) == (method == "assertFalse")
    ):
        return False
    args = list(call.args[: 1 if method in _ONE_ARG else 2])
    if len(args) < (1 if method in _ONE_ARG else 2):
        return False
    if len(args) == 2 and ast.dump(args[0]) == ast.dump(args[1]):
        return True  # x == x
    roots = set(s.settings.data.access)
    local = _static_locals(fn, roots)
    if method in _ONE_ARG and isinstance(args[0], ast.Compare):
        return all(_static(e, roots, local) for e in [args[0].left, *args[0].comparators])
    return all(_static(a, roots, local) for a in args)


def _static(node: ast.expr, roots: set[str], local: set[str]) -> bool:
    if isinstance(node, ast.Constant):
        return True
    if isinstance(node, ast.List | ast.Tuple | ast.Set):
        return all(_static(e, roots, local) for e in node.elts)
    if isinstance(node, ast.Dict):
        return all(_static(e, roots, local) for e in [*node.keys, *node.values] if e is not None)
    if isinstance(node, ast.Name):
        return node.id in local
    if isinstance(node, ast.Subscript):  # params["k"], params["k"][0]
        return dotted(node.value) in roots or _static(node.value, roots, local)
    if isinstance(node, ast.Call):
        name = dotted(node.func)
        if name.endswith(".get") and dotted(node.func.value) in roots:  # type: ignore[attr-defined]
            return True
        return name in _PURE and all(_static(a, roots, local) for a in node.args)
    if isinstance(node, ast.BinOp):
        return _static(node.left, roots, local) and _static(node.right, roots, local)
    return False


def _static_locals(fn: ast.FunctionDef, roots: set[str]) -> set[str]:
    """Local names assigned only from constants or the data entry (in source order)."""
    local: set[str] = set()
    tainted: set[str] = set()
    for node in ast.walk(fn):
        targets = node.targets if isinstance(node, ast.Assign) else []
        value = node.value if isinstance(node, ast.Assign) else None
        for target in targets:
            if not isinstance(target, ast.Name):
                continue
            if value is not None and _static(value, roots, local):
                local.add(target.id)
            else:
                tainted.add(target.id)
    return local - tainted


def check_markers(s: Subject) -> Iterator[Finding]:
    m = s.settings.markers

    def parts(values: Iterable[str]) -> set[str]:
        sep = m.value_separator
        return {p.strip() for v in values for p in (v.split(sep) if sep else [v]) if p.strip()}

    allowed: dict[str, set[str]] = {
        "priority": set(m.priorities),
        "suite": set(m.suites),
        "project": parts([m.project, *s.catalog.markers.get("project", [])]),
        "component": parts([*s.catalog.markers.get("component", []), *m.components]),
    }
    assert s.tree is not None
    module_marks = markers(pytestmark_nodes(s.tree.body))  # pytest applies these to every test
    for cls, fn in s.tests:
        found: dict[str, list[str]] = {k: list(v) for k, v in module_marks.items()}
        sources = (
            [*_inherited_marks(s, cls), cls.decorator_list, pytestmark_nodes(cls.body)]
            if (cls)
            else []
        )
        for nodes in [*sources, fn.decorator_list]:
            for name, values in markers(nodes).items():
                found.setdefault(name, []).extend(values)
        for name in m.required:
            if name not in found:
                yield _f("markers", f"missing @pytest.mark.{name}(...)", test=fn.name)
                continue
            values = found[name]  # empty: the value isn't a plain string; not judged
            known = allowed.get(name)
            for value in sorted(parts(values)) if name in ("project", "component") else values:
                if known and value not in known:
                    yield _f(
                        "markers",
                        f"{name} value {value!r} is not approved (known: "
                        f"{', '.join(sorted(known))})",
                        test=fn.name,
                    )


def _inherited_marks(s: Subject, cls: ast.ClassDef) -> list[list[ast.expr]]:
    """Marks pytest gives a class's tests from its repo base classes: their decorators and
    their ``pytestmark``, furthest base first."""
    if s.resolver is None or s.index is None:
        return []
    found: list[list[ast.expr]] = []
    for entry in reversed(s.resolver.repo_bases(cls)):
        record = s.index.files.get(entry.file_path)
        info = record.info if record else None
        base = next((c for c in info.classes if c.name == entry.name), None) if info else None
        if base is None:
            continue
        nodes: list[ast.expr] = []
        for text in base.decorators:
            try:
                nodes.append(ast.parse(text.strip().lstrip("@"), mode="eval").body)
            except SyntaxError:
                continue
        try:
            tree = ast.parse(textwrap.dedent(base.code))
        except SyntaxError:
            tree = None
        if tree is not None and tree.body and isinstance(tree.body[0], ast.ClassDef):
            nodes += pytestmark_nodes(tree.body[0].body)
        found.append(nodes)
    return found


def check_naming(s: Subject) -> Iterator[Finding]:
    assert s.tree is not None
    n = s.settings.validation.naming
    module = PurePosixPath(s.generated.file_name).stem
    if not re.fullmatch(n.module, module):
        yield _f("naming", f"module name {module!r} doesn't match {n.module}")
    for cls in test_classes(s.tree, s.settings.index.test_class_prefix):
        if not re.fullmatch(n.test_class, cls.name):
            yield _f("naming", f"class name {cls.name!r} doesn't match {n.test_class}")
    for _, fn in s.tests:
        if not re.fullmatch(n.test_function, fn.name):
            yield _f("naming", f"test name {fn.name!r} doesn't match {n.test_function}")
    names = [module, *(c.name for c in test_classes(s.tree, "")), *(f.name for _, f in s.tests)]
    for problem in _name_problems(names, s.generated.ticket_id):
        yield _f("naming", problem)


def check_style(s: Subject) -> Iterator[Finding]:
    """The code is a fixed point of the formatter: in the configured style, or (with
    ``style.follow_local``) in the indent and quotes the file itself uses."""
    style = s.settings.style.python
    code = s.code
    if s.settings.style.follow_local:
        style = detect_python_style(code, style)
    if style.line_ending == "lf" and "\r" in code:
        yield _f("style", "line endings must be LF")
    if style.final_newline and not code.endswith("\n"):
        yield _f("style", "the file must end with a newline")
    if style.strip_annotations and strip_annotations(code) != code:
        yield _f("style", "type annotations are not used in the suite")
    try:
        formatted = format_python(code, style, s.first_party)
    except FormatError as exc:
        yield _f("style", f"could not check formatting: {exc}", "warning")
        return
    if formatted != code:
        yield _f("style", "the code is not formatted to the suite's style (indent, imports)")


# --- data -----------------------------------------------------------------------------------


def check_ids_and_entries(s: Subject) -> Iterator[Finding]:
    d = s.settings.data
    try:
        own = computed_test_ids(
            s.code, s.settings.index.test_function_prefix, s.settings.index.test_class_prefix
        )
    except ValueError as exc:
        if not (s.inherited_ids and str(exc).startswith("no test found")):
            yield _f("ids", str(exc))
            return
        own = []  # a class that only inherits its tests
    keys = [e.get(d.id_field) for e in s.entries]
    if s.settings.index.function_file_cases:  # a function's cases come from its data file
        own = [
            case
            for test_id in own
            for case in (
                [k for k in keys if isinstance(k, str) and k.startswith(f"{test_id}[")]
                if "[" not in test_id
                else []
            )
            or [test_id]
        ]
    ids = list(dict.fromkeys([*own, *s.inherited_ids]))
    if any(not isinstance(k, str) for k in keys):
        yield _f("ids", f"every entry needs a string {d.id_field!r}")
    retired = retired_tests(s)
    duplicates = sorted(
        {
            k
            for k in keys
            if isinstance(k, str) and keys.count(k) > 1 and function_of(k) not in retired
        }
    )
    if duplicates:
        yield _f("ids", f"duplicate entries: {duplicates}")
    # One finding per entry, naming only that entry: a patch compares findings with the
    # unpatched file's, so a message must not change when the file gains a test.
    for k in dict.fromkeys(k for k in keys if isinstance(k, str) and k not in ids):
        yield _f("ids", f"an entry for an id the code doesn't produce: {k!r}", test=k)
    uses = s.uses
    for test_id in ids:
        use = uses.get(function_of(test_id))
        if use and use.reads_data and test_id not in keys:
            yield _f("ids", "the test reads its data entry but has none", test=test_id)
    recorded = set(s.generated.test_ids)
    # As sets: ids are method names, and the same name in several classes of one file is
    # recorded once per class but produced once (validator audit, pattern I3).
    if set(ids) != recorded:
        yield _f(
            "ids",
            "recorded test ids differ from the code's: recorded only "
            f"{sorted(recorded - set(ids))}, in the code only {sorted(set(ids) - recorded)}",
        )


def repo_testcases(index: IndexData | None) -> list[str]:
    """Names bound at module level to a ``TestCase`` instance anywhere in the repo."""
    if index is None:
        return []
    return sorted(
        {
            a.name
            for record in index.files.values()
            if record.info is not None
            for a in record.info.assignments
            if a.call and a.call.rsplit(".", 1)[-1] == "TestCase"
        }
    )


def module_testcases(tree: ast.Module) -> list[str]:
    """Module-level names bound to a ``unittest.TestCase`` instance (``tc = TestCase(...)``):
    the file's own assertion object, used next to (or instead of) the suite's."""
    found: list[str] = []
    for node in tree.body:
        if (
            isinstance(node, ast.Assign)
            and isinstance(node.value, ast.Call)
            and dotted(node.value.func).rsplit(".", 1)[-1] == "TestCase"
        ):
            found += [t.id for t in node.targets if isinstance(t, ast.Name)]
    return found


def _convention_file(s: Subject) -> str:
    """The file whose conventions apply: for a generated test, the file its entries were built
    from (the template's), the same scope generation copied them from; else its own file."""
    ref = s.generated.template_entry_ref
    if ref is not None and s.index is not None:
        chunk = next((c for c in s.index.chunks if c.id == ref.chunk_id), None)
        if chunk is not None:
            return chunk.file_path
    return s.generated.file_name


_SPELLING = re.compile(r"[\s_\-]+")


def check_known_spelling(s: Subject) -> Iterator[Finding]:
    """A new entry's value differs from a value the suite uses for the same key only in case,
    spaces, ``_`` or ``-`` (warning): a ticket's loose wording ("on hold") copied in
    where the suite writes ``on_hold``. Known values: the template folder's entries."""
    from ticket2test.knowledge.vocabulary import entry_values
    from ticket2test.suitemap.build import leaves

    ref = s.generated.template_entry_ref
    if ref is None or s.index is None:
        return
    chunk = next((c for c in s.index.chunks if c.id == ref.chunk_id), None)
    base = chunk.data_entries.get(ref.entry_key) if chunk is not None else None
    if chunk is None or not isinstance(base, dict):
        return
    id_field = s.settings.data.id_field
    new = set(s.generated.new_test_ids) or set(s.generated.test_ids)
    ours = [e for e in s.entries if str(e.get(id_field, "")) in new]
    known = {
        v.key: [c.name for c in v.values]
        for v in entry_values(
            chunk,
            {k: v for e in ours for k, v in e.items()},
            s.index,
            s.settings,
            for_context=False,
        )
    }
    reported: set[tuple[str, str]] = set()
    for entry in ours:
        for path, value in leaves(entry, "", 0):
            names = known.get(path)
            if not isinstance(value, str) or not names or value in names:
                continue
            loose = _SPELLING.sub("", value).lower()
            match = next((n for n in names if _SPELLING.sub("", n).lower() == loose), None)
            if match is not None and (path, value) not in reported:
                reported.add((path, value))
                yield _f(
                    "known_spelling",
                    f"{path} is {value!r}, but the suite writes {match!r}: use the suite's "
                    "spelling unless the ticket means a new value",
                    "warning",
                    test=str(entry.get(id_field, "")),
                )


_MIN_UNSUPPORTED_CHARS = 4  # shorter values ("on", "a1") are too generic to judge
_MAX_UNSUPPORTED_SHOWN = 5


def check_unsupported_values(s: Subject) -> Iterator[Finding]:
    """A new entry's string value that nothing supports (warning): not in the draft (so not in
    the ticket), not in the template entry, not in any entry of the template's folder. Such a
    value was made up by the model, e.g. a page payload the codebase doesn't hold: only the
    person can give the real one. Values with a ``{placeholder}`` are resolved by the suite."""
    from ticket2test.suitemap.build import leaves

    ref = s.generated.template_entry_ref
    if ref is None or s.index is None or s.draft is None:
        return
    chunk = next((c for c in s.index.chunks if c.id == ref.chunk_id), None)
    if chunk is None:
        return
    folder = chunk.file_path.rsplit("/", 1)[0]
    suite = {
        value
        for c in s.index.chunks
        if c.kind == "test" and c.file_path.rsplit("/", 1)[0] == folder
        for e in c.data_entries.values()
        for _, value in leaves(e, "", 0)
        if isinstance(value, str)
    }
    draft = s.draft.model_dump_json().lower()
    id_field = s.settings.data.id_field
    new = set(s.generated.new_test_ids) or set(s.generated.test_ids)
    for entry in s.entries:
        test_id = str(entry.get(id_field, ""))
        if test_id not in new:
            continue
        made_up = list(
            dict.fromkeys(
                path
                for path, value in leaves({k: v for k, v in entry.items() if k != id_field}, "", 0)
                if isinstance(value, str)
                and len(value.strip()) >= _MIN_UNSUPPORTED_CHARS
                and "{" not in value
                and value not in suite
                and value.strip().lower() not in draft
            )
        )
        if made_up:
            shown = ", ".join(made_up[:_MAX_UNSUPPORTED_SHOWN])
            more = len(made_up) - _MAX_UNSUPPORTED_SHOWN
            yield _f(
                "unsupported_values",
                f"{shown}{f' (+{more} more)' if more > 0 else ''}: not from the ticket, the "
                "template or the suite's entries, so the model made it up. Put the real value "
                "in the ticket or draft and rerun, or replace it in the entry",
                "warning",
                test=test_id,
            )


def check_expectations_in_code(s: Subject) -> Iterator[Finding]:
    """A generated test builds an expected backend result in code, while the test it was built
    from keeps it in an expectation section of its entry (warning). The suite's way: backend
    expectations in the data, read by the section's helper; UI expectations in the code."""
    ref = s.generated.template_entry_ref
    if ref is None or s.index is None or s.tree is None:
        return
    chunk = next((c for c in s.index.chunks if c.id == ref.chunk_id), None)
    base = chunk.data_entries.get(ref.entry_key) if chunk is not None else None
    if not isinstance(base, dict):
        return
    sections = [k for k in s.settings.data.section_helpers() if k in base]
    fields = {key for k in sections for key in _keys_in(base[k])}
    if len(fields) < _MIN_EXPECTED_FIELDS:
        return
    for _, fn in s.tests:
        for node in ast.walk(fn):
            if not isinstance(node, ast.Dict):
                continue
            keys = {
                k.value
                for k in node.keys
                if isinstance(k, ast.Constant) and isinstance(k.value, str)
            }
            if len(keys) >= _MIN_EXPECTED_FIELDS and len(keys & fields) * 2 > len(keys):
                shared = ", ".join(sorted(keys & fields))
                yield _f(
                    "expectations_in_code",
                    f"builds an expected backend result in code ({shared}); "
                    f"the test it was built from keeps it in its entry's {', '.join(sections)} "
                    "section, read by that section's helper: put it in the entry instead",
                    severity="warning",
                    test=fn.name,
                    line=node.lineno,
                )
                break


_MIN_EXPECTED_FIELDS = 3


def _keys_in(value: Any) -> set[str]:
    """Every dict key inside a value (lists and nested dicts followed)."""
    found: set[str] = set()
    stack = [value]
    while stack:
        item = stack.pop()
        if isinstance(item, dict):
            found.update(str(k) for k in item)
            stack.extend(item.values())
        elif isinstance(item, list):
            stack.extend(item)
    return found


def retired_tests(s: Subject) -> set[str]:
    """Tests switched off for good: ``@pytest.mark.skip`` or ``skipif(True, ...)`` on the test
    or its class."""
    found: set[str] = set()
    for cls, fn in s.tests:
        decorators = [*fn.decorator_list, *(cls.decorator_list if cls else [])]
        if any(_always_skips(d) for d in decorators):
            found.add(fn.name)
    return found


def _always_skips(decorator: ast.expr) -> bool:
    call = decorator if isinstance(decorator, ast.Call) else None
    name = dotted(call.func if call else decorator)
    if name.endswith("mark.skip"):
        return True
    if name.endswith("mark.skipif") and call is not None and call.args:
        first = call.args[0]
        return isinstance(first, ast.Constant) and first.value is True
    return False


def check_unread_subkeys(s: Subject) -> Iterator[Finding]:
    """A new test reads a section itself (``target = params["targets"][0]``) but neither it nor
    the helpers it hands the section to read some of its keys (warning): data no check uses,
    often a value made up for a check the test doesn't make."""
    from ticket2test.validate import subkeys

    d = s.settings.data
    conventions = (
        convention_sections(_convention_file(s), s.index, s.settings).keys
        if s.index is not None
        else []
    )
    new = set(s.generated.new_test_ids) or set(s.generated.test_ids)
    for cls, fn in s.tests:
        entries = [e for e in s.entries_for(fn.name) if str(e.get(d.id_field, "")) in new]
        if not entries:
            continue
        skip = subkeys.consumed_elsewhere(
            s.uses.get(fn.name),
            d.seed_sections,
            d.per_entry_keys,
            conventions,
            d.section_helpers(),
        )
        if skip is None:
            continue
        reads = subkeys.section_reads(fn, cls, s.resolver, d.access)
        for entry in entries:
            for section, keys in subkeys.unread_subkeys(entry, reads, skip).items():
                yield _f(
                    "unread_subkeys",
                    f"{section}: {sorted(keys)} never read by the test or the helpers it hands "
                    f"{section} to: remove them, or add the check that reads them",
                    "warning",
                    test=str(entry.get(d.id_field, "")),
                )


def check_data_keys(s: Subject) -> Iterator[Finding]:
    """Keys the test reads exist in each entry; every key is read or consumed (rule 1)."""
    d = s.settings.data
    uses = s.uses
    ctx = {
        "id_field": d.id_field,
        "seed_sections": d.seed_sections,
        "per_entry_keys": d.per_entry_keys,
        "expectation_sections": d.section_helpers(),
        "allowed_expectation_sets": d.allowed_expectation_sets,
        "convention_keys": (
            convention_sections(_convention_file(s), s.index, s.settings).keys
            if s.index is not None
            else []
        ),
    }
    defaults = s.defaults
    retired = retired_tests(s)
    for entry in s.entries:
        test_id = str(entry.get(d.id_field, ""))
        if function_of(test_id) in retired:
            continue  # a test that never runs: its leftover data isn't a config problem
        use = uses.get(function_of(test_id))
        seen = merged(entry, defaults, d)  # keys may come from the file's defaults row
        absent = sorted(use.keys - set(seen)) if use else []
        if absent:
            yield _f("data_keys", f"reads keys its entry lacks: {absent}", test=test_id)
        unused = _unconsumed_keys(entry, use, ctx)
        if unused:
            yield _f("data_keys", unused, test=test_id)


def _name_helper(s: Subject, cls: ast.ClassDef | None) -> str:
    """The unique-name helper the class's lineage provides (``validation.unique_name_helpers``,
    first match from the class itself up), else ``validation.unique_name_helper``."""
    v = s.settings.validation
    if cls is None or not v.unique_name_helpers:
        return v.unique_name_helper
    names = [cls.name, *(dotted(b).rsplit(".", 1)[-1] for b in cls.bases)]
    if s.resolver is not None:
        names += [entry.name for entry in s.resolver.repo_bases(cls)]
    return next(
        (v.unique_name_helpers[n] for n in names if n in v.unique_name_helpers),
        v.unique_name_helper,
    )


def check_data_shape(s: Subject) -> Iterator[Finding]:
    """Each value has the shape the suite uses for the same key path in its data files (a list
    where the suite always has a list, an object where it has an object, ...).

    Static checks pass an entry like ``"site": {"pages": {"/a": {...}}}`` when the suite always
    writes ``"pages": [{"path": "/a", ...}]``; the test loads, then fails when the seed is
    applied. Only paths the suite uses, with one consistent shape, are judged. Expectation
    sections are skipped: a response's shape depends on its endpoint."""
    if s.index is None:
        return
    skip = frozenset(s.settings.data.expectation_sections)
    index = s.index
    counts = _per_index(index, ("shapes", skip), lambda: _shape_counts(index.chunks, skip))
    own = {str(e.get(s.settings.data.id_field, "")) for e in s.entries}
    mine: dict[str, Counter[str]] = {}  # the entries being judged, as the suite has them now
    for chunk in index.chunks:
        if chunk.file_path != s.generated.file_name:
            continue
        for test_id, entry in chunk.data_entries.items():
            if test_id in own:
                for path, shape in set(_shapes(entry, skip=skip)):
                    mine.setdefault(path, Counter())[shape] += 1
    known: dict[str, set[str]] = {}
    for path, shapes in counts.items():
        left = {shape for shape, n in shapes.items() if n - mine.get(path, Counter())[shape] > 0}
        if left:
            known[path] = left
    reported: set[tuple[str, str]] = set()
    for entry in s.entries:
        test_id = str(entry.get(s.settings.data.id_field, ""))
        for path, shape in _shapes(entry, skip=skip):
            expected = known.get(path)
            if not expected or len(expected) != 1 or shape in expected:
                continue
            (want,) = expected
            if (path, shape) in reported:
                continue
            reported.add((path, shape))
            yield _f(
                "data_shape",
                f"{path} is {_A[shape]} here, but {_A[want]} in every data file of the suite: "
                "write it the way the existing entries do",
                test=test_id,
            )


_A = {"object": "an object", "list": "a list", "text": "text", "number": "a number",
      "bool": "true/false", "null": "null"}  # fmt: skip


def _shape_counts(chunks: list[Chunk], skip: frozenset[str]) -> dict[str, Counter[str]]:
    """Key path -> shape -> how many entries of the suite have it."""
    counts: dict[str, Counter[str]] = {}
    for chunk in chunks:
        for entry in chunk.data_entries.values():
            for path, shape in set(_shapes(entry, skip=skip)):
                counts.setdefault(path, Counter())[shape] += 1
    return counts


def _shapes(
    value: Any, path: str = "", skip: set[str] | frozenset[str] = frozenset()
) -> Iterator[tuple[str, str]]:
    """(key path, shape) for every value; list items share the path ``a.b[]``. Keys in
    ``skip`` (the expectation sections) are left out wherever they appear."""
    if isinstance(value, dict):
        if path:
            yield path, "object"
        for key, item in value.items():
            if (not path and key == "test_id") or key in skip:
                continue
            yield from _shapes(item, f"{path}.{key}" if path else str(key), skip)
    elif isinstance(value, list):
        yield path, "list"
        for item in value:
            yield from _shapes(item, f"{path}[]", skip)
    elif isinstance(value, bool):
        yield path, "bool"
    elif isinstance(value, int | float):
        yield path, "number"
    elif isinstance(value, str):
        yield path, "text"
    else:
        yield path, "null"


def check_data_file(s: Subject) -> Iterator[Finding]:
    d = s.settings.data
    if not all(isinstance(e, dict) for e in s.entries):
        yield _f("data_file", "every entry must be a JSON object")
        return
    if s.data_text is None:
        return
    written = s.generated.data_entries  # the whole file, defaults row included
    style = s.settings.style.json_files
    if s.settings.style.follow_local:
        style = detect_json_style(s.data_text, style)
    expected = format_entries(written, d, style, s.generated.data_format)
    if s.data_text != expected:
        yield _f("data_file", "the data file is not formatted to the suite's JSON style")


def check_seeded_names(s: Subject) -> Iterator[Finding]:
    """Seeded object names use the unique-name placeholder and fit the name length limit."""
    v = s.settings.validation
    cap = v.name_max_length
    any_placeholder = re.compile(v.placeholder_pattern)
    unique = re.compile(v.unique_name_pattern)
    for entry in s.entries:
        test_id = str(entry.get(s.settings.data.id_field, ""))
        for section in v.unique_name_sections:
            for key, value in _keyed_strings(entry.get(section)):
                if key in v.name_keys and not any_placeholder.search(value):
                    yield _f(
                        "names_unique",
                        f"seeded name {value!r} is a literal: use the unique-name placeholder "
                        f"(e.g. {s.settings.generate.placeholder_token})",
                        test=test_id,
                    )
        for value in _strings(entry):
            match = unique.match(value)  # a name starts with the placeholder; messages don't
            if match is not None:
                length = int(match.group(1)) + len(unique.sub("", value))
                if length > cap:
                    yield _f(
                        "name_length",
                        f"{value!r} can be {length} characters; the limit is {cap}",
                        test=test_id,
                    )
    assert s.tree is not None
    known = {v.unique_name_helper, *v.unique_name_helpers.values()}
    for cls, fn in s.tests:
        helper = _name_helper(s, cls)
        for node in ast.walk(fn):
            if not isinstance(node, ast.Call):
                continue
            name = dotted(node.func)
            if name in known and name != helper:
                yield _f(
                    "names_unique",
                    f"{name}() belongs to another base class; this class's base provides "
                    f"{helper}()",
                    line=node.lineno,
                    test=fn.name,
                )
            elif name == helper and node.args:
                limit = node.args[0]
                if (
                    isinstance(limit, ast.Constant)
                    and isinstance(limit.value, int)
                    and limit.value > cap
                ):
                    yield _f(
                        "name_length",
                        f"{helper}({limit.value}) exceeds the name limit {cap}",
                        line=node.lineno,
                    )
    helper = v.unique_name_helper
    for node in ast.walk(s.tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if (
                    isinstance(target, ast.Attribute)
                    and target.attr in v.name_keys
                    and isinstance(node.value, ast.Constant)
                    and isinstance(node.value.value, str)
                ):
                    yield _f(
                        "names_unique",
                        f"typed name {node.value.value!r} is a literal: use {helper}(N) or the "
                        "entry's placeholder name",
                        line=node.lineno,
                    )


def check_capability_gates(s: Subject) -> Iterator[Finding]:
    """Seed only the gates the component's features use (warning)."""
    v = s.settings.validation
    path = v.capability_path.split(".")
    for cls, fn in s.tests:
        found = markers(cls.decorator_list if cls else [])
        found.update(markers(fn.decorator_list))
        component = (found.get("component") or [""])[0]
        allowed = v.capability_gates.get(component)
        if allowed is None:
            continue
        for entry in s.entries_for(fn.name):
            blocks = [entry, *(t for t in entry.get("tenants", []) if isinstance(t, dict))]
            gates: set[str] = set()
            for block in blocks:
                found_gates = _get_path(block, path)
                if isinstance(found_gates, dict):
                    gates |= set(found_gates)
            extra = sorted(gates - set(allowed))
            if extra:
                yield _f(
                    "capabilities",
                    f"seeds capability gates {component!r} features don't use: {extra}",
                    "warning",
                    test=str(entry.get(s.settings.data.id_field)),
                )


# --- heuristics (warnings) ------------------------------------------------------------------


def check_claims(s: Subject) -> Iterator[Finding]:
    sections = s.settings.data.section_helpers()
    generic = {s.settings.index.test_function_prefix}
    ignore = frozenset(
        p.rsplit(".", 1)[-1]
        for p in [*s.settings.data.access, s.settings.validation.assertion_object]
    )
    assert s.tree is not None
    for cls, fn in s.tests:
        found = markers(cls.decorator_list if cls else [])
        generic.update(v for v in found.get("component", []))
        sources: list[tuple[str, str]] = [
            ("docstring", c) for c in claims.outcome_claims(docstring(fn))
        ]
        if not sources:  # no docstring outcome: the name is the only claim
            name = claims.name_claim(fn.name, s.settings.index.test_function_prefix, generic)
            if name:
                sources.append(("name", name))
        chains = s.chains.get(fn.name)
        actions = {
            claims.norm(w)
            for use in (chains.uses if chains else [])
            for step in use.steps
            for w in split_identifier(step.name)
        }
        gaps = claims.find_gaps(
            sources,
            s.checks.get(fn.name, []),
            s.entries_for(fn.name),
            sections,
            ignore,
            actions=actions,
            data=(data := claims.data_locals(fn, s.settings.data.access)),
            handed=_handed(s, cls, s.checks.get(fn.name, []), data),
        )
        for gap in gaps:
            yield _f(
                "claims",
                f"{gap.source} claims {gap.clause!r}: {gap.reason}",
                "warning",
                test=fn.name,
            )


def _handed(
    s: Subject, cls: ast.ClassDef | None, checks: list[CheckCall], data: dict[str, str]
) -> dict[int, dict[str, set[str] | None]]:
    """Per check call, the keys its helper reads of each data local it is given."""
    from ticket2test.validate.subkeys import call_reads

    access = s.settings.data.access
    return {id(c.node): call_reads(c.node, cls, s.resolver, data, access) for c in checks}


def check_draft_outcome(s: Subject) -> Iterator[Finding]:
    """The draft's expected outcome is about the module: some test must check it."""
    if s.draft is None or not s.draft.expected_outcome:
        return
    ignore = frozenset(
        p.rsplit(".", 1)[-1]
        for p in [*s.settings.data.access, s.settings.validation.assertion_object]
    )
    all_checks = [c for _, fn in s.tests for c in s.checks.get(fn.name, [])]
    data: dict[str, str] = {}
    handed: dict[int, dict[str, set[str] | None]] = {}
    for cls, fn in s.tests:
        own = claims.data_locals(fn, s.settings.data.access)
        data.update(own)
        handed.update(_handed(s, cls, s.checks.get(fn.name, []), own))
    gaps = claims.find_gaps(
        [("expected outcome", s.draft.expected_outcome)],
        all_checks,
        s.entries,
        s.settings.data.section_helpers(),
        ignore,
        data=data,
        handed=handed,
    )
    for gap in gaps:
        yield _f("claims", f"{gap.source} claims {gap.clause!r}: {gap.reason}", "warning")


def check_variants(s: Subject) -> Iterator[Finding]:
    """Every variant the draft lists becomes a case: one of its input values appears in the
    code (a string literal, e.g. a parametrize value) or in the data. A draft asking for
    viewers and editors must not come back with viewers only."""
    if s.draft is None or not s.draft.variants:
        return
    assert s.tree is not None
    literals = {
        n.value.lower()
        for n in ast.walk(s.tree)
        if isinstance(n, ast.Constant) and isinstance(n.value, str)
    }
    texts = (
        literals
        | {v.lower() for v in _strings(s.entries)}
        | {i.lower() for i in s.generated.test_ids}
    )
    blob = "\n".join(texts)
    for variant in s.draft.variants:
        values = [i.value.strip().lower() for i in variant.inputs if len(i.value.strip()) > 1]
        if not values:
            continue
        if not any(v in blob or (v.endswith("s") and v[:-1] in blob) for v in values):
            shown = ", ".join(f"{i.name}={i.value!r}" for i in variant.inputs)
            yield _f(
                "variants",
                f"the draft's variant {variant.name!r} ({shown}) has no case: none of its "
                "values is in the code or the data. Add a parametrize value and an entry for it.",
            )


def check_private(s: Subject) -> Iterator[Finding]:
    """No private term (``security.private_terms``) and no redaction mark in the output. The
    term is named by its position in the list, never by its text."""
    terms = PrivateTerms(s.settings.security.private_terms)
    data_text = json.dumps(s.entries, ensure_ascii=False, indent=1)
    for where, text in (("code", s.code), ("data", data_text)):
        for hit in terms.find(text):
            yield _f(
                "private",
                f"private term #{hit.term} is in the {where} (line {hit.line})",
                line=hit.line if where == "code" else None,
            )
        if MARK in text:
            yield _f(
                "private",
                f"a redacted name {MARK} is in the {where}: the LLM only saw it redacted; "
                "the reviewer must write the real value",
            )


def check_payloads(s: Subject) -> Iterator[Finding]:
    """Masked payloads were restored, and no new instruction-like text appeared."""
    data_text = json.dumps(s.entries, ensure_ascii=False)
    for where, text in (("code", s.code), ("data", data_text)):
        for token in sorted(set(TOKEN.findall(text))):
            yield _f(
                "payloads",
                f"masked payload token [[PAYLOAD_{token}]] left in the {where}: it was not "
                "restored (an unknown token, or not inside a plain string literal)",
            )
    patterns = [re.compile(p, re.IGNORECASE) for p in s.settings.security.masking.patterns]
    if not patterns:
        return
    known = _known_texts(s)
    for value in _strings(s.entries) | _code_strings(s.tree):
        if any(p.search(value) for p in patterns) and not any(value in k for k in known):
            yield _f(
                "payloads",
                f"instruction-like text not found in the suite's data or the draft: "
                f"{value[:80]!r}. Confirm it is intended test data.",
                "warning",
            )


def _known_texts(s: Subject) -> list[str]:
    """Texts a payload may legitimately come from: the suite's data entries and the draft."""
    known: list[str] = []
    if s.index is not None:
        index = s.index
        known += _per_index(index, "known_texts", lambda: _suite_texts(index))
    if s.draft is not None:
        known.append(s.draft.model_dump_json())
        known.extend(_strings(s.draft.model_dump()))
    return known


def _suite_texts(index: IndexData) -> list[str]:
    texts: list[str] = []
    for chunk in index.chunks:
        if chunk.data_entries:
            texts.append(json.dumps(chunk.data_entries, ensure_ascii=False))
            texts.extend(_strings(chunk.data_entries))
    return texts


def _code_strings(tree: ast.Module | None) -> set[str]:
    if tree is None:
        return set()
    return {
        n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)
    }


def check_unstated_constants(s: Subject) -> Iterator[Finding]:
    v = s.settings.validation
    paging = set(v.paging_actions)
    constants = set(v.constant_properties)
    for _, fn in s.tests:
        uses = s.chains.get(fn.name)
        if uses is None:
            continue
        names = {step.name for use in uses.uses for step in use.steps}
        if not names & paging or names & constants:
            continue
        counts = any(
            isinstance(n, ast.Call) and dotted(n.func) == "len"
            for c in s.checks.get(fn.name, [])
            for n in ast.walk(c.node)
        )
        if counts:
            yield _f(
                "constants",
                f"pages through results and checks a count, but never reads "
                f"{' / '.join(sorted(constants))}: the expected numbers depend on an unstated "
                "page size",
                "warning",
                test=fn.name,
            )


GAP_PREFIX = "NEEDS:"


def gap_placeholders(fn: ast.FunctionDef) -> list[tuple[int, str]]:
    """(line, text) of each ``raise NotImplementedError("NEEDS: ...")`` in a test: a step or
    check the suite has no member for, left in place for the reviewer (generate_v7)."""
    found: list[tuple[int, str]] = []
    for node in ast.walk(fn):
        if not (isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call)):
            continue
        if dotted(node.exc.func) != "NotImplementedError" or not node.exc.args:
            continue
        arg = node.exc.args[0]
        text = (
            arg.value.strip()
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str)
            else ""
        )
        if text.startswith(GAP_PREFIX):
            found.append((node.lineno, text))
    return found


def check_gap_placeholders(s: Subject) -> Iterator[Finding]:
    """A warning per NEEDS placeholder, and one when the reply's ``missing`` list has fewer
    rows than the test has placeholders: the reviewer must see every gap."""
    total = 0
    for _, fn in s.tests:
        for line, text in gap_placeholders(fn):
            total += 1
            yield _f(
                "gaps", f"left for a missing member: {text}", "warning", test=fn.name, line=line
            )
    listed = len(s.generated.noted_missing)
    if total > listed:
        yield _f(
            "gaps",
            f"{total} NEEDS placeholder(s) but {listed} row(s) in missing: list the member each "
            "placeholder needs",
            "warning",
        )


_COMMON_ATTRS = frozenset(
    {n for t in (str, bytes, dict, list, tuple, set, int, float) for n in dir(t)}
)


def _suite_attributes(index: IndexData) -> frozenset[str]:
    """Every attribute name read, called or assigned anywhere in the indexed code, and every
    member a catalog class defines."""
    found: set[str] = {m for e in index.catalog.classes.values() for m in e.members}
    for chunk in index.chunks:
        for text in (chunk.code, textwrap.dedent(chunk.code)):
            try:
                tree = ast.parse(text)
            except SyntaxError:
                continue
            found |= {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
            break
    return frozenset(found)


def check_unseen_names(s: Subject) -> Iterator[Finding]:
    """``validation.unseen_names``: an attribute on a chain from ``self`` or a local that no
    class defines and no code of the suite uses anywhere is invented (a chain step the catalog
    can't type is otherwise let through). The test's own module may define it."""
    if not s.settings.validation.unseen_names or s.index is None or s.tree is None:
        return
    index = s.index
    known = _per_index(index, "suite_attributes", lambda: _suite_attributes(index))
    # attributes a class decorator injects are members of the classes it decorates (read here,
    # not cached: a catalog may change while the chunks stay the same)
    known = known | {a for attrs in index.catalog.decorator_attributes.values() for a in attrs}
    own = {
        n.attr
        for n in ast.walk(s.tree)
        if isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Store)
    }
    own |= {n.name for n in ast.walk(s.tree) if isinstance(n, ast.FunctionDef | ast.ClassDef)}
    imported = bound_names(s.tree)
    v = s.settings.validation
    # the assertion object's members belong to the test framework's own class (outside the
    # repo, so no catalog entry): the assertions check judges those calls
    asserting = {v.assertion_object, *v.extra_assertion_objects}
    for _, fn in s.tests:
        local = {a.arg for a in fn.args.args} | {
            n.id for n in ast.walk(fn) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)
        }
        seen: set[str] = set()
        for node in ast.walk(fn):
            if not isinstance(node, ast.Attribute) or node.attr in seen:
                continue
            root = node.value
            while isinstance(root, ast.Attribute | ast.Call | ast.Subscript):
                root = root.func if isinstance(root, ast.Call) else root.value
            if not isinstance(root, ast.Name):
                continue
            if root.id != "self" and (root.id not in local or root.id in imported):
                continue
            name = node.attr
            if name in known or name in own or name in _COMMON_ATTRS or name.startswith("__"):
                continue
            if ast.unparse(node.value) in asserting:
                continue
            seen.add(name)
            yield _f(
                "names",
                f".{name} is defined by no class and used by no code in the suite: if no "
                "member does this step, mark it with a NEEDS placeholder instead",
                test=fn.name,
                line=node.lineno,
            )


# --- orchestration --------------------------------------------------------------------------

CHECKS: list[tuple[str, Check]] = [
    ("imports", check_imports),
    ("names", check_names),
    ("base_class", check_base_class),
    ("chains", check_chains),
    ("unseen_names", check_unseen_names),
    ("assertions", check_assertions),
    ("markers", check_markers),
    ("naming", check_naming),
    ("style", check_style),
    ("ids", check_ids_and_entries),
    ("data_keys", check_data_keys),
    ("unread_subkeys", check_unread_subkeys),
    ("data_file", check_data_file),
    ("data_shape", check_data_shape),
    ("seeded_names", check_seeded_names),
    ("capabilities", check_capability_gates),
    ("claims", check_claims),
    ("expectations_in_code", check_expectations_in_code),
    ("known_spelling", check_known_spelling),
    ("unsupported_values", check_unsupported_values),
    ("hooks", check_hooks),
    ("page_locators", check_page_locators),
    ("raw_driver", check_raw_driver),
    ("star_imports", check_star_imports),
    ("risky", check_risky_patterns),
    ("constructed_pages", check_constructed_pages),
    ("path_strings", check_path_strings),
    ("draft_outcome", check_draft_outcome),
    ("variants", check_variants),
    ("constants", check_unstated_constants),
    ("payloads", check_payloads),
    ("private", check_private),
    ("gaps", check_gap_placeholders),
]


def validate_generated(
    generated: GeneratedTest,
    catalog: SymbolCatalog,
    settings: Settings,
    first_party: list[str] | None = None,
    draft: TestCaseDraft | None = None,
    data_text: str | None = None,
    imports: dict[str, list[str]] | None = None,
    index: IndexData | None = None,
) -> ValidationReport:
    """Run every check. ``data_text`` is the written data file, if any (checks formatting);
    ``imports`` are the repo's import statements per module (see ``module_imports``), so names
    a package re-exports count as existing; ``index`` (the target repo's) lets the checks
    follow reuse: inherited tests, and helpers or tests the test calls in base classes."""
    subject = Subject(
        generated, settings, catalog, first_party or [], draft, data_text, imports or {}
    )
    subject.index = index
    report = ValidationReport(checks_run=["syntax"])
    report.findings += list(check_syntax(subject))
    if subject.tree is None:
        return report
    _prepare(subject)
    for name, check in CHECKS:
        report.checks_run.append(name)
        report.findings += list(check(subject))
    return report


def chain_analysis(
    generated: GeneratedTest, index: IndexData, settings: Settings
) -> dict[str, FunctionChains]:
    """The validator's chain analysis of a generated test (test name -> chains), for code that
    needs the missing members themselves rather than error messages (gaps/)."""
    subject = Subject(generated, settings, index.catalog, [], None, None, {})
    subject.index = index
    if next(iter(check_syntax(subject)), None) is not None or subject.tree is None:
        return {}
    _prepare(subject)
    return dict(subject.chains)


def _is_testcase(cls: ast.ClassDef, bases: list[ClassEntry], testcase: list[str]) -> bool:
    """The class inherits unittest.TestCase: itself, or a repo base up its lineage."""
    names = set(testcase) | {t.rsplit(".", 1)[-1] for t in testcase}
    written = [dotted(b) for b in cls.bases] + [w for b in bases for w in b.bases]
    return any(w in names or w.rsplit(".", 1)[-1] in names for w in written)


def _prepare(s: Subject) -> None:
    assert s.tree is not None
    v, d = s.settings.validation, s.settings.data
    statements = [
        ast.get_source_segment(s.code, node) or ""
        for node in s.tree.body
        if isinstance(node, ast.Import | ast.ImportFrom)
    ]
    names, stars = import_map(statements, s.module)  # names resolve through this file's imports
    s.catalog = s.catalog.model_copy(
        update={
            "module_names": {**s.catalog.module_names, s.module: names},
            "star_imports": {**s.catalog.star_imports, s.module: stars},
        }
    )
    s.base = next(  # where chains start when a class's own bases aren't in the repo
        (
            c
            for c in (s.catalog.class_named(b) for b in suite_base_classes(s.catalog, s.settings))
            if c is not None
        ),
        None,
    )
    s.tests = test_functions(
        s.tree, s.settings.index.test_function_prefix, s.settings.index.test_class_prefix
    )
    helpers = set(d.helper_patterns())
    module = s.module
    reuse = Resolver(s.tree, module, s.index, d.access, helpers)
    s.resolver = reuse
    prefix = s.settings.index.test_function_prefix
    s.uses = dict(data_use(s.code, d.access, list(helpers), prefix))  # module-level tests
    path_helpers = path_string_helpers(s.index, s.settings)
    hooks = s.settings.generate.scaffold_methods  # setup/teardown: run for every test
    objects = [v.assertion_object, *v.extra_assertion_objects, *module_testcases(s.tree)]
    if s.index is not None:  # x = unittest.TestCase(...) in any module (imported helpers)
        objects += _per_index(s.index, "testcases", lambda: repo_testcases(s.index))
    waits = None
    if v.wait_checks:
        patterns = tuple(v.wait_patterns)
        pages = (
            _per_index(s.index, ("pages", patterns), lambda: reuse.checking_page_methods(patterns))
            if s.index
            else frozenset()
        )
        waits = WaitChecks(patterns, pages)
    locals_of: dict[int, set[str]] = {}  # per class: a walk of the whole class, done once
    for cls, fn in s.tests:
        if cls is not None and id(cls) not in locals_of:
            injected = {  # what the class's decorators add to it (catalog.decorator_attributes)
                name
                for d in cls.decorator_list
                for name in s.catalog.decorator_attributes.get(
                    dotted(d.func if isinstance(d, ast.Call) else d).rpartition(".")[2], []
                )
            }
            locals_of[id(cls)] = class_local_members(cls) | injected
        local = locals_of[id(cls)] if cls else set()
        bases = reuse.repo_bases(cls) if cls else []
        start = bases[0] if bases else s.base  # the class's own base, else the suite's
        resolver = ChainResolver(s.catalog, start, local, path_helpers, bases[1:])
        s.chains[fn.name] = function_chains(fn, resolver)
        self_asserts = cls is not None and _is_testcase(cls, bases, v.testcase_bases)
        s.checks[fn.name] = check_calls(
            fn,
            objects,
            helpers,
            self_asserts,
            v.check_helpers,
        )
        if cls is not None:
            s.uses[fn.name] = reuse.data_use(cls, fn, hooks)
            s.deep_checks[fn.name] = reuse.checks_through_calls(
                cls,
                fn,
                objects,
                self_asserts,
                v.check_helpers,
                hooks,
                waits,
            )
        elif waits is not None:  # a module-level test
            s.deep_checks[fn.name] = fails_itself(fn, waits, self_receiver=False)
    for cls in reuse.classes():
        if not cls.name.startswith(s.settings.index.test_class_prefix):
            continue
        for test in reuse.inherited_tests(cls, prefix):
            s.inherited_ids += test.ids
            method = reuse.method(cls, test.name)
            if method is not None:
                s.uses[test.name] = reuse.data_use(cls, method, hooks)


def _strings(value: Any) -> set[str]:
    found: set[str] = set()

    def walk(node: Any) -> None:
        if isinstance(node, str):
            found.add(node)
        elif isinstance(node, list):
            for item in node:
                walk(item)
        elif isinstance(node, dict):
            for item in node.values():
                walk(item)

    walk(value)
    return found


def _keyed_strings(value: Any) -> Iterator[tuple[str, str]]:
    if isinstance(value, list):
        for item in value:
            yield from _keyed_strings(item)
    elif isinstance(value, dict):
        for key, item in value.items():
            if isinstance(item, str):
                yield key, item
            else:
                yield from _keyed_strings(item)


def _get_path(value: Any, path: list[str]) -> Any:
    for part in path:
        if not isinstance(value, dict):
            return None
        value = value.get(part)
    return value
