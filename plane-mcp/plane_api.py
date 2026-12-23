"""Client for the public Plane Community 1.4.3 API."""

from __future__ import annotations

import asyncio
import os
import re
import ssl
import time
from typing import Any
from urllib.parse import urlsplit

import httpx
import truststore

Record = dict[str, Any]
WORK_ITEM_IDENTIFIER = re.compile(r"[a-zA-Z0-9_][a-zA-Z0-9_-]*-[1-9][0-9]*")
WORKSPACE_SLUG = re.compile(r"[a-zA-Z0-9_-]{1,128}")
PLANE_CURSOR = re.compile(r"[1-9][0-9]{0,2}:[0-9]{1,10}:[01]")
WORKSPACE_ENDPOINT = re.compile(r"[a-zA-Z0-9_-]+(?:/[a-zA-Z0-9_-]+)*/?")


class PlaneError(ValueError):
    """An error the caller can act on without exposing credentials."""

    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


def api_base(url: str) -> str:
    parts = urlsplit(url)
    loopback = parts.hostname in {"127.0.0.1", "localhost", "::1"}
    if (
        not parts.hostname
        or parts.username
        or parts.password
        or parts.query
        or parts.fragment
        or (parts.scheme != "https" and not (parts.scheme == "http" and loopback))
    ):
        raise PlaneError("Set PLANE_BASE_URL to the Plane HTTPS origin or a loopback HTTP URL.")
    return url.rstrip("/").removesuffix("/api/v1") + "/api/v1/"


def tls_context() -> ssl.SSLContext:
    context = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    cafile = os.environ.get("SSL_CERT_FILE") or None
    capath = os.environ.get("SSL_CERT_DIR") or None
    if cafile or capath:
        try:
            context.load_verify_locations(cafile=cafile, capath=capath)
        except OSError:
            raise PlaneError("Check the CA configuration in SSL_CERT_FILE and SSL_CERT_DIR.") from None
    return context


def paging(limit: int, cursor: str | None = None) -> dict[str, str | int]:
    if cursor and not PLANE_CURSOR.fullmatch(cursor):
        raise PlaneError("Use a Plane cursor returned by a previous call.")
    if cursor:
        return {"per_page": int(cursor.partition(":")[0]), "cursor": cursor}
    return {"per_page": limit}


def records(payload: Any) -> tuple[list[Record], str | None]:
    """Return the records and a usable continuation from either Plane list shape."""
    if isinstance(payload, list):
        return payload, None
    if isinstance(payload, dict) and isinstance(payload.get("results"), list):
        cursor = payload.get("next_cursor") if payload.get("next_page_results") else None
        if cursor is not None and (not isinstance(cursor, str) or not PLANE_CURSOR.fullmatch(cursor)):
            raise PlaneError("Plane returned an invalid next cursor.")
        return payload["results"], cursor
    raise PlaneError("Plane returned an unexpected list response.")


def envelope(payload: Any) -> Record:
    results, next_cursor = records(payload)
    return {"results": results, "next_cursor": next_cursor}


RATE_LIMIT_MAX_WAIT = 60.0


def rate_limit_wait(response: httpx.Response) -> float | None:
    """Seconds until Plane's rate window reopens, or None when Plane does not say or it is too far off."""
    retry_after = response.headers.get("retry-after", "")
    reset = response.headers.get("x-ratelimit-reset", "")
    if retry_after.isdecimal():
        wait = float(retry_after)
    elif reset.isdecimal():
        wait = float(reset) - time.time()
    else:
        return None
    wait = max(wait, 0.0) + 1.0
    return wait if wait <= RATE_LIMIT_MAX_WAIT + 1.0 else None


class PlaneClient:
    def __init__(self, api: httpx.AsyncClient, workspace: str):
        if not WORKSPACE_SLUG.fullmatch(workspace):
            raise PlaneError("Set PLANE_WORKSPACE_SLUG to a valid Plane workspace slug.")
        self.api = api
        self.workspace = workspace

    @classmethod
    def from_env(cls) -> PlaneClient:
        api_key = os.environ.get("PLANE_API_KEY", "").strip()
        if not api_key:
            raise PlaneError("Set PLANE_API_KEY in the MCP process environment.")
        workspace = os.environ.get("PLANE_WORKSPACE_SLUG", "")
        return cls(
            httpx.AsyncClient(
                base_url=api_base(os.environ.get("PLANE_BASE_URL", "")),
                headers={"X-API-Key": api_key, "Accept": "application/json"},
                verify=tls_context(),
                timeout=15.0,
                follow_redirects=False,
            ),
            workspace,
        )

    @property
    def workspace_path(self) -> str:
        return f"workspaces/{self.workspace}/"

    def project_path(self, project_id: object) -> str:
        return f"{self.workspace_path}projects/{project_id}/"

    @property
    def web_base(self) -> str:
        return str(self.api.base_url).removesuffix("/api/v1/").rstrip("/")

    async def _response(
        self, method: str, path: str, *, params: httpx.QueryParamTypes | None = None, data: Record | None = None
    ) -> httpx.Response:
        try:
            return await self.api.request(method, path, params=params, json=data)
        except httpx.TimeoutException:
            raise PlaneError("Plane timed out while handling the request.") from None
        except httpx.RequestError:
            raise PlaneError("Could not reach the configured Plane API.") from None

    @staticmethod
    def _require_success(response: httpx.Response) -> None:
        if response.is_error or response.is_redirect:
            messages = {
                400: "Plane rejected the request. Check the supplied fields and IDs.",
                401: "Plane rejected the API token.",
                403: "The Plane API token does not have access to this operation.",
                404: "The resource or API endpoint does not exist on this Plane instance.",
                409: "Plane reported a conflict with an existing record.",
                429: "Plane rate limited the request. Try again later.",
            }
            raise PlaneError(
                messages.get(response.status_code, f"Plane returned HTTP {response.status_code}."),
                status_code=response.status_code,
            )

    async def request(
        self, method: str, path: str, *, params: httpx.QueryParamTypes | None = None, data: Record | None = None
    ) -> Any:
        response = await self._response(method, path, params=params, data=data)
        # Plane counts requests per API credential per minute. A read that runs into the limit waits for the
        # window Plane names and goes once more, so a scan over many pages finishes instead of failing.
        if response.status_code == 429 and method == "GET":
            wait = rate_limit_wait(response)
            if wait is not None:
                await asyncio.sleep(wait)
                response = await self._response(method, path, params=params, data=data)
        self._require_success(response)
        if response.status_code == 204:
            return None
        try:
            return response.json()
        except ValueError:
            raise PlaneError("The configured Plane API returned a non-JSON response.") from None

    async def request_workspace_endpoint(
        self, method: str, endpoint: str, *, query: httpx.QueryParamTypes | None = None, body: Record | None = None
    ) -> Any:
        if not WORKSPACE_ENDPOINT.fullmatch(endpoint):
            raise PlaneError("Use a route relative to the configured workspace. Pass query separately.")
        if method == "GET" and body is not None:
            raise PlaneError("Use query parameters for GET requests.")
        path = self.workspace_path + endpoint.rstrip("/") + "/"
        return await self.request(method, path, params=query, data=body)

    async def attachment_location(self, path: str) -> str:
        response = await self._response("GET", path)
        if response.is_redirect and response.headers.get("location"):
            return response.headers["location"]
        self._require_success(response)
        raise PlaneError("Plane did not return an attachment download URL.")

    async def list(self, path: str, limit: int, cursor: str | None) -> Record:
        return envelope(await self.request("GET", path, params=paging(limit, cursor)))
