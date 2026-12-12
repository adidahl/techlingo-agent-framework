from __future__ import annotations

import json
from collections import defaultdict
from typing import Protocol

from pydantic import Field

from ..llm import LLMClient
from ..materials.brief import build_brief as build_v1_brief
from ..materials.selection import WEIGHTS, _raw_metrics, curriculum_contract
from ..materials.workspace import sha256_json
from .models import (
    GuidePlan,
    GuidePlanDecision,
    PlannerEvidence,
    StrictModel,
)
from .workspace import GuideWorkspace, write_json


class ProposedDecision(StrictModel):
    base_lesson_import_key: str
    decision: str = Field(pattern=r"^(guide|skip)$")
    reasons: list[str] = Field(min_length=1, max_length=4)
    target_duration_minutes: int = Field(ge=3, le=6)
    suggested_block_types: list[str]
    expected_asset_kinds: list[str]


class ProposedPlan(StrictModel):
    decisions: list[ProposedDecision] = Field(min_length=1)


class Planner(Protocol):
    name: str

    async def propose(self, inputs: list[dict]) -> ProposedPlan: ...


def _suggestions(row: dict) -> tuple[list[str], list[str]]:
    text = " ".join(
        [row["title"], row["slo"]]
        + [concept["label"] + " " + concept["summary"] for concept in row["concepts"]]
    ).lower()
    blocks = ["definition", "example", "summary"]
    assets: list[str] = []
    if row["evidence"]["confusable_density"] >= 35:
        blocks.append("comparison")
    if any(word in text for word in ("flow", "agent", "pipeline", "component", "database", "system")):
        blocks.append("uml")
    if any(word in text for word in ("vector", "embedding", "token", "dimension", "network", "layer")):
        blocks.append("interactive_3d")
        assets.append("poster")
    if any(word in text for word in ("transform", "predict", "attention", "sequence", "process", "generate")):
        blocks.append("manim_clip")
        assets.extend(["video", "poster", "captions"])
    if len(blocks) < 5:
        blocks.append("reveal")
    return list(dict.fromkeys(blocks)), list(dict.fromkeys(assets))


class HeuristicGuidePlanner:
    """Deterministic fallback. It selects for pedagogy, not a global quota."""

    name = "deterministic-pedagogy-v2"

    async def propose(self, inputs: list[dict]) -> ProposedPlan:
        decisions: list[ProposedDecision] = []
        for row in inputs:
            evidence = row["evidence"]
            deep = sum(item.get("depth") in {"mechanism", "decision"} for item in row["concepts"])
            decisions_count = sum(item.get("depth") == "decision" for item in row["concepts"])
            guide = (
                evidence["deterministic_score"] >= 68
                or decisions_count >= 3
                or (
                    evidence["confusable_density"] >= 60
                    and evidence["mechanism_decision_depth"] >= 80
                )
            )
            blocks, assets = _suggestions(row)
            reasons = [
                f"{deep}/{len(row['concepts'])} concepts explain a mechanism or decision.",
                f"Deterministic learning-need score is {evidence['deterministic_score']}/100.",
            ]
            if evidence["confusable_density"] >= 35:
                reasons.append("Several concepts are easy to confuse and benefit from a visual comparison.")
            decisions.append(ProposedDecision(
                base_lesson_import_key=row["base_lesson_import_key"],
                decision="guide" if guide else "skip",
                reasons=reasons,
                target_duration_minutes=min(6, max(3, 3 + deep // 2)),
                suggested_block_types=blocks,
                expected_asset_kinds=assets,
            ))
        return ProposedPlan(decisions=decisions)


class LLMGuidePlanner:
    name = "guide-planner-agent-v2"

    def __init__(self, model_label: str):
        self.client = LLMClient(
            model_id=model_label,
            name="TechlingoGuidePlanner",
            instructions=(
                "You plan short beginner learning guides as strict JSON. Decide from curriculum, concept graph, "
                "and source evidence only. Never ask for or infer quiz questions or answers. Prefer a guide when "
                "a learner needs a mental model, process, spatial explanation, or careful distinction before practice."
            ),
        )

    async def propose(self, inputs: list[dict]) -> ProposedPlan:
        compact = []
        for row in inputs:
            compact.append({
                "base_lesson_import_key": row["base_lesson_import_key"],
                "module_import_key": row["module_import_key"],
                "title": row["title"],
                "slo": row["slo"],
                "concepts": row["concepts"],
                "graph_relationships": row["graph_relationships"],
                "source_evidence": row["source_evidence"],
                "evidence": row["evidence"],
                "available_blocks": [
                    "definition", "example", "comparison", "uml", "reveal",
                    "interactive_3d", "manim_clip", "media", "summary",
                ],
            })
        prompt = f"""Return one decision for every supplied lesson, exactly once and in input order.
There is no global guide quota. Select only where pre-quiz explanation materially improves understanding.
Target 3-6 minutes. Suggest interactive_3d only for genuinely spatial material and manim_clip only for a
sequence or transformation. expected_asset_kinds may contain image, video, poster, captions, or 3d_model.

LESSONS (contain no exercise-bank question text or answers):
{json.dumps(compact, ensure_ascii=False)}

REQUIRED JSON SCHEMA:
{json.dumps(ProposedPlan.model_json_schema(), ensure_ascii=False)}
"""
        _, proposal = await self.client.run_json_model(prompt, ProposedPlan)
        return proposal


def _planner_inputs(workspace: GuideWorkspace) -> tuple[list[dict], str]:
    raw = {row["key"]: row for row in _raw_metrics(workspace)}
    curriculum = workspace.course.load_curriculum()
    graph = workspace.course.load_graph().by_id()
    inputs: list[dict] = []
    for module in curriculum.modules:
        for lesson in module.lessons:
            metric = raw[lesson.key]
            deterministic_score = round(sum(metric[name] * weight for name, weight in WEIGHTS.items()))
            concepts = [graph[concept_id] for concept_id in lesson.concepts]
            brief = build_v1_brief(workspace, lesson.key)
            evidence = {
                "deterministic_score": max(0, min(100, deterministic_score)),
                "source_emphasis": metric["source_certification_emphasis"],
                "graph_centrality": metric["concept_graph_centrality"],
                "concept_complexity": metric["concept_count_complexity"],
                "mechanism_decision_depth": metric["mechanism_decision_depth"],
                "confusable_density": metric["confusable_concept_density"],
            }
            inputs.append({
                "base_lesson_import_key": lesson.key,
                "module_import_key": module.key,
                "title": lesson.title,
                "slo": lesson.slo,
                "concepts": [
                    {
                        "id": concept.id,
                        "label": concept.label,
                        "summary": concept.summary,
                        "depth": concept.depth,
                    }
                    for concept in concepts
                ],
                "graph_relationships": [
                    {
                        "concept_id": concept.id,
                        "prerequisites": concept.prerequisites,
                        "confusable_with": concept.confusable_with,
                    }
                    for concept in concepts
                ],
                "source_evidence": [
                    {
                        "heading": excerpt.get("heading"),
                        "excerpt_hash": excerpt["excerpt_hash"],
                        "text": excerpt["text"][:1600],
                    }
                    for excerpt in brief["source_excerpts"]
                ],
                "evidence": evidence,
            })
    _, curriculum_hash = curriculum_contract(workspace.course)
    return inputs, curriculum_hash


def _normalize_types(values: list[str], allowed: set[str], fallback: list[str]) -> list[str]:
    normalized = [value for value in values if value in allowed]
    return list(dict.fromkeys(normalized)) or fallback


async def plan_guides_async(
    workspace: GuideWorkspace,
    planner: Planner,
    *,
    replan: bool = False,
) -> GuidePlan:
    workspace.initialize()
    config = workspace.load_config()
    inputs, curriculum_hash = _planner_inputs(workspace)
    planning_input_hash = sha256_json({
        "schema_version": "guide-planning-input-v2",
        "curriculum_contract_hash": curriculum_hash,
        "lessons": inputs,
        "guardrails": {
            "minimum_module_coverage": config.minimum_module_coverage,
            "force_include": config.force_include,
            "force_exclude": config.force_exclude,
        },
    })
    if workspace.plan_path.exists() and not replan:
        existing = workspace.load_plan()
        if existing.planning_input_hash == planning_input_hash:
            return existing

    proposal = await planner.propose(inputs)
    proposed = {item.base_lesson_import_key: item for item in proposal.decisions}
    known = {row["base_lesson_import_key"] for row in inputs}
    warnings: list[str] = []
    duplicates = len(proposal.decisions) - len(proposed)
    if duplicates:
        warnings.append(f"planner returned {duplicates} duplicate lesson decision(s); last decision won")
    for unknown in sorted(set(proposed) - known):
        warnings.append(f"planner returned unknown lesson and it was ignored: {unknown}")

    fallback = await HeuristicGuidePlanner().propose(inputs)
    fallback_by_key = {item.base_lesson_import_key: item for item in fallback.decisions}
    rows_by_key = {row["base_lesson_import_key"]: row for row in inputs}
    force_include = set(config.force_include) & known
    force_exclude = set(config.force_exclude) & known
    warnings.extend(f"unknown force_include lesson: {key}" for key in sorted(set(config.force_include) - known))
    warnings.extend(f"unknown force_exclude lesson: {key}" for key in sorted(set(config.force_exclude) - known))
    warnings.extend(
        f"lesson appears in force_include and force_exclude; force_exclude wins: {key}"
        for key in sorted(force_include & force_exclude)
    )

    decisions: list[GuidePlanDecision] = []
    block_allowed = {"definition", "example", "comparison", "uml", "reveal", "interactive_3d", "manim_clip", "media", "summary"}
    asset_allowed = {"image", "video", "poster", "captions", "3d_model"}
    for row in inputs:
        key = row["base_lesson_import_key"]
        item = proposed.get(key, fallback_by_key[key])
        decision = item.decision
        override = None
        if key in force_include and key not in force_exclude:
            decision, override = "guide", "force_include"
        if key in force_exclude:
            decision, override = "skip", "force_exclude"
        concepts = [concept["id"] for concept in row["concepts"]] if decision == "guide" else []
        evidence = PlannerEvidence(**row["evidence"])
        suggestions, expected = _suggestions(row)
        decisions.append(GuidePlanDecision(
            base_lesson_import_key=key,
            module_import_key=row["module_import_key"],
            decision=decision,
            reasons=item.reasons,
            concept_ids=concepts,
            target_duration_minutes=item.target_duration_minutes,
            suggested_block_types=_normalize_types(item.suggested_block_types, block_allowed, suggestions),
            expected_asset_kinds=_normalize_types(item.expected_asset_kinds, asset_allowed, expected),
            covered_unit_import_keys=[f"{key}-l1", f"{key}-l2", f"{key}-l3"],
            evidence=evidence,
            override=override,
        ))

    by_module: dict[str, list[GuidePlanDecision]] = defaultdict(list)
    for decision in decisions:
        by_module[decision.module_import_key].append(decision)
    for module_key, module_decisions in by_module.items():
        selected = [item for item in module_decisions if item.decision == "guide"]
        eligible = [item for item in module_decisions if item.override != "force_exclude"]
        needed = max(0, config.minimum_module_coverage - len(selected))
        for item in sorted(eligible, key=lambda value: (-value.evidence.deterministic_score, value.base_lesson_import_key)):
            if needed <= 0:
                break
            if item.decision == "skip":
                source = rows_by_key[item.base_lesson_import_key]
                item.decision = "guide"
                item.concept_ids = [concept["id"] for concept in source["concepts"]]
                item.reasons.append("Selected by the deterministic minimum-module-coverage guardrail.")
                needed -= 1
        if needed:
            warnings.append(
                f"force exclusions prevent minimum guide coverage for {module_key}: "
                f"{config.minimum_module_coverage - needed}/{config.minimum_module_coverage}"
            )

    body = {
        "schema_version": "guide-plan-v2",
        "course_import_key": workspace.course.load_meta().id,
        "curriculum_contract_hash": curriculum_hash,
        "planning_input_hash": planning_input_hash,
        "planner": planner.name,
        "decisions": [item.model_dump(mode="json") for item in decisions],
        "warnings": warnings,
    }
    result = GuidePlan(**body, plan_hash=sha256_json(body))
    write_json(workspace.plan_path, result.model_dump(mode="json"))
    return result


def plan_guides(workspace: GuideWorkspace, planner: Planner, *, replan: bool = False) -> GuidePlan:
    import asyncio

    return asyncio.run(plan_guides_async(workspace, planner, replan=replan))
