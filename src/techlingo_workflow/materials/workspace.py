from __future__ import annotations

import hashlib
import json
import os
import shutil
import uuid
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field

from ..workspace import Workspace, WorkspaceError


def canonical_json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_json(data: Any) -> str:
    return sha256_bytes(canonical_json(data).encode("utf-8"))


def atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.tmp-{uuid.uuid4().hex}")
    try:
        with temp.open("wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def write_json(path: Path, data: Any) -> None:
    atomic_write(path, (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


class MaterialsConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: str = "materials-config-v1"
    threshold: int = Field(default=60, ge=0, le=100)
    minimum_coverage: float = Field(default=0.30, ge=0, le=1)
    minimum_module_coverage: int = Field(default=1, ge=0)
    force_include: list[str] = Field(default_factory=list)
    force_exclude: list[str] = Field(default_factory=list)
    backend: str | None = None
    model_id: str | None = None
    max_variant_retries: int = Field(default=3, ge=0, le=10)
    theme_version: str = Field(
        default="material-theme-v1",
        pattern=r"^[a-z0-9][a-z0-9-]*-v[0-9]+$",
    )


class MaterialsWorkspace:
    def __init__(self, course_root: str | Path):
        self.course = Workspace(course_root).require()
        self.root = self.course.root / "materials"

    @property
    def config_path(self) -> Path: return self.root / "config.yaml"
    @property
    def selection_path(self) -> Path: return self.root / "selection.json"
    @property
    def lessons_dir(self) -> Path: return self.root / "lessons"
    @property
    def dist_dir(self) -> Path: return self.root / "dist"
    @property
    def failures_path(self) -> Path: return self.root / "build_failures.json"

    def lesson_dir(self, key: str) -> Path: return self.lessons_dir / key

    def require(self) -> "MaterialsWorkspace":
        if not self.config_path.exists():
            raise WorkspaceError(
                f"{self.root} is not a materials workspace; run `course materials plan {self.course.root}` first"
            )
        return self

    def initialize(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        self.lessons_dir.mkdir(exist_ok=True)
        self.dist_dir.mkdir(exist_ok=True)
        if not self.config_path.exists():
            meta = self.course.load_meta()
            cfg = MaterialsConfig(backend=meta.backend, model_id=meta.model_id)
            atomic_write(
                self.config_path,
                yaml.safe_dump(cfg.model_dump(mode="json"), sort_keys=False).encode("utf-8"),
            )

    def load_config(self) -> MaterialsConfig:
        return MaterialsConfig.model_validate(yaml.safe_load(self.config_path.read_text("utf-8")) or {})

    def load_selection(self) -> dict[str, Any]:
        if not self.selection_path.exists():
            raise WorkspaceError("materials/selection.json is missing; run `course materials plan` first")
        return json.loads(self.selection_path.read_text("utf-8"))

    def load_failures(self) -> dict[str, str]:
        if not self.failures_path.exists(): return {}
        return json.loads(self.failures_path.read_text("utf-8"))

    def save_failure(self, key: str, message: str | None) -> None:
        failures = self.load_failures()
        if message is None: failures.pop(key, None)
        else: failures[key] = message
        write_json(self.failures_path, failures)

    def publish_lesson(self, key: str, staged: Path) -> None:
        target = self.lesson_dir(key)
        backup = target.with_name(f".{key}.backup-{uuid.uuid4().hex}")
        try:
            if target.exists(): os.replace(target, backup)
            os.replace(staged, target)
            shutil.rmtree(backup, ignore_errors=True)
        except Exception:
            if target.exists(): shutil.rmtree(target, ignore_errors=True)
            if backup.exists(): os.replace(backup, target)
            raise
