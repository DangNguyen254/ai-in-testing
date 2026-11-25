"""Framework code near the area's base, for the helper writer (2026-11-25).

A real helper in a new area is made mostly of framework code: on the cold training set, 72% of
the calls inside the reference tests' own helpers that resolve go to framework code, half of it
outside the base classes (managers, module functions). No usage list predicts which (the
family's helpers' most-called members held 0 of 18), and words over all framework code held
none in a top 30. What the area's base classes' own methods already reach held 10 of 13, and
ordered by how much the base relies on each piece and by the gap's words, 8 of 13 sat in a
top 20 in the first measure; this function, measured the same way, holds 5 of 13
(``docs/MEASUREMENTS.md`` 3.13).

So the candidates are: every member and module function of the classes and modules the base
lineage's methods call (a class the base builds, ``Manager().reset()``, counts as called),
ranked by the two orders fused (reciprocal ranks): reliance (how many of the base's methods
call the member itself, then anything of its class or module) and the gap's words against the
candidate's name, class name and docstring (weighted by rarity over all non-test code). Read
from the suite model; nothing is called.
"""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, replace

from ticket2test.suitemodel.build import SuiteModel

_STOP = frozenset(
    {
        "self", "the", "a", "an", "to", "of", "and", "or", "in", "on", "for", "with", "is",
        "it", "get", "set", "by", "as", "at", "be", "from", "this", "that", "if", "none",
        "true", "false",
    }
)  # fmt: skip


def words(text: str) -> list[str]:
    """Lowercase words of a name or text, ``snake_case`` and ``CamelCase`` split."""
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text or "")
    return [w for w in re.split(r"[^a-z0-9]+", text.lower()) if len(w) > 1 and w not in _STOP]


@dataclass(frozen=True)
class Candidate:
    qualname: str  # ``pkg.mod.Class.member`` or ``pkg.mod.function``
    owner: str  # the class qualname, or the module for a function
    module: str  # where to import the class or function from
    name: str  # the class's or function's name to import
    member: str  # the member's name ("" for a function)
    signature: str
    doc: str
    inherited: bool  # a member of the base lineage itself (reached through ``self.``)

    def line(self) -> str:
        doc = f": {self.doc}" if self.doc else ""
        if self.inherited:
            return f"- `self.{self.member}{self.signature}` (inherited){doc}"
        if self.member:
            return (
                f"- `{self.name}.{self.member}{self.signature}` "
                f"(`from {self.module} import {self.name}`){doc}"
            )
        return f"- `{self.name}{self.signature}` (`from {self.module} import {self.name}`){doc}"


class _Pool:
    """The non-test candidates of one model, with their words and rarity (built once)."""

    def __init__(self, model: SuiteModel) -> None:
        self.model = model
        modules = {m.module: m.layer for m in model.modules}
        self.classes = {c.qualname: c for c in model.classes}
        self.layer = {**modules, **{q: c.layer for q, c in self.classes.items()}}
        self.cand: dict[str, Candidate] = {}
        self.text: dict[str, set[str]] = {}
        self.members_of: dict[str, list[str]] = defaultdict(list)
        for m in model.members:
            self.members_of[m.owner].append(m.name)
            cls = self.classes.get(m.owner)
            if cls is None or cls.layer == "test" or m.name.startswith("__"):
                continue
            q = f"{m.owner}.{m.name}"
            self.cand[q] = Candidate(
                q, m.owner, cls.module, cls.name, m.name, m.signature.replace("(self, ", "(")
                .replace("(self)", "()"), m.doc, False,
            )  # fmt: skip
            self.text[q] = set(words(m.name) + words(cls.name) + words(m.doc))
        for f in model.functions:
            name = f.qualname.rsplit(".", 1)[-1]
            if modules.get(f.module) == "test" or name.startswith("__") or f.fixture:
                continue
            self.cand[f.qualname] = Candidate(
                f.qualname, f.module, f.module, name, "", f.signature, f.doc, False
            )
            self.text[f.qualname] = set(words(name) + words(f.doc))
        self.owned: dict[str, set[str]] = defaultdict(set)
        for q, c in self.cand.items():
            self.owned[c.owner].add(q)
        df = Counter(w for ws in self.text.values() for w in ws)
        n = len(self.text) or 1
        self.idf = {w: math.log(n / (1 + k)) for w, k in df.items()}
        self.calls_from: dict[str, set[str]] = defaultdict(set)
        for e in model.edges:
            if e.kind == "calls" and e.target:
                self.calls_from[e.source].add(e.target)

    def lineage(self, qualname: str) -> list[str]:
        seen: list[str] = []
        todo = [qualname]
        while todo:
            q = todo.pop(0)
            if q in seen or q not in self.classes:
                continue
            seen.append(q)
            todo += list(self.classes[q].bases)
        return seen


_LAST: list[_Pool] = []  # the last model's pool only: an eval goes through many copies' models,
# and keeping every one (each holds its model) ran the container out of memory (2026-11-25)


def _pool(model: SuiteModel) -> _Pool:
    if _LAST and _LAST[0].model is model:
        return _LAST[0]
    _LAST[:] = [_Pool(model)]
    return _LAST[0]


def near_base(
    model: SuiteModel,
    base: str,
    gap_text: str,
    count: int,
    *,
    built_classes: bool = True,
    private: bool = True,
) -> list[Candidate]:
    """The ``count`` best candidates near the base class ``base`` (a qualname) for a gap.
    ``built_classes``: a class the base builds (``Manager().x()``) counts as called;
    ``private``: names starting with ``_`` are offered too (the default: real helpers call the
    base's own ``_`` members; without them the list held 1 of 13 real helper calls, with them
    5 of 13, in a top 20)."""
    pool = _pool(model)
    lineage = [q for q in pool.lineage(base) if pool.layer.get(q) != "test"]
    if not lineage:
        return []
    direct: Counter[str] = Counter()
    by_owner: Counter[str] = Counter()
    near: set[str] = set()
    for b in lineage:
        for name in pool.members_of.get(b, []):
            reached = pool.calls_from.get(f"{b}.{name}", set())
            owners: set[str] = set()
            for target in reached:
                c = pool.cand.get(target)
                if c is not None:
                    owners.add(c.owner)
                    direct[target] += 1
                elif built_classes and target in pool.owned:  # ``Manager().x()``
                    owners.add(target)
            for o in owners:
                near |= pool.owned[o]
            by_owner.update(owners)
    if not private:
        near = {q for q in near if not q.rsplit(".", 1)[-1].startswith("_")}
    gap = set(words(gap_text))
    score = {q: sum(pool.idf.get(w, 0.0) for w in gap & pool.text[q]) for q in near}

    def reliance(q: str) -> tuple[int, int]:
        return (-direct[q], -by_owner[pool.cand[q].owner])

    by_reliance = sorted(near, key=lambda q: (*reliance(q), q))
    by_words = sorted(near, key=lambda q: (-score[q], *reliance(q), q))
    r1 = {q: i for i, q in enumerate(by_reliance, 1)}
    r2 = {q: i for i, q in enumerate(by_words, 1)}
    fused = sorted(near, key=lambda q: (-(1 / (10 + r1[q]) + 1 / (10 + r2[q])), q))
    out = []
    for q in fused[:count]:
        c = pool.cand[q]
        out.append(replace(c, inherited=c.owner in lineage))
    return out
