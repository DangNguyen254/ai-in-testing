"""Build the suite model from an index (phases 1 and 2 of the plan, 9.3).

Nodes: modules, classes, members (with a finer kind, signature, return text, first docstring
line), module functions and tests. Edges: ``inherits`` (class -> base), ``calls`` and
``writes`` (a test or a function -> the member or function it reaches), each with its line and
whether it resolved. A call site is never matched by bare name: it resolves through the
catalog's chain typing from the enclosing class (``self`` chains and locals bound to one) or
through the module's imports (module-level names), or it stays unresolved with its reason.
"""

from __future__ import annotations

import ast
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from typing import Literal

from ticket2test.config import Settings
from ticket2test.index.callnames import MODULE, _body, _Names
from ticket2test.index.catalog import SymbolCatalog
from ticket2test.index.chunks import is_test_file
from ticket2test.index.extract import ClassInfo, FunctionInfo
from ticket2test.index.indexer import IndexData
from ticket2test.index.usage import _function
from ticket2test.validate.code import dotted

MemberKind = Literal["method", "property", "settable", "field", "page"]
How = Literal["self", "local", "module"]
# Why a call site didn't resolve: the chain's first step isn't a member of the class
# (``no_root``), a step's type is unknown (``unknown_type``), the last member isn't on the
# class reached (``missing``), a module-level name the module doesn't import or define
# (``unknown_name``), a name imported from outside the indexed suite (``external``), or a
# module function whose result is then used (``unknown_type`` too).
Reason = Literal["", "no_root", "unknown_type", "missing", "unknown_name", "external"]


@dataclass(frozen=True)
class ModuleNode:
    module: str
    file_path: str
    layer: str  # test, page, framework


@dataclass(frozen=True)
class ClassNode:
    qualname: str
    name: str
    module: str
    file_path: str
    line: int
    layer: str  # test, page, framework
    bases: tuple[str, ...]  # in-repo bases, resolved (qualnames)
    external_bases: tuple[str, ...]  # as written


@dataclass(frozen=True)
class MemberNode:
    owner: str  # the defining class's qualname
    name: str
    kind: MemberKind
    line: int
    signature: str  # "(self, name, scope=None)"; "" for a field
    returns: str  # the return annotation or the type text, as written; "" when none
    type: str  # the class the member leads to, when the catalog types it; else ""
    doc: str  # first docstring line


@dataclass(frozen=True)
class FunctionNode:
    qualname: str
    module: str
    file_path: str
    line: int
    signature: str
    doc: str
    fixture: bool


@dataclass(frozen=True)
class TestNode:
    id: str  # the chunk id
    file_path: str
    class_qualname: str  # "" for a module-level test
    name: str


@dataclass(frozen=True)
class Edge:
    kind: Literal["inherits", "calls", "writes", "leads_to"]
    source: str  # a class qualname, a test chunk id, or a function / method qualname
    source_kind: Literal["class", "test", "function", "method", "member"]
    target: str  # the member (``pkg.mod.Class.member``) or function reached; "" if unresolved
    text: str  # the call as written, ``self.`` kept, arguments dropped
    line: int
    how: How | Literal[""] = ""
    reason: Reason = ""
    chain: str = ""  # what ``text`` resolves to: "self.<...>" or "::<...>" (locals followed)
    owner: str = ""  # the class ``self`` is, for a test or a method; "" otherwise

    @property
    def resolved(self) -> bool:
        return bool(self.target)


@dataclass
class SuiteModel:
    modules: list[ModuleNode] = field(default_factory=list)
    classes: list[ClassNode] = field(default_factory=list)
    members: list[MemberNode] = field(default_factory=list)
    functions: list[FunctionNode] = field(default_factory=list)
    tests: list[TestNode] = field(default_factory=list)
    edges: list[Edge] = field(default_factory=list)


def _signature(fn: FunctionInfo) -> str:
    parsed = _function(fn.code)
    return f"({ast.unparse(parsed.args)})" if parsed is not None else ""


def _first_line(doc: str | None) -> str:
    return (doc or "").strip().splitlines()[0].strip() if (doc or "").strip() else ""


def _is_property(fn: FunctionInfo) -> bool:
    return any(
        d.split("(")[0].split(".")[-1] in ("property", "cached_property") for d in fn.decorators
    )


def _class_members(
    cls: ClassInfo, qual: str, catalog: SymbolCatalog, pages: set[str]
) -> list[MemberNode]:
    entry = catalog.classes.get(qual)
    if entry is None:
        return []
    setters = {
        d.split(".")[0] for fn in cls.methods for d in fn.decorators if d.endswith(".setter")
    }
    getters = {fn.name: fn for fn in cls.methods if not any(".setter" in d for d in fn.decorators)}
    types = catalog.member_types(qual)
    found: list[MemberNode] = []
    for name, member in entry.members.items():
        target = types.get(name)
        type_name = target.qualname if target is not None and member.kind != "method" else ""
        fn = getters.get(name)
        kind: MemberKind
        if member.kind == "method":
            kind = "method"
        elif type_name and type_name in pages:
            kind = "page"
        elif member.kind == "property":
            kind = "settable" if name in setters else "property"
        else:
            kind = "field"
        found.append(
            MemberNode(
                owner=qual,
                name=name,
                kind=kind,
                line=member.line,
                signature=_signature(fn) if fn is not None and member.kind == "method" else "",
                returns=member.type_text or "",
                type=type_name,
                doc=_first_line(fn.docstring) if fn is not None else "",
            )
        )
    return found


class _Resolver:
    """Resolves one call site's dotted name to a member or function qualname."""

    def __init__(
        self,
        catalog: SymbolCatalog,
        functions: set[str],
        modules: set[str],
        variables: dict[str, str],
    ) -> None:
        self.catalog = catalog
        self.functions = functions
        self.modules = modules
        self.variables = variables  # module-level ``X = SomeClass(...)``: qualname -> class
        # Fields typed by usage (``usage_types``): (defining class, name) -> class
        # Fields typed by usage (``usage_types``): (defining class, name) -> the candidate
        # classes (one, or several siblings that all cover what is called through it)
        self.usage: dict[tuple[str, str], list[str]] = {}

    def step(self, owner: str, raw: str) -> tuple[list[str], Reason]:
        """The classes one step (``name`` or ``name()``) leads to from the class ``owner``
        (one, or several usage candidates; empty with a reason when none). Where the catalog
        can't type it: the type another definition of the member up the class tree gives it
        (a base's annotated field), else its usage type."""
        res = self.catalog.resolve_chain(owner, [raw])
        if res.ok and res.types and res.types[-1]:
            return [res.types[-1]], ""
        name = raw.removesuffix("()")
        if self.catalog.member(owner, name) is None:
            return [], "missing"
        for cls in self.catalog.mro(owner):
            if name not in cls.members:
                continue
            typed = (
                self.catalog.member_types(cls.qualname).get(name)
                if not raw.endswith("()")
                else None
            )
            if typed is not None:
                return [typed.qualname], ""
            if (cls.qualname, name) in self.usage:
                return self.usage[(cls.qualname, name)], ""
        return [], "unknown_type"

    def from_class(self, start: str, steps: list[str]) -> tuple[str, Reason]:
        """``steps`` from the class ``start`` (qualname): the last step's defining class and
        name. Through a field with several usage candidates, a call resolves only when every
        candidate reaches the same definition."""
        *path, last = steps
        owners = [start]
        for i, raw in enumerate(path):
            reached: set[str] = set()
            for owner in owners:
                typed, reason = self.step(owner, raw)
                if not typed:
                    if reason == "missing" and i == 0:
                        external = self.catalog.external_bases(owner)
                        return "", "external" if external else "no_root"
                    return "", reason
                reached.update(typed)
            owners = sorted(reached)
        name = last.removesuffix("()")
        defined: set[str] = set()
        for owner in owners:
            found = self.catalog.member(owner, name)
            if found is None:
                if self.catalog.external_bases(owner):  # e.g. a method of a library base
                    return "", "external"
                return "", "no_root" if not path else "missing"
            defined.add(found[0].qualname)
        if len(defined) != 1:
            return "", "unknown_type"
        return f"{defined.pop()}.{name}", ""

    def from_module(self, module: str, name: str) -> tuple[str, Reason]:
        """A module-level name (``helper``, ``Page().open``, ``mod.helper``) as ``module``
        sees it: the longest head the module imports or defines, then the rest as a chain."""
        parts = name.split(".")
        target: str | None = None
        for cut in range(len(parts), 0, -1):
            head = ".".join(p.removesuffix("()") for p in parts[:cut])
            target = self.catalog.imported(module, head)
            if target is None:
                continue
            rest = parts[cut:]
            if target in self.catalog.classes:
                return (target, "") if not rest else self.from_class(target, rest)
            if target in self.functions:
                return (target, "") if not rest else ("", "unknown_type")
            if target in self.variables and rest:
                return self.from_class(self.variables[target], rest)
        # ``target`` is now what the first name alone gives (the shortest head)
        if target is None:
            return "", "unknown_name"
        if any(target == m or target.startswith(m + ".") for m in self.modules):
            return "", "missing"
        return "", "external"


Site = tuple[str, str, int, How, str, Reason, str]


def _sites(
    fn: ast.FunctionDef,
    first_line: int,
    module: str,
    owner: str,
    resolver: _Resolver,
    skip: set[str],
) -> list[Site]:
    """(kind, text, line, how, target, reason, chain) for each call and ``self`` write."""
    names = _Names(fn)
    out: list[Site] = []
    offset = first_line - fn.lineno

    def resolve(written: str, kind: str, line: int) -> None:
        head = written.split(".")[0]
        name = names.chain(written, whole=False)
        how: How = "local" if head in names.bound else "self" if head == "self" else "module"
        if name.startswith("self."):
            steps = name.removeprefix("self.").split(".")
            if steps[0] in skip or steps[0].startswith("assert"):
                return
            if not owner:
                out.append((kind, written, line, how, "", "no_root", name))
                return
            target, reason = resolver.from_class(owner, steps)
        elif name.startswith(MODULE) and len(name) > len(MODULE):
            target, reason = resolver.from_module(module, name.removeprefix(MODULE))
        else:
            return
        out.append((kind, written, line, how, target, reason, name))

    for node in _body(fn):
        if isinstance(node, ast.Call):
            written = dotted(node.func)
            if written:
                resolve(written, "calls", node.lineno + offset)
        elif isinstance(node, ast.Assign | ast.AugAssign | ast.AnnAssign):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                written = dotted(target) if isinstance(target, ast.Attribute) else ""
                if written.count(".") >= 1 and names.chain(written, False).startswith("self."):
                    resolve(written, "writes", node.lineno + offset)
    return out


def build_suite_model(index: IndexData, settings: Settings) -> SuiteModel:
    catalog = index.catalog
    pages = set(catalog.page_objects)
    v = settings.validation
    skip = {o.removeprefix("self.") for o in [v.assertion_object, *v.extra_assertion_objects]}
    model = SuiteModel()
    infos = {path: r.info for path, r in sorted(index.files.items()) if r.info is not None}
    module_of = {path: info.module for path, info in infos.items()}
    functions = {f"{i.module}.{f.name}" for i in infos.values() for f in i.functions}
    variables: dict[str, str] = {}
    for info in infos.values():
        for assign in info.assignments:
            typed = catalog.resolve_type(assign.annotation or assign.call, info.module)
            if typed is not None:
                variables[f"{info.module}.{assign.name}"] = typed.qualname
    resolver = _Resolver(catalog, functions, set(module_of.values()), variables)

    for path, info in infos.items():
        test = is_test_file(path, settings.index)
        own_pages = any(f"{info.module}.{c.name}" in pages for c in info.classes)
        layer = "test" if test else "page" if own_pages else "framework"
        model.modules.append(ModuleNode(info.module, path, layer))
        for fn in info.functions:
            qual = f"{info.module}.{fn.name}"
            fixture = any(d.split("(")[0] in ("pytest.fixture", "fixture") for d in fn.decorators)
            model.functions.append(
                FunctionNode(
                    qual, info.module, path, fn.start_line, _signature(fn),
                    _first_line(fn.docstring), fixture,
                )
            )  # fmt: skip
            if not test:
                _add_sites(model, fn, qual, "function", info.module, "", resolver, skip)
        for cls in info.classes:
            qual = f"{info.module}.{cls.name}"
            entry = catalog.classes.get(qual)
            if entry is None:
                continue
            bases = tuple(c.qualname for c in catalog.mro(qual)[1:] if c.qualname != qual)
            direct = [
                b
                for b in (catalog.class_named(x, info.module) for x in entry.bases)
                if b is not None
            ]
            model.classes.append(
                ClassNode(
                    qual, cls.name, info.module, path, cls.start_line,
                    "test" if test else "page" if qual in pages else "framework",
                    bases, tuple(catalog.external_bases(qual)),
                )
            )  # fmt: skip
            for base in direct:
                model.edges.append(
                    Edge("inherits", qual, "class", base.qualname, base.name, cls.start_line)
                )
            model.members += _class_members(cls, qual, catalog, pages)
            for method in cls.methods:
                # a test class's own helpers too (2026-11-25: their calls were missing from the
                # graph); its test methods come in below as tests, from their chunks
                if test and method.name.startswith(settings.index.test_function_prefix):
                    continue
                _add_sites(
                    model, method, f"{qual}.{method.name}", "method", info.module, qual,
                    resolver, skip,
                )  # fmt: skip

    for chunk in index.chunks:
        if chunk.kind != "test" or chunk.inherited_from:
            continue
        module = module_of.get(chunk.file_path, "")
        owner = catalog.class_named(chunk.class_name, module) if chunk.class_name else None
        owner_qual = owner.qualname if owner is not None else ""
        model.tests.append(TestNode(chunk.id, chunk.file_path, owner_qual, chunk.symbol_name))
        parsed = _function(chunk.code)
        if parsed is None:
            continue
        for kind, text, line, how, target, reason, chain in _sites(
            parsed, chunk.start_line + (parsed.lineno - 1), module, owner_qual, resolver, skip
        ):
            model.edges.append(
                Edge(kind, chunk.id, "test", target, text, line, how, reason, chain, owner_qual)  # type: ignore[arg-type]
            )
    resolver.usage = usage_types(model, catalog)
    for i, e in enumerate(model.edges):
        if e.kind != "inherits" and not e.resolved and e.owner and e.chain.startswith("self."):
            target, reason = resolver.from_class(e.owner, e.chain.removeprefix("self.").split("."))
            model.edges[i] = replace(e, target=target, reason=reason)
    model.edges += _navigation(model, resolver)
    return model


def _navigation(model: SuiteModel, resolver: _Resolver) -> list[Edge]:
    """``leads_to`` edges: a member (``pkg.mod.Class.member``) -> each class it leads to, for
    fields and properties by their type, for methods by their return type, with the same
    typing as the call sites (a base's definition, usage types)."""
    found: list[Edge] = []
    for m in model.members:
        raw = f"{m.name}()" if m.kind == "method" else m.name
        typed, _ = resolver.step(m.owner, raw)
        for target in typed:
            found.append(Edge("leads_to", f"{m.owner}.{m.name}", "member", target, m.name, m.line))
    return found


def usage_types(
    model: SuiteModel, catalog: SymbolCatalog, min_calls: int = 3
) -> dict[tuple[str, str], list[str]]:
    """Types for untyped fields from what is called through them (``self.F.m(...)`` sites the
    first pass left unresolved): the suite classes, not test classes, whose members (their own
    and inherited) cover at least 90% of the members called that some suite class defines,
    the topmost of each line. Several
    are kept (siblings built from the same bases): a call through the field resolves only when
    they all reach the same definition (``from_class``). None when fewer than ``min_calls``
    members are called."""
    called: dict[tuple[str, str], set[str]] = defaultdict(set)
    for e in model.edges:
        if e.kind != "calls" or e.resolved or not e.owner or not e.chain.startswith("self."):
            continue
        steps = e.chain.removeprefix("self.").split(".")
        if len(steps) != 2 or steps[0].endswith("()"):
            continue
        found = catalog.member(e.owner, steps[0])
        if found is not None:
            called[(found[0].qualname, steps[0])].add(steps[1].removesuffix("()"))
    if not called:
        return {}
    tests = {c.qualname for c in model.classes if c.layer == "test"}
    names = {q: set(catalog.members_of(q)) for q in catalog.classes if q not in tests}
    known = set().union(*names.values())
    found_types: dict[tuple[str, str], list[str]] = {}
    for key, called_members in called.items():
        # members no suite class defines (set at run time, or a library's) tell no suite
        # class from another: coverage is over the rest
        members = called_members & known
        if len(members) < min_calls:
            continue
        covering = {q for q, have in names.items() if len(members & have) >= 0.9 * len(members)}
        top = [q for q in covering if not any(b.qualname in covering for b in catalog.mro(q)[1:])]
        if top:
            found_types[key] = sorted(top)
    return found_types


def _add_sites(
    model: SuiteModel,
    fn: FunctionInfo,
    qual: str,
    source_kind: Literal["function", "method"],
    module: str,
    owner: str,
    resolver: _Resolver,
    skip: set[str],
) -> None:
    parsed = _function(fn.code)
    if parsed is None:
        return
    for kind, text, line, how, target, reason, chain in _sites(
        parsed, fn.start_line, module, owner, resolver, skip
    ):
        model.edges.append(
            Edge(kind, qual, source_kind, target, text, line, how, reason, chain, owner)  # type: ignore[arg-type]
        )


def measures(model: SuiteModel) -> dict[str, Counter[str]]:
    """Counts only, no names: members by kind (and how many have a signature, a docstring, a
    type), and call / write sites by source, how and outcome."""
    out: dict[str, Counter[str]] = {}
    members: Counter[str] = Counter()
    for m in model.members:
        members[m.kind] += 1
        members["with a docstring"] += bool(m.doc)
        if m.kind in ("property", "settable", "field", "page"):
            members["value members"] += 1
            members["value members typed"] += bool(m.type)
    out["members"] = members
    out["classes"] = Counter(c.layer for c in model.classes)
    for source in ("test", "method", "function"):
        sites: Counter[str] = Counter()
        for e in model.edges:
            if e.source_kind != source or e.kind == "inherits":
                continue
            key = f"{e.kind} {e.how}"
            sites[key] += 1
            sites[f"{key} {'resolved' if e.resolved else e.reason}"] += 1
        out[f"sites in {source}s"] = sites
    return out
