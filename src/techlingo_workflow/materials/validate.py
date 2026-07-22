from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path

from .models import MaterialVariant
from .workspace import sha256_bytes, sha256_json


STYLE = {"a": "concise_visual", "b": "worked_examples", "c": "deeper_explanation"}
FORBIDDEN_TAGS = {"script", "iframe", "object", "embed", "form", "input", "button", "select", "textarea", "audio", "video"}


class _SafetyParser(HTMLParser):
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
            if name in {"href", "src"} and (value.startswith("javascript:") or value.startswith("data:text/html")):
                self.errors.append(f"unsafe URL in {name}")


def validate_variant(
    variant: MaterialVariant,
    brief: dict,
    *,
    html: str | None = None,
    lesson_root: Path | None = None,
    quiz_texts: list[str] | None = None,
) -> list[str]:
    errors: list[str] = []
    required = set(brief["required_concept_ids"])
    actual = set(variant.concept_ids)
    if required - actual:
        errors.append(f"missing required concepts: {', '.join(sorted(required - actual))}")
    if actual - required:
        errors.append(f"unknown concept ids: {', '.join(sorted(actual - required))}")
    if variant.brief_hash != brief["brief_hash"]:
        errors.append("brief hash does not match immutable brief")
    brief_body = {key: value for key, value in brief.items() if key != "brief_hash"}
    if brief.get("brief_hash") != sha256_json(brief_body):
        errors.append("immutable brief content hash is invalid")
    if variant.style != STYLE[variant.variant]:
        errors.append(f"variant {variant.variant} has wrong style {variant.style}")
    target = brief["duration_targets"][variant.variant]
    if variant.estimated_duration_minutes != target:
        errors.append(f"duration must match {brief['complexity']} profile target {target} minutes")
    if not 2 <= variant.estimated_duration_minutes <= 8:
        errors.append("duration is outside 2–8 minutes")
    if not variant.review.passed or variant.review.issues:
        errors.append("variant self-review is not clean")

    previous_heading = 1
    asset_refs: set[str] = set()
    valid_source_refs = {
        (
            item["source_file"], item.get("heading"), item.get("line_start"),
            item.get("line_end"), item.get("page"), item.get("excerpt_hash"),
        )
        for item in brief.get("source_excerpts", [])
    }
    for index, block in enumerate(variant.blocks):
        grounding = [p for p in block.provenance if p.kind in {"source_grounded", "curriculum_derived", "flashcard_derived"}]
        if not grounding:
            errors.append(f"block {index} has no valid factual provenance")
        for provenance in block.provenance:
            if provenance.kind == "source_grounded" and not provenance.source_refs:
                errors.append(f"block {index} source_grounded provenance has no source reference")
            for reference in provenance.source_refs:
                identity = (
                    reference.source_file, reference.heading, reference.line_start,
                    reference.line_end, reference.page, reference.excerpt_hash,
                )
                if provenance.kind == "source_grounded" and identity not in valid_source_refs:
                    errors.append(f"block {index} has a source reference outside the immutable brief")
        if block.type == "heading":
            if block.level > previous_heading + 1:
                errors.append(f"heading level jumps from h{previous_heading} to h{block.level}")
            previous_heading = block.level
        elif block.type == "comparison_table":
            for row_index, row in enumerate(block.rows):
                if len(row) != len(block.columns):
                    errors.append(f"comparison table row {row_index} has invalid column count")
        elif block.type == "diagram":
            node_ids = {node.id for node in block.nodes}
            for edge in block.edges:
                if edge.source not in node_ids or edge.target not in node_ids:
                    errors.append(f"diagram edge references an unknown node: {edge.source}->{edge.target}")
            asset_refs.add(block.asset_id)
        elif block.type == "image":
            asset_refs.add(block.asset_id)
        if hasattr(block, "alt") and not getattr(block, "alt").strip():
            errors.append(f"block {index} is missing alt text")

    assets = {asset.asset_id: asset for asset in variant.assets}
    for asset_id in asset_refs - set(assets):
        errors.append(f"missing asset metadata: {asset_id}")
    for asset_id in set(assets) - asset_refs:
        errors.append(f"unreferenced asset metadata: {asset_id}")
    if lesson_root:
        for asset in variant.assets:
            path = lesson_root / asset.path
            if not path.is_file():
                errors.append(f"missing asset file: {asset.path}")
            elif sha256_bytes(path.read_bytes()) != asset.sha256:
                errors.append(f"corrupt asset hash: {asset.path}")
            if asset.width <= 0 or asset.height <= 0 or not asset.alt:
                errors.append(f"invalid asset dimensions or alt text: {asset.path}")
            elif path.is_file():
                try:
                    if asset.media_type == "image/webp":
                        from PIL import Image
                        with Image.open(path) as image:
                            dimensions = image.size
                    else:
                        match = re.search(rb'viewBox="([^"]+)"', path.read_bytes())
                        values = match.group(1).split() if match else []
                        dimensions = (int(values[2]), int(values[3])) if len(values) == 4 else None
                    if dimensions != (asset.width, asset.height):
                        errors.append(f"asset dimensions do not match file: {asset.path}")
                except Exception as exc:
                    errors.append(f"corrupt asset metadata for {asset.path}: {exc}")

    if html is not None:
        parser = _SafetyParser()
        try: parser.feed(html)
        except Exception as exc: errors.append(f"invalid HTML: {exc}")
        errors.extend(parser.errors)
        if "material-theme-v1" not in html:
            errors.append("preview does not use material-theme-v1")
        from .render import render_html
        if html != render_html(variant):
            errors.append("preview HTML does not exactly match the typed-block renderer")
        if re.search(r"\b(?:citation|references?|sources?)\s*:", html, re.IGNORECASE) or re.search(r"\[[0-9]+\]", html):
            errors.append("learner HTML contains visible citations")
        if re.search(r"<script\b|\bon[a-z]+\s*=|tracking|analytics", html, re.IGNORECASE):
            errors.append("learner HTML contains scripts, tracking, or interactions")
        plain = re.sub(r"<[^>]+>", " ", html)
        normalized = " ".join(plain.split()).casefold()
        for quiz in quiz_texts or []:
            candidate = " ".join(quiz.split()).casefold()
            if len(candidate) >= 20 and candidate in normalized:
                errors.append("learner HTML contains quiz question text")
                break
        # Fixed theme colors: #172033 on #fff and #075985 on light panels both exceed WCAG AA.
        if "--ink:#172033" not in html or "--paper:#fff" not in html:
            errors.append("preview theme contrast tokens are missing or changed")
    return errors


def quiz_prompts(course, lesson_key: str) -> list[str]:
    try: bank = course.load_bank(lesson_key)
    except Exception: return []
    return [str(item.payload.get("prompt", "")) for item in bank.items if item.payload.get("prompt")]
