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

Four switches, each off by default (2026-11-21, from the cold set's stage counts):
- ``branches``: the places past ``max_places`` are not cut unseen; they are grouped by their
  first steps into branches the route can choose, and a branch's short list is the best
  members across its places.
- ``made_pages``: page classes no chain reaches from ``self`` (in the suite, a test class
  often makes its pages in its own setup) form one more branch.
- ``more_rounds``: the pick may answer MORE for a slot and see its next candidates.
- ``soft_gaps``: a gap tells the writer the picker found nothing, not to keep a placeholder.
- ``outside_members`` (2026-11-22): members the suite calls that no repo class defines (a
  wrapper passing calls on to an outside object, or an attribute typed outside the repo) are
  learned from the suite's call sites, with how often (R1's real misses: 17 of 18 unresolved
  calls go through one such attribute, 13 of them made elsewhere in the copy).
- ``couse_round`` (2026-11-23): a slot answered NONE gets one more short list, ranked by
  co-use with the members already picked (how many of the suite's tests call both), not by
  words; one more pick call (cold set replay: 8 more real reference members in the top 10).
- ``two_level``: a call routed to a branch gets a second route step, the page: the model
  sees the branch's best pages (class, chain, a few members) and picks one; that page's short
  list follows. Without it, a branch's short list spans all its places (too many in a large
  suite: the cold set's reverse slots had a median of 20,000 candidates).

``given`` (a diagnostic, ``eval.oracle_pages``, 2026-11-26): classes a person would name as the
page the ticket is about come first among the places, by their shortest chain from ``self``, or,
when none reaches them, as pages the test class creates itself.
"""

from __future__ import annotations

import random
from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field, replace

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
from ticket2test.suitemodel.build import ClassNode, MemberNode, SuiteModel
from ticket2test.suitemodel.query import Facts, Graph

NONE = "NONE"
MORE = "MORE"


# --- replies -----------------------------------------------------------------------------------


class RouteCall(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    place: str = Field(max_length=8)  # a place (G1..) or branch (B1..) label, or NONE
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
    choice: str = Field(max_length=8)  # a candidate label (a..), NONE, or MORE


class PickReply(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    picks: list[SlotPick] = Field(max_length=120)


class PageChoice(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    slot: str = Field(min_length=1, max_length=12)  # S2.1
    page: str = Field(max_length=8)  # a page label (p1..) or NONE


class PageReply(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    choices: list[PageChoice] = Field(max_length=120)


# --- places and short lists --------------------------------------------------------------------


@dataclass(frozen=True)
class Place:
    label: str  # G1..
    chain: str  # "self", "self.nav.rules"; for a made page, its class name
    cls: str  # the class qualname the chain reaches
    made: bool = False  # a page class no chain reaches: the test class creates it itself


@dataclass(frozen=True)
class Branch:
    label: str  # B1..
    title: str  # the chain prefix ("self.nav.reports"), or MADE_TITLE
    places: tuple[Place, ...]


MADE_TITLE = "pages the test class creates itself"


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
    ranked = _ranked(graph, _reach(graph, starts, roots, depth), text)[:cfg_max]
    return [Place(f"G{n}", chain, cls) for n, (chain, cls) in enumerate(ranked, 1)]


def _reach(graph: Graph, starts: list[str], roots: list[str], depth: int) -> dict[str, str]:
    """Every chain from ``self`` (or the roots) to the class it reaches; see ``places``."""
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
    return chains


def _ranked(graph: Graph, chains: dict[str, str], text: str) -> list[tuple[str, str]]:
    words = _words(text)

    def rank(item: tuple[str, str]) -> tuple[int, int, int, str]:
        chain, cls = item
        node = graph.classes.get(cls)
        name = node.name if node is not None else cls
        overlap = len(words & _words(f"{chain} {name}"))
        return (chain != "self", -overlap, chain.count("."), chain)

    return sorted(chains.items(), key=rank)


def branches(
    graph: Graph,
    chains: dict[str, str],
    shown: set[str],
    depth: int,
    made: bool,
    text: str,
    cap: int,
) -> list[Branch]:
    """The places not shown one by one, grouped by their first ``depth`` steps after ``self``
    (each branch holds all its places, shown ones too), plus, with ``made``, the page classes
    no chain reaches (``MADE_TITLE``). Ranked by the words their titles and classes share with
    ``text``, then by size; at most ``cap``."""
    groups: dict[str, list[Place]] = {}
    for chain, cls in chains.items():
        if chain == "self":
            continue
        steps = chain.split(".")
        groups.setdefault(".".join(steps[: depth + 1]), []).append(Place("", chain, cls))
    wanted = {
        prefix for prefix, members in groups.items() if any(p.chain not in shown for p in members)
    }
    out: list[tuple[str, tuple[Place, ...]]] = [
        (prefix, tuple(sorted(groups[prefix], key=lambda p: (p.chain.count("."), p.chain))))
        for prefix in wanted
    ]
    if made:
        reached = set(chains.values())
        lineage_reached = {b for c in reached for b in graph.lineage(c)}
        pages = sorted(
            q
            for q, node in graph.classes.items()
            if node.layer == "page" and q not in reached and q not in lineage_reached
        )
        if pages:
            out.append(
                (
                    MADE_TITLE,
                    tuple(Place("", graph.classes[q].name, q, made=True) for q in pages),
                )
            )
    words = _words(text)

    def rank(item: tuple[str, tuple[Place, ...]]) -> tuple[int, int, str]:
        title, members = item
        names = " ".join(graph.classes[p.cls].name for p in members if p.cls in graph.classes)
        return (-len(words & _words(f"{title} {names}")), -len(members), title)

    ranked = sorted(out, key=rank)[:cap]
    return [Branch(f"B{n}", title, members) for n, (title, members) in enumerate(ranked, 1)]


def short_list(graph: Graph, facts: Facts, cls: str, guess: str, text: str, k: int) -> list[str]:
    """Up to ``k`` member qualnames on ``cls``: the guessed name first when it exists, then by
    the words they share with the guess (weight 2) and the line (1, the docstring 0.5)."""
    place = Place("", "", cls)
    return [m for _, m in ranked_members(graph, facts, [place], guess, text)[:k]]


def ranked_members(
    graph: Graph,
    facts: Facts,
    on: list[Place],
    guess: str,
    text: str,
    weight: dict[str, float] | None = None,
) -> list[tuple[Place, str]]:
    """Every public member of the places ``on``, as (place, member qualname), best first: the
    guessed name, then the words shared with the guess (2), the line (1), the docstring (0.5);
    across several places, the place whose class name shares the line's words first (1)."""
    guess_words, text_words = _words(guess), _words(text)
    exact = guess.strip().removesuffix("()").rpartition(".")[2]
    found: list[tuple[float, str, str, Place, str]] = []
    for place in on:
        node = graph.classes.get(place.cls)
        place_words = _words(node.name if node is not None else place.cls)
        bonus = len((text_words | guess_words) & place_words) if len(on) > 1 else 0
        for name, member in _public(graph, place.cls).items():
            m = facts.members.get(member)
            doc = m.doc if m is not None else ""
            name_words = _words(name)
            s = (
                100.0 * (name == exact)
                + 2 * len(guess_words & name_words)
                + len(text_words & name_words)
                + 0.5 * len(text_words & _words(doc))
                + bonus
                + (weight or {}).get(member, 0.0)
            )
            found.append((-s, place.chain, name, place, member))
    found.sort(key=lambda x: (x[0], x[1].count("."), x[1], x[2]))
    return [(place, member) for _, _, _, place, member in found]


OUTSIDE = "outside"


def outside_members(
    model: SuiteModel, graph: Graph, facts: Facts, starts: list[str], min_uses: int
) -> dict[str, float]:
    """Members the suite calls that no repo class defines, learned from its call sites. Each
    unresolved call ``self.a.b.c`` is walked from the class ``self`` is (the edge's owner):
    - at a class that doesn't define the next step (a wrapper passing calls on to an outside
      object), the step is added to that class as a used member;
    - at an attribute that leads nowhere (its type is outside the repo, or unknown), with
      steps after it, the attribute gets a stand-in class holding the next step.
    Names used ``min_uses`` times or more; private ones left out. Changes ``graph`` and
    ``facts`` in place; returns a ranking weight per added member (0..1, by use in its class).
    ``starts`` is kept for the caller's record; every class the suite reaches gains members."""
    used: dict[str, Counter[str]] = defaultdict(Counter)
    stand_ins: dict[str, str] = {}  # stand-in qualname -> the attribute member it stands for
    for e in model.edges:
        if e.kind != "calls" or e.target or not e.chain.startswith("self.") or not e.owner:
            continue
        cur = e.owner
        steps = [x.removesuffix("()") for x in e.chain.split(".")[1:]]
        for n, name in enumerate(steps):
            members = _public(graph, cur)
            if name not in members:
                used[cur][name] += 1
                break
            nxt = graph.leads.get(members[name])
            if nxt:
                cur = sorted(nxt)[0]
                continue
            node = facts.members.get(members[name])
            if n + 1 < len(steps) and node is not None and node.kind == "field":
                stand = f"{OUTSIDE}.{members[name]}"
                stand_ins[stand] = members[name]
                used[stand][steps[n + 1]] += 1
            break
    weight: dict[str, float] = {}
    for cls, counts in sorted(used.items()):
        uses = {m: k for m, k in counts.items() if k >= min_uses and not m.startswith("_")}
        if not uses:
            continue
        if cls in stand_ins:
            attr = stand_ins[cls].rpartition(".")[2]
            graph.classes[cls] = ClassNode(
                cls, f"{attr} (a type outside the suite)", OUTSIDE, "", 0, "framework", (), ()
            )
            graph.leads[stand_ins[cls]] = {cls}
            graph.own[cls] = []
            how = f"called {{n}} times in the suite on self.{attr}"
        else:
            how = "not defined on this class: called {n} times in the suite through it"
        if cls not in graph.classes:
            continue
        top = max(uses.values())
        own = graph.own.setdefault(cls, [])
        for m, k in sorted(uses.items()):
            key = f"{cls}.{m}"
            if m in own or key in facts.members:
                continue
            own.append(m)
            facts.members[key] = MemberNode(cls, m, "method", 0, "", "", "", how.format(n=k))
            weight[key] = k / top
    return weight


def given_places(
    graph: Graph, chains: dict[str, str], given: list[str]
) -> list[tuple[str, str, bool]]:
    """(chain, class, made) for each given class the suite model knows: its shortest chain
    from ``self``, else its class name as a page the test class creates itself."""
    shortest: dict[str, str] = {}
    for chain, cls in sorted(chains.items(), key=lambda x: (x[0].count("."), x[0])):
        shortest.setdefault(cls, chain)
    out: list[tuple[str, str, bool]] = []
    for cls in dict.fromkeys(given):
        if cls in shortest:
            out.append((shortest[cls], cls, False))
        elif cls in graph.classes:
            out.append((graph.classes[cls].name, cls, True))
    return out


def ranked_pages(graph: Graph, on: list[Place], guess: str, text: str, k: int) -> list[Place]:
    """Up to ``k`` places of a branch, best first: a place with a member of the guessed name
    (3), the words its class name shares with the guess (2) and the line (1), the best
    member name's words shared with the guess (1), the chain's with the line (0.5)."""
    guess_words, text_words = _words(guess), _words(text)
    exact = guess.strip().removesuffix("()").rpartition(".")[2]
    scored: list[tuple[float, int, str, Place]] = []
    for place in on:
        node = graph.classes.get(place.cls)
        cls_words = _words(node.name if node is not None else place.cls)
        names = _public(graph, place.cls)
        best = max((len(guess_words & _words(n)) for n in names), default=0)
        score = (
            3.0 * (exact in names)
            + 2 * len(guess_words & cls_words)
            + len(text_words & cls_words)
            + best
            + 0.5 * len(text_words & _words(place.chain))
        )
        scored.append((-score, place.chain.count("."), place.chain, place))
    scored.sort(key=lambda x: x[:3])
    return [place for *_, place in scored[:k]]


# --- the result --------------------------------------------------------------------------------


@dataclass(frozen=True)
class Picked:
    line: str
    chain: str  # "self.nav.rules.open"; on a made page, "<ClassName>.<member>"
    member: str  # the defining member's qualname
    kind: str
    made: str = ""  # on a page the test class creates: how to create it ("RulesPage(driver)")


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
    given: list[str] = field(default_factory=list)  # eval.oracle_pages: the classes given first
    more: int = 0  # slots that asked for more candidates
    pages: list[dict[str, object]] = field(default_factory=list)  # the page step, per slot
    outside: int = 0  # members learned from the suite's call sites
    couse: int = 0  # slots answered NONE that got a list ranked by co-use
    couse_picked: int = 0  # picks from those lists
    soft_gaps: bool = False  # gaps say the picker found nothing, not "keep a placeholder"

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
            if p.made:
                out.append(
                    f"- {p.line}: `{p.chain}` ({how}) on a `{p.chain.split('.')[0]}` the test "
                    f"class creates itself, e.g. in its setup: `self.<name> = {p.made}`"
                )
            else:
                out.append(f"- {p.line}: `{p.chain}` ({how})")
        if self.gaps and self.soft_gaps:
            out.append(
                "The picker found no member for these. Use a member from the context when one "
                "does what the line needs (it must exist in the suite); otherwise write a NEEDS "
                "placeholder and list it in `missing`:"
            )
        elif self.gaps:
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
            "more": self.more,
            "pages": self.pages,
            "outside": self.outside,
            "couse": self.couse,
            "couse_picked": self.couse_picked,
            "shown": self.shown,
            "given": self.given,
        }


# --- the two calls -----------------------------------------------------------------------------


@dataclass(frozen=True)
class _Slot:
    label: str  # S2.1
    line: str
    place: Place  # for a branch: a stand-in with the branch's title as its chain
    guess: str
    ranked: tuple[tuple[Place, str], ...]  # every candidate, best first
    offset: int = 0  # where this round's candidates start (MORE moves it)
    k: int = 10
    tries: int = 0  # invalid answers so far
    more_used: int = 0
    branch: bool = False

    @property
    def candidates(self) -> tuple[tuple[Place, str], ...]:
        return self.ranked[self.offset : self.offset + self.k]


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


def _render_places(
    found: list[Place],
    graph: Graph,
    words: set[str],
    hints: int,
    groups: list[Branch] | None = None,
) -> str:
    rows = []
    for p in found:
        node = graph.classes.get(p.cls)
        names = sorted(_public(graph, p.cls), key=lambda n: (-len(words & _words(n)), n))[:hints]
        what = "created by the test class itself" if p.made else node.name if node else p.cls
        rows.append(f"{p.label}. {p.chain} ({what}): " + ", ".join(names))
    if groups:
        rows.append(
            "Branches (more places, grouped; choose a branch when the page a call needs is not "
            "listed above):"
        )
        for b in groups:
            names = [graph.classes[p.cls].name for p in b.places if p.cls in graph.classes]
            top = sorted(dict.fromkeys(names), key=lambda n: (-len(words & _words(n)), n))
            rows.append(f"{b.label}. {b.title} ({len(b.places)} places): " + ", ".join(top[:hints]))
    return "\n".join(rows)


def _render_slots(
    slots: list[_Slot], facts: Facts, rng: random.Random | None
) -> tuple[str, dict[str, dict[str, tuple[Place, str]]]]:
    """The slots as text, and per slot its labels -> (place, member qualname); a slot asked
    again after an invalid answer is shuffled with ``rng``."""
    text: list[str] = []
    labels: dict[str, dict[str, tuple[Place, str]]] = {}
    for s in slots:
        order = list(s.candidates)
        if rng is not None and s.tries:
            rng.shuffle(order)
        labels[s.label] = {chr(ord("a") + i): c for i, c in enumerate(order)}
        text.append(f"{s.label} (line {s.line}, on {s.place.chain}, looking for `{s.guess}`):")
        for lab, (place, member) in labels[s.label].items():
            where = f"on {place.chain}: " if s.branch else ""
            text.append(f"  {lab}. {where}{facts.describe(member)}")
        if not order:
            text.append("  (no members)")
    return "\n".join(text), labels


def _made(graph: Graph, facts: Facts, cls: str) -> str:
    """How a made page is created: ``ClassName(args)`` from its constructor's signature."""
    node = graph.classes.get(cls)
    name = node.name if node is not None else cls.rpartition(".")[2]
    for owner in graph.lineage(cls):
        init = facts.members.get(f"{owner}.__init__")
        if init is not None:
            args = init.signature.replace("(self, ", "(").replace("(self)", "()")
            return f"{name}{args or '()'}"
    return f"{name}()"


def pick_members(
    draft: TestCaseDraft,
    model: SuiteModel,
    settings: Settings,
    client: LLMClient,
    start: list[str],
    given: list[str] | None = None,
) -> PickerResult:
    """Route, short lists, pick, check, ask again; see the module docstring. ``start``: the
    classes the new test's ``self`` is (the area's base class, else the template's class);
    ``given``: class qualnames offered first (``eval.oracle_pages``)."""
    cfg = settings.generate.picker
    graph = Graph.of(model)
    facts = Facts.of(model, graph)
    result = PickerResult()
    lines = draft_lines(draft)
    line_text = dict(lines)
    all_text = " ".join([draft.intent, *line_text.values()])
    result.soft_gaps = cfg.soft_gaps
    starts = start_classes(model, graph, start)
    weight = (
        outside_members(model, graph, facts, starts, cfg.outside_min_uses)
        if cfg.outside_members
        else {}
    )
    result.outside = len(weight)
    chains = _reach(graph, starts, settings.index.chain_roots, cfg.max_depth)
    first = given_places(graph, chains, given or [])
    result.given = [cls for _, cls, _ in first]
    taken = {cls for _, cls, _ in first}
    rest = [(c, k) for c, k in _ranked(graph, chains, all_text) if k not in taken]
    ranked = [*first, *((c, k, False) for c, k in rest)][: max(cfg.max_places, len(first))]
    found = [Place(f"G{n}", chain, cls, made) for n, (chain, cls, made) in enumerate(ranked, 1)]
    by_label = {p.label: p for p in found}
    groups = (
        branches(
            graph,
            chains if cfg.branches else {},
            {p.chain for p in found},
            cfg.branch_depth,
            cfg.made_pages,
            all_text,
            cfg.max_branches,
        )
        if cfg.branches or cfg.made_pages
        else []
    )
    by_branch = {b.label: b for b in groups}

    route = load_prompt(
        cfg.route_branches_prompt if groups else cfg.route_prompt, settings.paths.prompts_dir
    )
    reply, calls = _ask(
        client,
        settings,
        route.system,
        route.render_user(
            intent=scrub_text(draft.intent),
            draft_lines=scrub_text("\n".join(f"{label}. {text}" for label, text in lines)),
            places=scrub_text(
                _render_places(found, graph, _words(all_text), cfg.place_hints, groups)
            )
            or "(none)",
        ),
        RouteReply,
    )
    result.llm_calls += calls
    assert isinstance(reply, RouteReply)

    slots: list[_Slot] = []

    def add_slot(label: str, line: str, guess: str, on: list[Place], where: Place) -> None:
        all_ranked = ranked_members(graph, facts, on, guess, line_text[line], weight)
        slot = _Slot(
            label, line, where, guess, tuple(all_ranked), k=cfg.short_list, branch=len(on) > 1
        )
        slots.append(slot)
        result.shown.append(
            {
                "slot": slot.label,
                "place": where.chain,
                "guess": guess,
                "list_size": len(all_ranked),
                "candidates": [m for _, m in slot.candidates],
                "on": [p.chain for p, _ in slot.candidates],
            }
        )

    to_branch: list[tuple[str, str, str, Branch]] = []  # (slot label, line, guess, branch)
    for rl in reply.lines:
        line = rl.line.strip().upper()
        if line not in line_text:
            result.invalid += 1
            continue
        if not rl.calls:
            result.no_call.append(line)
        for n, call in enumerate(rl.calls, 1):
            key = call.place.strip().upper()
            place = by_label.get(key)
            group = by_branch.get(key)
            if place is not None:
                add_slot(f"{line}.{n}", line, call.guess, [place], place)
            elif group is not None and cfg.two_level:
                to_branch.append((f"{line}.{n}", line, call.guess, group))
            elif group is not None:
                where = Place(key, group.title, "")
                add_slot(f"{line}.{n}", line, call.guess, list(group.places), where)
            else:
                if key != NONE:
                    result.invalid += 1
                result.gaps.append(Gap(line, "", call.guess))

    if to_branch:  # the second route step: the page within the branch
        offered: dict[str, dict[str, Place]] = {}
        rows: list[str] = []
        words = _words(all_text)
        for label, line, guess, group in to_branch:
            best = ranked_pages(
                graph, list(group.places), guess, line_text[line], cfg.branch_places
            )
            offered[label] = {f"p{i}": pl for i, pl in enumerate(best, 1)}
            rows.append(f"{label} (line {line}, in {group.title}, looking for `{guess}`):")
            for lab, pl in offered[label].items():
                cls_node = graph.classes.get(pl.cls)
                names = sorted(
                    _public(graph, pl.cls),
                    key=lambda n: (-len((words | _words(guess)) & _words(n)), n),
                )[: cfg.place_hints]
                reached = "created by the test class" if pl.made else pl.chain
                cls_name = cls_node.name if cls_node else pl.cls
                rows.append(f"  {lab}. {cls_name} ({reached}): " + ", ".join(names))
        page_prompt = load_prompt(cfg.page_prompt, settings.paths.prompts_dir)
        answer, calls = _ask(
            client,
            settings,
            page_prompt.system,
            page_prompt.render_user(
                intent=scrub_text(draft.intent),
                draft_lines=scrub_text("\n".join(f"{lab}. {t}" for lab, t in lines)),
                pages=scrub_text("\n".join(rows)),
            ),
            PageReply,
        )
        result.llm_calls += calls
        assert isinstance(answer, PageReply)
        page_of = {c.slot.strip().upper(): c.page.strip().lower() for c in answer.choices}
        for label, line, guess, group in to_branch:
            page = offered[label].get(page_of.get(label.upper(), ""))
            result.pages.append(
                {
                    "slot": label,
                    "branch": group.title,
                    "offered": [pl.cls for pl in offered[label].values()],
                    "chosen": page.cls if page is not None else "",
                }
            )
            if page is None:
                if page_of.get(label.upper(), NONE.lower()) != NONE.lower():
                    result.invalid += 1
                result.gaps.append(Gap(line, group.title, guess))
            else:
                add_slot(label, line, guess, [page], page)

    pick = load_prompt(
        cfg.pick_more_prompt if cfg.more_rounds else cfg.pick_prompt, settings.paths.prompts_dir
    )
    pending = [s for s in slots if s.candidates]
    for s in slots:
        if not s.candidates:
            result.gaps.append(Gap(s.line, s.place.chain, s.guess))
    rng = random.Random(settings.llm.seed or 0)
    answered_none: list[_Slot] = []
    for _ in range(1 + cfg.max_reasks + cfg.more_rounds):
        if not pending:
            break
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
            chosen = labels[s.label].get((choice or "").lower())
            word = (choice or "").upper()
            if word == NONE:
                result.gaps.append(Gap(s.line, s.place.chain, s.guess))
                answered_none.append(s)
            elif word == MORE and cfg.more_rounds:
                nxt = s.offset + s.k
                if s.more_used < cfg.more_rounds and nxt < len(s.ranked):
                    result.more += 1
                    moved = replace(s, offset=nxt, more_used=s.more_used + 1, tries=0)
                    retry.append(moved)
                    result.shown.append(
                        {
                            "slot": s.label,
                            "place": s.place.chain,
                            "guess": s.guess,
                            "list_size": len(s.ranked),
                            "candidates": [m for _, m in moved.candidates],
                            "on": [p.chain for p, _ in moved.candidates],
                        }
                    )
                else:
                    result.gaps.append(Gap(s.line, s.place.chain, s.guess))
            elif chosen is None:
                result.invalid += choice is not None
                if s.tries < cfg.max_reasks:
                    result.reasked += 1
                    retry.append(replace(s, tries=s.tries + 1))
                else:
                    result.gaps.append(Gap(s.line, s.place.chain, s.guess))
            else:
                at, member = chosen
                name = member.rpartition(".")[2]
                node = facts.members.get(member)
                kind = node.kind if node else ""
                if at.made:
                    result.picked.append(
                        Picked(
                            s.line, f"{at.chain}.{name}", member, kind, _made(graph, facts, at.cls)
                        )
                    )
                else:
                    result.picked.append(Picked(s.line, f"{at.chain}.{name}", member, kind))
        pending = retry
    for s in pending:  # no valid answer within the budget
        result.gaps.append(Gap(s.line, s.place.chain, s.guess))
    if cfg.couse_round and answered_none and result.picked:
        _couse_round(model, graph, facts, settings, client, draft, lines, answered_none, result)
    order = {label: n for n, (label, _) in enumerate(lines)}
    result.picked.sort(key=lambda p: order.get(p.line, 99))
    result.gaps.sort(key=lambda g: order.get(g.line, 99))
    return result


def couse_ranked(
    model: SuiteModel,
    slot_ranked: tuple[tuple[Place, str], ...],
    shown: set[str],
    picked: set[str],
    k: int,
) -> tuple[tuple[Place, str], ...]:
    """Up to ``k`` of a slot's candidates not yet shown, ranked by co-use: how many of the
    suite's tests call the candidate and also call one of the members already picked (from
    the model's resolved test call sites). Candidates no such test calls are left out."""
    users: dict[str, set[str]] = defaultdict(set)
    for e in model.edges:
        if e.kind == "calls" and e.source_kind == "test" and e.target:
            users[e.target].add(e.source)
    with_picks = set().union(*(users.get(m, set()) for m in picked)) if picked else set()
    scored = [
        (len(users.get(member, set()) & with_picks), n, (place, member))
        for n, (place, member) in enumerate(slot_ranked)
        if member not in shown
    ]
    scored = [x for x in scored if x[0] > 0]
    scored.sort(key=lambda x: (-x[0], x[1]))
    return tuple(c for _, _, c in scored[:k])


def _couse_round(
    model: SuiteModel,
    graph: Graph,
    facts: Facts,
    settings: Settings,
    client: LLMClient,
    draft: TestCaseDraft,
    lines: list[tuple[str, str]],
    answered_none: list[_Slot],
    result: PickerResult,
) -> None:
    """One more pick for the slots answered NONE: a new short list ranked by co-use with the
    members already picked (the suite's tests that call those also call these), not words."""
    picked = {p.member for p in result.picked}
    again: list[_Slot] = []
    for s in answered_none:
        ranked = couse_ranked(model, s.ranked, {m for _, m in s.candidates}, picked, s.k)
        if ranked:
            again.append(replace(s, ranked=ranked, offset=0, tries=0))
            result.shown.append(
                {
                    "slot": s.label,
                    "place": s.place.chain,
                    "guess": s.guess,
                    "list_size": len(s.ranked),
                    "candidates": [m for _, m in ranked],
                    "on": [p.chain for p, _ in ranked],
                    "round": "couse",
                }
            )
    if not again:
        return
    result.couse += len(again)
    cfg = settings.generate.picker
    pick = load_prompt(cfg.pick_prompt, settings.paths.prompts_dir)
    text, labels = _render_slots(again, facts, None)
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
    choices = {p.slot.strip().upper(): p.choice.strip().lower() for p in answer.picks}
    for s in again:
        chosen = labels[s.label].get(choices.get(s.label.upper(), ""))
        if chosen is None:
            continue
        at, member = chosen
        gap = Gap(s.line, s.place.chain, s.guess)
        if gap in result.gaps:
            result.gaps.remove(gap)
        node = facts.members.get(member)
        made = _made(graph, facts, at.cls) if at.made else ""
        name = member.rpartition(".")[2]
        result.picked.append(
            Picked(s.line, f"{at.chain}.{name}", member, node.kind if node else "", made)
        )
        result.couse_picked += 1


def picker_starts(
    draft: TestCaseDraft, model: SuiteModel, template_chunk_id: str | None
) -> list[str]:
    """Where the new test's ``self`` starts: the draft's area's base class when it has one,
    and the template's class."""
    out = [draft.area.base_class] if draft.area is not None and draft.area.base_class else []
    if template_chunk_id:
        out += [t.class_qualname for t in model.tests if t.id == template_chunk_id][:1]
    return [s for s in out if s]
