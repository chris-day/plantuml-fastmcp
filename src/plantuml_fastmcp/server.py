"""FastMCP HTTPS application and startup checks."""
from __future__ import annotations

import argparse
import asyncio
from copy import deepcopy
import logging
from pathlib import Path
import sys
import threading
import time

import uvicorn

from . import service
from .config import load
from .policy import DiagramError
from .renderer import Renderer
from .tools import build_mcp


GOOD = "@startuml\nAlice -> Bob : hello\n@enduml"
BAD = "@startuml\nAlice -> Bob : hi\nelse\n@enduml"


def uvicorn_log_config(service_name: str) -> dict:
    config = deepcopy(uvicorn.config.LOGGING_CONFIG)
    for formatter in config["formatters"].values():
        formatter["fmt"] = f"{service_name}:{formatter['fmt']}"
    return config


class StartupProgress:
    def __init__(self, heartbeat_seconds: int | None):
        self.started = time.monotonic()
        self.heartbeat_seconds = heartbeat_seconds
        self.phase = "starting"
        self.stopped = threading.Event()
        self.thread = threading.Thread(target=self._heartbeat, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_):
        self.stopped.set()
        self.thread.join()

    def report(self, phase: str):
        self.phase = phase
        service.notify(phase)
        print(f"[startup +{time.monotonic()-self.started:.1f}s] {phase}", file=sys.stderr, flush=True)

    def _heartbeat(self):
        if self.heartbeat_seconds is None:
            return
        while not self.stopped.wait(self.heartbeat_seconds):
            print(f"[startup +{time.monotonic()-self.started:.1f}s] Still working: {self.phase}",
                  file=sys.stderr, flush=True)


async def check(renderer: Renderer, retry_seconds: float = 0) -> None:
    started = time.monotonic()
    while True:
        try:
            for fmt in ("png", "svg"):
                await renderer.render(GOOD, (fmt,))
            try:
                await renderer.render(BAD, ("png",))
            except DiagramError as exc:
                if exc.code == "SYNTAX_ERROR":
                    return
                raise
            raise RuntimeError("renderer did not identify invalid syntax")
        except (DiagramError, RuntimeError):
            if time.monotonic() - started >= retry_seconds:
                raise
            await asyncio.sleep(1)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config.toml")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        logging.getLogger("httpx").setLevel(logging.WARNING)
        logging.getLogger("httpcore").setLevel(logging.WARNING)
        settings = load(Path(args.config))
        with StartupProgress(settings.server.startup_heartbeat_seconds) as progress:
            progress.report("configuration ready")
            renderer = Renderer(settings.renderer)
            try:
                progress.report("checking renderer")
                asyncio.run(check(renderer, 0 if args.check else 30))
                progress.report("renderer ready")
            finally:
                asyncio.run(renderer.close())
        if args.check:
            return
        renderer = Renderer(settings.renderer)
        mcp = build_mcp(renderer)
        origin_scheme = "http" if settings.server.fixture_mode and not settings.server.certfile else "https"
        hosts = {settings.server.host, settings.server.public_host}
        allowed_hosts = sorted(hosts | {f"{host}:{settings.server.port}" for host in hosts})
        allowed_origins = [f"{origin_scheme}://{host}:{settings.server.port}" for host in sorted(hosts)]
        app = mcp.http_app(path=settings.server.mcp_path, allowed_hosts=allowed_hosts, allowed_origins=allowed_origins, max_request_body_size=settings.renderer.max_source_bytes + 2048)

        # FastMCP owns the ASGI lifespan and closes the shared client after drain.
        async def renderer_status():
            await renderer.render(GOOD, ("png",))
            return "Serving MCP, renderer ready"

        service.run(
            app, status="Serving MCP, renderer ready", probe=renderer_status,
            host=settings.server.host, port=settings.server.port,
            ssl_certfile=settings.server.certfile, ssl_keyfile=settings.server.keyfile,
            log_config=uvicorn_log_config(settings.server.service_name),
        )
    except KeyboardInterrupt:
        raise SystemExit(130) from None
    except Exception as exc:
        print(f"plantuml-fastmcp startup failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1) from None
