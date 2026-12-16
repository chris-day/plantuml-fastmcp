import os
from pathlib import Path

import pytest

from plantuml_fastmcp.config import load
from plantuml_fastmcp.policy import DiagramError
from plantuml_fastmcp.renderer import Renderer
from plantuml_fastmcp.server import BAD


@pytest.mark.picoweb
@pytest.mark.asyncio
@pytest.mark.skipif(os.getenv("RUN_PICOWEB") != "1", reason="set RUN_PICOWEB=1")
async def test_real_samples():
    renderer = Renderer(load("fixture.toml").renderer)
    try:
        for path in sorted(Path("tests/fixtures").glob("*.puml")):
            source = path.read_text()
            digest, images = await renderer.render(source, ("png", "svg"))
            assert len(digest) == 64
            assert [image.format for image in images] == ["png", "svg"]
            assert all(image.width > 0 and image.height > 0 for image in images)
            expected = {
                "Context": ("BR-01", "BR-02", "BP-01"),
                "Activity": ("D-01", "ST-05"),
                "Sequence": ("TX-01", "TX-02", "acmt.001.001.06", "acmt.002.001.06"),
            }
            labels = next(value for key, value in expected.items() if key in path.name)
            assert all(label.encode() in images[1].data for label in labels)
        with pytest.raises(DiagramError) as caught:
            await renderer.render(BAD, ("png",))
        assert caught.value.code == "SYNTAX_ERROR"
    finally:
        await renderer.close()
