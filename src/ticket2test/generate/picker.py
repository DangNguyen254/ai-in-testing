"""The per-step picker (plan step 5, W6): for each line of the confirmed draft, the members the
new test uses, chosen by the model from short lists of real members that code builds from the
suite model. The writer is then given the picks the way the given-members run gave it the
reference's calls, and the lines with no member as gaps.

Two calls, then at most ``max_reasks`` more:
1. **Route.** The model sees the draft's lines and the places the test can reach (``self`` and
   the page objects reached from it, each with its chain), and says per line which place each
   call is on and the member name it expects there (its guess), or that no place fits.
2. **Pick.** Code builds a short list on each place: its own and inherited public members,
   ranked by the guess and the line's words, each described by what its own code does. The
   model picks one per call by label, or NONE.
Code checks every pick (a label it was shown); calls with no valid answer are asked again with
the list shuffled. NONE and an unplaced call become gaps for the writer.
"""

from __future__ import annotations

import random
from collections import deque
from dataclasses import dataclass, field

from pydantic import BaseModel, ConfigDict, Field

from ticket2test.config import Settings
from ticket2test.generate.planner import draft_lines
from ticket2test.index.tokens import tokenize
from ticket2test.llm.base import LLMClient, LLMRequest, Message
from ticket2test.llm.factory import model_name
from ticket2test.llm.schema import strict_schema
from ticket2test.llm.structured import complete_structured
from ticket2test.models.draft import TestCaseDraft
from ticket2test.prompts import load_prompt
from ticket2test.security import scrub_text
from ticket2test.suitemodel.build import SuiteModel
from ticket2test.suitemodel.query import Facts, Graph

NONE = "NONE"


# --- replies -----------------------------------------------------------------------------------


class RouteCall(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    place: str = Field(max_length=8)  # a place label (G1..) or NONE
    guess: str = Field(max_length=80)  # the member name expected there


class RouteLine(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    line: str = Field(min_length=1, max_length=8)  # P1, S2, E
    calls: list[RouteCall] = Field(max_length=4)  # empty: the line needs no call


class RouteReply(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    lines: list[RouteLine] = Field(max_length=60)


class SlotPick(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    slot: str = Field(min_length=1, max_length=12)  # S2.1
    choice: str = Field(max_length=8)  # a candidate label (a..) or NONE


class PickReply(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    picks: list[SlotPick] = Field(max_length=120)


# --- places and short lists --------------------------------------------------------------------


@dataclass(frozen=True)
class Place:
    label: str  # G1..
    chain: str  # "self", "self.nav.rules"
    cls: str  # the class qualname the chain reaches


def _words(text: str) -> set[str]:
    return set(tokenize(text))


def _public(graph: Graph, cls: str) -> dict[str, str]:
    """name -> defining member qualname, own and inherited, private names left out."""
    found: dict[str, str] = {}
    for owner in graph.lineage(cls):
        for name in graph.own.get(owner, []):
            if not name.startswith("_"):
                found.setdefault(name, f"{owner}.{name}")
    return found


def start_classes(
    model: SuiteModel, graph: Graph, names: list[str]
) -> list[str]:  # in the order given
    """The classes ``names`` mean (qualnames, else every class with that simple name)."""
    out: list[str] = []
    for name in names:
        if not name:
            continue
        found = (
            [name]
            if name in graph.classes
            else sorted(c.qualname for c in model.classes if c.name == name.rpartition(".")[2])
        )
        out += [c for c in found if c not in out]
    return out


def places(
    graph: Graph, starts: list[str], roots: list[str], text: str, cfg_max: int, depth: int
) -> list[Place]:
    """``self`` (the start classes) and the classes reached from them through member steps:
    every chain that reaches a class (two fields of one type are two places), each class
    followed further once, from its shortest chain. Ranked: ``self`` first, then the chains
    whose words and class name share most words with ``text``, then the shortest. With no
    start class, from the classes the chain roots lead to, from any class defining them."""
    chains: dict[str, str] = {}  # chain -> class
    expanded: set[str] = set()
    queue: deque[tuple[str, str, int]] = deque()
    for s in starts:
        chains.setdefault("self", s)
        queue.append((s, "self", 0))
    if not starts:
        for owner, names in sorted(graph.own.items()):
            for name in names:
                if name in roots:
                    for target in sorted(graph.leads.get(f"{owner}.{name}", set())):
                        chains.setdefault(f"self.{name}", target)
                        queue.append((target, f"self.{name}", 1))
    while queue:
        cls, chain, d = queue.popleft()
        if d >= depth or cls in expanded:
            continue
        expanded.add(cls)
        for name, member in sorted(_public(graph, cls).items()):
            for target in sorted(graph.leads.get(member, set())):
                node = graph.classes.get(target)
                if node is None or node.layer == "test":
                    continue
                chains.setdefault(f"{chain}.{name}", target)
                queue.append((target, f"{chain}.{name}", d + 1))
    words = _words(text)

    def rank(item: tuple[str, str]) -> tuple[int, int, int, str]:
        chain, cls = item
        node = graph.classes.get(cls)
        name = node.name if node is not None else cls
        overlap = len(words & _words(f"{chain} {name}"))
        return (chain != "self", -overlap, chain.count("."), chain)

    ranked = sorted(chains.items(), key=rank)[:cfg_max]
    return [Place(f"G{n}", chain, cls) for n, (chain, cls) in enumerate(ranked, 1)]


def short_list(graph: Graph, facts: Facts, cls: str, guess: str, text: str, k: int) -> list[str]:
    """Up to ``k`` member qualnames on ``cls``: the guessed name first when it exists, then by
    the words they share with the guess (weight 2) and the line (1, the docstring 0.5)."""
    guess_words, text_words = _words(guess), _words(text)
    exact = guess.strip().removesuffix("()").rpartition(".")[2]

    def score(name: str, member: str) -> tuple[float, str]:
        node = facts.members.get(member)
        doc = node.doc if node is not None else ""
        name_words = _words(name)
        s = (
            100.0 * (name == exact)
            + 2 * len(guess_words & name_words)
            + len(text_words & name_words)
            + 0.5 * len(text_words & _words(doc))
        )
        return (-s, name)

    members = _public(graph, cls)
    ranked = sorted(members.items(), key=lambda nm: score(*nm))
    return [member for _, member in ranked[:k]]


# --- the result --------------------------------------------------------------------------------


@dataclass(frozen=True)
class Picked:
    line: str
    chain: str  # "self.nav.rules.open"
    member: str  # the defining member's qualname
    kind: str


@dataclass(frozen=True)
class Gap:
    line: str
    place: str  # the chain of the place it was looked for on; "" when no place fit
    guess: str


@dataclass
class PickerResult:
    picked: list[Picked] = field(default_factory=list)
    gaps: list[Gap] = field(default_factory=list)
    no_call: list[str] = field(default_factory=list)  # lines the model said need no call
    llm_calls: int = 0
    invalid: int = 0  # answers code rejected (unknown line, place or label)
    reasked: int = 0  # calls asked again
    shown: list[dict[str, object]] = field(default_factory=list)  # per slot, for diagnosis

    def render(self, lines: dict[str, str]) -> str:
        """The picks and gaps as text for the writer's context."""
        if not self.picked and not self.gaps:
            return ""
        out = [
            "Members chosen for the draft's lines (each one exists in the suite; use it for "
            "its line; choose the order and the arguments from the draft and the data):"
        ]
        for p in self.picked:
            how = "assign or read" if p.kind == "settable" else "read" if p.kind in (
                "property", "field", "page") else "call"  # fmt: skip
            out.append(f"- {p.line}: `{p.chain}` ({how})")
        if self.gaps:
            out.append(
                "No member was found for these (write each as a NEEDS placeholder and list it "
                "in `missing`):"
            )
            for g in self.gaps:
                where = f" on `{g.place}`" if g.place else ""
                text = lines.get(g.line, "")
                out.append(f"- {g.line}{where}: {text[:160]} (looked for `{g.guess}`)")
        return "\n".join(out)

    def record(self) -> dict[str, object]:
        """For the kept run folder: what was picked, by code-visible names only."""
        return {
            "picked": [p.__dict__ for p in self.picked],
            "gaps": [g.__dict__ for g in self.gaps],
            "no_call": self.no_call,
            "llm_calls": self.llm_calls,
            "invalid": self.invalid,
            "reasked": self.reasked,
            "shown": self.shown,
        }


# --- the two calls -----------------------------------------------------------------------------


@dataclass(frozen=True)
class _Slot:
    label: str  # S2.1
    line: str
    place: Place
    guess: str
    candidates: tuple[str, ...]  # member qualnames


def _ask(
    client: LLMClient, settings: Settings, system: str, user: str, reply: type[BaseModel]
) -> tuple[BaseModel, int]:
    result = complete_structured(
        client,
        LLMRequest(
            messages=(Message(role="system", content=system), Message(role="user", content=user)),
            temperature=settings.llm.temperature,
            seed=settings.llm.seed,
            max_output_tokens=min(settings.llm.max_output_tokens, 4000),
            json_schema=strict_schema(reply),
            model=model_name(settings, "picker"),
        ),
        reply,
        max_retries=settings.llm.max_retries_on_bad_json,
    )
    return result.value, result.attempts


def _render_places(found: list[Place], graph: Graph, words: set[str], hints: int) -> str:
    rows = []
    for p in found:
        node = graph.classes.get(p.cls)
        names = sorted(_public(graph, p.cls), key=lambda n: (-len(words & _words(n)), n))[:hints]
        rows.append(f"{p.label}. {p.chain} ({node.name if node else p.cls}): " + ", ".join(names))
    return "\n".join(rows)


def _render_slots(
    slots: list[_Slot], facts: Facts, rng: random.Random | None
) -> tuple[str, dict[str, dict[str, str]]]:
    """The slots as text, and per slot its labels -> member qualnames (shuffled with ``rng``)."""
    text: list[str] = []
    labels: dict[str, dict[str, str]] = {}
    for s in slots:
        order = list(s.candidates)
        if rng is not None:
            rng.shuffle(order)
        labels[s.label] = {chr(ord("a") + i): m for i, m in enumerate(order)}
        text.append(f"{s.label} (line {s.line}, on {s.place.chain}, looking for `{s.guess}`):")
        text += [f"  {lab}. {facts.describe(m)}" for lab, m in labels[s.label].items()]
        if not order:
            text.append("  (no members)")
    return "\n".join(text), labels


def pick_members(
    draft: TestCaseDraft,
    model: SuiteModel,
    settings: Settings,
    client: LLMClient,
    start: list[str],
) -> PickerResult:
    """Route, short lists, pick, check, ask again; see the module docstring. ``start``: the
    classes the new test's ``self`` is (the area's base class, else the template's class)."""
    cfg = settings.generate.picker
    graph = Graph.of(model)
    facts = Facts.of(model, graph)
    result = PickerResult()
    lines = draft_lines(draft)
    line_text = dict(lines)
    all_text = " ".join([draft.intent, *line_text.values()])
    starts = start_classes(model, graph, start)
    found = places(
        graph, starts, settings.index.chain_roots, all_text, cfg.max_places, cfg.max_depth
    )
    by_label = {p.label: p for p in found}

    route = load_prompt(cfg.route_prompt, settings.paths.prompts_dir)
    reply, calls = _ask(
        client,
        settings,
        route.system,
        route.render_user(
            intent=scrub_text(draft.intent),
            draft_lines=scrub_text("\n".join(f"{label}. {text}" for label, text in lines)),
            places=scrub_text(_render_places(found, graph, _words(all_text), cfg.place_hints))
            or "(none)",
        ),
        RouteReply,
    )
    result.llm_calls += calls
    assert isinstance(reply, RouteReply)

    slots: list[_Slot] = []
    for rl in reply.lines:
        line = rl.line.strip().upper()
        if line not in line_text:
            result.invalid += 1
            continue
        if not rl.calls:
            result.no_call.append(line)
        for n, call in enumerate(rl.calls, 1):
            place = by_label.get(call.place.strip().upper())
            if place is None:
                if call.place.strip().upper() != NONE:
                    result.invalid += 1
                result.gaps.append(Gap(line, "", call.guess))
                continue
            candidates = short_list(
                graph, facts, place.cls, call.guess, line_text[line], cfg.short_list
            )
            slots.append(_Slot(f"{line}.{n}", line, place, call.guess, tuple(candidates)))
            result.shown.append(
                {
                    "slot": f"{line}.{n}",
                    "place": place.chain,
                    "guess": call.guess,
                    "list_size": len(_public(graph, place.cls)),
                    "candidates": list(candidates),
                }
            )

    pick = load_prompt(cfg.pick_prompt, settings.paths.prompts_dir)
    pending = [s for s in slots if s.candidates]
    for s in slots:
        if not s.candidates:
            result.gaps.append(Gap(s.line, s.place.chain, s.guess))
    rng: random.Random | None = None
    for attempt in range(cfg.max_reasks + 1):
        if not pending:
            break
        if attempt:
            result.reasked += len(pending)
            rng = rng or random.Random(settings.llm.seed or 0)
        text, labels = _render_slots(pending, facts, rng)
        answer, calls = _ask(
            client,
            settings,
            pick.system,
            pick.render_user(
                intent=scrub_text(draft.intent),
                draft_lines=scrub_text("\n".join(f"{label}. {t}" for label, t in lines)),
                slots=scrub_text(text),
            ),
            PickReply,
        )
        result.llm_calls += calls
        assert isinstance(answer, PickReply)
        choices = {p.slot.strip().upper(): p.choice.strip() for p in answer.picks}
        retry: list[_Slot] = []
        for s in pending:
            choice = choices.get(s.label.upper())
            member = labels[s.label].get((choice or "").lower())
            if choice is not None and choice.upper() == NONE:
                result.gaps.append(Gap(s.line, s.place.chain, s.guess))
            elif member is None:
                result.invalid += choice is not None
                retry.append(s)
            else:
                name = member.rpartition(".")[2]
                node = facts.members.get(member)
                result.picked.append(
                    Picked(s.line, f"{s.place.chain}.{name}", member, node.kind if node else "")
                )
        pending = retry
    for s in pending:  # no valid answer within the budget
        result.gaps.append(Gap(s.line, s.place.chain, s.guess))
    order = {label: n for n, (label, _) in enumerate(lines)}
    result.picked.sort(key=lambda p: order.get(p.line, 99))
    result.gaps.sort(key=lambda g: order.get(g.line, 99))
    return result


def picker_starts(
    draft: TestCaseDraft, model: SuiteModel, template_chunk_id: str | None
) -> list[str]:
    """Where the new test's ``self`` starts: the draft's area's base class when it has one,
    and the template's class."""
    out = [draft.area.base_class] if draft.area is not None and draft.area.base_class else []
    if template_chunk_id:
        out += [t.class_qualname for t in model.tests if t.id == template_chunk_id][:1]
    return [s for s in out if s]
