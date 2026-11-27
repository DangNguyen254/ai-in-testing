"""Command-line entry point: one subcommand per pipeline stage."""

from __future__ import annotations

import warnings
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Annotated, Any

import typer

from ticket2test import __version__
from ticket2test.config import Settings, load_settings

# The tool parses the target suite's code with its own (newer) Python, which warns about things
# the suite's Python accepts, e.g. "\d" in a plain string. Those warnings are about the suite,
# not this tool, and would flood the output of index and check-suite.
warnings.filterwarnings("ignore", category=SyntaxWarning)

app = typer.Typer(
    name="ticket2test",
    help="Turn a ticket into draft test cases and runnable test code for QE review.",
    no_args_is_help=True,
    add_completion=False,
)


@dataclass
class AppState:
    settings: Settings
    debug_log: bool


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"ticket2test {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    ctx: typer.Context,
    config: Annotated[
        Path | None,
        typer.Option(help="Path to config YAML (default: ./config.yaml or $T2T_CONFIG)."),
    ] = None,
    debug_log: Annotated[
        bool,
        typer.Option(
            "--debug-log",
            help="Write full prompts/responses to the git-ignored debug log dir. Off by default.",
        ),
    ] = False,
    version: Annotated[
        bool,
        typer.Option("--version", callback=_version_callback, is_eager=True, help="Show version."),
    ] = False,
) -> None:
    try:
        settings = load_settings(config)
    except FileNotFoundError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=2) from exc
    ctx.obj = AppState(settings=settings, debug_log=debug_log)


@app.command()
def normalize(
    ctx: typer.Context,
    ref: Annotated[
        str,
        typer.Argument(
            help="GitHub 'owner/repo#123' or issue URL; a Jira key with --jira-export; "
            "a ticket key or .md file with --paste."
        ),
    ],
    jira_export: Annotated[
        Path | None,
        typer.Option(help="Read the Jira issue REF from this exported JSON file (no network)."),
    ] = None,
    paste: Annotated[
        Path | None,
        typer.Option(help="Read REF from a pasted ticket file: <PASTE>/<REF>.md (no network)."),
    ] = None,
    out: Annotated[
        Path | None,
        typer.Option(help="Output JSON path (default: <output_dir>/tickets/<id>.json)."),
    ] = None,
    raw_out: Annotated[
        Path | None,
        typer.Option(help="Also save the raw source payload here (useful for fixtures)."),
    ] = None,
) -> None:
    """Fetch a ticket and normalize it into a Ticket."""
    # Imported here so `--help` stays fast and adapters load only when needed.
    from ticket2test.adapters.tickets.base import TicketSource, TicketSourceError
    from ticket2test.adapters.tickets.github import GitHubIssueSource, is_github_ref
    from ticket2test.adapters.tickets.jira import JiraExportSource
    from ticket2test.adapters.tickets.paste import PastedTicketSource
    from ticket2test.normalize import NormalizationError
    from ticket2test.normalize import normalize as normalize_ticket

    state: AppState = ctx.obj
    source: TicketSource
    if paste is not None:
        source = PastedTicketSource(paste, state.settings.normalize.max_attachment_chars)
    elif jira_export is not None:
        source = JiraExportSource(jira_export)
    elif is_github_ref(ref):
        source = GitHubIssueSource(state.settings.tickets.github)
    elif state.settings.paths.tickets_dir is not None:  # a pasted ticket, by its id
        source = PastedTicketSource(
            state.settings.paths.tickets_dir, state.settings.normalize.max_attachment_chars
        )
    else:
        typer.echo(
            f"Error: {ref!r} is not a GitHub issue reference. "
            "For Jira, pass the issue key with --jira-export FILE, "
            "or a pasted ticket with --paste DIR.",
            err=True,
        )
        raise typer.Exit(code=2)

    try:
        raw = source.fetch(ref)
        ticket = normalize_ticket(raw, state.settings)
    except (TicketSourceError, NormalizationError) as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    if raw_out is not None:
        raw_out.parent.mkdir(parents=True, exist_ok=True)
        raw_out.write_text(raw.model_dump_json(indent=2), encoding="utf-8")

    target = out or state.settings.paths.output_dir / "tickets" / f"{_safe_name(ticket.id)}.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(ticket.model_dump_json(indent=2), encoding="utf-8")
    typer.echo(f"Wrote {target}")


@app.command(name="new-ticket")
def new_ticket(
    ctx: typer.Context,
    key: Annotated[str, typer.Argument(help="The ticket id, e.g. TEST-095.")],
    folder: Annotated[
        Path | None,
        typer.Option(
            "--dir",
            help="Where pasted tickets are kept: a private folder, never the repo "
            "(default: paths.tickets_dir).",
        ),
    ] = None,
) -> None:
    """Write an empty pasted-ticket file to fill in by hand (then `run KEY`)."""
    from ticket2test.adapters.tickets.paste import TEMPLATE

    state: AppState = ctx.obj
    folder = folder or state.settings.paths.tickets_dir
    if folder is None:
        typer.echo("Error: give --dir or set paths.tickets_dir in the config.", err=True)
        raise typer.Exit(code=2)
    target = folder / f"{_safe_name(key)}.md"
    if target.exists():
        typer.echo(f"Error: {target} already exists", err=True)
        raise typer.Exit(code=1)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(TEMPLATE.format(key=key), encoding="utf-8")
    typer.echo(f"Wrote {target}")


def _without_tests(state: AppState, repo: Path, hide: list[str], stem: str) -> Path:
    """A copy of the repo without these tests (and their data entries), in the cache: what the
    eval's leave-one-out does. The repo itself is only read."""
    from ticket2test.eval.generation import hidden_tests, hide_files, leave_one_out_repo
    from ticket2test.index.indexer import update_index

    settings = state.settings
    index, _, _ = update_index(repo, settings)
    files = [h for h in hide if h.strip().endswith(".py") and "::" not in h]
    try:
        ids = hidden_tests(hide, index)
    except ValueError as exc:
        typer.echo(f"Error: {exc} (--hide)", err=True)
        raise typer.Exit(code=2) from exc
    dest = settings.paths.cache_dir / "run-hidden" / stem
    shown = f"{len(ids)} test(s)" + (f" and {len(files)} file(s)" if files else "")
    typer.echo(f"Hiding {shown}: working on a copy of the repo in {dest}")
    copy = leave_one_out_repo(repo, index, ids, settings, dest, only_indexed=True)
    hide_files(copy, files, index, settings)  # the whole file goes, with its data file(s)
    return copy


def _write_new_parts(folder: Path, generated: Any, settings: Any) -> list[Path]:
    """For reading a patch: only the new test methods (new_tests.py, decorators included, class
    indent removed) and their data entries (new_entries.json), next to the whole patched files."""
    import ast
    import json
    import textwrap

    new = {i.split("[", 1)[0] for i in generated.new_test_ids}
    try:
        tree = ast.parse(generated.code)
    except SyntaxError:
        return []
    lines = generated.code.splitlines()
    pieces = []
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name in new:
            first = min([node.lineno, *(d.lineno for d in node.decorator_list)])
            pieces.append(textwrap.dedent("\n".join(lines[first - 1 : node.end_lineno])))
    written: list[Path] = []
    if pieces:
        path = folder / "new_tests.py"
        path.write_text("\n\n\n".join(pieces) + "\n", encoding="utf-8", newline="\n")
        written.append(path)
    id_field = settings.data.id_field
    entries = [
        e for e in generated.data_entries if str(e.get(id_field, "")).split("[", 1)[0] in new
    ]
    if entries:
        path = folder / "new_entries.json"
        path.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        written.append(path)
    return written


def _repo(state: AppState, given: Path | None) -> Path:
    """The target repo: the argument, else ``paths.repo``; an existing folder either way."""
    repo = given or state.settings.paths.repo
    if repo is None:
        typer.echo("Error: give the repo path or set paths.repo in the config.", err=True)
        raise typer.Exit(code=2)
    if not repo.is_dir():
        typer.echo(f"Error: not a directory: {repo}", err=True)
        raise typer.Exit(code=2)
    return repo


def _safe_name(ticket_id: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in ticket_id)


@app.command()
def run(
    ctx: typer.Context,
    key: Annotated[str, typer.Argument(help="The ticket id, e.g. TEST-095.")],
    paste: Annotated[
        Path | None,
        typer.Option(
            help="Read the ticket from <PASTE>/<KEY>.md, pasted by hand "
            "(default: paths.tickets_dir)."
        ),
    ] = None,
    jira_export: Annotated[
        Path | None, typer.Option(help="Read the ticket from this exported Jira JSON file.")
    ] = None,
    proceed: Annotated[
        bool,
        typer.Option(
            "--continue", help="After reviewing the draft: retrieve, generate and validate."
        ),
    ] = False,
    repo: Annotated[
        Path | None, typer.Option(help="Target repo (default: paths.repo in the config).")
    ] = None,
    hide: Annotated[
        list[str] | None,
        typer.Option(
            help="With --continue: a test the tool must not see (pytest id path::Class::test, "
            "or the method name), or a whole test file (its path in the repo, ending in .py: "
            "the file and its data go); repeatable. Works on a copy; the repo is never changed."
        ),
    ] = None,
    coverage_check: Annotated[
        bool | None,
        typer.Option(
            "--coverage-check/--no-coverage-check",
            help="With --continue: ask the model first whether an existing test already covers "
            "the draft (default: generate.reuse.coverage_check, off).",
        ),
    ] = None,
) -> None:
    """One ticket end to end, in two halves with a review between them.

    First: normalize the ticket and write its draft, then stop so a person can read the draft.
    Then, with --continue: retrieve, generate (validators and repair included) and write the
    test. Each half calls the same steps as the separate commands.
    """
    from ticket2test.models import DraftResult

    state: AppState = ctx.obj
    out = state.settings.paths.output_dir
    stem = _safe_name(key)
    ticket_path = out / "tickets" / f"{stem}.json"
    drafts_path = out / "drafts" / f"{stem}.drafts.json"

    if not proceed:
        if paste is None and jira_export is None:
            paste = state.settings.paths.tickets_dir
        if paste is None and jira_export is None:
            typer.echo(
                "Error: say where the ticket is: --paste DIR, --jira-export FILE, "
                "or set paths.tickets_dir in the config.",
                err=True,
            )
            raise typer.Exit(code=2)
        normalize(ctx, ref=key, jira_export=jira_export, paste=paste, out=None, raw_out=None)
        if not ticket_path.is_file():
            typer.echo(
                f"Error: the ticket's id isn't {key!r}: its first line names another key.",
                err=True,
            )
            raise typer.Exit(code=1)
        draft(ctx, ticket_file=ticket_path, out=None)
        drafts = DraftResult.model_validate_json(drafts_path.read_text(encoding="utf-8"))
        if drafts.status != "ok":
            typer.echo("Stopped: the ticket doesn't say enough. See the questions above.")
            return
        typer.echo(
            f"\nReview {drafts_path.parent / f'{stem}.drafts.md'}, then run:\n"
            f"  ticket2test run {key} --continue"
        )
        return

    repo_root = repo or state.settings.paths.repo
    if repo_root is None:
        typer.echo("Error: give --repo or set paths.repo in the config.", err=True)
        raise typer.Exit(code=2)
    if not drafts_path.is_file() or not ticket_path.is_file():
        typer.echo(
            f"Error: no draft for {key} yet: run `ticket2test run {key} --paste DIR`.", err=True
        )
        raise typer.Exit(code=2)
    drafts = DraftResult.model_validate_json(drafts_path.read_text(encoding="utf-8"))
    if drafts.status != "ok":
        typer.echo(f"Error: {key} has no draft to generate from ({drafts.status}).", err=True)
        raise typer.Exit(code=2)
    if hide:  # e.g. the test a person already wrote for this ticket, to compare with
        repo_root = _without_tests(state, repo_root, hide, stem)
    retrieve(
        ctx, ticket_file=ticket_path, repo=repo_root, draft=drafts_path, no_llm=False, out=None
    )
    retrieval_path = out / "retrieval" / f"{stem}.retrieval.json"
    generate(
        ctx,
        draft_file=drafts_path,
        retrieval_file=retrieval_path,
        draft_id=None,
        conventions=None,
        out=None,
        reuse_as="auto",
        coverage_check=coverage_check,
    )


@app.command()
def draft(
    ctx: typer.Context,
    ticket_file: Annotated[Path, typer.Argument(help="Normalized ticket JSON (from `normalize`).")],
    out: Annotated[
        Path | None,
        typer.Option(help="Output directory (default: <output_dir>/drafts)."),
    ] = None,
) -> None:
    """Generate structured test-case drafts (JSON + Markdown) from a Ticket."""
    from pydantic import ValidationError

    from ticket2test.draft import generate_drafts, render_markdown
    from ticket2test.llm.base import LLMError
    from ticket2test.llm.factory import create_llm_client, model_name
    from ticket2test.models import Ticket
    from ticket2test.prompts import PromptError

    state: AppState = ctx.obj
    settings = state.settings
    try:
        ticket = Ticket.model_validate_json(ticket_file.read_text(encoding="utf-8"))
    except (OSError, ValidationError) as exc:
        typer.echo(f"Error: cannot read ticket {ticket_file}: {exc}", err=True)
        raise typer.Exit(code=2) from exc

    try:
        client = create_llm_client(settings, debug_log=state.debug_log)
        result = generate_drafts(
            ticket, client, settings, provider=settings.llm.provider, model=model_name(settings)
        )
    except PromptError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=2) from exc
    except LLMError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    target_dir = out or settings.paths.output_dir / "drafts"
    target_dir.mkdir(parents=True, exist_ok=True)
    stem = _safe_name(ticket.id)
    json_path = target_dir / f"{stem}.drafts.json"
    md_path = target_dir / f"{stem}.drafts.md"
    json_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")
    md_path.write_text(render_markdown(result, ticket), encoding="utf-8")
    summary = (
        f"{len(result.drafts)} draft(s)"
        if result.status == "ok"
        else f"insufficient info: {', '.join(result.missing_info)}"
    )
    typer.echo(f"{ticket.id}: {summary}\nWrote {json_path}\nWrote {md_path}")


@app.command()
def index(
    ctx: typer.Context,
    repo_path: Annotated[
        Path | None,
        typer.Argument(help="Target repo to index (read-only; default: paths.repo)."),
    ] = None,
    force: Annotated[
        bool, typer.Option("--force", help="Rebuild from scratch instead of reusing the cache.")
    ] = False,
) -> None:
    """Index a target repo: chunks, symbol catalog, BM25 search tokens."""
    from ticket2test.index.indexer import update_index

    state: AppState = ctx.obj
    repo_path = _repo(state, repo_path)
    _, stats, path = update_index(repo_path, state.settings, force=force)
    kinds = ", ".join(f"{n} {k}" for k, n in sorted(stats.chunks_by_kind.items()))
    typer.echo(
        f"Indexed {repo_path}: {stats.files} files ({stats.parsed} parsed, {stats.reused} reused, "
        f"{len(stats.skipped)} skipped) in {stats.seconds:.1f}s\n"
        f"Chunks: {kinds or 'none'}\n"
        f"Symbols: {stats.symbols}, page-object chains: {stats.chains}"
        + (" (cut at index.max_chain_entries)" if stats.chains_truncated else "")
        + "\n"
        f"Saved {path}"
    )
    for skipped in stats.skipped[:10]:
        typer.echo(f"  skipped: {skipped.reason}")
    if len(stats.skipped) > 10:
        typer.echo(f"  ... and {len(stats.skipped) - 10} more")
    unkeyed = sorted(stats.unkeyed.items())
    for data_path, count in unkeyed[:10]:
        typer.echo(f"  data file {data_path}: {count} entries without a unique id")
    if len(unkeyed) > 10:
        typer.echo(f"  ... and {len(unkeyed) - 10} more data files")


@app.command(name="suite-model")
def suite_model(
    ctx: typer.Context,
    repo_path: Annotated[
        Path | None,
        typer.Argument(help="Target repo (read-only; default: paths.repo)."),
    ] = None,
) -> None:
    """Build the suite model (nodes, facts and resolved edges) into SQLite next to the index,
    and print counts only (no names): members by kind, call and write sites by outcome."""
    from ticket2test.index.indexer import index_dir, update_index
    from ticket2test.suitemodel.build import build_suite_model, measures
    from ticket2test.suitemodel.query import example_measures, navigation_measures
    from ticket2test.suitemodel.store import save_model

    state: AppState = ctx.obj
    repo_path = _repo(state, repo_path)
    index = update_index(repo_path, state.settings)[0]
    if index is None:
        raise typer.Exit(code=1)
    model = build_suite_model(index, state.settings)
    path = save_model(model, index_dir(repo_path, state.settings) / "suite.sqlite")
    for name, counts in measures(model).items():
        typer.echo(f"{name}: " + ", ".join(f"{k} {n}" for k, n in sorted(counts.items())))
    nav = navigation_measures(model, state.settings.index.chain_roots)
    typer.echo("navigation: " + ", ".join(f"{k} {n}" for k, n in nav.items()))
    examples = example_measures(model)
    typer.echo("examples: " + ", ".join(f"{k} {n}" for k, n in examples.items()))
    typer.echo(f"Saved {path}")


@app.command(name="map")
def map_(
    ctx: typer.Context,
    repo_path: Annotated[
        Path | None,
        typer.Argument(help="Target repo to map (read-only; default: paths.repo)."),
    ] = None,
    out: Annotated[
        Path | None,
        typer.Option(help="Output directory (default: <output_dir>/map/<repo folder name>)."),
    ] = None,
) -> None:
    """Build the suite map: per-area summaries from the index (code only, no LLM)."""
    from ticket2test.index.indexer import update_index
    from ticket2test.suitemap import build_map, load_map, write_map

    state: AppState = ctx.obj
    settings = state.settings
    repo_path = _repo(state, repo_path)
    index, _, _ = update_index(repo_path, settings)
    folder = out or settings.paths.output_dir / "map" / _safe_name(repo_path.resolve().name)
    suite_map = build_map(index, settings, previous=load_map(folder))
    written = write_map(suite_map, folder, settings.map.max_coverage_listed)
    o = suite_map.overview
    changed = suite_map.changed_areas
    typer.echo(
        f"Mapped {repo_path}: {len(suite_map.areas)} area(s), {o.tests} tests, "
        f"{o.data_entries} data entries, {len(suite_map.coverage)} unreferenced test-side item(s)"
        + ("" if changed is None else f"; changed areas: {', '.join(changed) or 'none'}")
        + f"\nWrote {len(written)} file(s) to {folder}"
    )


@app.command()
def guides(
    ctx: typer.Context,
    repo_path: Annotated[
        Path | None, typer.Argument(help="Target repo (read-only; default: paths.repo).")
    ] = None,
    estimate: Annotated[
        bool, typer.Option("--estimate", help="Show tokens and worst-case cost; no LLM calls.")
    ] = False,
    budget: Annotated[
        float | None,
        typer.Option(help="USD for this run (default and maximum: guides.max_budget_usd)."),
    ] = None,
    force: Annotated[
        bool, typer.Option("--force", help="Rebuild guides that are up to date.")
    ] = False,
    area: Annotated[
        list[str] | None, typer.Option("--area", help="Only these areas (repeatable).")
    ] = None,
    out: Annotated[
        Path | None,
        typer.Option(help="Guides directory (default: <output_dir>/guides/<repo folder name>)."),
    ] = None,
) -> None:
    """Write area guides with the `guide` step's model, one call per area, within a budget."""
    from datetime import UTC, datetime

    from ticket2test.guides import BudgetError, guides_dir, run_guides
    from ticket2test.guides.render import render_run
    from ticket2test.index.indexer import update_index
    from ticket2test.llm.base import LLMError
    from ticket2test.llm.factory import create_llm_client
    from ticket2test.prompts import PromptError
    from ticket2test.suitemap import build_map

    state: AppState = ctx.obj
    settings = state.settings
    repo_path = _repo(state, repo_path)
    index, _, _ = update_index(repo_path, settings)
    suite_map = build_map(index, settings)
    folder = out or guides_dir(repo_path, settings)
    try:
        client = None if estimate else create_llm_client(settings, debug_log=state.debug_log)
        run = run_guides(
            suite_map, index, settings, client, folder,
            budget_usd=budget, estimate_only=estimate, force=force, areas=area,
        )  # fmt: skip
    except (BudgetError, PromptError) as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=2) from exc
    except LLMError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    runs = folder / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    stem = f"{'estimate' if estimate else 'run'}-{datetime.now(UTC):%Y%m%dT%H%M%S}"
    markdown = render_run(run)
    (runs / f"{stem}.json").write_text(run.model_dump_json(indent=2), encoding="utf-8")
    (runs / f"{stem}.md").write_text(markdown, encoding="utf-8")
    typer.echo(markdown)
    typer.echo(f"Wrote {runs / stem}.json and .md")


@app.command()
def rules(
    ctx: typer.Context,
    repo_path: Annotated[
        Path | None, typer.Argument(help="Target repo (read-only; default: paths.repo).")
    ] = None,
    estimate: Annotated[
        bool, typer.Option("--estimate", help="Show tokens and worst-case cost; no LLM calls.")
    ] = False,
    budget: Annotated[
        float | None,
        typer.Option(help="USD for this run (default and maximum: guides.max_budget_usd)."),
    ] = None,
    force: Annotated[
        bool, typer.Option("--force", help="Rebuild rules that are up to date.")
    ] = False,
    area: Annotated[
        list[str] | None, typer.Option("--area", help="Only these areas (repeatable).")
    ] = None,
    areas_of: Annotated[
        Path | None,
        typer.Option(help="Only the areas holding this pair set's reference tests."),
    ] = None,
    leave_out: Annotated[
        Path | None,
        typer.Option(help="Cut this pair set's linked and hidden tests from the material."),
    ] = None,
    out: Annotated[
        Path | None, typer.Option(help="Rules directory (default: <guides folder>/rules).")
    ] = None,
) -> None:
    """Write area rules (`guide_v4`, meaning only) with the `guide` step's model, one call per
    area, within the guides budget (P20 Track B)."""
    from datetime import UTC, datetime
    from pathlib import PurePosixPath

    from ticket2test.eval.generation import hidden_tests
    from ticket2test.eval.pairs import load_pair_set
    from ticket2test.eval.retrieval import manifest_test_to_chunk_id
    from ticket2test.guides import BudgetError
    from ticket2test.guides.render import render_run
    from ticket2test.guides.rules import rules_dir, run_rules, without
    from ticket2test.index.indexer import update_index
    from ticket2test.llm.base import LLMError
    from ticket2test.llm.factory import create_llm_client
    from ticket2test.prompts import PromptError
    from ticket2test.scout.rules import areas_for
    from ticket2test.suitemap import build_map

    state: AppState = ctx.obj
    settings = state.settings
    repo_path = _repo(state, repo_path)
    index, _, _ = update_index(repo_path, settings)
    left: set[str] = set()
    if leave_out is not None:
        for pair in load_pair_set(leave_out).pairs:
            left |= {manifest_test_to_chunk_id(t) for t in pair.tests}
            left |= hidden_tests(pair.hide, index)
    wanted = list(area) if area else None
    if areas_of is not None:
        chunks = {c.id: c for c in index.chunks}
        folders = [
            str(PurePosixPath(chunks[i].file_path).parent)
            for pair in load_pair_set(areas_of).pairs
            for i in (manifest_test_to_chunk_id(t) for t in pair.tests)
            if i in chunks
        ]
        found = areas_for(folders, build_map(without(index, left), settings))
        wanted = sorted(set(wanted or []) | set(found))
    folder = out or rules_dir(repo_path, settings)
    try:
        client = None if estimate else create_llm_client(settings, debug_log=state.debug_log)
        run = run_rules(
            index, settings, client, folder, budget_usd=budget, estimate_only=estimate,
            force=force, areas=wanted, left_out=left,
        )  # fmt: skip
    except (BudgetError, PromptError) as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=2) from exc
    except LLMError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    runs = folder / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    stem = f"{'estimate' if estimate else 'run'}-{datetime.now(UTC):%Y%m%dT%H%M%S}"
    markdown = render_run(run)
    (runs / f"{stem}.json").write_text(run.model_dump_json(indent=2), encoding="utf-8")
    (runs / f"{stem}.md").write_text(markdown, encoding="utf-8")
    typer.echo(markdown)
    typer.echo(f"Left out {len(left)} test(s); areas {len(wanted) if wanted else 'all'}")
    typer.echo(f"Wrote {runs / stem}.json and .md")


@app.command()
def search(
    ctx: typer.Context,
    query: Annotated[str, typer.Argument(help="Words or identifiers to search for.")],
    repo: Annotated[Path, typer.Option(help="Repo that was indexed with `index`.")] = Path("."),
    top_k: Annotated[int | None, typer.Option(help="Results (default: retrieval.top_k).")] = None,
    kind: Annotated[
        list[str] | None,
        typer.Option(help="Only these chunk kinds: test, function, class, page_object."),
    ] = None,
) -> None:
    """Search an indexed repo (BM25 over chunks)."""
    from ticket2test.index.indexer import index_dir, load_index

    state: AppState = ctx.obj
    allowed = {"test", "function", "class", "page_object"}
    unknown = set(kind or []) - allowed
    if unknown:
        typer.echo(f"Error: unknown kind(s): {', '.join(sorted(unknown))}", err=True)
        raise typer.Exit(code=2)
    data = load_index(index_dir(repo, state.settings), state.settings)
    if data is None:
        typer.echo(f"Error: no index for {repo}. Run `ticket2test index {repo}` first.", err=True)
        raise typer.Exit(code=1)
    hits = data.search_index().search(
        query,
        top_k=top_k or state.settings.retrieval.top_k,
        kinds=kind or None,  # type: ignore[arg-type]
    )
    if not hits:
        typer.echo("No results.")
        return
    for rank, hit in enumerate(hits, start=1):
        c = hit.chunk
        where = f"{c.file_path}:{c.start_line}"
        typer.echo(f"{rank:>2}. {hit.score:6.2f}  {c.kind:<11} {c.qualname}  ({where})")


@app.command()
def retrieve(
    ctx: typer.Context,
    ticket_file: Annotated[Path, typer.Argument(help="Normalized ticket JSON (from `normalize`).")],
    repo: Annotated[Path, typer.Option(help="Target repo (indexed on demand, read-only).")],
    draft: Annotated[
        Path | None,
        typer.Option(help="Drafts JSON (from `draft`); the primary draft refines the query."),
    ] = None,
    no_llm: Annotated[
        bool, typer.Option("--no-llm", help="Deterministic only: no query rewrite or follow-ups.")
    ] = False,
    out: Annotated[
        Path | None,
        typer.Option(help="Output JSON (default: <output_dir>/retrieval/<id>.retrieval.json)."),
    ] = None,
) -> None:
    """Retrieve relevant code, similar tests, and JSON-entry templates for a ticket."""
    from pydantic import ValidationError

    from ticket2test.index.indexer import update_index
    from ticket2test.llm.base import LLMError
    from ticket2test.llm.factory import create_llm_client
    from ticket2test.models import DraftResult, Ticket
    from ticket2test.prompts import PromptError
    from ticket2test.retrieve.pipeline import retrieve as run_retrieval

    state: AppState = ctx.obj
    settings = state.settings
    try:
        ticket = Ticket.model_validate_json(ticket_file.read_text(encoding="utf-8"))
        primary = None
        if draft is not None:
            drafts = DraftResult.model_validate_json(draft.read_text(encoding="utf-8"))
            primary = next((d for d in drafts.drafts if d.kind == "primary"), None)
    except (OSError, ValidationError) as exc:
        typer.echo(f"Error: cannot read input: {exc}", err=True)
        raise typer.Exit(code=2) from exc
    if not repo.is_dir():
        typer.echo(f"Error: not a directory: {repo}", err=True)
        raise typer.Exit(code=2)

    index, _, _ = update_index(repo, settings)
    try:
        client = None if no_llm else create_llm_client(settings, debug_log=state.debug_log)
        result = run_retrieval(ticket, index, settings, client, primary)
    except PromptError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=2) from exc
    except LLMError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    target = (
        out or settings.paths.output_dir / "retrieval" / f"{_safe_name(ticket.id)}.retrieval.json"
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(result.model_dump_json(indent=2), encoding="utf-8")
    typer.echo(
        f"{ticket.id}: {len(result.hits)} hits, {len(result.templates)} templates, "
        f"{result.followup_rounds} follow-up round(s), {result.llm_calls} LLM call(s)"
    )
    for rank, hit in enumerate(result.hits, start=1):
        why = "; ".join(r.detail for r in hit.reasons[:2])
        typer.echo(f"{rank:>2}. [{hit.kind}] {hit.qualname} ({hit.file_path}) <- {why}")
    typer.echo(f"Wrote {target}")


@app.command()
def generate(
    ctx: typer.Context,
    draft_file: Annotated[Path, typer.Argument(help="Drafts JSON (from `draft`).")],
    retrieval_file: Annotated[
        Path, typer.Option("--retrieval", help="Retrieval JSON (from `retrieve`).")
    ],
    draft_id: Annotated[
        str | None, typer.Option(help="Which draft to generate (default: the primary one).")
    ] = None,
    conventions: Annotated[
        Path | None,
        typer.Option(help="Conventions doc (Markdown); overrides generate.conventions_doc."),
    ] = None,
    out: Annotated[
        Path | None, typer.Option(help="Output directory (default: <output_dir>/generated).")
    ] = None,
    reuse_as: Annotated[
        str,
        typer.Option(
            "--as",
            help="auto: reuse first (covered, new case, new method, or new module, decided in "
            "code); or force variant, method or module.",
        ),
    ] = "auto",
    coverage_check: Annotated[
        bool | None,
        typer.Option(
            "--coverage-check/--no-coverage-check",
            help="Ask the model first whether an existing test already covers the draft; "
            "covered: nothing is generated (default: generate.reuse.coverage_check, off).",
        ),
    ] = None,
) -> None:
    """Generate a test from a draft and retrieval results, reusing the suite first.

    Writes a new module (code file + JSON data), or for a new case or method, patched copies of
    the existing files plus changes.patch; the target repo itself is never written.
    """
    import dataclasses
    import json

    from pydantic import ValidationError

    from ticket2test.generate.context import ContextBudgetError
    from ticket2test.generate.pipeline import generate_reusing
    from ticket2test.index.indexer import update_index
    from ticket2test.llm.base import LLMError
    from ticket2test.llm.factory import create_llm_client, model_name
    from ticket2test.models import DraftResult
    from ticket2test.models.retrieval import RetrievalResult
    from ticket2test.prompts import PromptError
    from ticket2test.style import format_entries

    if reuse_as not in ("auto", "variant", "method", "module"):
        typer.echo("Error: --as must be auto, variant, method or module.", err=True)
        raise typer.Exit(code=2)

    state: AppState = ctx.obj
    settings = state.settings
    if coverage_check is not None:  # this run only: the flag over the config
        reuse = settings.generate.reuse.model_copy(update={"coverage_check": coverage_check})
        generate_settings = settings.generate.model_copy(update={"reuse": reuse})
        settings = settings.model_copy(update={"generate": generate_settings})
    try:
        drafts = DraftResult.model_validate_json(draft_file.read_text(encoding="utf-8"))
        retrieval = RetrievalResult.model_validate_json(retrieval_file.read_text(encoding="utf-8"))
        conventions_path = conventions or settings.generate.conventions_doc
        conventions_text = (
            conventions_path.read_text(encoding="utf-8") if conventions_path else None
        )
    except (OSError, ValidationError) as exc:
        typer.echo(f"Error: cannot read input: {exc}", err=True)
        raise typer.Exit(code=2) from exc
    if drafts.status != "ok":
        typer.echo(f"Error: {drafts.ticket_id} has no drafts ({drafts.status}).", err=True)
        raise typer.Exit(code=2)
    chosen = next(
        (
            d
            for d in drafts.drafts
            if d.id == draft_id or (draft_id is None and d.kind == "primary")
        ),
        None,
    )
    if chosen is None:
        typer.echo(f"Error: draft {draft_id or '(primary)'} not found.", err=True)
        raise typer.Exit(code=2)

    repo_root = Path(retrieval.repo_root)
    target_dir = (out or settings.paths.output_dir / "generated").resolve()
    if target_dir == repo_root.resolve() or repo_root.resolve() in target_dir.parents:
        typer.echo("Error: the output directory must be outside the target repo.", err=True)
        raise typer.Exit(code=2)

    index, _, _ = update_index(repo_root, settings)
    try:
        client = create_llm_client(settings, debug_log=state.debug_log)
        outcome = generate_reusing(
            chosen,
            retrieval,
            index,
            settings,
            client,
            provider=settings.llm.provider,
            model=model_name(settings),
            repo_root=repo_root,
            conventions=conventions_text,
            mode=reuse_as,  # type: ignore[arg-type]  # checked above
        )
    except (PromptError, ContextBudgetError) as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=2) from exc
    except LLMError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    folder = target_dir / _safe_name(chosen.id)
    folder.mkdir(parents=True, exist_ok=True)
    decision_path = folder / "decision.json"
    decision_path.write_text(
        json.dumps(dataclasses.asdict(outcome.decision), indent=2), encoding="utf-8"
    )
    typer.echo(f"{chosen.id}: {outcome.kind}")
    for reason in [*outcome.decision.reasons, *outcome.notes]:
        typer.echo(f"  - {reason}")
    if outcome.kind == "out_of_scope":
        typer.echo("The ticket's area is legacy and out of scope; nothing generated.")
        typer.echo(f"Wrote {decision_path}")
        return
    if outcome.generated is None or outcome.report is None:  # covered
        typer.echo(f"Already covered by {outcome.decision.test_id}; nothing generated.")
        typer.echo(f"Wrote {decision_path}")
        return
    generated, report = outcome.generated, outcome.report
    data_text = format_entries(
        generated.data_entries, settings.data, settings.style.json_files, generated.data_format
    )
    written = [decision_path]
    if generated.patches:  # whole patched copies of existing files, plus the diff
        code_path = folder / "patched" / generated.file_name
        data_path = folder / "patched" / generated.data_file_name
        diff_path = folder / "changes.patch"
        diff_path.write_text("".join(p.diff for p in generated.patches), encoding="utf-8")
        written.append(diff_path)
        written += _write_new_parts(folder, generated, settings)
    else:
        code_path = folder / generated.file_name
        data_path = folder / generated.data_file_name
    code_path.parent.mkdir(parents=True, exist_ok=True)
    code_path.write_text(generated.code, encoding="utf-8", newline="\n")
    written.append(code_path)
    if generated.data_file_name:  # none for a test whose class keeps no data
        data_path.write_text(data_text, encoding="utf-8", newline="\n")
        written.append(data_path)
    (folder / "generated.json").write_text(generated.model_dump_json(indent=2), encoding="utf-8")
    written.append(folder / "generated.json")
    if outcome.missing:
        gaps_path = folder / "missing_pieces.json"
        gaps_path.write_text(
            json.dumps([v.model_dump(mode="json") for v in outcome.missing], indent=2),
            encoding="utf-8",
        )
        written.append(gaps_path)
    if outcome.proposals:  # agent 2: proposed members, as patches for review (never applied)
        proposals_path = folder / "proposals.json"
        proposals_path.write_text(
            json.dumps([p.model_dump(mode="json") for p in outcome.proposals], indent=2),
            encoding="utf-8",
        )
        written.append(proposals_path)
        for proposal in outcome.proposals:
            if proposal.diff:
                safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in proposal.member)
                diff_path = folder / f"proposal_{safe}.diff"
                diff_path.write_text(proposal.diff, encoding="utf-8", newline="\n")
                written.append(diff_path)
    typer.echo(
        f"{len(generated.test_ids)} test id(s) in {generated.file_name}, template "
        f"{generated.template_entry_ref.entry_key if generated.template_entry_ref else '-'}, "
        f"{generated.attempts} LLM call(s), ~{generated.context_tokens} context tokens"
    )
    for path in written:
        typer.echo(f"Wrote {path}")
    typer.echo(
        f"Validation: {'ok' if report.ok else 'FAILED'} after {report.repairs} repair round(s), "
        f"{len(report.errors)} error(s), {len(report.warnings)} warning(s)"
    )
    for finding in report.findings:
        typer.echo(f"  {finding.severity}: {finding.render()}")
    for verdict in outcome.missing:
        piece = verdict.piece
        where = f"{piece.owner}." if piece.owner else ""
        extra = f" (close: {', '.join(verdict.close)})" if verdict.close else ""
        found = f" -> {verdict.found}" if verdict.found else ""
        typer.echo(f"  missing piece {where}{piece.name}: {verdict.status}{found}{extra}")
    for proposal in outcome.proposals:
        owner = proposal.owner_class.rsplit(".", 1)[-1]
        verdict_text = "ok" if proposal.ok else f"rejected ({'; '.join(proposal.findings)[:200]})"
        loads = {True: ", suite loads", False: ", suite fails to load", None: ""}
        typer.echo(
            f"  proposed {owner}.{proposal.member}: {verdict_text}{loads[proposal.collect_ok]}, "
            f"{proposal.attempts} LLM call(s)"
        )
    if generated.review_checklist:
        typer.echo("Review checklist (needs a real run):")
        for item in generated.review_checklist:
            typer.echo(f"  - {item}")


@app.command()
def validate(
    ctx: typer.Context,
    generated_dir: Annotated[
        Path, typer.Argument(help="Output of `generate` (folders with generated.json).")
    ],
    repo: Annotated[Path, typer.Option(help="The target repo the tests were generated for.")],
    collect: Annotated[
        bool, typer.Option("--collect", help="Also run `pytest --collect-only` in the sandbox.")
    ] = False,
    run: Annotated[
        bool, typer.Option("--run", help="Execute the tests in the sandbox (not available yet).")
    ] = False,
) -> None:
    """Validate generated tests; with --collect, collect them in a container sandbox."""
    from ticket2test.generate.generator import first_party
    from ticket2test.generate.patch import validate_patch
    from ticket2test.index.indexer import update_index
    from ticket2test.models.generated import GeneratedTest
    from ticket2test.sandbox.runner import SandboxError, collect_generated
    from ticket2test.validate.validator import module_imports, validate_generated

    state: AppState = ctx.obj
    settings = state.settings
    if run:
        typer.echo("Error: --run is not available yet (optional, after Phase 7).", err=True)
        raise typer.Exit(code=2)
    files = sorted(generated_dir.rglob("generated.json"))
    if not files:
        typer.echo(f"Error: no generated.json under {generated_dir}", err=True)
        raise typer.Exit(code=2)
    if not repo.is_dir():
        typer.echo(f"Error: repo not found: {repo}", err=True)
        raise typer.Exit(code=2)
    index, _, _ = update_index(repo, settings)
    roots = first_party(index, settings)
    imports = module_imports(index)
    failed = 0
    for path in files:
        generated = GeneratedTest.model_validate_json(path.read_text(encoding="utf-8"))
        if generated.patches:  # a new case or method: the whole patched file, new findings only
            report = validate_patch(generated, index, settings, repo)
        else:
            data_path = path.parent / generated.data_file_name
            data_text = (
                data_path.read_text(encoding="utf-8")
                if generated.data_file_name and data_path.is_file()
                else None
            )
            report = validate_generated(
                generated,
                index.catalog,
                settings,
                roots,
                data_text=data_text,
                imports=imports,
                index=index,
            )
        update: dict[str, object] = {"validation_report": report.model_dump(mode="json")}
        typer.echo(
            f"{generated.ticket_id} {generated.file_name}: {'ok' if report.ok else 'FAILED'} "
            f"({len(report.errors)} error(s), {len(report.warnings)} warning(s))"
        )
        for finding in report.findings:
            typer.echo(f"  {finding.severity}: {finding.render()}")
        collect_ok = True
        if collect:
            try:
                collected = collect_generated(generated, repo, settings)
            except SandboxError as exc:
                typer.echo(f"Error: {exc}", err=True)
                raise typer.Exit(code=2) from exc
            update["collect_report"] = collected.model_dump(mode="json")
            collect_ok = collected.ok
            details = [
                f"missing {collected.missing}" if collected.missing else "",
                f"unexpected {collected.unexpected}" if collected.unexpected else "",
                "timed out" if collected.timed_out else "",
            ]
            typer.echo(
                f"  collect ({collected.runtime}, {collected.duration_seconds}s): "
                + ", ".join(["ok" if collected.ok else "FAILED", *filter(None, details)])
            )
            for problem in collected.import_problems:
                typer.echo(f"    import failed: {problem.path}: {problem.error}")
            if not collected.ok and collected.output_tail and not collected.import_problems:
                typer.echo(collected.output_tail[-800:])
        failed += int(not report.ok or not collect_ok)
        path.write_text(
            generated.model_copy(update=update).model_dump_json(indent=2), encoding="utf-8"
        )
    typer.echo(f"{len(files) - failed}/{len(files)} passed")
    if failed:
        raise typer.Exit(code=1)


@app.command()
def sandbox(
    ctx: typer.Context,
    build: Annotated[
        bool, typer.Option("--build", help="Build the sandbox image (pulls a public base image).")
    ] = False,
) -> None:
    """Show (or build) the container sandbox used to collect generated tests."""
    from ticket2test.sandbox.runner import SandboxError, build_image, find_runtime, image_exists

    state: AppState = ctx.obj
    settings = state.settings
    try:
        exe = find_runtime(settings.sandbox)
        if build:
            build_image(settings)
        ready = image_exists(settings)
    except SandboxError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=2) from exc
    typer.echo(f"Runtime: {exe}")
    typer.echo(f"Image {settings.sandbox.image}: {'ready' if ready else 'missing (use --build)'}")
    if not ready:
        raise typer.Exit(code=1)


@app.command(name="eval")
def eval_(
    ctx: typer.Context,
    pair_set: Annotated[
        Path, typer.Option("--set", help="A pair-set JSON file, or a folder of them (eval_data/).")
    ],
    stage: Annotated[str, typer.Option(help="retrieval, generation, or all.")] = "retrieval",
    runs: Annotated[
        int, typer.Option(help="Retrieval runs per set (variance of the LLM steps).", min=1, max=10)
    ] = 1,
    k: Annotated[int | None, typer.Option(help="Cut-off for recall@k (default: top_k).")] = None,
    no_llm: Annotated[bool, typer.Option("--no-llm", help="Deterministic retrieval only.")] = False,
    judge: Annotated[
        bool, typer.Option("--judge", help="LLM judge: draft vs. ticket (unvalidated; +1 call).")
    ] = False,
    no_collect: Annotated[
        bool, typer.Option("--no-collect", help="Skip `pytest --collect-only` in the sandbox.")
    ] = False,
    no_leave_one_out: Annotated[
        bool,
        typer.Option("--no-leave-one-out", help="Keep each ticket's linked test in the index."),
    ] = False,
    fresh_drafts: Annotated[
        bool, typer.Option("--fresh-drafts", help="Don't reuse cached drafts.")
    ] = False,
    out: Annotated[
        Path | None, typer.Option(help="Report directory (default: <output_dir>/reports).")
    ] = None,
) -> None:
    """Run the eval harness: retrieval (recall@k, MRR), generation (validators, sandbox)."""
    from datetime import UTC, datetime

    from ticket2test.eval.report import render_markdown
    from ticket2test.eval.run import load_pair_sets, run_eval
    from ticket2test.llm.base import LLMError
    from ticket2test.llm.factory import create_llm_client

    state: AppState = ctx.obj
    settings = state.settings
    folder = out or settings.paths.output_dir / "reports"
    stem = f"eval-{datetime.now(UTC):%Y%m%dT%H%M%S}"
    try:
        sets = load_pair_sets(pair_set)
        client = None if no_llm else create_llm_client(settings, debug_log=state.debug_log)
        report = run_eval(
            sets,
            Path.cwd(),
            settings,
            client,
            stage=stage,
            runs=runs,
            k=k,
            leave_one_out=not no_leave_one_out,
            collect=not no_collect,
            judge=judge,
            reuse_drafts=not fresh_drafts,
            keep_dir=folder / stem / "generated",
        )
    except (OSError, ValueError, LLMError) as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    folder.mkdir(parents=True, exist_ok=True)
    markdown = render_markdown(report)
    (folder / f"{stem}.json").write_text(report.model_dump_json(indent=2), encoding="utf-8")
    (folder / f"{stem}.md").write_text(markdown, encoding="utf-8")
    typer.echo(markdown)
    typer.echo(f"Wrote {folder / stem}.json and .md")


@app.command()
def golden(
    ctx: typer.Context,
    pair_set: Annotated[
        Path,
        typer.Argument(help="The golden pair set (JSON): real tickets with their reference tests."),
    ],
    repeat: Annotated[
        int, typer.Option(help="Runs per ticket (pass@1 and pass^k; capped by config).", min=1)
    ] = 3,
    label: Annotated[
        str, typer.Option(help="A name for this configuration, e.g. baseline-0 or no-guides.")
    ] = "run",
    collect: Annotated[
        bool, typer.Option("--collect", help="Also `pytest --collect-only` in the sandbox.")
    ] = False,
    pairs: Annotated[
        list[str] | None,
        typer.Option(
            "--pairs",
            help="Only these pairs, by id (repeatable, or comma-separated: --pairs g09,g10), "
            "e.g. one failure group while trying a change.",
        ),
    ] = None,
    out: Annotated[
        Path | None, typer.Option(help="Report directory (default: <output_dir>/golden).")
    ] = None,
    resume: Annotated[
        Path | None,
        typer.Option(
            "--resume",
            help="Continue a stopped run from its folder (the one holding report.json): the "
            "runs it has are kept, the rest are made. Same set, --repeat and configuration; "
            "--label and --out are taken from the folder.",
        ),
    ] = None,
) -> None:
    """Run the golden set k times per ticket and score each run against the reference test
    (design step 1): pass@1 and pass^k per criterion, plus sheets for C6 and open coding.
    The report is saved after every run, so a stopped run continues with --resume."""
    from datetime import UTC, datetime

    from ticket2test.eval.golden import (
        GoldenReport,
        render_report,
        run_golden,
        select_pairs,
        write_sheets,
    )
    from ticket2test.eval.pairs import load_pair_set
    from ticket2test.llm.base import LLMError
    from ticket2test.llm.factory import create_llm_client

    state: AppState = ctx.obj
    settings = state.settings
    stem = f"{_safe_name(label)}-{datetime.now(UTC):%Y%m%dT%H%M%S}"
    folder = resume or (out or settings.paths.output_dir / "golden") / stem
    try:
        earlier = (
            GoldenReport.model_validate_json((resume / "report.json").read_text(encoding="utf-8"))
            if resume is not None
            else None
        )
        golden_set = select_pairs(load_pair_set(pair_set), pairs)
        client = create_llm_client(settings, debug_log=state.debug_log)
        typer.echo(
            f"The report is saved after every run. If this stops, continue with: --resume {folder}",
            err=True,
        )
        report = run_golden(
            golden_set,
            Path.cwd(),
            settings,
            client,
            repeat,
            earlier.label if earlier else label,
            folder / "runs",
            collect=collect,
            progress=lambda line: typer.echo(line, err=True),
            checkpoint=folder / "report.json",
            resume=earlier,
        )
    except (OSError, ValueError, LLMError) as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    except KeyboardInterrupt:
        typer.echo(
            f"\nStopped. The finished runs are saved; continue with: --resume {folder}", err=True
        )
        raise typer.Exit(code=130) from None
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "report.json").write_text(report.model_dump_json(indent=2), encoding="utf-8")
    markdown = render_report(report)
    (folder / "report.md").write_text(markdown, encoding="utf-8")
    sheets = write_sheets(report, folder)
    typer.echo(markdown)
    typer.echo(f"Wrote {folder / 'report.json'} and .md; " + ", ".join(p.name for p in sheets))


@app.command(name="golden-rescore")
def golden_rescore(
    ctx: typer.Context,
    report_file: Annotated[Path, typer.Argument(help="A golden run's report.json.")],
    pair_set: Annotated[
        Path, typer.Option("--set", help="The golden pair set the run used (golden.json).")
    ],
    fresh: Annotated[
        bool, typer.Option(help="Ignore an unfinished re-score's progress and start over.")
    ] = False,
) -> None:
    """Score a finished golden run again from its kept outputs (after a scorer change): no
    model calls. Rewrites report.json and report.md; C6 answers are kept. The report is saved
    after every pair, with the pairs done in ``<report>.rescore.json``: run the same command
    again after a crash and it goes on from there."""
    import json

    from ticket2test.eval.golden import GoldenReport, render_report, rescore_golden, write_whole
    from ticket2test.eval.pairs import load_pair_set

    state: AppState = ctx.obj
    progress_file = report_file.with_name(report_file.stem + ".rescore.json")
    done: list[str] = []
    if progress_file.is_file() and not fresh:
        done = json.loads(progress_file.read_text(encoding="utf-8")).get("done", [])
        typer.echo(f"resuming the re-score: {len(done)} pair(s) already done", err=True)

    try:
        report = GoldenReport.model_validate_json(report_file.read_text(encoding="utf-8"))

        def save(pair_id: str) -> None:
            done.append(pair_id)
            write_whole(report_file, report.model_dump_json(indent=2))
            write_whole(progress_file, json.dumps({"done": done}, indent=2))

        scored = rescore_golden(
            report,
            load_pair_set(pair_set),
            Path.cwd(),
            state.settings,
            progress=lambda line: typer.echo(line, err=True),
            skip=set(done),
            after_pair=save,
        )
    except (OSError, ValueError) as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    write_whole(report_file, report.model_dump_json(indent=2))
    markdown = render_report(report)
    write_whole(report_file.with_suffix(".md"), markdown)
    progress_file.unlink(missing_ok=True)
    typer.echo(markdown)
    typer.echo(f"Re-scored {scored} run(s); wrote {report_file} and .md")


@app.command(name="golden-report")
def golden_report(
    report_file: Annotated[Path, typer.Argument(help="A golden run's report.json.")],
    c6: Annotated[
        Path | None, typer.Option(help="The filled c6.csv: a person's yes/no per run.")
    ] = None,
) -> None:
    """Re-render a golden run's report, with the C6 answers merged in."""
    from ticket2test.eval.golden import GoldenReport, merge_c6, render_report

    try:
        report = GoldenReport.model_validate_json(report_file.read_text(encoding="utf-8"))
        read = merge_c6(report, c6) if c6 is not None else 0
    except (OSError, ValueError) as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    report_file.write_text(report.model_dump_json(indent=2), encoding="utf-8")
    markdown = render_report(report)
    report_file.with_suffix(".md").write_text(markdown, encoding="utf-8")
    typer.echo(markdown)
    if c6 is not None:
        typer.echo(f"Merged {read} C6 answer(s) from {c6}")


@app.command()
def mine(
    ctx: typer.Context,
    out: Annotated[Path, typer.Option(help="Pair-set JSON to write (e.g. eval_data/x.json).")],
    name: Annotated[str, typer.Option(help="Pair-set name.")] = "mined",
    repo_path: Annotated[
        str, typer.Option(help="Indexed checkout for retrieval, relative to the project root.")
    ] = "",
    jira_export: Annotated[
        str | None, typer.Option(help="Jira export with the tickets, relative to the project root.")
    ] = None,
    from_skips: Annotated[
        bool,
        typer.Option(
            "--from-skips",
            help="No history needed: pairs from skips in the current tree that cite a ticket.",
        ),
    ] = False,
    repo: Annotated[
        Path | None,
        typer.Argument(help="A git repo (read only) to mine (default: paths.repo)."),
    ] = None,
) -> None:
    """Mine ticket <-> test pairs from commits that remove a ticket-id skip (or, with
    --from-skips, from skips in the current tree)."""
    import json

    from ticket2test.adapters.repo.git_history import GitHistoryError, GitHistoryReader
    from ticket2test.eval.mining import MinedPair, mine_current_skips, mine_skip_removals
    from ticket2test.index.indexer import update_index

    state: AppState = ctx.obj
    repo = _repo(state, repo)
    if from_skips:
        index, _, _ = update_index(repo, state.settings)
        files = sorted({c.file_path for c in index.chunks if c.kind == "test"})
        mined = mine_current_skips(repo, files, state.settings)
    else:
        try:
            mined = mine_skip_removals(GitHistoryReader(repo), state.settings)
        except GitHistoryError as exc:
            typer.echo(f"Error: {exc}", err=True)
            raise typer.Exit(code=1) from exc
    # one pair per ticket, with every test it switched off as the ground truth: a ticket that
    # skips 30 tests would otherwise count 30 times, most of them misses whatever search does
    by_ticket: dict[str, list[MinedPair]] = {}
    for m in mined:
        by_ticket.setdefault(m.ticket, []).append(m)
    pairs = [
        {
            "id": f"mined-{ticket}",
            "ticket": ticket,
            "tests": list(dict.fromkeys(m.test for m in group)),
            "source": f"mined: {group[0].commit[:10] or 'no commit'} {group[0].kind} "
            f"({group[0].subject})" + (f", {len(group)} tests" if len(group) > 1 else ""),
        }
        for ticket, group in by_ticket.items()
    ]
    how = (
        "skips in the current tree citing the ticket id (open tickets, no fix commit). Ground "
        "truth: the skipped test."
        if from_skips
        else "commits that remove a skip citing the ticket id. Ground truth: the re-enabled test."
    )
    pair_set = {
        "name": name,
        "description": f"Ticket <-> test pairs mined from {repo.as_posix()}: {how}",
        "repo_path": repo_path or repo.as_posix(),
        # without an export, the tickets are pasted by hand into paths.tickets_dir
        "ticket_source": "jira_export" if jira_export else "paste",
        "jira_export": jira_export,
        "ground_truth": "tests",
        "pairs": pairs,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(pair_set, indent=2) + "\n", encoding="utf-8", newline="\n")
    for m in mined:
        typer.echo(f"{m.ticket}: {m.test} ({m.kind}, {m.commit[:10] or m.subject})")
    typer.echo(f"{len(mined)} pair(s) -> {out}")


@app.command(name="check-suite")
def check_suite_cmd(
    ctx: typer.Context,
    repo: Annotated[
        Path | None,
        typer.Argument(help="An existing test suite (read only; default: paths.repo)."),
    ] = None,
    collect: Annotated[
        bool,
        typer.Option("--collect", help="Also compare static ids with a sandbox collect."),
    ] = False,
    out: Annotated[
        Path | None, typer.Option(help="Report directory (default: <output_dir>/reports).")
    ] = None,
) -> None:
    """Check the config against an existing suite: its own tests should pass the validators."""
    from datetime import UTC, datetime

    from ticket2test.sandbox.runner import SandboxError
    from ticket2test.validate.suite import check_suite, render_markdown

    state: AppState = ctx.obj
    repo = _repo(state, repo)
    try:
        report = check_suite(
            repo, state.settings, collect=collect, progress=lambda line: typer.echo(line, err=True)
        )
    except SandboxError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=2) from exc
    folder = out or state.settings.paths.output_dir / "reports"
    folder.mkdir(parents=True, exist_ok=True)
    stem = f"check-suite-{datetime.now(UTC):%Y%m%dT%H%M%S}"
    markdown = render_markdown(report)
    (folder / f"{stem}.json").write_text(report.model_dump_json(indent=2), encoding="utf-8")
    (folder / f"{stem}.md").write_text(markdown, encoding="utf-8")
    typer.echo(markdown)
    typer.echo(f"Wrote {folder / stem}.json and .md")
    if not report.ok:
        raise typer.Exit(code=1)


@app.command(name="privacy-scan")
def privacy_scan(
    ctx: typer.Context,
    repo: Annotated[Path, typer.Argument(help="Repo to scan (default: this one).")] = Path("."),
) -> None:
    """Check files git would commit for private terms (security.private_terms).

    Run before committing to this public repo. Hits name the term by its position in the list,
    never by its text.
    """
    import subprocess

    from ticket2test.security.private import PrivateTerms, repo_files, scan_files

    state: AppState = ctx.obj
    terms = PrivateTerms(state.settings.security.private_terms)
    if not terms:
        typer.echo(
            "No private terms configured (security.private_terms or "
            "T2T_SECURITY__PRIVATE_TERMS); nothing checked."
        )
        return
    try:
        files = repo_files(repo)
    except (OSError, subprocess.CalledProcessError) as exc:
        typer.echo(f"Error: cannot list files with git in {repo}: {exc}", err=True)
        raise typer.Exit(code=2) from exc
    hits = scan_files(repo, files, terms)
    for name, hit in hits:
        typer.echo(f"{name}:{hit.line}: private term #{hit.term}")
    typer.echo(f"{len(files)} file(s) checked, {len(hits)} hit(s)")
    if hits:
        raise typer.Exit(code=1)


@app.command()
def results(
    ctx: typer.Context,
    log_file: Annotated[Path, typer.Argument(help="Console log of a real run (pytest -v).")],
    generated_dir: Annotated[
        Path, typer.Argument(help="Output of `generate` (folders with generated.json).")
    ],
) -> None:
    """Read a real run's console log and record each generated test's results.

    Verdicts: passed; environment (the run couldn't reach the system: rerun, nothing to fix in
    the test); test_problem (the test itself is wrong, e.g. an unknown name or a missing
    data key); check_failed (an assertion failed: the test caught the bug, or its expectation is
    wrong; open the run's link); error (setup or teardown); not_run; unclear.
    """

    from ticket2test.models.generated import GeneratedTest
    from ticket2test.results.console import parse_console, verdict

    state: AppState = ctx.obj
    settings = state.settings.results
    try:
        log = parse_console(log_file.read_text(encoding="utf-8", errors="replace"), settings)
    except OSError as exc:
        typer.echo(f"Error: cannot read {log_file}: {exc}", err=True)
        raise typer.Exit(code=2) from exc
    files = sorted(generated_dir.rglob("generated.json"))
    if not files:
        typer.echo(f"Error: no generated.json under {generated_dir}", err=True)
        raise typer.Exit(code=2)
    typer.echo(f"{log_file.name}: {len(log.results)} result(s); {log.summary or 'no summary'}")
    for path in files:
        generated = GeneratedTest.model_validate_json(path.read_text(encoding="utf-8"))
        ids = set(generated.new_test_ids or generated.test_ids)
        name = PurePosixPath(generated.file_name)
        mine = [
            r
            for r in log.results
            if r.test_id in ids
            and (name.as_posix().endswith(r.file) or PurePosixPath(r.file).name == name.name)
        ]
        found = verdict(mine, settings)
        report = {
            "log": log_file.name,
            "summary": log.summary,
            "verdict": found,
            "results": [r.model_dump(mode="json") for r in mine],
        }
        path.write_text(
            generated.model_copy(update={"run_report": report}).model_dump_json(indent=2),
            encoding="utf-8",
        )
        typer.echo(f"{generated.ticket_id} {generated.file_name}: {found} ({len(mine)} result(s))")
        for r in mine:
            if r.status in ("passed", "skipped", "xfailed"):
                continue
            first = r.message.splitlines()[0] if r.message else ""
            typer.echo(f"  {r.status}: {r.class_name or ''}::{r.test_id} {first}".rstrip())
            for url in r.links:
                typer.echo(f"    {url}")
