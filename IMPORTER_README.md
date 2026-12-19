# Course materials importer

The importer discovers Microsoft Learn learning paths and modules, creates ordered Markdown files and records source URLs in a JSON manifest. It runs independently of TechLingo's course generation and needs no API key or model subscription.

## Standalone setup

Clone this repository, open a terminal in its root and install the three importer dependencies. Python 3.13 is recommended. A virtual environment is optional.

```sh
python -m venv .venv
```

Activate it on macOS or Linux with `source .venv/bin/activate`, or on Windows PowerShell with `.venv\Scripts\Activate.ps1`. Then run:

```sh
python -m pip install -r requirements-importer.txt
python scripts/import_materials.py --help
```

Export an entire learning path to another project's folder:

```sh
python scripts/import_materials.py --output /path/to/project/materials --url https://learn.microsoft.com/en-us/training/paths/architect-agentic-ai-business-solutions/
```

On Windows, use a destination such as `C:\Projects\MyProject\materials`. Quote paths containing spaces. The output folder can be outside this repository. Repeat `--url` for multiple paths or individual modules.

By default the export contains linked indexes and per-unit source references. To export lesson text for your own permitted use, add `--include-content`. Add `--images` when you have permission to copy the images. Microsoft Learn's [terms of use](https://learn.microsoft.com/en-us/legal/termsofuse) and any applicable content licenses govern reuse, including distribution or commercial projects. The manifest retains the source and copyright attribution. Interactive videos, quizzes and assessments remain available through the source links; exported text may omit interactive elements.

## TechLingo CLI

With the normal framework dependencies installed, the same importer is available through the course CLI:

```sh
python main.py course import courses/ab-100 --url https://learn.microsoft.com/en-us/training/paths/architect-agentic-ai-business-solutions/ --dry-run
```

Remove `--dry-run` to write into `courses/ab-100/materials`. Add `--include-content` and `--images` as appropriate. The importer creates the materials directory and can run before course initialization.

## Behavior and output

- `--dry-run` fetches the learning path and module indexes, reports ordered modules and unit counts, and creates no files.
- Identical files are skipped. `--refresh` updates importer-owned files that have not been edited. Existing manually authored or legacy files are preserved; use a fresh output location for a first import of those materials.
- Repeated URLs and modules already present in a requested learning path are deduplicated. Multiple learning paths retain their own module ordering.
- Network errors are reported with their source URL. Requests have bounded timeouts and retry transient HTTP failures. Re-running an interrupted request is safe; a partially updated export can be inspected and recovered using a fresh output directory if necessary.
- The importer supports English and locale-specific Microsoft Learn URLs. Resources use relative local paths when downloaded. Individual module exports use their own top-level folder.

```text
materials/<learning-path-slug>/
  README.md
  sources.json
  01-<module-slug>/
    README.md
    01-introduction.md
    02-<unit-slug>.md
    images/
```

Each manifest records page and downloaded image URLs, export mode, applicable terms and SHA-256 hashes used to protect local edits. Refresh removes obsolete, unedited files tracked by the importer and stops if an obsolete file has local edits. Repeat the original export options when refreshing to retain the same content mode. Source files can be copied directly to another project subject to their reuse terms.

The shared implementation lives in `src/techlingo_importer/importer.py`. Other providers can implement its `Provider` interface. The standalone entry point and the framework CLI call the same function.
