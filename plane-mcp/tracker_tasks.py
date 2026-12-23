"""ClickUp-shaped task tools for Plane Community, with MCP Apps result metadata."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, date, datetime
from hashlib import sha256
from typing import Annotated, Literal
from uuid import UUID

from mcp.types import CallToolResult, TextContent, ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field

from linear_workflows import DescriptionText, filtered_page, normalized
from native_search import (
    NATIVE_SEARCH_LIMIT,
    native_window_fingerprint,
    native_work_item_search,
)
from plane_api import WORK_ITEM_IDENTIFIER, PlaneError
from tool_models import Page, WorkItem
from tracker_collaboration import resolve_project_assignees

READ = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)
CREATE = ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False)
UPDATE = ToolAnnotations(readOnlyHint=False, destructiveHint=True, openWorldHint=False)
TaskId = Annotated[
    str,
    Field(min_length=1, description="Plane task key, URL, or UUID with project_id."),
]
Text = Annotated[str, Field(min_length=1)]
Priority = Literal["urgent", "high", "normal", "low", "none"]
FieldName = Literal[
    "custom_id",
    "status",
    "priority",
    "assignees",
    "tags",
    "due_date",
    "date_updated",
    "date_closed",
    "list",
]
FILTER_WIDGET_URI = "ui://myt-plane/filtered-tasks-v2.html"
SEARCH_DETAILS_PER_CALL = 12
Section = Literal[
    "description", "attachments", "dependencies", "linked_tasks", "subtasks"
]


class Location(BaseModel):
    model_config = ConfigDict(extra="forbid")
    subcategories: list[UUID] = Field(
        default_factory=list, description="Plane project IDs used as lists."
    )


class SearchFilters(BaseModel):
    model_config = ConfigDict(extra="forbid")
    location: Location | None = None
    assignees: list[str] = Field(default_factory=list)
    creators: list[UUID] = Field(default_factory=list)
    task_statuses: list[str] = Field(default_factory=list)
    asset_types: list[Literal["task"]] | None = None
    created_date_from: date | None = None
    created_date_to: date | None = None
    due_date_from: date | None = None
    due_date_to: date | None = None


class TaskResult(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: str
    name: str
    url: str
    project_id: str


class TableResult(BaseModel):
    tasks: list[dict]
    count: int
    page: int
    has_more: bool
    next_page: int | None
    next_cursor: str | None


class SearchResult(BaseModel):
    overview: str
    results: list[dict]
    next_cursor: str | None


def workspace_check(plane, workspace_id):
    if workspace_id is not None and workspace_id != plane.workspace:
        raise PlaneError(
            "workspace_id must match the workspace slug configured on this server."
        )


async def pages(plane, path):
    cursor = None
    seen = set()
    while cursor not in seen:
        seen.add(cursor)
        result = await plane.list(path, 100, cursor)
        yield result["results"]
        cursor = result["next_cursor"]
        if cursor is None:
            return
    raise PlaneError("Plane repeated a page cursor.")


async def directory(plane, project):
    root = plane.project_path(project)

    async def index(resource):
        return {
            r["id"]: r async for batch in pages(plane, root + resource) for r in batch
        }

    project_info, states, members, labels = await asyncio.gather(
        plane.request("GET", root),
        index("states/"),
        index("project-members-lite/"),
        index("labels/"),
    )
    if not isinstance(project_info, dict) or project_info.get("id") != str(project):
        raise PlaneError("Plane did not return the requested project metadata.")
    return project_info, states, members, labels


def user_info(uid, members):
    row = members.get(uid, {})
    return {
        k: v
        for k, v in {
            "id": uid,
            "username": row.get("display_name") or row.get("first_name"),
            "email": row.get("email"),
        }.items()
        if v
    }


def timestamp(value):
    if not value:
        return None
    try:
        instant = datetime.fromisoformat(value)
        if instant.tzinfo is None:
            instant = instant.replace(tzinfo=UTC)
        return str(int(instant.timestamp() * 1000))
    except (TypeError, ValueError, OverflowError):
        return None


def task_ref(plane, project_id, issue_id):
    return {
        "id": issue_id,
        "project_id": project_id,
        "url": f"{plane.web_base}/{plane.workspace}/projects/{project_id}/issues/{issue_id}/",
    }


def native_record(item, project):
    return {
        **item.model_dump(mode="json"),
        "project": project["id"],
        "list_name": project.get("name"),
    }


def task_record(plane, item, info):
    project, states, members, labels = info
    status = states.get(item.state, {})
    priority = "normal" if item.priority == "medium" else item.priority
    key = (
        f"{project['identifier']}-{item.sequence_id}"
        if project.get("identifier") and item.sequence_id
        else None
    )
    creator = getattr(item, "created_by", None)
    return dict(
        **task_ref(plane, project["id"], item.id),
        custom_id=key,
        name=item.name or "",
        status=status.get("name"),
        status_color=status.get("color"),
        priority={"priority": priority} if priority and priority != "none" else None,
        creator=user_info(creator, members) if creator else None,
        assignees=[user_info(uid, members) for uid in item.assignees or []],
        tags=[
            {"id": uid, "name": labels.get(uid, {}).get("name")}
            for uid in item.labels or []
        ],
        list={"id": project["id"], "name": project.get("name")},
        parent=item.parent,
        due_date=timestamp(item.target_date),
        start_date=timestamp(getattr(item, "start_date", None)),
        date_created=timestamp(getattr(item, "created_at", None)),
        date_updated=timestamp(getattr(item, "updated_at", None)),
        date_closed=timestamp(item.completed_at),
    )


def app_result(
    plane,
    mode,
    kind,
    result,
    *,
    issue=None,
    rows=(),
    project=None,
    continuation=None,
    search_arguments=None,
):
    view = {
        "kind": kind,
        "issue": issue,
        "results": list(rows),
        "project_id": str(project) if project else None,
        "can_write": mode == "write",
        "workspace_url": f"{plane.web_base}/{plane.workspace}/",
        "next_cursor": result.get("next_cursor"),
        "continuation": continuation,
    }
    if search_arguments is not None:
        view["search_arguments"] = search_arguments
    return CallToolResult(
        content=[TextContent(type="text", text=json.dumps(result, ensure_ascii=False))],
        structuredContent=result,
        _meta={"planeView": view},
    )


def date_match(value, lo, hi):
    if lo is None and hi is None:
        return True
    if not value:
        return False
    try:
        d = date.fromisoformat(value[:10])
    except (TypeError, ValueError):
        return False
    return (lo is None or d >= lo) and (hi is None or d <= hi)


def resolve_named_id(text, entries, field):
    key = normalized(text)
    if key in entries:
        return key
    matches = [
        entry_id
        for entry_id, entry in entries.items()
        if key == normalized(entry.get("name") or "")
    ]
    if key and len(matches) == 1:
        return matches[0]
    if key and matches:
        raise PlaneError(f"Multiple project {field}s match that name. Use the UUID.")
    raise PlaneError(f"Use the name or UUID of an existing project {field}.")


async def search_hit_detail(plane, hit):
    path = plane.project_path(hit.project_id) + f"work-items/{hit.id}/"
    try:
        raw = await plane.request("GET", path)
    except PlaneError as exc:
        if exc.status_code in (403, 404):
            return None
        raise
    if (
        not isinstance(raw, dict)
        or raw.get("id") != hit.id
        or any(
            raw.get(key) is not None and raw[key] != hit.project_id
            for key in ("project", "project_id")
        )
    ):
        raise PlaneError(
            "Plane returned task detail inconsistent with the search result."
        )
    return WorkItem.model_validate({**raw, "project": hit.project_id})


async def native_search_page(plane, query, projects, limit, cursor, arguments, matches):
    # The public endpoint has no cursor. Continue only within the returned candidates.
    scopes = projects or (None,)
    request_key = sha256(json.dumps(arguments, sort_keys=True).encode()).hexdigest()[
        :20
    ]
    scope_index = offset = 0
    previous_window = ""
    if cursor:
        parts = cursor.split("/")
        try:
            prefix, fingerprint, index_text, offset_text, previous_window = parts
            scope_index, offset = int(index_text), int(offset_text)
        except ValueError:
            raise PlaneError("Use a cursor returned by this keyword search.") from None
        if (
            prefix != "native"
            or fingerprint != request_key
            or not 0 <= scope_index < len(scopes)
            or not 0 <= offset < NATIVE_SEARCH_LIMIT
            or (offset == 0) != (previous_window == "")
        ):
            raise PlaneError(
                "Use a cursor returned with the same keywords, filters and count."
            )

    scope = scopes[scope_index]
    page = await native_work_item_search(
        plane,
        query,
        project_id=UUID(scope) if scope else None,
        limit=NATIVE_SEARCH_LIMIT,
        exact_key=True,
    )
    window = native_window_fingerprint(page.results)
    if previous_window and previous_window != window:
        raise PlaneError(
            "Plane's search results changed. Restart the search to get a new page."
        )
    if offset > len(page.results):
        raise PlaneError("Invalid position in the search results.")

    qualified_key = WORK_ITEM_IDENTIFIER.fullmatch(query)
    results = []
    reads = 0
    while (
        offset < len(page.results)
        and len(results) < limit
        and reads < SEARCH_DETAILS_PER_CALL
    ):
        hit = page.results[offset]
        offset += 1
        reads += 1
        item = hit if qualified_key else await search_hit_detail(plane, hit)
        if item is not None and await matches(item):
            results.append(item)

    continuation = None
    if offset < len(page.results):
        continuation = f"native/{request_key}/{scope_index}/{offset}/{window}"
    elif scope_index + 1 < len(scopes) and not (qualified_key and page.results):
        continuation = f"native/{request_key}/{scope_index + 1}/0/"
    return Page[WorkItem](results=results, next_cursor=continuation), len(
        page.results
    ) == NATIVE_SEARCH_LIMIT


def register_task_widgets(
    server, plane, mode, uri, issue_route, list_work_items, formatted_html, attachments
):
    ui = {"ui": {"resourceUri": uri}}

    @server.tool(annotations=READ, meta=ui)
    async def plane_get_task(
        task_id: TaskId,
        include: list[Section] | None = None,
        expand_statuses: bool = False,
        workspace_id: str | None = None,
        project_id: UUID | None = None,
    ) -> Annotated[CallToolResult, TaskResult]:
        """Retrieve a Plane task by ID or custom key. Return its core fields, list, status, tags and assignees.
        Use include for the description, files, relations or subtasks. Use expand_statuses for valid project states."""
        workspace_check(plane, workspace_id)
        path = await issue_route(task_id, project_id)
        project = UUID(path.split("/")[-4])
        item = WorkItem.model_validate(await plane.request("GET", path))
        info = await directory(plane, project)
        out = task_record(plane, item, info)
        native = native_record(item, info[0])
        sections = set(include or ())
        if "description" in sections:
            parser = DescriptionText()
            parser.feed(item.description_html or "")
            parser.close()
            out["description"] = "".join(parser.parts).strip()
            out["description_html"] = item.description_html
        if expand_statuses:
            out["available_statuses"] = list(info[1].values())
        if "attachments" in sections:
            images = await attachments.list(path)
            out["attachments"] = [
                {"id": a.id, "title": a.name, "mimetype": a.mime_type, "size": a.size}
                for a in images
            ]
            out["attachments_count"] = len(images)
        if sections & {"dependencies", "linked_tasks"}:
            relations = await plane.request("GET", path + "relations/")

            def refs(kind):
                return [
                    {**row, **task_ref(plane, row["project_id"], row["issue_id"])}
                    for row in relations.get(kind, [])
                ]

            if "dependencies" in sections:
                out["dependencies"] = {
                    kind: refs(kind) for kind in ("blocking", "blocked_by")
                }
                out["dependencies_count"] = sum(map(len, out["dependencies"].values()))
            if "linked_tasks" in sections:
                out["linked_tasks"] = refs("relates_to")
                out["linked_tasks_count"] = len(out["linked_tasks"])
        if "subtasks" in sections:
            children = [
                row
                async for batch in pages(
                    plane, plane.project_path(project) + "work-items/"
                )
                for row in batch
                if row.get("parent") == item.id
            ]
            out["subtasks"] = [
                {**task_ref(plane, str(project), child["id"]), "name": child["name"]}
                for child in children
            ]
            out["subtasks_count"] = len(children)
            native["subtasks"] = [
                {**child, "project": str(project)} for child in out["subtasks"]
            ]
        return app_result(plane, mode, "task", out, issue=native, project=project)

    async def write_task(
        path,
        method,
        project,
        name,
        description,
        status,
        priority,
        due,
        start,
        parent,
        assignees,
        tags,
    ):
        if all(
            value is None
            for value in (
                name,
                description,
                status,
                priority,
                due,
                start,
                parent,
                assignees,
                tags,
            )
        ):
            raise PlaneError("Supply at least one field to update.")
        body = {}
        if name is not None:
            if not name.strip():
                raise PlaneError("Task name cannot be blank.")
            body["name"] = name
        if description is not None:
            body["description_html"] = formatted_html(description, "markdown")
        if priority is not None:
            body["priority"] = "medium" if priority == "normal" else priority
        for field, value in (("target_date", due), ("start_date", start)):
            if value is not None:
                if isinstance(value, str) and value.strip().lower() == "none":
                    body[field] = None
                    continue
                try:
                    parsed = date.fromisoformat(str(value))
                    if isinstance(value, str) and str(parsed) != value:
                        raise ValueError
                except ValueError:
                    raise PlaneError(
                        "Use YYYY-MM-DD for task dates, or 'none' to clear a date."
                    ) from None
                body[field] = parsed.isoformat()
        date_fields = {"start_date", "target_date"}
        projected_dates = body
        if (
            method == "PATCH"
            and date_fields - body.keys()
            and any(body.get(field) for field in date_fields)
        ):
            current = await plane.request("GET", path)
            projected_dates = {
                "start_date": current.get("start_date"),
                "target_date": current.get("target_date"),
                **body,
            }
        start_date = projected_dates.get("start_date")
        due_date = projected_dates.get("target_date")
        if start_date and due_date and start_date > due_date:
            raise PlaneError("Start date must be on or before the due date.")
        if parent is not None:
            parent_path = await issue_route(parent, project)
            body["parent"] = parent_path.split("/")[-2]
            if method == "PATCH":
                visited = {path}
                while parent_path not in visited:
                    visited.add(parent_path)
                    ancestor = (await plane.request("GET", parent_path)).get("parent")
                    if not ancestor:
                        break
                    parent_path = await issue_route(str(ancestor), project)
                else:
                    raise PlaneError("That parent would create a task hierarchy cycle.")
        # All metadata is resolved before mutation. Return only what the write response confirms.
        info = await directory(plane, project)
        if status is not None:
            body["state"] = resolve_named_id(status, info[1], "status")
        if assignees is not None:
            body["assignees"] = await resolve_project_assignees(
                plane, project, assignees
            )
        if tags is not None:
            body["labels"] = list(
                dict.fromkeys(resolve_named_id(tag, info[3], "label") for tag in tags)
            )
        payload = await plane.request(method, path, data=body)
        try:
            item = WorkItem.model_validate(payload)
            UUID(item.id)
        except ValueError:
            raise PlaneError(
                "Plane accepted the task write but returned no usable task. Check the project before retrying."
            ) from None
        return app_result(
            plane,
            mode,
            "task",
            task_record(plane, item, info),
            issue=native_record(item, info[0]),
            project=project,
        )

    @server.tool(annotations=CREATE, meta=ui)
    async def plane_create_task(
        name: Text,
        list_id: UUID,
        markdown_description: str | None = None,
        status: str | None = None,
        priority: Priority | None = None,
        due_date: date | None = None,
        start_date: date | None = None,
        parent: str | None = None,
        tags: list[str] | None = None,
        assignees: list[str] | None = None,
        workspace_id: str | None = None,
    ) -> Annotated[CallToolResult, TaskResult]:
        """Create a task in a Plane project. Requires name and list_id (the project UUID).
        Supply Markdown, project status, priority, dates, parent task, existing project tags or assignees. Returns the new task card."""
        workspace_check(plane, workspace_id)
        return await write_task(
            plane.project_path(list_id) + "work-items/",
            "POST",
            list_id,
            name,
            markdown_description,
            status,
            priority,
            due_date,
            start_date,
            parent,
            assignees,
            tags,
        )

    @server.tool(annotations=UPDATE, meta=ui)
    async def plane_update_task(
        task_id: TaskId,
        name: Text | None = None,
        markdown_description: str | None = None,
        status: str | None = None,
        priority: Priority | None = None,
        due_date: str | None = None,
        start_date: str | None = None,
        parent: str | None = None,
        assignees: list[str] | None = None,
        workspace_id: str | None = None,
        project_id: UUID | None = None,
    ) -> Annotated[CallToolResult, TaskResult]:
        """Update task properties. Supply task_id and at least one change. Dates accept YYYY-MM-DD or 'none' to clear.
        Assignees replace the existing set. Return the updated task card."""
        workspace_check(plane, workspace_id)
        path = await issue_route(task_id, project_id)
        return await write_task(
            path,
            "PATCH",
            UUID(path.split("/")[-4]),
            name,
            markdown_description,
            status,
            priority,
            due_date,
            start_date,
            parent,
            assignees,
            None,
        )

    async def query_tasks(
        projects,
        query,
        statuses,
        assignees,
        tags,
        creators,
        include_closed,
        subtasks,
        due_from,
        due_to,
        closed_from,
        closed_to,
        created_from,
        created_to,
        limit,
        cursor,
        directories,
        search_arguments=None,
    ):
        if any(
            lo and hi and lo > hi
            for lo, hi in [
                (due_from, due_to),
                (closed_from, closed_to),
                (created_from, created_to),
            ]
        ):
            raise PlaneError("Start of a date range must be on or before its end.")
        project_ids = tuple(dict.fromkeys(str(project) for project in projects or []))
        state_keys = set(map(normalized, statuses or []))
        tag_keys = set(map(normalized, tags or []))
        creator_ids = set(map(str, creators or []))
        people_keys = set(map(normalized, assignees or []))
        declared_ids = set()
        if "me" in people_keys:
            people_keys.remove("me")
            declared_ids.add((await plane.request("GET", "users/me/"))["id"])
        for value in list(people_keys):
            try:
                declared_ids.add(str(UUID(value)))
            except ValueError:
                continue
            people_keys.remove(value)
        assignee_ids_by_project = {}

        async def source(scope, source_limit, source_cursor):
            if not project_ids:
                return await list_work_items(scope, source_limit, source_cursor)
            project_id = project_ids[0]
            plane_cursor = None
            if source_cursor:
                project_id, separator, plane_cursor = source_cursor.partition("/")
                if not separator or project_id not in project_ids:
                    raise PlaneError(
                        "Use a cursor returned with the same Plane list IDs."
                    )
                plane_cursor = plane_cursor or None
            page = await list_work_items(UUID(project_id), source_limit, plane_cursor)
            native_cursor = page["next_cursor"]
            index = project_ids.index(project_id)
            if native_cursor:
                page["next_cursor"] = f"{project_id}/{native_cursor}"
            elif index + 1 < len(project_ids):
                page["next_cursor"] = f"{project_ids[index + 1]}/"
            page["results"] = [
                {
                    **row,
                    "project": row.get("project")
                    or row.get("project_id")
                    or project_id,
                }
                for row in page["results"]
            ]
            return page

        async def matches(item):
            pid = item.project or item.project_id
            if project_ids and pid not in project_ids:
                return False
            if (not subtasks and item.parent) or (
                not include_closed and item.completed_at
            ):
                return False
            if not date_match(item.target_date, due_from, due_to) or not date_match(
                item.completed_at, closed_from, closed_to
            ):
                return False
            if not date_match(
                getattr(item, "created_at", None), created_from, created_to
            ):
                return False
            if creator_ids and getattr(item, "created_by", None) not in creator_ids:
                return False
            if (
                declared_ids
                and not people_keys
                and not declared_ids.intersection(item.assignees or [])
            ):
                return False
            if not pid:
                raise PlaneError("Plane did not return a project for a work item.")
            if pid not in directories:
                directories[pid] = await directory(plane, UUID(pid))
            _project, states, members, labels = directories[pid]
            state = states.get(item.state, {})
            group = state.get("group")
            if not include_closed and group in {"completed", "cancelled"}:
                return False
            status_options = {item.state, normalized(state.get("name") or ""), group}
            status_options.update(
                {
                    "started": ["active"],
                    "completed": ["done", "closed"],
                    "cancelled": ["closed"],
                }.get(group, [])
            )
            if state_keys and not state_keys.intersection(status_options):
                return False
            if tag_keys and not any(
                k in tag_keys
                or normalized(labels.get(k, {}).get("name") or "") in tag_keys
                for k in item.labels or []
            ):
                return False
            if people_keys:
                if pid not in assignee_ids_by_project:
                    names = {}
                    for uid, member in members.items():
                        full = " ".join(
                            filter(
                                None,
                                (member.get("first_name"), member.get("last_name")),
                            )
                        )
                        for value in (
                            full,
                            member.get("display_name"),
                            member.get("email"),
                        ):
                            if value:
                                names.setdefault(normalized(value), set()).add(uid)
                    hits = [names.get(value, set()) for value in people_keys]
                    if any(len(hit) > 1 for hit in hits):
                        raise PlaneError(
                            "Ambiguous assignee. Use an email address or Plane UUID."
                        )
                    assignee_ids_by_project[pid] = declared_ids.union(*hits)
                if not assignee_ids_by_project[pid].intersection(item.assignees or []):
                    return False
            return True

        capped = False
        if query:
            page, capped = await native_search_page(
                plane, query, project_ids, limit, cursor, search_arguments, matches
            )
        else:
            page = await filtered_page(source, None, limit, cursor, matches)
        info = [directories[item.project or item.project_id] for item in page.results]
        records = [
            task_record(plane, item, project_info)
            for item, project_info in zip(page.results, info)
        ]
        native = [
            native_record(item, project_info[0])
            for item, project_info in zip(page.results, info)
        ]
        return page, records, native, capped

    @server.tool(annotations=READ, meta={"ui": {"resourceUri": FILTER_WIDGET_URI}})
    async def plane_filter_tasks(
        fields: list[FieldName] | None = None,
        tags: list[Text] | None = None,
        list_ids: list[UUID] | None = None,
        statuses: list[Text] | None = None,
        assignees: list[Text] | None = None,
        include_closed: bool | None = None,
        due_date_from: date | None = None,
        due_date_to: date | None = None,
        date_closed_from: date | None = None,
        date_closed_to: date | None = None,
        subtasks: bool = True,
        page: Annotated[int, Field(ge=0)] = 0,
        cursor: str | None = None,
        workspace_id: str | None = None,
    ) -> Annotated[CallToolResult, TableResult]:
        """Retrieve tasks with combined project, tag, status, assignee and date filters. Values within each filter use OR.
        Use project UUIDs as list_ids. Send next_page and next_cursor to continue with the interactive task table."""
        workspace_check(plane, workspace_id)
        args = {
            "fields": fields,
            "tags": tags,
            "list_ids": list(map(str, list_ids or [])),
            "statuses": statuses,
            "assignees": assignees,
            "include_closed": include_closed,
            "due_date_from": str(due_date_from) if due_date_from else None,
            "due_date_to": str(due_date_to) if due_date_to else None,
            "date_closed_from": str(date_closed_from) if date_closed_from else None,
            "date_closed_to": str(date_closed_to) if date_closed_to else None,
            "subtasks": subtasks,
        }
        closed = (
            include_closed
            if include_closed is not None
            else bool(date_closed_from or date_closed_to)
        )
        directories = {}

        async def fetch(position):
            return await query_tasks(
                list_ids,
                None,
                statuses,
                assignees,
                tags,
                None,
                closed,
                subtasks,
                due_date_from,
                due_date_to,
                date_closed_from,
                date_closed_to,
                None,
                None,
                100,
                position,
                directories,
            )

        if page and not cursor:
            for _ in range(page):
                prev, _, _, _ = await fetch(cursor)
                cursor = prev.next_cursor
                if cursor is None:
                    break
            if cursor is None:
                return app_result(
                    plane,
                    mode,
                    "table",
                    {
                        "tasks": [],
                        "count": 0,
                        "page": page,
                        "has_more": False,
                        "next_page": None,
                        "next_cursor": None,
                    },
                )
        found, records, native, _ = await fetch(cursor)
        keys = {
            "id",
            "name",
            "url",
            "project_id",
            *(fields if fields is not None else FieldName.__args__),
        }
        tasks = [
            {
                k: v.get("priority") if k == "priority" and v else v
                for k, v in item.items()
                if k in keys
            }
            for item in records
        ]
        next_page = page + 1 if found.next_cursor else None
        result = {
            "tasks": tasks,
            "count": len(tasks),
            "page": page,
            "has_more": bool(found.next_cursor),
            "next_page": next_page,
            "next_cursor": found.next_cursor,
        }
        continuation = (
            {
                "tool": "plane_filter_tasks",
                "arguments": {**args, "page": next_page, "cursor": found.next_cursor},
            }
            if next_page
            else None
        )
        for row, record in zip(native, records, strict=True):
            row["table_display"] = {
                "status": record["status"],
                "status_color": record["status_color"],
                "assignees": [
                    member.get("username") or member.get("email") or "Unknown member"
                    for member in record["assignees"]
                ],
            }
        return app_result(
            plane, mode, "table", result, rows=native, continuation=continuation
        )

    @server.tool(annotations=READ, meta=ui)
    async def plane_search(
        keywords: str | None = None,
        filters: SearchFilters | None = None,
        count: Annotated[int, Field(ge=1, le=100)] = 25,
        cursor: str | None = None,
        workspace_id: str | None = None,
    ) -> Annotated[CallToolResult, SearchResult]:
        """Search Plane's native work-item index by name, project identifier or sequence number.
        A full task key must match exactly. Native search returns up to 100 candidates per requested scope.
        With no keywords, browse tasks using the supplied filters. Follow next_cursor even on an empty page."""
        workspace_check(plane, workspace_id)
        filters = filters or SearchFilters()
        projects = filters.location.subcategories if filters.location else None
        arguments = {
            "keywords": keywords,
            "filters": filters.model_dump(mode="json", exclude_unset=True),
            "count": count,
        }
        if workspace_id is not None:
            arguments["workspace_id"] = workspace_id
        term = (keywords or "").strip()
        found, records, native, capped = await query_tasks(
            projects,
            term,
            filters.task_statuses,
            filters.assignees,
            None,
            filters.creators,
            True,
            True,
            filters.due_date_from,
            filters.due_date_to,
            None,
            None,
            filters.created_date_from,
            filters.created_date_to,
            count,
            cursor,
            {},
            arguments,
        )
        results = [
            {
                **{
                    k: r[k]
                    for k in (
                        "id",
                        "name",
                        "url",
                        "project_id",
                        "status",
                        "assignees",
                        "custom_id",
                    )
                },
                "type": "task",
                "taskType": "Task",
                "archived": False,
                "hierarchy": {"subcategory": r["list"]},
                "dateUpdated": r["date_updated"],
            }
            for r in records
        ]
        overview = f"{len(results)} task(s) on this page"
        if capped:
            overview += f". Plane returned the first {NATIVE_SEARCH_LIMIT} candidates for this scope. Narrow the search for more."
        result = {
            "overview": overview,
            "results": results,
            "next_cursor": found.next_cursor,
        }
        continuation = (
            {
                "tool": "plane_search",
                "arguments": {**arguments, "cursor": found.next_cursor},
            }
            if found.next_cursor
            else None
        )
        return app_result(
            plane,
            mode,
            "search",
            result,
            rows=native,
            continuation=continuation,
            search_arguments=arguments,
        )
