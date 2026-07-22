"""Regenerate the checked-in materials-v1 JSON Schema and app test fixtures."""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from techlingo_workflow.materials.models import (  # noqa: E402
    BundleAlternative, BundleLesson, ManifestFile, MaterialBundle, MaterialVariant,
)
from techlingo_workflow.materials.package import _write_deterministic_zip  # noqa: E402
from techlingo_workflow.materials.render import materialize_assets, render_html  # noqa: E402
from techlingo_workflow.materials.workspace import sha256_bytes, sha256_json, write_json  # noqa: E402


FIXTURES = ROOT / "tests" / "fixtures" / "materials-v1"
SCHEMA_PATH = ROOT / "schemas" / "materials-v1.schema.json"
SOURCE_REF = {
    "source_file": "fixture.md", "heading": "How it works", "line_start": 3,
    "line_end": 8, "page": None, "excerpt_hash": "2" * 64,
}
PROVENANCE = [{"kind": "source_grounded", "source_refs": [SOURCE_REF], "note": None}]


def _schema() -> dict:
    bundle = MaterialBundle.model_json_schema(ref_template="#/$defs/{model}")
    variant = MaterialVariant.model_json_schema(ref_template="#/$defs/{model}")
    definitions = {}
    for source in (bundle, variant):
        for key, value in source.pop("$defs", {}).items():
            if key in definitions and definitions[key] != value:
                raise RuntimeError(f"conflicting schema definition: {key}")
            definitions[key] = value
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://techlingo.example/schemas/materials-v1.schema.json",
        "title": "TechLingo materials-v1 contract",
        "description": "Validates either a materials-v1 manifest or a typed lesson alternative.",
        "oneOf": [bundle, variant],
        "$defs": definitions,
    }


def _variant(variant_id: str, brief_hash: str) -> MaterialVariant:
    style = {"a": "concise_visual", "b": "worked_examples", "c": "deeper_explanation"}[variant_id]
    blocks = [
        {"type": "heading", "level": 2, "text": "A tiny materials-v1 fixture", "provenance": PROVENANCE},
        {
            "type": "definition", "term": "Grounded alternative",
            "definition": "A typed lesson alternative whose factual content is linked to an internal source reference.",
            "provenance": PROVENANCE,
        },
        {
            "type": "summary", "title": "Summary",
            "points": ["Typed blocks constrain rendering.", "Internal provenance does not appear in learner HTML."],
            "provenance": PROVENANCE,
        },
    ]
    if variant_id == "a":
        blocks.insert(2, {
            "type": "diagram", "asset_id": "fixture-flow", "title": "Material import flow",
            "alt": "A source flows to typed blocks and then to a sanitized preview.",
            "nodes": [{"id": "source", "label": "Source"}, {"id": "blocks", "label": "Typed blocks"}, {"id": "preview", "label": "Preview"}],
            "edges": [{"source": "source", "target": "blocks", "label": None}, {"source": "blocks", "target": "preview", "label": None}],
            "provenance": PROVENANCE,
        })
    return MaterialVariant(
        variant=variant_id, style=style, title=f"Fixture alternative {variant_id.upper()}",
        estimated_duration_minutes={"a": 2, "b": 3, "c": 4}[variant_id],
        concept_ids=["fixture-concept"], blocks=blocks, assets=[],
        review={"passed": True, "reviewer": "pipeline-validator", "issues": []}, brief_hash=brief_hash,
    )


def main() -> None:
    SCHEMA_PATH.parent.mkdir(parents=True, exist_ok=True)
    write_json(SCHEMA_PATH, _schema())
    shutil.rmtree(FIXTURES, ignore_errors=True)
    (FIXTURES / "valid").mkdir(parents=True)
    (FIXTURES / "invalid").mkdir(parents=True)
    with tempfile.TemporaryDirectory() as temporary:
        stage = Path(temporary)
        lesson_root = stage / "lessons" / "fixture-lesson"
        (lesson_root / "variants").mkdir(parents=True)
        (lesson_root / "assets").mkdir()
        brief_body = {
            "schema_version": "material-brief-v1", "course_import_key": "materials-fixture",
            "module_import_key": "fixture-module", "base_lesson_import_key": "fixture-lesson",
            "level_1_unit_import_key": "fixture-lesson-l1", "title": "Fixture lesson",
            "slo": "Explain the materials-v1 fixture.", "required_concept_ids": ["fixture-concept"],
            "source_excerpts": [{**SOURCE_REF, "text": "## How it works\nA tiny exact excerpt."}],
            "complexity": "simple", "duration_targets": {"a": 2, "b": 3, "c": 4},
        }
        brief = {**brief_body, "brief_hash": sha256_json(brief_body)}
        write_json(lesson_root / "brief.json", brief)
        variants = []
        for variant_id in ("a", "b", "c"):
            variant = materialize_assets(_variant(variant_id, brief["brief_hash"]), brief, lesson_root / "assets")
            write_json(lesson_root / "variants" / f"{variant_id}.json", variant.model_dump(mode="json"))
            (lesson_root / "variants" / f"{variant_id}.html").write_text(render_html(variant), "utf-8")
            variants.append(BundleAlternative(
                variant=variant_id,
                material_path=f"lessons/fixture-lesson/variants/{variant_id}.json",
                preview_path=f"lessons/fixture-lesson/variants/{variant_id}.html",
                estimated_duration_minutes=variant.estimated_duration_minutes,
                concept_ids=variant.concept_ids, assets=variant.assets,
            ))
            if variant_id == "a":
                write_json(FIXTURES / "valid" / "variant-a.json", variant.model_dump(mode="json"))
                invalid_variant = variant.model_dump(mode="json")
                invalid_variant["blocks"][0]["provenance"] = []
                write_json(FIXTURES / "invalid" / "missing-provenance-variant.json", invalid_variant)
                (FIXTURES / "invalid" / "unsafe-preview.html").write_text(
                    render_html(variant).replace("</main>", "<script>alert('unsafe')</script></main>"), "utf-8"
                )
        payload_files = []
        for path in sorted(item for item in stage.rglob("*") if item.is_file()):
            data = path.read_bytes()
            payload_files.append(ManifestFile(
                path=path.relative_to(stage).as_posix(), sha256=sha256_bytes(data), bytes=len(data)
            ))
        lesson = BundleLesson(
            base_lesson_import_key="fixture-lesson", level_1_unit_import_key="fixture-lesson-l1",
            module_import_key="fixture-module", importance_score=88,
            selection_reasons=["fixture: deterministic contract coverage"], alternatives=variants,
        )
        core = {
            "schema_version": "materials-v1", "course_import_key": "materials-fixture",
            "material_bundle_version": 1, "locale": "en", "theme_version": "material-theme-v1",
            "curriculum_contract_hash": "3" * 64,
            "lessons": [lesson.model_dump(mode="json")],
            "files": [item.model_dump(mode="json") for item in payload_files],
        }
        manifest = MaterialBundle(**core, content_address=sha256_json(core))
        write_json(stage / "manifest.json", manifest.model_dump(mode="json"))
        write_json(FIXTURES / "valid" / "manifest.json", manifest.model_dump(mode="json"))
        invalid_manifest = manifest.model_dump(mode="json")
        invalid_manifest["lessons"][0]["alternatives"].append(
            invalid_manifest["lessons"][0]["alternatives"][0]
        )
        write_json(FIXTURES / "invalid" / "four-alternatives-manifest.json", invalid_manifest)
        missing_context = manifest.model_dump(mode="json")
        missing_context.pop("locale")
        missing_context.pop("theme_version")
        write_json(FIXTURES / "invalid" / "missing-locale-theme-manifest.json", missing_context)
        _write_deterministic_zip(stage, FIXTURES / "materials-v1-fixture.zip")


if __name__ == "__main__":
    main()
