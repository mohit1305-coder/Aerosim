"""Object storage abstraction supporting MinIO/S3 and safe local filesystem fallback."""

from __future__ import annotations

from pathlib import Path
import re
from typing import Optional

from app.core.config import settings
from app.core.logging import logger

SAFE_KEY_RE = re.compile(r"^[a-zA-Z0-9._/\-]+$")


class StorageError(Exception):
    """Raised when artifact storage validation or I/O fails."""


def sanitize_storage_key(key: str) -> str:
    """Normalize and validate an object storage key to prevent path traversal."""
    normalized = key.replace("\\", "/").lstrip("/")
    if not normalized or ".." in normalized.split("/") or not SAFE_KEY_RE.match(normalized):
        raise StorageError("Invalid storage key.")
    return normalized


class ArtifactStorage:
    """Store and retrieve geometry files, CFD outputs, ML models, and PDF reports."""

    def __init__(self) -> None:
        self.backend = settings.STORAGE_BACKEND.lower()
        self.local_root = Path(settings.LOCAL_STORAGE_PATH).resolve()
        self.local_root.mkdir(parents=True, exist_ok=True)
        self._s3_client = None

    def _get_s3_client(self):
        if self._s3_client is not None:
            return self._s3_client
        import boto3  # type: ignore

        self._s3_client = boto3.client(
            "s3",
            endpoint_url=settings.S3_ENDPOINT_URL,
            aws_access_key_id=settings.S3_ACCESS_KEY,
            aws_secret_access_key=settings.S3_SECRET_KEY,
            region_name=settings.S3_REGION,
        )
        return self._s3_client

    def put_bytes(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        """Persist bytes under the sanitized key and return the canonical key."""
        clean_key = sanitize_storage_key(key)
        if self.backend == "s3":
            try:
                client = self._get_s3_client()
                try:
                    client.head_bucket(Bucket=settings.S3_BUCKET_NAME)
                except Exception:
                    client.create_bucket(Bucket=settings.S3_BUCKET_NAME)
                client.put_object(
                    Bucket=settings.S3_BUCKET_NAME,
                    Key=clean_key,
                    Body=data,
                    ContentType=content_type,
                )
                return clean_key
            except Exception as exc:
                logger.warning("S3 upload failed (%s); falling back to local storage.", exc)

        target = (self.local_root / clean_key).resolve()
        if not str(target).startswith(str(self.local_root)):
            raise StorageError("Resolved path escapes storage root.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return clean_key

    def get_bytes(self, key: str) -> bytes:
        """Retrieve raw artifact bytes for a stored key."""
        clean_key = sanitize_storage_key(key)
        if self.backend == "s3":
            try:
                client = self._get_s3_client()
                obj = client.get_object(Bucket=settings.S3_BUCKET_NAME, Key=clean_key)
                return obj["Body"].read()
            except Exception:
                pass

        target = (self.local_root / clean_key).resolve()
        if not target.is_file():
            raise StorageError(f"Artifact not found: {clean_key}")
        return target.read_bytes()

    def exists(self, key: str) -> bool:
        """Check whether an artifact exists in configured storage."""
        clean_key = sanitize_storage_key(key)
        if self.backend == "s3":
            try:
                self._get_s3_client().head_object(Bucket=settings.S3_BUCKET_NAME, Key=clean_key)
                return True
            except Exception:
                pass
        return (self.local_root / clean_key).is_file()

    def delete(self, key: str) -> None:
        """Delete an artifact if present."""
        clean_key = sanitize_storage_key(key)
        if self.backend == "s3":
            try:
                self._get_s3_client().delete_object(Bucket=settings.S3_BUCKET_NAME, Key=clean_key)
            except Exception:
                pass
        target = (self.local_root / clean_key).resolve()
        if target.is_file():
            target.unlink()

    def local_path(self, key: str) -> Optional[Path]:
        """Return resolved local path if artifact exists on local storage."""
        clean_key = sanitize_storage_key(key)
        target = (self.local_root / clean_key).resolve()
        return target if target.is_file() else None


storage = ArtifactStorage()
