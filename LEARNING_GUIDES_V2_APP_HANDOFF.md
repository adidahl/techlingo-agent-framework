# Learning Guides v2 — Techlingo Apps handoff

`materials-v2` is an additive guide contract. Importing it must never create, replace, reorder, or delete courses, modules, units, questions, flashcards, mastery records, mistake queues, or compiled progression bundles.

## Import identity and integrity

- Validate `schemas/materials-v2.schema.json`, then verify every `manifest.files` byte count and SHA‑256 before parsing guide payloads.
- Reject unknown `course_import_key`, module, base-lesson, or covered-unit identities.
- Every guide maps one base lesson to exactly `<lesson>-l1`, `<lesson>-l2`, and `<lesson>-l3` in that order.
- Upsert by `(course_import_key, guide_bundle_version, guide_key)`. A different content address under the same bundle version is a conflict, not an implicit overwrite.
- `curriculum_contract_hash` mismatch is a compatibility warning. Identity mismatches are errors.
- Store `content_hash` and `asset_manifest_hash` separately. Updating an object key or poster must not look like rewritten teaching content.
- `theme_version` and `runtime_version` are required app capabilities. Reject an unsupported major version before writing any guide.

Suggested storage shape, adapted to the app's house naming:

```sql
learning_guides(
  id, course_id, module_import_key, base_lesson_import_key, guide_key,
  bundle_version, locale, content_json, content_hash, asset_manifest_hash,
  theme_version, runtime_version, enabled, created_at, updated_at
)

learning_guide_progress(
  user_id, guide_id, status, last_block_id, updated_at,
  unique(user_id, guide_id)
)
```

Allowed progress states are `not_seen`, `started`, `completed`, and `skipped`. Imported content and per-user progress have separate lifecycles; a guide upsert must not reset progress.

## Learner runtime

The reference transition and event contract is implemented in `src/techlingo_workflow/guides/runtime.py`.

1. Auto-open only when the learner enters `<base-lesson>-l1` with `status=not_seen` and the per-course guide feature flag enabled.
2. Opening changes `not_seen → started`.
3. “Skip for now” changes `not_seen|started → skipped` and continues to the requested quiz.
4. “Start Level 1” changes any state to `completed` and continues to Level 1. Completion is explicit; never infer it from scroll position.
5. Never auto-open a `started`, `skipped`, or `completed` guide again. Keep a Guide action visible from all three levels.
6. Loading, media, WebGL, and rendering failures must fall back to typed text/poster content and must never block the quiz.

Emit only these content-safe events: `guide_opened`, `guide_skipped`, `guide_completed`, `guide_block_interacted`, and `guide_quiz_started`. Include stable guide/lesson/unit/block identifiers and a timestamp; do not include learner prose, source excerpts, or guide text.

## Rendering and security

- Typed JSON is authoritative. `guide.html` is a deterministic preview and no-runtime fallback.
- The app owns `guide-runtime-v1`; generated guides contain no executable code. Never evaluate strings from a guide as JavaScript, shader code, HTML, Mermaid, Python, or CSS.
- Bind CSS custom properties for Techlingo text, subtle text, surfaces, borders, accent, spacing, radius, and body font. The embedded stylesheet provides safe fallback values.
- Resolve `GuideAsset.object_key` through the app's configured MinIO media gateway/base URL. Object keys are stable; signed URLs are runtime concerns and must not be persisted back into guide content.
- Allow only declared asset IDs and media types. Use the integrity hash when caching. An unresolved optional asset renders its declared text/diagram/poster fallback, never a broken image.
- 3D scenes use approved primitives and controls from the typed scene. Lazy-load the app-owned Three.js renderer, keep one active canvas, and use the supplied long description/poster for reduced motion, WebGL failure, data saver, low-performance, and offline modes.
- Manim clips are normal media assets with poster, captions, transcript, duration, and fallback text. The app never executes Manim.

## Feature flag and rollout

Gate auto-open and Guide entry points per course. Importing a bundle while disabled is allowed; it stores content without changing the learner journey. Roll out one AI‑901 module first, verify phone/tablet/web rendering and event capture, then enable the remaining course guides.

Contract artifacts:

- Schema: `schemas/materials-v2.schema.json`
- Positive/negative fixtures: `tests/fixtures/materials-v2/`
- Deterministic fixture ZIP: `tests/fixtures/materials-v2/materials-v2-fixture.zip`
- Regenerator: `scripts/generate_guides_contract.py`

## Author review

The Next.js admin surface at `/guides` reads the author workspace directly. It
shows the planner rationale/evidence, all three candidate structures, judge
scores and rationale, current shipping choice, block pins, asset publication
state, and responsive learner previews. Human decisions are applied through
validated commands so hashes and deterministic HTML cannot drift:

```bash
python main.py course guides select-draft courses/<course> --lesson <lesson> --variant b
python main.py course guides edit-block courses/<course> --lesson <lesson> --block <block-id> --field text --value "Replacement text"
```

An edit adds `human_edited` provenance and pins the block by default. A later
build keeps pinned blocks while regenerating all unpinned material. Use
`edit-block ... --unpin` to return a block to normal regeneration.
