"""The scout's models (P20 Track A, agent 1 rebuilt, 2026-11-27): a CodeScout-style pre-pass
over the suite model. Scoping looks the graph up with read-only tools and names at most
``scout.max_targets`` targets; each target is then read on its own (its code sliced out), scored
for relevance and given a role for the new test; targets below the threshold are dropped."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ToolName = Literal["areas", "find", "outline", "callers"]
FindKind = Literal["test", "class", "page", "member", "any"]
TargetKind = Literal["test", "class", "page", "member", "function"]
Role = Literal["frame", "step", "check", "seed", "data_shape", "none"]
ScoutStop = Literal["done", "turn_budget"]


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Lookup(_Frozen):
    tool: ToolName
    kind: FindKind  # for find; "any" otherwise
    arg: str = Field(max_length=300)  # a name, a part of a name, or "" for areas


class Pick(_Frozen):
    name: str = Field(max_length=300)  # as the graph names it: a test id, a class, Class.member
    why: str = Field(max_length=400)


class ScoutTurn(_Frozen):
    """One reply in the scoping conversation (``prompts/scout_scope_v*.md``): one lookup while
    looking, or the targets when done."""

    thought: str = Field(max_length=1500)
    lookup: list[Lookup] = Field(max_length=1)
    done: bool
    targets: list[Pick] = Field(max_length=20)


class Use(_Frozen):
    line: str = Field(max_length=8)  # the ticket step's label (P1, A2, E1)
    member: str = Field(max_length=300)  # the member or test step this target gives that line


class TargetRead(_Frozen):
    """One target read on its own (``prompts/scout_read_v*.md``)."""

    relevance: int = Field(ge=0, le=3)  # 0 unrelated .. 3 the test needs it
    role: Role
    role_in_ticket: str = Field(max_length=500)
    uses: list[Use] = Field(max_length=12)
    explore: list[str] = Field(max_length=6)  # names the code calls that are worth opening
    alternatives: list[str] = Field(max_length=4)  # other readings, against tunnel vision


class Target(BaseModel):
    """A target after code checked it, with its read."""

    model_config = ConfigDict(extra="forbid")

    name: str  # resolved, as the graph names it
    kind: TargetKind
    area: str  # the folder of its file
    file_path: str = ""  # its file (a split area's sub-areas are files)
    why: str
    found_by: Literal["scope", "explore"]
    read: TargetRead | None = None
    uses_unknown: int = 0  # uses whose member the graph doesn't have (dropped)
    kept: bool = False


class ScoutResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    targets: list[Target] = Field(default_factory=list)  # every target read, kept or not
    unknown: list[str] = Field(default_factory=list)  # names scoping gave that the graph lacks
    lookups: list[str] = Field(default_factory=list)  # the tool calls, in order
    stopped: ScoutStop = "turn_budget"
    turns: int = 0
    llm_calls: int = 0
    read_failures: int = 0
    sent_back: int = 0  # targets returned before scout.min_lookups lookups

    @property
    def kept(self) -> list[Target]:
        return [t for t in self.targets if t.kept]

    def files(self) -> list[str]:
        """The kept targets' files, most targets first (Track B looks their areas up)."""
        counts: dict[str, int] = {}
        for t in self.kept:
            if t.file_path:
                counts[t.file_path] = counts.get(t.file_path, 0) + 1
        return sorted(counts, key=lambda f: (-counts[f], f))

    def areas(self) -> list[str]:
        """The kept targets' areas, most targets first."""
        counts: dict[str, int] = {}
        for t in self.kept:
            counts[t.area] = counts.get(t.area, 0) + 1
        return sorted(counts, key=lambda a: (-counts[a], a))
