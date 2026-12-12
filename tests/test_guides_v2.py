from __future__ import annotations

import json
from pathlib import Path
from zipfile import ZipFile

import pytest
import yaml
from jsonschema import Draft202012Validator

from techlingo_workflow.guides.brief import build_guide_brief
from techlingo_workflow.guides.generation import (
    DeterministicGuideJudge,
    TemplateGuideAuthor,
    build_guide,
    edit_guide_block,
    select_guide_draft,
)
from techlingo_workflow.guides.media import render_media
from techlingo_workflow.guides.migrate import migrate_v1_variant
from techlingo_workflow.guides.models import GuideBundle, LearningGuide
from techlingo_workflow.guides.package import package_guides, validate_workspace
from techlingo_workflow.guides.planner import HeuristicGuidePlanner, plan_guides
from techlingo_workflow.guides.publish import MinioPublisher, publish_assets
from techlingo_workflow.guides.render import render_html
from techlingo_workflow.guides.runtime import GuideProgress, guide_entry_visible, should_auto_open, telemetry_event, transition
from techlingo_workflow.guides.validate import validate_guide
from techlingo_workflow.guides.workspace import GuideWorkspace
from techlingo_workflow.materials.models import MaterialVariant


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix in {".yaml", ".yml"}:
        path.write_text(yaml.safe_dump(data, sort_keys=False), "utf-8")
    elif isinstance(data, str):
        path.write_text(data, "utf-8")
    else:
        path.write_text(json.dumps(data, indent=2) + "\n", "utf-8")


@pytest.fixture()
def guide_course(tmp_path: Path) -> Path:
    root = tmp_path / "guide-course"
    _write(root / "course.yaml", {
        "schema_version": "course-workspace-v1", "id": "guide-course", "title": "Guide Course",
        "difficulty": "beginner", "locale": "en", "backend": "codex", "model_id": None, "workflow": {},
    })
    source_name = "1. Vectors.md"
    lessons = []
    concepts = []
    source = ["# Vectors and systems"]
    for lesson_number in (1, 2):
        key = f"vector-lesson-{lesson_number}"
        concept_ids = [f"{key}-tokens", f"{key}-embeddings", f"{key}-pipeline"]
        lessons.append({
            "key": key,
            "title": f"Vector token transformation {lesson_number}",
            "slo": "Explain how tokens move through a vector transformation pipeline and choose the right representation.",
            "concepts": concept_ids,
        })
        source.extend([
            f"\n## Vector token transformation {lesson_number}",
            "Tokens receive identifiers, become vectors, and move through a layered transformation pipeline.",
            "Embeddings place related meanings near one another while preserving important distinctions.",
        ])
        for index, concept_id in enumerate(concept_ids):
            concepts.append({
                "id": concept_id,
                "label": ["Token input", "Embedding vector", "Transformation pipeline"][index],
                "summary": f"Grounded explanation for {concept_id} connecting tokens, vectors, and the processing sequence.",
                "depth": "decision" if index == 2 else "mechanism",
                "confusable_with": [value for value in concept_ids if value != concept_id],
                "source": {"file": source_name, "heading": f"Vector token transformation {lesson_number}"},
                "lessons": [key], "prerequisites": [], "provenance": "generated", "pinned": False, "status": "active",
            })
        _write(root / "bank" / f"{key}.json", {
            "schema_version": "exercise-bank-v1", "lesson": key, "module": "vectors",
            "items": [{
                "item_key": f"{key}/secret/r1/v1", "concept_id": concept_ids[0], "rung": 1, "variant": 1,
                "payload": {"prompt": f"SECRET QUIZ QUESTION FOR {key} MUST NEVER ENTER A GUIDE"},
                "payload_hash": "0" * 64, "provenance": "generated", "pinned": False, "status": "active",
                "source_hash": None, "telemetry": {},
            }],
            "flashcards": [],
        })
    _write(root / "sources" / source_name, "\n".join(source) + "\n")
    _write(root / "curriculum.yaml", {
        "schema_version": "curriculum-v1",
        "modules": [{"key": "vectors", "title": "Vectors", "source_file": source_name, "authored": False, "lessons": lessons}],
    })
    _write(root / "graph" / "concepts.yaml", {"schema_version": "concept-graph-v1", "concepts": concepts})
    return root


def _planned(guide_course: Path) -> GuideWorkspace:
    workspace = GuideWorkspace(guide_course)
    plan_guides(workspace, HeuristicGuidePlanner())
    return workspace


def _build_selected(workspace: GuideWorkspace) -> list[str]:
    keys = [item.base_lesson_import_key for item in workspace.load_plan().decisions if item.decision == "guide"]
    for key in keys:
        build_guide(workspace, key, TemplateGuideAuthor(), DeterministicGuideJudge())
    return keys


def test_plan_is_immutable_grounded_and_covers_module(guide_course: Path) -> None:
    workspace = _planned(guide_course)
    first = workspace.load_plan()
    original = workspace.plan_path.read_bytes()
    second = plan_guides(workspace, HeuristicGuidePlanner())
    assert second == first
    assert workspace.plan_path.read_bytes() == original
    assert any(item.decision == "guide" for item in first.decisions)
    assert all(len(item.covered_unit_import_keys) == 3 for item in first.decisions)
    assert "SECRET QUIZ QUESTION" not in workspace.plan_path.read_text("utf-8")
    selected = next(item for item in first.decisions if item.decision == "guide")
    brief = build_guide_brief(workspace, selected.base_lesson_import_key)
    assert set(brief["required_concept_ids"]) == set(selected.concept_ids)
    assert "SECRET QUIZ QUESTION" not in json.dumps(brief)
    tampered = json.loads(workspace.plan_path.read_text("utf-8"))
    tampered["decisions"][0]["reasons"].append("Unhashed edit")
    with pytest.raises(ValueError, match="immutable content"):
        from techlingo_workflow.guides.models import GuidePlan
        GuidePlan.model_validate(tampered)


def test_force_exclude_wins_and_coverage_warning_is_preserved(guide_course: Path) -> None:
    workspace = GuideWorkspace(guide_course)
    workspace.initialize()
    config = workspace.load_config().model_copy(update={
        "force_include": ["vector-lesson-1"],
        "force_exclude": ["vector-lesson-1", "vector-lesson-2"],
    })
    workspace.config_path.write_text(yaml.safe_dump(config.model_dump(mode="json"), sort_keys=False), "utf-8")
    result = plan_guides(workspace, HeuristicGuidePlanner(), replan=True)
    assert all(item.decision == "skip" for item in result.decisions)
    assert any("prevent minimum guide coverage" in warning for warning in result.warnings)


def test_three_draft_judge_build_emits_one_safe_final_guide(guide_course: Path) -> None:
    workspace = _planned(guide_course)
    key = _build_selected(workspace)[0]
    root = workspace.lesson_dir(key)
    assert sorted(path.name for path in (root / "drafts").glob("*.json")) == ["a.json", "b.json", "c.json"]
    guide = LearningGuide.model_validate_json((root / "guide.json").read_text("utf-8"))
    assert guide.review.passed
    assert guide.covered_unit_import_keys == [f"{key}-l1", f"{key}-l2", f"{key}-l3"]
    assert {block.type for block in guide.blocks} & {"uml", "reveal", "interactive_3d", "manim_clip"}
    assert "SECRET QUIZ QUESTION" not in (root / "guide.json").read_text("utf-8")
    preview = (root / "guide.html").read_text("utf-8")
    assert "techlingo-guide-v1" in preview
    assert "<script" not in preview and "http://" not in preview and "https://" not in preview
    assert "default-src 'none'" in preview
    assert "Start Level 1" in preview and "Skip for now" in preview
    brief = build_guide_brief(workspace, key)
    assert validate_guide(guide, brief, html=preview, guide_root=root)[0] == []


def test_markdown_emphasis_is_safe_and_unsafe_html_is_rejected(guide_course: Path) -> None:
    workspace = _planned(guide_course)
    key = _build_selected(workspace)[0]
    root = workspace.lesson_dir(key)
    select_guide_draft(workspace, key, "a")
    guide = LearningGuide.model_validate_json((root / "guide.json").read_text("utf-8"))
    first_paragraph = next(block for block in guide.blocks if block.type == "paragraph")
    first_paragraph.text = "Use **meaning**, *context*, and `<unsafe>` safely."
    guide = guide.model_copy(update={"blocks": guide.blocks})
    from techlingo_workflow.guides.validate import asset_manifest_core, guide_content_core
    from techlingo_workflow.materials.workspace import sha256_json
    guide = guide.model_copy(update={
        "content_hash": sha256_json(guide_content_core(guide)),
        "asset_manifest_hash": sha256_json(asset_manifest_core(guide)),
    })
    preview = render_html(guide)
    assert "<strong>meaning</strong>" in preview and "&lt;unsafe&gt;" in preview
    unsafe = preview.replace("</body>", "<script>alert(1)</script></body>")
    errors, _ = validate_guide(guide, build_guide_brief(workspace, key), html=unsafe)
    assert any("unsafe" in error or "executable" in error for error in errors)
    uml = next(block for block in guide.blocks if block.type == "uml")
    uml.nodes[0].label = '<img src=x onerror="alert(1)">'
    hostile_preview = render_html(guide)
    assert '&lt;img src=x onerror=' in hostile_preview
    assert '<img src=x' not in hostile_preview


def test_pinned_blocks_survive_regeneration(guide_course: Path) -> None:
    workspace = _planned(guide_course)
    key = _build_selected(workspace)[0]
    path = workspace.lesson_dir(key) / "guide.json"
    guide = LearningGuide.model_validate_json(path.read_text("utf-8"))
    guide.blocks[0].text = "Human-approved mental model"
    guide.blocks[0].pinned = True
    from techlingo_workflow.guides.validate import asset_manifest_core, guide_content_core
    from techlingo_workflow.materials.workspace import sha256_json
    guide = guide.model_copy(update={
        "content_hash": sha256_json(guide_content_core(guide)),
        "asset_manifest_hash": sha256_json(asset_manifest_core(guide)),
    })
    path.write_text(guide.model_dump_json(indent=2), "utf-8")
    build_guide(workspace, key, TemplateGuideAuthor(), DeterministicGuideJudge())
    rebuilt = LearningGuide.model_validate_json(path.read_text("utf-8"))
    assert rebuilt.blocks[0].text == "Human-approved mental model"
    assert rebuilt.blocks[0].pinned


def test_author_can_override_draft_and_safely_edit_a_pinned_block(guide_course: Path) -> None:
    workspace = _planned(guide_course)
    key = _build_selected(workspace)[0]
    select_guide_draft(workspace, key, "b")
    selected = LearningGuide.model_validate_json((workspace.lesson_dir(key) / "guide.json").read_text("utf-8"))
    assert selected.review.selected_variant == "b"
    assert selected.review.judge == "human-override"
    assert any(block.type == "reveal" for block in selected.blocks)
    block = next(item for item in selected.blocks if item.type == "heading")
    edit_guide_block(
        workspace,
        key,
        block.block_id,
        field="text",
        value="A human-approved mental model",
    )
    edited = LearningGuide.model_validate_json((workspace.lesson_dir(key) / "guide.json").read_text("utf-8"))
    heading = next(item for item in edited.blocks if item.block_id == block.block_id)
    assert heading.text == "A human-approved mental model"
    assert heading.pinned
    assert any(item.kind == "human_edited" for item in heading.provenance)
    assert (workspace.lesson_dir(key) / "guide.html").read_text("utf-8").count("A human-approved mental model") == 1


def test_author_retry_and_duration_boundaries(guide_course: Path) -> None:
    class FlakyAuthor:
        name = "flaky-test-author"

        def __init__(self):
            self.delegate = TemplateGuideAuthor()
            self.attempts = {variant: 0 for variant in ("a", "b", "c")}

        async def generate(self, brief: dict, variant: str, feedback: list[str]):
            self.attempts[variant] += 1
            if self.attempts[variant] == 1:
                raise RuntimeError("transient author failure")
            return await self.delegate.generate(brief, variant, feedback)

    workspace = _planned(guide_course)
    key = next(item.base_lesson_import_key for item in workspace.load_plan().decisions if item.decision == "guide")
    author = FlakyAuthor()
    build_guide(workspace, key, author, DeterministicGuideJudge())
    assert author.attempts == {"a": 2, "b": 2, "c": 2}
    guide_path = workspace.lesson_dir(key) / "guide.json"
    guide = LearningGuide.model_validate_json(guide_path.read_text("utf-8"))
    from techlingo_workflow.guides.validate import asset_manifest_core, guide_content_core
    from techlingo_workflow.materials.workspace import sha256_json
    seven_minutes = guide.model_copy(update={"estimated_duration_minutes": 7})
    seven_minutes = seven_minutes.model_copy(update={
        "content_hash": sha256_json(guide_content_core(seven_minutes)),
        "asset_manifest_hash": sha256_json(asset_manifest_core(seven_minutes)),
    })
    errors, warnings = validate_guide(seven_minutes, build_guide_brief(workspace, key))
    assert not errors and any("3-6" in warning for warning in warnings)
    too_long = guide.model_dump(mode="json")
    too_long["estimated_duration_minutes"] = 9
    with pytest.raises(ValueError):
        LearningGuide.model_validate(too_long)


class FakeS3:
    def __init__(self):
        self.objects: dict[tuple[str, str], dict] = {}
        self.uploads = 0

    def head_object(self, *, Bucket: str, Key: str):
        if (Bucket, Key) not in self.objects:
            raise KeyError(Key)
        return self.objects[(Bucket, Key)]

    def upload_file(self, Filename: str, Bucket: str, Key: str, ExtraArgs: dict):
        self.uploads += 1
        self.objects[(Bucket, Key)] = {"Metadata": ExtraArgs["Metadata"]}


def test_media_render_publish_and_package_are_idempotent(guide_course: Path) -> None:
    workspace = _planned(guide_course)
    keys = _build_selected(workspace)
    original_hashes = {
        key: LearningGuide.model_validate_json((workspace.lesson_dir(key) / "guide.json").read_text("utf-8"))
        for key in keys
    }
    for key in keys:
        render_media(workspace, key)
    fake = FakeS3()
    publisher = MinioPublisher(fake, "techlingo-media")
    first = publish_assets(workspace, publisher)
    second = publish_assets(workspace, publisher)
    assert first["uploaded"] > 0
    assert second["uploaded"] == 0 and second["reused"] == first["published"]
    for key in keys:
        published_guide = LearningGuide.model_validate_json((workspace.lesson_dir(key) / "guide.json").read_text("utf-8"))
        assert published_guide.content_hash == original_hashes[key].content_hash
        assert published_guide.asset_manifest_hash != original_hashes[key].asset_manifest_hash
    report = validate_workspace(workspace)
    assert report["valid"], report["errors"]
    bundle = package_guides(workspace, 1)
    first_bytes = bundle.read_bytes()
    assert package_guides(workspace, 1).read_bytes() == first_bytes
    with ZipFile(bundle) as archive:
        manifest = GuideBundle.model_validate_json(archive.read("manifest.json"))
        assert len(manifest.guides) == len(keys)
        assert not any(name.endswith((".svg", ".mp4", ".vtt")) for name in archive.namelist())
        for bundled in manifest.guides:
            guide = LearningGuide.model_validate_json(archive.read(bundled.guide_path))
            assert all(asset.local_path is None for asset in guide.assets)
            assert all(not asset.object_key or asset.object_key.startswith("courses/guide-course/guides/") for asset in guide.assets)


def test_runtime_auto_open_skip_complete_and_privacy_safe_events() -> None:
    progress = GuideProgress(guide_key="vectors-guide")
    assert should_auto_open(progress.status, "vectors-l1", "vectors")
    assert not should_auto_open(progress.status, "vectors-l2", "vectors")
    assert not should_auto_open(progress.status, "vectors-l1", "vectors", feature_enabled=False)
    assert all(guide_entry_visible(f"vectors-l{level}", ["vectors-l1", "vectors-l2", "vectors-l3"]) for level in (1, 2, 3))
    assert not guide_entry_visible("vectors-l1", ["vectors-l1", "vectors-l2", "vectors-l3"], feature_enabled=False)
    progress = transition(progress, "open", block_id="mental-model")
    assert progress.status == "started"
    progress = transition(progress, "skip")
    assert progress.status == "skipped"
    progress = transition(progress, "complete")
    assert progress.status == "completed"
    progress = transition(progress, "skip")
    assert progress.status == "completed"
    event = telemetry_event(
        progress,
        "quiz_start",
        base_lesson_import_key="vectors",
        unit_import_key="vectors-l1",
    )
    assert event.event == "guide_quiz_started"
    assert set(event.model_dump()) == {
        "event", "guide_key", "base_lesson_import_key", "unit_import_key", "block_id", "occurred_at",
    }


def test_v2_models_publish_json_schema() -> None:
    schema = GuideBundle.model_json_schema()
    guide_schema = LearningGuide.model_json_schema()
    assert schema["properties"]["schema_version"]["const"] == "materials-v2"
    assert guide_schema["properties"]["covered_unit_import_keys"]["minItems"] == 3


def test_checked_in_schema_and_app_fixture_zip() -> None:
    root = Path(__file__).parent / "fixtures" / "materials-v2"
    schema = json.loads((Path(__file__).parents[1] / "schemas" / "materials-v2.schema.json").read_text("utf-8"))
    validator = Draft202012Validator(schema)
    for name in ("manifest.json", "guide.json"):
        assert not list(validator.iter_errors(json.loads((root / "valid" / name).read_text("utf-8"))))
    for name in ("missing-runtime-manifest.json", "one-level-guide.json", "corrupt-minio-metadata.json"):
        assert list(validator.iter_errors(json.loads((root / "invalid" / name).read_text("utf-8"))))
    guide = LearningGuide.model_validate_json((root / "valid" / "guide.json").read_text("utf-8"))
    assert {block.type for block in guide.blocks} == {
        "heading", "paragraph", "definition", "example", "callout", "steps", "comparison",
        "uml", "reveal", "interactive_3d", "manim_clip", "media", "summary",
    }
    assert guide.assets and all(asset.status == "placeholder" for asset in guide.assets)
    with pytest.raises(ValueError):
        LearningGuide.model_validate_json((root / "invalid" / "corrupt-minio-metadata.json").read_text("utf-8"))
    hostile_asset = guide.model_dump(mode="json")
    hostile_asset["assets"][0].update({
        "status": "published", "object_key": "https://attacker.invalid/object.svg",
        "media_type": "image/svg+xml", "sha256": "a" * 64, "bytes": 1,
    })
    with pytest.raises(ValueError):
        LearningGuide.model_validate(hostile_asset)
    assert "<script>" in (root / "invalid" / "unsafe-guide.html").read_text("utf-8")
    with ZipFile(root / "materials-v2-fixture.zip") as archive:
        manifest = GuideBundle.model_validate_json(archive.read("manifest.json"))
        assert manifest.theme_version == "techlingo-guide-v1"
        assert manifest.runtime_version == "guide-runtime-v1"
        assert {item.path for item in manifest.files} == set(archive.namelist()) - {"manifest.json"}


def test_materials_v1_contract_remains_importable_alongside_v2() -> None:
    from techlingo_workflow.materials.models import MATERIALS_SCHEMA, MaterialBundle

    assert MATERIALS_SCHEMA == "materials-v1"
    assert MaterialBundle.model_json_schema()["properties"]["schema_version"]["const"] == "materials-v1"


def test_two_ai_901_v1_builds_are_golden_v2_migrations() -> None:
    repository = Path(__file__).parents[1]
    course_root = repository / "courses" / "ai-901"
    # Migration hashes bind the original v1 lesson metadata.
    cases = (
        (
            "generative-ai-and-language-models",
            "2-introduction-to-generative-ai-and-agents",
            "Explain how generative AI and language models produce relevant content from language input.",
            "ea7b5fba2f7a795b0a52cf0dbeebd825d1a0dc3f160cce530b551d69b5ce53e0",
        ),
        (
            "choose-a-model-for-the-work",
            "8-get-started-with-generative-ai-and-agents",
            "Select a suitable Foundry model or prebuilt tool for a stated task and constraint.",
            "e76c26d396e896b1dc8c282c43d88a69b788abc88777fcbfd1d6d72757cb88ea",
        ),
    )
    for lesson_key, module_key, objective, expected_hash in cases:
        source = course_root / "materials" / "lessons" / lesson_key / "variants" / "a.json"
        variant = MaterialVariant.model_validate_json(source.read_text("utf-8"))
        guide = migrate_v1_variant(
            variant,
            course_import_key="ai-901",
            module_import_key=module_key,
            base_lesson_import_key=lesson_key,
            objective=objective,
        )
        assert guide.content_hash == expected_hash
        assert guide.covered_unit_import_keys == [f"{lesson_key}-l1", f"{lesson_key}-l2", f"{lesson_key}-l3"]
        preview = render_html(guide)
        assert "<script" not in preview and "default-src 'none'" in preview
        if lesson_key == "generative-ai-and-language-models":
            assert "<strong>Linguistic relationships</strong>" in preview
