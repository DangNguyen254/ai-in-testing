"""The suite model of an index, built once and kept next to the index (``suite.sqlite``)."""

from __future__ import annotations

import hashlib
import threading
from pathlib import Path

from ticket2test.config import Settings
from ticket2test.index.indexer import IndexData, index_dir
from ticket2test.suitemodel.build import SuiteModel, build_suite_model
from ticket2test.suitemodel.store import load_model, save_model

_LOCK = threading.Lock()  # runs made together build a copy's model once


def model_path(index: IndexData, settings: Settings) -> Path:
    return index_dir(Path(index.repo_root), settings) / "suite.sqlite"


def model_source(index: IndexData) -> str:
    """What the model is built from: the index settings and every file's content hash. Not
    the index's ``built_at``, which changes each time the index is updated (2026-11-23: the
    eval re-indexed each copy per run, so the model was rebuilt every run, about 12 minutes)."""
    files = hashlib.sha256()
    for path, record in sorted(index.files.items()):
        files.update(f"{path}\0{record.sha256}\n".encode())
    return f"{index.settings_fingerprint}:{files.hexdigest()}"


def model_for(index: IndexData, settings: Settings) -> SuiteModel:
    """The saved model when it was built from this index's files, else built now and saved."""
    source = model_source(index)
    path = model_path(index, settings)
    with _LOCK:
        model = load_model(path, source)
        if model is None:
            model = build_suite_model(index, settings)
            save_model(model, path, source)
    return model
