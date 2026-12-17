"""Versioned utility metadata validation and deterministic release export.

Metadata is a build artifact. It adds no MCP tool, resource or runtime route.
"""
from __future__ import annotations

import asyncio
import hashlib
from importlib.metadata import version as package_version
import json
import os
from pathlib import Path
import subprocess
import tempfile

from jsonschema import Draft202012Validator

from .config import load
from .renderer import Renderer
from .tools import RENDERER_VERSION, build_mcp


EXPECTED_IDS = {
    "render": "urn:uuid:3fabc9e0-3dad-4826-b10c-b2677178efe6",
    "validate": "urn:uuid:3a254726-2b6e-4b65-96a0-e85a6bea9cf1",
}
ROOT = Path(__file__).resolve().parents[2]


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_schema_bytes(value: dict) -> bytes:
    """RFC 8785 form for the current schemas: ASCII keys/text, integer numbers."""
    def check(node):
        if isinstance(node, float):
            raise ValueError("floating-point schema values require a full JCS encoder")
        if isinstance(node, str) and not node.isascii():
            raise ValueError("non-ASCII schema text requires a full JCS encoder")
        if isinstance(node, dict):
            for key, item in node.items():
                check(key)
                check(item)
        elif isinstance(node, list):
            for item in node:
                check(item)
    check(value)
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def validate_capabilities(records: list[dict], schema: dict, registered: set[str]) -> None:
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    if not isinstance(records, list) or len(records) != 2:
        raise ValueError("PlantUML metadata must have exactly two operations")
    for record in records:
        errors = list(validator.iter_errors(record))
        if errors:
            raise ValueError("capability record does not satisfy Draft 2020-12 schema")
    names = [record["native"] for record in records]
    ids = [record["id"] for record in records]
    if len(set(names)) != len(names) or len(set(ids)) != len(ids):
        raise ValueError("duplicate capability operation or ID")
    if set(names) != registered or set(names) != set(EXPECTED_IDS):
        raise ValueError("metadata and native tool registrations differ")
    for record in records:
        if record["id"] != EXPECTED_IDS[record["native"]]:
            raise ValueError("immutable capability ID changed")
        if (record["owner"], record["authority"], record["version"], record["dependencies"], record["exposure"]) != ("plantuml", "utility", "2.0.0", [], "public"):
            raise ValueError("invalid PlantUML utility ownership")


async def observed_tools() -> list:
    renderer = Renderer(load(ROOT / "fixture.toml").renderer)
    try:
        return list(await build_mcp(renderer).list_tools())
    finally:
        await renderer.close()


def build_release_bundle(root: Path = ROOT) -> dict[str, bytes]:
    schema_bytes = (root / "capability.schema.json").read_bytes()
    capability_bytes = (root / "capabilities.json").read_bytes()
    renderer_bytes = (root / "renderer-build.json").read_bytes()
    schema = json.loads(schema_bytes)
    records = json.loads(capability_bytes)
    renderer_build = json.loads(renderer_bytes)
    tools = asyncio.run(observed_tools())
    validate_capabilities(records, schema, {tool.name for tool in tools})
    if renderer_build["version"] != RENDERER_VERSION or renderer_build["sha256"] != "30a66b81a16127fd3ec560992f31964fe9ae3f1233c614ef4558a4558a21489e":
        raise ValueError("renderer build identity changed")
    local_jar = root / "local" / renderer_build["artifact"]
    if local_jar.exists() and sha256(local_jar.read_bytes()) != renderer_build["sha256"]:
        raise ValueError("local renderer JAR digest mismatch")
    tool_by_name = {tool.name: tool for tool in tools}
    operations = []
    for record in records:
        tool = tool_by_name[record["native"]]
        operations.append({"id": record["id"], "native": record["native"],
                           "input_schema_sha256": sha256(canonical_schema_bytes(tool.parameters)),
                           "output_schema_sha256": None})
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    manifest = {"manifest_version": "2.0.0", "owner": "plantuml", "commit": commit,
                "package_version": package_version("plantuml-fastmcp"),
                "capabilities_file": "capabilities.json", "capabilities_sha256": sha256(capability_bytes),
                "schema_file": "capability.schema.json", "schema_sha256": sha256(schema_bytes),
                "renderer_file": "renderer-build.json", "renderer_sha256": sha256(renderer_bytes),
                "operations": operations}
    manifest_bytes = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8")
    files = {"capabilities.json": capability_bytes, "capability.schema.json": schema_bytes,
             "renderer-build.json": renderer_bytes, "release-manifest.json": manifest_bytes}
    files["SHA256SUMS"] = "".join(f"{sha256(data)}  {name}\n" for name, data in sorted(files.items())).encode("ascii")
    return files


def export_bundle(output: Path, root: Path = ROOT) -> dict[str, bytes]:
    files = build_release_bundle(root)
    if output.exists():
        if (not output.is_dir() or {p.name for p in output.iterdir()} != set(files) or
                any(not (output / name).is_file() or (output / name).read_bytes() != data for name, data in files.items())):
            raise ValueError("existing capability bundle differs; preserve it for review")
        return files
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="plantuml-bundle-", dir=output.parent) as temp:
        staged = Path(temp) / "bundle"
        staged.mkdir()
        for name, data in files.items():
            (staged / name).write_bytes(data)
        os.rename(staged, output)
    return files
