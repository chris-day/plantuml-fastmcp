import httpx
import pytest
from dataclasses import replace

from plantuml_fastmcp.config import load
from plantuml_fastmcp.policy import DiagramError
from plantuml_fastmcp.renderer import Renderer


@pytest.mark.asyncio
async def test_unavailable_renderer_is_retryable():
    renderer = Renderer(load("fixture.toml").renderer)
    def unavailable(_):
        raise httpx.ConnectError("source should never be exposed")
    await renderer.client.aclose()
    renderer.client = httpx.AsyncClient(transport=httpx.MockTransport(unavailable))
    with pytest.raises(DiagramError) as caught:
        await renderer.render("@startuml\nA -> B\n@enduml", ("png",))
    assert caught.value.code == "RENDERER_UNAVAILABLE"
    assert caught.value.retryable
    await renderer.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [200, 400])
async def test_error_image_is_never_returned(status):
    renderer = Renderer(load("fixture.toml").renderer)
    renderer.client = httpx.AsyncClient(transport=httpx.MockTransport(lambda _: httpx.Response(status, headers={"content-type": "image/png", "X-PlantUML-Diagram-Error": "bad", "X-PlantUML-Diagram-Error-Line": "3"}, content=b"image")))
    try:
        with pytest.raises(DiagramError) as caught:
            await renderer.render("@startuml\nA -> B\n@enduml", ("png",))
        assert (caught.value.code, caught.value.line) == ("SYNTAX_ERROR", 3)
    finally:
        await renderer.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("status,mime,expected", [
    (302, "image/png", "RENDERER_UNAVAILABLE"),
    (200, "text/html", "INVALID_OUTPUT"),
])
async def test_status_and_mime_are_checked(status, mime, expected):
    renderer = Renderer(load("fixture.toml").renderer)
    await renderer.client.aclose()
    renderer.client = httpx.AsyncClient(transport=httpx.MockTransport(
        lambda _: httpx.Response(status, headers={"content-type": mime}, content=b"bad")))
    try:
        with pytest.raises(DiagramError) as caught:
            await renderer.render("@startuml\nA -> B\n@enduml", ("png",))
        assert caught.value.code == expected
    finally:
        await renderer.close()


@pytest.mark.asyncio
async def test_stream_limit_is_checked():
    settings = replace(load("fixture.toml").renderer, max_image_bytes=8)
    renderer = Renderer(settings)
    await renderer.client.aclose()
    renderer.client = httpx.AsyncClient(transport=httpx.MockTransport(
        lambda _: httpx.Response(200, headers={"content-type": "image/png"}, content=b"x" * 9)))
    try:
        with pytest.raises(DiagramError) as caught:
            await renderer.render("@startuml\nA -> B\n@enduml", ("png",))
        assert caught.value.code == "LIMIT_EXCEEDED"
    finally:
        await renderer.close()


@pytest.mark.asyncio
async def test_busy_limit_is_retryable():
    settings = replace(load("fixture.toml").renderer, timeout_seconds=0.01)
    renderer = Renderer(settings)
    await renderer.semaphore.acquire()
    await renderer.semaphore.acquire()
    try:
        with pytest.raises(DiagramError) as caught:
            await renderer.render("@startuml\nA -> B\n@enduml", ("png",))
        assert caught.value.code == "BUSY" and caught.value.retryable
    finally:
        renderer.semaphore.release()
        renderer.semaphore.release()
        await renderer.close()


@pytest.mark.asyncio
async def test_encoded_target_limit_is_checked_before_network():
    settings = replace(load("fixture.toml").renderer, max_request_target_bytes=10)
    renderer = Renderer(settings)
    try:
        with pytest.raises(DiagramError) as caught:
            await renderer.render("@startuml\nA -> B\n@enduml", ("png",))
        assert caught.value.code == "LIMIT_EXCEEDED"
    finally:
        await renderer.close()
