from __future__ import annotations

import os
from pathlib import Path

import typer

from .backends import preflight_backend, resolve_backend_name, resolve_model_label
from .materials.generation import LLMVariantGenerator, TemplateVariantGenerator, build_lesson
from .materials.package import package_materials, validate_workspace
from .materials.selection import plan_materials
from .materials.workspace import MaterialsWorkspace
from .workspace import WorkspaceError


materials_app = typer.Typer(no_args_is_help=True, help="Independent materials-v1 learning-materials pipeline.")


def _workspace(path: Path, *, require: bool = True) -> MaterialsWorkspace:
    try:
        workspace = MaterialsWorkspace(path)
        return workspace.require() if require else workspace
    except WorkspaceError as exc:
        raise typer.BadParameter(str(exc))


@materials_app.command("plan")
def plan(workspace: Path = typer.Argument(..., help="Course workspace directory.")) -> None:
    """Score base lessons deterministically and write materials/selection.json."""
    output = plan_materials(_workspace(workspace, require=False))
    typer.echo(
        f"Selected {output['summary']['selected']}/{output['summary']['base_lessons']} base lessons "
        f"(minimum target {output['summary']['minimum_target']}, threshold {output['selection_policy']['threshold']})."
    )
    for row in output["lessons"]:
        mark = "SELECT" if row["selected"] else "skip"
        typer.echo(f"  [{mark:6}] {row['score']:3}  {row['key']}  ({row['selection_method']})")
    for warning in output["warnings"]:
        typer.echo(f"WARNING: {warning}")
    typer.echo(f"Selection report: {_workspace(workspace).selection_path}")


def _generator(materials: MaterialsWorkspace):
    if os.getenv("TECHLINGO_MATERIALS_OFFLINE") == "1":
        return TemplateVariantGenerator()
    cfg = materials.load_config()
    backend = resolve_backend_name(cfg.backend)
    failures = [(name, detail) for name, ok, detail in preflight_backend(backend) if not ok]
    if failures:
        raise typer.BadParameter(
            f"Backend '{backend}' failed preflight:\n" + "\n".join(f"  - {name}: {detail}" for name, detail in failures)
        )
    return LLMVariantGenerator(resolve_model_label(backend, cfg.model_id))


@materials_app.command("build")
def build(
    workspace: Path = typer.Argument(..., help="Course workspace directory."),
    lesson: str | None = typer.Option(None, "--lesson", help="Build one selected base lesson key."),
) -> None:
    """Generate and validate all three alternatives atomically per selected lesson."""
    materials = _workspace(workspace)
    selection = materials.load_selection()
    keys = [row["key"] for row in selection["lessons"] if row["selected"]]
    if lesson:
        keys = [lesson]
    generator = _generator(materials)
    failed = 0
    for key in keys:
        typer.echo(f"Building {key}: variants A, B, and C")
        try:
            output = build_lesson(materials, key, generator)
            typer.echo(f"  OK {output}")
        except Exception as exc:
            failed += 1
            typer.echo(f"  FAIL {key}: {exc}")
    if failed:
        typer.echo("Previous valid drafts were preserved for every failed lesson build.")
        raise typer.Exit(1)


@materials_app.command("validate")
def validate(workspace: Path = typer.Argument(..., help="Course workspace directory.")) -> None:
    """Run all materials-v1 validation gates without invoking an LLM."""
    report = validate_workspace(_workspace(workspace))
    typer.echo(
        f"Materials validation: {'valid' if report['valid'] else 'BLOCKED'}; "
        f"{report['built_lessons']}/{report['selected_lessons']} selected lessons built"
    )
    for error in report["errors"]:
        typer.echo(f"  ERROR: {error}")
    for warning in report["warnings"]:
        typer.echo(f"  WARNING: {warning}")
    if not report["valid"]:
        raise typer.Exit(1)


@materials_app.command("package")
def package(
    workspace: Path = typer.Argument(..., help="Course workspace directory."),
    version: int = typer.Option(..., "--version", min=1, help="Material bundle version."),
) -> None:
    """Write a deterministic, content-addressed materials-v1 ZIP."""
    try:
        output = package_materials(_workspace(workspace), version)
    except ValueError as exc:
        typer.echo(f"ERROR: {exc}")
        raise typer.Exit(1)
    typer.echo(f"Bundle: {output}")


@materials_app.command("status")
def status(workspace: Path = typer.Argument(..., help="Course workspace directory.")) -> None:
    """Show selected, built, failed, and package state."""
    materials = _workspace(workspace)
    selection = materials.load_selection()
    selected = [row["key"] for row in selection["lessons"] if row["selected"]]
    failures = materials.load_failures()
    built = [key for key in selected if materials.lesson_dir(key).is_dir()]
    typer.echo(f"Materials: {len(selected)} selected, {len(built)} built, {len(failures)} recorded failures")
    for key in selected:
        state = "failed" if key in failures else "built" if key in built else "pending"
        typer.echo(f"  [{state:7}] {key}")
    bundles = sorted(materials.dist_dir.glob("materials-v1-*.zip"))
    typer.echo(f"Bundles: {len(bundles)}")
    for bundle in bundles:
        typer.echo(f"  - {bundle.name}")
