from __future__ import annotations

import math
import re
from collections import Counter
from pathlib import Path
from typing import Any

from ..workspace import Concept, CurriculumLesson
from .workspace import MaterialsConfig, MaterialsWorkspace, sha256_json, write_json


WEIGHTS = {
    "source_certification_emphasis": 0.25,
    "concept_graph_centrality": 0.20,
    "concept_count_complexity": 0.20,
    "mechanism_decision_depth": 0.15,
    "confusable_concept_density": 0.10,
    "checkpoint_final_review_relevance": 0.10,
}


def _words(value: str) -> set[str]:
    return {
        word for word in re.findall(r"[a-z0-9]+", value.lower())
        if len(word) > 2 and word not in {"the", "and", "for", "with", "from", "into", "how"}
    }


def curriculum_contract(course) -> tuple[dict[str, Any], str]:
    curriculum = course.load_curriculum()
    graph = course.load_graph().by_id()
    contract = {
        "course_import_key": course.load_meta().id,
        "modules": [
            {
                "key": module.key,
                "source_file": module.source_file,
                "lessons": [
                    {
                        "key": lesson.key,
                        "order": lesson_index,
                        "slo": lesson.slo,
                        "concepts": lesson.concepts,
                        "source_references": [
                            graph[concept_id].source
                            for concept_id in lesson.concepts
                            if concept_id in graph and graph[concept_id].source
                        ],
                    }
                    for lesson_index, lesson in enumerate(module.lessons)
                ],
            }
            for module in curriculum.modules
        ],
    }
    return contract, sha256_json(contract)


def _source_score(source_text: str, lesson: CurriculumLesson, concepts: list[Concept]) -> float:
    lower = source_text.lower()
    headings = [line.lstrip("# ") for line in source_text.splitlines() if line.startswith("#")]
    lesson_terms = _words(lesson.title) | _words(lesson.slo)
    heading_overlap = max(
        (len(lesson_terms & _words(heading)) / max(1, len(lesson_terms)) for heading in headings),
        default=0.0,
    )
    concept_mentions = 0.0
    for concept in concepts:
        label = concept.label.lower()
        key_terms = _words(concept.label)
        if label in lower:
            concept_mentions += 1.0
        elif key_terms:
            concept_mentions += len(key_terms & _words(source_text)) / len(key_terms)
    coverage = concept_mentions / max(1, len(concepts))
    # Repeated source language is a deterministic proxy for authored/certification emphasis.
    repeats = sum(min(3, lower.count(term)) for term in lesson_terms) / max(1, 3 * len(lesson_terms))
    return min(100.0, 40 * heading_overlap + 45 * coverage + 15 * repeats)


def _raw_metrics(workspace: MaterialsWorkspace) -> list[dict[str, Any]]:
    curriculum = workspace.course.load_curriculum()
    graph = workspace.course.load_graph().by_id()
    lesson_occurrences = Counter(
        concept_id for module in curriculum.modules for lesson in module.lessons for concept_id in lesson.concepts
    )
    rows: list[dict[str, Any]] = []
    for module_index, module in enumerate(curriculum.modules):
        source_path = workspace.course.sources_dir / (module.source_file or "")
        source = source_path.read_text("utf-8") if source_path.is_file() else ""
        for lesson_index, lesson in enumerate(module.lessons):
            concepts = [graph[cid] for cid in lesson.concepts if cid in graph and graph[cid].status == "active"]
            degree = sum(
                len(c.confusable_with) + len(c.prerequisites) + max(0, lesson_occurrences[c.id] - 1)
                for c in concepts
            )
            summary_words = sum(len(c.summary.split()) for c in concepts) / max(1, len(concepts))
            depth_values = {"fact": 0.25, None: 0.45, "mechanism": 0.8, "decision": 1.0}
            depth_avg = sum(depth_values[c.depth] for c in concepts) / max(1, len(concepts))
            deep_ratio = sum(c.depth in {"mechanism", "decision"} for c in concepts) / max(1, len(concepts))
            decision_ratio = sum(c.depth == "decision" for c in concepts) / max(1, len(concepts))
            confusable_avg = sum(len(c.confusable_with) for c in concepts) / max(1, len(concepts))
            shared_ratio = sum(lesson_occurrences[c.id] > 1 for c in concepts) / max(1, len(concepts))
            rows.append({
                "key": lesson.key,
                "title": lesson.title,
                "module_key": module.key,
                "module_index": module_index,
                "lesson_index": lesson_index,
                "base_lesson_import_key": lesson.key,
                "level_1_unit_import_key": f"{lesson.key}-l1",
                "source_certification_emphasis": _source_score(source, lesson, concepts),
                "centrality_raw": degree,
                "concept_count_complexity": min(
                    100.0,
                    min(1, len(concepts) / 8) * 50 + min(1, summary_words / 55) * 25 + depth_avg * 25,
                ),
                "mechanism_decision_depth": min(100.0, deep_ratio * 80 + decision_ratio * 20),
                "confusable_concept_density": min(100.0, confusable_avg / 4 * 100),
                "checkpoint_final_review_relevance": min(
                    100.0, shared_ratio * 35 + deep_ratio * 45 + decision_ratio * 20
                ),
            })
    max_degree = max((row["centrality_raw"] for row in rows), default=1) or 1
    for row in rows:
        row["concept_graph_centrality"] = row.pop("centrality_raw") / max_degree * 100
    return rows


def _reason(label: str, score: float, weight: float) -> str:
    return f"{label.replace('_', ' ')}: {score:.1f}/100 (weight {int(weight * 100)}%)"


def plan_materials(workspace: MaterialsWorkspace) -> dict[str, Any]:
    workspace.initialize()
    cfg = workspace.load_config()
    rows = _raw_metrics(workspace)
    keys = {row["key"] for row in rows}
    unknown_includes = sorted(set(cfg.force_include) - keys)
    unknown_excludes = sorted(set(cfg.force_exclude) - keys)
    force_include = set(cfg.force_include) & keys
    force_exclude = set(cfg.force_exclude) & keys
    warnings = [f"unknown force_include lesson: {key}" for key in unknown_includes]
    warnings += [f"unknown force_exclude lesson: {key}" for key in unknown_excludes]
    warnings += [
        f"lesson appears in both force_include and force_exclude; force_exclude wins: {key}"
        for key in sorted(force_include & force_exclude)
    ]

    for row in rows:
        components = {name: round(float(row[name]), 4) for name in WEIGHTS}
        row["score_components"] = components
        row["score"] = max(0, min(100, int(math.floor(sum(components[k] * WEIGHTS[k] for k in WEIGHTS) + 0.5))))
        row["reasons"] = [_reason(name, components[name], WEIGHTS[name]) for name in WEIGHTS]
        row["selected"] = row["score"] >= cfg.threshold
        row["selection_method"] = "threshold" if row["selected"] else "not_selected"
        row["override"] = None

    by_key = {row["key"]: row for row in rows}
    selectable = [row for row in rows if row["key"] not in force_exclude]
    modules = {row["module_key"] for row in rows}
    for module_key in sorted(modules):
        selected = [row for row in selectable if row["module_key"] == module_key and row["selected"]]
        candidates = [row for row in selectable if row["module_key"] == module_key and not row["selected"]]
        needed = max(0, cfg.minimum_module_coverage - len(selected))
        for row in sorted(candidates, key=lambda value: (-value["score"], value["lesson_index"]))[:needed]:
            row["selected"] = True
            row["selection_method"] = "minimum_module_coverage"

    target = math.ceil(len(rows) * cfg.minimum_coverage)
    selected_count = sum(row["selected"] for row in selectable)
    candidates = sorted(
        (row for row in selectable if not row["selected"]),
        key=lambda value: (-value["score"], value["module_index"], value["lesson_index"], value["key"]),
    )
    for row in candidates[:max(0, target - selected_count)]:
        row["selected"] = True
        row["selection_method"] = "minimum_course_coverage"

    for key in sorted(force_include - force_exclude):
        by_key[key]["selected"] = True
        by_key[key]["selection_method"] = "force_include"
        by_key[key]["override"] = "force_include"
    for key in sorted(force_exclude):
        by_key[key]["selected"] = False
        by_key[key]["selection_method"] = "force_exclude"
        by_key[key]["override"] = "force_exclude"

    final_count = sum(row["selected"] for row in rows)
    if final_count < target:
        warnings.append(
            f"force_exclude overrides violate minimum coverage: {final_count}/{len(rows)} selected; target {target}"
        )
    for module_key in sorted(modules):
        count = sum(row["selected"] for row in rows if row["module_key"] == module_key)
        if count < cfg.minimum_module_coverage:
            warnings.append(
                f"force_exclude overrides violate module coverage for {module_key}: "
                f"{count}/{cfg.minimum_module_coverage} selected"
            )

    _, contract_hash = curriculum_contract(workspace.course)
    output = {
        "schema_version": "materials-selection-v1",
        "course_import_key": workspace.course.load_meta().id,
        "curriculum_contract_hash": contract_hash,
        "selection_policy": {
            "threshold": cfg.threshold,
            "minimum_coverage": cfg.minimum_coverage,
            "minimum_module_coverage": cfg.minimum_module_coverage,
            "weights": WEIGHTS,
        },
        "overrides": {"force_include": cfg.force_include, "force_exclude": cfg.force_exclude},
        "warnings": warnings,
        "summary": {"base_lessons": len(rows), "selected": final_count, "minimum_target": target},
        "lessons": rows,
    }
    write_json(workspace.selection_path, output)
    return output
