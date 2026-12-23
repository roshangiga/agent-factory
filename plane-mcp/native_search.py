"""Read Plane Community's indexed work item search results."""

import json
from collections.abc import Sequence
from hashlib import sha256
from uuid import UUID

from plane_api import WORK_ITEM_IDENTIFIER, PlaneClient, PlaneError
from tool_models import Page, WorkItem

NATIVE_SEARCH_LIMIT = 100


def native_window_fingerprint(items: Sequence[WorkItem]) -> str:
    refs = [(item.project_id, item.id) for item in items]
    return sha256(json.dumps(refs).encode()).hexdigest()[:20]


def matches_work_item_key(item: WorkItem, query: str) -> bool:
    identifier = getattr(item, "project__identifier", None)
    return bool(
        identifier
        and item.sequence_id is not None
        and f"{identifier}-{item.sequence_id}".casefold() == query.strip().casefold()
    )


async def find_work_item_by_key(
    plane: PlaneClient, term: str, project_id: UUID | None
) -> Page[WorkItem]:
    identifier, _, sequence = term.upper().rpartition("-")
    try:
        if project_id is not None:
            project = await plane.request("GET", plane.project_path(project_id))
            if project.get("identifier") != identifier:
                return Page[WorkItem](results=[], next_cursor=None)
        record = await plane.request(
            "GET", f"{plane.workspace_path}work-items/{identifier}-{sequence}/"
        )
    except PlaneError as error:
        if error.status_code in {403, 404}:
            return Page[WorkItem](results=[], next_cursor=None)
        raise
    try:
        record_project = UUID(record["project"])
        record_id = UUID(record["id"])
    except (KeyError, TypeError, ValueError, AttributeError):
        raise PlaneError(
            "Plane did not return valid work item and project identifiers."
        ) from None
    if (project_id is not None and record_project != project_id) or str(
        record.get("sequence_id")
    ) != sequence:
        raise PlaneError(
            "Plane returned a different work item for the requested identifier."
        )
    item = WorkItem.model_validate(
        {
            **record,
            "id": str(record_id),
            "project_id": str(record_project),
            "project__identifier": identifier,
        }
    )
    return Page[WorkItem](results=[item], next_cursor=None)


async def native_work_item_search(
    plane: PlaneClient,
    query: str,
    *,
    project_id: UUID | None = None,
    limit: int = 25,
    exact_key: bool = False,
) -> Page[WorkItem]:
    """Return scoped light records from Plane's unpaginated title, prefix and sequence ID index.

    The backend ORs all integer tokens against sequence IDs. When exact_key is true,
    a full Plane identifier uses the permission-checked identifier route and returns a full record.
    """
    term = query.strip()
    if not term:
        raise PlaneError("Search query cannot be blank.")
    if not 1 <= limit <= NATIVE_SEARCH_LIMIT:
        raise PlaneError(f"Search limit must be between 1 and {NATIVE_SEARCH_LIMIT}.")
    if exact_key and WORK_ITEM_IDENTIFIER.fullmatch(term):
        return await find_work_item_by_key(plane, term, project_id)
    params: dict[str, str | int] = {
        "search": term,
        "limit": limit,
        "workspace_search": "true" if project_id is None else "false",
    }
    if project_id is not None:
        params["project_id"] = str(project_id)
    payload = await plane.request(
        "GET", plane.workspace_path + "work-items/search/", params=params
    )
    if not isinstance(payload, dict) or not isinstance(payload.get("issues"), list):
        raise PlaneError("Plane returned an unexpected work item search response.")

    results = []
    for record in payload["issues"][:limit]:
        try:
            record_project = UUID(record["project_id"])
            record_id = UUID(record["id"])
            record_workspace = record["workspace__slug"]
        except (KeyError, TypeError, ValueError, AttributeError):
            raise PlaneError(
                "Plane search did not return valid workspace and work item identifiers."
            ) from None
        if record_workspace != plane.workspace or (
            project_id is not None and record_project != project_id
        ):
            raise PlaneError(
                "Plane returned work items outside the requested search scope."
            )
        item = WorkItem.model_validate(
            {**record, "id": str(record_id), "project_id": str(record_project)}
        )
        results.append(item)
    return Page[WorkItem](results=results, next_cursor=None)
