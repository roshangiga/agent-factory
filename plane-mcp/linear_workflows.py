"""Linear-style Plane work item filters, fields and MCP resources."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable
from hashlib import sha256
from html.parser import HTMLParser
from typing import Annotated, Literal
from uuid import UUID

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from native_search import (
    NATIVE_SEARCH_LIMIT,
    native_window_fingerprint,
    native_work_item_search,
)
from plane_api import WORK_ITEM_IDENTIFIER, PlaneClient, PlaneError, Record
from tool_models import Page, Project, User, WorkItem

Limit = Annotated[int, Field(ge=1, le=100)]
Text = Annotated[str, Field(min_length=1)]
Priority = Literal["none", "urgent", "high", "medium", "low"] | Annotated[int, Field(strict=True, ge=0, le=4)]
IssuePage = Callable[[UUID | None, int, str | None], Awaitable[Record]]
IssueReader = Callable[[str, UUID | None], Awaitable[WorkItem]]
Matches = Callable[[WorkItem], Awaitable[bool]]
READ = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)
SCAN_PAGE_SIZE = 100
MAX_SCAN_PAGES = 10
NATIVE_HYDRATION_BATCH = 8


class DescriptionText(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, text: str) -> None:
        self.parts.append(text)

    def handle_starttag(self, tag: str, attributes: list[tuple[str, str | None]]) -> None:
        if tag in {"br", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li", "p", "pre", "td"}:
            self.parts.append(" ")


def normalized(value: str) -> str:
    return " ".join(value.casefold().split())


def priority_name(priority: Priority | None) -> str | None:
    if isinstance(priority, int):
        return ("none", "urgent", "high", "medium", "low")[priority]
    return priority


async def names_for(plane: PlaneClient, project: UUID, resource: str) -> dict[str, str]:
    names = {}
    cursor = None
    seen = set()
    while cursor not in seen:
        seen.add(cursor)
        page = await plane.list(plane.project_path(project) + resource, 100, cursor)
        names.update({row["id"]: normalized(row["name"]) for row in page["results"] if row.get("name")})
        cursor = page["next_cursor"]
        if cursor is None:
            return names
    raise PlaneError("Plane repeated a metadata page cursor.")


async def resolve_status(
    plane: PlaneClient, project_id: UUID, status: str | None, status_id: UUID | None
) -> str | None:
    if status is None:
        return str(status_id) if status_id is not None else None

    name = normalized(status)
    if not name:
        raise PlaneError("Status name cannot be blank.")
    states = await names_for(plane, project_id, "states/")
    matches = [state_id for state_id, state_name in states.items() if state_name == name]
    if not matches:
        raise PlaneError("No status has that name in the Plane project.")
    if len(matches) > 1:
        raise PlaneError("Multiple statuses have that name in the Plane project. Use status_id alone.")
    if status_id is not None and matches[0] != str(status_id):
        raise PlaneError("Status name and status_id refer to different Plane states.")
    return matches[0]


def search_text_matches(item: WorkItem, query: str) -> bool:
    if query in normalized(item.name or ""):
        return True
    description = DescriptionText()
    description.feed(item.description_html or "")
    description.close()
    return query in normalized("".join(description.parts))


async def filtered_page(
    list_work_items: IssuePage,
    project_id: UUID | None,
    limit: int,
    cursor: str | None,
    matches: Matches,
) -> Page[WorkItem]:
    source_cursor = None
    offset = 0
    if cursor:
        prefix, _, remainder = cursor.partition("/")
        offset_text, separator, source_cursor = remainder.partition("/")
        if prefix != "filtered" or not separator or not offset_text.isascii() or not offset_text.isdecimal():
            raise PlaneError("Use a cursor returned by this filtered work item tool.")
        if len(offset_text) > 2 or int(offset_text) >= SCAN_PAGE_SIZE:
            raise PlaneError("Use a cursor returned by this filtered work item tool.")
        offset = int(offset_text)
        source_cursor = source_cursor or None

    results: list[WorkItem] = []
    seen = set()
    for _ in range(MAX_SCAN_PAGES):
        if source_cursor in seen:
            raise PlaneError("Plane repeated a work item page cursor.")
        seen.add(source_cursor)
        page = await list_work_items(project_id, SCAN_PAGE_SIZE, source_cursor)
        items = page["results"]
        next_cursor = page["next_cursor"]
        for index, record in enumerate(items[offset:], start=offset):
            item = WorkItem.model_validate(record)
            if await matches(item):
                results.append(item)
            if len(results) == limit:
                continuation = f"filtered/{index + 1}/{source_cursor or ''}" if index + 1 < len(items) else None
                if continuation is None and next_cursor:
                    continuation = f"filtered/0/{next_cursor}"
                return Page[WorkItem](results=results, next_cursor=continuation)
        if next_cursor is None:
            return Page[WorkItem](results=results, next_cursor=None)
        source_cursor = next_cursor
        offset = 0
    return Page[WorkItem](results=results, next_cursor=f"filtered/0/{source_cursor}")


async def filtered_native_page(
    plane: PlaneClient, get_issue: IssueReader, query: str, project_id: UUID | None, limit: int,
    cursor: str | None, matches: Matches, filter_values: tuple,
) -> Page[WorkItem]:
    scope = json.dumps((plane.workspace, query, str(project_id), filter_values), separators=(",", ":"))
    signature = sha256(scope.encode()).hexdigest()[:20]
    position = 0
    previous_window = None
    exact_key = bool(WORK_ITEM_IDENTIFIER.fullmatch(query))
    if cursor is not None:
        parts = cursor.split("/")
        if exact_key or len(parts) != 4 or parts[:2] != ["native", signature]:
            raise PlaneError("Use a native search cursor returned with the same query and filters.")
        token, previous_window = parts[2:]
        if not 1 <= len(token) <= 2 or not token.isascii() or not token.isdecimal() or not 0 < int(token) < NATIVE_SEARCH_LIMIT:
            raise PlaneError("Use a native search cursor returned with the same query and filters.")
        position = int(token)

    candidates = (await native_work_item_search(
        plane, query, project_id=project_id, limit=NATIVE_SEARCH_LIMIT, exact_key=True,
    )).results
    if exact_key:
        return Page[WorkItem](results=[item for item in candidates if await matches(item)], next_cursor=None)
    window = native_window_fingerprint(candidates)
    if previous_window is not None and previous_window != window:
        raise PlaneError("Plane's search results changed. Restart the search to get a new page.")
    scan_end = min(len(candidates), position + max(limit, 25))
    results = []

    async def hydrate(candidate: WorkItem) -> WorkItem | None:
        candidate_project = UUID(candidate.project_id or "")
        try:
            issue = await get_issue(candidate.id, candidate_project)
        except PlaneError as error:
            if error.status_code in {403, 404}:
                return None
            raise
        actual_project = issue.project or issue.project_id
        if issue.id != candidate.id or (actual_project and actual_project != candidate.project_id):
            raise PlaneError("Plane returned a different work item for a search result.")
        if not actual_project:
            return issue.model_copy(update={"project_id": candidate.project_id})
        return issue

    while position < scan_end and len(results) < limit:
        batch_size = min(NATIVE_HYDRATION_BATCH, limit - len(results), scan_end - position)
        batch = await asyncio.gather(*(hydrate(candidate) for candidate in candidates[position:position + batch_size]))
        for issue in batch:
            if issue is not None and await matches(issue):
                results.append(issue)
        position += batch_size
    next_cursor = f"native/{signature}/{position}/{window}" if position < len(candidates) else None
    return Page[WorkItem](results=results, next_cursor=next_cursor)


def register_linear_workflows(
    server: FastMCP,
    plane: PlaneClient,
    list_work_items: IssuePage,
    get_issue: IssueReader,
) -> None:
    async def read_viewer() -> User:
        return User.model_validate(await plane.request("GET", "users/me/"))

    @server.tool(annotations=READ)
    async def search_issues(
        query: str | None = None,
        project_id: UUID | None = None,
        status: Text | None = None,
        assignee_id: UUID | None = None,
        labels: list[Text] | None = None,
        priority: Priority | None = None,
        estimate_point_id: UUID | None = None,
        include_archived: bool = False,
        limit: Limit = 10,
        cursor: str | None = None,
        description_search: bool = False,
    ) -> Page[WorkItem]:
        """Search visible work items by title, project prefix or work item key with optional field filters.

        Native text search filters the first 100 indexed candidates. Its continuation re-reads that
        bounded result set and can return an empty page with a cursor. Use description_search to scan
        title and description text explicitly. Omit the query to browse by field filters.

        Status and labels accept names or UUIDs. A work item can match any supplied label.
        Priority accepts Plane names or numbers from 0 (none) to 4 (low). The public API on
        Community 1.4.3 excludes archived work items. Follow next_cursor with the same filters.
        """
        if include_archived:
            raise PlaneError("Plane Community 1.4.3 does not expose archived work items in its public API.")
        native_query = query.strip() if query is not None else ""
        query_text = normalized(native_query) if description_search else None
        status_key = normalized(status) if status is not None else None
        label_keys = {normalized(label) for label in labels or []}
        if status_key == "" or "" in label_keys:
            raise PlaneError("Status and label names cannot be blank.")
        if query is not None and not native_query and not any((status, assignee_id, labels, priority is not None, estimate_point_id)):
            raise PlaneError("Enter a search query or use a field filter.")
        assignee_key = str(assignee_id) if assignee_id else None
        estimate_key = str(estimate_point_id) if estimate_point_id else None
        priority_key = priority_name(priority)
        states: dict[UUID, dict[str, str]] = {}
        project_labels: dict[UUID, dict[str, str]] = {}

        async def matches(item: WorkItem) -> bool:
            if assignee_key and assignee_key not in (item.assignees or []):
                return False
            if priority_key and item.priority != priority_key:
                return False
            if estimate_key and getattr(item, "estimate_point", None) != estimate_key:
                return False
            if query_text and not search_text_matches(item, query_text):
                return False
            if status_key and not item.state:
                return False
            if label_keys and not item.labels:
                return False
            status_matches = not status_key or status_key == item.state
            labels_match = not label_keys or bool(label_keys.intersection(item.labels or []))
            if status_matches and labels_match:
                return True
            try:
                project = project_id or UUID(item.project or item.project_id or "")
            except ValueError:
                raise PlaneError("Plane did not return a project UUID for a work item.") from None
            if not status_matches:
                if project not in states:
                    states[project] = await names_for(plane, project, "states/")
                if status_key != states[project].get(item.state or ""):
                    return False
            if not labels_match:
                if project not in project_labels:
                    project_labels[project] = await names_for(plane, project, "labels/")
                return any(project_labels[project].get(label) in label_keys for label in item.labels or [])
            return True

        if native_query and not description_search:
            return await filtered_native_page(
                plane, get_issue, native_query, project_id, limit, cursor, matches,
                (status_key, assignee_key, sorted(label_keys), priority_key, estimate_key),
            )
        return await filtered_page(list_work_items, project_id, limit, cursor, matches)

    @server.tool(annotations=READ)
    async def get_user_issues(
        user_id: UUID | None = None,
        project_id: UUID | None = None,
        include_archived: bool = False,
        limit: Limit = 50,
        cursor: str | None = None,
    ) -> Page[WorkItem]:
        """List work items assigned to any visible Plane user. Omit user_id for the API token owner.

        Supply project_id to scope the results. Keep user and project the same when following next_cursor.
        """
        if include_archived:
            raise PlaneError("Plane Community 1.4.3 does not expose archived work items in its public API.")
        assignee = str(user_id) if user_id else (await read_viewer()).id

        async def matches(item: WorkItem) -> bool:
            return assignee in (item.assignees or [])

        return await filtered_page(list_work_items, project_id, limit, cursor, matches)

    async def issue_details(issue_id: str, project_id: UUID | None) -> Record:
        issue = await get_issue(issue_id, project_id)
        try:
            project = project_id or UUID(issue.project or issue.project_id or "")
            key = UUID(issue.id)
        except ValueError:
            raise PlaneError("Plane did not return work item and project UUIDs.") from None
        path = plane.project_path(project) + f"work-items/{key}/"
        comments, activity = await asyncio.gather(
            plane.list(path + "comments/", 25, None),
            plane.list(path + "activities/", 25, None),
        )
        return {"issue": issue.model_dump(mode="json"), "comments": comments, "activity": activity}

    @server.resource("plane-issue:///{issue_id}", mime_type="application/json")
    async def work_item_by_identifier(issue_id: str) -> Record:
        """Read a work item by identifier, with the first page of comments and activity."""
        return await issue_details(issue_id, None)

    @server.resource("plane-issue:///{project_id}/{issue_id}", mime_type="application/json")
    async def work_item_by_uuid(project_id: str, issue_id: str) -> Record:
        """Read a work item by project and work item UUID, with its comments and activity."""
        return await issue_details(str(UUID(issue_id)), UUID(project_id))

    @server.resource("plane-project:///{project_id}/work-items", mime_type="application/json")
    async def project_work_items(project_id: str) -> Record:
        """Read a Plane project and the first page of its work items."""
        project_uuid = UUID(project_id)
        project, items = await asyncio.gather(
            plane.request("GET", plane.project_path(project_uuid)),
            list_work_items(project_uuid, 25, None),
        )
        return {"project": Project.model_validate(project).model_dump(mode="json"), **items}

    @server.resource("plane-user:///{user_id}/assigned", mime_type="application/json")
    async def user_work_items(user_id: str) -> Page[WorkItem]:
        """Read the first page of work items assigned to a visible Plane user."""
        return await get_user_issues(user_id=UUID(user_id))

    @server.resource("plane-workspace://current", mime_type="application/json")
    async def workspace_context() -> Record:
        """Read the configured workspace and its first page of visible projects."""
        projects = await plane.list(plane.workspace_path + "projects/", 25, None)
        return {
            "slug": plane.workspace,
            "url": f"{plane.web_base}/{plane.workspace}/",
            "projects": projects,
        }

    @server.resource("plane-viewer://current", mime_type="application/json")
    async def viewer_context() -> User:
        """Read the Plane account that owns the current API token."""
        return await read_viewer()
