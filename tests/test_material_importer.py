import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from techlingo_importer.importer import ImportError, MicrosoftLearn, run_import


PATH = "https://learn.microsoft.com/en-us/training/paths/example/"
MODULE = "https://learn.microsoft.com/en-us/training/modules/example-module/"
UNIT = MODULE + "1-introduction"


class FixtureProvider(MicrosoftLearn):
    def __init__(self):
        super().__init__()
        self.requests = []
        self.body = "<h2>Example</h2><p>Lesson text.</p>"

    def _get(self, url, limit=8_000_000):
        self.requests.append(url)
        if url == PATH:
            html = '<main id="main"><h1>Example path</h1><div data-bi-name="module"><a href="../../modules/example-module/">Example module</a><a href="../../modules/example-module/">Example module</a></div></main>'
        elif url == MODULE:
            html = '<main id="main"><h1>Example module</h1><ul id="unit-list"><li><a class="unit-title" href="1-introduction">Introduction</a></li></ul></main>'
        elif url == UNIT:
            html = f'<main id="main"><div id="module-unit-content">{self.body}<img alt="Example diagram" src="/media/example.png"></div></main>'
        elif url.endswith("/media/example.png"):
            return b"test-image-bytes", "image/png"
        else:
            raise ImportError(f"Unexpected URL: {url}")
        return html.encode(), "text/html"


def test_dry_run_and_link_export(tmp_path):
    provider = FixtureProvider()
    output = tmp_path / "materials"
    run_import(output, [PATH, MODULE, PATH], dry_run=True, provider=provider)
    assert not output.exists()
    assert UNIT not in provider.requests
    run_import(output, [PATH, MODULE], provider=provider)
    root = output / "example"
    manifest = json.loads((root / "sources.json").read_text())
    assert len(manifest["pages"]) == 3
    assert manifest["content"] is False
    assert UNIT in (root / "01-example-module/01-introduction.md").read_text()
    assert not (output / "example-module").exists()
    results = []
    run_import(output, [PATH], provider=provider, echo=results.append)
    assert results[-1] == "  0 files written"


def test_content_refresh_protects_edits_and_records_assets(tmp_path):
    provider = FixtureProvider()
    run_import(tmp_path, [PATH], content=True, images=True, provider=provider)
    root = tmp_path / "example"
    unit = root / "01-example-module/01-introduction.md"
    assert "## Example" in unit.read_text()
    manifest = json.loads((root / "sources.json").read_text())
    asset = next(iter(manifest["images"]))
    assert (root / asset).read_bytes() == b"test-image-bytes"
    assert Path(asset).name in unit.read_text()
    provider.body = "<p>Updated lesson.</p>"
    provider.cache.clear()
    with pytest.raises(ImportError, match="Existing file differs"):
        run_import(tmp_path, [PATH], content=True, images=True, provider=provider)
    run_import(tmp_path, [PATH], content=True, images=True, refresh=True, provider=provider)
    assert "Updated lesson" in unit.read_text()
    unit.write_text("My notes", encoding="utf-8")
    with pytest.raises(ImportError, match="Existing file differs"):
        run_import(tmp_path, [PATH], content=True, images=True, refresh=True, provider=provider)
    assert unit.read_text() == "My notes"


def test_invalid_source_and_existing_legacy_files(tmp_path):
    provider = FixtureProvider()
    with pytest.raises(ImportError, match="Unsupported"):
        run_import(tmp_path, ["https://example.com/training/paths/example/"], provider=provider)
    root = tmp_path / "example"
    root.mkdir()
    (root / "README.md").write_text("Existing notes", encoding="utf-8")
    with pytest.raises(ImportError, match="Existing file differs"):
        run_import(tmp_path, [PATH], refresh=True, provider=provider)
    assert list(root.iterdir()) == [root / "README.md"]


def test_failed_lesson_does_not_write_partial_group(tmp_path):
    class BrokenProvider(FixtureProvider):
        def unit_content(self, page, *, images):
            raise ImportError("Network interrupted")

    with pytest.raises(ImportError, match="Network interrupted"):
        run_import(tmp_path, [PATH], content=True, provider=BrokenProvider())
    assert not list(tmp_path.iterdir())


def test_refresh_retires_only_importer_managed_files(tmp_path):
    provider = FixtureProvider()
    run_import(tmp_path, [PATH], content=True, images=True, provider=provider)
    root = tmp_path / "example"
    manifest = json.loads((root / "sources.json").read_text())
    asset = root / next(iter(manifest["images"]))
    note = asset.parent / "personal-notes.txt"
    note.write_text("Keep me", encoding="utf-8")
    run_import(tmp_path, [PATH], content=True, refresh=True, provider=provider)
    assert not asset.exists()
    assert note.read_text() == "Keep me"


def test_course_cli_routes_to_importer(tmp_path, monkeypatch):
    from techlingo_workflow.cli_course import course_app
    from techlingo_importer import importer

    monkeypatch.setattr(importer, "MicrosoftLearn", FixtureProvider)
    result = CliRunner().invoke(course_app, ["import", str(tmp_path), "--url", PATH])
    assert result.exit_code == 0, result.output
    assert (tmp_path / "materials/example/sources.json").exists()
