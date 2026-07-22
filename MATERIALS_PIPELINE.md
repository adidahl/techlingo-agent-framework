# Independent course materials pipeline

The materials pipeline reads a completed course workspace and writes only beneath that workspace's `materials/` directory. It does not call the course compiler, change course banks/curriculum/graph data, touch TechLingo Apps, or upload bundles.

```bash
python main.py course materials plan courses/<course-id>
python main.py course materials build courses/<course-id> --lesson <base-lesson-key>
python main.py course materials validate courses/<course-id>
python main.py course materials package courses/<course-id> --version 1
python main.py course materials status courses/<course-id>
```

`plan` creates `materials/config.yaml` on first use and then writes the deterministic selection report. Edit `threshold`, `minimum_coverage`, `minimum_module_coverage`, `force_include`, or `force_exclude` before rerunning it. `theme_version` controls the required manifest theme identifier. Overrides always win; the report retains any resulting coverage violation as a warning.

`build --lesson` always regenerates A, B, and C as one transaction. It makes an immutable brief from curriculum/graph/source/flashcard inputs, never exposes exercise question payloads to the model, retries each invalid variant up to three times, renders assets and sanitized HTML, and publishes only after every alternative passes. A failed run records the error while leaving the previous lesson directory byte-for-byte intact.

Omitting `--lesson` builds every selected lesson. Do not use that form for a full course without explicit generation approval.

`validate` and `package` never invoke a model. Packaging is blocked until every selected lesson is valid and every recorded failure is resolved. Production ZIPs are deterministic and named `materials-v1-v<version>-<content-address-prefix>.zip` beneath `materials/dist/`.

The default generator uses the subscription backend/model from `materials/config.yaml`. `TECHLINGO_MATERIALS_OFFLINE=1` selects a deterministic template generator exclusively for repository tests and contract-fixture regeneration; it is not a production authoring mode.
