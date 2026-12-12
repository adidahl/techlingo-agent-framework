from __future__ import annotations

import html
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from ..materials.workspace import sha256_bytes, sha256_json
from .models import GuideAsset, LearningGuide
from .render import render_html
from .validate import asset_manifest_core, guide_content_core
from .workspace import GuideWorkspace, write_json


def _poster_svg(title: str, subtitle: str, labels: list[str]) -> bytes:
    width, height = 1280, 720
    visible_labels = labels[:4]
    colors = ["#a8b4ff", "#74d3ee", "#f6b26b", "#c7a7ff"]
    journey: list[str] = []
    if len(visible_labels) > 1:
        journey.append('<path d="M170 420 C340 300 470 520 640 400 S940 300 1110 410" fill="none" stroke="#454a58" stroke-width="5"/>')
    for index, label in enumerate(visible_labels):
        x = 170 + index * (940 / max(1, len(visible_labels) - 1))
        y = 420 if index % 2 == 0 else 350
        words = label.split()
        midpoint = max(1, len(words) // 2)
        lines = [label] if len(label) <= 22 else [" ".join(words[:midpoint]), " ".join(words[midpoint:])]
        box_y = y + 70 if index % 2 == 0 else y - 150
        journey.extend([
            f'<circle cx="{x:.1f}" cy="{y}" r="43" fill="{colors[index]}"/>',
            f'<text x="{x:.1f}" y="{y + 10}" text-anchor="middle" font-family="system-ui" font-size="30" font-weight="800" fill="#111318">{index + 1}</text>',
            f'<rect x="{x - 130:.1f}" y="{box_y}" width="260" height="92" rx="16" fill="#1b1d23" stroke="#3a3e49"/>',
        ])
        for line_index, line in enumerate(lines[:2]):
            text_y = box_y + (55 if len(lines) == 1 else 40 + line_index * 30)
            journey.append(f'<text x="{x:.1f}" y="{text_y}" text-anchor="middle" font-family="system-ui" font-size="23" font-weight="700" fill="#f4f5f8">{html.escape(line[:26])}</text>')
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img">'
        '<rect width="100%" height="100%" fill="#111318"/>'
        '<text x="88" y="72" font-family="system-ui" font-size="20" font-weight="750" letter-spacing="2" fill="#a8b4ff">TECHLINGO VISUAL EXPLAINER</text>'
        f'<text x="88" y="152" font-family="system-ui" font-size="62" font-weight="780" fill="#f4f5f8">{html.escape(title[:42])}</text>'
        f'<text x="90" y="205" font-family="system-ui" font-size="25" fill="#b5b9c3">{html.escape(subtitle[:82])}</text>'
        + "".join(journey)
        + '<text x="90" y="662" font-family="system-ui" font-size="22" fill="#8f94a3">Move through the sequence one idea at a time.</text>'
        + '</svg>'
    ).encode("utf-8")


def _vtt(block) -> bytes:
    lines = ["WEBVTT", ""]
    for index, beat in enumerate(block.storyboard, start=1):
        start = beat.start_seconds
        end = start + beat.duration_seconds
        stamp = lambda value: f"00:{int(value // 60):02}:{value % 60:06.3f}"
        lines.extend([str(index), f"{stamp(start)} --> {stamp(end)}", beat.caption, ""])
    return "\n".join(lines).encode("utf-8")


def _render_manim(block, destination: Path) -> None:
    binary = shutil.which("manim")
    if not binary:
        raise RuntimeError("Manim Community CLI is not installed; rerun without --manim or install manim")
    template = Path(__file__).with_name("manim_templates.py")
    with tempfile.TemporaryDirectory() as temporary:
        temporary_path = Path(temporary)
        storyboard = temporary_path / "storyboard.json"
        storyboard.write_text(json.dumps(block.model_dump(mode="json")), encoding="utf-8")
        environment = os.environ.copy()
        environment["TECHLINGO_MANIM_STORYBOARD"] = str(storyboard)
        result = subprocess.run(
            [
                binary, str(template), "GuideStoryboardScene", "-ql",
                "--media_dir", str(temporary_path / "media"),
                "--output_file", destination.name,
            ],
            check=False,
            capture_output=True,
            text=True,
            env=environment,
        )
        if result.returncode:
            raise RuntimeError(f"Manim render failed: {result.stderr.strip() or result.stdout.strip()}")
        rendered = next((temporary_path / "media").rglob(destination.name), None)
        if rendered is None:
            raise RuntimeError("Manim completed without producing the expected MP4")
        shutil.copy2(rendered, destination)


def _materialized(asset: GuideAsset, root: Path, relative: str, media_type: str, data: bytes) -> GuideAsset:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return asset.model_copy(update={
        "status": "rendered",
        "media_type": media_type,
        "local_path": relative,
        "sha256": sha256_bytes(data),
        "bytes": len(data),
        "width": 1280 if media_type == "image/svg+xml" else asset.width,
        "height": 720 if media_type == "image/svg+xml" else asset.height,
    })


def render_media(
    workspace: GuideWorkspace,
    lesson_key: str | None = None,
    *,
    module_key: str | None = None,
    render_manim: bool = False,
) -> list[Path]:
    workspace.require()
    plan = workspace.load_plan()
    keys = [
        item.base_lesson_import_key for item in plan.decisions
        if item.decision == "guide" and (module_key is None or item.module_import_key == module_key)
    ]
    if lesson_key:
        keys = [lesson_key]
    outputs: list[Path] = []
    for key in keys:
        root = workspace.lesson_dir(key)
        guide_path = root / "guide.json"
        if not guide_path.is_file():
            raise FileNotFoundError(f"guide has not been built: {key}")
        guide = LearningGuide.model_validate_json(guide_path.read_text("utf-8"))
        assets = {asset.asset_id: asset for asset in guide.assets}
        for block in guide.blocks:
            if block.type == "interactive_3d" and block.fallback_asset_id:
                asset = assets[block.fallback_asset_id]
                data = _poster_svg(block.title, block.long_description, [item.label for item in block.objects])
                assets[asset.asset_id] = _materialized(asset, root, f"assets/{asset.asset_id}.svg", "image/svg+xml", data)
            elif block.type == "manim_clip":
                poster = assets[block.poster_asset_id]
                poster_data = _poster_svg(block.title, "A guided Techlingo animation", [item for beat in block.storyboard for item in beat.object_labels])
                assets[poster.asset_id] = _materialized(poster, root, f"assets/{poster.asset_id}.svg", "image/svg+xml", poster_data)
                captions = assets[block.captions_asset_id]
                assets[captions.asset_id] = _materialized(captions, root, f"assets/{captions.asset_id}.vtt", "text/vtt", _vtt(block))
                if render_manim:
                    video = assets[block.asset_id]
                    relative = f"assets/{video.asset_id}.mp4"
                    destination = root / relative
                    _render_manim(block, destination)
                    data = destination.read_bytes()
                    assets[video.asset_id] = video.model_copy(update={
                        "status": "rendered", "media_type": "video/mp4", "local_path": relative,
                        "sha256": sha256_bytes(data), "bytes": len(data),
                    })
        guide = guide.model_copy(update={"assets": [assets[item.asset_id] for item in guide.assets]})
        guide = guide.model_copy(update={
            "content_hash": sha256_json(guide_content_core(guide)),
            "asset_manifest_hash": sha256_json(asset_manifest_core(guide)),
        })
        write_json(guide_path, guide.model_dump(mode="json"))
        write_json(root / "assets.json", asset_manifest_core(guide))
        (root / "guide.html").write_text(render_html(guide), encoding="utf-8")
        outputs.append(root)
    return outputs
