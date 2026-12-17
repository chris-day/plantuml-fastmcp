"""Session 4 metadata and baseline registration gates."""
import asyncio
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import pytest

from plantuml_fastmcp.capabilities import EXPECTED_IDS, build_release_bundle, export_bundle, observed_tools, validate_capabilities


ROOT = Path(__file__).resolve().parents[1]
RECORDS = json.loads((ROOT / "capabilities.json").read_text())
SCHEMA = json.loads((ROOT / "capability.schema.json").read_text())


def test_capabilities_match_immutable_ids_and_native_registration():
    tools = asyncio.run(observed_tools())
    validate_capabilities(RECORDS, SCHEMA, {tool.name for tool in tools})
    assert {r["native"]: r["id"] for r in RECORDS} == EXPECTED_IDS
    assert all(r["dependencies"] == [] and r["authority"] == "utility" for r in RECORDS)


@pytest.mark.parametrize("mutation", [
    lambda rows: rows.append(deepcopy(rows[0])),
    lambda rows: rows[1].update(id=rows[0]["id"]),
    lambda rows: rows[1].update(id="urn:uuid:00000000-0000-4000-8000-000000000000"),
    lambda rows: rows[0].update(owner="mdr"),
    lambda rows: rows[0].update(dependencies=["mdr"]),
    lambda rows: rows[0].update(version="1.0.0"),
    lambda rows: rows[0].update(unexpected=True),
    lambda rows: rows[0].pop("exposure"),
])
def test_malformed_and_duplicate_records_fail_closed(mutation):
    rows = deepcopy(RECORDS)
    mutation(rows)
    with pytest.raises(ValueError):
        validate_capabilities(rows, SCHEMA, {"render", "validate"})


def test_frozen_tools_list_contract_is_unchanged():
    baseline = json.loads((ROOT / "tests/fixtures/session4-baseline.json").read_text())
    tools = asyncio.run(observed_tools())
    actual = [{"name": t.name, "description": t.description, "input_schema": t.parameters,
               "annotations": t.annotations.model_dump(exclude_none=True)} for t in tools]
    assert actual == baseline["tools"]


def test_bundle_has_commit_package_version_and_hashes(tmp_path):
    files = export_bundle(tmp_path / "bundle")
    manifest = json.loads(files["release-manifest.json"])
    assert manifest["owner"] == "plantuml"
    assert manifest["manifest_version"] == "2.0.0"
    assert len(manifest["commit"]) == 40
    assert manifest["package_version"] == "0.1.0"
    assert manifest["capabilities_sha256"] == hashlib.sha256(files["capabilities.json"]).hexdigest()
    assert manifest["schema_sha256"] == hashlib.sha256(files["capability.schema.json"]).hexdigest()
    assert {row["native"]: row["id"] for row in manifest["operations"]} == EXPECTED_IDS
    assert all(len(row["input_schema_sha256"]) == 64 and row["output_schema_sha256"] is None for row in manifest["operations"])
    for name, data in files.items():
        assert (tmp_path / "bundle" / name).read_bytes() == data
        if name != "SHA256SUMS":
            assert f"{hashlib.sha256(data).hexdigest()}  {name}\n" in files["SHA256SUMS"].decode()
    assert export_bundle(tmp_path / "bundle") == files
    (tmp_path / "bundle" / "capabilities.json").write_text("tampered")
    with pytest.raises(ValueError):
        export_bundle(tmp_path / "bundle")
