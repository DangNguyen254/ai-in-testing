"""Queries over the suite model (plan 9.3, layer 3). In memory over a built ``SuiteModel``."""

from __future__ import annotations

from collections import defaultdict, deque
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

from ticket2test.index.tokens import tokenize
from ticket2test.suitemodel.build import ClassNode, Edge, MemberNode, SuiteModel


@dataclass
class Graph:
    """The model's lookups, built once."""

    classes: dict[str, ClassNode]
    leads: dict[str, set[str]]  # member qualname -> classes it leads to
    own: dict[str, list[str]]  # class -> its own members' names

    @classmethod
    def of(cls, model: SuiteModel) -> Graph:
        leads: dict[str, set[str]] = defaultdict(set)
        for e in model.edges:
            if e.kind == "leads_to":
                leads[e.source].add(e.target)
        own: dict[str, list[str]] = defaultdict(list)
        for m in model.members:
            own[m.owner].append(m.name)
        return cls({c.qualname: c for c in model.classes}, dict(leads), dict(own))

    def lineage(self, qualname: str) -> list[str]:
        """The class and its in-repo bases (method resolution order)."""
        node = self.classes.get(qualname)
        return [qualname, *(node.bases if node is not None else ())]

    def next_classes(self, qualname: str) -> set[str]:
        """Classes one member step away (own and inherited members)."""
        out: set[str] = set()
        for owner in self.lineage(qualname):
            for name in self.own.get(owner, []):
                out |= self.leads.get(f"{owner}.{name}", set())
        return out

    def reachable(self, entries: Iterable[str], limit: int = 100_000) -> set[str]:
        """Classes reached from ``entries`` through member steps, each visited once."""
        seen = set(entries)
        queue = deque(seen)
        while queue and len(seen) < limit:
            for target in self.next_classes(queue.popleft()):
                if target not in seen:
                    seen.add(target)
                    queue.append(target)
        return seen


def root_entries(model: SuiteModel, graph: Graph, roots: list[str]) -> set[str]:
    """The classes the chain roots (``nav``) lead to, from any class defining them."""
    return {
        target
        for m in model.members
        if m.name in roots
        for target in graph.leads.get(f"{m.owner}.{m.name}", set())
    }


def test_entries(model: SuiteModel, graph: Graph) -> set[str]:
    """Where tests start: their own class (its helpers and mixins), the classes its members
    lead to (``self.<x>``), and the classes they build or call through module-level names."""
    found: set[str] = set()
    for t in model.tests:
        if t.class_qualname:
            found.add(t.class_qualname)
            found |= graph.next_classes(t.class_qualname)
    for e in model.edges:
        if e.source_kind == "test" and e.how == "module" and e.target in graph.classes:
            found.add(e.target)
    return found


def navigation_measures(model: SuiteModel, roots: list[str]) -> dict[str, int]:
    """Of the suite classes whose members tests call (the defining classes of resolved test
    call targets, test classes aside): how many are reached from the roots alone, and from
    every place tests start. A class counts as reached when it or a class built on it is."""
    graph = Graph.of(model)
    used = {
        e.target.rpartition(".")[0]
        for e in model.edges
        if e.source_kind == "test" and e.kind == "calls" and e.target
    }
    used = {u for u in used if u in graph.classes and graph.classes[u].layer != "test"}

    def covered(reached: set[str]) -> set[str]:
        return {b for r in reached for b in graph.lineage(r)}

    from_roots = covered(graph.reachable(root_entries(model, graph, roots)))
    from_all = covered(
        graph.reachable(root_entries(model, graph, roots) | test_entries(model, graph))
    )
    return {
        "classes tests call into": len(used),
        "reached from the roots": len(used & from_roots),
        "reached from where tests start": len(used & from_all),
        "leads_to edges": sum(len(v) for v in graph.leads.values()),
    }


# --- related members and examples (plan 9.3: by structure, not words) ----------------------

Tier = Literal["own", "override", "sibling", "shared_state"]
TIERS: tuple[Tier, ...] = ("own", "override", "sibling", "shared_state")


@dataclass(frozen=True)
class Example:
    member: str  # the member this line uses (``pkg.mod.Class.member``)
    tier: Tier  # how it relates to the member asked about
    test: str  # the test chunk id
    text: str  # the call or write as written
    line: int


@dataclass
class Related:
    """Lookups for related members, built once from a model."""

    graph: Graph
    uses: dict[str, list[Edge]]  # member -> the test call / write sites reaching it
    subclasses: dict[str, set[str]]  # class -> its direct in-repo subclasses
    direct_bases: dict[str, list[str]]  # class -> its direct in-repo bases
    fields_of: dict[str, set[str]]  # method member -> the fields it writes
    writers_of: dict[str, set[str]]  # field member -> the methods writing it

    @classmethod
    def of(cls, model: SuiteModel, graph: Graph | None = None) -> Related:
        uses: dict[str, list[Edge]] = defaultdict(list)
        subclasses: dict[str, set[str]] = defaultdict(set)
        direct_bases: dict[str, list[str]] = defaultdict(list)
        fields_of: dict[str, set[str]] = defaultdict(set)
        writers_of: dict[str, set[str]] = defaultdict(set)
        for e in model.edges:
            if e.kind == "inherits":
                subclasses[e.target].add(e.source)
                direct_bases[e.source].append(e.target)
            elif e.source_kind == "test" and e.target and e.kind in ("calls", "writes"):
                uses[e.target].append(e)
            elif e.source_kind == "method" and e.kind == "writes" and e.target:
                fields_of[e.source].add(e.target)
                writers_of[e.target].add(e.source)
        return cls(
            graph or Graph.of(model), dict(uses), dict(subclasses), dict(direct_bases),
            dict(fields_of), dict(writers_of),
        )  # fmt: skip

    def _defines(self, cls: str, name: str) -> bool:
        return name in self.graph.own.get(cls, [])

    def _descendants(self, cls: str, limit: int = 2000) -> set[str]:
        seen: set[str] = set()
        queue = deque([cls])
        while queue and len(seen) < limit:
            for sub in self.subclasses.get(queue.popleft(), set()):
                if sub not in seen:
                    seen.add(sub)
                    queue.append(sub)
        return seen

    def related(self, member: str) -> list[tuple[Tier, str]]:
        """Members related to ``member`` by structure, nearest kind first: the same member
        overridden up or down the class tree; the same member on sibling classes (a common
        direct base); members writing the same field (a method and the field it sets, or
        two methods setting one field)."""
        owner, _, name = member.rpartition(".")
        found: dict[str, Tier] = {}
        tree = [*self.graph.lineage(owner)[1:], *sorted(self._descendants(owner))]
        for cls in tree:
            if self._defines(cls, name):
                found.setdefault(f"{cls}.{name}", "override")
        for base in self.direct_bases.get(owner, []):
            for sibling in sorted(self.subclasses.get(base, set()) - {owner}):
                if self._defines(sibling, name):
                    found.setdefault(f"{sibling}.{name}", "sibling")
        fields = self.fields_of.get(member, set()) | (
            {member} if member in self.writers_of else set()
        )
        for f in sorted(fields):
            for other in sorted({f, *self.writers_of.get(f, set())} - {member}):
                found.setdefault(other, "shared_state")
        found.pop(member, None)
        return sorted(
            ((tier, m) for m, tier in found.items()), key=lambda tm: (TIERS.index(tm[0]), tm[1])
        )

    def examples(self, member: str, limit: int = 5, hide: set[str] | None = None) -> list[Example]:
        """Usage lines for ``member``: its own (tests in ``hide`` left out), else those of
        its related members, nearest kind first."""
        hidden = hide or set()
        out: list[Example] = []
        for tier, other in [("own", member), *self.related(member)]:
            for e in self.uses.get(other, []):
                if tier == "own" and e.source in hidden:
                    continue
                out.append(Example(other, tier, e.source, e.text, e.line))
                if len(out) >= limit:
                    return out
        return out


# --- what a member does, from its own code -------------------------------------------------

_KIND_TEXT = {
    "method": "method",
    "property": "read-only property",
    "settable": "settable field (assign to set, read to get)",
    "field": "field",
    "page": "leads to a page object",
}


def _short(qualname: str) -> str:
    """``pkg.mod.Class.member`` -> ``Class.member``; a function -> its own name."""
    parts = qualname.split(".")
    return ".".join(parts[-2:]) if len(parts) > 1 else qualname


@dataclass
class Facts:
    """What each member is and does: its node, the members its own body calls and the fields
    it sets (resolved edges only), and the class it leads to."""

    graph: Graph
    members: dict[str, MemberNode]  # member qualname -> node
    calls_from: dict[str, list[str]]  # member qualname -> what its body calls, first use order
    writes_from: dict[str, list[str]]

    @classmethod
    def of(cls, model: SuiteModel, graph: Graph | None = None) -> Facts:
        calls: dict[str, list[str]] = defaultdict(list)
        writes: dict[str, list[str]] = defaultdict(list)
        for e in model.edges:
            if e.source_kind != "method" or not e.target or e.target == e.source:
                continue
            into = calls if e.kind == "calls" else writes if e.kind == "writes" else None
            if into is not None and e.target not in into[e.source]:
                into[e.source].append(e.target)
        return cls(
            graph or Graph.of(model),
            {f"{m.owner}.{m.name}": m for m in model.members},
            dict(calls),
            dict(writes),
        )

    def describe(self, member: str, limit: int = 4) -> str:
        """One line: signature, kind, the page it leads to, what its body calls and sets, and
        its docstring's first line. ``""`` for a member the model doesn't have."""
        m = self.members.get(member)
        if m is None:
            return ""
        signature = m.signature.replace("(self, ", "(").replace("(self)", "()")
        parts = [f"{m.name}{signature if m.kind == 'method' else ''}: {_KIND_TEXT[m.kind]}"]
        leads = sorted(self.graph.leads.get(member, set()))
        if leads:
            parts.append("leads to " + ", ".join(t.rpartition(".")[2] for t in leads[:2]))
        calls = self.calls_from.get(member, [])
        if calls:
            more = f" (+{len(calls) - limit})" if len(calls) > limit else ""
            parts.append("calls " + ", ".join(_short(c) for c in calls[:limit]) + more)
        writes = self.writes_from.get(member, [])
        if writes:
            parts.append("sets " + ", ".join(_short(w) for w in writes[:limit]))
        if m.doc:
            parts.append(f'"{m.doc[:160]}"')
        return "; ".join(parts)


# --- does a member like this exist -----------------------------------------------------------


def _words(text: str) -> set[str]:
    return set(tokenize(text))


def exists(
    model: SuiteModel,
    graph: Graph,
    query: str,
    scope: Iterable[str] | None = None,
    limit: int = 10,
) -> list[tuple[float, str]]:
    """Members (``pkg.mod.Class.member``) ranked by the query's words in their name (weight
    2), docstring (1) and class name (0.5); test classes left out. ``scope``: classes to
    start from; only members reachable from them count (their own and their bases', and
    those of the classes reached through member steps)."""
    words = _words(query)
    if not words:
        return []
    allowed: set[str] | None = None
    if scope is not None:
        allowed = {b for c in graph.reachable(scope) for b in graph.lineage(c)}
    scored: list[tuple[float, str]] = []
    for m in model.members:
        node = graph.classes.get(m.owner)
        if node is None or node.layer == "test" or (allowed is not None and m.owner not in allowed):
            continue
        score = (
            2 * len(words & _words(m.name))
            + len(words & _words(m.doc))
            + 0.5 * len(words & _words(node.name))
        )
        if score > 0:
            scored.append((score, f"{m.owner}.{m.name}"))
    scored.sort(key=lambda s: (-s[0], s[1]))
    return scored[:limit]


def example_measures(model: SuiteModel) -> dict[str, int]:
    """For each suite member tests use, with its own uses hidden: whether a related member
    gives an example, by the nearest tier; against a bare-name search (any other used member
    with the same name), and how many of those bare-name finds are on unrelated classes
    only. Also, for members no test uses on page classes: how many get an example."""
    rel = Related.of(model)
    counts: dict[str, int] = defaultdict(int)
    used_names: dict[str, set[str]] = defaultdict(set)
    for target in rel.uses:
        used_names[target.rpartition(".")[2]].add(target)
    members = {f"{m.owner}.{m.name}": m for m in model.members}
    for target in rel.uses:
        node = rel.graph.classes.get(target.rpartition(".")[0])
        if target not in members or node is None or node.layer == "test":
            continue
        counts["members tests use"] += 1
        related = rel.related(target)
        tier = next((t for t, other in related if rel.uses.get(other)), None)
        counts[f"example by structure: {tier or 'none'}"] += 1
        same_name = used_names[target.rpartition(".")[2]] - {target}
        if same_name:
            counts["example by bare name"] += 1
            if not same_name & {o for _, o in related}:
                counts["bare name: unrelated classes only"] += 1
    for key, m in members.items():
        node = rel.graph.classes.get(m.owner)
        if node is None or node.layer != "page" or key in rel.uses:
            continue
        counts["page members no test uses"] += 1
        if any(rel.uses.get(o) for _, o in rel.related(key)):
            counts["  of them, with an example by structure"] += 1
    return dict(sorted(counts.items()))
