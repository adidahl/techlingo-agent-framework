export type GuideStatus = 'not_seen' | 'started' | 'completed' | 'skipped';

export interface GuideAsset {
    asset_id: string;
    kind: 'image' | 'video' | 'poster' | 'captions' | '3d_model';
    status: 'placeholder' | 'rendered' | 'published';
    object_key?: string | null;
    local_path?: string | null;
    preview_url?: string | null;
    alt: string;
    transcript?: string | null;
    poster_asset_id?: string | null;
    captions_asset_id?: string | null;
}

export interface GuideBlock {
    type: string;
    block_id: string;
    [key: string]: unknown;
}

export interface LearningGuide {
    schema_version: 'materials-v2';
    guide_key: string;
    base_lesson_import_key: string;
    covered_unit_import_keys: string[];
    title: string;
    objective: string;
    estimated_duration_minutes: number;
    concept_ids: string[];
    provenance: Array<{ kind: string; note?: string | null }>;
    blocks: GuideBlock[];
    assets: GuideAsset[];
    review?: {
        passed: boolean;
        selected_variant: 'a' | 'b' | 'c';
        judge: string;
        score: number;
        issues: string[];
    };
}

export interface PlannerEvidence {
    deterministic_score: number;
    source_emphasis: number;
    graph_centrality: number;
    concept_complexity: number;
    mechanism_decision_depth: number;
    confusable_density: number;
}

export interface PlanDecision {
    base_lesson_import_key: string;
    module_import_key: string;
    decision: 'guide' | 'skip';
    reasons: string[];
    concept_ids: string[];
    target_duration_minutes: number;
    suggested_block_types: string[];
    expected_asset_kinds: string[];
    covered_unit_import_keys: string[];
    evidence: PlannerEvidence;
    override?: 'force_include' | 'force_exclude' | null;
}

export interface GuideDraft {
    variant: 'a' | 'b' | 'c';
    title: string;
    objective: string;
    estimated_duration_minutes: number;
    concept_ids: string[];
    blocks: GuideBlock[];
    assets: GuideAsset[];
}

export interface JudgeScore {
    variant: 'a' | 'b' | 'c';
    accuracy: number;
    beginner_clarity: number;
    concept_coverage: number;
    mobile_readability: number;
    interaction_value: number;
    accessibility: number;
    non_duplication: number;
    quiz_separation: number;
    total: number;
    issues: string[];
}

export interface GuideJudgement {
    selected_variant: 'a' | 'b' | 'c';
    scores: JudgeScore[];
    rationale: string;
    passed: boolean;
}

export interface AuthorWorkspace {
    drafts: GuideDraft[];
    judgement: GuideJudgement | null;
}
