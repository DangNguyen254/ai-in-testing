"""Queries over the suite model (plan 9.3, layer 3). In memory over a built ``SuiteModel``."""

from __future__ import annotations

from collections import defaultdict, deque
from collections.abc import Iterable
from dataclasses import dataclass

from ticket2test.suitemodel.build import ClassNode, SuiteModel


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
