from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import Field

from .models import StrictModel


GuideStatus = Literal["not_seen", "started", "completed", "skipped"]
GuideAction = Literal["open", "skip", "complete", "interact", "quiz_start"]


class GuideProgress(StrictModel):
    guide_key: str
    status: GuideStatus = "not_seen"
    last_block_id: str | None = None
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class GuideTelemetryEvent(StrictModel):
    event: Literal[
        "guide_opened", "guide_skipped", "guide_completed",
        "guide_block_interacted", "guide_quiz_started",
    ]
    guide_key: str
    base_lesson_import_key: str
    unit_import_key: str
    block_id: str | None = None
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


def should_auto_open(
    status: GuideStatus,
    unit_import_key: str,
    base_lesson_import_key: str,
    *,
    feature_enabled: bool = True,
) -> bool:
    """Guides interrupt only the first entry into their lesson's Level 1."""
    return feature_enabled and status == "not_seen" and unit_import_key == f"{base_lesson_import_key}-l1"


def guide_entry_visible(
    unit_import_key: str,
    covered_unit_import_keys: list[str],
    *,
    feature_enabled: bool = True,
) -> bool:
    """Keep the Guide entry point on every mapped level when the course flag is on."""
    return feature_enabled and unit_import_key in covered_unit_import_keys


def transition(progress: GuideProgress, action: GuideAction, *, block_id: str | None = None) -> GuideProgress:
    status = progress.status
    if action == "open" and status == "not_seen":
        status = "started"
    elif action == "skip" and status not in {"completed", "skipped"}:
        status = "skipped"
    elif action == "complete":
        status = "completed"
    return progress.model_copy(update={
        "status": status,
        "last_block_id": block_id or progress.last_block_id,
        "updated_at": datetime.now(timezone.utc),
    })


def telemetry_event(
    progress: GuideProgress,
    action: GuideAction,
    *,
    base_lesson_import_key: str,
    unit_import_key: str,
    block_id: str | None = None,
) -> GuideTelemetryEvent:
    names = {
        "open": "guide_opened",
        "skip": "guide_skipped",
        "complete": "guide_completed",
        "interact": "guide_block_interacted",
        "quiz_start": "guide_quiz_started",
    }
    return GuideTelemetryEvent(
        event=names[action],
        guide_key=progress.guide_key,
        base_lesson_import_key=base_lesson_import_key,
        unit_import_key=unit_import_key,
        block_id=block_id,
    )
