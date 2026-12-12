from __future__ import annotations

from ..materials.brief import build_brief as build_v1_brief
from ..materials.workspace import sha256_json
from .workspace import GuideWorkspace


def build_guide_brief(workspace: GuideWorkspace, lesson_key: str) -> dict:
    plan = workspace.load_plan()
    decision = next(
        (item for item in plan.decisions if item.base_lesson_import_key == lesson_key),
        None,
    )
    if decision is None:
        raise KeyError(f"lesson is missing from guide plan: {lesson_key}")
    if decision.decision != "guide":
        raise ValueError(f"lesson is not selected for a guide: {lesson_key}")
    source = build_v1_brief(workspace, lesson_key)
    body = {
        "schema_version": "guide-brief-v2",
        "course_import_key": source["course_import_key"],
        "module_import_key": source["module_import_key"],
        "base_lesson_import_key": source["base_lesson_import_key"],
        "guide_key": f"{lesson_key}-guide",
        "covered_unit_import_keys": decision.covered_unit_import_keys,
        "title": source["title"],
        "objective": source["slo"],
        "required_concept_ids": source["required_concept_ids"],
        "concepts": source["concepts"],
        "graph_relationships": source["graph_relationships"],
        "curriculum_summaries": source["curriculum_summaries"],
        "source_excerpts": source["source_excerpts"],
        "source_images": source["source_images"],
        "target_duration_minutes": decision.target_duration_minutes,
        "suggested_block_types": decision.suggested_block_types,
        "expected_asset_kinds": decision.expected_asset_kinds,
        "selection_reasons": decision.reasons,
        "terminology_rule": source["terminology_rule"],
        "content_rules": [
            "Build a mental model for a curious beginner before practice.",
            "Do not reproduce, paraphrase, or answer quiz questions.",
            "Interactive blocks must retain a complete static fallback.",
            "Use only typed blocks; never emit executable code.",
        ],
    }
    return {**body, "brief_hash": sha256_json(body)}
