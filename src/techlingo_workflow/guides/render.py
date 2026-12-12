from __future__ import annotations

import html
import re
from typing import Iterable

from .models import LearningGuide, UmlDiagramBlock


THEME_CSS = """
:root{color-scheme:light dark;--guide-ink:var(--tl-color-text,#111318);--guide-muted:var(--tl-color-text-subtle,#5f646e);--guide-canvas:var(--tl-color-canvas,#eef0f3);--guide-surface:var(--tl-color-surface,#fff);--guide-soft:var(--tl-color-surface-subtle,#f4f5f7);--guide-accent:var(--tl-color-accent,#4f46e5);--guide-accent-ink:var(--tl-color-on-accent,#fff);--guide-line:var(--tl-color-border,#d9dce2);--guide-warn:var(--tl-color-warning,#a35400);--guide-font:var(--tl-font-body,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif)}
*{box-sizing:border-box}html,body{width:100%;height:100%;margin:0;overflow:hidden}html{scroll-behavior:smooth}body{background:var(--guide-canvas);color:var(--guide-ink);font:clamp(1rem,1.4vw,1.125rem)/1.62 var(--guide-font)}a{color:inherit}.guide-shell{height:100dvh;display:grid;grid-template-rows:auto auto minmax(0,1fr);background:var(--guide-surface)}.guide-nav{display:flex;align-items:center;justify-content:space-between;gap:1rem;min-height:3.75rem;padding:.6rem clamp(1rem,4vw,2.5rem);border-bottom:1px solid var(--guide-line);font-size:.88rem}.guide-brand{font-weight:760;letter-spacing:-.015em}.guide-nav__meta{color:var(--guide-muted)}.guide-skip{min-height:2.75rem;display:inline-flex;align-items:center;padding:.45rem .7rem;text-decoration:none}.guide-rail{display:flex;gap:.38rem;padding:.7rem clamp(1rem,4vw,2.5rem);overflow:auto;border-bottom:1px solid var(--guide-line);scrollbar-width:none}.guide-rail::-webkit-scrollbar,.guide-deck::-webkit-scrollbar{display:none}.guide-rail a{flex:1 0 1.5rem;height:.24rem;max-width:5rem;border-radius:999px;background:var(--guide-line);font-size:0}.guide-rail a:first-child{background:var(--guide-accent)}.guide-deck{display:flex;min-height:0;overflow-x:auto;overflow-y:hidden;scroll-snap-type:x mandatory;scrollbar-width:none;overscroll-behavior-x:contain}.guide-slide{position:relative;flex:0 0 100%;min-width:0;display:grid;grid-template-rows:minmax(0,1fr) auto;scroll-snap-align:start;scroll-snap-stop:always;background:var(--guide-surface)}.guide-slide__scroll{min-height:0;overflow-y:auto;padding:clamp(1.25rem,4vw,4rem)}.guide-slide__inner{width:min(78rem,100%);min-height:100%;margin:0 auto;display:grid;align-content:center;gap:clamp(1.5rem,4vw,3.5rem)}.guide-kicker{margin:0;color:var(--guide-muted);font-size:.78rem;font-weight:760;letter-spacing:.06em;text-transform:uppercase}.guide-display,.guide-slide h2{max-width:15ch;margin:.25rem 0 0;font-size:clamp(2.45rem,8vw,6rem);font-weight:780;line-height:.95;letter-spacing:-.035em;text-wrap:balance}.guide-objective,.guide-lede{max-width:62ch;margin:1.2rem 0 0;color:var(--guide-muted);font-size:clamp(1.05rem,2.2vw,1.45rem);line-height:1.5}.guide-cover{grid-template-columns:minmax(0,1.1fr) minmax(18rem,.9fr);align-items:center}.guide-cover__copy{align-self:center}.guide-meta{display:flex;flex-wrap:wrap;gap:.55rem;margin-bottom:1.2rem;color:var(--guide-muted);font-size:.86rem}.guide-meta span{padding:.38rem .62rem;border:1px solid var(--guide-line);border-radius:999px}.guide-cover-art{position:relative;min-height:clamp(18rem,54vh,36rem);display:grid;place-items:center;overflow:hidden;border-radius:16px;background:var(--guide-soft)}.guide-cover-art:before,.guide-cover-art:after{content:"";position:absolute;border:1px solid var(--guide-line);border-radius:50%}.guide-cover-art:before{width:70%;aspect-ratio:1}.guide-cover-art:after{width:42%;aspect-ratio:1;border-color:var(--guide-accent)}.guide-cover-art__core{position:relative;z-index:1;width:min(78%,27rem);display:grid;gap:.65rem}.guide-cover-art__core span{padding:.8rem 1rem;background:var(--guide-surface);font-weight:680;box-shadow:0 14px 32px rgba(15,18,28,.09)}.guide-cover-art__core span:nth-child(2){margin-left:12%}.guide-cover-art__core span:nth-child(3){margin-left:24%}.guide-chapter{grid-template-columns:minmax(0,.9fr) minmax(18rem,1.1fr);align-items:center}.guide-chapter__copy p{max-width:60ch;margin:1.3rem 0 0;font-size:clamp(1.05rem,1.7vw,1.32rem)}.guide-chapter__visual{min-height:clamp(17rem,50vh,34rem);display:grid;place-items:center;overflow:hidden;border-radius:16px;background:var(--guide-soft)}.guide-signal{position:relative;width:min(24rem,72%);aspect-ratio:1}.guide-signal span{position:absolute;inset:0;border:1px solid var(--guide-line);border-radius:50%}.guide-signal span:nth-child(2){inset:16%;border-color:var(--guide-accent)}.guide-signal span:nth-child(3){inset:34%;background:var(--guide-accent);border:0}.guide-steps{counter-reset:steps;display:grid;gap:1rem;margin:0;padding:0;list-style:none}.guide-steps li{display:grid;grid-template-columns:2.75rem minmax(0,1fr);gap:1rem;align-items:start;max-width:65ch;padding-bottom:1rem;border-bottom:1px solid var(--guide-line)}.guide-steps li:before{counter-increment:steps;content:counter(steps);display:grid;place-items:center;width:2.75rem;height:2.75rem;border:1px solid var(--guide-line);border-radius:50%;font-weight:760}.guide-table{overflow:auto;border:1px solid var(--guide-line);border-radius:16px}table{width:100%;border-collapse:collapse;min-width:36rem}caption{text-align:left;padding:1.2rem;font-size:1.15rem;font-weight:760}th,td{padding:1rem 1.2rem;text-align:left;vertical-align:top;border-top:1px solid var(--guide-line)}th{color:var(--guide-muted);font-size:.84rem}.guide-visual{display:grid;gap:1rem}.guide-visual figure{margin:0}.guide-diagram{display:block;width:100%;height:auto;max-height:56vh}.guide-diagram-mobile{display:none}.guide-visual figcaption,.guide-runtime-note{max-width:70ch;color:var(--guide-muted);font-size:.9rem}.guide-visual__stage{min-height:clamp(18rem,52vh,38rem);display:grid;place-items:center;overflow:hidden;border-radius:16px;background:var(--guide-soft)}.guide-visual__stage svg{width:100%;height:auto;max-height:56vh}.guide-reveal{display:grid;grid-template-columns:minmax(0,.8fr) minmax(18rem,1.2fr);gap:2rem;align-items:start}.guide-reveal details{padding:1rem 0;border-bottom:1px solid var(--guide-line)}.guide-reveal summary{cursor:pointer;font-weight:720}.guide-media__placeholder{min-height:clamp(18rem,52vh,38rem);display:grid;place-items:center;padding:2rem;border-radius:16px;background:var(--guide-soft);color:var(--guide-muted);text-align:center}.guide-media-image{display:block;width:100%;max-height:56vh;border-radius:16px;background:var(--guide-soft);object-fit:contain}.guide-transcript{max-width:70ch}.guide-summary ul{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0;margin:1rem 0 0;padding:0;list-style:none}.guide-summary li{padding:1.1rem 0;border-top:1px solid var(--guide-line);font-size:clamp(1rem,1.6vw,1.2rem)}.guide-summary li:nth-child(odd){padding-right:1.5rem}.guide-summary li:nth-child(even){padding-left:1.5rem;border-left:1px solid var(--guide-line)}.guide-page-controls{min-height:4.5rem;display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:1rem;padding:.65rem clamp(1rem,4vw,2.5rem);border-top:1px solid var(--guide-line);background:var(--guide-surface)}.guide-page-controls span{color:var(--guide-muted);font-size:.84rem}.guide-back,.guide-next,.guide-cta{min-height:2.9rem;display:inline-flex;align-items:center;justify-content:center;padding:.65rem 1rem;border-radius:10px;text-decoration:none;font-weight:730}.guide-back{justify-self:start}.guide-next,.guide-cta{justify-self:end;background:var(--guide-ink);color:var(--guide-surface)}.guide-cta{background:var(--guide-accent);color:var(--guide-accent-ink)}.guide-skip:focus-visible,.guide-back:focus-visible,.guide-next:focus-visible,.guide-cta:focus-visible,.guide-rail a:focus-visible,summary:focus-visible{outline:3px solid color-mix(in srgb,var(--guide-accent) 52%,transparent);outline-offset:3px}code{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:.92em}
@media(max-width:46rem){.guide-nav__meta{display:none}.guide-slide__scroll{padding:1.25rem 1rem}.guide-slide__inner{align-content:start;gap:1.25rem}.guide-cover,.guide-chapter,.guide-reveal{grid-template-columns:1fr}.guide-cover__copy{padding-top:.5rem}.guide-cover-art,.guide-chapter__visual,.guide-visual__stage,.guide-media__placeholder{min-height:18rem;max-height:none}.guide-display,.guide-slide h2{font-size:clamp(2.4rem,13vw,4.4rem)}.guide-objective,.guide-lede,.guide-chapter__copy p{font-size:1.05rem}.guide-chapter__visual{order:-1;min-height:15rem}.guide-diagram{display:none}.guide-diagram-mobile{display:grid;gap:0;margin:0;padding:0;list-style:none}.guide-diagram-mobile li{position:relative;padding:1rem;border-bottom:1px solid var(--guide-line);font-size:1.05rem;font-weight:720}.guide-diagram-mobile li:after{content:"↓";position:absolute;right:1rem;color:var(--guide-muted)}.guide-diagram-mobile li:last-child:after{display:none}.guide-summary ul{grid-template-columns:1fr}.guide-summary li:nth-child(odd),.guide-summary li:nth-child(even){padding:1rem 0;border-left:0}.guide-page-controls{grid-template-columns:1fr auto 1fr}.guide-page-controls span{font-size:.78rem}.guide-back,.guide-next,.guide-cta{min-width:5.2rem}.guide-cover-art__core{width:82%}}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}.guide-deck{scroll-behavior:auto}*{animation:none!important;transition:none!important}}
@media(prefers-color-scheme:dark){:root{--guide-ink:var(--tl-color-text,#f4f5f8);--guide-muted:var(--tl-color-text-subtle,#b5b9c3);--guide-canvas:var(--tl-color-canvas,#090a0d);--guide-surface:var(--tl-color-surface,#121318);--guide-soft:var(--tl-color-surface-subtle,#1b1d23);--guide-line:var(--tl-color-border,#2e3139);--guide-accent:var(--tl-color-accent,#a8b4ff);--guide-accent-ink:#101221}.guide-cover-art__core span{box-shadow:0 14px 32px rgba(0,0,0,.28)}}
.guide-token{width:min(31rem,88%);display:grid;gap:.7rem}.guide-token>p{margin:0 0 .5rem;font-size:clamp(1.3rem,3vw,2rem);font-weight:720}.guide-token>p strong{color:var(--guide-accent)}.guide-token>div{overflow:hidden;border:1px solid var(--guide-line);border-radius:12px;background:var(--guide-surface)}.guide-token>div span{min-width:7rem;min-height:3.5rem;display:flex;align-items:center;justify-content:space-between;gap:.7rem;padding:.75rem .9rem;background:color-mix(in srgb,var(--guide-accent) 16%,var(--guide-surface))}.guide-token>div:nth-of-type(1) span{width:82%}.guide-token>div:nth-of-type(2) span{width:34%}.guide-token>div:nth-of-type(3) span{width:8%}.guide-token small{color:var(--guide-muted);white-space:nowrap}
""".strip()


def inline_markup(value: str) -> str:
    """Escape first, then add a deliberately tiny, non-HTML text vocabulary."""
    escaped = html.escape(value)
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", escaped)
    escaped = re.sub(r"`([^`]+)`", r"<code>\1</code>", escaped)
    return escaped


def _text_lines(values: Iterable[str], *, tag: str = "li") -> str:
    return "".join(f"<{tag}>{inline_markup(value)}</{tag}>" for value in values)


def _uml_svg(block: UmlDiagramBlock) -> str:
    width = 900
    count = len(block.nodes)
    node_width, node_height = 220, 76
    if block.notation == "sequence":
        gap = max(24, (width - count * node_width) // max(1, count + 1))
        positions = {
            node.id: (gap + index * (node_width + gap), 45)
            for index, node in enumerate(block.nodes)
        }
        height = 300 + max(1, len(block.edges)) * 46
    else:
        columns = 2 if count > 3 else 1
        x_values = [110, 570] if columns == 2 else [width // 2 - node_width // 2]
        positions = {
            node.id: (x_values[index % columns], 45 + (index // columns) * 145)
            for index, node in enumerate(block.nodes)
        }
        height = 120 + ((count + columns - 1) // columns) * 145
    pieces = [
        f'<svg class="guide-diagram" viewBox="0 0 {width} {height}" role="img" aria-labelledby="{block.block_id}-title {block.block_id}-desc">',
        f'<title id="{block.block_id}-title">{html.escape(block.title)}</title>',
        f'<desc id="{block.block_id}-desc">{html.escape(block.alt)}</desc>',
        '<defs><marker id="guide-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="currentColor"/></marker></defs>',
    ]
    if block.notation == "sequence":
        for node in block.nodes:
            x, y = positions[node.id]
            pieces.append(f'<line x1="{x + node_width/2}" y1="{y + node_height}" x2="{x + node_width/2}" y2="{height - 40}" stroke="currentColor" opacity=".24" stroke-dasharray="7 7"/>')
    for edge_index, edge in enumerate(block.edges):
        sx, sy = positions[edge.source]
        tx, ty = positions[edge.target]
        if block.notation == "sequence":
            y = 160 + edge_index * 46
            x1, x2 = sx + node_width / 2, tx + node_width / 2
            pieces.append(f'<line x1="{x1}" y1="{y}" x2="{x2}" y2="{y}" stroke="currentColor" stroke-width="2" marker-end="url(#guide-arrow)"/>')
            lx, ly = (x1 + x2) / 2, y - 9
        else:
            x1, y1 = sx + node_width / 2, sy + node_height
            x2, y2 = tx + node_width / 2, ty
            dash = ' stroke-dasharray="7 6"' if edge.style == "dashed" else ""
            pieces.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="currentColor" stroke-width="2"{dash} marker-end="url(#guide-arrow)"/>')
            lx, ly = (x1 + x2) / 2 + 8, (y1 + y2) / 2
        if edge.label:
            pieces.append(f'<text x="{lx}" y="{ly}" text-anchor="middle" fill="currentColor" font-family="system-ui" font-size="14">{html.escape(edge.label)}</text>')
    for node in block.nodes:
        x, y = positions[node.id]
        pieces.append(f'<rect x="{x}" y="{y}" width="{node_width}" height="{node_height}" rx="12" fill="var(--guide-surface)" stroke="var(--guide-accent)" stroke-width="2"/>')
        pieces.append(f'<text x="{x + node_width/2}" y="{y + 34}" text-anchor="middle" fill="currentColor" font-family="system-ui" font-size="17" font-weight="700">{html.escape(node.label[:28])}</text>')
        if node.detail:
            pieces.append(f'<text x="{x + node_width/2}" y="{y + 56}" text-anchor="middle" fill="currentColor" opacity=".7" font-family="system-ui" font-size="13">{html.escape(node.detail[:34])}</text>')
    pieces.append("</svg>")
    return "".join(pieces)


def _scene_fallback(block) -> str:
    width, height = 900, 420
    points = []
    for index, item in enumerate(block.objects[:80]):
        x = 90 + ((item.position[0] + 5) / 10) * 720
        y = 60 + ((5 - item.position[1]) / 10) * 300
        x = max(40, min(width - 40, x))
        y = max(40, min(height - 40, y))
        radius = 12 if item.primitive in {"point", "sphere"} else 20
        points.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{radius}" fill="var(--guide-accent)" opacity=".78"><title>{html.escape(item.label)}</title></circle>')
    return (
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{html.escape(block.alt)}">'
        '<rect width="100%" height="100%" rx="16" fill="var(--guide-soft)"/>'
        + "".join(points)
        + f'<text x="450" y="390" text-anchor="middle" fill="currentColor" opacity=".7" font-family="system-ui" font-size="16">{html.escape(block.preset.replace("_", " ").title())} · interactive in Techlingo</text></svg>'
    )


def _chapter_for_block(block, guide: LearningGuide) -> tuple[str, str, str]:
    if block.type == "paragraph":
        return "The idea", f'<p class="guide-lede">{inline_markup(block.text)}</p>', "intro"
    if block.type == "definition":
        body = f'<div class="guide-chapter"><div class="guide-chapter__copy"><p class="guide-kicker">Core idea</p><h2>{inline_markup(block.term)}</h2><p>{inline_markup(block.definition)}</p></div><div class="guide-chapter__visual" aria-hidden="true"><div class="guide-signal"><span></span><span></span><span></span></div></div></div>'
        return block.term, body, "concept"
    if block.type == "example":
        if "token" in block.title.lower():
            visual = '<div class="guide-token" role="img" aria-label="The model predicts puppy as a more likely next token than cat or skateboard after the phrase When my dog was a"><p>When my dog was a <strong>…</strong></p><div><span><strong>puppy</strong><small>most likely</small></span></div><div><span><strong>cat</strong><small>possible</small></span></div><div><span><strong>skateboard</strong><small>unlikely</small></span></div></div>'
            visual_region = f'<div class="guide-chapter__visual">{visual}</div>'
        else:
            visual_region = '<div class="guide-chapter__visual" aria-hidden="true"><div class="guide-signal"><span></span><span></span><span></span></div></div>'
        return block.title, f'<div class="guide-chapter"><div class="guide-chapter__copy"><p class="guide-kicker">See it in practice</p><h2>{inline_markup(block.title)}</h2><p>{inline_markup(block.text)}</p></div>{visual_region}</div>', "example"
    if block.type == "callout":
        return block.title, f'<aside class="guide-chapter__copy" data-kind="{block.kind}"><p class="guide-kicker">Worth noticing</p><h2>{inline_markup(block.title)}</h2><p class="guide-lede">{inline_markup(block.text)}</p></aside>', "callout"
    if block.type == "steps":
        return block.title, f'<section><p class="guide-kicker">Step by step</p><h2>{inline_markup(block.title)}</h2><ol class="guide-steps">{_text_lines(block.items)}</ol></section>', "steps"
    if block.type == "comparison":
        heads = _text_lines(block.columns, tag="th")
        rows = "".join("<tr>" + _text_lines(row, tag="td") + "</tr>" for row in block.rows)
        return block.caption, f'<section><p class="guide-kicker">Compare</p><h2>{inline_markup(block.caption)}</h2><div class="guide-table"><table><thead><tr>{heads}</tr></thead><tbody>{rows}</tbody></table></div></section>', "comparison"
    if block.type == "summary":
        return block.title, f'<section class="guide-summary"><p class="guide-kicker">Before you try it</p><h2>{inline_markup(block.title)}</h2><ul>{_text_lines(block.points)}</ul></section>', "summary"
    if block.type == "uml":
        mobile = _text_lines([node.label for node in block.nodes])
        body = f'<section class="guide-visual" data-guide-block="uml"><p class="guide-kicker">The complete picture</p><h2>{inline_markup(block.title)}</h2><figure>{_uml_svg(block)}<ol class="guide-diagram-mobile">{mobile}</ol><figcaption>{inline_markup(block.alt)}</figcaption></figure></section>'
        return block.title, body, "visual"
    if block.type == "reveal":
        details = "".join(f'<details><summary>{inline_markup(step.label)}</summary><p>{inline_markup(step.text)}</p></details>' for step in block.steps)
        body = f'<section class="guide-reveal" data-guide-block="reveal"><div><p class="guide-kicker">Move through it</p><h2>{inline_markup(block.title)}</h2><p class="guide-lede">{inline_markup(block.intro)}</p></div><div>{details}<p class="guide-runtime-note">{inline_markup(block.fallback_summary)}</p></div></section>'
        return block.title, body, "reveal"
    if block.type == "interactive_3d":
        steps = _text_lines([f"{step.title}: {step.explanation}" for step in block.steps])
        poster = next((asset for asset in guide.assets if asset.asset_id == block.fallback_asset_id and asset.local_path), None)
        visual = f'<img class="guide-media-image" src="{html.escape(poster.local_path)}" alt="{html.escape(block.alt)}">' if poster else _scene_fallback(block)
        body = f'<section class="guide-visual" data-guide-block="interactive_3d" data-scene-id="{block.scene_id}"><p class="guide-kicker">Interactive model</p><h2>{inline_markup(block.title)}</h2><div class="guide-visual__stage">{visual}</div><p>{inline_markup(block.long_description)}</p><ol>{steps}</ol><p class="guide-runtime-note">The trusted Techlingo runtime adds drag, pinch, select, and reset controls. This complete poster remains available offline.</p></section>'
        return block.title, body, "visual"
    if block.type == "manim_clip":
        poster = next((asset for asset in guide.assets if asset.asset_id == block.poster_asset_id and asset.local_path), None)
        visual = f'<img class="guide-media-image" src="{html.escape(poster.local_path)}" alt="{html.escape(poster.alt)}">' if poster else f'<div class="guide-media__placeholder"><p>{inline_markup(block.fallback_text)}</p></div>'
        body = f'<section class="guide-visual" data-guide-block="manim_clip" data-asset-id="{block.asset_id}" data-poster-asset-id="{block.poster_asset_id}" data-captions-asset-id="{block.captions_asset_id}"><p class="guide-kicker">Animated explanation</p><h2>{inline_markup(block.title)}</h2>{visual}<details class="guide-transcript"><summary>Read the animation transcript</summary><p>{inline_markup(block.transcript)}</p></details><p class="guide-runtime-note">{block.duration_seconds} seconds · captions and a static explanation are always available.</p></section>'
        return block.title, body, "visual"
    if block.type == "media":
        caption = ": " + inline_markup(block.caption) if block.caption else ""
        asset = next((asset for asset in guide.assets if asset.asset_id == block.asset_id and asset.local_path), None)
        visual = f'<img class="guide-media-image" src="{html.escape(asset.local_path)}" alt="{html.escape(block.alt)}">' if asset else f'<div class="guide-media__placeholder"><p>{inline_markup(block.fallback_text)}</p></div>'
        body = f'<figure class="guide-visual" data-guide-block="media" data-asset-id="{block.asset_id}"><p class="guide-kicker">Visual example</p><h2>{inline_markup(block.title)}</h2>{visual}<figcaption><strong>{inline_markup(block.title)}</strong>{caption}</figcaption></figure>'
        return block.title, body, "visual"
    return "Continue", "", "default"


def _page_controls(index: int, total: int, *, final: bool = False) -> str:
    previous = f'<a class="guide-back" href="#page-{index}">Back</a>' if index > 0 else "<span></span>"
    if final:
        forward = '<a class="guide-cta" id="start-level-1" href="#" data-guide-action="complete">Start Level 1</a>'
    else:
        forward = f'<a class="guide-next" href="#page-{index + 2}">Next</a>'
    return f'<footer class="guide-page-controls">{previous}<span>{index + 1} of {total}</span>{forward}</footer>'


def render_html(guide: LearningGuide) -> str:
    chapters: list[tuple[str, str, str]] = []
    index = 0
    while index < len(guide.blocks):
        block = guide.blocks[index]
        if block.type == "heading":
            paragraph = guide.blocks[index + 1] if index + 1 < len(guide.blocks) and guide.blocks[index + 1].type == "paragraph" else None
            lede = f'<p class="guide-lede">{inline_markup(paragraph.text)}</p>' if paragraph else ""
            chapters.append((block.text, f'<section><p class="guide-kicker">Start here</p><h2>{inline_markup(block.text)}</h2>{lede}</section>', "intro"))
            index += 2 if paragraph else 1
            continue
        chapters.append(_chapter_for_block(block, guide))
        index += 1
    total = len(chapters) + 1
    labels = [concept.replace("-", " ").title() for concept in guide.concept_ids[:3]] or [guide.title]
    cover_art = "".join(f"<span>{html.escape(label)}</span>" for label in labels)
    slides = [
        f'<section class="guide-slide" id="page-1" aria-label="Introduction"><div class="guide-slide__scroll"><div class="guide-slide__inner guide-cover"><div class="guide-cover__copy"><div class="guide-meta"><span>{guide.estimated_duration_minutes} min</span><span>{total} chapters</span></div><h1 class="guide-display">{inline_markup(guide.title)}</h1><p class="guide-objective">{inline_markup(guide.objective)}</p></div><div class="guide-cover-art" aria-hidden="true"><div class="guide-cover-art__core">{cover_art}</div></div></div></div>{_page_controls(0, total)}</section>'
    ]
    for chapter_index, (_, content, kind) in enumerate(chapters, start=1):
        slides.append(f'<section class="guide-slide" id="page-{chapter_index + 1}" data-chapter-kind="{kind}"><div class="guide-slide__scroll"><div class="guide-slide__inner">{content}</div></div>{_page_controls(chapter_index, total, final=chapter_index == total - 1)}</section>')
    rail = "".join(f'<a href="#page-{page}" aria-label="Go to chapter {page}">{page}</a>' for page in range(1, total + 1))
    return "".join([
        "<!doctype html><html lang=\"", html.escape(guide.locale), "\"><head><meta charset=\"utf-8\">",
        '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">',
        '<meta name="color-scheme" content="light dark">',
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; img-src \'self\' data:; media-src \'self\'; font-src \'self\'; base-uri \'none\'; form-action \'none\'">',
        f"<title>{html.escape(guide.title)} · Techlingo Guide</title><style>{THEME_CSS}</style></head>",
        f'<body class="techlingo-guide-v1 techlingo-guide-deck-v2" data-guide-key="{html.escape(guide.guide_key)}" data-guide-state="not_seen">',
        '<main class="guide-shell">',
        f'<nav class="guide-nav" aria-label="Guide controls"><span class="guide-brand">Techlingo · {inline_markup(guide.title)}</span><span class="guide-nav__meta">{guide.estimated_duration_minutes} min · swipe or use Next</span><a class="guide-skip" href="#start-level-1" data-guide-action="skip">Skip for now</a></nav>',
        f'<nav class="guide-rail" aria-label="Guide chapters">{rail}</nav>',
        '<article class="guide-deck">', "".join(slides), "</article>",
        "</main></body></html>\n",
    ])
