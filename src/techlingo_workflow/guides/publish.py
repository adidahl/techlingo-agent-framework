from __future__ import annotations

import os
from pathlib import Path
from typing import Protocol

from ..materials.workspace import sha256_json
from .models import LearningGuide
from .render import render_html
from .validate import asset_manifest_core, guide_content_core
from .workspace import GuideWorkspace, write_json


class S3Client(Protocol):
    def head_object(self, *, Bucket: str, Key: str): ...
    def upload_file(self, Filename: str, Bucket: str, Key: str, ExtraArgs: dict): ...


class MinioPublisher:
    def __init__(self, client: S3Client, bucket: str):
        self.client = client
        self.bucket = bucket

    @classmethod
    def from_env(cls) -> "MinioPublisher":
        try:
            import boto3
            from botocore.config import Config
        except ImportError as exc:
            raise RuntimeError("MinIO publishing requires boto3; install the project requirements") from exc
        endpoint = os.getenv("TECHLINGO_MINIO_ENDPOINT")
        bucket = os.getenv("TECHLINGO_MINIO_BUCKET")
        access = os.getenv("TECHLINGO_MINIO_ACCESS_KEY")
        secret = os.getenv("TECHLINGO_MINIO_SECRET_KEY")
        missing = [
            name for name, value in {
                "TECHLINGO_MINIO_ENDPOINT": endpoint,
                "TECHLINGO_MINIO_BUCKET": bucket,
                "TECHLINGO_MINIO_ACCESS_KEY": access,
                "TECHLINGO_MINIO_SECRET_KEY": secret,
            }.items() if not value
        ]
        if missing:
            raise RuntimeError("missing MinIO configuration: " + ", ".join(missing))
        addressing_style = os.getenv("TECHLINGO_MINIO_ADDRESSING_STYLE", "path").strip().lower()
        if addressing_style not in {"path", "virtual", "auto"}:
            raise RuntimeError("TECHLINGO_MINIO_ADDRESSING_STYLE must be path, virtual, or auto")
        verify_value = os.getenv("TECHLINGO_MINIO_VERIFY_TLS", "true").strip()
        if verify_value.lower() in {"true", "1", "yes"}:
            verify: bool | str = True
        elif verify_value.lower() in {"false", "0", "no"}:
            verify = False
        else:
            verify = verify_value
        client = boto3.client(
            "s3",
            endpoint_url=endpoint,
            aws_access_key_id=access,
            aws_secret_access_key=secret,
            region_name=os.getenv("TECHLINGO_MINIO_REGION", "us-east-1"),
            config=Config(s3={"addressing_style": addressing_style}),
            verify=verify,
        )
        return cls(client, bucket)

    def publish_file(self, path: Path, object_key: str, sha256: str, media_type: str) -> bool:
        try:
            remote = self.client.head_object(Bucket=self.bucket, Key=object_key)
            metadata = {str(key).lower(): str(value) for key, value in remote.get("Metadata", {}).items()}
            if metadata.get("sha256") == sha256:
                return False
        except Exception as exc:
            response = getattr(exc, "response", {})
            code = str(response.get("Error", {}).get("Code", ""))
            if code not in {"404", "NoSuchKey", "NotFound"} and response:
                raise
        self.client.upload_file(
            str(path), self.bucket, object_key,
            ExtraArgs={"ContentType": media_type, "Metadata": {"sha256": sha256}},
        )
        return True


def publish_assets(
    workspace: GuideWorkspace,
    publisher: MinioPublisher,
    lesson_key: str | None = None,
    *,
    module_key: str | None = None,
) -> dict:
    workspace.require()
    plan = workspace.load_plan()
    keys = [
        item.base_lesson_import_key for item in plan.decisions
        if item.decision == "guide" and (module_key is None or item.module_import_key == module_key)
    ]
    if lesson_key:
        keys = [lesson_key]
    uploaded = 0
    reused = 0
    published = 0
    for key in keys:
        root = workspace.lesson_dir(key)
        guide_path = root / "guide.json"
        if not guide_path.is_file():
            raise FileNotFoundError(f"guide has not been built: {key}")
        guide = LearningGuide.model_validate_json(guide_path.read_text("utf-8"))
        updated = []
        for asset in guide.assets:
            if asset.status == "placeholder" or not asset.local_path:
                updated.append(asset)
                continue
            path = root / asset.local_path
            if not path.is_file() or not asset.sha256 or not asset.media_type:
                raise ValueError(f"rendered asset is incomplete: {key}/{asset.asset_id}")
            suffix = path.suffix.lower()
            object_key = (
                f"courses/{guide.course_import_key}/guides/{guide.guide_key}/"
                f"{asset.asset_id}/{asset.sha256}{suffix}"
            )
            changed = publisher.publish_file(path, object_key, asset.sha256, asset.media_type)
            uploaded += int(changed)
            reused += int(not changed)
            published += 1
            updated.append(asset.model_copy(update={"status": "published", "object_key": object_key}))
        guide = guide.model_copy(update={"assets": updated})
        guide = guide.model_copy(update={
            "content_hash": sha256_json(guide_content_core(guide)),
            "asset_manifest_hash": sha256_json(asset_manifest_core(guide)),
        })
        write_json(guide_path, guide.model_dump(mode="json"))
        write_json(root / "assets.json", asset_manifest_core(guide))
        (root / "guide.html").write_text(render_html(guide), encoding="utf-8")
    return {"published": published, "uploaded": uploaded, "reused": reused}
