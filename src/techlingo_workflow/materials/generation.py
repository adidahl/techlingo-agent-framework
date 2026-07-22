from __future__ import annotations

import asyncio
import json
import shutil
import tempfile
from pathlib import Path
from typing import Protocol

from ..llm import LLMClient
from .models import MaterialVariant, ProvenanceEntry, Review
from .render import materialize_assets, render_html
from .validate import STYLE, quiz_prompts, validate_variant
from .workspace import MaterialsWorkspace, write_json


class VariantGenerator(Protocol):
    async def generate(self, brief: dict, variant: str, feedback: list[str]) -> MaterialVariant: ...


class LLMVariantGenerator:
    def __init__(self, model_label: str):
        self.client = LLMClient(
            model_id=model_label,
            name="TechLingoMaterials",
            instructions=(
                "You create accurate learning materials as strict JSON. Use only the supplied brief for factual claims. "
                "Never output HTML, quiz questions, citations for learners, scripts, or interactions. Preserve official "
                "vendor terminology such as Azure and Microsoft Foundry."
            ),
        )

    async def generate(self, brief: dict, variant: str, feedback: list[str]) -> MaterialVariant:
        styles = {
            "a": "concise_visual: economical prose, visual structure, and a diagram when it materially helps",
            "b": "worked_examples: teach through one or more complete, realistic worked examples",
            "c": "deeper_explanation: connect mechanisms, decisions, prerequisites, and confusable concepts",
        }
        prompt = f"""Create complete alternative {variant.upper()} for this immutable lesson brief.
Style: {styles[variant]}
Duration metadata MUST be exactly {brief['duration_targets'][variant]} minutes.
concept_ids MUST contain every required_concept_id and no others.
Use only these typed blocks: heading, paragraph, definition, example, callout, steps, comparison_table, diagram, image, summary.
Every factual block needs provenance. source_grounded provenance must use exact source references from source_excerpts;
curriculum_derived may refer to concept IDs in its note; flashcard_derived may refer to a flashcard in its note.
ai_supplemented and human_edited never count as factual grounding by themselves.
For diagram blocks provide 2-6 simple nodes and valid edges; the pipeline renders static SVG.
Use image blocks only for asset_ids listed in source_images. Do not invent image IDs.
Set assets to [] because the pipeline materializes them. Set review.passed=true, reviewer=generator-self-review,
and issues=[] only after checking objective coverage, terminology, and internal consistency.
Do not write questions or answers. Do not mention citations or sources in learner content.
brief_hash must be {brief['brief_hash']}.
{('Repair these validation errors: ' + '; '.join(feedback)) if feedback else ''}

IMMUTABLE BRIEF (contains no exercise-bank question text or answers):
{json.dumps(brief, ensure_ascii=False)}

REQUIRED JSON SCHEMA:
{json.dumps(MaterialVariant.model_json_schema(), ensure_ascii=False)}
"""
        _, result = await self.client.run_json_model(prompt, MaterialVariant, max_retries=0)
        return result


class TemplateVariantGenerator:
    """Deterministic offline generator used by contract tests and the checked-in fixture only."""
    async def generate(self, brief: dict, variant: str, feedback: list[str]) -> MaterialVariant:
        provenance = [ProvenanceEntry(kind="curriculum_derived", note="Required lesson objective and concept summaries")]
        concepts = brief["concepts"]
        blocks: list[dict] = [
            {"type": "heading", "level": 2, "text": brief["title"], "provenance": [p.model_dump() for p in provenance]},
            {"type": "paragraph", "text": brief["slo"], "provenance": [p.model_dump() for p in provenance]},
        ]
        for concept in concepts:
            block_type = "example" if variant == "b" else "definition"
            if block_type == "example":
                blocks.append({"type": "example", "title": concept["label"], "text": concept["summary"], "provenance": [p.model_dump() for p in provenance]})
            else:
                blocks.append({"type": "definition", "term": concept["label"], "definition": concept["summary"], "provenance": [p.model_dump() for p in provenance]})
        blocks.append({
            "type": "summary", "title": "Summary", "points": [concept["label"] for concept in concepts],
            "provenance": [p.model_dump() for p in provenance],
        })
        return MaterialVariant(
            variant=variant, style=STYLE[variant], title=brief["title"],
            estimated_duration_minutes=brief["duration_targets"][variant],
            concept_ids=brief["required_concept_ids"], blocks=blocks, assets=[],
            review=Review(passed=True, reviewer="generator-self-review"), brief_hash=brief["brief_hash"],
        )


async def _build_complete_variant(
    generator: VariantGenerator,
    brief: dict,
    variant_id: str,
    retries: int,
    stage: Path,
    prompts: list[str],
) -> tuple[MaterialVariant, str]:
    feedback: list[str] = []
    last: Exception | None = None
    for _ in range(retries + 1):
        for old_asset in (stage / "assets").glob(f"{variant_id}-*"):
            old_asset.unlink()
        try:
            draft = await generator.generate(brief, variant_id, feedback)
            feedback = validate_variant(draft, brief)
            if feedback:
                last = ValueError("; ".join(feedback))
                continue
            final = materialize_assets(draft, brief, stage / "assets")
            preview = render_html(final)
            feedback = validate_variant(final, brief, html=preview, lesson_root=stage, quiz_texts=prompts)
            if not feedback:
                return final, preview
            last = ValueError("; ".join(feedback))
        except Exception as exc:
            last = exc
            feedback = [str(exc)]
    raise RuntimeError(f"variant {variant_id} exhausted {retries} retries: {last}")


def build_lesson(workspace: MaterialsWorkspace, lesson_key: str, generator: VariantGenerator) -> Path:
    from .brief import build_brief

    workspace.require()
    selection = workspace.load_selection()
    selected = {row["key"] for row in selection["lessons"] if row["selected"]}
    if lesson_key not in selected:
        raise ValueError(f"lesson is not selected for materials: {lesson_key}")
    brief = build_brief(workspace, lesson_key)
    cfg = workspace.load_config()
    stage = Path(tempfile.mkdtemp(prefix=f".{lesson_key}-", dir=workspace.root))
    try:
        (stage / "variants").mkdir()
        (stage / "assets").mkdir()
        write_json(stage / "brief.json", brief)
        prompts = quiz_prompts(workspace.course, lesson_key)
        async def _generate_all() -> list[tuple[MaterialVariant, str]]:
            results = []
            for variant_id in ("a", "b", "c"):
                results.append(await _build_complete_variant(
                    generator, brief, variant_id, cfg.max_variant_retries, stage, prompts
                ))
            return results

        completed = asyncio.run(_generate_all())
        for final, preview in completed:
            write_json(stage / "variants" / f"{final.variant}.json", final.model_dump(mode="json"))
            (stage / "variants" / f"{final.variant}.html").write_text(preview, encoding="utf-8")
        workspace.publish_lesson(lesson_key, stage)
        workspace.save_failure(lesson_key, None)
        return workspace.lesson_dir(lesson_key)
    except Exception as exc:
        shutil.rmtree(stage, ignore_errors=True)
        workspace.save_failure(lesson_key, str(exc))
        raise
