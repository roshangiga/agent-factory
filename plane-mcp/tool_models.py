"""Structured results advertised by Plane MCP."""

from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, JsonValue


class PlaneAPIResult(BaseModel):
    data: JsonValue


class PlaneEntity(BaseModel):
    # Keep the useful native fields returned by the API alongside the declared contract.
    model_config = ConfigDict(extra="allow")

    id: str


class WorkItem(PlaneEntity):
    name: str | None = None
    project: str | None = None
    project_id: str | None = None
    sequence_id: int | None = None
    description_html: str | None = None
    priority: Literal["urgent", "high", "medium", "low", "none"] | None = None
    state: str | None = None
    assignees: list[str] | None = None
    labels: list[str] | None = None
    target_date: str | None = None
    parent: str | None = None
    completed_at: str | None = None


class Comment(PlaneEntity):
    comment_html: str | None = None
    created_at: str | None = None


class Attachment(BaseModel):
    id: str
    name: str
    mime_type: str
    size: int | None = None
    url: str


class WorkItemsView(BaseModel):
    can_write: bool = True
    issue: WorkItem | None = None
    results: list[WorkItem]
    next_cursor: str | None = None
    project_id: str | None = None
    query: str | None = None
    workspace_url: str


class Cycle(PlaneEntity):
    name: str | None = None
    start_date: str | None = None
    end_date: str | None = None


class Project(PlaneEntity):
    name: str | None = None
    identifier: str | None = None
    description: str | None = None


class ProjectTeam(Project):
    kind: Literal["plane_project"]


class IssueStatus(PlaneEntity):
    name: str | None = None
    group: str | None = None
    color: str | None = None


class IssueLabel(PlaneEntity):
    name: str | None = None
    color: str | None = None


class User(PlaneEntity):
    display_name: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    email: str | None = None


class DocumentationHit(BaseModel):
    title: str
    url: str
    summary: str


T = TypeVar("T", bound=PlaneEntity)


class Page(BaseModel, Generic[T]):
    results: list[T]
    next_cursor: str | None
