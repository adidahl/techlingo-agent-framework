from __future__ import annotations

import json
import os
import shutil
import tempfile
import zipfile
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from .models import (
    BundleAlternative, BundleLesson, ManifestFile, MaterialBundle, MaterialVariant,
)
from .selection import curriculum_contract
from .validate import quiz_prompts, validate_variant
from .workspace import MaterialsWorkspace, sha256_bytes, sha256_json, write_json


def validate_workspace(workspace: MaterialsWorkspace) -> dict[str, Any]:
    workspace.require()
    errors: list[str] = []
    warnings: list[str] = []
    selection = workspace.load_selection()
    if selection.get("course_import_key") != workspace.course.load_meta().id:
        errors.append("unknown course identity in materials selection")
    course_keys = set(workspace.course.load_curriculum().lesson_keys())
    selected = [row for row in selection["lessons"] if row["selected"]]
    selected_keys = [row["key"] for row in selected]
    if len(selected_keys) != len(set(selected_keys)):
        errors.append("duplicate lesson identities in materials selection")
    failures = workspace.load_failures()
    for key, message in failures.items():
        if key in {row["key"] for row in selected}:
            errors.append(f"unresolved lesson build failure for {key}: {message}")
    _, current_contract_hash = curriculum_contract(workspace.course)
    if selection.get("curriculum_contract_hash") != current_contract_hash:
        errors.append("selection is stale: curriculum contract hash changed; run materials plan")
    for row in selected:
        key = row["key"]
        if key not in course_keys:
            errors.append(f"unknown lesson identity in selection: {key}")
            continue
        root = workspace.lesson_dir(key)
        if not root.is_dir():
            errors.append(f"selected lesson has no material build: {key}")
            continue
        try:
            brief = json.loads((root / "brief.json").read_text("utf-8"))
        except Exception as exc:
            errors.append(f"invalid or missing brief for {key}: {exc}")
            continue
        if brief.get("base_lesson_import_key") != key or brief.get("level_1_unit_import_key") != f"{key}-l1":
            errors.append(f"unknown course or lesson identities in brief for {key}")
        variants = sorted((root / "variants").glob("*.json")) if (root / "variants").is_dir() else []
        if [path.stem for path in variants] != ["a", "b", "c"]:
            errors.append(f"lesson {key} must contain exactly variants a, b, and c")
            continue
        prompts = quiz_prompts(workspace.course, key)
        expected_files = {"brief.json"}
        for path in variants:
            try:
                variant = MaterialVariant.model_validate_json(path.read_text("utf-8"))
                html_path = path.with_suffix(".html")
                html = html_path.read_text("utf-8")
            except (OSError, ValidationError, ValueError) as exc:
                errors.append(f"invalid variant {key}/{path.stem}: {exc}")
                continue
            expected_files.update({f"variants/{path.stem}.json", f"variants/{path.stem}.html"})
            expected_files.update(asset.path for asset in variant.assets)
            errors.extend(
                f"{key}/{path.stem}: {message}"
                for message in validate_variant(variant, brief, html=html, lesson_root=root, quiz_texts=prompts)
            )
        actual_files = {path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()}
        for extra in sorted(actual_files - expected_files):
            errors.append(f"unexpected lesson payload file for {key}: {extra}")
    warnings.extend(selection.get("warnings", []))
    return {
        "schema_version": "materials-validation-v1",
        "valid": not errors,
        "selected_lessons": len(selected),
        "built_lessons": sum(workspace.lesson_dir(row["key"]).is_dir() for row in selected),
        "errors": errors,
        "warnings": warnings,
    }


def _copy_payloads(workspace: MaterialsWorkspace, stage: Path) -> tuple[list[BundleLesson], list[ManifestFile]]:
    selection = workspace.load_selection()
    lessons: list[BundleLesson] = []
    for row in (item for item in selection["lessons"] if item["selected"]):
        key = row["key"]
        source_root = workspace.lesson_dir(key)
        target_root = stage / "lessons" / key
        shutil.copytree(source_root, target_root)
        variants: list[BundleAlternative] = []
        for variant_id in ("a", "b", "c"):
            variant = MaterialVariant.model_validate_json(
                (source_root / "variants" / f"{variant_id}.json").read_text("utf-8")
            )
            variants.append(BundleAlternative(
                variant=variant_id,
                material_path=f"lessons/{key}/variants/{variant_id}.json",
                preview_path=f"lessons/{key}/variants/{variant_id}.html",
                estimated_duration_minutes=variant.estimated_duration_minutes,
                concept_ids=variant.concept_ids,
                assets=variant.assets,
            ))
        lessons.append(BundleLesson(
            base_lesson_import_key=key,
            level_1_unit_import_key=row["level_1_unit_import_key"],
            module_import_key=row["module_key"],
            importance_score=row["score"],
            selection_reasons=row["reasons"],
            alternatives=variants,
        ))
    files = []
    for path in sorted(item for item in stage.rglob("*") if item.is_file()):
        data = path.read_bytes()
        files.append(ManifestFile(path=path.relative_to(stage).as_posix(), sha256=sha256_bytes(data), bytes=len(data)))
    return lessons, files


def _write_deterministic_zip(source: Path, destination: Path) -> None:
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(item for item in source.rglob("*") if item.is_file()):
            relative = path.relative_to(source).as_posix()
            info = zipfile.ZipInfo(relative, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            info.create_system = 3
            archive.writestr(info, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)


def package_materials(workspace: MaterialsWorkspace, version: int) -> Path:
    report = validate_workspace(workspace)
    if not report["valid"]:
        raise ValueError("packaging blocked by validation: " + "; ".join(report["errors"][:10]))
    stage = Path(tempfile.mkdtemp(prefix=".materials-package-", dir=workspace.root))
    try:
        lessons, files = _copy_payloads(workspace, stage)
        selection = workspace.load_selection()
        meta = workspace.course.load_meta()
        config = workspace.load_config()
        core = {
            "schema_version": "materials-v1",
            "course_import_key": meta.id,
            "material_bundle_version": version,
            "locale": meta.locale,
            "theme_version": config.theme_version,
            "curriculum_contract_hash": selection["curriculum_contract_hash"],
            "lessons": [lesson.model_dump(mode="json") for lesson in lessons],
            "files": [item.model_dump(mode="json") for item in files],
        }
        manifest = MaterialBundle(**core, content_address=sha256_json(core))
        write_json(stage / "manifest.json", manifest.model_dump(mode="json"))
        workspace.dist_dir.mkdir(parents=True, exist_ok=True)
        output = workspace.dist_dir / f"materials-v1-v{version}-{manifest.content_address[:16]}.zip"
        temporary = output.with_name(f".{output.name}.tmp")
        _write_deterministic_zip(stage, temporary)
        os.replace(temporary, output)
        return output
    finally:
        shutil.rmtree(stage, ignore_errors=True)
