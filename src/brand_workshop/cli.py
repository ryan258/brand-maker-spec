"""CLI commands for Brand Workshop."""

import os
import re
from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from brand_workshop import examples
from brand_workshop.export import build_html, build_markdown, phase_sections
from brand_workshop.state import (
    CURATED_MODELS,
    PHASES,
    SUBCOMMAND_TO_PHASE,
    ensure_brand_dir,
    env_value,
    get_accessible_mode,
    get_model,
    init_project,
    load_manifest,
    load_phase,
    phase_file,
    save_manifest,
    save_phase,
)

app = typer.Typer(
    name="mkbrand",
    help="Brand Workshop — a conversational CLI for building brands from spark to living system.",
    no_args_is_help=True,
)
console = Console()


@app.command()
def handoff(
    database: Path = typer.Option(..., "--database", help="Canonical Brand System Maker database"),
    owner: str = typer.Option(..., "--owner", help="Workspace owner name"),
    expected_revision: int | None = typer.Option(
        None, "--expected-revision", help="Required for a changed repeat import"
    ),
):
    """Import this workshop into a canonical draft, retaining unverified source history."""
    from brand_maker.brand_system.repository import StaleDraftRevision
    from brand_maker.workshop_import import import_workshop

    try:
        draft = import_workshop(Path.cwd(), database, owner, expected_revision=expected_revision)
    except (ValueError, OSError, KeyError, StaleDraftRevision) as error:
        console.print(f"[red]Handoff failed:[/red] {error}", markup=False)
        raise typer.Exit(1) from error
    console.print(
        f"Canonical workspace: {draft.brand_id}; revision {draft.revision}; draft, awaiting review."
    )


def _resolve_phase(phase: str) -> dict:
    """Resolve a phase subcommand or alias to its PHASES entry, or exit with an error."""
    if phase in SUBCOMMAND_TO_PHASE:
        return SUBCOMMAND_TO_PHASE[phase]
    alias_to_phase = {p.get("alias"): p for p in PHASES if p.get("alias")}
    if phase in alias_to_phase:
        return alias_to_phase[phase]
    valid = ", ".join(p["subcommand"] for p in PHASES)
    console.print(f"[red]Unknown phase '{phase}'. Valid phases: {valid}[/red]")
    raise typer.Exit(1)


def _slugify(name: str) -> str:
    """Turn a project name into a filesystem-safe directory name."""
    slug = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    return slug or "brand"


def _choose_model() -> str:
    """Show the curated model menu and let the user pick a number or type a custom id."""
    table = Table(show_header=False, box=None, padding=(0, 1))
    table.add_column("#", style="bold cyan", width=3)
    table.add_column("Model")
    table.add_column("Notes", style="dim")
    for i, (model_id, note) in enumerate(CURATED_MODELS, start=1):
        table.add_row(str(i), model_id, note)
    console.print()
    console.print(table)
    choice = typer.prompt("Pick a model by number, or type any OpenRouter model id", default="1")
    if choice.isdigit() and 1 <= int(choice) <= len(CURATED_MODELS):
        return CURATED_MODELS[int(choice) - 1][0]
    return choice


@app.command()
def init(
    name: str = typer.Option(None, "--name", "-n", help="Project name"),
    api_key: str = typer.Option(None, "--api-key", "-k", help="OpenRouter API key"),
    model: str = typer.Option(None, "--model", "-m", help="OpenRouter model id (skips the menu)"),
    accessible: bool = typer.Option(
        None,
        "--accessible/--no-accessible",
        help="Multiple-choice conversation style, guided per-field review, simplified output",
    ),
    here: bool = typer.Option(
        False,
        "--here",
        help="Create .brand/ directly in the current directory instead of brands/<name>/ "
        "— for embedding into an existing project you're already inside",
    ),
    auto: bool = typer.Option(
        False,
        "--auto",
        help="Skip the conversation entirely and fill in a complete example brand "
        "('Rolling Fatties', a catnip brand) — no API calls, for trying status/export/edit instantly",
    ),
):
    """Create a new brand project under ./brands/<name>/ (or in the current directory with --here)."""
    if auto:
        name = examples.PROJECT_NAME
    elif not name:
        name = typer.prompt("Project name")

    # Resolve .env/environment values from the directory mkbrand init was run in,
    # before we chdir into the brand's own folder below (skipped entirely with --here).
    env_api_key = env_value("OPENROUTER_API_KEY")
    env_model = env_value("BRAND_MODEL")
    env_accessible = env_value("BRAND_ACCESSIBLE")

    slug = None
    if not here:
        slug = _slugify(name)
        brand_root = Path("brands") / slug
        brand_root.mkdir(parents=True, exist_ok=True)
        os.chdir(brand_root)

    if ensure_brand_dir():
        location = "here" if here else f"at brands/{slug}/"
        console.print(f"[yellow]A brand already exists {location}.[/yellow]")
        overwrite = typer.confirm("Reinitialize?", default=False)
        if not overwrite:
            raise typer.Abort()

    if auto:
        accessible = bool(accessible)
    else:
        if not api_key:
            if env_api_key:
                console.print("[dim]Using OPENROUTER_API_KEY from environment/.env.[/dim]")
            else:
                api_key = typer.prompt(
                    "OpenRouter API key (or set OPENROUTER_API_KEY in your environment or .env file)",
                    default="",
                    show_default=False,
                )
                if not api_key:
                    api_key = None

        if not model:
            if env_model:
                # Unlike the API key, the model isn't a secret — persist it into this
                # brand's own config.json so `run`/`edit`/`export` still get it even
                # if the .env that supplied it lives in a different (workspace-root)
                # directory than the brand's own brands/<name>/ folder.
                console.print(f"[dim]Using BRAND_MODEL from environment/.env: {env_model}[/dim]")
                model = env_model
            else:
                model = _choose_model()

        if accessible is None:
            if env_accessible is not None:
                console.print(
                    f"[dim]Using BRAND_ACCESSIBLE from environment/.env: {env_accessible}[/dim]"
                )
                accessible = env_accessible.strip().lower() in ("1", "true", "yes", "on")
            else:
                accessible = typer.confirm(
                    "Turn on accessibility mode (multiple-choice questions, guided review, simpler output)?",
                    default=False,
                )

    init_project(name, api_key, model, accessible)
    if auto:
        examples.populate_example_brand()

    if here:
        console.print(
            f"\n[green bold]Brand project '{name}' initialized in the current directory.[/green bold]"
        )
    else:
        console.print(
            f"\n[green bold]Brand project '{name}' initialized at brands/{slug}/.[/green bold]"
        )
    if auto:
        console.print(
            "[dim]All 9 phases filled in with a complete example brand — no API calls made.[/dim]"
        )
    else:
        console.print(f"[dim]Model: {get_model()}[/dim]")
        if accessible:
            console.print("[dim]Accessibility mode: on[/dim]")
    if not here:
        console.print(f"\ncd into it to continue: [bold]cd brands/{slug}[/bold]")
    if auto:
        console.print("Run [bold]mkbrand status[/bold] to see all 9 phases completed.")
        console.print(
            "Or run [bold]mkbrand export --format html[/bold] to see the finished brand book.\n"
        )
    else:
        console.print("Then run [bold]mkbrand status[/bold] to see your phases.")
        console.print("Or run [bold]mkbrand run spark[/bold] to begin.\n")


@app.command()
def status():
    """Show progress across all phases."""
    if not ensure_brand_dir():
        console.print(
            "[red]No .brand/ directory found here.[/red] Run [bold]mkbrand init[/bold], or [bold]cd[/bold] into an existing brand under [bold]brands/<name>/[/bold]."
        )
        raise typer.Exit(1)

    manifest = load_manifest()

    status_styles = {
        "locked": "[dim]locked[/dim]",
        "unlocked": "[blue]unlocked[/blue]",
        "in_progress": "[yellow]in progress[/yellow]",
        "completed": "[green]completed[/green]",
    }

    if get_accessible_mode():
        console.print(f"[bold]{manifest['project_name']}[/bold]")
        console.print()
        for phase in PHASES:
            phase_status = manifest["phases"][phase["id"]]["status"]
            styled_status = status_styles.get(phase_status, phase_status)
            cmd = f" — mkbrand run {phase['subcommand']}" if phase_status != "locked" else ""
            console.print(f"{phase['id'][:2]} {phase['name']}: {styled_status}{cmd}")
        console.print()
        return

    console.print(Panel(f"[bold]{manifest['project_name']}[/bold]", border_style="blue"))

    table = Table(show_header=True, header_style="bold")
    table.add_column("#", style="dim", width=4)
    table.add_column("Phase", min_width=15)
    table.add_column("Status", min_width=12)
    table.add_column("Command", style="dim")

    for phase in PHASES:
        phase_status = manifest["phases"][phase["id"]]["status"]
        styled_status = status_styles.get(phase_status, phase_status)
        cmd = f"mkbrand run {phase['subcommand']}" if phase_status != "locked" else ""
        table.add_row(phase["id"][:2], phase["name"], styled_status, cmd)

    console.print(table)
    console.print()


@app.command()
def run(
    phase: str = typer.Argument(help="Phase subcommand (e.g. spark, discovery, strategy)"),
    model: str = typer.Option(
        None, "--model", "-m", help="Override the configured model for this run only"
    ),
):
    """Start or resume a phase conversation."""
    if not ensure_brand_dir():
        console.print(
            "[red]No .brand/ directory found here.[/red] Run [bold]mkbrand init[/bold], or [bold]cd[/bold] into an existing brand under [bold]brands/<name>/[/bold]."
        )
        raise typer.Exit(1)

    phase_info = _resolve_phase(phase)
    phase_id = phase_info["id"]
    manifest = load_manifest()
    phase_status = manifest["phases"][phase_id]["status"]

    if phase_status == "locked":
        console.print(
            f"[red]Phase '{phase_info['name']}' is locked.[/red] Complete the previous phase first."
        )
        raise typer.Exit(1)

    if phase_status == "completed":
        resume = typer.confirm(
            f"Phase '{phase_info['name']}' is already completed. Resume the conversation?",
            default=False,
        )
        if not resume:
            raise typer.Abort()

    from brand_workshop.engine import run_conversation

    run_conversation(phase_id, model=model)


@app.command()
def edit(
    phase: str = typer.Argument(
        help="Phase subcommand to edit artifacts for (e.g. spark, discovery)"
    ),
):
    """Open a phase's extracted artifacts in your editor for manual touch-ups."""
    if not ensure_brand_dir():
        console.print(
            "[red]No .brand/ directory found here.[/red] Run [bold]mkbrand init[/bold], or [bold]cd[/bold] into an existing brand under [bold]brands/<name>/[/bold]."
        )
        raise typer.Exit(1)

    phase_info = _resolve_phase(phase)
    phase_id = phase_info["id"]

    data = load_phase(phase_id)
    if not data or not data.get("artifacts"):
        console.print(
            f"[yellow]No artifacts yet for '{phase_info['name']}'.[/yellow] "
            f"Run [bold]mkbrand run {phase_info['subcommand']}[/bold] and reach /done first."
        )
        raise typer.Exit(1)

    from brand_workshop.engine import get_client, review_artifacts

    # Only build a client (which needs an API key) when accessible mode's guided
    # review can actually use it — plain $EDITOR review needs no network access.
    client = get_client() if get_accessible_mode() else None
    data["artifacts"] = review_artifacts(
        data["artifacts"],
        phase_id=phase_id,
        client=client,
        conversation=data.get("conversation"),
    )
    save_phase(phase_id, data)
    console.print(f"[green]Artifacts for '{phase_info['name']}' updated.[/green]")


@app.command()
def export(
    output: str = typer.Option(None, "--output", "-o", help="Output file path"),
    format: str = typer.Option("md", "--format", "-f", help="Output format: 'md' or 'html'"),
):
    """Compile phase artifacts into a brand book (markdown or HTML). Phases still
    awaiting a passed gate check are included as clearly-marked drafts."""
    if not ensure_brand_dir():
        console.print(
            "[red]No .brand/ directory found here.[/red] Run [bold]mkbrand init[/bold], or [bold]cd[/bold] into an existing brand under [bold]brands/<name>/[/bold]."
        )
        raise typer.Exit(1)

    if format not in ("md", "html"):
        console.print(f"[red]Unknown format '{format}'. Use 'md' or 'html'.[/red]")
        raise typer.Exit(1)

    manifest = load_manifest()
    phase_data_by_id = {p["id"]: load_phase(p["id"]) for p in PHASES}
    sections = phase_sections(manifest, phase_data_by_id)

    if not sections:
        console.print(
            "[yellow]No phase artifacts yet. Run a phase and reach /done (or /force) first.[/yellow]"
        )
        raise typer.Exit(1)

    if not output:
        output = "brand-book.html" if format == "html" else "brand-book.md"

    content = (
        build_html(manifest["project_name"], sections)
        if format == "html"
        else build_markdown(manifest["project_name"], sections)
    )
    Path(output).write_text(content, encoding="utf-8")
    console.print(f"[green bold]Brand book exported to {output}[/green bold]")


@app.command()
def reset(
    phase: str = typer.Argument(help="Phase subcommand to reset (e.g. spark, discovery)"),
):
    """Clear a phase's state and re-lock downstream phases."""
    if not ensure_brand_dir():
        console.print(
            "[red]No .brand/ directory found here.[/red] Run [bold]mkbrand init[/bold], or [bold]cd[/bold] into an existing brand under [bold]brands/<name>/[/bold]."
        )
        raise typer.Exit(1)

    phase_info = _resolve_phase(phase)
    phase_id = phase_info["id"]

    confirm = typer.confirm(
        f"Reset '{phase_info['name']}' and re-lock all downstream phases?",
        default=False,
    )
    if not confirm:
        raise typer.Abort()

    # Find the index of this phase
    phase_idx = next(i for i, p in enumerate(PHASES) if p["id"] == phase_id)

    manifest = load_manifest()

    # Clear this phase's JSON file
    pf = phase_file(phase_id)
    if pf.exists():
        pf.unlink()

    # Reset this phase to unlocked, reset all downstream to locked
    manifest["phases"][phase_id] = {"status": "unlocked"}
    for downstream in PHASES[phase_idx + 1 :]:
        did = downstream["id"]
        dpf = phase_file(did)
        if dpf.exists():
            dpf.unlink()
        manifest["phases"][did] = {"status": "locked"}

    save_manifest(manifest)

    console.print(f"[green]Phase '{phase_info['name']}' has been reset.[/green]")
    if phase_idx + 1 < len(PHASES):
        count = len(PHASES) - phase_idx - 1
        console.print(f"[dim]{count} downstream phase(s) re-locked.[/dim]")


# Aliases for top-level commands to save typing
app.command(name="i", hidden=True)(init)
app.command(name="s", hidden=True)(status)
app.command(name="r", hidden=True)(run)
app.command(name="e", hidden=True)(export)
app.command(name="x", hidden=True)(reset)
app.command(name="ed", hidden=True)(edit)


if __name__ == "__main__":
    app()
