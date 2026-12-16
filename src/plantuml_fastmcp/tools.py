"""Native MCP tool contract."""
from __future__ import annotations

import base64
import hashlib
from contextlib import asynccontextmanager
from typing import Literal

from fastmcp import FastMCP
from fastmcp.tools import ToolResult
from mcp.types import ImageContent, TextContent, ToolAnnotations

from .policy import DiagramError
from .renderer import Renderer


RENDERER_VERSION = "1.2026.10"


def _error(exc: DiagramError) -> ToolResult:
    payload = {"code": exc.code, "message": exc.message, "retryable": exc.retryable}
    if exc.line is not None:
        payload["line"] = exc.line
    return ToolResult(content=[TextContent(type="text", text=f"{exc.code}: {exc.message}")], structured_content=payload, is_error=True)


def build_mcp(renderer: Renderer) -> FastMCP:
    @asynccontextmanager
    async def lifespan(_server):
        try:
            yield
        finally:
            await renderer.close()

    mcp = FastMCP("plantuml-fastmcp", lifespan=lifespan)
    annotations = ToolAnnotations(readOnlyHint=True, idempotentHint=True)

    @mcp.tool(description="Validate one complete PlantUML diagram using the guarded PNG renderer.", annotations=annotations)
    async def validate(source: str) -> ToolResult:
        try:
            digest, _ = await renderer.render(source, ("png",))
            return ToolResult(structured_content={"valid": True, "source_sha256": digest, "renderer_version": RENDERER_VERSION, "diagnostics": []})
        except DiagramError as exc:
            if exc.code == "SYNTAX_ERROR":
                diagnostic = {"code": exc.code, "message": exc.message}
                if exc.line is not None:
                    diagnostic["line"] = exc.line
                return ToolResult(structured_content={"valid": False, "source_sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(), "renderer_version": RENDERER_VERSION, "diagnostics": [diagnostic]})
            return _error(exc)

    @mcp.tool(description="Render one complete PlantUML diagram as PNG, SVG or both; image bytes are returned as MCP image blocks.", annotations=annotations)
    async def render(source: str, format: Literal["png", "svg", "both"] = "png") -> ToolResult:
        try:
            formats = ("png", "svg") if format == "both" else (format,)
            digest, images = await renderer.render(source, formats)
            blocks = [ImageContent(type="image", data=base64.b64encode(image.data).decode("ascii"), mimeType=image.mime_type) for image in images]
            return ToolResult(content=blocks, structured_content={"source_sha256": digest, "renderer_version": RENDERER_VERSION, "images": [image.metadata() for image in images]})
        except DiagramError as exc:
            return _error(exc)

    return mcp
