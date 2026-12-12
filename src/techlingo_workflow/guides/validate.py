from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from pathlib import Path

from ..materials.validate import quiz_prompts
from ..materials.workspace import sha256_bytes, sha256_json
from .models import GuideDraft, LearningGuide


FORBIDDEN_TAGS = {"script", "iframe", "object", "embed", "form", "input", "button", "select", "textarea"}


class SafetyParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.errors: list[str] = []

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in FORBIDDEN_TAGS:
            self.errors.append(f"unsafe HTML tag: {tag}")
        for name, value in attrs:
            name, value = name.lower(), (value or "").strip().lower()
            if name.startswith("on"):
                self.errors.append(f"unsafe event attribute: {name}")
            if name in {"href", "src"} and re.match(r"^(?:javascript:|data:text/html|https?://)", value):
                self.errors.append(f"unsafe or unexpected URL in {name}")


def guide_content_core(guide: LearningGuide) -> dict:
    return {
        "guide_key": guide.guide_key,
        "course_import_key": guide.course_import_key,
        "module_import_key": guide.module_import_key,
        "base_lesson_import_key": guide.base_lesson_import_key,
        "covered_unit_import_keys": guide.covered_unit_import_keys,
        "locale": guide.locale,
        "title": guide.title,
        "objective": guide.objective,
        "estimated_duration_minutes": guide.estimated_duration_minutes,
        "concept_ids": guide.concept_ids,
        "provenance": [item.model_dump(mode="json") for item in guide.provenance],
        "blocks": [block.model_dump(mode="json") for block in guide.blocks],
        "brief_hash": guide.brief_hash,
    }


def asset_manifest_core(guide: LearningGuide) -> list[dict]:
    # local_path is authoring state. It must not affect the public asset contract
    # or leak a workstation path into a package imported by the app.
    return [asset.model_dump(mode="json", exclude={"local_path"}) for asset in guide.assets]


def _block_text(block) -> str:
    return json.dumps(block.model_dump(mode="json"), ensure_ascii=False)


def _validate_common(value: GuideDraft | LearningGuide, brief: dict, quiz_texts: list[str] | None) -> list[str]:
    errors: list[str] = []
    required = set(brief["required_concept_ids"])
    actual = set(value.concept_ids)
    if actual != required:
        if required - actual:
            errors.append("missing required concepts: " + ", ".join(sorted(required - actual)))
        if actual - required:
            errors.append("unknown concepts: " + ", ".join(sorted(actual - required)))
    if value.brief_hash != brief["brief_hash"]:
        errors.append("brief hash does not match immutable guide brief")
    if not 2 <= value.estimated_duration_minutes <= 8:
        errors.append("guide duration must be between 2 and 8 minutes")
    ids = [block.block_id for block in value.blocks]
    if len(ids) != len(set(ids)):
        errors.append("guide block ids must be unique")
    valid_refs = {
        (
            excerpt["source_file"], excerpt.get("heading"), excerpt.get("line_start"),
            excerpt.get("line_end"), excerpt.get("page"), excerpt.get("excerpt_hash"),
        )
        for excerpt in brief.get("source_excerpts", [])
    }
    referenced_assets: set[str] = set()
    previous_heading = 1
    plain = []
    for index, block in enumerate(value.blocks):
        grounded = [item for item in block.provenance if item.kind in {"source_grounded", "curriculum_derived", "flashcard_derived", "human_edited"}]
        if not grounded:
            errors.append(f"block {block.block_id} has no factual grounding")
        for provenance in block.provenance:
            if provenance.kind == "source_grounded" and not provenance.source_refs:
                errors.append(f"block {block.block_id} source grounding has no source reference")
            for reference in provenance.source_refs:
                identity = (
                    reference.source_file, reference.heading, reference.line_start,
                    reference.line_end, reference.page, reference.excerpt_hash,
                )
                if provenance.kind == "source_grounded" and identity not in valid_refs:
                    errors.append(f"block {block.block_id} uses a source outside the immutable brief")
        if block.type == "heading":
            if block.level > previous_heading + 1:
                errors.append(f"heading level jumps from h{previous_heading} to h{block.level}")
            previous_heading = block.level
        if block.type == "interactive_3d" and block.fallback_asset_id:
            referenced_assets.add(block.fallback_asset_id)
        elif block.type == "manim_clip":
            referenced_assets.update({block.asset_id, block.poster_asset_id, block.captions_asset_id})
        elif block.type == "media":
            referenced_assets.add(block.asset_id)
        plain.append(_block_text(block))
    assets = {asset.asset_id: asset for asset in value.assets}
    if referenced_assets - set(assets):
        errors.append("missing asset metadata: " + ", ".join(sorted(referenced_assets - set(assets))))
    if set(assets) - referenced_assets:
        errors.append("unreferenced asset metadata: " + ", ".join(sorted(set(assets) - referenced_assets)))
    for asset in assets.values():
        if asset.poster_asset_id and (asset.poster_asset_id not in assets or assets[asset.poster_asset_id].kind != "poster"):
            errors.append(f"asset references an unknown or non-poster fallback: {asset.asset_id}")
        if asset.captions_asset_id and (asset.captions_asset_id not in assets or assets[asset.captions_asset_id].kind != "captions"):
            errors.append(f"asset references unknown or invalid captions: {asset.asset_id}")
        if asset.required and asset.status == "placeholder" and asset.fallback == "omit":
            errors.append(f"required asset has neither publication nor a learner fallback: {asset.asset_id}")
        if asset.status == "published" and not (asset.object_key and asset.sha256 and asset.bytes is not None):
            errors.append(f"published asset metadata is incomplete: {asset.asset_id}")
        if asset.status == "rendered" and not (asset.local_path and asset.sha256 and asset.bytes is not None):
            errors.append(f"rendered asset metadata is incomplete: {asset.asset_id}")
    normalized = " ".join(" ".join(plain).split()).casefold()
    for prompt in quiz_texts or []:
        candidate = " ".join(prompt.split()).casefold()
        if len(candidate) >= 20 and candidate in normalized:
            errors.append("guide contains quiz question text")
            break
    return errors


def validate_draft(draft: GuideDraft, brief: dict, quiz_texts: list[str] | None = None) -> list[str]:
    return _validate_common(draft, brief, quiz_texts)


def validate_guide(
    guide: LearningGuide,
    brief: dict,
    *,
    html: str | None = None,
    guide_root: Path | None = None,
    quiz_texts: list[str] | None = None,
) -> tuple[list[str], list[str]]:
    errors = _validate_common(guide, brief, quiz_texts)
    warnings: list[str] = []
    expected_units = [f"{guide.base_lesson_import_key}-l{level}" for level in (1, 2, 3)]
    if guide.covered_unit_import_keys != expected_units:
        errors.append("covered_unit_import_keys must map the base lesson to levels 1, 2, and 3")
    if not 3 <= guide.estimated_duration_minutes <= 6:
        warnings.append("guide is valid but outside the preferred 3-6 minute reading target")
    if guide.content_hash != sha256_json(guide_content_core(guide)):
        errors.append("guide content hash is invalid")
    if guide.asset_manifest_hash != sha256_json(asset_manifest_core(guide)):
        errors.append("guide asset manifest hash is invalid")
    if not guide.review.passed or guide.review.issues:
        errors.append("guide judge review is not clean")
    if guide_root:
        for asset in guide.assets:
            if not asset.local_path:
                continue
            path = guide_root / asset.local_path
            if not path.is_file():
                errors.append(f"missing local asset file: {asset.local_path}")
            else:
                data = path.read_bytes()
                if asset.sha256 != sha256_bytes(data):
                    errors.append(f"local asset hash mismatch: {asset.local_path}")
                if asset.bytes != len(data):
                    errors.append(f"local asset byte count mismatch: {asset.local_path}")
    if html is not None:
        parser = SafetyParser()
        try:
            parser.feed(html)
        except Exception as exc:
            errors.append(f"invalid guide HTML: {exc}")
        errors.extend(parser.errors)
        if "techlingo-guide-v1" not in html:
            errors.append("guide HTML does not use the Techlingo guide theme")
        if "Content-Security-Policy" not in html or "default-src 'none'" not in html:
            errors.append("guide HTML is missing the restrictive fallback CSP")
        from .render import render_html
        if html != render_html(guide):
            errors.append("guide HTML does not exactly match the deterministic renderer")
        if re.search(r"<script\b|\bon[a-z]+\s*=|javascript:|tracking|analytics", html, re.IGNORECASE):
            errors.append("guide HTML contains executable code or tracking")
    return errors, warnings


__all__ = [
    "asset_manifest_core", "guide_content_core", "quiz_prompts", "validate_draft", "validate_guide",
]
