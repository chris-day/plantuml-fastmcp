"""PLANTUML-01..05 isolated MCP contract regression tests."""
import asyncio
import base64
from dataclasses import replace
import hashlib
import json
from pathlib import Path

from fastmcp import Client, FastMCP
from fastmcp.server import create_proxy
import httpx
import pytest

from plantuml_fastmcp.config import load
from plantuml_fastmcp.policy import DiagramError, check_source
from plantuml_fastmcp.renderer import Image, Renderer
from plantuml_fastmcp.tools import build_mcp


GOOD = "@startuml\nAlice -> Bob : ready\n@enduml"
BAD = "@startuml\nAlice -> Bob : hi\nelse\n@enduml"
ROOT = Path(__file__).resolve().parents[1]


class FixedRenderer:
    async def render(self, source, formats):
        if source == BAD:
            raise DiagramError("SYNTAX_ERROR", "PlantUML syntax error", 3)
        if source == "unavailable":
            raise DiagramError("RENDERER_UNAVAILABLE", "renderer unavailable", retryable=True)
        images = [Image(fmt, "image/png" if fmt == "png" else "image/svg+xml",
                        b"fixed-png-bytes" if fmt == "png" else b"fixed-svg-bytes", 10, 12)
                  for fmt in formats]
        return hashlib.sha256(source.encode()).hexdigest(), images

    async def close(self):
        pass


def test_plantuml_01_validate_diagnostics_match_baseline():
    baseline = json.loads((ROOT / "tests/fixtures/session4-baseline.json").read_text())

    async def exercise():
        async with Client(build_mcp(FixedRenderer())) as client:
            valid = await client.call_tool("validate", {"source": GOOD})
            invalid = await client.call_tool("validate", {"source": BAD})
            assert valid.structured_content == baseline["valid_result"]
            assert invalid.structured_content == {
                "valid": False, "source_sha256": hashlib.sha256(BAD.encode()).hexdigest(),
                "renderer_version": "1.2026.10",
                "diagnostics": [{"code": "SYNTAX_ERROR", "message": "PlantUML syntax error", "line": 3}],
            }
    asyncio.run(exercise())


def test_plantuml_02_formats_blocks_and_hashes():
    async def exercise():
        async with Client(build_mcp(FixedRenderer())) as client:
            for fmt, expected in (("png", ["png"]), ("svg", ["svg"]), ("both", ["png", "svg"])):
                result = await client.call_tool("render", {"source": GOOD, "format": fmt})
                assert not result.is_error
                assert [row["format"] for row in result.structured_content["images"]] == expected
                assert len(result.content) == len(expected)
                for block, row in zip(result.content, result.structured_content["images"]):
                    decoded = base64.b64decode(block.data, validate=True)
                    assert block.type == "image" and block.mime_type == row["mime_type"]
                    assert len(decoded) == row["byte_count"]
                    assert hashlib.sha256(decoded).hexdigest() == row["sha256"]
    asyncio.run(exercise())


def test_plantuml_03_proxy_forwards_fixed_blocks_byte_for_byte():
    async def exercise():
        native = build_mcp(FixedRenderer())
        proxy = FastMCP("proxy fixture")
        proxy.mount(create_proxy(native), namespace="plantuml")
        async with Client(native) as direct, Client(proxy) as relayed:
            for fmt in ("png", "svg", "both"):
                args = {"source": GOOD, "format": fmt}
                a = await direct.call_tool("render", args)
                b = await relayed.call_tool("plantuml_render", args)
                assert a.structured_content == b.structured_content
                assert [(x.type, x.mime_type, base64.b64decode(x.data)) for x in a.content] == [
                    (x.type, x.mime_type, base64.b64decode(x.data)) for x in b.content]
    asyncio.run(exercise())


@pytest.mark.asyncio
async def test_plantuml_04_policy_timeout_and_oversize_do_not_persist(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(DiagramError) as rejected:
        check_source("@startuml\n!include /etc/passwd\n@enduml", 65536)
    assert rejected.value.code == "UNSUPPORTED_FEATURE"

    async def slow(_):
        await asyncio.sleep(0.1)
        return httpx.Response(200, headers={"content-type": "image/png"}, content=b"x")

    settings = replace(load(ROOT / "fixture.toml").renderer, timeout_seconds=0.02, max_image_bytes=8)
    renderer = Renderer(settings)
    await renderer.client.aclose()
    renderer.client = httpx.AsyncClient(transport=httpx.MockTransport(slow))
    try:
        with pytest.raises(DiagramError) as timed:
            await renderer.render(GOOD, ("png",))
        assert timed.value.code == "TIMEOUT" and timed.value.retryable
    finally:
        await renderer.close()

    renderer = Renderer(settings)
    await renderer.client.aclose()
    renderer.client = httpx.AsyncClient(transport=httpx.MockTransport(
        lambda _: httpx.Response(200, headers={"content-type": "image/png"}, content=b"x" * 9)))
    try:
        with pytest.raises(DiagramError) as exceeded:
            await renderer.render(GOOD, ("png",))
        assert exceeded.value.code == "LIMIT_EXCEEDED"
    finally:
        await renderer.close()
    assert list(tmp_path.iterdir()) == []


def test_plantuml_05_unavailable_renderer_is_utility_error():
    async def exercise():
        async with Client(build_mcp(FixedRenderer())) as client:
            assert {tool.name for tool in await client.list_tools()} == {"validate", "render"}
            result = await client.call_tool("validate", {"source": "unavailable"}, raise_on_error=False)
            assert result.is_error
            assert result.structured_content == {"code": "RENDERER_UNAVAILABLE", "message": "renderer unavailable", "retryable": True}
            assert not any(block.type == "image" for block in result.content)
    asyncio.run(exercise())
