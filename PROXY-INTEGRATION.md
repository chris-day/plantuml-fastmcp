# Codex integration plan for proxy-fastmcp

Execute in the existing [proxy-fastmcp](https://github.com/chris-day/proxy-fastmcp) checkout after the [PlantUML service](PLANTUML-PLAN.md) contract is available. Preserve the public endpoint https://starlord.perdl.com:8448/mcp and its TLS settings. A two-upstream configuration must continue working unchanged.

## 1. Extend configuration

Read AGENTS.md, inspect the working tree and capture baseline tests and tool inventory. In [config.py](https://github.com/chris-day/proxy-fastmcp/blob/main/src/proxy_fastmcp/config.py) replace the exact two-key check and fixed two-name URL comprehension. Require mdr and ecore, accept only plantuml as an additional optional key and apply the existing _upstream_url validator to every configured entry. Test absent, valid, empty, unknown, insecure and malformed settings. Add the optional line to config.example.toml with comments explaining activation.

```toml
[upstreams]
mdr = "https://starlord.perdl.com:8446/mcp"
ecore = "https://starlord.perdl.com:8443/mcp"
plantuml = "https://starlord.perdl.com:8445/mcp"
```

Add the line inside the existing table on the deployment host only after direct checks succeed. Retain local settings and any federation mappings.

## 2. Route only the rendering tools

- [ ] [server.py](https://github.com/chris-day/proxy-fastmcp/blob/main/src/proxy_fastmcp/server.py) already loops over config.upstreams in build_mcp and mounts `create_proxy(url, provider_error_strategy="warn")` under namespace=name. Use that mechanism once. Restrict the PlantUML provider to the two native tools before mounting, with no other resources, prompts or tools exposed. Verify the installed FastMCP filtering API with an unexpected fake third tool. If filtering cannot enforce that boundary, skip PlantUML in the generic loop and register only two explicit forwarding tools. Preserve the existing MDR administration exclusions.
- [ ] Native `validate(source)` becomes `plantuml_validate`. Native `render(source, format="png")` becomes `plantuml_render`. Accept png, svg and both. Preserve input/output schemas, annotations, ImageContent blocks in order, structuredContent, MIME types and tool errors. Avoid the dictionary-oriented evidence call path. Never stringify a result, decode it to text or base64-encode it twice. Keep upstream TLS validation enabled. Set a finite call timeout above the renderer deadline.
- [ ] In [federation.py](https://github.com/chris-day/proxy-fastmcp/blob/main/src/proxy_fastmcp/federation.py) retain SOURCES and AUTHORITY for Ecore and MDR. Audit all uses of config.upstreams. Rendering is a utility. Keep it out of federated search, fetch, evidence counts, identifier resolution, mappings, provenance, trace paths and source coverage. Preserve the five legacy names and existing process tools.
- [ ] In list_capabilities accept plantuml as a utility owner when configured, classify the prefix explicitly, update validation messages and use real discovery results. Keep list_sources limited to evidence authorities. Report utility status separately in health_check. Distinguish missing configuration, failed tool discovery and an unusable renderer. Use a short, bounded `validate` probe with a synthetic known-good source. Never log diagrams or returned bytes.
- [ ] In check_upstreams preserve parallel checks. Require both native names and a successful validation probe for configured PlantUML in --check. Normal startup must continue with the existing degraded behaviour. Keep existing evidence readiness independent of utility availability. Update hard-coded “both upstreams” progress text, CLI help, README and runbook. Verify recovery when the renderer returns, documenting a proxy restart if provider rediscovery needs it.

## 3. Test before rollout

Extend tests/fixtures/inventory and [scripts/smoke.py](https://github.com/chris-day/proxy-fastmcp/blob/main/scripts/smoke.py). Gate the new live checks behind a proposed --expect-plantuml option. Keep the original MDR, Ecore and ecore://ecore/schema checks. Update docs/federated-mcp/tool-routing-registry.json, the capability contract, architecture, operations, release notes and connector instructions. Preserve historical inventories and evidence-only registries.

| Scenario | Required observation |
|---|---|
| Old TOML | Existing inventory, capabilities, health and searches unchanged |
| Third upstream ready | Exactly two additional public tools, correct owner, no duplicate prefixes or administration tools |
| Invalid syntax | Validation reports valid=false. Render returns an error without an image. |
| Direct and proxied calls | For identical inputs compare block types, MIME, count, dimensions and hashes against each result's manifest. Use fixed mock bytes to assert exact forwarding. |
| Third upstream offline or untrusted | Strict check fails, normal startup reports degraded service, MDR and Ecore calls still work |
| Renderer fails while MCP stays up | Health probe reports failure despite successful discovery. Recovery restores rendering. |
| Large or hostile input | Bounded failure, no leaked source or paths, existing retrieval stays responsive |

## 4. Deploy and verify in order

1. Verify the PlantUML endpoint from the proxy host with the proxy service account's trust store. Check DNS, certificate chain and hostname, 8445 reachability, both native tools and both formats. Keep the private PicoWeb port inaccessible from other hosts.
2. Prepare the proxy branch in its own Python 3.14.4 virtual environment. Run the following from the proxy checkout after implementing the changes and enabling the third upstream in local config.

```sh
.venv/bin/python -m pip install -c constraints.txt -e '.[test,docs]'
.venv/bin/python -m pip check
.venv/bin/python -m pytest -q
.venv/bin/zensical build --clean --strict
scripts/run-server.ksh --config config.toml --check
```

3. During approved rollout, save the previous config and release, then restart the existing proxy service using its normal supervisor. For a foreground test on an unused listener run `scripts/run-server.ksh --config config.toml`. Run `.venv/bin/python scripts/smoke.py https://starlord.perdl.com:8448/mcp --expect-plantuml`.
4. Refresh the existing MCP connector inventory following the [proxy operations guide](https://github.com/chris-day/proxy-fastmcp/blob/main/docs/federated-mcp/operations/chatgpt-v1.0.0.md). Verify discovery and actual client display or download separately. Use `mdr_get_diagram` and `mdr_get_diagram_provenance` to retrieve evidence, then validate and render a working copy. Record tool names, verified formats, date and limitations without including restricted content.
5. To roll back, remove the optional plantuml entry, restart the proxy and rerun --check and the original smoke suite without --expect-plantuml. Restore the previous release if needed. Confirm searches, citations, the legacy aliases and Ecore resource still work. Refresh the connector again.
