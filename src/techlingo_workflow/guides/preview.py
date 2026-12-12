from __future__ import annotations

import html
from pathlib import Path

from .models import LearningGuide
from .workspace import GuideWorkspace


def write_preview_index(workspace: GuideWorkspace) -> Path:
    workspace.require()
    plan = workspace.load_plan()
    sections = []
    for decision in plan.decisions:
        key = decision.base_lesson_import_key
        root = workspace.lesson_dir(key)
        guide_path = root / "guide.json"
        state = "skipped"
        detail = "No guide planned for this lesson."
        preview = ""
        if decision.decision == "guide":
            state = "pending"
            detail = "Selected; build is pending."
            if guide_path.is_file():
                guide = LearningGuide.model_validate_json(guide_path.read_text("utf-8"))
                published = sum(asset.status == "published" for asset in guide.assets)
                state = "ready"
                detail = (
                    f"{guide.estimated_duration_minutes} min · {len(guide.blocks)} blocks · "
                    f"{published}/{len(guide.assets)} assets published"
                )
                relative = (root / "guide.html").relative_to(workspace.root).as_posix()
                preview = (
                    f'<details><summary>Open responsive preview</summary>'
                    f'<iframe title="Preview: {html.escape(guide.title)}" src="{html.escape(relative)}"></iframe></details>'
                )
        reasons = "".join(f"<li>{html.escape(reason)}</li>" for reason in decision.reasons)
        sections.append(
            f'<article data-state="{state}"><header><div><h2>{html.escape(key)}</h2><p>{html.escape(detail)}</p></div>'
            f'<span class="status">{state}</span></header><ul>{reasons}</ul>{preview}</article>'
        )
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Techlingo Guide Studio</title><style>
:root{{color-scheme:light dark;--ink:#17231f;--muted:#52625b;--paper:#f7faf7;--panel:#fff;--line:#bdc9c2;--accent:#176b54}}*{{box-sizing:border-box}}body{{margin:0;background:var(--paper);color:var(--ink);font:16px/1.55 system-ui,sans-serif}}main{{width:min(72rem,calc(100% - 2rem));margin:0 auto;padding:3rem 0 6rem}}.hero{{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:2rem;align-items:end;padding-bottom:2rem;border-bottom:1px solid var(--line)}}h1{{max-width:14ch;margin:0;font-size:clamp(2.6rem,7vw,5.8rem);line-height:.94;letter-spacing:-.04em}}.summary{{color:var(--muted);max-width:34rem}}.list{{display:grid;gap:1rem;margin-top:2rem}}article{{padding:1.25rem;border:1px solid var(--line);border-radius:14px;background:var(--panel)}}article header{{display:flex;justify-content:space-between;gap:1rem}}h2{{margin:0;font-size:1.1rem}}p{{margin:.35rem 0;color:var(--muted)}}ul{{margin:.8rem 0 0;padding-left:1.2rem}}.status{{align-self:start;padding:.3rem .65rem;border-radius:999px;background:#e7f4ed;color:#0e573f;font-size:.8rem;font-weight:750}}article[data-state="pending"] .status{{background:#fff2d9;color:#7c4900}}article[data-state="skipped"]{{opacity:.7}}details{{margin-top:1rem;border-top:1px solid var(--line);padding-top:1rem}}summary{{cursor:pointer;font-weight:700}}iframe{{width:100%;height:48rem;margin-top:1rem;border:1px solid var(--line);border-radius:14px;background:#fff}}@media(prefers-color-scheme:dark){{:root{{--ink:#edf5f0;--muted:#b6c4bc;--paper:#101713;--panel:#19231e;--line:#425349;--accent:#6ed3ad}}.status{{background:#163d30;color:#9de9cb}}}}@media(max-width:40rem){{.hero{{grid-template-columns:1fr}}iframe{{height:42rem}}}}
</style></head><body><main><section class="hero"><h1>Guide Studio</h1><div class="summary"><p>Inspect planner decisions, judge-ready builds, responsive learner previews, and MinIO publication state.</p><p><strong>{sum(item.decision == 'guide' for item in plan.decisions)}</strong> of {len(plan.decisions)} lessons selected</p></div></section><section class="list">{''.join(sections)}</section></main></body></html>"""
    destination = workspace.root / "preview.html"
    destination.write_text(page, encoding="utf-8")
    return destination
