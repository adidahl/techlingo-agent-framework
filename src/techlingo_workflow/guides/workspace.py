from __future__ import annotations

import json
import os
import shutil
import uuid
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field

from ..materials.workspace import atomic_write
from ..workspace import Workspace, WorkspaceError
from .models import GUIDE_RUNTIME, GUIDE_THEME, GuidePlan


class GuideConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: str = "guides-config-v2"
    backend: str | None = None
    model_id: str | None = None
    use_agent_planner: bool = True
    minimum_module_coverage: int = Field(default=1, ge=0)
    force_include: list[str] = Field(default_factory=list)
    force_exclude: list[str] = Field(default_factory=list)
    max_generation_retries: int = Field(default=2, ge=0, le=6)
    minimum_judge_score: int = Field(default=78, ge=0, le=100)
    target_duration_min: int = Field(default=3, ge=2, le=8)
    target_duration_max: int = Field(default=6, ge=2, le=8)
    theme_version: str = GUIDE_THEME
    runtime_version: str = GUIDE_RUNTIME


def write_json(path: Path, value) -> None:
    atomic_write(path, (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


class GuideWorkspace:
    def __init__(self, course_root: str | Path):
        self.course = Workspace(course_root).require()
        self.root = self.course.root / "materials-v2"

    @property
    def config_path(self) -> Path:
        return self.root / "config.yaml"

    @property
    def plan_path(self) -> Path:
        return self.root / "guide-plan.json"

    @property
    def lessons_dir(self) -> Path:
        return self.root / "guides"

    @property
    def dist_dir(self) -> Path:
        return self.root / "dist"

    @property
    def failures_path(self) -> Path:
        return self.root / "build-failures.json"

    def lesson_dir(self, lesson_key: str) -> Path:
        return self.lessons_dir / lesson_key

    def initialize(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        self.lessons_dir.mkdir(exist_ok=True)
        self.dist_dir.mkdir(exist_ok=True)
        if not self.config_path.exists():
            meta = self.course.load_meta()
            config = GuideConfig(backend=meta.backend, model_id=meta.model_id)
            atomic_write(
                self.config_path,
                yaml.safe_dump(config.model_dump(mode="json"), sort_keys=False).encode("utf-8"),
            )

    def require(self) -> "GuideWorkspace":
        if not self.config_path.exists():
            raise WorkspaceError(
                f"{self.root} is not a guide workspace; run `course guides plan {self.course.root}` first"
            )
        return self

    def load_config(self) -> GuideConfig:
        return GuideConfig.model_validate(yaml.safe_load(self.config_path.read_text("utf-8")) or {})

    def load_plan(self) -> GuidePlan:
        if not self.plan_path.exists():
            raise WorkspaceError("materials-v2/guide-plan.json is missing; run `course guides plan` first")
        return GuidePlan.model_validate_json(self.plan_path.read_text("utf-8"))

    def load_failures(self) -> dict[str, str]:
        if not self.failures_path.exists():
            return {}
        return json.loads(self.failures_path.read_text("utf-8"))

    def save_failure(self, key: str, message: str | None) -> None:
        failures = self.load_failures()
        if message is None:
            failures.pop(key, None)
        else:
            failures[key] = message
        write_json(self.failures_path, failures)

    def publish_lesson(self, key: str, staged: Path) -> None:
        target = self.lesson_dir(key)
        backup = target.with_name(f".{key}.backup-{uuid.uuid4().hex}")
        try:
            if target.exists():
                os.replace(target, backup)
            os.replace(staged, target)
            shutil.rmtree(backup, ignore_errors=True)
        except Exception:
            if target.exists():
                shutil.rmtree(target, ignore_errors=True)
            if backup.exists():
                os.replace(backup, target)
            raise
