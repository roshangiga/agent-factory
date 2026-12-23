"""A discoverable set of named operators backed by the registered Plane tools."""
from __future__ import annotations

import json
from typing import Annotated

from mcp.types import CallToolResult, TextContent, ToolAnnotations
from pydantic import BaseModel, JsonValue

from plane_api import PlaneError

READ = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)
WRITE = ToolAnnotations(readOnlyHint=False, destructiveHint=True, openWorldHint=False)
# Only explicit, user-facing operations can be dispatched. In particular there is no recursive operator.
OPERATORS = {
    "task.get": "plane_get_task", "task.create": "plane_create_task", "task.update": "plane_update_task",
    "task.delete": "plane_delete_task", "task.query": "plane_filter_tasks", "task.search": "plane_search",
    "task.move": "plane_move_task", "task_dependency.create": "plane_add_task_dependency",
    "task_link.create": "plane_add_task_link", "list.get": "plane_get_list", "list.create": "plane_create_list",
    "list.update": "plane_update_list",
    "list_membership.delete": "plane_remove_task_from_list", "tag.create": "plane_create_space_tag",
    "task_tag.create": "plane_add_tag_to_task", "task_tag.delete": "plane_remove_tag_from_task",
    "user.get": "plane_get_user", "member.list": "plane_get_workspace_members", "member.search": "plane_find_member_by_name",
    "workspace.get": "plane_get_workspace_hierarchy", "comment.create": "plane_create_comment",
    "comment.list": "plane_get_task_comments", "comment.update": "plane_update_comment", "comment.delete": "plane_delete_comment",
    "comment.list_children": "plane_get_threaded_comments", "attachment.create": "plane_attach_task_file",
    "attachment.get": "plane_download_task_attachment", "time_in_status.get": "plane_get_task_time_in_status",
}
RELATIONSHIPS = [
    ("workspace", "list", "contains"), ("workspace", "member", "includes"), ("list", "task", "groups"),
    ("task", "comment", "has"), ("task", "attachment", "has"), ("task", "task_dependency", "has"),
    ("task", "task_link", "has"), ("task", "task_tag", "has"), ("tag", "task_tag", "labels"),
    ("task", "time_in_status", "records"), ("list", "list_membership", "contains"),
    ("task", "list_membership", "has"),
]


class Catalog(BaseModel):
    markdown: str


def markdown(text: str) -> CallToolResult:
    return CallToolResult(content=[TextContent(type="text", text=text)], structuredContent={"markdown": text})


def register_operators(server, plane):
    def check_workspace(workspace_id):
        if workspace_id is not None and workspace_id != plane.workspace:
            raise PlaneError("Use the configured Plane workspace slug.")

    async def catalog():
        enabled = {t.name: t for t in await server.list_tools()}
        return {pair: enabled[name] for pair, name in OPERATORS.items() if name in enabled}

    @server.tool(annotations=READ)
    async def plane_get_operators(model_operators: list[str] | None = None, models: list[str] | None = None,
                                  workspace_id: str | None = None) -> Annotated[CallToolResult, Catalog]:
        """List the named Plane API operators enabled on this connection as Markdown. Supply model_operators
        (model.operator pairs) or models for the descriptions and input and output schemas."""
        check_workspace(workspace_id)
        entries = await catalog()
        unknown = set(model_operators or []) - entries.keys()
        known_models = {pair.split(".")[0] for pair in entries}
        if unknown or set(models or []) - known_models:
            raise PlaneError("Unknown or disabled model/operator. Call plane_get_operators without a filter for the index.")
        lines = []
        for pair, tool in sorted(entries.items()):
            detailed = bool(model_operators or models)
            if detailed and pair not in (model_operators or []) and pair.split(".")[0] not in (models or []):
                continue
            lines.append(f"- `{pair}` — {tool.description.splitlines()[0]}")
            if detailed:
                lines.append("\n```json\n" + json.dumps({"operation_id": tool.name, "input": tool.inputSchema, "output": tool.outputSchema}, indent=2) + "\n```\n")
        return markdown("\n".join(lines))

    @server.tool(annotations=READ)
    async def plane_get_schema(detailed: bool = False, entities_only: bool = False, names: list[str] | None = None,
                               workspace_id: str | None = None) -> Annotated[CallToolResult, Catalog]:
        """Return the schema of models behind the enabled Plane operators as Markdown. Use entities_only for
        the entity list, names to restrict models, or detailed to include operation descriptions."""
        check_workspace(workspace_id)
        entries = await catalog()
        known = {key.split(".")[0] for key in entries}
        selected = set(names) if names is not None else known
        if selected - known:
            raise PlaneError("Unknown or disabled entity. Omit names to discover available entities.")
        lines = ["## Entities", ""]
        for model in sorted(selected):
            ops = [key for key in entries if key.split(".")[0] == model]
            lines.append(f"- `{model}` — " + ", ".join(ops))
            if detailed:
                lines.extend(f"  - {entries[k].description.splitlines()[0]}" for k in ops)
        if not entities_only:
            links = [f"    {a} ||--o{{ {b} : {verb}" for a, b, verb in RELATIONSHIPS if {a, b} <= selected]
            if links:
                lines.extend(["", "```mermaid", "erDiagram", *links, "```"])
        return markdown("\n".join(lines))

    @server.tool(annotations=WRITE, meta={"ui": {"visibility": ["model"]}})
    async def plane_execute_operator(model: str, operator: str, operation_id: str | None = None,
                                     parameters: dict[str, JsonValue] | None = None, body: dict[str, JsonValue] | None = None,
                                     workspace_id: str | None = None) -> CallToolResult:
        """Run one enabled model.operator as the authenticated Plane user. Get input names from
        plane_get_operators. Pass IDs in parameters and field values in body. Returns the underlying operation result."""
        check_workspace(workspace_id)
        tool = (await catalog()).get(f"{model}.{operator}")
        if tool is None or operation_id is not None and tool.name != operation_id:
            raise PlaneError("Unknown operator or mismatched operation_id. Use plane_get_operators to discover valid pairs.")
        parameters, body = parameters or {}, body or {}
        if parameters.keys() & body.keys():
            raise PlaneError("Pass each argument once in either parameters or body.")
        result = await server.call_tool(tool.name, {**parameters, **body})
        if isinstance(result, CallToolResult):
            return result
        if isinstance(result, tuple):
            blocks, structured = result
            return CallToolResult(content=blocks, structuredContent=structured)
        return CallToolResult(content=result)
