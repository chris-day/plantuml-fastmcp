"""Local PicoWeb transport with bounded work and responses."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
import hashlib
import zlib

import httpx

from .config import RendererSettings
from .policy import DiagramError, check_source, clean_png, clean_svg


_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_"


def encode(source: bytes) -> str:
    compressed = zlib.compressobj(level=9, wbits=-15)
    data = compressed.compress(source) + compressed.flush()
    result = []
    for start in range(0, len(data), 3):
        chunk = data[start:start + 3].ljust(3, b"\0")
        value = int.from_bytes(chunk, "big")
        result.extend(_ALPHABET[(value >> shift) & 63] for shift in (18, 12, 6, 0))
    return "".join(result)


@dataclass(frozen=True)
class Image:
    format: str
    mime_type: str
    data: bytes
    width: int
    height: int

    def metadata(self) -> dict:
        return {"format": self.format, "mime_type": self.mime_type, "byte_count": len(self.data), "width": self.width, "height": self.height, "sha256": hashlib.sha256(self.data).hexdigest()}


class Renderer:
    def __init__(self, settings: RendererSettings):
        self.settings = settings
        self.client = httpx.AsyncClient(trust_env=False, follow_redirects=False, timeout=httpx.Timeout(settings.timeout_seconds))
        self.semaphore = asyncio.Semaphore(settings.max_concurrent)

    async def close(self) -> None:
        await self.client.aclose()

    async def render(self, source: str, formats: tuple[str, ...]) -> tuple[str, list[Image]]:
        raw, source_hash = check_source(source, self.settings.max_source_bytes)
        encoded = encode(raw)
        paths = [f"/plantuml/{fmt}/{encoded}" for fmt in formats]
        if any(len(path.encode("ascii")) > self.settings.max_request_target_bytes for path in paths):
            raise DiagramError("LIMIT_EXCEEDED", "encoded request target exceeds limit")
        deadline = asyncio.get_running_loop().time() + self.settings.timeout_seconds
        try:
            await asyncio.wait_for(self.semaphore.acquire(), timeout=min(2, self.settings.timeout_seconds))
        except TimeoutError:
            raise DiagramError("BUSY", "renderer is busy", retryable=True) from None
        try:
            async with asyncio.timeout_at(deadline):
                images = [await self._one(path, fmt) for path, fmt in zip(paths, formats)]
            return source_hash, images
        except TimeoutError:
            raise DiagramError("TIMEOUT", "renderer timed out", retryable=True) from None
        finally:
            self.semaphore.release()

    async def _one(self, path: str, fmt: str) -> Image:
        try:
            async with self.client.stream("GET", self.settings.base_url + path) as response:
                if "X-PlantUML-Diagram-Error" in response.headers:
                    line_text = response.headers.get("X-PlantUML-Diagram-Error-Line", "")
                    line = int(line_text) if line_text.isdecimal() and int(line_text) > 0 else None
                    raise DiagramError("SYNTAX_ERROR", "PlantUML syntax error", line)
                if response.status_code != 200:
                    raise DiagramError("RENDERER_UNAVAILABLE", "renderer returned an error", retryable=True)
                mime = "image/png" if fmt == "png" else "image/svg+xml"
                if response.headers.get("content-type", "").split(";")[0].strip().lower() != mime:
                    raise DiagramError("INVALID_OUTPUT", "renderer returned unexpected media type")
                chunks, size = [], 0
                async for chunk in response.aiter_bytes():
                    size += len(chunk)
                    if size > self.settings.max_image_bytes:
                        raise DiagramError("LIMIT_EXCEEDED", "image exceeds limit")
                    chunks.append(chunk)
            data = b"".join(chunks)
            clean, width, height = (clean_png(data, self.settings.max_pixels) if fmt == "png" else clean_svg(data, self.settings.max_pixels))
            return Image(fmt, mime, clean, width, height)
        except DiagramError:
            raise
        except httpx.TimeoutException:
            raise DiagramError("TIMEOUT", "renderer timed out", retryable=True) from None
        except (httpx.HTTPError, OSError):
            raise DiagramError("RENDERER_UNAVAILABLE", "renderer unavailable", retryable=True) from None
