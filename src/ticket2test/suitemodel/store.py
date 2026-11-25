"""The suite model in SQLite (Python's own ``sqlite3``): one table per node kind and one for the
edges, rebuilt whole each time. Questions about a suite become counts-only SQL."""

from __future__ import annotations

import sqlite3
from dataclasses import astuple, fields
from pathlib import Path
from typing import Any

from ticket2test.suitemodel.build import (
    ClassNode,
    Edge,
    FunctionNode,
    MemberNode,
    ModuleNode,
    SuiteModel,
    TestNode,
)

SCHEMA_VERSION = 2  # 2 (2026-11-25): calls inside test classes' helpers
_TABLES: dict[str, type] = {
    "modules": ModuleNode,
    "classes": ClassNode,
    "members": MemberNode,
    "functions": FunctionNode,
    "tests": TestNode,
    "edges": Edge,
}
_INDEXES = (
    "CREATE INDEX edges_source ON edges(source)",
    "CREATE INDEX edges_target ON edges(target)",
    "CREATE INDEX members_owner ON members(owner)",
)


def _value(v: Any) -> Any:
    return " ".join(v) if isinstance(v, tuple) else v


def save_model(model: SuiteModel, path: Path, source: str = "") -> Path:
    """Write the model to ``path`` (replaced whole). Tuples are stored space-separated.
    ``source``: what the model was built from (the index's fingerprint and build time), so a
    later ``load_model`` can tell whether it is still current."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    with sqlite3.connect(tmp) as db:
        db.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)")
        db.execute("INSERT INTO meta VALUES ('schema', ?)", (str(SCHEMA_VERSION),))
        db.execute("INSERT INTO meta VALUES ('source', ?)", (source,))
        for table, kind in _TABLES.items():
            columns = [f.name for f in fields(kind)]
            if kind is Edge:
                columns.append("resolved")
            db.execute(f"CREATE TABLE {table} ({', '.join(columns)})")
            rows = getattr(model, table)
            marks = ", ".join("?" * len(columns))
            db.executemany(
                f"INSERT INTO {table} VALUES ({marks})",
                [
                    (*map(_value, astuple(r)), *([int(r.resolved)] if kind is Edge else []))
                    for r in rows
                ],
            )
        for statement in _INDEXES:
            db.execute(statement)
    db.close()
    tmp.replace(path)
    return path


_TUPLES = {"bases", "external_bases"}


def load_model(path: Path, source: str = "") -> SuiteModel | None:
    """The model saved at ``path``, or None when there is none, its schema is older, or it was
    built from another ``source`` (when one is given)."""
    if not path.is_file():
        return None
    try:
        with sqlite3.connect(path) as db:
            meta = dict(db.execute("SELECT key, value FROM meta"))
            if meta.get("schema") != str(SCHEMA_VERSION) or (
                source and meta.get("source") != source
            ):
                return None
            model = SuiteModel()
            for table, kind in _TABLES.items():
                names = [f.name for f in fields(kind)]
                rows = db.execute(f"SELECT {', '.join(names)} FROM {table}").fetchall()
                getattr(model, table).extend(
                    kind(
                        **{
                            n: (tuple(v.split()) if n in _TUPLES else v)
                            for n, v in zip(names, row, strict=True)
                        }
                    )
                    for row in rows
                )
        db.close()
    except sqlite3.Error:
        return None
    return model
