from __future__ import annotations

import json
import os
import shutil
import tempfile
import zipfile
from pathlib import Path

from pydantic import ValidationError

from ..materials.selection import curriculum_contract
from ..materials.workspace import sha256_bytes, sha256_json
from .brief import build_guide_brief
from .models import BundleGuide, GuideBundle, LearningGuide, ManifestFile
from .validate import asset_manifest_core, quiz_prompts, validate_guide
from .workspace import GuideWorkspace, write_json


def validate_workspace(workspace: GuideWorkspace, module_key: str | None = None) -> dict:
    workspace.require()
    plan = workspace.load_plan()
    errors: list[str] = []
    warnings = list(plan.warnings)
    _, current_curriculum_hash = curriculum_contract(workspace.course)
    if plan.curriculum_contract_hash != current_curriculum_hash:
        errors.append("guide plan is stale: curriculum contract changed; run guides plan")
    selected = [
        item for item in plan.decisions
        if item.decision == "guide" and (module_key is None or item.module_import_key == module_key)
    ]
    failures = workspace.load_failures()
    selected_keys = {item.base_lesson_import_key for item in selected}
    for key, message in failures.items():
        if key in selected_keys:
            errors.append(f"unresolved guide build failure for {key}: {message}")
    built = 0
    for decision in selected:
        key = decision.base_lesson_import_key
        root = workspace.lesson_dir(key)
        if not root.is_dir():
            errors.append(f"selected lesson has no guide build: {key}")
            continue
        try:
            guide = LearningGuide.model_validate_json((root / "guide.json").read_text("utf-8"))
            brief = build_guide_brief(workspace, key)
            preview = (root / "guide.html").read_text("utf-8")
            asset_manifest = json.loads((root / "assets.json").read_text("utf-8"))
        except (OSError, ValueError, ValidationError) as exc:
            errors.append(f"invalid guide build for {key}: {exc}")
            continue
        if asset_manifest != asset_manifest_core(guide):
            errors.append(f"asset manifest disagrees with guide for {key}")
        guide_errors, guide_warnings = validate_guide(
            guide,
            brief,
            html=preview,
            guide_root=root,
            quiz_texts=quiz_prompts(workspace.course, key),
        )
        errors.extend(f"{key}: {message}" for message in guide_errors)
        warnings.extend(f"{key}: {message}" for message in guide_warnings)
        if not guide_errors:
            built += 1
    return {
        "schema_version": "materials-v2-validation",
        "module_import_key": module_key,
        "valid": not errors,
        "selected_guides": len(selected),
        "built_guides": built,
        "errors": errors,
        "warnings": warnings,
    }


def _deterministic_zip(source: Path, destination: Path) -> None:
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(item for item in source.rglob("*") if item.is_file()):
            info = zipfile.ZipInfo(path.relative_to(source).as_posix(), date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            info.create_system = 3
            archive.writestr(info, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)


def package_guides(workspace: GuideWorkspace, version: int) -> Path:
    report = validate_workspace(workspace)
    if not report["valid"]:
        raise ValueError("packaging blocked by validation: " + "; ".join(report["errors"][:10]))
    stage = Path(tempfile.mkdtemp(prefix=".guides-package-", dir=workspace.root))
    try:
        bundle_guides: list[BundleGuide] = []
        plan = workspace.load_plan()
        for decision in (item for item in plan.decisions if item.decision == "guide"):
            key = decision.base_lesson_import_key
            source = workspace.lesson_dir(key)
            target = stage / "guides" / key
            target.mkdir(parents=True)
            guide = LearningGuide.model_validate_json((source / "guide.json").read_text("utf-8"))
            rendered = [asset.asset_id for asset in guide.assets if asset.status == "rendered"]
            if rendered:
                raise ValueError(
                    f"packaging blocked: rendered assets must be published to MinIO or reset to placeholders: "
                    f"{key}/{', '.join(rendered)}"
                )
            public_assets = [asset.model_copy(update={"local_path": None}) for asset in guide.assets]
            public_guide = guide.model_copy(update={"assets": public_assets})
            write_json(target / "guide.json", public_guide.model_dump(mode="json"))
            write_json(target / "assets.json", asset_manifest_core(public_guide))
            shutil.copy2(source / "guide.html", target / "guide.html")
            bundle_guides.append(BundleGuide(
                guide_key=public_guide.guide_key,
                base_lesson_import_key=key,
                module_import_key=public_guide.module_import_key,
                covered_unit_import_keys=public_guide.covered_unit_import_keys,
                guide_path=f"guides/{key}/guide.json",
                preview_path=f"guides/{key}/guide.html",
                content_hash=public_guide.content_hash,
                asset_manifest_hash=public_guide.asset_manifest_hash,
            ))
        files = []
        for path in sorted(item for item in stage.rglob("*") if item.is_file()):
            data = path.read_bytes()
            files.append(ManifestFile(
                path=path.relative_to(stage).as_posix(),
                sha256=sha256_bytes(data),
                bytes=len(data),
            ))
        meta = workspace.course.load_meta()
        config = workspace.load_config()
        core = {
            "schema_version": "materials-v2",
            "course_import_key": meta.id,
            "guide_bundle_version": version,
            "locale": meta.locale,
            "theme_version": config.theme_version,
            "runtime_version": config.runtime_version,
            "curriculum_contract_hash": plan.curriculum_contract_hash,
            "plan_hash": plan.plan_hash,
            "guides": [item.model_dump(mode="json") for item in bundle_guides],
            "files": [item.model_dump(mode="json") for item in files],
        }
        manifest = GuideBundle(**core, content_address=sha256_json(core))
        write_json(stage / "manifest.json", manifest.model_dump(mode="json"))
        output = workspace.dist_dir / f"materials-v2-v{version}-{manifest.content_address[:16]}.zip"
        temporary = output.with_name(f".{output.name}.tmp")
        _deterministic_zip(stage, temporary)
        os.replace(temporary, output)
        return output
    finally:
        shutil.rmtree(stage, ignore_errors=True)
