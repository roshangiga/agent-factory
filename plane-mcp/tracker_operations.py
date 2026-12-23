"""ClickUp-style task, module and label operations on the public Plane API."""

from __future__ import annotations

import asyncio
import re
from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import UTC, date, datetime
from typing import Annotated, Literal
from uuid import UUID
from weakref import WeakValueDictionary

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import ConfigDict, Field, RootModel, with_config
from typing_extensions import TypedDict

from plane_api import PlaneClient, PlaneError, Record

Read = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)
Create = ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False)
Change = ToolAnnotations(readOnlyHint=False, destructiveHint=True, openWorldHint=False)
Text = Annotated[str, Field(min_length=1)]
Color = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]
ListKind = Literal["project", "module"]
ModuleStatus = Literal["backlog", "planned", "in-progress", "paused", "completed", "cancelled"]


class DeletedTask(TypedDict):
    task_id: str
    deleted: Literal[True]


class NativeId(TypedDict):
    id: str


# Native nested records retain additional fields and omit optional keys when Plane omits them.
@with_config(ConfigDict(extra="allow"))
class TagRecord(NativeId, total=False):
    name: str
    color: str | None


class CreatedTag(TypedDict):
    tag: TagRecord
    created: bool


class TaskTagChange(TypedDict):
    task_id: str
    tag_name: str
    changed: bool


@with_config(ConfigDict(extra="allow"))
class RelatedTask(NativeId, total=False):
    name: str
    project_id: str
    sequence_id: int
    relation_type: str
    state_id: str | None
    priority: str | None


class TaskRelation(TypedDict):
    task_id: str
    related_task_id: str
    type: Literal["blocked_by", "blocking", "relates_to"]
    relations: list[RelatedTask]


class ListSpace(NativeId):
    name: str | None


class ListFields(NativeId):
    kind: ListKind
    name: str
    content: str | None
    space: ListSpace
    url: str


class ListSummary(ListFields, total=False):
    identifier: str | None
    status: str | None


@with_config(ConfigDict(extra="allow"))
class WorkflowState(NativeId, total=False):
    name: str
    color: str | None
    group: str | None


class ListWithStates(ListSummary):
    statuses: list[WorkflowState]


# Keep absent project/module-specific keys absent in the serialized top-level result.
class ListOutput(RootModel[ListSummary]):
    pass


class ListDetailsOutput(RootModel[ListWithStates]):
    pass


class TaskMembership(TypedDict):
    task_id: str
    list_id: str
    changed: bool


class StatusVisit(TypedDict):
    id: str
    status: str
    since: str
    until: str
    duration_ms: int


class TaskTimeReport(TypedDict):
    task_id: str
    current_status: StatusVisit
    status_history: list[StatusVisit]
    totals_ms: dict[str, int]
    as_of: str


class ReportError(TypedDict):
    error: str


class BulkTimeReport(TypedDict):
    tasks: dict[str, TaskTimeReport | ReportError]
    as_of: str


async def all_rows(plane: PlaneClient, path: str) -> AsyncIterator[Record]:
    cursor = None
    seen = set()
    while cursor not in seen:
        seen.add(cursor)
        page = await plane.list(path, 100, cursor)
        for row in page["results"]:
            yield row
        cursor = page["next_cursor"]
        if cursor is None:
            return
    raise PlaneError("Plane repeated a page cursor.")


def exact_name(value: str) -> str:
    value = value.strip()
    if not value:
        raise PlaneError("Supply a nonblank name.")
    return value.casefold()


def sole(matches: list[Record], entity: str) -> Record:
    if not matches:
        raise PlaneError(f"No visible {entity} matches.")
    if len(matches) > 1:
        raise PlaneError(f"Multiple {entity} records match. Narrow the project or supply an ID.")
    return matches[0]


def timestamp(value: str) -> datetime:
    try:
        instant = datetime.fromisoformat(value)
        if instant.utcoffset() is None:
            raise ValueError
        return instant
    except (ValueError, TypeError):
        raise PlaneError("A required Plane history timestamp is missing or has no timezone.") from None


def status_report(issue: Record, events: list[Record], as_of: datetime, states: dict[str, str]) -> TaskTimeReport:
    """Compute each visit and total using the issue's visible state transitions."""
    current = issue.get("state")
    if not current:
        raise PlaneError("The work item has no current workflow state.")
    started = timestamp(issue.get("created_at"))
    changes = sorted(events, key=lambda event: timestamp(event.get("created_at")))
    active = changes[0].get("old_identifier") if changes else current
    if changes and not active and timestamp(changes[0].get("created_at")) == started:
        active = changes[0].get("new_identifier")
        changes = changes[1:]
    history = []
    totals: dict[str, int] = {}

    def append_visit(until: datetime) -> None:
        if not active or until < started:
            raise PlaneError("The visible state history is incomplete. Cannot compute accurate durations.")
        duration = int((until - started).total_seconds() * 1000)
        totals[active] = totals.get(active, 0) + duration
        history.append(
            {
                "id": active,
                "status": states.get(active, active),
                "since": started.isoformat(),
                "until": until.isoformat(),
                "duration_ms": duration,
            }
        )

    for event in changes:
        at = timestamp(event.get("created_at"))
        if event.get("old_identifier") != active or not event.get("new_identifier"):
            raise PlaneError("The visible state transitions contain a gap.")
        append_visit(at)
        active = event["new_identifier"]
        started = at
    if active != current:
        raise PlaneError(
            "The latest recorded state disagrees with the current work item. Retry after activity is recorded."
        )
    append_visit(as_of)
    return {
        "task_id": issue["id"],
        "current_status": history[-1],
        "status_history": history,
        "totals_ms": totals,
        "as_of": as_of.isoformat(),
    }


def register_tracker_operations(
    server: FastMCP, plane: PlaneClient, issue_route: Callable[[str, UUID | None], Awaitable[str]]
) -> None:
    locks: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()

    def mutation_lock(key: str) -> asyncio.Lock:
        lock = locks.get(key)
        if lock is None:
            lock = asyncio.Lock()
            locks[key] = lock
        return lock

    def workspace(workspace_id: str | None) -> None:
        if workspace_id is not None and workspace_id != plane.workspace:
            raise PlaneError("workspace_id must match the configured Plane workspace slug.")

    async def ticket(task_id: str, project_id: UUID | None) -> tuple[str, str, str]:
        path = await issue_route(task_id, project_id)
        project, issue_id = path.rstrip("/").rsplit("/work-items/", 1)
        return path, project + "/", issue_id

    @server.tool(annotations=Change)
    async def plane_delete_task(
        task_id: Text, project_id: UUID | None = None, workspace_id: str | None = None
    ) -> DeletedTask:
        """Delete the specified Plane task. Accepts a task key or a UUID with its project ID."""
        workspace(workspace_id)
        path, _, issue_id = await ticket(task_id, project_id)
        await plane.request("DELETE", path)
        return {"task_id": issue_id, "deleted": True}

    async def label_by_name(project: str, name: str) -> Record | None:
        match = exact_name(name)
        matches = [row async for row in all_rows(plane, project + "labels/") if row["name"].strip().casefold() == match]
        return sole(matches, "label") if matches else None

    @server.tool(annotations=Create)
    async def plane_create_space_tag(
        space_id: UUID,
        name: Text,
        tag_bg: Color | None = None,
        tag_fg: Color | None = None,
        workspace_id: str | None = None,
    ) -> CreatedTag:
        """Create a project label or return the existing case-insensitive match. Plane uses one color."""
        workspace(workspace_id)
        project = plane.project_path(space_id)
        async with mutation_lock(project + "labels/" + exact_name(name)):
            existing = await label_by_name(project, name)
            if existing:
                return {"tag": existing, "created": False}
            body = {"name": name.strip()}
            if tag_bg or tag_fg:
                body["color"] = tag_bg or tag_fg
            try:
                label = await plane.request("POST", project + "labels/", data=body)
            except PlaneError as exc:
                if exc.status_code not in (400, 409):
                    raise
                existing = await label_by_name(project, name)
                if not existing:
                    raise
                return {"tag": existing, "created": False}
            return {"tag": label, "created": True}

    async def set_label(task_id: str, tag_name: str, project_id: UUID | None, add: bool) -> Record:
        path, project, issue_id = await ticket(task_id, project_id)
        label = await label_by_name(project, tag_name)
        if not label:
            raise PlaneError("The tag does not exist in this Plane project.")
        async with mutation_lock(path):
            issue = await plane.request("GET", path)
            labels = issue.get("labels")
            if not isinstance(labels, list) or any(not isinstance(value, str) for value in labels):
                raise PlaneError("Plane did not return the current label IDs.")
            changed = (label["id"] in labels) != add
            if changed:
                updated = labels + [label["id"]] if add else [value for value in labels if value != label["id"]]
                result = await plane.request("PATCH", path, data={"labels": updated})
                if not isinstance(result.get("labels"), list) or set(result["labels"]) != set(updated):
                    raise PlaneError("Plane did not confirm the requested label set. Refresh the task before retrying.")
        return {"task_id": issue_id, "tag_name": label["name"], "changed": changed}

    @server.tool(annotations=Change)
    async def plane_add_tag_to_task(
        task_id: Text, tag_name: Text, project_id: UUID | None = None, workspace_id: str | None = None
    ) -> TaskTagChange:
        """Add an existing project label to the task. Plane updates the full label set."""
        workspace(workspace_id)
        return await set_label(task_id, tag_name, project_id, True)

    @server.tool(annotations=Change)
    async def plane_remove_tag_from_task(
        task_id: Text, tag_name: Text, project_id: UUID | None = None, workspace_id: str | None = None
    ) -> TaskTagChange:
        """Remove a label from a task and keep it in the project. Matches the tag name ignoring case."""
        workspace(workspace_id)
        return await set_label(task_id, tag_name, project_id, False)

    async def relation(
        task_id: str, other: str, kind: str, project_id: UUID | None, other_project: UUID | None
    ) -> Record:
        path, _, issue_id = await ticket(task_id, project_id)
        try:
            UUID(other)
        except ValueError:
            fallback = None
        else:
            fallback = UUID(path.split("/projects/")[1].split("/")[0])
        other_path, _, other_id = await ticket(other, other_project or fallback)
        if issue_id == other_id:
            raise PlaneError("Choose two different work items.")
        # Raw UUIDs alone do not establish visibility or existence.
        await plane.request("GET", other_path)
        result = await plane.request("POST", path + "relations/", data={"relation_type": kind, "issues": [other_id]})
        if not isinstance(result, list) or not result:
            raise PlaneError("Plane did not confirm the requested relationship.")
        return {"task_id": issue_id, "related_task_id": other_id, "type": kind, "relations": result}

    @server.tool(annotations=Create)
    async def plane_add_task_dependency(
        task_id: Text,
        depends_on: Text,
        type: Literal["waiting_on", "blocking"],
        project_id: UUID | None = None,
        related_project_id: UUID | None = None,
        workspace_id: str | None = None,
    ) -> TaskRelation:
        """Add a directional dependency. Use waiting_on when the other task blocks this one."""
        workspace(workspace_id)
        return await relation(
            task_id, depends_on, "blocked_by" if type == "waiting_on" else "blocking", project_id, related_project_id
        )

    @server.tool(annotations=Create)
    async def plane_add_task_link(
        task_id: Text,
        links_to: Text,
        project_id: UUID | None = None,
        related_project_id: UUID | None = None,
        workspace_id: str | None = None,
    ) -> TaskRelation:
        """Link two tasks with a bidirectional, non-blocking Plane relationship."""
        workspace(workspace_id)
        return await relation(task_id, links_to, "relates_to", project_id, related_project_id)

    async def projects(space_id: UUID | None) -> AsyncIterator[Record]:
        if space_id:
            yield await plane.request("GET", plane.project_path(space_id))
        else:
            async for row in all_rows(plane, plane.workspace_path + "projects/"):
                yield row

    async def resolve_module(
        list_id: UUID | None, list_name: str | None, space_id: UUID | None
    ) -> tuple[Record, Record]:
        if (list_id is None) == (list_name is None):
            raise PlaneError("Supply exactly one of list_id and list_name.")
        wanted_name = exact_name(list_name) if list_name is not None else None
        matches = []
        async for project in projects(space_id):
            collection = plane.project_path(project["id"]) + "modules/"
            if list_id and space_id:
                return project, await plane.request("GET", f"{collection}{list_id}/")
            async for module in all_rows(plane, collection):
                if list_id and module["id"] == str(list_id):
                    return project, module
                if wanted_name and module["name"].strip().casefold() == wanted_name:
                    matches.append((project, module))
        if len(matches) == 1:
            return matches[0]
        if matches:
            raise PlaneError("Multiple lists match. Supply space_id or list_id.")
        raise PlaneError("No visible Plane module matches the list.")

    def list_result(project: Record, module: Record) -> Record:
        return {
            "kind": "module",
            "id": module["id"],
            "name": module["name"],
            "content": module.get("description", ""),
            "status": module.get("status"),
            "space": {"id": project["id"], "name": project.get("name")},
            "url": f"{plane.web_base}/{plane.workspace}/projects/{project['id']}/modules/{module['id']}",
        }

    def project_list(project: Record) -> Record:
        return {
            "kind": "project",
            "id": project["id"],
            "name": project["name"],
            "identifier": project.get("identifier"),
            "content": project.get("description", ""),
            "space": {"id": plane.workspace, "name": plane.workspace},
            "url": f"{plane.web_base}/{plane.workspace}/projects/{project['id']}/issues/",
        }

    async def resolve_project(list_id: UUID | None, list_name: str | None) -> Record:
        if (list_id is None) == (list_name is None):
            raise PlaneError("Supply exactly one of list_id and list_name.")
        if list_id:
            return await plane.request("GET", plane.project_path(list_id))
        wanted = exact_name(list_name)
        return sole([p async for p in projects(None) if p["name"].strip().casefold() == wanted], "project")

    @server.tool(annotations=Read)
    async def plane_get_list(
        list_id: UUID | None = None,
        list_name: Text | None = None,
        space_id: UUID | None = None,
        list_kind: ListKind = "project",
        workspace_id: str | None = None,
    ) -> ListDetailsOutput:
        """Get a Plane project list by ID or name with workflow states. Use list_kind=module for a group inside a project."""
        workspace(workspace_id)
        if list_kind == "project":
            if space_id:
                raise PlaneError("space_id scopes module lookups. Use list_kind=module or omit space_id.")
            project = await resolve_project(list_id, list_name)
            result = project_list(project)
        else:
            project, module = await resolve_module(list_id, list_name, space_id)
            result = list_result(project, module)
        states = [state async for state in all_rows(plane, plane.project_path(project["id"]) + "states/")]
        return ListDetailsOutput({**result, "statuses": states})

    @server.tool(annotations=Create)
    async def plane_create_list(
        name: Text,
        space_id: UUID | None = None,
        space_name: Text | None = None,
        content: str | None = None,
        due_date: date | None = None,
        assignee: UUID | None = None,
        status: ModuleStatus | None = None,
        list_kind: ListKind = "project",
        identifier: Annotated[str, Field(pattern=r"^[A-Za-z0-9_]{1,12}$")] | None = None,
        workspace_id: str | None = None,
    ) -> ListOutput:
        """Create a project list for tasks, or use list_kind=module with a containing project ID or name. Only modules accept a deadline or lifecycle status."""
        workspace(workspace_id)
        if list_kind == "project":
            exact_name(name)
            if space_id or space_name or due_date or status or assignee:
                raise PlaneError(
                    "For a project list supply its name, optional identifier and content. For a group inside a project use list_kind=module."
                )
            prefix = identifier or re.sub("[^a-zA-Z0-9]", "", name).upper()[:12]
            if not prefix:
                raise PlaneError("Supply an identifier for the project.")
            body = {
                "name": name.strip(),
                "identifier": prefix,
                "description": content,
            }
            created = await plane.request(
                "POST", plane.workspace_path + "projects/", data={k: v for k, v in body.items() if v is not None}
            )
            return ListOutput(project_list(created))
        if identifier is not None:
            raise PlaneError("Only a project list takes an identifier.")
        if (space_id is None) == (space_name is None):
            raise PlaneError("Supply exactly one of space_id and space_name.")
        exact_name(name)
        wanted_name = exact_name(space_name) if space_name is not None else None
        project = sole(
            [p async for p in projects(space_id) if space_id or p["name"].strip().casefold() == wanted_name], "project"
        )
        body = {
            "name": name.strip(),
            "description": content,
            "target_date": due_date.isoformat() if due_date else None,
            "lead": str(assignee) if assignee else None,
            "status": status,
        }
        module = await plane.request(
            "POST",
            plane.project_path(project["id"]) + "modules/",
            data={k: v for k, v in body.items() if v is not None},
        )
        return ListOutput(list_result(project, module))

    @server.tool(annotations=Change)
    async def plane_update_list(
        list_id: UUID,
        name: Text | None = None,
        content: str | None = None,
        status: ModuleStatus | None = None,
        space_id: UUID | None = None,
        list_kind: ListKind = "project",
        workspace_id: str | None = None,
    ) -> ListOutput:
        """Update a project list by default or use list_kind=module. Pass empty content to clear the description. Only modules accept status."""
        workspace(workspace_id)
        if name is not None:
            exact_name(name)
        body = {
            k: v
            for k, v in {"name": name.strip() if name else None, "description": content, "status": status}.items()
            if v is not None
        }
        if not body:
            raise PlaneError("Specify name, content or status to update.")
        if list_kind == "project":
            if status or space_id:
                raise PlaneError("A project list takes name and content. Use list_kind=module for module updates.")
            return ListOutput(project_list(await plane.request("PATCH", plane.project_path(list_id), data=body)))
        project, _ = await resolve_module(list_id, None, space_id)
        module = await plane.request("PATCH", plane.project_path(project["id"]) + f"modules/{list_id}/", data=body)
        return ListOutput(list_result(project, module))

    async def membership(project: str, list_id: UUID, issue_id: str) -> tuple[str, bool]:
        collection = project + f"modules/{list_id}/module-issues/"
        page = await plane.list(collection + issue_id + "/", 1, None)
        return collection, any(row["id"] == issue_id for row in page["results"])

    @server.tool(annotations=Change)
    async def plane_move_task(
        task_id: Text, list_id: UUID, project_id: UUID | None = None, workspace_id: str | None = None
    ) -> TaskMembership:
        """Move a root task to a module in its own project. Refuses an ambiguous source when it belongs to several modules."""
        workspace(workspace_id)
        path, project, issue_id = await ticket(task_id, project_id)
        async with mutation_lock(path):
            issue = await plane.request("GET", path)
            if str(list_id) == project.rstrip("/").split("/")[-1]:
                return {"task_id": issue_id, "list_id": str(list_id), "changed": False}
            if issue.get("parent"):
                raise PlaneError("Move a root work item. The selected task is a sub-item.")
            await plane.request("GET", project + f"modules/{list_id}/")
            destination, already = await membership(project, list_id, issue_id)
            previous = []
            for resource in ("modules/", "archived-modules/"):
                async for module in all_rows(plane, project + resource):
                    if module["id"] != str(list_id):
                        route, present = await membership(project, UUID(module["id"]), issue_id)
                        if present:
                            previous.append(route)
            if len(previous) > 1:
                raise PlaneError("The task belongs to several modules. Remove a specific membership first.")
            if not already:
                await plane.request("POST", destination, data={"issues": [issue_id]})
                if not (await membership(project, list_id, issue_id))[1]:
                    raise PlaneError(
                        "Plane did not confirm the destination membership. Inspect the task before retrying."
                    )
            if previous:
                remaining = await plane.list(previous[0] + issue_id + "/", 1, None)
                if remaining["results"]:
                    await plane.request("DELETE", previous[0] + issue_id + "/")
        return {"task_id": issue_id, "list_id": str(list_id), "changed": bool(previous) or not already}

    @server.tool(annotations=Change)
    async def plane_remove_task_from_list(
        task_id: Text, list_id: UUID, project_id: UUID | None = None, workspace_id: str | None = None
    ) -> TaskMembership:
        """Remove a task from a module and keep the task in its project."""
        workspace(workspace_id)
        path, project, issue_id = await ticket(task_id, project_id)
        async with mutation_lock(path):
            await plane.request("GET", path)
            if str(list_id) == project.rstrip("/").split("/")[-1]:
                raise PlaneError("A work item cannot be removed from its owning project.")
            await plane.request("GET", project + f"modules/{list_id}/")
            collection, present = await membership(project, list_id, issue_id)
            if present:
                await plane.request("DELETE", collection + issue_id + "/")
        return {"task_id": issue_id, "list_id": str(list_id), "changed": present}

    async def report(task_id: str, project_id: UUID | None, cache: dict, as_of: datetime) -> Record:
        path, project, _ = await ticket(task_id, project_id)
        issue = await plane.request("GET", path)
        if project not in cache:
            cache[project] = {row["id"]: row["name"] async for row in all_rows(plane, project + "states/")}
        events = [row async for row in all_rows(plane, path + "activities/") if row.get("field") == "state"]
        names = dict(cache[project])
        for row in events:
            for prefix in ("old", "new"):
                if row.get(prefix + "_identifier") and row.get(prefix + "_value"):
                    names.setdefault(row[prefix + "_identifier"], row[prefix + "_value"])
        return status_report(issue, events, as_of, names)

    @server.tool(annotations=Read)
    async def plane_get_task_time_in_status(
        task_id: Text, project_id: UUID | None = None, workspace_id: str | None = None
    ) -> TaskTimeReport:
        """Compute elapsed milliseconds per workflow state from the task's visible activity history, including its current visit."""
        workspace(workspace_id)
        return await report(task_id, project_id, {}, datetime.now(UTC))

    @server.tool(annotations=Read)
    async def plane_get_bulk_tasks_time_in_status(
        task_ids: Annotated[list[Text], Field(min_length=1, max_length=100)],
        project_id: UUID | None = None,
        workspace_id: str | None = None,
    ) -> BulkTimeReport:
        """Compute time in status for up to 100 tasks at one timestamp. Each input key has a report or an error."""
        workspace(workspace_id)
        as_of = datetime.now(UTC)
        results, cache = {}, {}
        for task_id in dict.fromkeys(task_ids):
            try:
                results[task_id] = await report(task_id, project_id, cache, as_of)
            except PlaneError as exc:
                results[task_id] = {"error": str(exc)}
        return {"tasks": results, "as_of": as_of.isoformat()}
