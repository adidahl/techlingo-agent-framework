# Materials v1 — TechLingo Apps handoff

`materials-v1` is an independent, additive content contract. Importing it must not create or replace a course, module, unit, question, flashcard, learner-progress record, or generated course bundle. It attaches three optional learning-material alternatives to an existing Level 1 lesson unit.

## Identity and import semantics

The app resolves identities in this order:

1. `course_import_key` must match an existing course.
2. `module_import_key` must match the existing module containing the base lesson.
3. `base_lesson_import_key` is the curriculum lesson key.
4. `level_1_unit_import_key` is explicit and currently equals `<base_lesson_import_key>-l1` for leveled courses.

Unknown or mismatched identities reject the whole bundle. A material import is an idempotent upsert keyed by `(course_import_key, material_bundle_version, base_lesson_import_key, variant)`. Exactly `a`, `b`, and `c` must arrive together. Apps must not accept partial alternative updates.

`material_bundle_version` is the publisher-controlled semantic import version. `content_address` identifies the exact manifest core and supports duplicate detection. A new content address with the same material bundle version is a conflict, not an implicit overwrite.

`locale` is the BCP 47-style content locale inherited from `course.yaml`. `theme_version` identifies the rendering contract used by every supplied preview; this bundle requires `material-theme-v1`. Both fields are required manifest context and are included in the content address.

## Hashes

`curriculum_contract_hash` is a compatibility signal, not an import lock. If it differs from the app's course hash, or if the app/course cannot provide a comparison hash, emit an import warning and continue with normal identity and content validation. Do not reject solely because the hash mismatches or is unavailable. The incoming materials-v1 manifest still carries its producer-computed hash; older compatibility paths that receive no incoming hash should warn in the same way.

### Canonical curriculum-hash algorithm

The current algorithm is `techlingo-curriculum-contract-v1`:

1. Read the course import key, curriculum modules in authored order, and the concept graph indexed by concept ID.
2. Project exactly this JSON value. Arrays preserve the shown source order. `order` is zero-based within its module. A concept source reference is included when the lesson's ordered concept ID exists in the graph and its `source` object is non-empty; the source object is copied without field renaming or text normalization.

   ```json
   {
     "course_import_key": "<course.id>",
     "modules": [
       {
         "key": "<module.key>",
         "source_file": "<module.source_file or null>",
         "lessons": [
           {
             "key": "<lesson.key>",
             "order": 0,
             "slo": "<lesson.slo>",
             "concepts": ["<concept-id in curriculum order>"],
             "source_references": [
               {"<source-field>": "<verbatim value copied from concept.source>"}
             ]
           }
         ]
       }
     ]
   }
   ```

3. Serialize with UTF-8 JSON using lexicographically sorted object keys, no ASCII escaping, and separators `,` and `:` with no added whitespace. In Python terms: `json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))`. Do not append a newline and do not perform Unicode normalization.
4. SHA-256 hash those exact UTF-8 bytes and encode the digest as 64 lowercase hexadecimal characters.

The projection deliberately excludes titles, generated material, exercise/quiz questions and answers, flashcards, build timestamps, and generated-question references. Module and lesson array position carries authored order; the lesson's explicit `order` value is also hashed.

Future course-bundle manifests should add `curriculum_contract_hash` plus an algorithm identifier such as `curriculum_contract_hash_algorithm: techlingo-curriculum-contract-v1`. This lets apps compare hashes directly when available while retaining warning-only behavior for older bundles.

Every payload entry in `manifest.files` has a SHA-256 and byte count. `manifest.json` is excluded from this list to avoid a circular self-hash. Verify every listed file before parsing any lesson. Reject missing, extra, or hash-mismatched payloads. The ZIP filename includes the first 16 hexadecimal characters of the manifest `content_address` for production bundles.

## ZIP layout

```text
manifest.json
lessons/<base-lesson-import-key>/
  brief.json
  variants/
    a.json
    a.html
    b.json
    b.html
    c.json
    c.html
  assets/
    <variant>-<asset-id>.svg
    <variant>-<asset-id>.webp
```

Variant JSON is authoritative. Preview HTML is a pre-rendered, learner-facing convenience and must agree with it. SVG is static; raster content is WebP. Asset metadata includes the hash, dimensions, alt text, internal provenance, and a source page when one exists.

## Typed content and provenance

Alternatives contain only these block discriminators: `heading`, `paragraph`, `definition`, `example`, `callout`, `steps`, `comparison_table`, `diagram`, `image`, and `summary`. Apps should render typed blocks natively when possible and may use the supplied preview as a fallback.

Block and asset provenance is internal metadata. Preserve it for audit/editor workflows, but never display it to learners. The allowed origins are `source_grounded`, `curriculum_derived`, `flashcard_derived`, `ai_supplemented`, and `human_edited`. AI supplementation or human editing alone does not establish a factual claim.

## Sanitization expectations

Preview HTML is generated with the manifest's `theme_version` (`material-theme-v1`) and contains no visible citations, quiz questions, scripts, tracking, forms, event handlers, JavaScript URLs, or learner interactions. Apps must still sanitize on import and render: allow structural text/table/image elements and CSS needed by the theme; reject scripts, embedded documents, forms, media players, inline event attributes, unsafe URLs, and unexpected remote assets. Do not trust a preview merely because its file hash is valid.

Import is blocked for missing required manifest context such as `locale` or `theme_version`, missing objectives or concepts, invalid provenance, missing/corrupt assets, unsafe HTML, invalid heading or table structure, missing alt text, insufficient theme contrast, duration outside 2–8 minutes, a variant count other than three, unresolved build failures, or unknown identities. Curriculum-hash mismatch or comparison unavailability is warning-only.

## Contract artifacts

- Formal schema: `schemas/materials-v1.schema.json`
- Positive fixtures: `tests/fixtures/materials-v1/valid/`
- Negative fixtures: `tests/fixtures/materials-v1/invalid/`
- Small deterministic app-test bundle: `tests/fixtures/materials-v1/materials-v1-fixture.zip`

Regenerate these artifacts with:

```bash
PYTHONPATH=src .venv/bin/python scripts/generate_materials_contract.py
```
