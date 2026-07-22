from __future__ import annotations

import json
from pathlib import Path
from zipfile import ZipFile

import pytest
import yaml
from jsonschema import Draft202012Validator

from techlingo_workflow.materials.brief import build_brief, duration_profile
from techlingo_workflow.materials.generation import TemplateVariantGenerator, build_lesson
from techlingo_workflow.materials.models import MaterialBundle, MaterialVariant
from techlingo_workflow.materials.package import package_materials, validate_workspace
from techlingo_workflow.materials.render import render_html
from techlingo_workflow.materials.selection import plan_materials
from techlingo_workflow.materials.validate import validate_variant
from techlingo_workflow.materials.workspace import MaterialsWorkspace


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix in {".yaml", ".yml"}:
        path.write_text(yaml.safe_dump(data, sort_keys=False), "utf-8")
    elif isinstance(data, str):
        path.write_text(data, "utf-8")
    else:
        path.write_text(json.dumps(data, indent=2) + "\n", "utf-8")


@pytest.fixture()
def material_course(tmp_path: Path) -> Path:
    root = tmp_path / "fixture-course"
    _write(root / "course.yaml", {
        "schema_version": "course-workspace-v1", "id": "fixture-course", "title": "Fixture Course",
        "difficulty": "beginner", "locale": "en", "backend": "codex", "model_id": None, "workflow": {},
    })
    modules = []
    concepts = []
    for module_number in (1, 2):
        module_key = f"module-{module_number}"
        source_name = f"{module_number}. Module.md"
        source_lines = [f"# Module {module_number}"]
        lessons = []
        for lesson_number in (1, 2):
            key = f"lesson-{module_number}-{lesson_number}"
            concept_ids = [f"{key}-concept-a", f"{key}-concept-b"]
            lessons.append({
                "key": key, "title": f"Lesson {module_number}.{lesson_number}",
                "slo": f"Explain the mechanism and choose the correct use for lesson {module_number}.{lesson_number}.",
                "concepts": concept_ids,
            })
            source_lines += [
                f"\n## Lesson {module_number}.{lesson_number}",
                f"Concept A for lesson {module_number}.{lesson_number} explains a mechanism in a worked scenario.",
                f"Concept B for lesson {module_number}.{lesson_number} supports a decision and is easy to confuse with concept A.",
            ]
            for index, concept_id in enumerate(concept_ids):
                concepts.append({
                    "id": concept_id, "label": f"Concept {'A' if index == 0 else 'B'} for lesson {module_number}.{lesson_number}",
                    "summary": f"A grounded curriculum summary for {concept_id} with enough detail to teach accurately.",
                    "depth": "mechanism" if index == 0 else "decision",
                    "confusable_with": [concept_ids[1 - index]], "source": {"file": source_name, "heading": f"Lesson {module_number}.{lesson_number}"},
                    "lessons": [key], "prerequisites": [], "provenance": "generated", "pinned": False, "status": "active",
                })
            _write(root / "bank" / f"{key}.json", {
                "schema_version": "exercise-bank-v1", "lesson": key, "module": module_key,
                "items": [{
                    "item_key": f"{key}/q", "concept_id": concept_ids[0], "rung": 1, "variant": 1,
                    "payload": {"prompt": f"SECRET QUIZ QUESTION FOR {key} MUST NEVER ENTER MATERIALS"},
                    "payload_hash": "0" * 64, "provenance": "generated", "pinned": False, "status": "active",
                    "source_hash": None, "telemetry": {},
                }],
                "flashcards": [{"front": f"Recall {key}", "back": "A safe flashcard fact", "hint": None}],
            })
        modules.append({
            "key": module_key, "title": f"Module {module_number}", "source_file": source_name,
            "authored": False, "lessons": lessons,
        })
        _write(root / "sources" / source_name, "\n".join(source_lines) + "\n")
    _write(root / "curriculum.yaml", {"schema_version": "curriculum-v1", "modules": modules})
    _write(root / "graph" / "concepts.yaml", {"schema_version": "concept-graph-v1", "concepts": concepts})
    return root


def test_duration_profiles_are_exact() -> None:
    assert duration_profile("simple") == {"a": 2, "b": 3, "c": 4}
    assert duration_profile("medium") == {"a": 3, "b": 4, "c": 6}
    assert duration_profile("complex") == {"a": 4, "b": 6, "c": 8}


def test_selection_is_deterministic_and_covers_every_module(material_course: Path) -> None:
    workspace = MaterialsWorkspace(material_course)
    first = plan_materials(workspace)
    first_bytes = workspace.selection_path.read_bytes()
    second = plan_materials(workspace)
    assert workspace.selection_path.read_bytes() == first_bytes
    assert first == second
    assert first["summary"]["selected"] >= first["summary"]["minimum_target"]
    for module in {row["module_key"] for row in first["lessons"]}:
        assert any(row["selected"] for row in first["lessons"] if row["module_key"] == module)


def test_force_exclude_wins_and_warns_about_coverage(material_course: Path) -> None:
    workspace = MaterialsWorkspace(material_course)
    workspace.initialize()
    cfg = workspace.load_config().model_copy(update={
        "force_include": ["lesson-1-1"],
        "force_exclude": ["lesson-1-1", "lesson-1-2"],
    })
    workspace.config_path.write_text(yaml.safe_dump(cfg.model_dump(mode="json"), sort_keys=False), "utf-8")
    output = plan_materials(workspace)
    assert not next(row for row in output["lessons"] if row["key"] == "lesson-1-1")["selected"]
    assert any("module coverage" in warning for warning in output["warnings"])


def test_brief_has_exact_sources_graph_flashcards_and_no_quiz_input(material_course: Path) -> None:
    workspace = MaterialsWorkspace(material_course)
    selection = plan_materials(workspace)
    key = next(row["key"] for row in selection["lessons"] if row["selected"])
    brief = build_brief(workspace, key)
    encoded = json.dumps(brief)
    assert brief["source_excerpts"]
    excerpt = brief["source_excerpts"][0]
    source = (material_course / "sources" / excerpt["source_file"]).read_text("utf-8").splitlines()
    assert excerpt["text"] == "\n".join(source[excerpt["line_start"] - 1:excerpt["line_end"]]).strip()
    assert brief["graph_relationships"] and brief["flashcards"] and brief["curriculum_summaries"]
    assert "SECRET QUIZ QUESTION" not in encoded


def test_generation_writes_exactly_three_reviewed_variants(material_course: Path) -> None:
    workspace = MaterialsWorkspace(material_course)
    selection = plan_materials(workspace)
    key = next(row["key"] for row in selection["lessons"] if row["selected"])
    root = build_lesson(workspace, key, TemplateVariantGenerator())
    assert sorted(path.name for path in (root / "variants").glob("*.json")) == ["a.json", "b.json", "c.json"]
    brief = json.loads((root / "brief.json").read_text("utf-8"))
    for variant_id in ("a", "b", "c"):
        variant = MaterialVariant.model_validate_json((root / "variants" / f"{variant_id}.json").read_text("utf-8"))
        assert variant.review.passed
        assert variant.estimated_duration_minutes == brief["duration_targets"][variant_id]
        assert set(variant.concept_ids) == set(brief["required_concept_ids"])
        assert all(block.provenance for block in variant.blocks)


def test_unsafe_html_and_missing_assets_are_rejected(material_course: Path) -> None:
    workspace = MaterialsWorkspace(material_course)
    selection = plan_materials(workspace)
    key = next(row["key"] for row in selection["lessons"] if row["selected"])
    brief = build_brief(workspace, key)
    import asyncio
    variant = asyncio.run(TemplateVariantGenerator().generate(brief, "a", []))
    unsafe = render_html(variant).replace("</main>", "<script>alert(1)</script></main>")
    assert any("unsafe" in error or "scripts" in error for error in validate_variant(variant, brief, html=unsafe))
    payload = variant.model_dump(mode="json")
    payload["blocks"].append({
        "type": "image", "asset_id": "missing", "caption": None, "alt": "A missing asset",
        "provenance": [{"kind": "curriculum_derived", "source_refs": [], "note": "fixture"}],
    })
    missing = MaterialVariant.model_validate(payload)
    assert "missing asset metadata: missing" in validate_variant(missing, brief)


def test_retry_exhaustion_preserves_last_valid_drafts(material_course: Path) -> None:
    workspace = MaterialsWorkspace(material_course)
    selection = plan_materials(workspace)
    key = next(row["key"] for row in selection["lessons"] if row["selected"])
    root = build_lesson(workspace, key, TemplateVariantGenerator())
    before = {path.relative_to(root): path.read_bytes() for path in root.rglob("*") if path.is_file()}

    class FailingGenerator:
        async def generate(self, brief, variant, feedback):
            raise RuntimeError("injected generator failure")

    with pytest.raises(RuntimeError, match="exhausted 3 retries"):
        build_lesson(workspace, key, FailingGenerator())
    after = {path.relative_to(root): path.read_bytes() for path in root.rglob("*") if path.is_file()}
    assert after == before
    assert key in workspace.load_failures()


def test_validation_blocks_unresolved_lessons_and_packaging_is_deterministic(material_course: Path) -> None:
    workspace = MaterialsWorkspace(material_course)
    selection = plan_materials(workspace)
    assert not validate_workspace(workspace)["valid"]
    for row in selection["lessons"]:
        if row["selected"]:
            build_lesson(workspace, row["key"], TemplateVariantGenerator())
    report = validate_workspace(workspace)
    assert report["valid"], report["errors"]
    first = package_materials(workspace, 1)
    first_bytes = first.read_bytes()
    second = package_materials(workspace, 1)
    assert second == first and second.read_bytes() == first_bytes
    with ZipFile(first) as archive:
        manifest = MaterialBundle.model_validate_json(archive.read("manifest.json"))
        assert manifest.course_import_key == "fixture-course"
        assert manifest.locale == "en"
        assert manifest.theme_version == "material-theme-v1"
        assert all(len(lesson.alternatives) == 3 for lesson in manifest.lessons)
        assert {alt.variant for lesson in manifest.lessons for alt in lesson.alternatives} == {"a", "b", "c"}


def test_formal_schema_and_app_fixture_zip() -> None:
    root = Path(__file__).parent / "fixtures" / "materials-v1"
    schema = json.loads((Path(__file__).parents[1] / "schemas" / "materials-v1.schema.json").read_text("utf-8"))
    validator = Draft202012Validator(schema)
    for name in ("manifest.json", "variant-a.json"):
        assert not list(validator.iter_errors(json.loads((root / "valid" / name).read_text("utf-8"))))
    for name in (
        "four-alternatives-manifest.json", "missing-provenance-variant.json",
        "missing-locale-theme-manifest.json",
    ):
        assert list(validator.iter_errors(json.loads((root / "invalid" / name).read_text("utf-8"))))
    with ZipFile(root / "materials-v1-fixture.zip") as archive:
        manifest = MaterialBundle.model_validate_json(archive.read("manifest.json"))
        assert manifest.locale == "en"
        assert manifest.theme_version == "material-theme-v1"
        listed = {item.path for item in manifest.files}
        assert listed == set(archive.namelist()) - {"manifest.json"}
        for item in manifest.files:
            import hashlib
            assert hashlib.sha256(archive.read(item.path)).hexdigest() == item.sha256
        import tempfile
        with tempfile.TemporaryDirectory() as temporary:
            archive.extractall(temporary)
            unpacked = Path(temporary)
            for lesson in manifest.lessons:
                lesson_root = unpacked / "lessons" / lesson.base_lesson_import_key
                brief = json.loads((lesson_root / "brief.json").read_text("utf-8"))
                for alternative in lesson.alternatives:
                    variant = MaterialVariant.model_validate_json((unpacked / alternative.material_path).read_text("utf-8"))
                    html = (unpacked / alternative.preview_path).read_text("utf-8")
                    assert not validate_variant(variant, brief, html=html, lesson_root=lesson_root)
