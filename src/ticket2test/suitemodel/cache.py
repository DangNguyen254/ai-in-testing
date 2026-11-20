"""The suite model of an index, built once and kept next to the index (``suite.sqlite``)."""

from __future__ import annotations

import threading
from pathlib import Path

from ticket2test.config import Settings
from ticket2test.index.indexer import IndexData, index_dir
from ticket2test.suitemodel.build import SuiteModel, build_suite_model
from ticket2test.suitemodel.store import load_model, save_model

_LOCK = threading.Lock()  # runs made together build a copy's model once


def model_path(index: IndexData, settings: Settings) -> Path:
    return index_dir(Path(index.repo_root), settings) / "suite.sqlite"


def model_for(index: IndexData, settings: Settings) -> SuiteModel:
    """The saved model when it was built from this index, else built now and saved."""
    source = f"{index.settings_fingerprint}:{index.built_at.isoformat()}"
    path = model_path(index, settings)
    with _LOCK:
        model = load_model(path, source)
        if model is None:
            model = build_suite_model(index, settings)
            save_model(model, path, source)
    return model
