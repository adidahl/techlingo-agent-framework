"""Discover Microsoft Learn training and export a reproducible Markdown tree."""

from __future__ import annotations

import hashlib
import json
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
from urllib.parse import urljoin, urlsplit, urlunsplit

import requests
from bs4 import BeautifulSoup
from markdownify import markdownify
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


TERMS = "https://learn.microsoft.com/en-us/legal/termsofuse"
HOST = "learn.microsoft.com"
PAGE_PATTERN = re.compile(r"^/([a-z]{2}-[a-z]{2})/training/(paths|modules)/([a-z0-9-]+)(?:/([a-z0-9-]+))?/?$")
IMAGE_TYPES = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp", "image/gif": ".gif"}


class ImportError(ValueError):
    """A source or destination could not be safely imported."""


@dataclass(frozen=True)
class Page:
    title: str
    url: str


@dataclass(frozen=True)
class Module:
    page: Page
    units: tuple[Page, ...]


@dataclass(frozen=True)
class LearningPath:
    page: Page
    modules: tuple[Module, ...]


class Provider(Protocol):
    def discover(self, urls: list[str]) -> list[LearningPath]: ...

    def unit_content(self, page: Page, *, images: bool) -> tuple[str, dict[str, tuple[str, bytes]]]: ...


def canonical_url(url: str) -> str:
    parts = urlsplit(url)
    match = PAGE_PATTERN.fullmatch(parts.path)
    if parts.scheme != "https" or parts.netloc != HOST or not match:
        raise ImportError(f"Unsupported Microsoft Learn training URL: {url}")
    _, kind, _, unit = match.groups()
    if kind == "paths" and unit:
        raise ImportError(f"Expected a learning path URL: {url}")
    path = parts.path.rstrip("/") + ("" if unit else "/")
    return urlunsplit(("https", HOST, path, "", ""))


def slug(url: str) -> str:
    return urlsplit(url).path.rstrip("/").split("/")[-1]


class MicrosoftLearn:
    def __init__(self, session: requests.Session | None = None):
        self.session = session or requests.Session()
        self.session.headers.update({"User-Agent": "TechLingoMaterialsImporter/1.0"})
        retries = Retry(total=3, backoff_factor=0.5, status_forcelist=(429, 500, 502, 503, 504), allowed_methods={"GET"})
        self.session.mount("https://", HTTPAdapter(max_retries=retries))
        self.cache: dict[str, BeautifulSoup] = {}

    def _get(self, url: str, limit: int = 8_000_000) -> tuple[bytes, str]:
        if urlsplit(url).scheme != "https" or urlsplit(url).netloc != HOST:
            raise ImportError(f"Unsupported resource host: {url}")
        try:
            with self.session.get(url, timeout=(10, 45), stream=True, allow_redirects=False) as response:
                if response.is_redirect:
                    raise ImportError(f"Source redirects: {url}; use its canonical URL.")
                response.raise_for_status()
                result = bytearray()
                for chunk in response.iter_content(chunk_size=65536):
                    result.extend(chunk)
                    if len(result) > limit:
                        raise ImportError(f"Resource exceeds size limit: {url}")
                return bytes(result), response.headers.get("Content-Type", "").split(";")[0]
        except requests.RequestException as exc:
            raise ImportError(f"Could not fetch {url}: {exc}") from exc

    def _html(self, url: str) -> BeautifulSoup:
        if url not in self.cache:
            body, mime = self._get(url)
            if mime != "text/html":
                raise ImportError(f"Expected an HTML page: {url}")
            self.cache[url] = BeautifulSoup(body, "html.parser")
        return self.cache[url]

    def _title(self, url: str) -> Page:
        heading = self._html(url).select_one("main h1, #main h1")
        if not heading:
            raise ImportError(f"Missing page title: {url}")
        return Page(heading.get_text(" ", strip=True), url)

    def _links(self, url: str, selector: str, kind: str) -> list[Page]:
        pages: dict[str, Page] = {}
        for link in self._html(url).select(selector):
            title = link.get_text(" ", strip=True)
            if not title or not link.get("href"):
                continue
            target = canonical_url(urljoin(url, link["href"]))
            if kind == "module" and not target.endswith("/"):
                continue
            if kind == "unit" and (not target.startswith(url) or target == url):
                continue
            pages.setdefault(target, Page(title, target))
        if not pages:
            raise ImportError(f"No {kind}s discovered on {url}")
        return list(pages.values())

    def discover(self, urls: list[str]) -> list[LearningPath]:
        roots = list(dict.fromkeys(canonical_url(url) for url in urls))
        paths = [url for url in roots if "/training/paths/" in url]
        path_modules = {url: self._links(url, '[data-bi-name="module"] a[href]', "module") for url in paths}
        covered = {page.url for pages in path_modules.values() for page in pages}
        groups = []
        for url in roots:
            if not url.endswith("/"):
                raise ImportError(f"Use a module or learning-path URL: {url}")
            if url in paths:
                pages = path_modules[url]
            elif url in covered:
                continue
            else:
                pages = [self._title(url)]
            modules = tuple(Module(page, tuple(self._links(page.url, "#unit-list a.unit-title[href]", "unit"))) for page in pages)
            groups.append(LearningPath(self._title(url), modules))
        return groups

    def unit_content(self, page: Page, *, images: bool) -> tuple[str, dict[str, tuple[str, bytes]]]:
        content = self._html(page.url).select_one("#module-unit-content")
        if content is None:
            raise ImportError(f"Missing lesson content: {page.url}")
        content = BeautifulSoup(str(content), "html.parser")
        for element in content.select("script, style, iframe, form, button, video, audio, [hidden]"):
            element.decompose()
        assets = {}
        for link in content.select("a[href]"):
            href = urljoin(page.url, link["href"])
            if urlsplit(href).scheme in {"http", "https", "mailto"}:
                link["href"] = href
            else:
                link.unwrap()
        for img in content.select("img"):
            url = urljoin(page.url, img.get("src", ""))
            if not images or urlsplit(url).netloc != HOST or not img.get("src"):
                img.replace_with(img.get("alt", ""))
                continue
            data, mime = self._get(url, limit=50_000_000)
            if mime not in IMAGE_TYPES:
                img.replace_with(img.get("alt", ""))
                continue
            name = f"images/{hashlib.sha256(data).hexdigest()[:16]}{IMAGE_TYPES[mime]}"
            assets[name] = (url, data)
            img["src"] = name
        body = markdownify(str(content), heading_style="ATX").strip()
        return body or "Open the source link to complete this interactive unit.", assets


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def markdown(title: str, url: str, body: str = "") -> bytes:
    return f"# {title}\n\n[Source on Microsoft Learn]({url})\n\n{body.rstrip()}\n".encode("utf-8")


def export_group(group: LearningPath, provider: Provider, *, content: bool, images: bool) -> dict[str, bytes]:
    files = {}
    pages = {"README.md": group.page.url}
    asset_sources = {}
    modules = []
    for i, module in enumerate(group.modules, 1):
        directory = f"{i:02d}-{slug(module.page.url)}"
        index = f"{directory}/README.md"
        modules.append(f"{i}. [{module.page.title}]({index})")
        pages[index] = module.page.url
        units = []
        for j, unit in enumerate(module.units, 1):
            name = f"{j:02d}-{re.sub(r'^\d+-', '', slug(unit.url))}.md"
            path = f"{directory}/{name}"
            units.append(f"{j}. [{unit.title}]({name})")
            pages[path] = unit.url
            body, assets = provider.unit_content(unit, images=images) if content else ("Open the source link to study this unit.", {})
            files[path] = markdown(unit.title, unit.url, body)
            for name, (url, data) in assets.items():
                asset_path = f"{directory}/{name}"
                files[asset_path] = data
                asset_sources[asset_path] = url
        files[index] = markdown(module.page.title, module.page.url, "## Units\n\n" + "\n".join(units))
    files["README.md"] = markdown(group.page.title, group.page.url, "## Modules\n\n" + "\n".join(modules))
    manifest = {"provider": "microsoft-learn", "copyright": "© Microsoft and its content suppliers.", "terms": TERMS, "content": content, "images_enabled": images, "pages": pages, "images": asset_sources, "sha256": {name: digest(data) for name, data in sorted(files.items())}}
    files["sources.json"] = (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    return files


def write_group(root: Path, files: dict[str, bytes], *, refresh: bool) -> int:
    """Preserve user edits and unmanaged files; publish the manifest last."""
    manifest_path = root / "sources.json"
    previous = {}
    if manifest_path.exists():
        try:
            previous = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ImportError(f"Invalid source manifest: {manifest_path}") from exc
    hashes = previous.get("sha256", {})
    if not isinstance(hashes, dict):
        raise ImportError(f"Invalid file hashes in {manifest_path}")
    changes = []
    for name, data in files.items():
        path = root / name
        if not path.resolve().is_relative_to(root.resolve()):
            raise ImportError(f"Destination escapes export directory: {path}")
        if path.exists():
            old = path.read_bytes()
            if old == data:
                continue
            managed = (name == "sources.json" and bool(hashes)) or hashes.get(name) == digest(old)
            if not refresh or not managed:
                raise ImportError(f"Existing file differs: {path}. Use a clean destination or --refresh for unedited importer files.")
        changes.append((path, data))
    obsolete = []
    for name, old_hash in hashes.items():
        if name in files:
            continue
        path = root / name
        if not path.resolve().is_relative_to(root.resolve()):
            raise ImportError(f"Manifest contains an unsafe destination: {path}")
        if path.exists():
            if not refresh or digest(path.read_bytes()) != old_hash:
                raise ImportError(f"Obsolete file requires review: {path}")
            obsolete.append(path)
    # Retire old files before publishing the new manifest so a retry can
    # still identify them using the previous hashes if interrupted.
    for path in obsolete:
        path.unlink()
    for path, data in changes:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
            temp = Path(handle.name)
            handle.write(data)
        try:
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)
    return len(changes)


def run_import(output: Path, urls: list[str], *, dry_run: bool = False, refresh: bool = False, content: bool = False, images: bool = False, echo=print, provider: Provider | None = None) -> None:
    if not urls:
        raise ImportError("Provide at least one --url.")
    if images and not content:
        raise ImportError("--images requires --include-content.")
    provider = provider or MicrosoftLearn()
    groups = provider.discover(urls)
    destinations = [output / slug(group.page.url) for group in groups]
    if len(set(destinations)) != len(destinations):
        raise ImportError("Source URLs resolve to the same destination directory.")
    for group, root in zip(groups, destinations):
        count = sum(len(module.units) for module in group.modules)
        echo(f"{group.page.title}: {len(group.modules)} modules, {count} units → {root}")
        if dry_run:
            for module in group.modules:
                echo(f"  {module.page.title}: {len(module.units)} units")
            continue
        files = export_group(group, provider, content=content, images=images)
        echo(f"  {write_group(root, files, refresh=refresh)} files written")
