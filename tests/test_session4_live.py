"""Optional trusted HTTPS release checks; never starts or stops a service."""
import base64
import hashlib
import json
import os
from pathlib import Path

from fastmcp import Client
import pytest


GOOD = "@startuml\nAlice -> Bob : ready\n@enduml"
BAD = "@startuml\nAlice -> Bob : hi\nelse\n@enduml"
ROOT = Path(__file__).resolve().parents[1]


def check_images(result, expected):
    assert not result.is_error
    rows = result.structured_content["images"]
    assert [row["format"] for row in rows] == expected
    assert len(result.content) == len(expected)
    for block, row in zip(result.content, rows):
        data = base64.b64decode(block.data, validate=True)
        assert block.type == "image" and block.mime_type == row["mime_type"]
        assert len(data) == row["byte_count"]
        assert hashlib.sha256(data).hexdigest() == row["sha256"]


@pytest.mark.live
@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("PLANTUML_LIVE_URL"), reason="set PLANTUML_LIVE_URL for explicit trusted HTTPS check")
async def test_live_native_contract():
    url = os.environ["PLANTUML_LIVE_URL"]
    assert url.startswith("https://")
    baseline = json.loads((ROOT / "tests/fixtures/session4-baseline.json").read_text())
    async with Client(url) as client:
        tools = await client.list_tools()
        actual = [{"name": t.name, "description": t.description,
                   "input_schema": t.input_schema,
                   "annotations": t.annotations.model_dump(exclude_none=True)} for t in tools]
        assert actual == baseline["tools"]
        valid = await client.call_tool("validate", {"source": GOOD})
        assert valid.structured_content == baseline["valid_result"]
        invalid = await client.call_tool("validate", {"source": BAD})
        assert not invalid.is_error and invalid.structured_content["valid"] is False
        assert invalid.structured_content["diagnostics"] == [{"code": "SYNTAX_ERROR", "message": "PlantUML syntax error", "line": 3}]
        for fmt, expected in (("png", ["png"]), ("svg", ["svg"]), ("both", ["png", "svg"])):
            check_images(await client.call_tool("render", {"source": GOOD, "format": fmt}), expected)


@pytest.mark.live
@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("PLANTUML_PROXY_URL"), reason="set PLANTUML_PROXY_URL for explicit trusted HTTPS proxy check")
async def test_live_proxy_preserves_image_blocks():
    url = os.environ["PLANTUML_PROXY_URL"]
    assert url.startswith("https://")
    async with Client(url) as client:
        names = {tool.name for tool in await client.list_tools()}
        assert {"plantuml_validate", "plantuml_render"} <= names
        for fmt, expected in (("png", ["png"]), ("svg", ["svg"]), ("both", ["png", "svg"])):
            check_images(await client.call_tool("plantuml_render", {"source": GOOD, "format": fmt}), expected)
