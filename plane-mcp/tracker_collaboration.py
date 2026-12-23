"""Plane equivalents for workspace people, task comments and task attachments."""

from __future__ import annotations

import asyncio
import mimetypes
from collections import Counter
from collections.abc import Awaitable, Callable, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import PureWindowsPath
from typing import Annotated, Literal
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from markdown_it import MarkdownIt
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field

from attachments import MAX_BASE64_LENGTH, MIME_TYPE, WorkItemAttachments
from clickup_workflows import comment_attachment_html
from linear_workflows import DescriptionText, normalized
from plane_api import PlaneClient, PlaneError, Record, paging, records

Text = Annotated[str, Field(min_length=1)]
CommentText = Annotated[str, Field(min_length=1, max_length=40000)]
Filename = Annotated[str, Field(min_length=1, max_length=255)]
Limit = Annotated[int, Field(ge=1, le=100)]
HierarchyLimit = Annotated[int, Field(ge=1, le=50)]
AssetIDs = Annotated[list[UUID], Field(max_length=5)]
IssueRoute = Callable[[str, UUID | None], Awaitable[str]]
READ = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)
CREATE = ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False)
UPDATE = ToolAnnotations(readOnlyHint=False, destructiveHint=True, openWorldHint=False)
MARKDOWN = MarkdownIt("commonmark", {"html": False}).disable("image").enable("table")


class Member(BaseModel):
    id: str
    name: str | None = None
    username: str | None = None
    email: str | None = None
    role: int | None = None
    is_active: bool | None = None
    is_bot: bool | None = None


class MemberResults(BaseModel):
    members: list[Member]
    next_cursor: str | None


class MemberMatch(BaseModel):
    member: Member | None
    matches: list[Member]


class AssigneeResults(BaseModel):
    userIds: list[str | None]
    message: str | None = None


class Viewer(BaseModel):
    id: str
    username: str | None
    email: str | None
    initials: str | None
    color: str | None
    profile_picture: str | None
    timezone: str | None
    week_start_day: str | None
    current_time: str | None
    current_time_utc: str
    utc_offset: str | None
    day_of_week: str | None


class HierarchyNode(BaseModel):
    id: str
    name: str
    type: Literal["workspace", "project", "module"]
    parentId: str | None = None
    children: list[HierarchyNode] = Field(default_factory=list)
    next_cursor: str | None = None


class Hierarchy(BaseModel):
    root: HierarchyNode


class HierarchyResults(BaseModel):
    hierarchy: Hierarchy
    next_cursor: str | None
    has_more: bool
    total_spaces: int | None


class CommentAuthor(BaseModel):
    id: str
    username: str | None = None


class TaskComment(BaseModel):
    id: str
    comment_text: str
    comment_html: str
    user: CommentAuthor | None
    date: str | None
    parent_id: str | None
    assignee: None = None
    assigned_by: None = None
    reply_count: int | None


class CommentResults(BaseModel):
    comments: list[TaskComment]
    count: int
    next_cursor: str | None


class DeletedComment(BaseModel):
    id: str
    deleted: Literal[True] = True


class TaskAttachment(BaseModel):
    id: str
    title: str
    mimetype: str
    size: int | None
    url: str


class UploadTicket(BaseModel):
    attachment_id: str
    upload_url: str
    method: Literal["POST"] = "POST"
    fields: dict[str, str]
    file_field: Literal["file"] = "file"
    confirm_endpoint: str
    confirm_method: Literal["PATCH"] = "PATCH"
    confirm_body: dict[str, bool] = Field(default_factory=lambda: {"is_uploaded": True})


def member_from(row: Record) -> Member:
    full_name = " ".join(row.get(key) or "" for key in ("first_name", "last_name")).strip()
    return Member(
        id=row["id"], name=full_name or row.get("display_name"), username=row.get("username") or row.get("display_name"),
        email=row.get("email"), role=row.get("role"), is_active=row.get("is_active"), is_bot=row.get("is_bot"),
    )


def matching_members(people: list[Member], name_or_email: str) -> list[Member]:
    key = normalized(name_or_email)
    if not key:
        raise PlaneError("Enter a member name or email.")
    return [
        person for person in people
        if key in {normalized(value) for value in (person.name, person.username, person.email) if value}
    ]


async def read_members(plane: PlaneClient, project_id: UUID | None, limit: int, cursor: str | None) -> MemberResults:
    path = (
        plane.project_path(project_id) + "project-members-lite/" if project_id is not None
        else plane.workspace_path + "members-lite/"
    )
    page = await plane.list(path, limit, cursor)
    return MemberResults(members=[member_from(item) for item in page["results"]], next_cursor=page["next_cursor"])


async def directory(plane: PlaneClient, project_id: UUID | None) -> list[Member]:
    cursor = None
    seen = set()
    members = {}
    while cursor not in seen:
        seen.add(cursor)
        page = await read_members(plane, project_id, 100, cursor)
        members.update({person.id: person for person in page.members if person.is_active is not False})
        cursor = page.next_cursor
        if cursor is None:
            return list(members.values())
    raise PlaneError("Plane repeated a member directory page.")


async def resolve_project_assignees(plane: PlaneClient, project_id: UUID, assignees: Sequence[str | UUID]) -> list[str]:
    """Resolve unique assignees and validate active project membership before a write."""
    if not assignees:
        return []
    people = await directory(plane, project_id)
    by_id = {member.id: member for member in people}
    viewer_id = None
    resolved = []
    for item in assignees:
        reference = str(item).strip()
        if normalized(reference) == "me":
            if viewer_id is None:
                viewer_id = (await plane.request("GET", "users/me/"))["id"]
            matches = [by_id[viewer_id]] if viewer_id in by_id else []
        else:
            try:
                member_id = str(UUID(reference))
            except ValueError:
                matches = matching_members(people, reference)
            else:
                matches = [by_id[member_id]] if member_id in by_id else []
        if len(matches) > 1:
            raise PlaneError(f"{reference!r} matches multiple project members. Use a user UUID or email.")
        if not matches or (matches[0].role is not None and matches[0].role < 15):
            raise PlaneError(f"{reference!r} is not an assignable member of this Plane project.")
        resolved.append(matches[0].id)
    return list(dict.fromkeys(resolved))


def task_comment(row: Record, reply_count: int | None = None) -> TaskComment:
    html = row.get("comment_html") or ""
    parser = DescriptionText()
    parser.feed(html)
    parser.close()
    actor = row.get("actor") or row.get("created_by")
    if isinstance(actor, dict):
        author = CommentAuthor(id=actor["id"], username=actor.get("display_name") or actor.get("username"))
    else:
        author = CommentAuthor(id=actor) if actor else None
    return TaskComment(
        id=row["id"], comment_text="".join(parser.parts).strip(), comment_html=html, user=author,
        date=row.get("created_at"), parent_id=row.get("parent"), reply_count=reply_count,
    )


def upload_media_type(filename: str, mime_type: str | None) -> tuple[str, str]:
    filename = filename.strip()
    if (
        not filename or filename in {".", ".."} or PureWindowsPath(filename).name != filename
        or any(ord(character) < 32 or ord(character) == 127 for character in filename)
    ):
        raise PlaneError("Supply a filename without a directory or control characters.")
    media_type = (mime_type or mimetypes.guess_type(filename)[0] or "application/octet-stream").lower()
    if not MIME_TYPE.fullmatch(media_type):
        raise PlaneError("Supply a valid file media type.")
    return filename, media_type


def register_tracker_collaboration(
    server: FastMCP, plane: PlaneClient, issue_route: IssueRoute, attachments: WorkItemAttachments
) -> None:
    def check_workspace(workspace_id: str | None) -> None:
        if workspace_id is not None and workspace_id != plane.workspace:
            raise PlaneError("Use the configured Plane workspace slug as workspace_id.")

    @server.tool(annotations=READ)
    async def plane_get_user(workspace_id: str | None = None) -> Viewer:
        """Get the authenticated Plane account and current UTC time. Account-local time and week start are null
        when Plane's public profile provides no timezone or week-start preference.
        """
        check_workspace(workspace_id)
        row = await plane.request("GET", "users/me/")
        now = datetime.now(UTC)
        timezone_name = row.get("timezone")
        local = None
        if timezone_name:
            try:
                local = now.astimezone(ZoneInfo(timezone_name))
            except (ValueError, ZoneInfoNotFoundError):
                timezone_name = None
        return Viewer(
            id=row["id"], username=row.get("username") or row.get("display_name"), email=row.get("email"),
            initials=row.get("initials"), color=row.get("color"), profile_picture=row.get("avatar_url"),
            timezone=timezone_name, week_start_day=row.get("week_start_day"),
            current_time=local.isoformat() if local else None, current_time_utc=now.isoformat(),
            utc_offset=local.isoformat()[-6:] if local else None, day_of_week=local.strftime("%A") if local else None,
        )

    @server.tool(annotations=READ)
    async def plane_get_workspace_hierarchy(
        cursor: str | None = None, limit: HierarchyLimit = 10, max_depth: Literal[0, 1, 2] = 2,
        space_ids: list[UUID] | None = None, workspace_id: str | None = None,
    ) -> HierarchyResults:
        """Browse visible Plane projects and modules with pagination. space_ids takes project UUIDs.
        Depth 0 returns projects. Depth 1 or 2 adds the first page of modules under each project.
        """
        check_workspace(workspace_id)
        data = await plane.request("GET", plane.workspace_path + "projects/", params=paging(limit, cursor))
        projects, next_cursor = records(data)
        project_ids = {str(item) for item in space_ids or []}
        semaphore = asyncio.Semaphore(5)

        async def project_node(item: Record) -> HierarchyNode:
            project_id = str(UUID(item["id"]))
            node = HierarchyNode(id=project_id, name=item["name"], type="project", parentId=plane.workspace)
            if max_depth:
                async with semaphore:
                    module_page = await plane.list(plane.project_path(project_id) + "modules/", 50, None)
                node.children = [
                    HierarchyNode(id=row["id"], name=row["name"], type="module", parentId=project_id)
                    for row in module_page["results"]
                ]
                node.next_cursor = module_page["next_cursor"]
            return node

        children = await asyncio.gather(*(
            project_node(project) for project in projects if not project_ids or project["id"] in project_ids
        ))
        total = len(data) if isinstance(data, list) else data.get("total_results")
        return HierarchyResults(hierarchy=Hierarchy(root=HierarchyNode(
            id=plane.workspace, name=plane.workspace, type="workspace", children=children,
        )), next_cursor=next_cursor, has_more=next_cursor is not None, total_spaces=None if project_ids else total)

    @server.tool(annotations=READ)
    async def plane_get_workspace_members(
        workspace_id: str | None = None, project_id: UUID | None = None, limit: Limit = 100,
        cursor: str | None = None,
    ) -> MemberResults:
        """List Plane workspace members with an admin token, or members of a project with project_id."""
        check_workspace(workspace_id)
        return await read_members(plane, project_id, limit, cursor)

    @server.tool(annotations=READ)
    async def plane_find_member_by_name(
        name_or_email: Text, workspace_id: str | None = None, project_id: UUID | None = None,
    ) -> MemberMatch:
        """Find a visible active member by exact name, display name or email, ignoring case.
        When several members match, member is null and matches contains the candidates.
        """
        check_workspace(workspace_id)
        matches = matching_members(await directory(plane, project_id), name_or_email)
        return MemberMatch(member=matches[0] if len(matches) == 1 else None, matches=matches if len(matches) > 1 else [])

    @server.tool(annotations=READ)
    async def plane_resolve_assignees(
        assignees: list[Text], workspace_id: str | None = None, project_id: UUID | None = None,
    ) -> AssigneeResults:
        """Resolve me, exact names or emails to Plane user UUIDs. UUIDs pass through.
        Unresolved or ambiguous inputs produce null at the same position.
        """
        check_workspace(workspace_id)
        people = None
        viewer = None
        user_ids = []
        messages = []
        for item in assignees:
            try:
                user_ids.append(str(UUID(item.strip())))
                continue
            except ValueError:
                pass
            if normalized(item) == "me":
                if viewer is None:
                    viewer = await plane.request("GET", "users/me/")
                user_ids.append(viewer["id"])
                continue
            if people is None:
                people = await directory(plane, project_id)
            matches = matching_members(people, item)
            user_ids.append(matches[0].id if len(matches) == 1 else None)
            if not matches:
                messages.append(f"No visible member matches {item!r}.")
            elif len(matches) > 1:
                messages.append(f"{item!r} matches multiple users: " + ", ".join(
                    f"{member.name or member.username} ({member.id})" for member in matches
                ))
        return AssigneeResults(userIds=user_ids, message=" ".join(messages) or None)

    async def comment_html(
        text: str, path: str, image_ids: AssetIDs | None, file_ids: AssetIDs | None,
    ) -> str:
        if not text.strip():
            raise PlaneError("Comment cannot be blank.")
        return MARKDOWN.render(text) + await comment_attachment_html(
            attachments, path, image_ids or [], file_ids or [],
        )

    @server.tool(annotations=CREATE)
    async def plane_create_comment(
        comment_text: CommentText, entity_type: Literal["task", "list", "view"] = "task",
        entity_id: Text | None = None, reply_to_id: UUID | None = None, notify_all: bool = False,
        assignee: int | str | None = None, workspace_id: str | None = None, project_id: UUID | None = None,
        image_attachment_ids: AssetIDs | None = None, file_attachment_ids: AssetIDs | None = None,
    ) -> TaskComment:
        """Create a Markdown comment on a Plane work item, with optional confirmed attachment IDs.
        Public API v1.4.3 creates top-level work item comments. It lacks reply creation and comment assignment.
        """
        check_workspace(workspace_id)
        if entity_type != "task" or reply_to_id is not None:
            raise PlaneError("The Plane public API creates top-level comments on work items.")
        if notify_all or assignee is not None:
            raise PlaneError("The Plane public API has no notify_all or assignee options for comments.")
        if entity_id is None:
            raise PlaneError("Supply the Plane work item in entity_id.")
        path = await issue_route(entity_id, project_id)
        body = await comment_html(comment_text, path, image_attachment_ids, file_attachment_ids)
        return task_comment(await plane.request("POST", path + "comments/", data={"comment_html": body}))

    @server.tool(annotations=CREATE)
    async def plane_create_task_comment(
        task_id: Text, comment_text: CommentText, notify_all: bool = False, assignee: int | str | None = None,
        workspace_id: str | None = None, project_id: UUID | None = None,
    ) -> TaskComment:
        """Post a Markdown comment on a Plane work item. This is the task-specific alias for plane_create_comment."""
        return await plane_create_comment(
            comment_text, entity_id=task_id, notify_all=notify_all, assignee=assignee,
            workspace_id=workspace_id, project_id=project_id,
        )

    async def comments_page(
        task_id: str, project_id: UUID | None, cursor: str | None, limit: int, parent: str | None,
    ) -> CommentResults:
        path = await issue_route(task_id, project_id)
        page = await plane.list(path + "comments/", limit, cursor)
        countable = cursor is None and page["next_cursor"] is None
        counts = Counter(row.get("parent") for row in page["results"]) if countable else None
        comments = [
            task_comment(row, counts[row["id"]] if counts is not None else row.get("reply_count"))
            for row in page["results"] if row.get("parent") == parent
        ]
        return CommentResults(comments=comments, count=len(comments), next_cursor=page["next_cursor"])

    @server.tool(annotations=READ)
    async def plane_get_task_comments(
        task_id: Text, start: int | str | None = None, start_id: str | None = None, workspace_id: str | None = None,
        project_id: UUID | None = None, cursor: str | None = None, limit: Limit = 25,
    ) -> CommentResults:
        """Get top-level work item comments. Follow next_cursor even if the current page has no top-level comments.
        Reply counts are null when the public API page cannot establish a total. Use cursor for pagination.
        """
        check_workspace(workspace_id)
        if start is not None or start_id is not None:
            raise PlaneError("Plane paginates comments by cursor, so pass the previous next_cursor.")
        return await comments_page(task_id, project_id, cursor, limit, None)

    @server.tool(annotations=READ)
    async def plane_get_threaded_comments(
        comment_id: UUID, task_id: Text, start: int | str | None = None, start_id: str | None = None,
        workspace_id: str | None = None, project_id: UUID | None = None, cursor: str | None = None,
    ) -> CommentResults:
        """Read persisted replies for a parent comment on a Plane work item. Follow next_cursor across all pages."""
        check_workspace(workspace_id)
        if start is not None or start_id is not None:
            raise PlaneError("Plane paginates comments by cursor, so pass the previous next_cursor.")
        return await comments_page(task_id, project_id, cursor, 25, str(comment_id))

    async def own_comment(path: str, comment_id: UUID) -> tuple[str, Record]:
        comment_path = f"{path}comments/{comment_id}/"
        viewer, comment = await asyncio.gather(plane.request("GET", "users/me/"), plane.request("GET", comment_path))
        if not viewer.get("id") or (comment.get("actor") or comment.get("created_by")) != viewer["id"]:
            raise PlaneError("Only the API token owner's comments can be changed.")
        return comment_path, comment

    @server.tool(annotations=UPDATE)
    async def plane_update_comment(
        comment_id: UUID, task_id: Text, comment_text: CommentText | None = None, resolved: bool | None = None,
        assignee: int | str | None = None, workspace_id: str | None = None, project_id: UUID | None = None,
        image_attachment_ids: AssetIDs | None = None, file_attachment_ids: AssetIDs | None = None,
    ) -> TaskComment:
        """Replace the full text of your own work item comment in Markdown within 24 hours.
        Supply confirmed attachment IDs to retain or insert attachments. Plane lacks assigned or resolved comments.
        """
        check_workspace(workspace_id)
        if resolved is not None or assignee is not None:
            raise PlaneError("The Plane public API has no resolved or assignee fields for comments.")
        if comment_text is None or not comment_text.strip():
            raise PlaneError("Supply the full new comment text.")
        path = await issue_route(task_id, project_id)
        comment_path, comment = await own_comment(path, comment_id)
        try:
            age = datetime.now(UTC) - datetime.fromisoformat(comment["created_at"])
        except (KeyError, TypeError, ValueError):
            raise PlaneError("Plane did not return a usable creation time for this comment.") from None
        if not timedelta(0) <= age <= timedelta(hours=24):
            raise PlaneError("Edit comments within 24 hours of their creation.")
        body = await comment_html(comment_text, path, image_attachment_ids, file_attachment_ids)
        return task_comment(await plane.request("PATCH", comment_path, data={"comment_html": body}))

    @server.tool(annotations=UPDATE)
    async def plane_delete_comment(
        comment_id: UUID, task_id: Text, workspace_id: str | None = None, project_id: UUID | None = None,
    ) -> DeletedComment:
        """Permanently delete your own Plane work item comment and any replies beneath it."""
        check_workspace(workspace_id)
        path, _ = await own_comment(await issue_route(task_id, project_id), comment_id)
        await plane.request("DELETE", path)
        return DeletedComment(id=str(comment_id))

    @server.tool(annotations=CREATE)
    async def plane_attach_task_file(
        task_id: Text, file_name: Filename | None = None,
        file_data: Annotated[str, Field(min_length=4, max_length=MAX_BASE64_LENGTH)] | None = None,
        file_url: str | None = None, auth_header: str | None = None, workspace_id: str | None = None,
        project_id: UUID | None = None, mime_type: str | None = None,
    ) -> TaskAttachment:
        """Attach user-selected base64 file bytes to a Plane work item. Supply file_name and file_data,
        or use plane_request_attachment_upload for a signed local file upload.
        """
        check_workspace(workspace_id)
        if file_url is not None or auth_header is not None:
            raise PlaneError("Select a local file or supply its bytes. This tool does not fetch external URLs.")
        if file_name is None or file_data is None:
            raise PlaneError("Supply file_name and file_data for the attachment.")
        asset = await attachments.upload(await issue_route(task_id, project_id), file_name, file_data, mime_type)
        return TaskAttachment(id=asset.id, title=asset.name, mimetype=asset.mime_type, size=asset.size, url=asset.url)

    @server.tool(annotations=CREATE)
    async def plane_request_attachment_upload(
        task_id: Text | None = None, channel_id: str | None = None, parent_message_id: str | None = None,
        file_name: Filename | None = None, workspace_id: str | None = None, project_id: UUID | None = None,
        mime_type: str | None = None, size: Annotated[int, Field(gt=0, strict=True)] | None = None,
    ) -> UploadTicket:
        """Prepare a signed multipart upload for a Plane work item. Pass task_id, file_name and size in bytes.
        Submit fields and the file to upload_url without the Plane token. After storage succeeds, call
        the returned workspace-relative confirm_endpoint with confirm_method and confirm_body.
        """
        check_workspace(workspace_id)
        if channel_id is not None or parent_message_id is not None:
            raise PlaneError("Plane attachment tickets are scoped to a work item.")
        if task_id is None or file_name is None or size is None:
            raise PlaneError("Supply task_id, file_name and the file size in bytes.")
        name, media_type = upload_media_type(file_name, mime_type)
        path = await issue_route(task_id, project_id)
        result = await plane.request(
            "POST", path + "attachments/", data={"name": name, "type": media_type, "size": size},
        )
        try:
            asset_id = str(UUID(result["asset_id"]))
            upload = result["upload_data"]
            fields = upload["fields"]
            upload_url = upload["url"]
            if not isinstance(upload_url, str) or not upload_url:
                raise ValueError
            if not isinstance(fields, dict) or not all(
                isinstance(key, str) and isinstance(value, str) and key.lower() != "file" for key, value in fields.items()
            ):
                raise ValueError
            url = attachments.trusted_url(upload_url)
        except (KeyError, TypeError, ValueError) as error:
            if isinstance(error, PlaneError):
                raise
            raise PlaneError("Plane did not return a valid signed upload.") from None
        endpoint = f"{path}attachments/{asset_id}/".removeprefix(plane.workspace_path)
        return UploadTicket(attachment_id=asset_id, upload_url=url, fields=fields, confirm_endpoint=endpoint)

    @server.tool(annotations=READ)
    async def plane_download_task_attachment(
        task_id: Text, attachment_id: UUID, workspace_id: str | None = None, project_id: UUID | None = None,
    ) -> TaskAttachment:
        """Get a fresh signed URL for an uploaded attachment confirmed to belong to the specified Plane work item."""
        check_workspace(workspace_id)
        path = await issue_route(task_id, project_id)
        asset = next((item for item in await attachments.list(path) if item.id == str(attachment_id)), None)
        if asset is None:
            raise PlaneError("This work item has no uploaded attachment with that ID.")
        url = attachments.trusted_url(await plane.attachment_location(f"{path}attachments/{attachment_id}/"))
        return TaskAttachment(id=asset.id, title=asset.name, mimetype=asset.mime_type, size=asset.size, url=url)
