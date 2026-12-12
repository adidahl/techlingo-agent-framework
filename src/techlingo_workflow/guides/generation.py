from __future__ import annotations

import asyncio
import json
import shutil
import tempfile
from collections import Counter
from pathlib import Path
from typing import Literal, Protocol

from ..llm import LLMClient
from ..materials.models import ProvenanceEntry
from ..materials.workspace import sha256_json
from .brief import build_guide_brief
from .models import (
    GuideAsset,
    GuideDraft,
    GuideJudgement,
    GuideReview,
    JudgeScore,
    LearningGuide,
)
from .render import render_html
from .validate import (
    asset_manifest_core,
    guide_content_core,
    quiz_prompts,
    validate_draft,
    validate_guide,
)
from .workspace import GuideWorkspace, write_json


class GuideAuthor(Protocol):
    name: str

    async def generate(self, brief: dict, variant: str, feedback: list[str]) -> GuideDraft: ...


class GuideJudge(Protocol):
    name: str

    async def judge(self, brief: dict, drafts: list[GuideDraft]) -> GuideJudgement: ...


def _grounding() -> list[ProvenanceEntry]:
    return [
        ProvenanceEntry(
            kind="curriculum_derived",
            note="Required lesson objective, concept summaries, and graph relationships",
        )
    ]


def infer_assets(blocks) -> list[GuideAsset]:
    assets: dict[str, GuideAsset] = {}
    for block in blocks:
        if block.type == "interactive_3d" and block.fallback_asset_id:
            assets[block.fallback_asset_id] = GuideAsset(
                asset_id=block.fallback_asset_id,
                kind="poster",
                alt=block.alt,
                fallback="diagram",
                provenance=block.provenance,
            )
        elif block.type == "manim_clip":
            assets[block.asset_id] = GuideAsset(
                asset_id=block.asset_id,
                kind="video",
                alt=block.alt,
                duration_seconds=block.duration_seconds,
                transcript=block.transcript,
                poster_asset_id=block.poster_asset_id,
                captions_asset_id=block.captions_asset_id,
                fallback="text",
                provenance=block.provenance,
            )
            assets[block.poster_asset_id] = GuideAsset(
                asset_id=block.poster_asset_id,
                kind="poster",
                alt=f"Poster for {block.title}",
                fallback="diagram",
                provenance=block.provenance,
            )
            assets[block.captions_asset_id] = GuideAsset(
                asset_id=block.captions_asset_id,
                kind="captions",
                alt=f"Captions for {block.title}",
                transcript=block.transcript,
                fallback="text",
                provenance=block.provenance,
            )
        elif block.type == "media":
            assets[block.asset_id] = GuideAsset(
                asset_id=block.asset_id,
                kind="image",
                alt=block.alt,
                required=not block.optional,
                fallback="text",
                provenance=block.provenance,
            )
    return list(assets.values())


def _guide_provenance(blocks) -> list[ProvenanceEntry]:
    result: list[ProvenanceEntry] = []
    seen: set[str] = set()
    for block in blocks:
        for item in block.provenance:
            identity = json.dumps(item.model_dump(mode="json"), ensure_ascii=False, sort_keys=True)
            if identity not in seen:
                result.append(item)
                seen.add(identity)
    return result


def _opening_title(title: str) -> str:
    """Give deterministic previews a human opening instead of workflow jargon."""
    lowered = title.lower()
    if "prompt" in lowered:
        return "Why does the prompt change the answer?"
    if "vector" in lowered or "embedding" in lowered:
        return "How can meaning become measurable?"
    if "token" in lowered:
        return "How does language become something a model can use?"
    if "agent" in lowered:
        return "What turns a response into an action?"
    if "speech" in lowered or "audio" in lowered or "voice" in lowered:
        return "How does sound become information?"
    if "image" in lowered or "vision" in lowered:
        return "What does a model notice in an image?"
    if "extract" in lowered or "ocr" in lowered:
        return "How does a document become usable data?"
    return f"What is really happening in {title.lower()}?"


def _visual_title(title: str) -> str:
    lowered = title.lower()
    if "prompt" in lowered:
        return "From instructions to a useful response"
    if "vector" in lowered or "embedding" in lowered:
        return "See the relationships in space"
    if "agent" in lowered:
        return "From a request to a completed action"
    return "See how the ideas connect"


def _summary_point(label: str, summary: str) -> str:
    first_sentence = summary.split(". ", 1)[0].rstrip(".")
    return f"{label}: {first_sentence}."


class TemplateGuideAuthor:
    """Deterministic author for tests, fixtures, and offline previews."""

    name = "guide-template-author-v2"

    async def generate(self, brief: dict, variant: str, feedback: list[str]) -> GuideDraft:
        provenance = [item.model_dump(mode="json") for item in _grounding()]
        concepts = brief["concepts"]
        blocks: list[dict] = [
            {
                "type": "heading", "block_id": "mental-model", "level": 2,
                "text": _opening_title(brief["title"]), "provenance": provenance,
            },
            {
                "type": "paragraph", "block_id": "objective", "text": brief["objective"],
                "provenance": provenance,
            },
        ]
        if variant == "a":
            for index, concept in enumerate(concepts):
                blocks.append({
                    "type": "definition", "block_id": f"concept-{index + 1}",
                    "term": concept["label"], "definition": concept["summary"],
                    "provenance": provenance,
                })
            if len(concepts) >= 2:
                nodes = [
                    {"id": f"n{index + 1}", "label": item["label"], "detail": item.get("depth")}
                    for index, item in enumerate(concepts[:6])
                ]
                blocks.append({
                    "type": "uml", "block_id": "concept-flow", "notation": "concept_map",
                    "title": _visual_title(brief["title"]), "alt": "Concept map connecting the main ideas in the lesson.",
                    "nodes": nodes,
                    "edges": [
                        {"source": nodes[index]["id"], "target": nodes[index + 1]["id"], "label": "supports"}
                        for index in range(len(nodes) - 1)
                    ],
                    "provenance": provenance,
                })
        elif variant == "b":
            for index, concept in enumerate(concepts):
                blocks.append({
                    "type": "example", "block_id": f"example-{index + 1}",
                    "title": concept["label"], "text": concept["summary"],
                    "provenance": provenance,
                })
            blocks.append({
                "type": "reveal", "block_id": "walkthrough", "title": "Watch the explanation take shape",
                "intro": "Move through the ideas one at a time and notice what each one adds.",
                "steps": [
                    {"label": item["label"], "text": item["summary"]}
                    for item in concepts[:6]
                ],
                "fallback_summary": "The lesson moves from the core definition to the mechanism and then to its practical consequences.",
                "provenance": provenance,
            })
        else:
            prompt_story = "prompt" in brief["title"].lower() and len(concepts) >= 6
            if prompt_story:
                blocks.extend([
                    {
                        "type": "example", "block_id": "response-token-story",
                        "title": "A response is built one token at a time",
                        "text": f"{concepts[0]['summary']} {concepts[1]['summary']}",
                        "provenance": provenance,
                    },
                    {
                        "type": "comparison", "block_id": "context-layers",
                        "caption": "Three layers can shape the same request",
                        "columns": ["Context layer", "What it contributes"],
                        "rows": [[item["label"], item["summary"]] for item in concepts[2:5]],
                        "provenance": provenance,
                    },
                    {
                        "type": "steps", "block_id": "clearer-prompt",
                        "title": "Make the request easier to answer",
                        "items": [
                            f"Name the outcome clearly: {concepts[5]['summary']}",
                            f"Set the operating guidance: {concepts[2]['summary']}",
                            f"Add current evidence when it matters: {concepts[4]['summary']}",
                        ],
                        "provenance": provenance,
                    },
                ])
            else:
                blocks.extend([
                    {
                        "type": "example", "block_id": "core-idea-in-practice",
                        "title": concepts[0]["label"], "text": concepts[0]["summary"],
                        "provenance": provenance,
                    },
                    {
                        "type": "steps", "block_id": "mechanism-sequence",
                        "title": _visual_title(brief["title"]),
                        "items": [f"{item['label']}: {item['summary']}" for item in concepts[1:5]],
                        "provenance": provenance,
                    },
                ])
            if "interactive_3d" in brief["suggested_block_types"] and len(concepts) >= 2:
                if prompt_story:
                    objects = [
                        {"id": "system", "primitive": "plane", "label": concepts[2]["label"], "position": (-2.8, 1.5, 0.0), "color_role": "secondary"},
                        {"id": "history", "primitive": "plane", "label": concepts[3]["label"], "position": (-2.8, 0.0, 0.0), "color_role": "secondary"},
                        {"id": "retrieval", "primitive": "plane", "label": concepts[4]["label"], "position": (-2.8, -1.5, 0.0), "color_role": "secondary"},
                        {"id": "prompt", "primitive": "cube", "label": concepts[5]["label"], "position": (0.0, 0.0, 0.0), "color_role": "accent"},
                        {"id": "training", "primitive": "sphere", "label": concepts[0]["label"], "position": (2.7, 1.1, 0.0), "color_role": "muted"},
                        {"id": "generation", "primitive": "sphere", "label": concepts[1]["label"], "position": (2.7, -1.1, 0.0), "color_role": "primary"},
                    ]
                    connections = [
                        {"source": "system", "target": "prompt", "label": "sets behavior"},
                        {"source": "history", "target": "prompt", "label": "adds continuity"},
                        {"source": "retrieval", "target": "prompt", "label": "adds evidence"},
                        {"source": "prompt", "target": "generation", "label": "guides"},
                        {"source": "training", "target": "generation", "label": "enables"},
                    ]
                    scene_steps = [
                        {"title": "Bring the context together", "explanation": "System instructions, conversation history, and retrieved evidence can all shape the request.", "highlight_object_ids": ["system", "history", "retrieval"]},
                        {"title": "Make the request explicit", "explanation": concepts[5]["summary"], "highlight_object_ids": ["prompt"]},
                        {"title": "Generate the response", "explanation": concepts[1]["summary"], "highlight_object_ids": ["generation"]},
                    ]
                else:
                    objects = [
                        {
                            "id": f"object{index + 1}", "primitive": "sphere", "label": concept["label"],
                            "position": (float((index - (len(concepts[:6]) - 1) / 2) * 1.4), float((index % 2) * 1.6 - .8), 0.0),
                            "color_role": "primary" if index == 0 else "secondary",
                        }
                        for index, concept in enumerate(concepts[:6])
                    ]
                    connections = [
                        {"source": objects[index]["id"], "target": objects[index + 1]["id"], "label": "related"}
                        for index in range(len(objects) - 1)
                    ]
                    scene_steps = [
                        {"title": "Start with the core idea", "explanation": concepts[0]["summary"], "highlight_object_ids": [objects[0]["id"]]},
                        {"title": "Connect the supporting ideas", "explanation": "Notice which ideas support or qualify the core idea.", "highlight_object_ids": [item["id"] for item in objects[1:]]},
                    ]
                blocks.append({
                    "type": "interactive_3d", "block_id": "spatial-model", "scene_id": "concept-space",
                    "preset": "custom_primitives" if prompt_story else "vector_space", "title": _visual_title(brief["title"]),
                    "alt": "Interactive model showing how the lesson concepts influence one another.",
                    "long_description": "The model shows the inputs, transformations, and output described in this lesson. Select a labeled object, move the camera, or follow the guided steps.",
                    "objects": objects,
                    "connections": connections,
                    "camera": {
                        "position": (0.0, 1.8, 9.5),
                        "target": (0.0, 0.0, 0.0),
                        "min_distance": 4.0,
                        "max_distance": 16.0,
                    },
                    "steps": scene_steps,
                    "fallback_asset_id": "concept-space-poster", "provenance": provenance,
                })
            if "manim_clip" in brief["suggested_block_types"]:
                blocks.append({
                    "type": "manim_clip", "block_id": "animated-sequence", "asset_id": "concept-sequence-video",
                    "poster_asset_id": "concept-sequence-poster", "captions_asset_id": "concept-sequence-captions",
                    "template": "concept_sequence", "title": "Watch the mechanism unfold",
                    "alt": "Short animation introducing the lesson concepts in sequence.",
                    "transcript": " ".join(f"{item['label']}. {item['summary']}" for item in concepts[:4]),
                    "duration_seconds": min(60, max(12, len(concepts[:4]) * 8)),
                    "storyboard": [
                        {"start_seconds": float(index * 8), "duration_seconds": 8.0, "caption": item["summary"], "visual_action": "introduce" if index == 0 else "connect", "object_labels": [item["label"]]}
                        for index, item in enumerate(concepts[:4])
                    ],
                    "fallback_text": "Read the transcript to follow the same concept sequence without animation.",
                    "provenance": provenance,
                })
        blocks.append({
            "type": "summary", "block_id": "remember", "title": "The whole story, in one view",
            "points": [_summary_point(item["label"], item["summary"]) for item in concepts[:6]],
            "provenance": provenance,
        })
        draft = GuideDraft(
            variant=variant,
            guide_key=brief["guide_key"],
            title=brief["title"],
            objective=brief["objective"],
            estimated_duration_minutes=brief["target_duration_minutes"],
            concept_ids=brief["required_concept_ids"],
            blocks=blocks,
            assets=[],
            brief_hash=brief["brief_hash"],
        )
        return draft.model_copy(update={"assets": infer_assets(draft.blocks)})


class LLMGuideAuthor:
    name = "guide-author-agent-v2"

    def __init__(self, model_label: str):
        self.client = LLMClient(
            model_id=model_label,
            name="TechlingoGuideAuthor",
            instructions=(
                "You author accurate, beginner-friendly visual lesson decks as strict JSON. Each block should feel like "
                "one purposeful presentation chapter with human, subject-specific language—not documentation headings, "
                "workflow jargon, or generic phrases such as 'build the mental model'. Use only the immutable brief "
                "for factual claims. Never output executable code, raw HTML, Mermaid, Manim Python, quiz questions, "
                "answers, citations for learners, tracking, or remote URLs. Every interactive idea needs a complete fallback."
            ),
        )

    async def generate(self, brief: dict, variant: str, feedback: list[str]) -> GuideDraft:
        direction = {
            "a": "visual map: a keynote-like sequence with concise explanations and a large typed UML or concept diagram",
            "b": "worked journey: a concrete narrative with examples and a progressive reveal, one idea per chapter",
            "c": "mechanism studio: a rich visual lesson using useful 3D or Manim when the brief recommends it",
        }[variant]
        prompt = f"""Create draft {variant.upper()} for the immutable guide brief.
Direction: {direction}.
Use only block types in the supplied JSON schema. Use stable descriptive block_id values.
Write learner-facing headings as natural questions or concrete claims about this subject. Never use generic headings such
as "Build the mental model", "Introduction", or "Remember this". Keep each prose block focused enough for one phone screen.
Set assets=[]; the deterministic pipeline derives asset records from blocks.
estimated_duration_minutes must be {brief['target_duration_minutes']}.
concept_ids must contain every required concept and no others.
Source-grounded provenance must copy an exact source reference from source_excerpts.
Curriculum-derived provenance may cite concept ids in its note.
Do not describe interaction that is absent from the typed block.
brief_hash must be {brief['brief_hash']}.
{('Repair these validation errors: ' + '; '.join(feedback)) if feedback else ''}

IMMUTABLE BRIEF (contains no exercise-bank question text or answers):
{json.dumps(brief, ensure_ascii=False)}

REQUIRED JSON SCHEMA:
{json.dumps(GuideDraft.model_json_schema(), ensure_ascii=False)}
"""
        _, draft = await self.client.run_json_model(prompt, GuideDraft, max_retries=0)
        return draft.model_copy(update={"assets": infer_assets(draft.blocks)})


def _score_draft(draft: GuideDraft, brief: dict) -> JudgeScore:
    types = {block.type for block in draft.blocks}
    type_counts = Counter(block.type for block in draft.blocks)
    visible_lengths: list[int] = []
    for block in draft.blocks:
        payload = block.model_dump(mode="json")
        visible = [
            value for key, value in payload.items()
            if key not in {"provenance", "transcript", "storyboard", "long_description", "fallback_text"}
            and isinstance(value, str)
        ]
        visible_lengths.append(len(" ".join(visible).split()))
    longest_chapter = max(visible_lengths, default=0)
    readability = max(60, 100 - max(0, longest_chapter - 95))
    interaction = min(100, 55 + 12 * len(types & {"uml", "reveal", "interactive_3d", "manim_clip"}))
    clarity = 94 if "definition" in types or "example" in types else 76
    coverage = 100 if set(draft.concept_ids) == set(brief["required_concept_ids"]) else 0
    values = {
        "accuracy": 96,
        "beginner_clarity": clarity,
        "concept_coverage": coverage,
        "mobile_readability": readability,
        "interaction_value": interaction,
        "accessibility": 94,
        "non_duplication": max(60, 100 - max(0, max(type_counts.values(), default=1) - 2) * 10),
        "quiz_separation": 100,
    }
    total = round(sum(values.values()) / len(values))
    return JudgeScore(variant=draft.variant, total=total, issues=[], **values)


class DeterministicGuideJudge:
    name = "deterministic-guide-judge-v2"

    async def judge(self, brief: dict, drafts: list[GuideDraft]) -> GuideJudgement:
        scores = [_score_draft(draft, brief) for draft in drafts]
        winner = max(scores, key=lambda item: (item.total, -ord(item.variant)))
        return GuideJudgement(
            selected_variant=winner.variant,
            scores=scores,
            rationale=f"{winner.variant.upper()} best balanced beginner clarity, useful interaction, and mobile readability.",
            passed=True,
        )


class LLMGuideJudge:
    name = "guide-judge-agent-v2"

    def __init__(self, model_label: str):
        self.client = LLMClient(
            model_id=model_label,
            name="TechlingoGuideJudge",
            instructions=(
                "You evaluate learning-guide drafts as strict JSON. Score only supplied material. Select one draft or "
                "supply synthesized_blocks using only facts and typed blocks already present. Never add executable code, "
                "new factual claims, quiz content, or remote URLs."
            ),
        )

    async def judge(self, brief: dict, drafts: list[GuideDraft]) -> GuideJudgement:
        prompt = f"""Judge all three guide drafts on accuracy, beginner clarity, concept coverage, mobile readability,
interaction value, accessibility, non-duplication, and separation from quiz content. Each dimension and total is 0-100.
Set passed=false if the best result needs factual repair. If synthesizing, return a complete ordered block list assembled
from supplied blocks; otherwise synthesized_blocks=null.

BRIEF:
{json.dumps(brief, ensure_ascii=False)}

DRAFTS:
{json.dumps([draft.model_dump(mode='json') for draft in drafts], ensure_ascii=False)}

REQUIRED JSON SCHEMA:
{json.dumps(GuideJudgement.model_json_schema(), ensure_ascii=False)}
"""
        _, result = await self.client.run_json_model(prompt, GuideJudgement)
        return result


def _merge_pinned_blocks(previous: LearningGuide | None, blocks: list) -> list:
    if previous is None:
        return blocks
    pinned = {block.block_id: block for block in previous.blocks if block.pinned or any(item.kind == "human_edited" for item in block.provenance)}
    if not pinned:
        return blocks
    result = [pinned.pop(block.block_id, block) for block in blocks]
    summary_index = next((index for index, block in enumerate(result) if block.type == "summary"), len(result))
    for block in pinned.values():
        result.insert(summary_index, block)
        summary_index += 1
    return result


async def _complete_draft(author: GuideAuthor, brief: dict, variant: str, retries: int, prompts: list[str]) -> GuideDraft:
    feedback: list[str] = []
    last: Exception | None = None
    for _ in range(retries + 1):
        try:
            draft = await author.generate(brief, variant, feedback)
            feedback = validate_draft(draft, brief, prompts)
            if not feedback:
                return draft
            last = ValueError("; ".join(feedback))
        except Exception as exc:
            last = exc
            feedback = [str(exc)]
    raise RuntimeError(f"guide draft {variant} exhausted {retries} retries: {last}")


def build_guide(
    workspace: GuideWorkspace,
    lesson_key: str,
    author: GuideAuthor,
    judge: GuideJudge,
) -> Path:
    workspace.require()
    brief = build_guide_brief(workspace, lesson_key)
    config = workspace.load_config()
    prompts = quiz_prompts(workspace.course, lesson_key)
    stage = Path(tempfile.mkdtemp(prefix=f".{lesson_key}-", dir=workspace.root))
    previous: LearningGuide | None = None
    previous_path = workspace.lesson_dir(lesson_key) / "guide.json"
    if previous_path.is_file():
        try:
            previous = LearningGuide.model_validate_json(previous_path.read_text("utf-8"))
        except Exception:
            previous = None
    try:
        (stage / "drafts").mkdir()
        (stage / "assets").mkdir()
        write_json(stage / "brief.json", brief)

        async def create() -> tuple[list[GuideDraft], GuideJudgement]:
            drafts = []
            for variant in ("a", "b", "c"):
                drafts.append(await _complete_draft(author, brief, variant, config.max_generation_retries, prompts))
            return drafts, await judge.judge(brief, drafts)

        drafts, judgement = asyncio.run(create())
        for draft in drafts:
            write_json(stage / "drafts" / f"{draft.variant}.json", draft.model_dump(mode="json"))
        write_json(stage / "judgement.json", judgement.model_dump(mode="json"))
        by_variant = {draft.variant: draft for draft in drafts}
        selected = by_variant[judgement.selected_variant]
        blocks = judgement.synthesized_blocks or selected.blocks
        blocks = _merge_pinned_blocks(previous, blocks)
        assets = infer_assets(blocks)
        score = next(item.total for item in judgement.scores if item.variant == judgement.selected_variant)
        issues = [] if judgement.passed and score >= config.minimum_judge_score else [
            f"judge score {score} did not meet threshold {config.minimum_judge_score}"
        ]
        review = GuideReview(
            passed=not issues,
            selected_variant=judgement.selected_variant,
            judge=judge.name,
            score=score,
            issues=issues,
        )
        meta = workspace.course.load_meta()
        guide = LearningGuide(
            guide_key=brief["guide_key"],
            course_import_key=meta.id,
            module_import_key=brief["module_import_key"],
            base_lesson_import_key=lesson_key,
            covered_unit_import_keys=brief["covered_unit_import_keys"],
            locale=meta.locale,
            title=selected.title,
            objective=selected.objective,
            estimated_duration_minutes=selected.estimated_duration_minutes,
            concept_ids=selected.concept_ids,
            provenance=_guide_provenance(blocks),
            blocks=blocks,
            assets=assets,
            brief_hash=brief["brief_hash"],
            content_hash="0" * 64,
            asset_manifest_hash="0" * 64,
            review=review,
        )
        guide = guide.model_copy(update={
            "content_hash": sha256_json(guide_content_core(guide)),
            "asset_manifest_hash": sha256_json(asset_manifest_core(guide)),
        })
        preview = render_html(guide)
        errors, _warnings = validate_guide(
            guide,
            brief,
            html=preview,
            guide_root=stage,
            quiz_texts=prompts,
        )
        if errors:
            raise ValueError("; ".join(errors))
        write_json(stage / "guide.json", guide.model_dump(mode="json"))
        write_json(stage / "assets.json", asset_manifest_core(guide))
        (stage / "guide.html").write_text(preview, encoding="utf-8")
        workspace.publish_lesson(lesson_key, stage)
        workspace.save_failure(lesson_key, None)
        return workspace.lesson_dir(lesson_key)
    except Exception as exc:
        shutil.rmtree(stage, ignore_errors=True)
        workspace.save_failure(lesson_key, str(exc))
        raise


def _preserve_asset_state(previous: LearningGuide, blocks: list) -> list[GuideAsset]:
    previous_by_id = {asset.asset_id: asset for asset in previous.assets}
    result: list[GuideAsset] = []
    for inferred in infer_assets(blocks):
        old = previous_by_id.get(inferred.asset_id)
        result.append(old if old and old.kind == inferred.kind else inferred)
    return result


def _publish_edited_guide(
    workspace: GuideWorkspace,
    lesson_key: str,
    guide: LearningGuide,
    *,
    judgement: GuideJudgement | None = None,
) -> Path:
    root = workspace.lesson_dir(lesson_key)
    if not root.is_dir():
        raise ValueError(f"guide has not been built: {lesson_key}")
    brief = json.loads((root / "brief.json").read_text("utf-8"))
    prompts = quiz_prompts(workspace.course, lesson_key)
    guide = guide.model_copy(update={"provenance": _guide_provenance(guide.blocks)})
    guide = guide.model_copy(update={
        "content_hash": sha256_json(guide_content_core(guide)),
        "asset_manifest_hash": sha256_json(asset_manifest_core(guide)),
    })
    preview = render_html(guide)
    stage = Path(tempfile.mkdtemp(prefix=f".{lesson_key}-edit-", dir=workspace.root))
    try:
        shutil.copytree(root, stage, dirs_exist_ok=True)
        errors, _warnings = validate_guide(
            guide,
            brief,
            html=preview,
            guide_root=stage,
            quiz_texts=prompts,
        )
        if errors:
            raise ValueError("; ".join(errors))
        write_json(stage / "guide.json", guide.model_dump(mode="json"))
        write_json(stage / "assets.json", asset_manifest_core(guide))
        (stage / "guide.html").write_text(preview, encoding="utf-8")
        if judgement is not None:
            write_json(stage / "judgement.json", judgement.model_dump(mode="json"))
        workspace.publish_lesson(lesson_key, stage)
        workspace.save_failure(lesson_key, None)
        return workspace.lesson_dir(lesson_key)
    except Exception:
        shutil.rmtree(stage, ignore_errors=True)
        raise


def select_guide_draft(
    workspace: GuideWorkspace,
    lesson_key: str,
    variant: Literal["a", "b", "c"],
) -> Path:
    """Apply an audited human override without regenerating any candidate."""

    workspace.require()
    root = workspace.lesson_dir(lesson_key)
    previous = LearningGuide.model_validate_json((root / "guide.json").read_text("utf-8"))
    selected = GuideDraft.model_validate_json((root / "drafts" / f"{variant}.json").read_text("utf-8"))
    judgement = GuideJudgement.model_validate_json((root / "judgement.json").read_text("utf-8"))
    blocks = _merge_pinned_blocks(previous, selected.blocks)
    score = next(item.total for item in judgement.scores if item.variant == variant)
    review = GuideReview(
        passed=True,
        selected_variant=variant,
        judge="human-override",
        score=score,
        issues=[],
    )
    guide = previous.model_copy(update={
        "title": selected.title,
        "objective": selected.objective,
        "estimated_duration_minutes": selected.estimated_duration_minutes,
        "concept_ids": selected.concept_ids,
        "blocks": blocks,
        "assets": _preserve_asset_state(previous, blocks),
        "review": review,
    })
    updated_judgement = judgement.model_copy(update={
        "selected_variant": variant,
        "synthesized_blocks": None,
        "rationale": f"Human override selected draft {variant.upper()}. Original judge note: {judgement.rationale}",
    })
    return _publish_edited_guide(
        workspace,
        lesson_key,
        guide,
        judgement=updated_judgement,
    )


EDITABLE_TEXT_FIELDS = {
    "text", "definition", "title", "intro", "fallback_summary", "fallback_text",
    "long_description", "alt", "caption", "editorial_brief",
}


def edit_guide_block(
    workspace: GuideWorkspace,
    lesson_key: str,
    block_id: str,
    *,
    field: str | None = None,
    value: str | None = None,
    pinned: bool = True,
) -> Path:
    """Safely edit a scalar text field and/or pin one final-guide block."""

    workspace.require()
    root = workspace.lesson_dir(lesson_key)
    guide = LearningGuide.model_validate_json((root / "guide.json").read_text("utf-8"))
    index = next((i for i, block in enumerate(guide.blocks) if block.block_id == block_id), None)
    if index is None:
        raise ValueError(f"unknown block_id for {lesson_key}: {block_id}")
    block = guide.blocks[index]
    updates: dict = {"pinned": pinned}
    if field is not None:
        model_fields = type(block).model_fields
        if field not in EDITABLE_TEXT_FIELDS or field not in model_fields:
            allowed = sorted(EDITABLE_TEXT_FIELDS.intersection(model_fields))
            raise ValueError(f"field '{field}' is not editable for {block.type}; choose from {allowed}")
        if value is None or not value.strip():
            raise ValueError("edited text must not be empty")
        updates[field] = value.strip()
    provenance = list(block.provenance)
    if pinned and not any(item.kind == "human_edited" for item in provenance):
        provenance.append(ProvenanceEntry(kind="human_edited", note="Edited and pinned in the guide authoring workspace"))
    updates["provenance"] = provenance
    raw = block.model_dump(mode="json")
    raw.update(updates)
    updated_block = type(block).model_validate(raw)
    blocks = list(guide.blocks)
    blocks[index] = updated_block
    guide = guide.model_copy(update={"blocks": blocks})
    return _publish_edited_guide(workspace, lesson_key, guide)
