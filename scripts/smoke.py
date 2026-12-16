"""Trusted HTTPS MCP smoke check and optional client-side export."""
from __future__ import annotations

import argparse
import asyncio
import base64
import hashlib
import json
from pathlib import Path

from fastmcp import Client


SAMPLE = "@startuml\nREQ -> SVC : TX-01 Opening instruction\n@enduml"


async def run(args) -> None:
    if not args.url.startswith("https://") and not (args.fixture and args.url.startswith("http://127.0.0.1:")):
        raise ValueError("a verified HTTPS URL is required")
    source = Path(args.source).read_text(encoding="utf-8") if args.source else SAMPLE
    async with Client(args.url) as client:
        names = {tool.name for tool in await client.list_tools()}
        if not {"validate", "render"} <= names:
            raise RuntimeError("native PlantUML tools missing")
        checked = await client.call_tool("validate", {"source": source})
        if checked.is_error or not checked.structured_content.get("valid"):
            raise RuntimeError("validation failed")
        rendered = await client.call_tool("render", {"source": source, "format": "both"})
        if rendered.is_error:
            raise RuntimeError("render failed")
        invalid = "@startuml\nAlice -> Bob : hi\nelse\n@enduml"
        invalid_check = await client.call_tool("validate", {"source": invalid})
        if invalid_check.is_error or invalid_check.structured_content.get("valid") is not False:
            raise RuntimeError("invalid syntax was not reported")
        invalid_render = await client.call_tool("render", {"source": invalid}, raise_on_error=False)
        if not invalid_render.is_error or any(block.type == "image" for block in invalid_render.content):
            raise RuntimeError("invalid syntax returned an image")
    metadata = rendered.structured_content
    if metadata["source_sha256"] != hashlib.sha256(source.encode("utf-8")).hexdigest():
        raise RuntimeError("source digest mismatch")
    records = metadata["images"]
    if [r["format"] for r in records] != ["png", "svg"] or len(rendered.content) != 2:
        raise RuntimeError("unexpected image blocks")
    images = {}
    for block, record in zip(rendered.content, records):
        if block.type != "image" or block.mime_type != record["mime_type"]:
            raise RuntimeError("MIME mismatch")
        data = base64.b64decode(block.data, validate=True)
        if len(data) != record["byte_count"] or hashlib.sha256(data).hexdigest() != record["sha256"]:
            raise RuntimeError("image digest mismatch")
        images[record["format"]] = data
    print(json.dumps({"source_sha256": metadata["source_sha256"], "images": records}, indent=2))
    if args.out:
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        original = Path(args.original_source).read_bytes() if args.original_source else source.encode("utf-8")
        manifest = {"original_source_sha256": hashlib.sha256(original).hexdigest(), "proposed_source_sha256": metadata["source_sha256"], "citation": args.citation, "source_revision": args.revision, "review_status": args.review_status, "renderer_version": metadata["renderer_version"], "images": records}
        files = {"diagram.puml": source.encode("utf-8"), "diagram.png": images["png"], "diagram.svg": images["svg"], "manifest.json": json.dumps(manifest, indent=2).encode("utf-8")}
        if any((out / name).exists() for name in files):
            raise FileExistsError("export files already exist")
        for name, data in files.items():
            with (out / name).open("xb") as stream:
                stream.write(data)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    parser.add_argument("--fixture", action="store_true", help="allow loopback HTTP for local tests")
    parser.add_argument("--source")
    parser.add_argument("--original-source")
    parser.add_argument("--out")
    parser.add_argument("--citation", default="")
    parser.add_argument("--revision", default="")
    parser.add_argument("--review-status", default="pending")
    asyncio.run(run(parser.parse_args()))


if __name__ == "__main__":
    main()
