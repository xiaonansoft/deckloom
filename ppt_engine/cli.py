"""Rich CLI (`deckloom`) for headless automation, Agent workflows, and launching the Web Studio."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer
import uvicorn
from rich.console import Console
from rich.table import Table

from .config import load_settings, save_settings
from .schemas import ColorPalette, DeckOptions
from .workflow import PPTWorkflowEngine

app = typer.Typer(
    name="deckloom",
    help="DeckLoom — Anti-AI-Slop Slide Engine, Agent Skill, and Presentation Studio",
    no_args_is_help=True,
)
console = Console()


def _build_engine(api_key: Optional[str] = None, data_dir: Optional[Path] = None) -> PPTWorkflowEngine:
    settings = load_settings(data_dir)
    if api_key:
        settings.gemini_api_key = api_key
    return PPTWorkflowEngine(settings)


@app.command("config")
def show_or_set_config(
    provider: Optional[str] = typer.Option(None, "--provider", help="Provider: gemini | volcengine"),
    api_key: Optional[str] = typer.Option(None, "--api-key", help="Save GEMINI_API_KEY to local config"),
    ark_api_key: Optional[str] = typer.Option(None, "--ark-api-key", help="Save Volcengine ARK_API_KEY to local config"),
    base_url: Optional[str] = typer.Option(None, "--base-url", help="Optional custom Gemini API Base URL"),
    text_model: Optional[str] = typer.Option(None, "--text-model", help="Text/outline model ID"),
    vision_model: Optional[str] = typer.Option(None, "--vision-model", help="Vision/localization model ID"),
    image_model: Optional[str] = typer.Option(None, "--image-model", help="Image generation/inpainting model ID"),
) -> None:
    """View or update local provider API keys and model configuration."""
    settings = load_settings()
    changed = False
    if provider is not None:
        if provider not in ("gemini", "volcengine"):
            console.print(f"[red]Unsupported provider: {provider} (choose: gemini | volcengine)[/red]")
            raise typer.Exit(code=2)
        settings.provider = provider  # type: ignore[assignment]
        changed = True
    if api_key is not None:
        settings.gemini_api_key = api_key.strip()
        changed = True
    if ark_api_key is not None:
        settings.ark_api_key = ark_api_key.strip()
        changed = True
    if base_url is not None:
        settings.gemini_base_url = base_url.strip()
        changed = True
    if text_model:
        settings.text_model = text_model.strip()
        changed = True
    if vision_model:
        settings.vision_model = vision_model.strip()
        changed = True
    if image_model:
        settings.image_model = image_model.strip()
        changed = True
    if changed:
        save_settings(settings)
        console.print("[green]Configuration saved.[/green]")
    console.print_json(data=settings.masked_dict())


@app.command("projects")
def list_projects() -> None:
    """List all local DeckLoom projects."""
    engine = _build_engine()
    projects = engine.store.list_projects()
    if not projects:
        console.print("[dim]No projects yet. Run `deckloom paper`, `deckloom pipeline`, or `deckloom serve` to start.[/dim]")
        return
    tbl = Table(title="DeckLoom Projects")
    tbl.add_column("Project ID", style="cyan")
    tbl.add_column("Name", style="bold")
    tbl.add_column("Slides", justify="right")
    tbl.add_column("Rendered", justify="right", style="green")
    tbl.add_column("Style", style="magenta")
    for p in projects:
        done = sum(1 for s in p.pages if s.generated_image_path)
        tbl.add_row(p.id, p.name, str(len(p.pages)), str(done), p.options.preset_style)
    console.print(tbl)


@app.command("outline")
def cmd_outline(
    theme: str = typer.Argument(..., help="Presentation topic or title"),
    pages: int = typer.Option(10, "--pages", "-n", help="Target slide count"),
    requirements: str = typer.Option("", "--req", "-r", help="Content requirements or outline constraints"),
    style: str = typer.Option("Swiss Editorial", "--style", "-s", help="Preset style"),
    search: bool = typer.Option(True, "--search/--no-search", help="Enable web search grounding"),
    api_key: Optional[str] = typer.Option(None, "--api-key"),
) -> None:
    """Step 1: Generate a structured outline and slide prompts from a topic."""
    engine = _build_engine(api_key)
    opts = DeckOptions(preset_style=style, use_google_search=search)
    with console.status("[cyan]Structuring outline and slide design plan…[/cyan]"):
        proj = engine.create_from_outline(theme, page_count=pages, requirements=requirements, options=opts)
    console.print(f"[green]Created project:[/green] {proj.id} ({proj.name}) — {len(proj.pages)} slides")
    for idx, s in enumerate(proj.pages, 1):
        console.print(f"  {idx:02d}. [bold]{s.title}[/bold]")


@app.command("split")
def cmd_split(
    input_file: Path = typer.Argument(..., exists=True, help="Path to Markdown / text / Word (.docx) file"),
    style: str = typer.Option("Swiss Editorial", "--style", "-s"),
    apply_layers: bool = typer.Option(False, "--apply-layers", help="Apply recommended layered render modes automatically"),
    api_key: Optional[str] = typer.Option(None, "--api-key"),
) -> None:
    """Split Markdown, plain text, or Word (.docx) into structured slide cards."""
    engine = _build_engine(api_key)
    opts = DeckOptions(preset_style=style)
    raw = input_file.read_bytes()
    is_docx = input_file.suffix.lower() == ".docx"
    text_payload: Optional[str] = None
    if not is_docx:
        try:
            text_payload = raw.decode("utf-8")
        except UnicodeDecodeError:
            try:
                text_payload = raw.decode("gb18030")
            except UnicodeDecodeError as exc:
                console.print(f"[red]Unable to decode text file encoding (convert to UTF-8): {exc}[/red]")
                raise typer.Exit(code=2) from exc
    with console.status("[cyan]Splitting document into slides and planning layer strategies…[/cyan]"):
        proj = engine.create_from_text_or_word(
            docx_bytes=raw if is_docx else None,
            text=text_payload,
            project_name=input_file.stem,
            options=opts,
        )
        if apply_layers:
            proj = engine.apply_recommended_layer_modes(proj.id)
    console.print(f"[green]Created project:[/green] {proj.id} ({proj.name}) — {len(proj.pages)} slides")
    for idx, s in enumerate(proj.pages, 1):
        rec = s.layer_plan.recommended_mode if s.layer_plan else "raster_editable"
        console.print(f"  {idx:02d}. [rec:{rec}] [bold]{s.title}[/bold]")


@app.command("import-pdf")
def cmd_import_pdf(
    pdf_file: Path = typer.Argument(..., exists=True, help="Path to source PDF deck"),
    style: str = typer.Option("Swiss Editorial", "--style", "-s"),
    api_key: Optional[str] = typer.Option(None, "--api-key"),
) -> None:
    """Import an existing PDF deck for figure-preserving redesign."""
    engine = _build_engine(api_key)
    opts = DeckOptions(preset_style=style)
    proj = engine.create_from_pdf_or_images(
        pdf_bytes=pdf_file.read_bytes(),
        project_name=pdf_file.stem,
        options=opts,
    )
    console.print(f"[green]Imported PDF project:[/green] {proj.id} — {len(proj.pages)} slides")


@app.command("paper")
def cmd_paper(
    source: str = typer.Argument(..., help="Local paper PDF path OR ArXiv URL / ID (e.g. 1706.03762)"),
    talk_format: str = typer.Option("conference_oral", "--format", "-f", help="conference_oral | group_meeting | lightning_pitch"),
    pages: int = typer.Option(10, "--pages", "-n", help="Target slide count"),
    style: str = typer.Option("Swiss Editorial", "--style", "-s"),
    language: str = typer.Option("en", "--lang", "-l"),
    export_native: bool = typer.Option(False, "--export", help="Immediately export 100% pure native Swiss Editorial .pptx (0 image tokens, instant)"),
    export_html: bool = typer.Option(False, "--html", help="Immediately export auto-matched interactive HTML/Tailwind editorial deck"),
    api_key: Optional[str] = typer.Option(None, "--api-key"),
) -> None:
    """Research Paper Workflow: turn an ArXiv paper or PDF into a defense deck with untouched figures & speaker notes."""
    engine = _build_engine(api_key)
    opts = DeckOptions(preset_style=style, language="zh" if language == "zh" else "en")
    p = Path(source)
    with console.status("[cyan]Extracting paper text, figures, and structuring defense deck…[/cyan]"):
        if p.exists() and p.is_file():
            proj = engine.create_from_paper(
                pdf_bytes=p.read_bytes(),
                talk_format=talk_format,  # type: ignore[arg-type]
                page_count=pages,
                project_name=p.stem,
                options=opts,
            )
        else:
            proj = engine.create_from_paper(
                arxiv_url=source,
                talk_format=talk_format,  # type: ignore[arg-type]
                page_count=pages,
                options=opts,
            )
    figs = sum(len(s.asset_paths) for s in proj.pages)
    console.print(f"[green]Created paper defense deck:[/green] {proj.id} ({proj.name}) — {len(proj.pages)} slides, {figs} bound figure(s)")
    for idx, s in enumerate(proj.pages, 1):
        fig_tag = f" [+{len(s.asset_paths)} fig]" if s.asset_paths else ""
        console.print(f"  {idx:02d}. [bold]{s.title}[/bold]{fig_tag}")
    if export_native:
        out_path = engine.export_project(proj.id, mode="native_editorial_pptx")
        console.print(f"[bold green]Exported pure native PPTX:[/bold green] {out_path}")
    if export_html:
        out_path = engine.export_project(proj.id, mode="html_editorial")
        console.print(f"[bold green]Exported HTML editorial deck:[/bold green] {out_path}")


@app.command("clone-style")
def cmd_clone_style(
    project_id: str = typer.Argument(..., help="Target project ID"),
    reference_file: Path = typer.Argument(..., exists=True, help="Reference image or PDF path"),
    api_key: Optional[str] = typer.Option(None, "--api-key"),
) -> None:
    """Analyze a reference image/PDF and extract visual style DNA, palette, and region crops."""
    engine = _build_engine(api_key)
    with console.status("[cyan]Extracting visual style DNA, color palette, and reference crops…[/cyan]"):
        gene = engine.analyze_style_reference(
            project_id,
            file_bytes=reference_file.read_bytes(),
            filename=reference_file.name,
        )
    console.print(f"[green]Style cloning enabled:[/green] tone={gene.background_tone}, regions={len(gene.regions)}, palette={gene.palette}")


@app.command("generate")
def cmd_generate(
    project_id: str = typer.Argument(..., help="Project ID"),
    regenerate: bool = typer.Option(False, "--regenerate", help="Force re-rendering slides that already have images"),
    api_key: Optional[str] = typer.Option(None, "--api-key"),
) -> None:
    """Step 2: Render 2K slide visuals for a project."""
    engine = _build_engine(api_key)

    def _on_progress(msg: str, done: int, total: int) -> None:
        console.print(f"  [{done}/{total}] {msg}")

    proj = engine.generate_slides(project_id, regenerate_existing=regenerate, progress_cb=_on_progress)
    ok = sum(1 for p in proj.pages if p.status == "done")
    err = sum(1 for p in proj.pages if p.status == "error")
    console.print(f"[green]Rendering complete:[/green] {ok} succeeded, {err} failed.")


@app.command("export")
def cmd_export(
    project_id: str = typer.Argument(..., help="Project ID"),
    mode: str = typer.Option(
        "html_editorial",
        "--mode",
        "-m",
        help="html_editorial | native_editorial_pptx | native_layered_pptx | editable_pptx | reconstruct_pptx | image_pptx | pdf",
    ),
    local_erase_only: bool = typer.Option(False, "--local-erase", help="Use local gradient erasure only (skip AI inpainting)"),
    api_key: Optional[str] = typer.Option(None, "--api-key"),
) -> None:
    """Step 3: Export HTML Editorial deck, pure native PPTX, layered PPTX, or PDF."""
    engine = _build_engine(api_key)

    def _cb(done: int, total: int, msg: str) -> None:
        console.print(f"  [{done}/{total}] {msg}")

    out_path = engine.export_project(
        project_id,
        mode=mode,  # type: ignore[arg-type]
        use_ai_inpaint=not local_erase_only,
        progress_cb=_cb,
    )
    console.print(f"[bold green]Export complete:[/bold green] {out_path}")


@app.command("pipeline")
def cmd_pipeline(
    theme: str = typer.Argument(..., help="Presentation topic"),
    pages: int = typer.Option(6, "--pages", "-n", help="Target slide count"),
    style: str = typer.Option("Swiss Editorial", "--style", "-s", help="Style preset"),
    requirements: str = typer.Option("", "--req", "-r", help="Content requirements"),
    reference: Optional[Path] = typer.Option(None, "--ref", help="Optional reference style image/PDF"),
    export_mode: str = typer.Option(
        "html_editorial",
        "--mode",
        "-m",
        help="html_editorial | native_editorial_pptx | native_layered_pptx | editable_pptx | reconstruct_pptx | image_pptx | pdf",
    ),
    apply_layers: bool = typer.Option(False, "--apply-layers", help="Apply recommended layered render modes automatically"),
    main_color: Optional[str] = typer.Option(None, "--main-color", help="Primary color #RRGGBB"),
    bg_color: Optional[str] = typer.Option(None, "--bg-color", help="Background color #RRGGBB"),
    accent_color: Optional[str] = typer.Option(None, "--accent-color", help="Accent color #RRGGBB"),
    api_key: Optional[str] = typer.Option(None, "--api-key"),
) -> None:
    """End-to-end pipeline: outline -> optional style clone -> render -> export."""
    engine = _build_engine(api_key)
    opts = DeckOptions(preset_style=style)
    color_flags = (main_color, bg_color, accent_color)
    if any(color_flags):
        if not all(color_flags):
            console.print("[red]Please provide --main-color, --bg-color, and --accent-color together.[/red]")
            raise typer.Exit(code=2)
        opts.use_smart_color = False
        opts.color_palette = ColorPalette(main=main_color, secondary=bg_color, accent=accent_color)  # type: ignore[arg-type]

    if reference is not None and not reference.exists():
        console.print(f"[red]Reference file not found: {reference}[/red]")
        raise typer.Exit(code=2)

    console.print(f"[bold cyan]1/3 Planning {pages}-slide outline…[/bold cyan]")
    proj = engine.create_from_outline(theme, page_count=pages, requirements=requirements, options=opts)
    if apply_layers:
        proj = engine.apply_recommended_layer_modes(proj.id)
    console.print(f"    Project ID: [cyan]{proj.id}[/cyan] ({proj.name})")

    if reference:
        console.print(f"[bold cyan]    Extracting reference style: {reference.name}…[/bold cyan]")
        engine.analyze_style_reference(proj.id, file_bytes=reference.read_bytes(), filename=reference.name)

    console.print("[bold cyan]2/3 Rendering 2K slides…[/bold cyan]")
    engine.generate_slides(proj.id, progress_cb=lambda msg, d, t: console.print(f"    [{d}/{t}] {msg}"))

    console.print(f"[bold cyan]3/3 Exporting {export_mode}…[/bold cyan]")
    out_path = engine.export_project(
        proj.id,
        mode=export_mode,  # type: ignore[arg-type]
        progress_cb=lambda d, t, msg: console.print(f"    [{d}/{t}] {msg}"),
    )
    console.print(f"\n[bold green]Done! Output:[/bold green] {out_path}")


@app.command("serve")
def cmd_serve(
    host: str = typer.Option("127.0.0.1", "--host"),
    port: int = typer.Option(8765, "--port", "-p"),
    reload: bool = typer.Option(False, "--reload"),
) -> None:
    """Launch the local FastAPI backend and DeckLoom Web Studio."""
    console.print(f"[bold green]Starting DeckLoom Studio:[/bold green] http://{host}:{port}")
    uvicorn.run("server:app", host=host, port=port, reload=reload)


if __name__ == "__main__":
    app()
