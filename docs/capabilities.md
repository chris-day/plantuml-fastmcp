# Capability metadata

This repository publishes two native rendering utility records in `capabilities.json`: `validate` and `render`. Their UUID URNs are stable across releases. Both have `authority="utility"`, no evidence dependencies, and contract version `2.0.0`. The JSON Schema Draft 2020-12 definition is `capability.schema.json`.

The metadata is a build artifact. It adds no MCP tool, resource, alias, or runtime endpoint. The pinned PlantUML JAR digest and provenance are recorded separately in `renderer-build.json` and remain subject to the existing installer hash check.

From the checkout, run `.venv/bin/python scripts/export-capabilities.py` to validate the metadata against the actual native registrations. Pass `--output-dir` to export `capabilities.json`, the schema, renderer build metadata, `release-manifest.json`, and `SHA256SUMS` to a local directory. The release manifest records the Git commit, package version, file digests, and hashes of the native input schemas. An existing directory with different bytes is rejected for review.
