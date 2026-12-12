"""Regenerate the checked-in materials-v2 JSON Schema and app contract fixtures."""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from techlingo_workflow.guides.models import (  # noqa: E402
    BundleGuide, GuideBundle, GuidePlan, LearningGuide, ManifestFile,
)
from techlingo_workflow.guides.generation import infer_assets  # noqa: E402
from techlingo_workflow.guides.render import render_html  # noqa: E402
from techlingo_workflow.guides.validate import asset_manifest_core, guide_content_core  # noqa: E402
from techlingo_workflow.materials.package import _write_deterministic_zip  # noqa: E402
from techlingo_workflow.materials.workspace import sha256_bytes, sha256_json, write_json  # noqa: E402


FIXTURES = ROOT / "tests" / "fixtures" / "materials-v2"
SCHEMA_PATH = ROOT / "schemas" / "materials-v2.schema.json"
PROVENANCE = [{
    "kind": "source_grounded",
    "source_refs": [{
        "source_file": "fixture.md", "heading": "Mental model", "line_start": 1,
        "line_end": 8, "page": None, "excerpt_hash": "2" * 64,
    }],
    "note": None,
}]


def _schema() -> dict:
    models = [GuideBundle, LearningGuide, GuidePlan]
    roots = []
    definitions = {}
    for model in models:
        root = model.model_json_schema(ref_template="#/$defs/{model}")
        for key, value in root.pop("$defs", {}).items():
            if key in definitions and definitions[key] != value:
                raise RuntimeError(f"conflicting schema definition: {key}")
            definitions[key] = value
        roots.append(root)
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://techlingo.example/schemas/materials-v2.schema.json",
        "title": "Techlingo materials-v2 learning-guide contract",
        "description": "Validates a guide bundle manifest, final learning guide, or immutable guide plan.",
        "oneOf": roots,
        "$defs": definitions,
    }


def _guide() -> LearningGuide:
    blocks = [
        {"type": "heading", "block_id": "model", "level": 2, "text": "Build the model", "provenance": PROVENANCE},
        {"type": "paragraph", "block_id": "intro", "text": "A token becomes a vector before practice begins.", "provenance": PROVENANCE},
        {"type": "definition", "block_id": "definition", "term": "Token", "definition": "A token is a unit represented by a numeric identifier.", "provenance": PROVENANCE},
        {"type": "example", "block_id": "example", "title": "A short phrase", "text": "A phrase becomes several ordered tokens.", "provenance": PROVENANCE},
        {"type": "callout", "block_id": "callout", "kind": "remember", "title": "Keep the order", "text": "Order preserves useful context.", "provenance": PROVENANCE},
        {"type": "steps", "block_id": "steps", "title": "Encode the phrase", "items": ["Split the phrase into tokens.", "Map each token to a vector."], "provenance": PROVENANCE},
        {"type": "comparison", "block_id": "comparison", "caption": "Two representations", "columns": ["Representation", "Purpose"], "rows": [["Token", "Stable identifier"], ["Vector", "Numeric relationships"]], "provenance": PROVENANCE},
        {
            "type": "uml", "block_id": "flow", "notation": "flow", "title": "Token flow",
            "alt": "A token flows into a vector representation.",
            "nodes": [{"id": "token", "label": "Token", "detail": None}, {"id": "vector", "label": "Vector", "detail": None}],
            "edges": [{"source": "token", "target": "vector", "label": "encode", "style": "solid"}],
            "provenance": PROVENANCE,
        },
        {"type": "reveal", "block_id": "reveal", "title": "Follow the transformation", "intro": "Open each stage in order.", "steps": [{"label": "Identify", "text": "Assign a token identifier."}, {"label": "Embed", "text": "Look up its vector."}], "fallback_summary": "The identifier is mapped to a vector.", "provenance": PROVENANCE},
        {
            "type": "interactive_3d", "block_id": "space", "scene_id": "fixture-space", "preset": "vector_space",
            "title": "Explore vector space", "alt": "Two related token vectors in a small vector space.",
            "long_description": "Two labeled points are connected to show a semantic relationship.",
            "objects": [
                {"id": "first", "primitive": "sphere", "label": "First vector", "position": [-1, 0, 0], "scale": [1, 1, 1], "color_role": "primary"},
                {"id": "second", "primitive": "sphere", "label": "Second vector", "position": [1, 0, 0], "scale": [1, 1, 1], "color_role": "secondary"},
            ],
            "connections": [{"source": "first", "target": "second", "label": "related"}],
            "camera": {"position": [0, 2, 7], "target": [0, 0, 0], "min_distance": 3, "max_distance": 14},
            "steps": [{"title": "Compare", "explanation": "Select each vector and compare its position.", "highlight_object_ids": ["first", "second"]}],
            "controls": ["orbit", "pinch", "select", "reset", "step"], "fallback_asset_id": "fixture-space-poster",
            "provenance": PROVENANCE,
        },
        {
            "type": "manim_clip", "block_id": "animation", "asset_id": "fixture-animation",
            "poster_asset_id": "fixture-animation-poster", "captions_asset_id": "fixture-animation-captions",
            "template": "token_flow", "title": "Watch the token flow", "alt": "A token changes into a vector.",
            "transcript": "The token identifier is mapped to a vector.", "duration_seconds": 8,
            "storyboard": [{"start_seconds": 0, "duration_seconds": 8, "caption": "Map the token to its vector.", "visual_action": "transform", "object_labels": ["Token", "Vector"]}],
            "fallback_text": "The token identifier is mapped to a vector.", "provenance": PROVENANCE,
        },
        {
            "type": "media", "block_id": "media", "asset_id": "fixture-illustration", "role": "illustration",
            "title": "Token illustration", "caption": "Optional editorial artwork.", "alt": "Editorial illustration of a token becoming a vector.",
            "editorial_brief": "A simple phone-readable token-to-vector illustration in Techlingo colors.",
            "aspect_ratio": "16:9", "optional": True, "fallback_text": "A token maps to a vector.", "provenance": PROVENANCE,
        },
        {"type": "summary", "block_id": "summary", "title": "Remember this", "points": ["Tokens are identifiers.", "Vectors carry useful numeric relationships."], "provenance": PROVENANCE},
    ]
    guide = LearningGuide(
        guide_key="fixture-lesson-guide", course_import_key="guides-fixture",
        module_import_key="fixture-module", base_lesson_import_key="fixture-lesson",
        covered_unit_import_keys=["fixture-lesson-l1", "fixture-lesson-l2", "fixture-lesson-l3"],
        locale="en", title="Tokens and vectors", objective="Explain how a token becomes a vector.",
        estimated_duration_minutes=3, concept_ids=["fixture-concept"], provenance=PROVENANCE, blocks=blocks, assets=[],
        brief_hash="1" * 64, content_hash="0" * 64, asset_manifest_hash="0" * 64,
        review={"passed": True, "selected_variant": "a", "judge": "fixture-judge", "score": 94, "issues": []},
    )
    guide = guide.model_copy(update={"assets": infer_assets(guide.blocks)})
    return guide.model_copy(update={
        "content_hash": sha256_json(guide_content_core(guide)),
        "asset_manifest_hash": sha256_json(asset_manifest_core(guide)),
    })


def main() -> None:
    SCHEMA_PATH.parent.mkdir(parents=True, exist_ok=True)
    write_json(SCHEMA_PATH, _schema())
    shutil.rmtree(FIXTURES, ignore_errors=True)
    (FIXTURES / "valid").mkdir(parents=True)
    (FIXTURES / "invalid").mkdir(parents=True)
    guide = _guide()
    write_json(FIXTURES / "valid" / "guide.json", guide.model_dump(mode="json"))
    wrong_levels = guide.model_dump(mode="json")
    wrong_levels["covered_unit_import_keys"] = ["fixture-lesson-l1"]
    write_json(FIXTURES / "invalid" / "one-level-guide.json", wrong_levels)
    unsafe = render_html(guide).replace("</body>", "<script>alert('unsafe')</script></body>")
    (FIXTURES / "invalid" / "unsafe-guide.html").write_text(unsafe, "utf-8")
    corrupt_media = guide.model_dump(mode="json")
    corrupt_media["assets"][0].update({"status": "published", "object_key": "../private/object.svg", "sha256": None, "bytes": None})
    write_json(FIXTURES / "invalid" / "corrupt-minio-metadata.json", corrupt_media)

    with tempfile.TemporaryDirectory() as temporary:
        stage = Path(temporary)
        guide_root = stage / "guides" / "fixture-lesson"
        guide_root.mkdir(parents=True)
        write_json(guide_root / "guide.json", guide.model_dump(mode="json"))
        write_json(guide_root / "assets.json", asset_manifest_core(guide))
        (guide_root / "guide.html").write_text(render_html(guide), "utf-8")
        files = []
        for path in sorted(item for item in stage.rglob("*") if item.is_file()):
            data = path.read_bytes()
            files.append(ManifestFile(path=path.relative_to(stage).as_posix(), sha256=sha256_bytes(data), bytes=len(data)))
        bundled = BundleGuide(
            guide_key=guide.guide_key, base_lesson_import_key=guide.base_lesson_import_key,
            module_import_key=guide.module_import_key, covered_unit_import_keys=guide.covered_unit_import_keys,
            guide_path="guides/fixture-lesson/guide.json", preview_path="guides/fixture-lesson/guide.html",
            content_hash=guide.content_hash, asset_manifest_hash=guide.asset_manifest_hash,
        )
        core = {
            "schema_version": "materials-v2", "course_import_key": "guides-fixture",
            "guide_bundle_version": 1, "locale": "en", "theme_version": "techlingo-guide-v1",
            "runtime_version": "guide-runtime-v1", "curriculum_contract_hash": "3" * 64,
            "plan_hash": "4" * 64, "guides": [bundled.model_dump(mode="json")],
            "files": [item.model_dump(mode="json") for item in files],
        }
        manifest = GuideBundle(**core, content_address=sha256_json(core))
        write_json(stage / "manifest.json", manifest.model_dump(mode="json"))
        write_json(FIXTURES / "valid" / "manifest.json", manifest.model_dump(mode="json"))
        missing_runtime = manifest.model_dump(mode="json")
        missing_runtime.pop("runtime_version")
        write_json(FIXTURES / "invalid" / "missing-runtime-manifest.json", missing_runtime)
        _write_deterministic_zip(stage, FIXTURES / "materials-v2-fixture.zip")


if __name__ == "__main__":
    main()
