from __future__ import annotations

import re

from ..materials.models import MaterialVariant, ProvenanceEntry
from ..materials.workspace import sha256_json
from .models import GuideAsset, GuideReview, LearningGuide
from .validate import asset_manifest_core, guide_content_core


def _block_id(value: str, used: set[str]) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or "block"
    candidate = base
    index = 2
    while candidate in used:
        candidate = f"{base}-{index}"
        index += 1
    used.add(candidate)
    return candidate


def _provenance(blocks) -> list[ProvenanceEntry]:
    result: list[ProvenanceEntry] = []
    seen: set[str] = set()
    for block in blocks:
        for item in block.provenance:
            identity = item.model_dump_json()
            if identity not in seen:
                result.append(item)
                seen.add(identity)
    return result


def migrate_v1_variant(
    variant: MaterialVariant,
    *,
    course_import_key: str,
    module_import_key: str,
    base_lesson_import_key: str,
    objective: str,
    locale: str = "en",
) -> LearningGuide:
    """Convert an audited materials-v1 alternative into safe materials-v2 JSON.

    Binary v1 assets are intentionally not copied. Image references become
    unresolved v2 media slots with text fallbacks, while v1 diagrams become
    typed UML rendered by the app-owned runtime.
    """

    used: set[str] = set()
    blocks: list[dict] = []
    assets: list[GuideAsset] = []
    v1_assets = {asset.asset_id: asset for asset in variant.assets}
    for index, block in enumerate(variant.blocks, start=1):
        raw = block.model_dump(mode="json")
        label = raw.get("text") or raw.get("title") or raw.get("term") or raw.get("caption") or f"block-{index}"
        common = {
            "block_id": _block_id(str(label), used),
            "provenance": raw.pop("provenance"),
            "pinned": False,
        }
        if block.type == "comparison_table":
            raw["type"] = "comparison"
        elif block.type == "diagram":
            raw = {
                "type": "uml",
                "notation": "flow",
                "title": raw["title"],
                "alt": raw["alt"],
                "nodes": [{**node, "detail": None} for node in raw["nodes"]],
                "edges": [{**edge, "style": "solid"} for edge in raw["edges"]],
            }
        elif block.type == "image":
            source = v1_assets.get(raw["asset_id"])
            title = raw.get("caption") or (source.alt if source else raw["alt"])
            raw = {
                "type": "media",
                "asset_id": raw["asset_id"],
                "role": "illustration",
                "title": title,
                "caption": raw.get("caption"),
                "alt": raw["alt"],
                "editorial_brief": "Migrated materials-v1 image; publish an approved equivalent through MinIO.",
                "aspect_ratio": "16:9",
                "optional": True,
                "fallback_text": raw.get("caption") or raw["alt"],
            }
            assets.append(GuideAsset(
                asset_id=raw["asset_id"],
                kind="image",
                alt=raw["alt"],
                fallback="text",
                provenance=[ProvenanceEntry.model_validate(item) for item in common["provenance"]],
            ))
        blocks.append({**raw, **common})

    guide = LearningGuide(
        guide_key=f"{base_lesson_import_key}-guide",
        course_import_key=course_import_key,
        module_import_key=module_import_key,
        base_lesson_import_key=base_lesson_import_key,
        covered_unit_import_keys=[f"{base_lesson_import_key}-l{level}" for level in (1, 2, 3)],
        locale=locale,
        title=variant.title,
        objective=objective,
        estimated_duration_minutes=variant.estimated_duration_minutes,
        concept_ids=variant.concept_ids,
        provenance=[ProvenanceEntry.model_validate(item) for item in _provenance(variant.blocks)],
        blocks=blocks,
        assets=assets,
        brief_hash=variant.brief_hash,
        content_hash="0" * 64,
        asset_manifest_hash="0" * 64,
        review=GuideReview(
            passed=variant.review.passed,
            selected_variant=variant.variant,
            judge="materials-v1-migration",
            score=100 if variant.review.passed else 0,
            issues=variant.review.issues,
        ),
    )
    return guide.model_copy(update={
        "content_hash": sha256_json(guide_content_core(guide)),
        "asset_manifest_hash": sha256_json(asset_manifest_core(guide)),
    })
