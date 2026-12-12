from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..materials.models import ProvenanceEntry
from ..materials.workspace import sha256_json


GUIDE_SCHEMA = "materials-v2"
GUIDE_RUNTIME = "guide-runtime-v1"
GUIDE_THEME = "techlingo-guide-v1"


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PlannerEvidence(StrictModel):
    deterministic_score: int = Field(ge=0, le=100)
    source_emphasis: float = Field(ge=0, le=100)
    graph_centrality: float = Field(ge=0, le=100)
    concept_complexity: float = Field(ge=0, le=100)
    mechanism_decision_depth: float = Field(ge=0, le=100)
    confusable_density: float = Field(ge=0, le=100)


class GuidePlanDecision(StrictModel):
    base_lesson_import_key: str = Field(min_length=1)
    module_import_key: str = Field(min_length=1)
    decision: Literal["guide", "skip"]
    reasons: list[str] = Field(min_length=1)
    concept_ids: list[str]
    target_duration_minutes: int = Field(ge=3, le=6)
    suggested_block_types: list[
        Literal[
            "definition", "example", "comparison", "uml", "reveal",
            "interactive_3d", "manim_clip", "media", "summary",
        ]
    ]
    expected_asset_kinds: list[Literal["image", "video", "poster", "captions", "3d_model"]]
    covered_unit_import_keys: list[str] = Field(min_length=3, max_length=3)
    evidence: PlannerEvidence
    override: Literal["force_include", "force_exclude"] | None = None

    @model_validator(mode="after")
    def validate_lesson_scope(self) -> "GuidePlanDecision":
        expected = [f"{self.base_lesson_import_key}-l{level}" for level in (1, 2, 3)]
        if self.covered_unit_import_keys != expected:
            raise ValueError("planner decisions must map their base lesson to Levels 1-3")
        if self.decision == "guide" and not self.concept_ids:
            raise ValueError("selected guide decisions require lesson concepts")
        if self.decision == "skip" and self.concept_ids:
            raise ValueError("skipped decisions must not publish guide concepts")
        return self


class GuidePlan(StrictModel):
    schema_version: Literal["guide-plan-v2"] = "guide-plan-v2"
    course_import_key: str
    curriculum_contract_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    planning_input_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    planner: str
    decisions: list[GuidePlanDecision] = Field(min_length=1)
    warnings: list[str] = Field(default_factory=list)
    plan_hash: str = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def validate_plan_hash(self) -> "GuidePlan":
        keys = [item.base_lesson_import_key for item in self.decisions]
        if len(keys) != len(set(keys)):
            raise ValueError("guide plan contains more than one decision for a base lesson")
        core = self.model_dump(mode="json", exclude={"plan_hash"})
        if self.plan_hash != sha256_json(core):
            raise ValueError("guide plan hash does not match its immutable content")
        return self


class BlockBase(StrictModel):
    block_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]*$")
    provenance: list[ProvenanceEntry] = Field(min_length=1)
    pinned: bool = False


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


class ComparisonBlock(BlockBase):
    type: Literal["comparison"]
    caption: str = Field(min_length=1)
    columns: list[str] = Field(min_length=2, max_length=4)
    rows: list[list[str]] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_width(self) -> "ComparisonBlock":
        if any(len(row) != len(self.columns) for row in self.rows):
            raise ValueError("every comparison row must match the column count")
        return self


class SummaryBlock(BlockBase):
    type: Literal["summary"]
    title: str = "Remember this"
    points: list[str] = Field(min_length=2)


class DiagramNode(StrictModel):
    id: str = Field(pattern=r"^[a-zA-Z][a-zA-Z0-9_-]*$")
    label: str = Field(min_length=1)
    detail: str | None = None


class DiagramEdge(StrictModel):
    source: str
    target: str
    label: str | None = None
    style: Literal["solid", "dashed"] = "solid"


class UmlDiagramBlock(BlockBase):
    type: Literal["uml"]
    notation: Literal["flow", "sequence", "component", "class", "concept_map"]
    title: str = Field(min_length=1)
    alt: str = Field(min_length=1)
    nodes: list[DiagramNode] = Field(min_length=2, max_length=16)
    edges: list[DiagramEdge] = Field(min_length=1, max_length=32)

    @model_validator(mode="after")
    def validate_edges(self) -> "UmlDiagramBlock":
        ids = {node.id for node in self.nodes}
        missing = {edge.source for edge in self.edges} | {edge.target for edge in self.edges}
        missing -= ids
        if missing:
            raise ValueError(f"diagram edges reference unknown nodes: {', '.join(sorted(missing))}")
        return self


class RevealStep(StrictModel):
    label: str = Field(min_length=1)
    text: str = Field(min_length=1)


class RevealBlock(BlockBase):
    type: Literal["reveal"]
    title: str = Field(min_length=1)
    intro: str = Field(min_length=1)
    steps: list[RevealStep] = Field(min_length=2, max_length=8)
    fallback_summary: str = Field(min_length=1)


class SceneObject(StrictModel):
    id: str = Field(pattern=r"^[a-zA-Z][a-zA-Z0-9_-]*$")
    primitive: Literal["sphere", "cube", "plane", "arrow", "point", "label"]
    label: str = Field(min_length=1)
    position: tuple[float, float, float]
    scale: tuple[float, float, float] = (1.0, 1.0, 1.0)
    color_role: Literal["primary", "secondary", "accent", "muted", "positive", "warning"] = "primary"


class SceneConnection(StrictModel):
    source: str
    target: str
    label: str | None = None


class SceneCamera(StrictModel):
    position: tuple[float, float, float] = (0.0, 2.0, 7.0)
    target: tuple[float, float, float] = (0.0, 0.0, 0.0)
    min_distance: float = Field(default=3.0, gt=0)
    max_distance: float = Field(default=14.0, gt=0)


class SceneStep(StrictModel):
    title: str = Field(min_length=1)
    explanation: str = Field(min_length=1)
    highlight_object_ids: list[str] = Field(default_factory=list)


class InteractiveScene3DBlock(BlockBase):
    type: Literal["interactive_3d"]
    scene_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]*$")
    preset: Literal["vector_space", "token_embedding", "database_layers", "network", "custom_primitives"]
    title: str = Field(min_length=1)
    alt: str = Field(min_length=1)
    long_description: str = Field(min_length=1)
    objects: list[SceneObject] = Field(min_length=2, max_length=500)
    connections: list[SceneConnection] = Field(default_factory=list, max_length=500)
    camera: SceneCamera = Field(default_factory=SceneCamera)
    steps: list[SceneStep] = Field(min_length=1, max_length=8)
    controls: list[Literal["orbit", "pinch", "select", "reset", "step"]] = Field(default_factory=lambda: ["orbit", "pinch", "reset", "step"])
    fallback_asset_id: str | None = Field(default=None, pattern=r"^[a-z0-9][a-z0-9-]*$")

    @model_validator(mode="after")
    def validate_scene_links(self) -> "InteractiveScene3DBlock":
        ids = {item.id for item in self.objects}
        referenced = {item.source for item in self.connections} | {item.target for item in self.connections}
        referenced |= {value for step in self.steps for value in step.highlight_object_ids}
        missing = referenced - ids
        if missing:
            raise ValueError(f"3D scene references unknown objects: {', '.join(sorted(missing))}")
        return self


class StoryboardBeat(StrictModel):
    start_seconds: float = Field(ge=0)
    duration_seconds: float = Field(gt=0, le=20)
    caption: str = Field(min_length=1)
    visual_action: Literal["introduce", "transform", "connect", "compare", "highlight", "resolve"]
    object_labels: list[str] = Field(default_factory=list)


class ManimClipBlock(BlockBase):
    type: Literal["manim_clip"]
    asset_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]*$")
    poster_asset_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]*$")
    captions_asset_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]*$")
    template: Literal["vector_transform", "token_flow", "layered_system", "comparison", "concept_sequence"]
    title: str = Field(min_length=1)
    alt: str = Field(min_length=1)
    transcript: str = Field(min_length=1)
    duration_seconds: int = Field(gt=0, le=60)
    storyboard: list[StoryboardBeat] = Field(min_length=1, max_length=12)
    fallback_text: str = Field(min_length=1)


class MediaSlotBlock(BlockBase):
    type: Literal["media"]
    asset_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]*$")
    role: Literal["illustration", "photo", "screenshot", "chart"]
    title: str = Field(min_length=1)
    caption: str | None = None
    alt: str = Field(min_length=1)
    editorial_brief: str = Field(min_length=1)
    aspect_ratio: str = Field(default="16:9", pattern=r"^[1-9][0-9]*:[1-9][0-9]*$")
    optional: bool = True
    fallback_text: str = Field(min_length=1)


GuideBlock = Annotated[
    Union[
        HeadingBlock, ParagraphBlock, DefinitionBlock, ExampleBlock, CalloutBlock,
        StepsBlock, ComparisonBlock, SummaryBlock, UmlDiagramBlock, RevealBlock,
        InteractiveScene3DBlock, ManimClipBlock, MediaSlotBlock,
    ],
    Field(discriminator="type"),
]


class GuideAsset(StrictModel):
    asset_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]*$")
    kind: Literal["image", "video", "poster", "captions", "3d_model"]
    status: Literal["placeholder", "rendered", "published"] = "placeholder"
    media_type: str | None = None
    local_path: str | None = Field(default=None, pattern=r"^assets/[A-Za-z0-9._/-]+$")
    object_key: str | None = Field(
        default=None,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*(?:/[A-Za-z0-9][A-Za-z0-9._-]*)*$",
    )
    sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    bytes: int | None = Field(default=None, ge=0)
    width: int | None = Field(default=None, gt=0)
    height: int | None = Field(default=None, gt=0)
    duration_seconds: float | None = Field(default=None, gt=0, le=60)
    alt: str = Field(min_length=1)
    transcript: str | None = None
    poster_asset_id: str | None = Field(default=None, pattern=r"^[a-z0-9][a-z0-9-]*$")
    captions_asset_id: str | None = Field(default=None, pattern=r"^[a-z0-9][a-z0-9-]*$")
    license: str | None = None
    required: bool = False
    fallback: Literal["omit", "text", "poster", "diagram"] = "text"
    provenance: list[ProvenanceEntry] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_materialization_state(self) -> "GuideAsset":
        if self.status == "rendered" and not (self.local_path and self.sha256 and self.bytes is not None and self.media_type):
            raise ValueError("rendered assets require a local path, media type, hash, and byte count")
        if self.status == "published" and not (self.object_key and self.sha256 and self.bytes is not None and self.media_type):
            raise ValueError("published assets require an object key, media type, hash, and byte count")
        return self


class GuideDraft(StrictModel):
    schema_version: Literal["guide-draft-v2"] = "guide-draft-v2"
    variant: Literal["a", "b", "c"]
    guide_key: str
    title: str = Field(min_length=1)
    objective: str = Field(min_length=1)
    estimated_duration_minutes: int = Field(ge=2, le=8)
    concept_ids: list[str] = Field(min_length=1)
    blocks: list[GuideBlock] = Field(min_length=4)
    assets: list[GuideAsset] = Field(default_factory=list)
    brief_hash: str = Field(pattern=r"^[0-9a-f]{64}$")


class JudgeScore(StrictModel):
    variant: Literal["a", "b", "c"]
    accuracy: int = Field(ge=0, le=100)
    beginner_clarity: int = Field(ge=0, le=100)
    concept_coverage: int = Field(ge=0, le=100)
    mobile_readability: int = Field(ge=0, le=100)
    interaction_value: int = Field(ge=0, le=100)
    accessibility: int = Field(ge=0, le=100)
    non_duplication: int = Field(ge=0, le=100)
    quiz_separation: int = Field(ge=0, le=100)
    total: int = Field(ge=0, le=100)
    issues: list[str] = Field(default_factory=list)


class GuideJudgement(StrictModel):
    schema_version: Literal["guide-judgement-v2"] = "guide-judgement-v2"
    selected_variant: Literal["a", "b", "c"]
    scores: list[JudgeScore] = Field(min_length=3, max_length=3)
    rationale: str = Field(min_length=1)
    synthesized_blocks: list[GuideBlock] | None = None
    passed: bool


class GuideReview(StrictModel):
    passed: bool
    selected_variant: Literal["a", "b", "c"]
    judge: str
    score: int = Field(ge=0, le=100)
    issues: list[str] = Field(default_factory=list)


class LearningGuide(StrictModel):
    schema_version: Literal["materials-v2"] = GUIDE_SCHEMA
    guide_key: str
    course_import_key: str
    module_import_key: str
    base_lesson_import_key: str
    covered_unit_import_keys: list[str] = Field(min_length=3, max_length=3)
    locale: str = Field(pattern=r"^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*$")
    title: str = Field(min_length=1)
    objective: str = Field(min_length=1)
    estimated_duration_minutes: int = Field(ge=2, le=8)
    concept_ids: list[str] = Field(min_length=1)
    provenance: list[ProvenanceEntry] = Field(min_length=1)
    blocks: list[GuideBlock] = Field(min_length=4)
    assets: list[GuideAsset] = Field(default_factory=list)
    brief_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    content_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    asset_manifest_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    review: GuideReview


class BundleGuide(StrictModel):
    guide_key: str
    base_lesson_import_key: str
    module_import_key: str
    covered_unit_import_keys: list[str] = Field(min_length=3, max_length=3)
    guide_path: str
    preview_path: str
    content_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    asset_manifest_hash: str = Field(pattern=r"^[0-9a-f]{64}$")


class ManifestFile(StrictModel):
    path: str
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    bytes: int = Field(ge=0)


class GuideBundle(StrictModel):
    schema_version: Literal["materials-v2"] = GUIDE_SCHEMA
    course_import_key: str
    guide_bundle_version: int = Field(ge=1)
    locale: str
    theme_version: str
    runtime_version: str
    curriculum_contract_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    plan_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    content_address: str = Field(pattern=r"^[0-9a-f]{64}$")
    guides: list[BundleGuide] = Field(min_length=1)
    files: list[ManifestFile] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_content_address(self) -> "GuideBundle":
        core = self.model_dump(mode="json", exclude={"content_address"})
        if self.content_address != sha256_json(core):
            raise ValueError("bundle content address does not match its manifest")
        return self


GuideDraft.model_rebuild()
LearningGuide.model_rebuild()
