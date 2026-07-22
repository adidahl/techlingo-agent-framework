from __future__ import annotations

import html
import re
from pathlib import Path
from typing import Any

from .models import DiagramBlock, MaterialAsset, MaterialVariant
from .workspace import atomic_write, sha256_bytes


THEME_NAME = "material-theme-v1"
THEME_CSS = """
:root{color-scheme:light;--ink:#172033;--muted:#46546a;--paper:#fff;--panel:#f1f5f9;--accent:#075985;--line:#94a3b8}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:17px/1.62 system-ui,-apple-system,sans-serif}
main{width:min(760px,calc(100% - 32px));margin:0 auto;padding:40px 0 64px}h1{font-size:2rem;line-height:1.15}h2,h3,h4{line-height:1.25;margin-top:1.6em}p{max-width:70ch}
.definition,.example,.callout,.summary{border-left:5px solid var(--accent);background:var(--panel);padding:14px 18px;margin:20px 0}.label{font-weight:700;color:var(--accent)}
table{width:100%;border-collapse:collapse;margin:20px 0}caption{text-align:left;font-weight:700;margin-bottom:8px}th,td{border:1px solid var(--line);padding:10px;text-align:left;vertical-align:top}th{background:#e2e8f0}
figure{margin:24px 0}img{display:block;max-width:100%;height:auto;margin:auto}figcaption{color:var(--muted);font-size:.94rem;margin-top:8px}li+li{margin-top:8px}
@media(max-width:560px){body{font-size:16px}main{width:min(100% - 24px,760px);padding-top:24px}.table-wrap{overflow-x:auto}}
""".strip()


def _p(provenance) -> str:
    # Provenance is intentionally internal-only and never emitted into learner HTML.
    return ""


def render_html(variant: MaterialVariant) -> str:
    assets = {asset.asset_id: asset for asset in variant.assets}
    parts = [
        "<!doctype html>", '<html lang="en"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width,initial-scale=1">',
        f"<title>{html.escape(variant.title)}</title><style>{THEME_CSS}</style></head>",
        f'<body class="{THEME_NAME}"><main><h1>{html.escape(variant.title)}</h1>',
    ]
    for block in variant.blocks:
        if block.type == "heading":
            parts.append(f"<h{block.level}>{html.escape(block.text)}</h{block.level}>")
        elif block.type == "paragraph":
            parts.append(f"<p>{html.escape(block.text)}</p>")
        elif block.type == "definition":
            parts.append(
                f'<section class="definition"><div class="label">{html.escape(block.term)}</div>'
                f"<p>{html.escape(block.definition)}</p></section>"
            )
        elif block.type == "example":
            parts.append(
                f'<section class="example"><div class="label">{html.escape(block.title)}</div>'
                f"<p>{html.escape(block.text)}</p></section>"
            )
        elif block.type == "callout":
            parts.append(
                f'<aside class="callout {block.kind}"><div class="label">{html.escape(block.title)}</div>'
                f"<p>{html.escape(block.text)}</p></aside>"
            )
        elif block.type == "steps":
            items = "".join(f"<li>{html.escape(item)}</li>" for item in block.items)
            parts.append(f"<section><h3>{html.escape(block.title)}</h3><ol>{items}</ol></section>")
        elif block.type == "comparison_table":
            heads = "".join(f"<th scope=\"col\">{html.escape(value)}</th>" for value in block.columns)
            rows = "".join(
                "<tr>" + "".join(f"<td>{html.escape(value)}</td>" for value in row) + "</tr>"
                for row in block.rows
            )
            parts.append(
                f'<div class="table-wrap"><table><caption>{html.escape(block.caption)}</caption>'
                f"<thead><tr>{heads}</tr></thead><tbody>{rows}</tbody></table></div>"
            )
        elif block.type in {"diagram", "image"}:
            asset = assets.get(block.asset_id)
            if asset:
                caption = getattr(block, "caption", None) or getattr(block, "title", None)
                cap = f"<figcaption>{html.escape(caption)}</figcaption>" if caption else ""
                parts.append(
                    f'<figure><img src="../{html.escape(asset.path)}" width="{asset.width}" '
                    f'height="{asset.height}" alt="{html.escape(block.alt)}">{cap}</figure>'
                )
        elif block.type == "summary":
            points = "".join(f"<li>{html.escape(point)}</li>" for point in block.points)
            parts.append(f'<section class="summary"><h2>{html.escape(block.title)}</h2><ul>{points}</ul></section>')
    parts.append("</main></body></html>\n")
    return "".join(parts)


def _diagram_svg(block: DiagramBlock) -> tuple[bytes, int, int]:
    width = 960
    node_width, node_height, gap = 230, 78, 54
    height = 80 + len(block.nodes) * (node_height + gap)
    positions = {node.id: (width // 2 - node_width // 2, 40 + i * (node_height + gap)) for i, node in enumerate(block.nodes)}
    elements = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f"<title id=\"title\">{html.escape(block.title)}</title><desc id=\"desc\">{html.escape(block.alt)}</desc>",
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#075985"/></marker></defs>',
    ]
    for edge in block.edges:
        if edge.source not in positions or edge.target not in positions: continue
        sx, sy = positions[edge.source]; tx, ty = positions[edge.target]
        x1, y1 = sx + node_width // 2, sy + node_height
        x2, y2 = tx + node_width // 2, ty
        elements.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#075985" stroke-width="4" marker-end="url(#arrow)"/>')
        if edge.label:
            elements.append(f'<text x="{(x1+x2)//2+12}" y="{(y1+y2)//2}" font-family="system-ui" font-size="16" fill="#172033">{html.escape(edge.label)}</text>')
    for node in block.nodes:
        x, y = positions[node.id]
        elements.append(f'<rect x="{x}" y="{y}" width="{node_width}" height="{node_height}" rx="14" fill="#e0f2fe" stroke="#075985" stroke-width="3"/>')
        label = html.escape(node.label)
        elements.append(f'<text x="{x+node_width//2}" y="{y+node_height//2+6}" text-anchor="middle" font-family="system-ui" font-size="19" font-weight="600" fill="#172033">{label}</text>')
    elements.append("</svg>")
    return "".join(elements).encode("utf-8"), width, height


def materialize_assets(variant: MaterialVariant, brief: dict[str, Any], assets_dir: Path) -> MaterialVariant:
    assets_dir.mkdir(parents=True, exist_ok=True)
    assets: list[MaterialAsset] = []
    source_images = {item["asset_id"]: item for item in brief.get("source_images", [])}
    seen: set[str] = set()
    for block in variant.blocks:
        if block.type not in {"diagram", "image"} or block.asset_id in seen: continue
        seen.add(block.asset_id)
        if block.type == "diagram":
            data, width, height = _diagram_svg(block)
            filename = f"{variant.variant}-{block.asset_id}.svg"
            atomic_write(assets_dir / filename, data)
            assets.append(MaterialAsset(
                asset_id=block.asset_id, path=f"assets/{filename}", media_type="image/svg+xml",
                sha256=sha256_bytes(data), width=width, height=height, alt=block.alt,
                provenance=block.provenance,
            ))
        else:
            source = source_images.get(block.asset_id)
            if source is None: continue
            from PIL import Image
            filename = f"{variant.variant}-{block.asset_id}.webp"
            destination = assets_dir / filename
            with Image.open(source["source_path"]) as image:
                image.convert("RGB").save(destination, "WEBP", quality=88, method=6)
                width, height = image.size
            data = destination.read_bytes()
            assets.append(MaterialAsset(
                asset_id=block.asset_id, path=f"assets/{filename}", media_type="image/webp",
                sha256=sha256_bytes(data), width=width, height=height, alt=block.alt,
                provenance=block.provenance, source_page=source.get("source_page"),
            ))
    return variant.model_copy(update={"assets": assets})
