"""A summary of the codebase for the ticket analysis (P19 step 1, 2026-11-27), built from the
suite model by code: one line per area (a folder of test files) with how many tests it holds,
the framework base classes its test classes inherit, the page classes its tests reach, the data
sections its entries use, and how its tests check (backend expectations or in-test checks).

It lets the model relate a ticket to the codebase (which area, which pages, which kinds of data
and checks) before anything is searched; it says nothing about the ticket itself. Tests in
``hidden`` are left out, so a cold eval doesn't show the hidden area.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import PurePosixPath

from ticket2test.config import Settings
from ticket2test.index.indexer import IndexData
from ticket2test.suitemodel.build import SuiteModel

_EXPECTATIONS = ("targets", "interactions")


def codebase_summary(
    model: SuiteModel,
    index: IndexData,
    settings: Settings,
    hidden: frozenset[str] | set[str] = frozenset(),
    max_chars: int = 12000,
) -> str:
    """One line per area, the largest areas first, within ``max_chars``."""
    classes = {c.qualname: c for c in model.classes}
    id_field = settings.data.id_field
    entries = {
        c.id: [e for e in c.data_entries.values() if isinstance(e, dict)]
        for c in index.chunks
        if c.kind == "test"
    }
    reached: dict[str, set[str]] = defaultdict(set)
    for e in model.edges:
        if e.kind in ("calls", "writes") and e.source_kind == "test" and e.target:
            reached[e.source].add(e.target.rsplit(".", 1)[0])

    def framework_base(cls: str) -> str:
        todo, seen = [cls], set()
        while todo:
            c = todo.pop(0)
            if c in seen or c not in classes:
                continue
            seen.add(c)
            if c != cls and classes[c].layer != "test":
                return classes[c].name
            todo += list(classes[c].bases)
        return ""

    tests: Counter[str] = Counter()
    bases: dict[str, Counter[str]] = defaultdict(Counter)
    pages: dict[str, Counter[str]] = defaultdict(Counter)
    sections: dict[str, Counter[str]] = defaultdict(Counter)
    checks: dict[str, Counter[str]] = defaultdict(Counter)
    for t in model.tests:
        if t.id in hidden:
            continue
        area = str(PurePosixPath(t.file_path).parent)
        tests[area] += 1
        base = framework_base(t.class_qualname) if t.class_qualname else ""
        if base:
            bases[area][base] += 1
        for owner in reached.get(t.id, set()):
            c = classes.get(owner)
            if c is not None and c.layer == "page":
                pages[area][c.name] += 1
        found = entries.get(t.id, [])
        keys = {k for e in found for k in e if k != id_field}
        sections[area].update(keys)
        kind = next((k for k in _EXPECTATIONS if k in keys), "in-test checks")
        checks[area][kind] += 1

    def top(counter: Counter[str], n: int) -> str:
        # ties by name: most_common keeps insertion order, which comes from set order and so
        # changes between processes (hash seeds); the summary must be the same every run, as
        # it is part of the draft cache key and of what the model reads
        ranked = sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))[:n]
        return ", ".join(name for name, _ in ranked) or "-"

    lines: list[str] = []
    used = 0
    areas = sorted(tests, key=lambda a: (-tests[a], a))
    for number, area in enumerate(areas):
        line = (
            f"- {area} ({tests[area]} tests): base {top(bases[area], 2)}; "
            f"pages {top(pages[area], 5)}; data {top(sections[area], 6)}; "
            f"checks {top(checks[area], 2)}"
        )
        if used + len(line) + 1 > max_chars:
            lines.append(f"- ... and {len(areas) - number} smaller areas")
            break
        lines.append(line)
        used += len(line) + 1
    return "\n".join(lines) or "(no tests)"
