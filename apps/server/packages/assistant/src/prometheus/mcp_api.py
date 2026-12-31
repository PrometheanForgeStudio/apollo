"""The app's REST API as MCP tools, for tokens with full control.

There is one tool per route, built from the OpenAPI schema and run by calling that route,
so agents get the same checks and behaviour as the web app, and a new route needs no
extra work. Left out: signing in and passwords (/api/auth), MCP tokens themselves (a
token must not be able to make one that outlives it) and routes marked
`openapi_extra={"x-mcp": False}` (streams that only end when a run or job does).
"""

from __future__ import annotations

import base64
import binascii
import json
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

import httpx2
import mcp_types as types
from fastapi import FastAPI
from starlette.types import Receive, Scope, Send

from prometheus.auth.deps import MCP_USER

SKIP_PREFIXES = ("/api/auth", "/api/mcp")
METHODS = ("get", "post", "put", "patch", "delete")
BINARY = "application/octet-stream"
TEXT_LIMIT = 200_000
IMAGE_LIMIT = 5 * 1024 * 1024


@dataclass(frozen=True)
class Operation:
    name: str
    method: str
    path: str
    description: str
    path_params: tuple[str, ...]
    query_params: tuple[str, ...]
    body: str | None
    """The body's content type, or None without one."""
    input_schema: dict[str, Any]

    @property
    def reads(self) -> bool:
        return self.method == "GET"


def _name(operation_id: str) -> str:
    # FastAPI's own ids are "<function>_api_<path>_<method>": keep the function's name.
    return operation_id.split("_api_")[0]


def _refs(node: Any, components: dict, found: dict) -> Any:
    """Point references at $defs, collecting the schemas they use."""
    if isinstance(node, list):
        return [_refs(item, components, found) for item in node]
    if not isinstance(node, dict):
        return node
    out = {}
    for key, value in node.items():
        if key == "$ref":
            name = value.rsplit("/", 1)[-1]
            if name not in found:
                found[name] = {}
                found[name] = _refs(components[name], components, found)
            out[key] = f"#/$defs/{name}"
        else:
            out[key] = _refs(value, components, found)
    return out


def operations(app: FastAPI) -> dict[str, Operation]:
    spec = app.openapi()
    components = spec.get("components", {}).get("schemas", {})
    out: dict[str, Operation] = {}
    for path, item in spec["paths"].items():
        if path.startswith(SKIP_PREFIXES):
            continue
        for method in METHODS:
            route = item.get(method)
            if route is None or route.get("x-mcp") is False:
                continue
            properties: dict[str, Any] = {}
            required: list[str] = []
            where: dict[str, list[str]] = {"path": [], "query": []}
            defs: dict[str, Any] = {}
            for param in route.get("parameters", []):
                if param["in"] not in where:
                    continue
                where[param["in"]].append(param["name"])
                properties[param["name"]] = _refs(param.get("schema", {}), components, defs)
                if param.get("required"):
                    required.append(param["name"])
            body = None
            content = route.get("requestBody", {}).get("content", {})
            if "application/json" in content:
                body = "application/json"
                properties["body"] = _refs(content[body].get("schema", {}), components, defs)
                required.append("body")
            elif BINARY in content:
                body = BINARY
                properties["content_base64"] = {"type": "string", "description": "The file."}
                required.append("content_base64")
            schema: dict[str, Any] = {"type": "object", "properties": properties}
            if required:
                schema["required"] = required
            if defs:
                schema["$defs"] = defs
            name = _name(route["operationId"])
            if name in out:
                name = f"{name}_{method}"
            summary = route.get("description") or route.get("summary") or name
            out[name] = Operation(
                name=name,
                method=method.upper(),
                path=path,
                description=f"{summary}\n\n{method.upper()} {path}",
                path_params=tuple(where["path"]),
                query_params=tuple(where["query"]),
                body=body,
                input_schema=schema,
            )
    return out


def as_tool(operation: Operation) -> types.Tool:
    return types.Tool(
        name=operation.name,
        description=operation.description,
        input_schema=operation.input_schema,
        annotations=types.ToolAnnotations(
            read_only_hint=operation.reads, destructive_hint=operation.method == "DELETE"
        ),
    )


def _result(text: str, error: bool = False) -> types.CallToolResult:
    content = [types.TextContent(type="text", text=text)]
    return types.CallToolResult(content=content, is_error=error)


def _answer(response: httpx2.Response) -> types.CallToolResult:
    if response.is_error:
        return _result(f"{response.status_code}: {response.text[:TEXT_LIMIT]}", error=True)
    data = response.content
    if not data:
        return _result("Done.")
    media = response.headers.get("content-type", "").split(";")[0]
    if media.startswith("image/") and media != "image/svg+xml" and len(data) <= IMAGE_LIMIT:
        encoded = base64.b64encode(data).decode()
        return types.CallToolResult(
            content=[types.ImageContent(type="image", data=encoded, mime_type=media)]
        )
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return _result(f"A {media or 'binary'} file of {len(data)} bytes; it can't be shown here.")
    if len(text) > TEXT_LIMIT:
        text = f"{text[:TEXT_LIMIT]}\n… cut off; {len(text)} characters in all."
    return _result(text)


async def call(
    app: FastAPI,
    operation: Operation,
    arguments: dict[str, Any],
    user_id: int,
    base_url: str,
) -> types.CallToolResult:
    """Run the route in this process, as the token's owner."""
    path = operation.path
    for name in operation.path_params:
        value = str(arguments.get(name, ""))
        # "." and ".." would be folded into a different path.
        if value in ("", ".", ".."):
            return _result(f"{name} is missing or not allowed", error=True)
        path = path.replace(f"{{{name}}}", quote(value, safe=""))
    request: dict[str, Any] = {
        "params": {n: arguments[n] for n in operation.query_params if arguments.get(n) is not None}
    }
    if operation.body == BINARY:
        try:
            request["content"] = base64.b64decode(
                str(arguments.get("content_base64", "")), validate=True
            )
        except (binascii.Error, ValueError):
            return _result("content_base64 isn't valid base64", error=True)
        request["headers"] = {"Content-Type": BINARY}
    elif operation.body:
        request["content"] = json.dumps(arguments.get("body"))
        request["headers"] = {"Content-Type": operation.body}

    async def as_owner(scope: Scope, receive: Receive, send: Send) -> None:
        # Only code in this process can put this in a scope; no request can.
        await app({**scope, MCP_USER: user_id}, receive, send)

    transport = httpx2.ASGITransport(app=as_owner, raise_app_exceptions=False)
    async with httpx2.AsyncClient(transport=transport, base_url=base_url) as client:
        return _answer(await client.request(operation.method, path, **request))
