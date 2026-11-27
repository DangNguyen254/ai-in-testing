"""The scout's read-only tools over the suite model (P20 Track A).

Code answers lookups; it ranks nothing by words. ``find`` returns the names that contain the
text the model chose, in name order. Tests in ``hidden`` (an eval's hidden tests) are left out
everywhere, and so are the classes of files that hold only hidden tests (a cold eval's area).
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import PurePosixPath

from ticket2test.config import Settings
from ticket2test.guides.check import _Known
from ticket2test.index.indexer import IndexData
from ticket2test.models.chunk import Chunk
from ticket2test.models.scout import FindKind, TargetKind
from ticket2test.security import scrub
from ticket2test.suitemodel.build import ClassNode, MemberNode, SuiteModel
from ticket2test.suitemodel.summary import codebase_summary


def _folder(path: str) -> str:
    return str(PurePosixPath(path).parent)


def _short(qualname: str) -> str:
    return qualname.rsplit(".", 1)[-1]


class GraphTools:
    def __init__(
        self,
        model: SuiteModel,
        index: IndexData,
        settings: Settings,
        hidden: frozenset[str] | set[str] = frozenset(),
    ) -> None:
        self.model, self.index, self.settings = model, index, settings
        self.cfg = settings.scout
        self.hidden = frozenset(hidden)
        self.chunks: dict[str, Chunk] = {c.id: c for c in index.chunks}
        shown_tests = [t for t in model.tests if t.id not in self.hidden]
        self.tests = {t.id: t for t in shown_tests}
        kept_files = {t.file_path for t in shown_tests}
        gone_files = {t.file_path for t in model.tests if t.id in self.hidden} - kept_files
        self.classes: dict[str, ClassNode] = {
            c.qualname: c for c in model.classes if c.file_path not in gone_files
        }
        self.by_short: dict[str, list[str]] = defaultdict(list)
        for q in sorted(self.classes):
            self.by_short[self.classes[q].name].append(q)
        self.members: dict[str, list[MemberNode]] = defaultdict(list)
        for m in model.members:
            if m.owner in self.classes:
                self.members[m.owner].append(m)
        self.functions = {f.qualname: f for f in model.functions if f.file_path not in gone_files}
        self.reach: dict[str, list[str]] = defaultdict(list)
        self.callers: dict[str, set[str]] = defaultdict(set)
        for e in model.edges:
            if e.kind not in ("calls", "writes") or not e.target or e.source in self.hidden:
                continue
            if e.target not in self.reach[e.source]:
                self.reach[e.source].append(e.target)
            if e.source_kind == "test":
                self.callers[e.target].add(e.source)
        self._known: _Known | None = None

    # ---- the tools -----------------------------------------------------------------------

    def run(self, tool: str, kind: FindKind, arg: str) -> str:
        if tool == "areas":
            text = codebase_summary(
                self.model, self.index, self.settings, self.hidden, self.cfg.max_tool_chars
            )
        elif tool == "find":
            text = self.find(kind, arg)
        elif tool == "outline":
            text = self.outline(arg)
        elif tool == "callers":
            text = self.callers_of(arg)
        else:
            text = f"unknown tool {tool!r}"
        return _cut(scrub(text).text, self.cfg.max_tool_chars)

    def find(self, kind: FindKind, text: str) -> str:
        needle = text.strip().lower()
        if not needle:
            return "find needs a part of a name"
        rows: list[str] = []
        if kind in ("test", "any"):
            for t in sorted(self.tests.values(), key=lambda t: t.id):
                if needle in t.name.lower():
                    rows.append(f"test {t.id}  (area {_folder(t.file_path)})")
        if kind in ("class", "page", "any"):
            for q, c in sorted(self.classes.items()):
                if needle in c.name.lower() and (kind != "page" or c.layer == "page"):
                    rows.append(f"{'page' if c.layer == 'page' else 'class'} {q}  ({c.layer})")
        if kind in ("member", "any"):
            for owner in sorted(self.members):
                for m in self.members[owner]:
                    if needle in m.name.lower():
                        rows.append(f"member {owner}.{m.name}  ({m.kind})")
            for q in sorted(self.functions):
                if needle in _short(q).lower():
                    rows.append(f"function {q}")
        n = self.cfg.max_found
        more = f"\n... and {len(rows) - n} more; narrow the text" if len(rows) > n else ""
        return "\n".join(rows[:n]) + more if rows else f"nothing named like {text!r}"

    def outline(self, name: str) -> str:
        found = self.resolve(name)
        if found is None:
            return f"{name!r} is not in the graph; use find"
        canonical, kind, _ = found
        if kind == "test":
            return self._test_outline(canonical)
        if kind in ("class", "page"):
            return self._class_outline(canonical)
        if kind == "member":
            owner, member = canonical.rsplit(".", 1)
            m = next(x for x in self.members[owner] if x.name == member)
            used = len(self.callers.get(canonical, set()))
            return (
                f"member {canonical} ({m.kind}{', leads to ' + m.type if m.type else ''})\n"
                f"signature {m.signature or '-'}; returns {m.returns or '-'}\n"
                f"doc: {m.doc or '-'}\ncalled by {used} test(s)"
            )
        f = self.functions[canonical]
        used = len(self.callers.get(canonical, set()))
        return f"function {canonical}{f.signature}\ndoc: {f.doc or '-'}\ncalled by {used} test(s)"

    def callers_of(self, name: str) -> str:
        found = self.resolve(name)
        if found is None:
            return f"{name!r} is not in the graph; use find"
        canonical, kind, _ = found
        targets = (
            {f"{canonical}.{m.name}" for m in self.members[canonical]}
            if kind in ("class", "page")
            else {canonical}
        )
        tests = sorted({t for x in targets for t in self.callers.get(x, set())})
        n = self.cfg.max_found
        rows = [f"test {t}" for t in tests[:n]]
        more = f"\n... and {len(tests) - n} more" if len(tests) > n else ""
        return "\n".join(rows) + more if rows else f"no test calls {canonical}"

    # ---- names -----------------------------------------------------------------------------

    def resolve(self, name: str) -> tuple[str, TargetKind, str] | None:
        """(the graph's name, kind, area) for a name as the model wrote it, else None.

        Accepted: a name as the tools print it (a leading kind word and a trailing "(...)"
        dropped); a test id, also written the pytest way (``file::Class::test``) or without its
        file (``Class.test``, ``test``) when that names one test; ``Class`` or a qualname;
        ``Class.member``; a function; a bare member name that names one member in the suite.
        """
        n = re.sub(r"\s*\([^()]*\)\s*$", "", name.strip()).strip().strip("`").removesuffix("()")
        first = n.split(" ", 1)
        if len(first) == 2 and first[0] in ("test", "class", "page", "member", "function"):
            n = first[1].strip()
        if n in self.tests:
            return n, "test", _folder(self.tests[n].file_path)
        test = self._one_test(n)
        if test is not None:
            return test, "test", _folder(self.tests[test].file_path)
        for q in self._class_names(n):
            c = self.classes[q]
            return q, ("page" if c.layer == "page" else "class"), _folder(c.file_path)
        if "." in n:
            owner, member = n.rsplit(".", 1)
            for q in self._class_names(owner):
                if any(m.name == member for m in self.members[q]):
                    return f"{q}.{member}", "member", _folder(self.classes[q].file_path)
        fn = [q for q in self.functions if q == n or _short(q) == n]
        if len(fn) == 1:
            return fn[0], "function", _folder(self.functions[fn[0]].file_path)
        if n and not re.search(r"[.:/\s]", n):  # a bare member name, when it names one member
            owners = [o for o, ms in self.members.items() if any(m.name == n for m in ms)]
            if len(owners) == 1:
                return f"{owners[0]}.{n}", "member", _folder(self.classes[owners[0]].file_path)
        return None

    def _one_test(self, n: str) -> str | None:
        """The one test a pytest-style id or a file-less ``Class.test`` / ``test`` names."""
        if "::" in n:
            head, *rest = n.split("::")
            dotted = f"{head}::{'.'.join(rest)}"
            if dotted in self.tests:
                return dotted
            tail = ".".join(rest)
        else:
            tail = n
        if not tail or "/" in tail:
            return None
        hits = [t for t in self.tests if t.endswith("::" + tail) or t.endswith("." + tail)]
        return hits[0] if len(hits) == 1 else None

    def file_of(self, canonical: str, kind: TargetKind) -> str:
        if kind == "test":
            return self.tests[canonical].file_path
        if kind in ("class", "page"):
            return self.classes[canonical].file_path
        if kind == "member":
            return self.classes[canonical.rsplit(".", 1)[0]].file_path
        return self.functions[canonical].file_path

    def exists(self, name: str) -> bool:
        """A member, chain, class, test or function as a test would write it."""
        if self.resolve(name) is not None:
            return True
        if self._known is None:
            self._known = _Known(self.index)
        return self._known.code_name(name)

    def _class_names(self, name: str) -> list[str]:
        if name in self.classes:
            return [name]
        return self.by_short.get(name, [])[:1]

    # ---- what a read is shown ---------------------------------------------------------------

    def snippet(self, canonical: str, kind: TargetKind) -> str:
        """The target's code for its read: a test with one data entry, a class's member list,
        a member's or function's own code."""
        limit = self.cfg.max_snippet_chars
        if kind == "test":
            chunk = self.chunks.get(canonical)
            if chunk is None:
                return self._test_outline(canonical)
            text = chunk.code
            entry = next(iter(chunk.data_entries.values()), None)
            if entry is not None:
                text += "\n\n# one of its data entries\n" + json.dumps(entry, indent=1)
            return _cut(scrub(text).text, limit)
        if kind in ("class", "page"):
            return _cut(scrub(self._class_outline(canonical, every=True)).text, limit)
        chunk = next(
            (
                c
                for c in self.index.chunks
                if c.kind != "test" and _qual(c, self.index) == canonical
            ),
            None,
        )
        head = self.outline(canonical)
        return _cut(scrub(head + ("\n\n" + chunk.code if chunk else "")).text, limit)

    def _test_outline(self, tid: str) -> str:
        t = self.tests[tid]
        cls = t.class_qualname
        steps: list[str] = []
        for target in self.reach.get(tid, []):
            if cls and target.rsplit(".", 1)[0] == cls:  # its own helper: what that reaches
                inner = self.reach.get(target, [])
                steps.append(
                    f"{_short(target)} -> " + (", ".join(inner[:8]) or "(nothing resolved)")
                )
            else:
                steps.append(target)
        chunk = self.chunks.get(tid)
        entries = [e for e in (chunk.data_entries.values() if chunk else []) if isinstance(e, dict)]
        keys = sorted({k for e in entries for k in e if k != self.settings.data.id_field})
        return (
            f"test {tid}\nclass {cls or '-'}; area {_folder(t.file_path)}\n"
            f"steps (what its calls and writes reach, in order):\n"
            + ("\n".join(f"- {s}" for s in steps) or "- (none resolved)")
            + f"\ndata: {len(entries)} entr(ies); sections {', '.join(keys) or '-'}"
        )

    def _class_outline(self, qualname: str, every: bool = False) -> str:
        c = self.classes[qualname]
        rows = []
        for m in sorted(self.members[qualname], key=lambda m: m.line):
            used = len(self.callers.get(f"{qualname}.{m.name}", set()))
            typ = f" -> {m.type}" if m.type else ""
            rows.append(f"- {m.name} ({m.kind}{typ}) {m.signature}  used by {used} test(s)")
        n = len(rows) if every else 60
        more = f"\n... and {len(rows) - n} more members" if len(rows) > n else ""
        tests = {
            t
            for m in self.members[qualname]
            for t in self.callers.get(f"{qualname}.{m.name}", set())
        }
        return (
            f"{'page' if c.layer == 'page' else 'class'} {qualname} ({c.layer}); bases "
            f"{', '.join(c.bases) or '-'}; area {_folder(c.file_path)}; "
            f"reached by {len(tests)} test(s)\n" + "\n".join(rows[:n]) + more
        )


def _qual(chunk: Chunk, index: IndexData) -> str:
    record = index.files.get(chunk.file_path)
    module = record.info.module if record is not None and record.info is not None else ""
    return f"{module}.{chunk.symbol_name}" if module and chunk.symbol_name else ""


def _cut(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 40].rstrip() + "\n... (cut to fit)"
