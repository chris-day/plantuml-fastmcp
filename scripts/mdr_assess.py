"""Read-only, snapshot-bound MDR compatibility assessment over trusted MCP.

Prints counts only. Source and image bytes are never persisted or logged.
"""
from __future__ import annotations

import argparse
import asyncio
from collections import Counter
from dataclasses import replace
import hashlib
import json
import sys

from fastmcp import Client

from plantuml_fastmcp.config import load
from plantuml_fastmcp.policy import DiagramError, check_source
from plantuml_fastmcp.renderer import Renderer, encode


async def assess(url: str, renderer_url: str | None) -> dict:
    settings = load("fixture.toml").renderer
    renderer = Renderer(replace(settings, base_url=renderer_url)) if renderer_url else None
    outcomes = Counter()
    historical = Counter()
    total = 0
    digest_mismatch = 0
    snapshot = None
    cursor = None
    try:
        async with Client(url) as client:
            names = {tool.name for tool in await client.list_tools()}
            if not {"list_diagrams", "get_inventory_summary"} <= names:
                raise RuntimeError("MDR diagram tools are unavailable")
            inventory = (await client.call_tool("get_inventory_summary", {})).structured_content
            snapshot = inventory["snapshot_id"]
            while True:
                args = {"limit": 50, "snapshot_id": snapshot}
                if cursor:
                    args["cursor"] = cursor
                page = (await client.call_tool("list_diagrams", args)).structured_content
                if page["snapshot_id"] != snapshot:
                    raise RuntimeError("MDR snapshot changed")
                for item in page["items"]:
                    total += 1
                    historical[item["syntax_status"]] += 1
                    source = item["raw_plantuml"]
                    raw = source.encode("utf-8")
                    if hashlib.sha256(raw).hexdigest() != item["plantuml_sha256"]:
                        digest_mismatch += 1
                        outcomes["digest_mismatch"] += 1
                        continue
                    try:
                        check_source(source, settings.max_source_bytes)
                        target = f"/plantuml/png/{encode(raw)}"
                        if len(target) > settings.max_request_target_bytes:
                            raise DiagramError("LIMIT_EXCEEDED", "request target exceeds limit")
                        if renderer:
                            await renderer.render(source, ("png",))
                        outcomes["rendered" if renderer else "policy_pass"] += 1
                    except DiagramError as exc:
                        outcomes[exc.code] += 1
                cursor = page.get("next_cursor")
                print(f"assessed {total}/{inventory['total_diagrams']}", file=sys.stderr, flush=True)
                if not cursor:
                    break
            if total != inventory["total_diagrams"]:
                raise RuntimeError("incomplete MDR snapshot")
    finally:
        if renderer:
            await renderer.close()
    return {"snapshot_id": snapshot, "total": total, "historical_syntax_status": dict(historical),
            "outcomes": dict(outcomes), "digest_mismatch": digest_mismatch,
            "renderer_version": "1.2026.10" if renderer else None}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mdr-url", default="https://starlord.perdl.com:8446/mcp")
    parser.add_argument("--renderer-url", help="local loopback PicoWeb URL; omit for policy-only assessment")
    args = parser.parse_args()
    if not args.mdr_url.startswith("https://"):
        parser.error("MDR URL must use verified HTTPS")
    if args.renderer_url and args.renderer_url != "http://127.0.0.1:8085":
        parser.error("renderer URL must be the configured loopback PicoWeb endpoint")
    print(json.dumps(asyncio.run(assess(args.mdr_url, args.renderer_url)), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
