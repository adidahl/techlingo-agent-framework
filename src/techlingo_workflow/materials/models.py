from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field


MATERIALS_SCHEMA = "materials-v1"
BLOCK_TYPES = (
    "heading", "paragraph", "definition", "example", "callout", "steps",
    "comparison_table", "diagram", "image", "summary",
)
ProvenanceKind = Literal[
    "source_grounded", "curriculum_derived", "flashcard_derived",
    "ai_supplemented", "human_edited",
]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SourceReference(StrictModel):
    source_file: str
    heading: str | None = None
    line_start: int | None = Field(default=None, ge=1)
    line_end: int | None = Field(default=None, ge=1)
    page: int | None = Field(default=None, ge=1)
    excerpt_hash: str | None = None


class ProvenanceEntry(StrictModel):
    kind: ProvenanceKind
    source_refs: list[SourceReference] = Field(default_factory=list)
    note: str | None = None


class BlockBase(StrictModel):
    provenance: list[ProvenanceEntry] = Field(min_length=1)


class HeadingBlock(BlockBase):
    type: Literal["heading"]
    level: Literal[2, 3, 4]
    text: str = Field(min_length=1)


class ParagraphBlock(BlockBase):
    type: Literal["paragraph"]
    text: str = Field(min_length=1)


class DefinitionBlock(BlockBase):
    type: Literal["definition"]
    term: str = Field(min_length=1)
    definition: str = Field(min_length=1)


class ExampleBlock(BlockBase):
    type: Literal["example"]
    title: str = Field(min_length=1)
    text: str = Field(min_length=1)


class CalloutBlock(BlockBase):
    type: Literal["callout"]
    kind: Literal["note", "tip", "warning", "remember"] = "note"
    title: str = Field(min_length=1)
    text: str = Field(min_length=1)


class StepsBlock(BlockBase):
    type: Literal["steps"]
    title: str = Field(min_length=1)
    items: list[str] = Field(min_length=2)


class ComparisonTableBlock(BlockBase):
    type: Literal["comparison_table"]
    caption: str = Field(min_length=1)
    columns: list[str] = Field(min_length=2)
    rows: list[list[str]] = Field(min_length=1)


class DiagramNode(StrictModel):
    id: str = Field(pattern=r"^[a-zA-Z][a-zA-Z0-9_-]*$")
    label: str = Field(min_length=1)


class DiagramEdge(StrictModel):
    source: str
    target: str
    label: str | None = None


class DiagramBlock(BlockBase):
    type: Literal["diagram"]
    asset_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]*$")
    title: str = Field(min_length=1)
    alt: str = Field(min_length=1)
    nodes: list[DiagramNode] = Field(min_length=2)
    edges: list[DiagramEdge] = Field(min_length=1)


class ImageBlock(BlockBase):
    type: Literal["image"]
    asset_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]*$")
    caption: str | None = None
    alt: str = Field(min_length=1)


class SummaryBlock(BlockBase):
    type: Literal["summary"]
    title: str = "Summary"
    points: list[str] = Field(min_length=2)


MaterialBlock = Annotated[
    Union[
        HeadingBlock, ParagraphBlock, DefinitionBlock, ExampleBlock, CalloutBlock,
        StepsBlock, ComparisonTableBlock, DiagramBlock, ImageBlock, SummaryBlock,
    ],
    Field(discriminator="type"),
]


class Review(StrictModel):
    passed: bool
    reviewer: Literal["generator-self-review", "pipeline-validator", "human"]
    issues: list[str] = Field(default_factory=list)


class MaterialVariant(StrictModel):
    schema_version: Literal["materials-v1"] = MATERIALS_SCHEMA
    variant: Literal["a", "b", "c"]
    style: Literal["concise_visual", "worked_examples", "deeper_explanation"]
    title: str = Field(min_length=1)
    estimated_duration_minutes: int = Field(ge=2, le=8)
    concept_ids: list[str] = Field(min_length=1)
    blocks: list[MaterialBlock] = Field(min_length=3)
    assets: list["MaterialAsset"] = Field(default_factory=list)
    review: Review
    brief_hash: str = Field(pattern=r"^[0-9a-f]{64}$")


class MaterialAsset(StrictModel):
    asset_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]*$")
    path: str = Field(pattern=r"^assets/[A-Za-z0-9._/-]+$")
    media_type: Literal["image/svg+xml", "image/webp"]
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    alt: str = Field(min_length=1)
    provenance: list[ProvenanceEntry] = Field(min_length=1)
    source_page: int | None = Field(default=None, ge=1)


class BundleAlternative(StrictModel):
    variant: Literal["a", "b", "c"]
    material_path: str
    preview_path: str
    estimated_duration_minutes: int = Field(ge=2, le=8)
    concept_ids: list[str]
    assets: list[MaterialAsset]


class BundleLesson(StrictModel):
    base_lesson_import_key: str
    level_1_unit_import_key: str
    module_import_key: str
    importance_score: int = Field(ge=0, le=100)
    selection_reasons: list[str]
    alternatives: list[BundleAlternative] = Field(min_length=3, max_length=3)


class ManifestFile(StrictModel):
    path: str
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    bytes: int = Field(ge=0)


class MaterialBundle(StrictModel):
    schema_version: Literal["materials-v1"] = MATERIALS_SCHEMA
    course_import_key: str
    material_bundle_version: int = Field(ge=1)
    locale: str = Field(pattern=r"^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*$")
    theme_version: str = Field(pattern=r"^[a-z0-9][a-z0-9-]*-v[0-9]+$")
    curriculum_contract_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    content_address: str = Field(pattern=r"^[0-9a-f]{64}$")
    lessons: list[BundleLesson] = Field(min_length=1)
    files: list[ManifestFile] = Field(min_length=1)


MaterialVariant.model_rebuild()
