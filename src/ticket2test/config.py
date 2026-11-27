"""Configuration: defaults < config.yaml < environment variables.

Environment variables use the ``T2T_`` prefix and ``__`` as the nesting delimiter,
e.g. ``T2T_RETRIEVAL__TOP_K=5`` overrides ``retrieval.top_k``.

Secrets (API keys, tokens) are never part of this config. Adapters and LLM clients
read them directly from the environment.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    YamlConfigSettingsSource,
)

DEFAULT_CONFIG_PATH = Path("config.yaml")
CONFIG_PATH_ENV_VAR = "T2T_CONFIG"
_SECRET_NAME = re.compile(r"SECRET|TOKEN|PASSW|PWD|API_?KEY|PRIVATE_?KEY|CREDENTIAL|AUTH", re.I)


class _Section(BaseModel):
    model_config = ConfigDict(extra="forbid")


# The pipeline's LLM steps; each provider may map some of them to another model.
LLMStep = Literal[
    "draft",
    "query_rewrite",
    "retrieval_followup",
    "investigate",
    "generate",
    "variant_plan",
    "guide",
    "propose",
    "coverage",
    "plan",
    "pick",
    "picker",
    "rules",
]


class ClaudeCodeCLISettings(_Section):
    # "claude" on PATH, or a full path (set via env; never commit a machine-specific path).
    executable: str = "claude"
    model: str = "claude-sonnet-5-5"
    step_models: dict[LLMStep, str] = {}  # per-step override of `model`
    # Working directory for CLI calls (inside the repo, git-ignored).
    workdir: Path = Path(".scratch/claude-cli")


class ClaudeAPISettings(_Section):
    model: str = "claude-sonnet-5-5"
    step_models: dict[LLMStep, str] = {}  # per-step override of `model`
    # Server-side refusal fallback (`fallbacks: "default"`); Claude API only.
    fallbacks: bool = True
    effort: Literal["low", "medium", "high", "xhigh", "max"] | None = None


class GeminiSettings(_Section):
    model: str = ""  # required when provider is "gemini"; config-only
    step_models: dict[LLMStep, str] = {}  # per-step override of `model`


class LLMSettings(_Section):
    provider: Literal["claude_code_cli", "claude", "gemini"] = "claude_code_cli"
    # Applied where the provider supports it (Gemini). The Claude CLI exposes no temperature,
    # and current Claude models reject non-default values, so Claude runs are not fully
    # deterministic.
    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    seed: int | None = 0
    max_retries_on_bad_json: int = Field(default=2, ge=0)
    max_output_tokens: int = Field(default=16000, ge=1)
    timeout_seconds: float = Field(default=300.0, gt=0)
    claude_code_cli: ClaudeCodeCLISettings = ClaudeCodeCLISettings()
    claude: ClaudeAPISettings = ClaudeAPISettings()
    gemini: GeminiSettings = GeminiSettings()


class MarkerSettings(_Section):
    """Marker values of the target suite. Generic placeholders; set real ones per environment."""

    priorities: list[str] = Field(default_factory=lambda: ["p0", "p1", "p2", "p3"], min_length=1)
    suites: list[str] = Field(default_factory=lambda: ["smoke", "regression"], min_length=1)
    # The suite's real component values (e.g. the markers registered in pytest.ini). When set,
    # a draft's component must be one of them or "unknown", and generated markers may use them.
    components: list[str] = Field(default_factory=list)
    project: str = "example-project"
    required: list[str] = Field(
        default_factory=lambda: ["priority", "project", "component", "suite"]
    )
    # Some suites join several values in one marker argument ("rules,profiles"); each part is
    # checked on its own. Empty: values are taken whole.
    value_separator: str = ","
    # Where a generated test's priority comes from: the draft's (from the ticket), or the
    # priority most tests next to it use (its class, else its file, else its folder).
    priority_from: Literal["draft", "neighbours"] = "draft"


class EvalSettings(_Section):
    # Ticket ids in skip reasons (used to mine ticket <-> test pairs from git history).
    ticket_id_pattern: str = r"\b[A-Z][A-Z0-9]+-\d+\b"
    max_commits: int = Field(default=5000, ge=1)  # git history mining: newest commits read
    max_golden_repeat: int = Field(default=10, ge=1)  # `golden --repeat` is capped here
    # How many of one ticket's runs a golden run makes at the same time. They share the
    # ticket's index and mostly wait on the model, so 2 nearly halves the time; 1 = in turn.
    golden_parallel: int = Field(default=1, ge=1, le=4)
    # A diagnostic for golden runs, never for real use: the reference class's nearest remaining
    # test goes first among the templates (eval/generation.py ``pin_template``), to measure
    # what the right template alone gains.
    oracle_template: bool = False
    # Diagnostic: the reviewed draft confirms the reference's folder and base class, as the
    # person reviewing a draft would (generate.area_scaffold reads it). Never on by default.
    oracle_area: bool = False
    # A second diagnostic for golden runs, never for real use: the calls the reference test
    # makes are given to the generator as text (eval/generation.py ``steps_context``), to
    # measure what generation does when the choice of members is already right.
    oracle_steps: bool = False
    # A diagnostic for golden runs, never for real use (2026-11-26): the classes outside the
    # test files and the reference class's own lineage that hold most of the reference's calls
    # (its own helpers' calls included), up to this many, are given to the picker as the pages
    # the ticket is about, as a person's one pick would (eval/golden.py ``reference_pages``).
    # 0 = off.
    oracle_pages: int = Field(default=0, ge=0, le=5)


class DraftSettings(_Section):
    prompt_version: str = "draft_v7"
    # How the draft chooses a priority (draft_v5 on): the team's own convention, e.g. "p2 for
    # most tests; p1 only for release-blocking core flows or a vulnerability in the product".
    priority_guide: str = (
        "The first allowed priority is the highest. Use the highest only for a defect that "
        "breaks a core flow for most users, loses data, or is a vulnerability in the "
        "product under test itself (a bypass, exposed data, escalated privileges); a "
        "security feature working or failing like any other feature is not by itself a "
        "vulnerability. Use the middle values for incorrect behavior with a workaround, and"
        " the lowest for cosmetic or rare issues."
    )
    # Comments go into the prompt in order until this many characters; the rest are dropped.
    max_comment_chars: int = Field(default=20000, ge=0)
    # A partial draft with open questions (draft/skeleton.py), one extra LLM call: "auto" when
    # the ticket is judged insufficient or lacks an explicit steps or expected section (checked
    # in code), "always" (every ticket, to compare), or "never".
    skeleton: Literal["auto", "always", "never"] = "auto"
    skeleton_prompt: str = "skeleton_v2"
    # The ticket analysis (P19 step 1, 2026-11-27): in the same call, the draft also returns the
    # ticket sorted into sourced clues (quoted / inferred / missing): literals, feature words,
    # mechanism, where, context, data, links, strength, questions, read against a summary of
    # the codebase built from the suite model (``suitemodel/summary.py``). Off until measured.
    analysis: bool = False
    analysis_prompt: str = "draft_v8"
    codebase_max_chars: int = Field(default=12000, ge=500)  # the summary's budget in the prompt
    # P20: the draft written again with the tracks' findings (``scout/enrich.py``) as context,
    # when the scout is on and found something.
    enriched_prompt: str = "draft_v9"


class ClassVariantRule(_Section):
    """A class decorator that generates one test class per value (see index/inheritance.py)."""

    values_from: int = Field(default=0, ge=0)  # positional string arguments from here are values
    # Generated class name; placeholders: {cls}, {value}, {value_title} (title-cased, no "_").
    name: str = "{cls}{value_title}"


class IndexSettings(_Section):
    # fnmatch patterns matched against every path segment.
    ignore: list[str] = Field(
        default_factory=lambda: [
            ".git", ".hg", ".svn", ".venv", "venv", "env", "__pycache__", "node_modules",
            ".tox", ".nox", ".mypy_cache", ".ruff_cache", ".pytest_cache", ".scratch",
            "build", "dist", "site-packages", "*.egg-info", "vendor", "vendored",
            "third_party", "*_pb2.py", "*_pb2_grpc.py",
        ]
    )  # fmt: skip
    max_file_bytes: int = Field(default=1_000_000, ge=1)
    test_file_globs: list[str] = Field(default_factory=lambda: ["test_*.py", "*_test.py"])
    # Repo-relative folders the suite puts on Python's import path (by its pytest config or a
    # conftest), e.g. the folder holding its framework package. A file's module name is its
    # path from the deepest such folder, the way tests import it. The repo root always counts.
    import_roots: list[str] = Field(default_factory=list)
    # Repo-relative folders where tests live. Empty: tests anywhere. Files outside them are
    # still indexed (framework code, page objects, helpers) but never count as tests.
    test_paths: list[str] = Field(default_factory=list)
    test_function_prefix: str = "test"
    test_class_prefix: str = "Test"
    data_file_suffix: str = ".json"  # test_x.py -> test_x.json
    # Also look for a data file per test function, named after it, next to the module
    # (test_x.py::test_y -> test_y.json); it wins over the module's file for that test.
    function_data_files: bool = True
    # A function's own data file holds its cases: the framework runs the test once per entry,
    # with the pytest id ``<function>[<entry id>]`` (entries name only the case).
    function_file_cases: bool = False
    # The suite's loader finds a function's data files by name prefix (``<function>*.json`` next
    # to the module) and runs every entry of all of them; the module's file is used only when
    # none matches.
    function_data_prefix: bool = False
    chain_roots: list[str] = Field(default_factory=lambda: ["nav"])
    max_chain_depth: int = Field(default=4, ge=1)
    # The chain list (for search, guides and context); page objects and validation don't
    # depend on it being complete. A truncated list is reported by `index`.
    max_chain_entries: int = Field(default=50000, ge=1)
    name_boost: int = Field(default=3, ge=1)  # symbol name repeats in the search text
    save_attempts: int = Field(default=5, ge=1)  # index file rename retries (Windows locks)
    # Class decorators that generate test-class variants (stand-in: ``variants(attr, *values)``).
    class_variant_decorators: dict[str, ClassVariantRule] = Field(
        default_factory=lambda: {"variants": ClassVariantRule(values_from=1)}
    )


def _default_sections() -> dict[str, str | list[str]]:
    return {"targets": "self.verify_targets", "interactions": "self.verify_interactions"}


class DataSettings(_Section):
    """Shape of the target suite's per-test JSON data files.

    ``array``: a top-level list of entries, each naming its pytest id in ``id_field``.
    ``object``: a top-level object keyed by pytest id. Reading accepts both; ``format`` is how
    new data is written when no template data file says otherwise.
    """

    format: Literal["array", "object"] = "array"
    id_field: str = "test_id"
    # How a test reads its entry: these expressions are indexed (``self.params["key"]``).
    access: list[str] = Field(default_factory=lambda: ["self.params", "params"])
    # Sections the framework applies before the test (always consumed).
    seed_sections: list[str] = Field(
        default_factory=lambda: ["settings", "policy", "tenants", "site"]
    )
    # Expectation section -> the validation helper that reads it. An entry has at most one,
    # and only when the test calls its helper.
    # A section may name several helpers, and names may be patterns (``*``): a suite where each
    # class has its own validation method (``self.*validate_result``), a module function
    # (``*.validate_api_response``), or a seeding call that checks its responses.
    expectation_sections: dict[str, str | list[str]] = Field(default_factory=_default_sections)
    # Per-entry overrides that a new entry never inherits from its base entry.
    # Sections (nearly) every entry of a file has: copied into a new entry by code, and counted
    # as consumed (generate/conventions.py). The scope widens from the file to its folder to the
    # suite until it has convention_min_entries entries.
    convention_share: float = Field(default=0.9, gt=0.0, le=1.0)
    convention_min_entries: int = Field(default=3, ge=1)
    required_sections: list[str] = Field(default_factory=list)  # always copied, if found
    per_entry_keys: list[str] = Field(default_factory=lambda: ["priority", "skip"])

    def section_helpers(self) -> dict[str, list[str]]:
        """Expectation section -> the helper names or patterns that read it."""
        return {
            section: [helpers] if isinstance(helpers, str) else list(helpers)
            for section, helpers in self.expectation_sections.items()
        }

    def helper_patterns(self) -> list[str]:
        """Every expectation helper name or pattern."""
        return [h for helpers in self.section_helpers().values() for h in helpers]

    # A first entry without the id field holds defaults for every entry in the file (array
    # layout); how the suite's loader combines them: top-level keys, or nested objects too.
    defaults_row: bool = True
    # shallow: an entry's top-level key replaces the default; shallow_if_set: only when the
    # entry's value is set (an empty or false value keeps the default); deep: nested objects too.
    defaults_merge: Literal["shallow", "shallow_if_set", "deep"] = "shallow"
    # Expectation sections an entry may carry together (each read by its own helper), e.g.
    # [[targets, interactions]]. Empty: at most one per entry.
    allowed_expectation_sets: list[list[str]] = Field(default_factory=list)


class PythonStyle(_Section):
    indent_width: int = Field(default=3, ge=1, le=8)
    line_length: int = Field(default=100, ge=40)
    line_ending: Literal["lf", "cr-lf"] = "lf"
    quote_style: Literal["double", "single"] = "double"
    strip_annotations: bool = True
    final_newline: bool = True
    # First-party import roots for import sorting; empty: the target repo's top-level packages.
    first_party: list[str] = Field(default_factory=list)
    # The suite's Python version ("3.8"): generated code is formatted for it and must parse
    # with that version's grammar (syntax only; newer library calls are not detected).
    # None: whatever this tool's Python accepts.
    target_version: str | None = Field(default=None, pattern=r"^3\.\d{1,2}$")


class JsonStyle(_Section):
    indent: int = Field(default=3, ge=0, le=8)
    key_separator: str = ":"
    item_separator: str = ","
    ensure_ascii: bool = False
    final_newline: bool = True


class StyleSettings(_Section):
    """The target suite's style rules, applied to generated code and data by a formatter."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    python: PythonStyle = PythonStyle()
    json_files: JsonStyle = Field(default_factory=JsonStyle, alias="json")
    # Cosmetic rules follow the local style: code added to an existing file takes that file's
    # indent and quotes (existing lines are never reformatted), and the suite's own files are
    # not judged against the settings above (check-suite lists them as deviations).
    follow_local: bool = True
    # A new file in an existing area takes the area's majority indent and quotes, guarded (a
    # value rare in the suite, or an area split among itself, gives the suite's majority), not
    # its one template's (2026-11-26, MEASUREMENTS 3.19; a free code-only change).
    area_majority: bool = True


class RerankSettings(_Section):
    """Deterministic, feature-based reranking of the fused candidates (no LLM)."""

    enabled: bool = True
    max_chunks_per_file: int = Field(default=3, ge=1)  # diversity in the final top_k
    min_tests: int = Field(default=2, ge=0)  # tests kept in top_k when any were found
    identifier_weight: float = Field(default=0.3, ge=0.0)  # references verified identifiers
    definition_weight: float = Field(default=0.2, ge=0.0)  # defines a verified identifier
    test_link_weight: float = Field(default=0.15, ge=0.0)  # a test of a top source chunk
    path_weight: float = Field(default=0.15, ge=0.0)  # ticket words in the file path
    # In a folder the glossary maps the ticket's words to (knowledge.glossary; a mapped class
    # stands for its folder): an entry a person confirmed, and one only proposed (unchecked).
    glossary_weight: float = Field(default=0.25, ge=0.0)
    glossary_proposed_weight: float = Field(default=0.1, ge=0.0)


class InvestigatorSettings(_Section):
    """The retrieval investigator (retrieve/investigator.py): a bounded agent that explores the
    indexed suite with read-only tools. Replaces the follow-up rounds when enabled."""

    enabled: bool = False
    prompt: str = "investigator_v3"
    max_steps: int = Field(default=6, ge=1, le=20)  # LLM turns
    max_actions_per_step: int = Field(default=4, ge=1, le=6)
    max_tool_output_chars: int = Field(default=3000, ge=200)  # per tool call
    max_transcript_chars: int = Field(default=24000, ge=1000)  # older tool output is cut
    max_kept: int = Field(default=12, ge=1)
    results_per_search: int = Field(default=8, ge=1)


class RetrievalSettings(_Section):
    top_k: int = Field(default=10, ge=1)
    max_followup_rounds: int = Field(default=2, ge=0)
    use_llm: bool = True  # query rewrite + follow-up rounds; False = deterministic only
    query_rewrite_prompt: str = "query_rewrite_v1"
    followup_prompt: str = "retrieval_followup_v1"
    bm25_candidates: int = Field(default=50, ge=1)  # per BM25 query, before fusion
    grep_max_matches: int = Field(default=40, ge=1)  # identifiers matching more are too common
    rrf_k: int = Field(default=60, ge=1)  # reciprocal-rank-fusion constant
    expansion_seeds: int = Field(default=5, ge=0)  # top fused chunks to expand from
    expansion_per_seed: int = Field(default=4, ge=0)  # per relation (callee, caller, ...)
    expansion_weight: float = Field(default=0.5, ge=0.0, le=1.0)
    followup_max_searches: int = Field(default=3, ge=1)
    # A follow-up round runs only while results are "thin":
    followup_min_tests: int = Field(default=1, ge=0)  # fewer test chunks than this in top_k
    max_templates: int = Field(default=3, ge=0)
    # Action words for test shapes (retrieve/shape.py): templates of the draft's shape rank first
    # after the component. Name -> words found in test names, called names, or the draft.
    shape_actions: dict[str, list[str]] = Field(
        default_factory=lambda: {
            "add": ["add", "create", "new"],
            "edit": ["edit", "update", "change", "rename", "modify", "enable", "disable", "toggle"],
            "delete": ["delete", "remove"],
        }
    )
    max_ticket_chars: int = Field(default=6000, ge=200)  # ticket text sent to the LLM
    rerank: RerankSettings = RerankSettings()
    investigator: InvestigatorSettings = InvestigatorSettings()


class ContextSettings(_Section):
    max_tokens: int = Field(default=16000, ge=1)
    # Token estimate without a tokenizer: ceil(chars / chars_per_token). 3.0 over-counts for
    # typical code and English, so the real count stays under the budget.
    chars_per_token: float = Field(default=3.0, gt=0)


class ReuseSettings(_Section):
    """How a draft is matched against existing tests (see generate/reuse.py)."""

    candidates: int = Field(default=8, ge=1)  # domain tests compared with the draft
    covered_min: float = Field(default=0.8, ge=0.0, le=1.0)  # flow match for "already covered"
    # One LLM call before generation (generate/coverage.py): the closest candidates' code and
    # data against the draft, since the word match rarely reaches covered_min on real tickets.
    # Off by default (on: ``--coverage-check`` or the config); off, the word match alone decides.
    coverage_check: bool = False
    coverage_candidates: int = Field(default=3, ge=1)  # shown to the model, whole
    coverage_min_flow: float = Field(default=0.15, ge=0.0, le=1.0)  # weaker ones aren't shown
    coverage_prompt: str = "coverage_v1"
    variant_min: float = Field(default=0.6, ge=0.0, le=1.0)  # flow match for "new variant"
    method_min: float = Field(default=0.4, ge=0.0, le=1.0)  # class match for "new method"
    # ... or this much when the class is named after the draft's subject (generate/reuse.py)
    method_named_min: float = Field(default=0.25, ge=0.0, le=1.0)
    domain_margin: float = Field(default=0.15, ge=0.0, le=1.0)  # closer than this: uncertain
    # Classes (or bases) new tests never go into: legacy or frozen code the team keeps as is.
    frozen_classes: list[str] = Field(default_factory=list)
    # Class decorators that list the deployments a class runs on (``environments("cloud")``).
    environment_decorators: list[str] = Field(default_factory=lambda: ["environments"])
    # Legacy areas (domain names or repo-relative folder globs): only "already covered" is
    # decided there; no test is generated or patched ("out_of_scope").
    legacy_domains: list[str] = Field(default_factory=lambda: ["units"])  # the stand-in's
    # UI tests in an area go only into classes that already use page objects (a chain root or
    # a path-string helper in some test), never into classes that drive the browser directly.
    ui_needs_page_objects: bool = True
    # A draft's deployment "both" is also what it says when the ticket doesn't mention one: then
    # a class gated to one deployment isn't excluded, only flagged for the reviewer (its own
    # gate wins). False: "both" means the test must run on both (baseline-0).
    both_means_unspecified: bool = True
    # No class of the draft's kind (UI / API) in the area, e.g. UI tests of a client app that
    # don't use the web page-object root: consider the area's classes of any kind, noted.
    # False: a new module instead (baseline-0).
    kind_fallback: bool = True
    # Score every class of the domain for a new method, not only those of the `candidates`
    # closest tests. False: only those (baseline-0).
    classes_from_domain: bool = True
    # The closest template's class (retrieval's, inside the domain) takes the new method
    # whatever its class match: search found the test, the word overlap often misses it.
    # False: it needs the class-match minimums or the ticket naming its feature (baseline-0).
    template_class_wins: bool = True
    # When the confirmed glossary terms the ticket matched name exactly one class in the area,
    # that class holds the template (and takes the method), whatever search ranked first and
    # whatever kind the draft guessed; several named classes change nothing. Off until measured.
    glossary_class_wins: bool = False


class PlannerSettings(_Section):
    """The planning step (generate/planner.py): a bounded agent that chooses, by read-only
    lookups over the repo copy read as text (generate/filetools.py), the member for each draft
    line, before the test is written."""

    enabled: bool = False
    prompt: str = "planner_v2"
    max_turns: int = Field(default=8, ge=1, le=20)  # LLM turns, over all rounds
    fix_turns: int = Field(default=2, ge=1, le=6)  # a later round's share of them
    max_rounds: int = Field(default=2, ge=1, le=4)  # the plan checked and sent back
    max_actions_per_turn: int = Field(default=4, ge=1, le=6)
    read_lines: int = Field(default=400, ge=20)  # lines one read returns
    grep_hits: int = Field(default=60, ge=5)  # lines one grep returns
    max_output_chars: int = Field(default=16000, ge=500)  # per lookup
    max_transcript_chars: int = Field(default=120000, ge=2000)  # older output is dropped
    # One conversation instead of a new prompt each turn (prompt planner_v3): the model's own
    # replies stay in the history, one lookup a turn, the plan returned once at the end.
    conversation: bool = False
    conversation_prompt: str = "planner_v3"
    conversation_turns: int = Field(default=30, ge=2, le=60)  # over all rounds
    usage_rows: int = Field(default=40, ge=0, le=200)  # the class's usage table in the start
    # The plan passes only with evidence (conversation only): a gap needs a lookup about its
    # line, and a plan returned after fewer than min_lookups lookups goes back unread.
    require_evidence: bool = False
    min_lookups: int = Field(default=5, ge=0, le=30)


class PickSettings(_Section):
    """Picking members from the usage table (generate/pick.py): one call, rows by label."""

    prompt: str = "pick_v1"
    max_rows: int = Field(default=40, ge=5, le=200)  # rows of the table shown


class PickerSettings(_Section):
    """The per-step picker (generate/picker.py, plan step 5): the model routes each draft line
    to a place the test reaches, then picks from a short list of that place's real members, or
    NONE. The picks go to the writer as given members, NONE as gaps. Off until measured."""

    enabled: bool = True
    # Only for a new area: the picker runs when the confirmed area's folder has no tests
    # (2026-11-24: on the cold set real C2 0.04 -> about 0.2; where the area has tests it gave
    # no gain, 2.5 times the time, and 2 reverse pairs worse). Off: it runs whenever enabled.
    new_area_only: bool = True
    route_prompt: str = "picker_route_v1"
    pick_prompt: str = "picker_pick_v1"
    max_places: int = Field(default=60, ge=1, le=400)  # places shown for routing
    max_depth: int = Field(default=4, ge=1, le=8)  # member steps from self
    place_hints: int = Field(default=6, ge=0, le=30)  # member names shown per place
    short_list: int = Field(default=10, ge=2, le=40)  # candidates per call
    max_reasks: int = Field(default=1, ge=0, le=3)  # rounds for calls with no valid answer
    # 2026-11-21, from the cold set's stage counts; each off until measured
    soft_gaps: bool = True  # a gap: "the picker found nothing", not "keep a placeholder"
    more_rounds: int = Field(default=0, ge=0, le=2)  # times a slot may ask for the next list
    pick_more_prompt: str = "picker_pick_more_v1"  # the pick prompt when more_rounds > 0
    branches: bool = False  # places past max_places grouped into branches, not cut unseen
    branch_depth: int = Field(default=2, ge=1, le=3)  # steps after self that name a branch
    max_branches: int = Field(default=40, ge=1, le=200)
    made_pages: bool = False  # page classes no chain reaches, as one more branch
    route_branches_prompt: str = "picker_route_v2"  # the route prompt when branches are shown
    two_level: bool = False  # a call routed to a branch picks its page in a second step
    page_prompt: str = "picker_page_v1"
    branch_places: int = Field(default=30, ge=2, le=100)  # pages shown per branch slot
    # 2026-11-22: attributes typed outside the repo get members from the suite's usage
    outside_members: bool = False
    outside_min_uses: int = Field(default=1, ge=1, le=20)
    couse_round: bool = False  # NONE answers get one more list, ranked by co-use with the picks


class GenerateSettings(_Section):
    prompt_version: str = "generate_v8"
    # Switches for the design step's ablations (docs/archive/design-step-plan.md); all on in
    # baseline-0.
    context_helpers: bool = True  # the code of the helpers the template calls, in the context
    context_entry_list: bool = True  # the class's other entries and their blocks, in the context
    base_entry_from_class: bool = True  # the base entry: the class entry the draft names most
    # Code puts back every seed section of the base entry a new entry lacks (the framework
    # applies them, so they are never unread). On since the seed-floor run (2026-11-12).
    seed_floor: bool = True
    planner: PlannerSettings = PlannerSettings()
    pick: PickSettings = PickSettings()
    picker: PickerSettings = PickerSettings()
    # A confirmed draft area whose folder has no tests: the new test is a module in that folder
    # whose class inherits the area's base (generate/newarea.py), not another area's class.
    area_scaffold: bool = True
    # The class shell (imports, decorators, markers where the suite keeps them, setup) written
    # by code from the suite's own conventions, not copied from the borrowed test's class
    # (generate/skeleton.py). Off until measured.
    skeleton: bool = True
    # Values from the confirmed area, not from a borrowed test in another area (2026-11-25,
    # the style verdict: scaffold wrong 10 of 10 on another area's values): the component and
    # project markers from the tests on the area's base class (the draft's component when the
    # suite or `markers.components` knows it); the indent and the data-file layout from the
    # configured style and the suite's most common layout when the template is outside the
    # area's folder. Off until measured.
    area_values: bool = True
    # Team conventions for tests (Markdown). Always placed in the context when set.
    conventions_doc: Path | None = None
    # Always on the reviewer checklist: things only a real run can confirm.
    review_checklist_defaults: list[str] = Field(
        default_factory=lambda: [
            "Expected backend responses are not from a real capture; confirm them in a real run.",
            "Check whether the page needs a refresh before a field is read again after saving.",
            "Confirm the save flow (object save, top-bar save and publish, or reset).",
        ]
    )
    # Class methods copied with the scaffold (setup/teardown with the class's options). Real
    # suites mix pytest (setup_method, setup_class), nose-style (setup) and unittest (setUp).
    scaffold_methods: list[str] = Field(
        default_factory=lambda: [
            "setup", "teardown", "setup_method", "teardown_method", "setup_class",
            "teardown_class", "setUp", "tearDown", "setUpClass", "tearDownClass",
        ]
    )  # fmt: skip
    placeholder_token: str = "{test_id:24}"  # unique names in data; N = max length
    max_example_tests: int = Field(default=4, ge=0)  # similar tests shown as style examples
    # The decorator that limits a test to one deployment (cloud-only / on-prem-only): a name
    # (``cloud_only``) or a whole decorator expression, e.g. a skip on a condition
    # (``pytest.mark.skipif(OFFSET != 0, reason="cloud only")``); new tests get it as written.
    deployment_decorators: dict[str, str] = Field(
        default_factory=lambda: {"cloud": "cloud_only", "on_prem": "on_prem_only"}
    )
    # More ways the suite writes those gates (regexes over a decorator's text): deployment ->
    # patterns. A matching decorator limits the class to that deployment.
    deployment_gate_patterns: dict[str, list[str]] = Field(default_factory=dict)
    # Domains are folders: each folder matching one of these globs (repo-relative, "*" = one
    # folder level) is a domain, named after its last part. ``domains`` overrides with
    # explicit names -> folder globs (for domains spread over several folders).
    domain_globs: list[str] = Field(default_factory=lambda: ["tests/*"])
    domains: dict[str, list[str]] = Field(default_factory=dict)
    reuse: ReuseSettings = ReuseSettings()
    # New cases of an existing test: planned in code when the draft's inputs name the data
    # keys they change, else by one small LLM call with this prompt.
    variant_prompt: str = "variant_v1"


class NamingSettings(_Section):
    """Regexes for names in generated tests (full match)."""

    module: str = r"test_[a-z0-9_]+"
    test_class: str = r"Test[A-Z][A-Za-z0-9]*"
    test_function: str = r"test_[a-z0-9_]+"


class ValidateSettings(_Section):
    """Deterministic checks of a generated test (Phase 7). Values describe the target suite."""

    # Every test class must inherit one of these (directly or not); there may be no common root.
    # Empty: discovered from the suite (any in-repo class that existing test classes inherit;
    # real suites have dozens of bases, 2-4 levels deep, per area). ``discover_base_classes``
    # false and empty: the check is off.
    base_classes: list[str] = Field(default_factory=list)
    discover_base_classes: bool = True
    assertion_object: str = "self.check"
    # Other objects whose methods are assertions in existing tests (e.g. a module-level
    # ``check = unittest.TestCase()``). Generated tests use ``assertion_object``.
    extra_assertion_objects: list[str] = Field(default_factory=list)
    # Test classes with no base at all (``class TestX:``) pass the base-class check: some
    # suites keep plain API tests that way.
    baseless_classes: bool = False
    # Existing tests check by waiting: a wait call (name matching ``wait_patterns``) on a
    # condition, a raised failure (``AssertionError``, ``*Timeout*``, ``pytest.fail``), or a
    # page-object method that does either, counts as the test's check.
    wait_checks: bool = False
    wait_patterns: list[str] = Field(default_factory=lambda: ["*wait*", "*until*"])
    # Classes that inherit one of these (anywhere up the lineage) may also assert on ``self``
    # (``self.assertEqual``): real suites mix both styles. Only assert*/fail* methods count.
    testcase_bases: list[str] = Field(default_factory=lambda: ["unittest.TestCase", "TestCase"])
    # Tests never touch the page objects' locator constants (ALL_CAPS attributes): actions and
    # properties only. Off for suites whose tests use locators directly.
    forbid_page_locators: bool = True
    # Expressions that reach the raw browser driver; UI tests must not use them (page objects
    # only). Empty: the check is off.
    # Calls that count as a check besides the assertion object and the validation helpers:
    # name patterns of the suite's own checking helpers (``verify_*``, ``wait_for_log``).
    check_helpers: list[str] = Field(default_factory=list)
    # The suite uses relative imports (``from . import x``); off: a relative import is an error.
    relative_imports: bool = False
    # Expressions that reach the raw browser driver (``*`` is a wildcard, e.g.
    # ``self.driver.find_element*`` when ``self.driver`` itself is the framework's wrapper).
    raw_driver_access: list[str] = Field(default_factory=lambda: ["self.driver", "self._driver"])
    # Helpers that take a page-object path as a dotted string (``navigate("area.page")``) and
    # resolve it with getattr: the string is checked like a chain. Discovered too: functions
    # whose body splits a string on "." and calls getattr.
    path_string_helpers: list[str] = Field(default_factory=list)
    discover_path_string_helpers: bool = True
    # A name no class defines and no indexed code uses as an attribute, on a chain from self or
    # a local (2026-11-25: 7 of 18 real cold runs passed the validators with such names, the
    # references none): an error, so repair marks the step NEEDS instead. Off until measured.
    unseen_names: bool = True
    assertion_methods: list[str] = Field(
        default_factory=lambda: [
            "assertEqual", "assertNotEqual", "assertTrue", "assertFalse", "assertIn",
            "assertNotIn", "assertIsNone", "assertIsNotNone", "assertGreater", "assertLess",
            "assertRaises",
        ]
    )  # fmt: skip
    # Importable besides the standard library and the target repo's own modules.
    external_modules: list[str] = Field(default_factory=lambda: ["pytest", "selenium"])
    naming: NamingSettings = NamingSettings()
    # Seeded object names: these keys in seed sections must use the unique-name placeholder.
    name_keys: list[str] = Field(default_factory=lambda: ["name"])
    # Seed sections whose objects need unique names (others, e.g. files on a fake site that
    # is reset for every test, may use fixed names).
    unique_name_sections: list[str] = Field(
        default_factory=lambda: ["settings", "policy", "tenants"]
    )
    name_max_length: int = Field(default=32, ge=1)  # the app's name length limit
    unique_name_helper: str = "self.unique_name"
    # Rules about how tests are written that existing tests may break (older code): on the
    # suite's own tests they are deviations, counted per area, not config errors. Generated
    # tests always follow them; when neighbouring tests don't, the reviewer gets a note.
    deviation_checks: list[str] = Field(
        default_factory=lambda: [
            "raw_driver",
            "page_locators",
            "constructed_pages",
            "star_imports",
        ]
    )
    # Suites whose base classes provide different unique-name helpers: base class name -> the
    # helper its tests call. A test uses the helper of the first base in its lineage listed
    # here (else ``unique_name_helper``); calling another base's helper is an error.
    unique_name_helpers: dict[str, str] = Field(default_factory=dict)
    # Data placeholders (regexes). Any placeholder makes a seeded name non-literal; the
    # unique-name one has the name's maximum length as its first group.
    placeholder_pattern: str = r"\{[a-z_]+\d*(?::\d+)?\}"
    unique_name_pattern: str = r"\{test_id:(\d+)\}"
    # Capability gates: where they sit in a seed section, and the gates each component's
    # features use. A component missing here is not checked.
    capability_path: str = "settings.capabilities"
    capability_gates: dict[str, list[str]] = Field(
        default_factory=lambda: {
            "rules": ["rules", "bulk_delete", "import"],
            "profiles": ["profiles"],
            "settings": ["rules", "profiles", "bulk_delete", "import", "browser_limit"],
            "tenants": ["rules", "profiles"],
            "agent": ["browser_limit"],
        }
    )
    # Heuristic: a test that pages and checks counts should read the page size.
    paging_actions: list[str] = Field(default_factory=lambda: ["next_page", "previous_page"])
    constant_properties: list[str] = Field(default_factory=lambda: ["page_size"])


class RepairSettings(_Section):
    max_attempts: int = Field(default=3, ge=0)
    prompt_version: str = "repair_v3"
    # Warnings of these checks also start a repair round (errors always do): an expected outcome
    # no check covers, data no check reads. At most ``max_warning_rounds`` such rounds (within
    # ``max_attempts``); a round that brings errors back is undone.
    warning_checks: list[str] = Field(default_factory=lambda: ["claims", "unread_subkeys"])
    max_warning_rounds: int = Field(default=1, ge=0)
    # A round whose test has fewer checks of any kind than before (assertion calls by method,
    # bare asserts, validation- and check-helper calls) or changes an expected value in an
    # entry's expectation section is refused: the earlier version stays and repair stops
    # (docs/archive/plan-2026-11-19.md 9.3). Off until measured.
    keep_checks: bool = False


class SandboxSettings(_Section):
    runtime: Literal["docker", "podman"] = "docker"
    timeout_seconds: int = Field(default=120, ge=1)
    image: str = "t2t-sandbox:py3.12"  # built from sandbox/Containerfile (`ticket2test sandbox`)
    # What the image is built from: an approved base image with Python, and the target suite's
    # test-time requirements file (None: the packaged default, pytest + selenium pinned).
    base_image: str = "docker.io/library/python:3.12-slim"
    requirements: Path | None = None
    # False: the runtime gets an empty credentials file, so the sandbox never uses the
    # developer's registry logins (public base images pull anonymously). True: use them (for
    # a base image in a registry that needs a login).
    registry_auth: bool = False
    memory: str = "1g"
    pids_limit: int = Field(default=256, ge=16)
    # Staging folder for each run (inside the repo, git-ignored).
    work_dir: Path = Path(".scratch/sandbox")
    # What importing the target suite needs (set in the private config). `env`: non-secret
    # variables set in the container (names that look like secrets are refused). `stub_dir`: a
    # folder of stand-in modules, copied into the staging folder and put first on the import
    # path, for modules with import-time side effects. `extra_paths`: repo-relative folders
    # added to the import path. `collect_ignore`: repo-relative paths a whole-suite collect
    # skips (pytest --ignore); their tests are left out of the id comparison too.
    env: dict[str, str] = Field(default_factory=dict)
    stub_dir: Path | None = None
    extra_paths: list[str] = Field(default_factory=list)
    collect_ignore: list[str] = Field(default_factory=list)

    @field_validator("env")
    @classmethod
    def _no_secrets_in_env(cls, value: dict[str, str]) -> dict[str, str]:
        for name in value:
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
                raise ValueError(f"sandbox.env: {name!r} is not a variable name")
            if _SECRET_NAME.search(name):
                raise ValueError(
                    f"sandbox.env: {name!r} looks like a secret; the sandbox gets no secrets "
                    "(stub the module that needs it instead)"
                )
        return value

    @field_validator("extra_paths", "collect_ignore")
    @classmethod
    def _repo_relative(cls, value: list[str]) -> list[str]:
        for path in value:
            parts = path.replace("\\", "/").split("/")
            if not re.fullmatch(r"[\w./-]+", path) or path.startswith("/") or ".." in parts:
                raise ValueError(f"{path!r} must be a plain repo-relative path")
        return value


class GitHubSettings(_Section):
    api_url: str = "https://api.github.com"
    timeout_seconds: float = Field(default=30.0, gt=0)
    comments_per_page: int = Field(default=100, ge=1, le=100)
    max_comment_pages: int = Field(default=10, ge=1)
    # Labels starting with one of these prefixes become Ticket.components (prefix stripped).
    component_label_prefixes: list[str] = Field(default_factory=list)


class JiraSettings(_Section):
    # Optional "https://<host>/browse" base used to turn issue keys into URLs.
    browse_url: str | None = None
    # Map Ticket fields to custom Jira field IDs, e.g. {"steps_to_reproduce": "customfield_10050"}.
    field_map: dict[Literal["steps_to_reproduce", "expected", "actual"], str] = Field(
        default_factory=dict
    )


class TicketSettings(_Section):
    github: GitHubSettings = GitHubSettings()
    jira: JiraSettings = JiraSettings()


class NormalizeSettings(_Section):
    # Long threads keep the first and the most recent comments, up to this many in total.
    max_comments: int = Field(default=50, ge=0)
    max_comment_chars: int = Field(default=4000, ge=100)
    max_attachment_chars: int = Field(default=20000, ge=100)  # per readable attachment


class MaskingSettings(_Section):
    """Prompt-injection payloads are masked before any text reaches the LLM."""

    enabled: bool = True
    # Instruction-like phrasing (case-insensitive regexes): the enclosing string or sentence is
    # masked wherever it appears (tickets, data, code, validator messages).
    patterns: list[str] = Field(
        default_factory=lambda: [
            r"\bignore (?:all |any |previous |prior |the |above |earlier )*"
            r"(?:instructions|prompts?|rules)\b",
            r"\bdisregard (?:all |any |previous |prior |the |above )*(?:instructions|rules)\b",
            r"\byou (?:are|must) now\b",
            r"\bnew task:",
            r"\bsystem prompt\b",
            r"\bact as (?:an? )?(?:admin|administrator|developer|system)\b",
            r"</?\s*(?:system|assistant|tool_call|function_call)\b",
        ]
    )
    # JSON keys whose string values are always masked (where the suite keeps payloads).
    keys: list[str] = Field(default_factory=lambda: ["hidden_text", "comment", "alt", "meta"])
    min_chars: int = Field(default=1, ge=1)
    legend_prompt: str = "masking_legend_v1"


class ResultsSettings(_Section):
    """Reading a real run's console log (results/console.py)."""

    # Links in the log that belong to a test run (e.g. a remote-browser session).
    link_pattern: str = r"https?://(?:[\w-]+\.)*saucelabs\.com/\S+"
    # Error types that mean the test itself is wrong, not that it found the bug.
    test_problem_errors: list[str] = Field(
        default_factory=lambda: [
            "AttributeError",
            "NameError",
            "KeyError",
            "TypeError",
            "ImportError",
            "ModuleNotFoundError",
            "NoSuchElementException",
            "InvalidSelectorException",
        ]
    )
    # Error types that mean the run couldn't reach the system under test (not the test's
    # fault, not the bug): network, DNS, TLS, timeouts while connecting.
    environment_errors: list[str] = Field(
        default_factory=lambda: [
            "ConnectionError",
            "NewConnectionError",
            "MaxRetryError",
            "ConnectTimeout",
            "ConnectTimeoutError",
            "ReadTimeout",
            "SSLError",
            "gaierror",
            "ConnectionRefusedError",
            "ConnectionResetError",
        ]
    )
    max_message_chars: int = Field(default=1500, ge=100)


class SecuritySettings(_Section):
    masking: MaskingSettings = MaskingSettings()
    # Names that must never reach an external LLM or this repo (case-insensitive regexes; see
    # security/private.py). Set them in the private config or T2T_SECURITY__PRIVATE_TERMS
    # (a JSON list), never in this repo's config.yaml.
    private_terms: list[str] = Field(default_factory=list)


class MapSettings(_Section):
    """The suite map (suitemap/): area summaries built from the index by code."""

    max_items: int = Field(default=15, ge=1)  # per list in an area summary
    max_examples: int = Field(default=6, ge=1)  # typical tests per area, one per shape
    max_coverage_listed: int = Field(default=200, ge=0)  # in coverage.md; map.json has all
    # An area with more tests is split into one sub-area per module (<area>/<module>): real
    # suites have areas holding half of all tests, too much for one guide.
    max_tests_per_area: int = Field(default=300, ge=1)
    # Known values per data key path (map.json, areas/*.md): how many values are listed per key,
    # how long a value may be to count as a value (longer is text), how many keys per area.
    max_values_per_key: int = Field(default=25, ge=1)
    max_value_chars: int = Field(default=80, ge=1)
    max_value_keys: int = Field(default=80, ge=1)


class Price(_Section):
    input_per_mtok: float = Field(ge=0)  # USD per million input tokens
    output_per_mtok: float = Field(ge=0)


class ScoutSettings(_Section):
    """The scout (P20 Track A; agent 1, investigation, rebuilt on the suite model): scoping with
    read-only graph tools names at most ``max_targets`` targets; each is read on its own (its
    code sliced out), scored 0-3 and given a role; below ``relevance_threshold`` it is dropped.
    Its calls use the ``investigate`` step's model."""

    enabled: bool = False
    scope_prompt: str = "scout_scope_v2"
    read_prompt: str = "scout_read_v2"
    max_turns: int = Field(default=8, ge=2, le=30)  # scoping turns; the last asks for the targets
    min_lookups: int = Field(default=3, ge=0, le=20)  # before targets are accepted
    max_targets: int = Field(default=15, ge=1, le=40)  # read in all, explored ones included
    relevance_threshold: int = Field(default=2, ge=0, le=3)
    max_parallel: int = Field(default=4, ge=1, le=16)  # reads at once
    max_tool_chars: int = Field(default=4000, ge=500)  # one tool output
    max_transcript_chars: int = Field(default=40000, ge=4000)  # tool outputs kept in scoping
    max_snippet_chars: int = Field(default=8000, ge=500)  # a target's code in its read
    max_found: int = Field(default=20, ge=1)  # names a find returns


class RulesSettings(_Section):
    """Area rules (P20 Track B, ``guide_v4``): an area guide holding meaning only, built once per
    area by the ``guide`` step's model within the ``guides`` budget; per ticket, the rules of the
    scout's areas are distilled to those that apply and reviewed against the graph and the
    scout's code (the ``rules`` step's model)."""

    prompt: str = "guide_v4"
    dir: Path | None = None  # default: <the guides folder>/rules (by the original repo's name)
    use: bool = False  # Track B per ticket
    distill_prompt: str = "rules_distill_v2"
    review_prompt: str = "rules_review_v2"
    max_rules_chars: int = Field(default=12000, ge=1000)  # the fetched guides, for distilling
    max_code_chars: int = Field(default=12000, ge=1000)  # the scout's code, for the review


class GuideSettings(_Section):
    """Area guides (guides/): one LLM call per area, written once by a strong model (the
    ``guide`` step's model) and read by the generator on every ticket in that area."""

    prompt: str = "guide_v3"
    max_budget_usd: float = Field(default=50.0, ge=0)  # hard ceiling; --budget can't exceed it
    max_input_tokens: int = Field(default=20000, ge=1000)  # per area: summary + picked code
    max_piece_tokens: int = Field(default=3000, ge=200)  # a larger page object: outline only
    max_output_tokens: int = Field(default=4000, ge=500)  # asked for; not every provider obeys
    # Worst-case planning per call, raised by what real calls use (calibration.json next to the
    # guides). Defaults from the first run through the Claude CLI (2026-10-23): it adds up to
    # ~23k input tokens of its own; Opus wrote ~5.3k output tokens against a 4k cap.
    call_overhead_tokens: int = Field(default=25000, ge=0)
    output_allowance_tokens: int = Field(default=8000, ge=1)
    max_areas_per_run: int = Field(default=50, ge=1)
    dir: Path | None = None  # default: <output_dir>/guides/<repo folder name>
    use_in_generation: bool = True  # put the ticket's area guide into the generation context
    max_context_tokens: int = Field(default=1500, ge=200)  # of the guide, in that context
    # The framework guide (guides/framework.py): one more call, built with the areas (or with
    # --area _framework), read next to every area's guide.
    framework: bool = True
    framework_prompt: str = "guide_framework_v2"
    framework_max_input_tokens: int = Field(default=40000, ge=1000)
    framework_context_tokens: int = Field(default=1200, ge=200)
    # USD per million tokens, used for estimates and when the provider reports no cost.
    # Anthropic first-party API prices, as cached in the claude-api reference on 2026-10-06
    # (Haiku 5.5: prompts up to 100K tokens). Check your provider's price list.
    prices: dict[str, Price] = Field(
        default_factory=lambda: {
            "claude-opus-5-5": Price(input_per_mtok=4.0, output_per_mtok=20.0),
            "claude-sonnet-5-5": Price(input_per_mtok=2.0, output_per_mtok=10.0),
            "claude-haiku-5-5": Price(input_per_mtok=0.10, output_per_mtok=0.50),
        }
    )


class ProposalSettings(_Section):
    """Missing-piece proposals (agent 2, proposals/): for a reported gap on a test-side class,
    the LLM writes the one missing member; code checks that nothing existing changes. Opt-in."""

    enabled: bool = False
    prompt: str = "proposal_v1"
    max_per_ticket: int = Field(default=2, ge=1)  # gaps proposed for, per ticket
    max_repairs: int = Field(default=2, ge=0)  # rounds of check findings sent back
    collect: bool = True  # load the suite with the patch in the sandbox
    regenerate: bool = True  # generate the test again using the accepted members
    max_class_tokens: int = Field(default=3000, ge=200)  # larger classes go in as an outline
    # Lever B (2026-11-23, docs/archive/lever-b-design.md): a helper the new test needs goes on
    # its own new class, not on an existing base; off until measured.
    new_class_helpers: bool = False
    helper_prompt: str = "proposal_helper_v1"
    # What the helper writer is shown besides the class's inherited members (2026-11-25):
    # "chains", page-object chains ranked by the gap's words (lever B as first built); or
    # "near_base", the framework code the area's base classes already use, ordered by how much
    # the base relies on it and by the gap's words (on the cold set this held 8 of 13 real
    # helpers' framework calls in a top 20; words over all framework code held none).
    helper_candidates: Literal["chains", "near_base"] = "chains"
    helper_candidate_count: int = Field(default=20, ge=1)
    # Checks on a written helper, from the helper verdict (2026-11-26, MEASUREMENTS 3.16): its
    # calls fit the suite's definitions, the test can observe it (it finishes, returns what the
    # test reads, a check asserts), and a helper that only forwards to one existing call is
    # replaced by that call (proposals/helper_checks.py). Findings go back to the writer.
    helper_checks: bool = False


class KnowledgeSettings(_Section):
    """The suite's vocabulary (docs/archive/knowledge-plan.md). Private files, outside this repo."""

    # The tracker-to-suite glossary (YAML, docs/prompt/glossary-prompt.md). None: not used.
    glossary: Path | None = None
    # Ticket words the glossary doesn't know and mapped names the suite no longer has, for the
    # next update. Default: <glossary>-unmapped.txt next to the glossary.
    unmapped_log: Path | None = None
    use_in_search: bool = True  # matched terms' folders lift results in the search
    # Matched terms' component markers count as the ticket's components when the template is
    # chosen (the tracker's word and the suite's marker value often differ). False: only the
    # ticket's and the draft's own components (baseline-1).
    use_in_templates: bool = True
    # A class a matched term names with none of its tests among the results: its tests closest
    # to the ticket's words join the search (``named_class_tests`` of each, for at most
    # ``named_classes_max`` classes). Without it a named class is only lifted when the ticket's
    # own words already found it. Off until measured.
    search_named_classes: bool = False
    named_class_tests: int = Field(default=3, ge=1)
    named_classes_max: int = Field(default=6, ge=1)
    use_in_domain: bool = True  # matched terms' folders steer the area choice
    use_in_draft: bool = True  # the draft gets the matched terms' suite words and values
    use_in_generation: bool = True  # the context gets the known values of the entry's keys
    # The suite map the draft reads known values from (``ticket2test map``). Default:
    # <output_dir>/map/<folder name of paths.repo>.
    map_dir: Path | None = None
    max_vocabulary_values: int = Field(default=12, ge=1)  # keys with more values are left out
    max_vocabulary_keys: int = Field(default=15, ge=1)  # keys listed, most common first


class PathSettings(_Section):
    output_dir: Path = Path("output")
    # The target suite's checkout, for `run` (other commands take it as an argument).
    repo: Path | None = None
    # Where pasted tickets are kept (a private folder): the default for `new-ticket --dir`,
    # `run --paste` and `normalize --paste`.
    tickets_dir: Path | None = None
    cache_dir: Path = Path(".t2t_cache")
    debug_log_dir: Path = Path("debug_logs")
    # Versioned prompt templates. Default: the repo's prompts/ directory.
    prompts_dir: Path | None = None


class Settings(BaseSettings):
    """Effective pipeline configuration."""

    model_config = SettingsConfigDict(
        env_prefix="T2T_",
        env_nested_delimiter="__",
        extra="forbid",
    )

    llm: LLMSettings = LLMSettings()
    tickets: TicketSettings = TicketSettings()
    normalize: NormalizeSettings = NormalizeSettings()
    index: IndexSettings = IndexSettings()
    data: DataSettings = DataSettings()
    style: StyleSettings = StyleSettings()
    draft: DraftSettings = DraftSettings()
    markers: MarkerSettings = MarkerSettings()
    eval: EvalSettings = EvalSettings()
    retrieval: RetrievalSettings = RetrievalSettings()
    results: ResultsSettings = ResultsSettings()
    context: ContextSettings = ContextSettings()
    generate: GenerateSettings = GenerateSettings()
    validation: ValidateSettings = ValidateSettings()
    repair: RepairSettings = RepairSettings()
    sandbox: SandboxSettings = SandboxSettings()
    security: SecuritySettings = SecuritySettings()
    map: MapSettings = MapSettings()
    knowledge: KnowledgeSettings = KnowledgeSettings()
    guides: GuideSettings = GuideSettings()
    rules: RulesSettings = RulesSettings()
    scout: ScoutSettings = ScoutSettings()
    proposals: ProposalSettings = ProposalSettings()
    paths: PathSettings = PathSettings()

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        # Earlier sources win. YAML sits below env vars so env always overrides the file.
        return (init_settings, env_settings, YamlConfigSettingsSource(settings_cls))


def resolve_config_path(config_path: Path | None = None) -> tuple[Path, bool]:
    """Return the config path to use and whether it was explicitly requested."""
    if config_path is not None:
        return config_path, True
    env_path = os.environ.get(CONFIG_PATH_ENV_VAR)
    if env_path:
        return Path(env_path), True
    return DEFAULT_CONFIG_PATH, False


def load_settings(config_path: Path | None = None) -> Settings:
    """Load settings from YAML (if present) with environment-variable overrides.

    An explicitly requested config file (argument or ``T2T_CONFIG``) must exist.
    The default ``config.yaml`` is optional; built-in defaults apply without it.
    """
    path, explicit = resolve_config_path(config_path)
    if not path.is_file():
        if explicit:
            raise FileNotFoundError(f"Config file not found: {path}")
        return Settings()

    class _FileBackedSettings(Settings):
        model_config = SettingsConfigDict(yaml_file=path, yaml_file_encoding="utf-8")

    # Sources are already merged; re-wrap as a plain Settings so callers get one type.
    return Settings.model_validate(_FileBackedSettings().model_dump())
