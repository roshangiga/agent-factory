"""Task context, workflow discovery and comment editing for the public Plane API."""

from __future__ import annotations

import asyncio
import base64
from collections.abc import Awaitable, Callable, Sequence
from datetime import UTC, datetime, timedelta
from html import escape
from typing import Annotated, Literal
from uuid import UUID

import httpx
from mcp.server.fastmcp import FastMCP
from mcp.types import CallToolResult, ImageContent, TextContent, ToolAnnotations
from pydantic import BaseModel, Field

from attachments import IMAGE_TYPES, WorkItemAttachments
from linear_workflows import DescriptionText, normalized
from plane_api import PLANE_CURSOR, PlaneClient, PlaneError, tls_context
from tool_models import (
    Attachment,
    Comment,
    IssueStatus,
    Page,
    PlaneEntity,
    Project,
    WorkItem,
)

MAX_CONTEXT_IMAGE_BYTES = 768 * 1024
MAX_CONTEXT_IMAGES = 4
Read = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)
Update = ToolAnnotations(readOnlyHint=False, destructiveHint=True, openWorldHint=False)
Limit = Annotated[int, Field(ge=1, le=100)]
AssetIDs = Annotated[list[UUID], Field(max_length=5)]


class Activity(PlaneEntity):
    field: str | None = None
    verb: str | None = None
    created_at: str | None = None


class IssueContext(BaseModel):
    issue: WorkItem
    comments: Page[Comment] | None
    activities: Page[Activity] | None
    attachments: list[Attachment] | None
    included_image_ids: list[str]
    unavailable: dict[str, str]


class ProjectContext(BaseModel):
    project: Project
    statuses: Page[IssueStatus]


class CommentMatch(BaseModel):
    issue_id: UUID
    comment: Comment


class CommentSearchResults(BaseModel):
    results: list[CommentMatch]
    next_cursor: str | None
    comments_scanned: int
    unavailable_issue_ids: list[UUID]


def comment_search_position(cursor: str | None, project_id: UUID) -> tuple[str | None, UUID | None, str | None]:
    if cursor is None:
        return None, None, None
    parts = cursor.split("/")
    if len(parts) == 5 and parts[:2] == ["comments", str(project_id)]:
        issue_page, issue, comment_page = parts[2:]
        if (not issue_page or (PLANE_CURSOR.fullmatch(issue_page) and issue_page.startswith("1:"))) and (
            (not issue and not comment_page and issue_page)
            or (issue and PLANE_CURSOR.fullmatch(comment_page) and comment_page.startswith("25:"))
        ):
            try:
                return issue_page or None, UUID(issue) if issue else None, comment_page or None
            except ValueError:
                pass
    raise PlaneError("Use a comment search cursor returned for this project.")


def matches_html(query: str, html: str) -> bool:
    parser = DescriptionText()
    parser.feed(html)
    parser.close()
    return query in normalized("".join(parser.parts))


async def comment_attachment_html(
    attachments: WorkItemAttachments, path: str, image_ids: Sequence[UUID], file_ids: Sequence[UUID]
) -> str:
    if not image_ids and not file_ids:
        return ""
    available = {asset.id: asset for asset in await attachments.list(path)}
    html = []
    for asset_id in dict.fromkeys(image_ids):
        asset = available.get(str(asset_id))
        if asset is None or asset.mime_type not in IMAGE_TYPES:
            raise PlaneError("Choose an uploaded image attachment from this work item.")
        html.append(f'<p><img src="{escape(asset.url, quote=True)}" alt="{escape(asset.name, quote=True)}"></p>')
    for asset_id in dict.fromkeys(file_ids):
        asset = available.get(str(asset_id))
        if asset is None:
            raise PlaneError("Choose an uploaded file attachment from this work item.")
        html.append(f'<p><a href="{escape(asset.url, quote=True)}">{escape(asset.name)}</a></p>')
    return "".join(html)


async def context_images(
    plane: PlaneClient, attachments: WorkItemAttachments, path: str, files: list[Attachment], context: IssueContext
) -> list[ImageContent]:
    """Read bounded bytes from ticket-owned assets without sending the API token to storage."""
    images = []
    remaining = MAX_CONTEXT_IMAGE_BYTES
    candidates = [file for file in files if file.mime_type in IMAGE_TYPES and (file.size or 0) <= remaining]
    async with httpx.AsyncClient(verify=tls_context(), timeout=15, follow_redirects=False) as storage:
        for file in candidates[:MAX_CONTEXT_IMAGES]:
            if (file.size or 0) > remaining:
                continue
            try:
                location = await plane.attachment_location(f"{path}attachments/{file.id}/")
                url = attachments.trusted_url(location)
                async with storage.stream("GET", url, headers={"Accept-Encoding": "identity"}) as response:
                    if not response.is_success or response.headers.get("content-encoding", "identity") != "identity":
                        raise PlaneError("Storage did not return the image.")
                    content = bytearray()
                    async for chunk in response.aiter_raw(chunk_size=32768):
                        if len(content) + len(chunk) > remaining:
                            raise PlaneError("Image exceeds the remaining response budget.")
                        content.extend(chunk)
                    if not content:
                        raise PlaneError("Storage returned an empty image.")
                images.append(ImageContent(type="image", mimeType=file.mime_type, data=base64.b64encode(content).decode("ascii")))
                context.included_image_ids.append(file.id)
                remaining -= len(content)
            except PlaneError as exc:
                context.unavailable[file.id] = str(exc)
            except httpx.RequestError:
                context.unavailable[file.id] = "Could not read the verified attachment from storage."
    return images


def register_context_tools(
    server: FastMCP,
    plane: PlaneClient,
    attachments: WorkItemAttachments,
    issue_route: Callable[[str, UUID | None], Awaitable[str]],
    formatted_html: Callable[[str, Literal["plain", "markdown"]], str],
) -> None:
    @server.tool(annotations=Read)
    async def search_projects(
        query: Annotated[str, Field(min_length=1)], limit: Limit = 100, cursor: str | None = None
    ) -> Page[Project]:
        """Search names, identifiers and descriptions of visible projects. Scans one page per call.
        Continue with next_cursor even if a page contains zero matches.
        """
        term = normalized(query)
        if not term:
            raise PlaneError("Project search text cannot be blank.")
        page = await plane.list(plane.workspace_path + "projects/", limit, cursor)
        results = [
            project for project in page["results"]
            if any(term in normalized(project.get(field) or "") for field in ("name", "identifier", "description"))
        ]
        return Page[Project](results=results, next_cursor=page["next_cursor"])

    @server.tool(annotations=Read)
    async def search_issue_comments(
        project_id: UUID, query: Annotated[str, Field(min_length=1)], cursor: str | None = None,
        max_pages: Annotated[int, Field(ge=1, le=10)] = 3,
    ) -> CommentSearchResults:
        """Search visible comment text within a project, ignoring HTML markup. Scan at most max_pages
        of 25 comments per call. Follow next_cursor with the same query until null, including empty pages.
        """
        term = normalized(query)
        if not term:
            raise PlaneError("Comment search text cannot be blank.")
        issue_page, issue, comment_page = comment_search_position(cursor, project_id)
        root = plane.project_path(project_id) + "work-items/"
        hits = []
        unavailable = []
        scanned = 0
        for _ in range(max_pages):
            if issue is None:
                page = await plane.list(root, 1, issue_page)
                if issue_page and page["next_cursor"] == issue_page:
                    raise PlaneError("Plane repeated the work item page cursor.")
                issue_page = page["next_cursor"]
                if not page["results"]:
                    if issue_page is None:
                        break
                    continue
                if len(page["results"]) != 1:
                    raise PlaneError("Plane did not honor the one-work-item page size for comment search.")
                issue = UUID(page["results"][0]["id"])
            try:
                comments = await plane.list(f"{root}{issue}/comments/", 25, comment_page)
            except PlaneError as exc:
                if exc.status_code not in {403, 404}:
                    raise
                unavailable.append(issue)
                comments = {"results": [], "next_cursor": None}
            scanned += len(comments["results"])
            for comment in comments["results"]:
                if matches_html(term, comment.get("comment_html") or ""):
                    hits.append(CommentMatch(issue_id=issue, comment=Comment.model_validate(comment)))
            if comment_page and comments["next_cursor"] == comment_page:
                raise PlaneError("Plane repeated the comment page cursor.")
            comment_page = comments["next_cursor"]
            if comment_page is None:
                issue = None
                if issue_page is None:
                    break
        next_cursor = None
        if issue_page or comment_page:
            next_cursor = f"comments/{project_id}/{issue_page or ''}/{issue or ''}/{comment_page or ''}"
        return CommentSearchResults(results=hits, next_cursor=next_cursor, comments_scanned=scanned, unavailable_issue_ids=unavailable)

    @server.tool(annotations=Read)
    async def get_project_context(project_id: UUID, limit: Limit = 100, cursor: str | None = None) -> ProjectContext:
        """Read a Plane project and its workflow statuses together. Use the status cursor to continue."""
        path = plane.project_path(project_id)
        project, statuses = await asyncio.gather(plane.request("GET", path), plane.list(path + "states/", limit, cursor))
        return ProjectContext(project=project, statuses=statuses)

    @server.tool(annotations=Read)
    async def get_issue_context(
        issue_id: str,
        project_id: UUID | None = None,
        limit: Limit = 25,
        comment_cursor: str | None = None,
        activity_cursor: str | None = None,
        include_images: bool = False,
    ) -> Annotated[CallToolResult, IssueContext]:
        """Read the issue, comments, change history and confirmed attachment metadata in one call.

        Pass an identifier (OPS-42), or a UUID and project_id. Comments and activities have independent
        next_cursor values. With include_images, the result also carries images from up to four verified
        attachments within a combined 768 KiB of raw image bytes, in included_image_ids order.
        """
        path = await issue_route(issue_id, project_id)
        issue = WorkItem.model_validate(await plane.request("GET", path))
        comments, activity, files = await asyncio.gather(
            plane.list(path + "comments/", limit, comment_cursor),
            plane.list(path + "activities/", limit, activity_cursor),
            attachments.list(path),
            return_exceptions=True,
        )
        unavailable = {}
        for name, section in (("comments", comments), ("activities", activity), ("attachments", files)):
            if isinstance(section, PlaneError) and section.status_code in {403, 404}:
                unavailable[name] = str(section)
            elif isinstance(section, BaseException):
                raise section
        context = IssueContext(
            issue=issue,
            comments=None if "comments" in unavailable else comments,
            activities=None if "activities" in unavailable else activity,
            attachments=None if "attachments" in unavailable else files,
            included_image_ids=[],
            unavailable=unavailable,
        )
        images = []
        if include_images and context.attachments:
            images = await context_images(plane, attachments, path, context.attachments, context)
        return CallToolResult(
            content=[TextContent(type="text", text=context.model_dump_json()), *images],
            structuredContent=context.model_dump(mode="json"),
        )

    @server.tool(annotations=Update)
    async def edit_comment(
        issue_id: str,
        comment_id: UUID,
        body: Annotated[str, Field(min_length=1)],
        project_id: UUID | None = None,
        image_attachment_ids: AssetIDs | None = None,
        file_attachment_ids: AssetIDs | None = None,
        body_format: Literal["plain", "markdown"] = "plain",
    ) -> Comment:
        """Replace your own Plane comment within 24 hours of creation. Supply the entire new text
        and any confirmed image or file attachment IDs to retain. Images embed inline, other files link.
        """
        if not body.strip():
            raise PlaneError("Comment cannot be blank.")
        path = await issue_route(issue_id, project_id)
        comment_path = f"{path}comments/{comment_id}/"
        viewer, comment = await asyncio.gather(plane.request("GET", "users/me/"), plane.request("GET", comment_path))
        if not viewer.get("id") or (comment.get("actor") or comment.get("created_by")) != viewer["id"]:
            raise PlaneError("Only the API token owner's comments can be edited.")
        try:
            created = datetime.fromisoformat(comment["created_at"])
            age = datetime.now(UTC) - created
        except (AttributeError, KeyError, TypeError, ValueError):
            raise PlaneError("Plane did not return a usable creation time for this comment.") from None
        if age < timedelta(0) or age > timedelta(hours=24):
            raise PlaneError("Edit comments within 24 hours of their creation.")
        html = formatted_html(body, body_format) + await comment_attachment_html(
            attachments, path, image_attachment_ids or [], file_attachment_ids or []
        )
        return Comment.model_validate(await plane.request("PATCH", comment_path, data={"comment_html": html}))
