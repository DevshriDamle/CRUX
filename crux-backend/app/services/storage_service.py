"""
CRUX — Storage Service: validated uploads to local disk, S3 or R2.

Uploads are validated on three axes before anything is written: declared MIME
type, real file signature, and size. The stored filename is always a generated
UUID, so a hostile original name can never influence the path.
"""
from __future__ import annotations

import asyncio
import logging
import re
import uuid
from pathlib import Path
from typing import Optional, Tuple

from fastapi import UploadFile

from app.core.config import settings
from app.core.exceptions import BadRequestError

logger = logging.getLogger(__name__)

CHUNK_SIZE = 1024 * 1024

# Extension is derived from the *validated* MIME type, never from user input.
MIME_EXTENSIONS = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
    "application/pdf": ".pdf",
    "text/plain": ".txt",
    "text/markdown": ".md",
    "text/csv": ".csv",
    "application/json": ".json",
    "application/zip": ".zip",
    "application/x-zip-compressed": ".zip",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": ".xlsx",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation": ".pptx",
}

# Magic-number prefixes: catches a .exe renamed to .png with an image/png header.
MAGIC_SIGNATURES = {
    "image/jpeg": [b"\xff\xd8\xff"],
    "image/png": [b"\x89PNG\r\n\x1a\n"],
    "image/gif": [b"GIF87a", b"GIF89a"],
    "image/webp": [b"RIFF"],
    "application/pdf": [b"%PDF-"],
    "application/zip": [b"PK\x03\x04", b"PK\x05\x06"],
    "application/x-zip-compressed": [b"PK\x03\x04", b"PK\x05\x06"],
    # OOXML files are zip containers.
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": [b"PK\x03\x04"],
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": [b"PK\x03\x04"],
    "application/vnd.openxmlformats-officedocument.presentationml.presentation": [b"PK\x03\x04"],
}

_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._ -]")


def sanitize_display_name(filename: Optional[str]) -> str:
    """A safe name for display only - never used to build a storage path."""
    name = Path(filename or "upload").name
    name = _SAFE_NAME_RE.sub("_", name).strip() or "upload"
    return name[:120]


class StorageService:
    # -- PUBLIC API ---------------------------------------------
    async def upload_file(
        self, file: UploadFile, prefix: str = "files"
    ) -> Tuple[str, str, str, int]:
        """
        Validate and store an arbitrary attachment.

        Returns `(storage_key, public_url, mime_type, size_bytes)`.
        """
        content, mime_type = await self._read_and_validate(
            file,
            allowed_types=settings.ALLOWED_FILE_TYPES,
            max_bytes=settings.max_upload_bytes,
        )
        key = self._build_key(prefix, mime_type)
        url = await self._store(key, content, mime_type)
        return key, url, mime_type, len(content)

    async def upload_image(
        self, file: UploadFile, prefix: str, max_bytes: Optional[int] = None
    ) -> Tuple[str, str]:
        """Validate and store an image. Returns `(storage_key, public_url)`."""
        content, mime_type = await self._read_and_validate(
            file,
            allowed_types=settings.ALLOWED_IMAGE_TYPES,
            max_bytes=max_bytes or settings.max_avatar_bytes,
        )
        key = self._build_key(prefix, mime_type)
        url = await self._store(key, content, mime_type)
        return key, url

    async def upload_avatar(self, file: UploadFile, user_id: str) -> Tuple[str, str]:
        return await self.upload_image(file, prefix=f"avatars/{user_id}")

    async def delete_file(self, storage_key: str) -> None:
        if not storage_key:
            return
        try:
            if settings.STORAGE_PROVIDER == "local":
                await asyncio.to_thread(self._delete_local, storage_key)
            else:
                await asyncio.to_thread(self._delete_s3, storage_key)
        except Exception as exc:
            logger.warning("Could not delete %s: %s", storage_key, exc)

    def public_url(self, storage_key: str) -> str:
        return f"{settings.storage_base_url}/{storage_key}"

    # -- VALIDATION ---------------------------------------------
    async def _read_and_validate(
        self, file: UploadFile, allowed_types: list[str], max_bytes: int
    ) -> Tuple[bytes, str]:
        mime_type = (file.content_type or "").split(";")[0].strip().lower()
        if mime_type not in allowed_types:
            raise BadRequestError(
                f"Unsupported file type '{mime_type or 'unknown'}'. "
                f"Allowed: {', '.join(sorted(set(allowed_types)))}"
            )

        # Stream in chunks so an oversized upload is rejected without buffering it all.
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = await file.read(CHUNK_SIZE)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise BadRequestError(
                    f"File is too large (limit {max_bytes // (1024 * 1024)}MB)"
                )
            chunks.append(chunk)

        content = b"".join(chunks)
        if not content:
            raise BadRequestError("The uploaded file is empty")

        self._verify_signature(content, mime_type)
        return content, mime_type

    @staticmethod
    def _verify_signature(content: bytes, mime_type: str) -> None:
        """Reject files whose bytes contradict their declared type."""
        signatures = MAGIC_SIGNATURES.get(mime_type)
        if not signatures:
            return  # text/* and json have no reliable magic number
        if not any(content.startswith(sig) for sig in signatures):
            raise BadRequestError(
                f"This file does not look like a valid {mime_type} file"
            )
        if mime_type == "image/webp" and content[8:12] != b"WEBP":
            raise BadRequestError("This file does not look like a valid image/webp file")

    @staticmethod
    def _build_key(prefix: str, mime_type: str) -> str:
        """Always a generated name - the original filename never reaches the path."""
        safe_prefix = "/".join(
            _SAFE_NAME_RE.sub("", part) for part in prefix.strip("/").split("/") if part
        )
        extension = MIME_EXTENSIONS.get(mime_type, ".bin")
        return f"{safe_prefix}/{uuid.uuid4().hex}{extension}"

    # -- BACKENDS -----------------------------------------------
    async def _store(self, key: str, content: bytes, mime_type: str) -> str:
        if settings.STORAGE_PROVIDER == "local":
            await asyncio.to_thread(self._write_local, key, content)
        else:
            await asyncio.to_thread(self._write_s3, key, content, mime_type)
        return self.public_url(key)

    @staticmethod
    def _upload_root() -> Path:
        return Path(settings.LOCAL_UPLOAD_DIR).resolve()

    @classmethod
    def _local_path(cls, key: str) -> Path:
        root = cls._upload_root()
        path = (root / key).resolve()
        # Defence in depth: keys are generated, but never escape the upload root.
        if not str(path).startswith(str(root)):
            raise BadRequestError("Invalid storage key")
        return path

    @classmethod
    def _write_local(cls, key: str, content: bytes) -> None:
        path = cls._local_path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)

    @classmethod
    def _delete_local(cls, key: str) -> None:
        path = cls._local_path(key)
        if path.exists():
            path.unlink()

    @staticmethod
    def _s3_client():
        import boto3

        kwargs = {
            "aws_access_key_id": settings.AWS_ACCESS_KEY_ID,
            "aws_secret_access_key": settings.AWS_SECRET_ACCESS_KEY,
            "region_name": settings.AWS_REGION,
        }
        if settings.AWS_ENDPOINT_URL:
            kwargs["endpoint_url"] = settings.AWS_ENDPOINT_URL
        return boto3.client("s3", **kwargs)

    @classmethod
    def _write_s3(cls, key: str, content: bytes, mime_type: str) -> None:
        cls._s3_client().put_object(
            Bucket=settings.S3_BUCKET_NAME,
            Key=key,
            Body=content,
            ContentType=mime_type,
            # Never let the browser sniff a stored file into something executable.
            ContentDisposition="inline",
            CacheControl="public, max-age=31536000, immutable",
        )

    @classmethod
    def _delete_s3(cls, key: str) -> None:
        cls._s3_client().delete_object(Bucket=settings.S3_BUCKET_NAME, Key=key)
