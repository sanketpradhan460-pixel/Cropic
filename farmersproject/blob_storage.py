import mimetypes
import os
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible


@deconstructible
class VercelPrivateBlobStorage(Storage):
    """Django Storage backend storing media files privately inside Vercel Blob."""

    def __init__(self, access: str | None = None):
        self.access = access or getattr(settings, "VERCEL_BLOB_ACCESS", "private")

    def _blob_client(self):
        from vercel.blob import sync as blob

        return blob

    @staticmethod
    def _clean_name(name: str) -> str:
        return (name or "").replace("\\", "/").lstrip("/")

    def _open(self, name: str, mode: str = "rb") -> ContentFile:
        blob = self._blob_client()
        pathname = self._clean_name(name)
        try:
            result = blob.get_blob(pathname, access=self.access)
        except Exception as exc:
            if "not found" in str(exc).lower() or exc.__class__.__name__ == "BlobNotFoundError":
                raise FileNotFoundError(pathname) from exc
            raise
        return ContentFile(result.body, name=pathname)

    def _save(self, name: str, content) -> str:
        blob = self._blob_client()
        pathname = self._clean_name(name)
        if hasattr(content, "seek"):
            content.seek(0)
        raw_bytes = content.read()
        content_type, _ = mimetypes.guess_type(pathname)
        uploaded = blob.put_blob(
            pathname,
            raw_bytes,
            access=self.access,
            add_random_suffix=True,
            content_type=content_type or "application/octet-stream",
        )
        return uploaded.pathname

    def delete(self, name: str) -> None:
        pathname = self._clean_name(name)
        if not pathname:
            return
        blob = self._blob_client()
        blob.delete_blob(pathname)

    def exists(self, name: str) -> bool:
        pathname = self._clean_name(name)
        if not pathname:
            return False
        blob = self._blob_client()
        try:
            blob.head_blob(pathname)
            return True
        except Exception as exc:
            if "not found" in str(exc).lower() or exc.__class__.__name__ == "BlobNotFoundError":
                return False
            return False

    def size(self, name: str) -> int:
        pathname = self._clean_name(name)
        blob = self._blob_client()
        try:
            meta = blob.head_blob(pathname)
            return int(meta.size or 0)
        except Exception as exc:
            if "not found" in str(exc).lower() or exc.__class__.__name__ == "BlobNotFoundError":
                raise FileNotFoundError(pathname) from exc
            raise

    def url(self, name: str) -> str:
        # Route all media URLs through Django's protected_media ownership & room ACL view.
        media_url = getattr(settings, "MEDIA_URL", "/media/")
        if not media_url.endswith("/"):
            media_url += "/"
        return f"{media_url}{self._clean_name(name)}"
