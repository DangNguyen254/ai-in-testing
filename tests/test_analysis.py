"""The ticket analysis (draft.analysis, P19 step 1): the reply's clues, the quote check, the
codebase summary from the suite model, and the eval's cache key."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from tests.test_draft import _item, _reply, _ticket
from tests.test_suitemodel import FILES
from ticket2test.config import Settings
from ticket2test.draft import generate_drafts
from ticket2test.index.indexer import update_index
from ticket2test.llm import FakeLLMClient
from ticket2test.suitemodel.build import build_suite_model
from ticket2test.suitemodel.summary import codebase_summary

PROJECT = Path(__file__).resolve().parents[1]
ON = Settings.model_validate(
    {
        "draft": {"skeleton": "never", "analysis": True},
        "paths": {"prompts_dir": str(PROJECT / "prompts")},
    }
)


def _clue(text: str, source: str = "inferred", quote: str = "") -> dict[str, str]:
    return {"text": text, "source": source, "quote": quote}


def _analysis(quote: str) -> dict[str, Any]:
    return {
        "action": [_clue("post a file", "quoted", quote)],
        "expected": [_clue("no protocol error", "quoted", "words the ticket never says")],
        "preconditions": [],
        "literals": [],
        "feature_words": [],
        "mechanism": {
            "operation": _clue("upload"),
            "object_kind": _clue("a file"),
            "check_kind": _clue("the response status"),
            "outcome": "positive",
        },
        "area": _clue("uploads"),
        "where": [],
        "context": [_clue("which server", "missing")],
        "data": [],
        "links": [],
        "strength": [],
        "questions": ["Which server?"],
    }


def test_the_draft_returns_the_analysis_with_its_quotes_checked() -> None:
    ticket = _ticket()
    quote = ticket.title[:24]
    reply = json.loads(_reply(_item()))
    reply["analysis"] = _analysis(quote)
    fake = FakeLLMClient([json.dumps(reply)])
    result = generate_drafts(
        ticket, fake, ON, provider="fake", model="m", codebase="- tests/uploads (3 tests): ..."
    )
    assert result.prompt_version == "draft_v8"
    sent = fake.requests[0].messages[1].content
    assert "tests/uploads (3 tests)" in sent and "<codebase>" in sent
    found = result.analysis
    assert found is not None and result.drafts[0].analysis == found
    assert found.action[0].source == "quoted" and found.action[0].quote == quote
    # a "quote" the ticket doesn't have is kept as inferred, with no quote, and counted
    assert (found.expected[0].source, found.expected[0].quote) == ("inferred", "")
    assert result.quotes_unfound == 1
    assert found.context[0].source == "missing"


def test_without_the_switch_the_draft_is_as_before() -> None:
    off = ON.model_copy(update={"draft": ON.draft.model_copy(update={"analysis": False})})
    result = generate_drafts(
        _ticket(), FakeLLMClient([_reply(_item())]), off, provider="fake", model="m"
    )
    assert result.analysis is None and result.prompt_version == "draft_v7"


def test_the_codebase_summary_comes_from_the_suite_model(
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    root = tmp_path_factory.mktemp("repo")
    for path, text in FILES.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text, encoding="utf-8")
    settings = Settings.model_validate({"paths": {"cache_dir": str(tmp_path_factory.mktemp("c"))}})
    index = update_index(root, settings)[0]
    assert index is not None
    model = build_suite_model(index, settings)
    text = codebase_summary(model, index, settings)
    line = next(ln for ln in text.splitlines() if ln.startswith("- tests "))
    assert "(3 tests)" in line and "base BaseTest" in line
    assert "RulesPage" in line and "EditorPage" in line  # pages its tests reach
    hidden = {t.id for t in model.tests}
    assert codebase_summary(model, index, settings, hidden=hidden) == "(no tests)"
    assert "smaller areas" in codebase_summary(model, index, settings, max_chars=10) or (
        codebase_summary(model, index, settings, max_chars=10) == ""
    )


_PROBE = """
import sys
from pathlib import Path
from tests.test_suitemodel import FILES
from ticket2test.config import Settings
from ticket2test.index.indexer import update_index
from ticket2test.suitemodel.build import build_suite_model
from ticket2test.suitemodel.summary import codebase_summary
root = Path(sys.argv[1])
for p, t in FILES.items():
    (root / p).parent.mkdir(parents=True, exist_ok=True)
    (root / p).write_text(t, encoding="utf-8")
s = Settings.model_validate({"paths": {"cache_dir": str(root / "c")}})
i = update_index(root, s)[0]
print(codebase_summary(build_suite_model(i, s), i, s))
"""


def test_the_codebase_summary_is_the_same_in_every_process(
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    """Set order changes with the hash seed; the summary keys the draft cache and must not."""
    outputs = set()
    for seed in ("1", "3", "5"):
        root = tmp_path_factory.mktemp(f"seed{seed}")
        done = subprocess.run(
            [sys.executable, "-c", _PROBE, str(root)],
            capture_output=True,
            text=True,
            cwd=PROJECT,
            env={**os.environ, "PYTHONHASHSEED": seed},
            check=True,
        )
        outputs.add(done.stdout)
    assert len(outputs) == 1
