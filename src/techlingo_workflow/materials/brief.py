from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .workspace import MaterialsWorkspace, sha256_bytes, sha256_json


def _terms(text: str) -> set[str]:
    return {
        token for token in re.findall(r"[a-z0-9]+", text.lower())
        if len(token) > 3 and token not in {"that", "this", "with", "from", "into", "their", "what"}
    }


def _sections(text: str) -> list[tuple[str, int, int, str]]:
    lines = text.splitlines()
    starts = [index for index, line in enumerate(lines) if re.match(r"^#{1,6}\s+", line)]
    if not starts:
        return [("Source", 1, len(lines), text)]
    result = []
    for position, start in enumerate(starts):
        end = starts[position + 1] - 1 if position + 1 < len(starts) else len(lines) - 1
        heading = re.sub(r"^#{1,6}\s+", "", lines[start]).strip()
        excerpt = "\n".join(lines[start:end + 1]).strip()
        if excerpt:
            result.append((heading, start + 1, end + 1, excerpt))
    return result


def _source_excerpts(source_file: Path, lesson, concepts) -> list[dict[str, Any]]:
    text = source_file.read_text("utf-8")
    wanted = _terms(lesson.title + " " + lesson.slo + " " + " ".join(c.label + " " + c.summary for c in concepts))
    ranked = []
    for heading, line_start, line_end, excerpt in _sections(text):
        section_terms = _terms(heading + " " + excerpt)
        score = len(wanted & section_terms) / max(1, len(wanted))
        ranked.append((score, line_start, heading, line_end, excerpt))
    useful = [row for row in sorted(ranked, key=lambda row: (-row[0], row[1])) if row[0] > 0]
    chosen = useful[:4] or sorted(ranked, key=lambda row: row[1])[:1]
    return [
        {
            "source_file": source_file.name,
            "heading": heading,
            "line_start": line_start,
            "line_end": line_end,
            "page": None,
            "text": excerpt,
            "excerpt_hash": sha256_bytes(excerpt.encode("utf-8")),
        }
        for _, line_start, heading, line_end, excerpt in sorted(chosen, key=lambda row: row[1])
    ]


def _source_images(source_file: Path, excerpts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    images: list[dict[str, Any]] = []
    pattern = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+[^)]*)?\)")
    for excerpt in excerpts:
        for alt, reference in pattern.findall(excerpt["text"]):
            candidate = (source_file.parent / reference).resolve()
            if candidate.is_file() and candidate.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}:
                images.append({
                    "asset_id": f"source-image-{len(images) + 1}",
                    "source_path": str(candidate),
                    "alt": alt or candidate.stem.replace("-", " "),
                    "source_file": source_file.name,
                    "source_page": excerpt.get("page"),
                    "preference": 1,
                })
    return images


def duration_profile(complexity: str) -> dict[str, int]:
    return {
        "simple": {"a": 2, "b": 3, "c": 4},
        "medium": {"a": 3, "b": 4, "c": 6},
        "complex": {"a": 4, "b": 6, "c": 8},
    }[complexity]


def build_brief(workspace: MaterialsWorkspace, lesson_key: str) -> dict[str, Any]:
    curriculum = workspace.course.load_curriculum()
    graph = workspace.course.load_graph().by_id()
    lesson = None
    module = None
    for candidate_module in curriculum.modules:
        for candidate in candidate_module.lessons:
            if candidate.key == lesson_key:
                lesson, module = candidate, candidate_module
                break
        if lesson: break
    if lesson is None or module is None:
        raise KeyError(f"unknown base lesson identity: {lesson_key}")
    concepts = [graph[cid] for cid in lesson.concepts if cid in graph and graph[cid].status == "active"]
    if len(concepts) != len(lesson.concepts):
        missing = sorted(set(lesson.concepts) - {concept.id for concept in concepts})
        raise ValueError(f"unknown or inactive concept identities for {lesson_key}: {', '.join(missing)}")
    source_file = workspace.course.sources_dir / (module.source_file or "")
    if not source_file.is_file():
        raise FileNotFoundError(f"source file for {lesson_key} is missing: {source_file}")
    excerpts = _source_excerpts(source_file, lesson, concepts)
    bank = workspace.course.load_bank(lesson.key)
    deep = sum(concept.depth in {"mechanism", "decision"} for concept in concepts)
    decisions = sum(concept.depth == "decision" for concept in concepts)
    if len(concepts) <= 4 and deep <= 2:
        complexity = "simple"
    elif len(concepts) >= 7 or deep >= 5 or decisions >= 3:
        complexity = "complex"
    else:
        complexity = "medium"
    body = {
        "schema_version": "material-brief-v1",
        "course_import_key": workspace.course.load_meta().id,
        "module_import_key": module.key,
        "base_lesson_import_key": lesson.key,
        "level_1_unit_import_key": f"{lesson.key}-l1",
        "title": lesson.title,
        "slo": lesson.slo,
        "required_concept_ids": lesson.concepts,
        "concepts": [
            {
                "id": concept.id,
                "label": concept.label,
                "summary": concept.summary,
                "depth": concept.depth,
                "prerequisites": concept.prerequisites,
                "confusable_with": concept.confusable_with,
                "source": concept.source,
            }
            for concept in concepts
        ],
        "graph_relationships": [
            {"concept_id": concept.id, "prerequisites": concept.prerequisites, "confusable_with": concept.confusable_with}
            for concept in concepts if concept.prerequisites or concept.confusable_with
        ],
        # Exercise-bank items are deliberately never read into the brief. Only flashcards are allowed.
        "flashcards": [card.model_dump(mode="json") for card in bank.flashcards],
        "curriculum_summaries": [{"concept_id": concept.id, "summary": concept.summary} for concept in concepts],
        "source_excerpts": excerpts,
        "source_images": _source_images(source_file, excerpts),
        "complexity": complexity,
        "duration_targets": duration_profile(complexity),
        "asset_preference": ["source_document_image", "generated_diagram", "ai_created_illustration"],
        "terminology_rule": "Preserve official vendor terminology, including Azure and Microsoft Foundry.",
    }
    return {**body, "brief_hash": sha256_json(body)}
