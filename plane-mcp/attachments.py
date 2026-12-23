"""Upload selected files through Plane's signed attachment flow."""

import base64
import binascii
import mimetypes
import os
import re
import stat
from contextlib import ExitStack
from pathlib import Path
from urllib.parse import urljoin
from uuid import UUID

import httpx

from plane_api import PlaneClient, PlaneError, tls_context
from tool_models import Attachment

MAX_UPLOAD_BYTES = 8 * 1024 * 1024
MAX_BASE64_LENGTH = 4 * ((MAX_UPLOAD_BYTES + 2) // 3)
IMAGE_TYPES = frozenset({"image/png", "image/jpeg", "image/gif", "image/webp", "image/avif", "image/bmp"})
MEDIA_TYPES = IMAGE_TYPES | {"video/mp4", "video/webm", "video/ogg", "video/quicktime"}
MIME_TYPE = re.compile(r"[a-zA-Z0-9.+_-]+/[a-zA-Z0-9.+_-]+")


def read_local_upload(root: Path, filename: str) -> tuple[str, str]:
    """Read a regular file below the configured upload directory without following symlinks."""
    path = Path(filename)
    try:
        if path.is_absolute():
            path = path.relative_to(root)
        if not path.parts or ".." in path.parts:
            raise ValueError
        directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        with ExitStack() as stack:
            directory = os.open(root, directory_flags)
            stack.callback(os.close, directory)
            for part in path.parts[:-1]:
                directory = os.open(part, directory_flags, dir_fd=directory)
                stack.callback(os.close, directory)
            fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
            stack.callback(os.close, fd)
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= MAX_UPLOAD_BYTES:
                raise ValueError
            with os.fdopen(fd, "rb", closefd=False) as source:
                data = source.read(MAX_UPLOAD_BYTES + 1)
            if not 0 < len(data) <= MAX_UPLOAD_BYTES:
                raise ValueError
            return path.name, base64.b64encode(data).decode("ascii")
    except (OSError, ValueError):
        raise PlaneError("Choose a regular file of up to 8 MiB inside the configured upload directory.") from None


def origin(url: str) -> str:
    try:
        parsed = httpx.URL(url)
    except (httpx.InvalidURL, ValueError):
        raise PlaneError("Plane returned an invalid asset storage URL.") from None
    loopback = parsed.host in {"127.0.0.1", "::1", "localhost"}
    if (
        not parsed.host
        or parsed.userinfo
        or parsed.fragment
        or (parsed.scheme != "https" and not (parsed.scheme == "http" and loopback))
    ):
        raise PlaneError("Plane asset storage must use HTTPS or loopback HTTP without credentials.")
    return str(parsed.copy_with(path="", query=None, fragment=None)).rstrip("/")


class WorkItemAttachments:
    def __init__(self, plane: PlaneClient):
        self.plane = plane
        configured = os.environ.get("PLANE_STORAGE_ORIGINS", "").split(",")
        self.origins = sorted({origin(plane.web_base), *(origin(value.strip()) for value in configured if value.strip())})

    def trusted_url(self, url: str) -> str:
        resolved = urljoin(f"{self.plane.web_base}/", url)
        if origin(resolved) not in self.origins:
            raise PlaneError("Plane uses a different storage origin. Configure it in PLANE_STORAGE_ORIGINS.")
        return resolved

    def asset_url(self, issue_path: str, asset_id: str) -> str:
        path = issue_path.rstrip("/").replace("/work-items/", "/issues/")
        return f"{self.plane.web_base}/api/assets/v2/{path}/attachments/{asset_id}/"

    async def list(self, issue_path: str) -> list[Attachment]:
        payload = await self.plane.request("GET", issue_path + "attachments/")
        if not isinstance(payload, list):
            raise PlaneError("Plane returned an unexpected attachment list.")
        attachments = []
        for record in payload:
            if not isinstance(record, dict) or not record.get("is_uploaded") or record.get("is_deleted"):
                continue
            attributes = record.get("attributes")
            if not isinstance(attributes, dict):
                continue
            try:
                asset_id = str(UUID(str(record.get("id"))))
            except ValueError:
                continue
            size = attributes.get("size", record.get("size"))
            attachments.append(
                Attachment(
                    id=asset_id,
                    name=str(attributes.get("name") or "Attachment"),
                    mime_type=str(attributes.get("type") or "application/octet-stream").lower(),
                    size=size if isinstance(size, int) and size >= 0 else None,
                    url=self.asset_url(issue_path, asset_id),
                )
            )
        return attachments

    async def upload(self, issue_path: str, filename: str, content_base64: str, mime_type: str | None) -> Attachment:
        filename = filename.strip()
        if not filename or filename in {".", ".."} or re.search(r"[/\\\x00-\x1f\x7f]", filename):
            raise PlaneError("Supply a filename without a directory or control characters.")
        mime_type = (mime_type or mimetypes.guess_type(filename)[0] or "application/octet-stream").lower()
        if not MIME_TYPE.fullmatch(mime_type):
            raise PlaneError("Supply a valid file media type.")
        try:
            data = base64.b64decode(content_base64, validate=True)
        except (ValueError, binascii.Error):
            raise PlaneError("Supply the file bytes as base64.") from None
        if not data or len(data) > MAX_UPLOAD_BYTES:
            raise PlaneError("Select a nonempty file of up to 8 MiB.")

        path = issue_path + "attachments/"
        prepared = await self.plane.request("POST", path, data={"name": filename, "type": mime_type, "size": len(data)})
        try:
            asset_id = str(UUID(str(prepared["asset_id"])))
            upload = prepared["upload_data"]
            url = upload["url"]
            fields = upload["fields"]
            if not isinstance(url, str) or not url or not isinstance(fields, dict) or not all(
                isinstance(key, str) and isinstance(value, str) and key.lower() != "file" for key, value in fields.items()
            ):
                raise ValueError
        except (KeyError, TypeError, ValueError):
            raise PlaneError("Plane did not return a valid signed upload.") from None

        # The Plane API token must never be forwarded to object storage.
        try:
            async with httpx.AsyncClient(verify=tls_context(), timeout=45, follow_redirects=False) as storage:
                response = await storage.post(
                    self.trusted_url(url), data=fields, files={"file": (filename, data, mime_type)}
                )
        except httpx.RequestError:
            raise PlaneError("Could not upload the file to Plane storage.") from None
        if not response.is_success:
            raise PlaneError(f"Plane storage rejected the upload (HTTP {response.status_code}).")

        await self.plane.request("PATCH", f"{path}{asset_id}/", data={"is_uploaded": True})
        return Attachment(
            id=asset_id, name=filename, mime_type=mime_type, size=len(data), url=self.asset_url(issue_path, asset_id)
        )
