from __future__ import annotations

import os
import webbrowser
from pathlib import Path

import typer

from .backends import preflight_backend, resolve_backend_name, resolve_model_label
from .guides.generation import (
    DeterministicGuideJudge,
    LLMGuideAuthor,
    LLMGuideJudge,
    TemplateGuideAuthor,
    build_guide,
    edit_guide_block,
    select_guide_draft,
)
from .guides.media import render_media
from .guides.package import package_guides, validate_workspace
from .guides.planner import HeuristicGuidePlanner, LLMGuidePlanner, plan_guides
from .guides.preview import write_preview_index
from .guides.publish import MinioPublisher, publish_assets
from .guides.workspace import GuideWorkspace
from .workspace import WorkspaceError


guides_app = typer.Typer(no_args_is_help=True, help="materials-v2 learning-guide planning, authoring, media, and packaging.")


def _workspace(path: Path, *, require: bool = True) -> GuideWorkspace:
    try:
        result = GuideWorkspace(path)
        return result.require() if require else result
    except WorkspaceError as exc:
        raise typer.BadParameter(str(exc))


def _offline(value: bool) -> bool:
    return value or os.getenv("TECHLINGO_GUIDES_OFFLINE") == "1"


def _model_label(workspace: GuideWorkspace) -> str:
    config = workspace.load_config()
    backend = resolve_backend_name(config.backend)
    failures = [(name, detail) for name, ok, detail in preflight_backend(backend) if not ok]
    if failures:
        raise typer.BadParameter(
            f"Backend '{backend}' failed preflight:\n" + "\n".join(f"  - {name}: {detail}" for name, detail in failures)
        )
    return resolve_model_label(backend, config.model_id)


@guides_app.command("plan")
def plan(
    workspace: Path = typer.Argument(..., help="Course workspace directory."),
    replan: bool = typer.Option(False, "--replan", help="Re-run planning even when the immutable input hash is unchanged."),
    offline: bool = typer.Option(False, "--offline", help="Use deterministic pedagogy rules instead of an LLM planner."),
) -> None:
    guides = _workspace(workspace, require=False)
    guides.initialize()
    planner = HeuristicGuidePlanner() if _offline(offline) else LLMGuidePlanner(_model_label(guides))
    result = plan_guides(guides, planner, replan=replan)
    selected = [item for item in result.decisions if item.decision == "guide"]
    typer.echo(f"Guide plan: {len(selected)}/{len(result.decisions)} lessons selected by {result.planner}")
    for item in result.decisions:
        mark = "GUIDE" if item.decision == "guide" else "skip"
        typer.echo(f"  [{mark:5}] {item.evidence.deterministic_score:3}  {item.base_lesson_import_key}")
    for warning in result.warnings:
        typer.echo(f"WARNING: {warning}")
    typer.echo(f"Plan: {guides.plan_path}")


@guides_app.command("build")
def build(
    workspace: Path = typer.Argument(..., help="Course workspace directory."),
    lesson: str | None = typer.Option(None, "--lesson", help="Build one selected base lesson key."),
    module: str | None = typer.Option(None, "--module", help="Build every selected guide in one pilot module."),
    offline: bool = typer.Option(False, "--offline", help="Use deterministic author and judge implementations."),
) -> None:
    guides = _workspace(workspace)
    if lesson and module:
        raise typer.BadParameter("choose either --lesson or --module, not both")
    keys = [
        item.base_lesson_import_key for item in guides.load_plan().decisions
        if item.decision == "guide" and (module is None or item.module_import_key == module)
    ]
    if lesson:
        keys = [lesson]
    if _offline(offline):
        author, judge = TemplateGuideAuthor(), DeterministicGuideJudge()
    else:
        label = _model_label(guides)
        author, judge = LLMGuideAuthor(label), LLMGuideJudge(label)
    failures = 0
    for key in keys:
        typer.echo(f"Building {key}: drafts A/B/C → judge → final guide")
        try:
            typer.echo(f"  OK {build_guide(guides, key, author, judge)}")
        except Exception as exc:
            failures += 1
            typer.echo(f"  FAIL {key}: {exc}")
    if failures:
        typer.echo("Previous valid guide builds were preserved.")
        raise typer.Exit(1)


@guides_app.command("select-draft")
def select_draft(
    workspace: Path = typer.Argument(..., help="Course workspace directory."),
    lesson: str = typer.Option(..., "--lesson", help="Built base lesson key."),
    variant: str = typer.Option(..., "--variant", help="Candidate draft: a, b, or c."),
) -> None:
    if variant not in {"a", "b", "c"}:
        raise typer.BadParameter("variant must be a, b, or c")
    try:
        output = select_guide_draft(_workspace(workspace), lesson, variant)  # type: ignore[arg-type]
    except (OSError, ValueError) as exc:
        raise typer.BadParameter(str(exc))
    typer.echo(f"Selected draft {variant.upper()} for {lesson}: {output / 'guide.json'}")


@guides_app.command("edit-block")
def edit_block(
    workspace: Path = typer.Argument(..., help="Course workspace directory."),
    lesson: str = typer.Option(..., "--lesson", help="Built base lesson key."),
    block: str = typer.Option(..., "--block", help="Stable block_id."),
    field: str | None = typer.Option(None, "--field", help="Editable scalar text field."),
    value: str | None = typer.Option(None, "--value", help="Replacement text. Omit field/value to pin only."),
    unpin: bool = typer.Option(False, "--unpin", help="Remove the pin instead of preserving the block."),
) -> None:
    if (field is None) != (value is None):
        raise typer.BadParameter("--field and --value must be supplied together")
    try:
        output = edit_guide_block(
            _workspace(workspace), lesson, block, field=field, value=value, pinned=not unpin,
        )
    except (OSError, ValueError) as exc:
        raise typer.BadParameter(str(exc))
    action = "unpinned" if unpin else "edited and pinned" if field else "pinned"
    typer.echo(f"{block} {action}: {output / 'guide.json'}")


@guides_app.command("render-media")
def render_media_command(
    workspace: Path = typer.Argument(..., help="Course workspace directory."),
    lesson: str | None = typer.Option(None, "--lesson"),
    module: str | None = typer.Option(None, "--module", help="Render media for one pilot module."),
    manim: bool = typer.Option(False, "--manim", help="Also render MP4 clips with the installed Manim Community CLI."),
) -> None:
    if lesson and module:
        raise typer.BadParameter("choose either --lesson or --module, not both")
    outputs = render_media(_workspace(workspace), lesson, module_key=module, render_manim=manim)
    typer.echo(f"Rendered guide media for {len(outputs)} guide(s).")


@guides_app.command("publish-assets")
def publish_assets_command(
    workspace: Path = typer.Argument(..., help="Course workspace directory."),
    lesson: str | None = typer.Option(None, "--lesson"),
    module: str | None = typer.Option(None, "--module", help="Publish assets for one pilot module."),
) -> None:
    if lesson and module:
        raise typer.BadParameter("choose either --lesson or --module, not both")
    report = publish_assets(_workspace(workspace), MinioPublisher.from_env(), lesson, module_key=module)
    typer.echo(
        f"Assets: {report['published']} published references; "
        f"{report['uploaded']} uploaded, {report['reused']} already current."
    )


@guides_app.command("validate")
def validate(
    workspace: Path = typer.Argument(..., help="Course workspace directory."),
    module: str | None = typer.Option(None, "--module", help="Validate one pilot module before the full course."),
) -> None:
    report = validate_workspace(_workspace(workspace), module_key=module)
    typer.echo(
        f"Guides: {'valid' if report['valid'] else 'BLOCKED'}; "
        f"{report['built_guides']}/{report['selected_guides']} selected guides built"
    )
    for warning in report["warnings"]:
        typer.echo(f"  WARNING: {warning}")
    for error in report["errors"]:
        typer.echo(f"  ERROR: {error}")
    if not report["valid"]:
        raise typer.Exit(1)


@guides_app.command("preview")
def preview(
    workspace: Path = typer.Argument(..., help="Course workspace directory."),
    open_browser: bool = typer.Option(False, "--open", help="Open the generated author preview index."),
) -> None:
    output = write_preview_index(_workspace(workspace))
    typer.echo(f"Preview: {output}")
    if open_browser:
        webbrowser.open(output.resolve().as_uri())


@guides_app.command("package")
def package(
    workspace: Path = typer.Argument(..., help="Course workspace directory."),
    version: int = typer.Option(..., "--version", min=1),
) -> None:
    try:
        output = package_guides(_workspace(workspace), version)
    except ValueError as exc:
        typer.echo(f"ERROR: {exc}")
        raise typer.Exit(1)
    typer.echo(f"Bundle: {output}")


@guides_app.command("status")
def status(workspace: Path = typer.Argument(..., help="Course workspace directory.")) -> None:
    guides = _workspace(workspace)
    selected = [item.base_lesson_import_key for item in guides.load_plan().decisions if item.decision == "guide"]
    failures = guides.load_failures()
    typer.echo(f"Guides: {len(selected)} selected")
    for key in selected:
        state = "failed" if key in failures else "built" if (guides.lesson_dir(key) / "guide.json").is_file() else "pending"
        typer.echo(f"  [{state:7}] {key}")
    bundles = sorted(guides.dist_dir.glob("materials-v2-*.zip"))
    typer.echo(f"Bundles: {len(bundles)}")
