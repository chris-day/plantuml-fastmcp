# Codex implementation plan for plantuml-fastmcp

Run this work in the existing [plantuml-fastmcp checkout](https://github.com/chris-day/plantuml-fastmcp) on Ubuntu. Implement sections 1–6 in order. Use the companion [proxy plan](PROXY-INTEGRATION.md) in a separate proxy-fastmcp checkout. Neither project requires a sibling checkout at runtime. Do not initialise another repository or push, publish, change DNS or restart live services as part of code generation.

**Outcome.** An MDR editor can check one proposed PlantUML diagram, correct a reported error, then retrieve a PNG, an SVG or both through a verified HTTPS MCP connection. The caller saves the files and records their relationship to the source. Existing MDR records remain unchanged.

| Component | Deployment target | Responsibility |
|---|---|---|
| proxy-fastmcp | https://starlord.perdl.com:8448/mcp | Existing client entry point |
| plantuml-fastmcp | https://starlord.perdl.com:8445/mcp | FastMCP Streamable HTTP, direct Uvicorn TLS |
| PicoWeb | http://127.0.0.1:8085 | Private Java renderer, proposed port |
| Documentation | https://plantuml-fastmcp.perdl.com | Static Zensical site |

The LAN address and certificate paths below follow [MDR](https://github.com/chris-day/mdr-fastmcp/blob/main/config.example.toml) and [Ecore](https://github.com/chris-day/ecore-fastmcp/blob/main/iso20022-https.toml). Confirm them on the deployment host. The docs domain is independent of the certificate and DNS used for MCP.

## 1. Establish a reproducible baseline

- [ ] Read applicable AGENTS.md, inspect branch, remote, tracked files and working tree. Preserve local changes. Record the reference revisions used. The target README inspected during planning contained only the title.
- [ ] Follow the [proxy package](https://github.com/chris-day/proxy-fastmcp/blob/main/pyproject.toml) and [launcher](https://github.com/chris-day/proxy-fastmcp/blob/main/scripts/run-server.ksh). Create pyproject.toml with setuptools, src/plantuml_fastmcp, console entry `plantuml-fastmcp = "plantuml_fastmcp.server:main"`, test and docs extras. Require Python `==3.14.4` for this deployment. Use FastMCP, uvicorn[standard], httpx, a hardened XML parser and Pillow. Include pytest, async test support and Zensical in the appropriate extras.
- [ ] Check [proxy constraints](https://github.com/chris-day/proxy-fastmcp/blob/main/constraints.txt) for compatibility. The inspected baseline used FastMCP 4.2.8, mcp 2.3.0, Uvicorn 0.56.0 and Zensical 0.1.6. Resolve and test available, patched versions on the requested interpreter. Commit project-specific constraints and a fully pinned, hash-checked docs requirements file including transitive dependencies. Record any divergence. Avoid installing the entire proxy environment.
- [ ] Provision Ubuntu with ksh, headless Java compatible with the chosen JAR, Graphviz, fontconfig, DejaVu fonts and CA certificates. Confirm `java -version`, `dot -V` and `fc-match "DejaVu Sans"`. Use a trusted CPython 3.14.4 installation with venv support. Leave Ubuntu's system Python unchanged.

After creating the package and constraints, verify a clean install from the checkout root.

```sh
set -eu
PYTHON=${PYTHON:-/usr/bin/python3.14}
"$PYTHON" -c 'import sys; assert sys.version_info[:3] == (3, 14, 4), sys.version'
"$PYTHON" -m venv .venv
.venv/bin/python -m pip install -c constraints.txt -e '.[test,docs]'
.venv/bin/python -m pip check
test -e config.toml || cp config.example.toml config.toml
```

Ignore .venv, config.toml, keys, local JARs, rendered files, caches, logs and site/. Keep reviewed synthetic test inputs under version control. Supply executable scripts/run-server.ksh, scripts/test.ksh and scripts/docs.ksh that locate the repository from the script path, use .venv/bin explicitly, quote arguments and propagate exit codes.

## 2. Configure and supervise the two processes

Create config.example.toml as follows. Treat renderer limits as initial settings to measure against the MDR sample.

```toml
[server]
service_name = "plantuml-fastmcp"
host = "192.168.1.160"
port = 8445
mcp_path = "/mcp"
startup_heartbeat_seconds = 30

[server.tls]
certfile = "/var/abinitio/abinitio-app-hub/config/ssl/nginx-bundle.crt"
keyfile = "/var/abinitio/abinitio-app-hub/config/ssl/perdl-nopassphrase.key"

[renderer]
base_url = "http://127.0.0.1:8085"
timeout_seconds = 15
max_concurrent = 2
max_source_bytes = 65536
max_request_target_bytes = 8192
max_image_bytes = 4194304
max_pixels = 16000000
```

- [ ] In config.py use tomllib and immutable typed settings. Reject unknown keys, malformed paths, invalid limits and non-loopback renderer endpoints. Validate the TLS pair with an SSL context. Support positive heartbeat seconds or `"never"`. Include a separate fixture.toml for loopback development like [Ecore](https://github.com/chris-day/ecore-fastmcp). Allow plaintext only in an explicit loopback fixture mode. Missing production certificates must fail startup.
- [ ] Pin a reviewed PlantUML release with its SHA-256 and provenance. Compare it with the [MDR assessment](https://github.com/chris-day/mdr-fastmcp/blob/main/docs/mdr-capability-release-v1.1.0.md) baseline of 1.2026.2. Fetch and verify at install time, fail on mismatch and never download on a tool call. Record Java, JAR, Graphviz and font versions for reproducibility.
- [ ] Provide deploy/plantuml-picoweb.service and deploy/plantuml-fastmcp.service examples, sample installation paths and an operator runbook. Start PicoWeb first with a fixed command equivalent to the following [PicoWeb invocation](https://plantuml.com/picoweb) under the [SANDBOX profile](https://plantuml.com/security).

```sh
java -Xmx512m -Djava.awt.headless=true -DPLANTUML_SECURITY_PROFILE=SANDBOX \
  -jar /opt/plantuml/plantuml.jar -picoweb:8085:127.0.0.1
```

- [ ] Run Java as a dedicated unprivileged account without key or MDR access. Restrict network access to loopback, bound memory, CPU and tasks with systemd, use a read-only install and private temp. Verify the effective isolation and both image formats. Configure restart on failure and a recovery procedure for stuck renders. An HTTP timeout alone cannot stop ongoing Java work.
- [ ] In server.py use [FastMCP](https://gofastmcp.com/docs/getting-started/welcome) and its [ASGI app](https://gofastmcp.com/docs/deployment/http) as in the [proxy server](https://github.com/chris-day/proxy-fastmcp/blob/main/src/proxy_fastmcp/server.py). Build `mcp.http_app(path=config.mcp_path)` and pass it to uvicorn.run with host, port, ssl_certfile, ssl_keyfile and service-prefixed log_config. Preserve ASGI lifespan for one shared async HTTP client and clean shutdown. Limit request body size before parsing and check Host and Origin against deployment settings. Restrict 8445 to trusted clients or an authenticated gateway. TLS alone does not authorise callers.
- [ ] Implement `scripts/run-server.ksh --config config.toml --check` to validate configuration, TLS and known good PNG/SVG plus a known invalid diagram, then exit without binding. Normal launch omits --check, retries renderer readiness for a bounded period, then fails clearly if initial checks fail. During a later outage return a retryable error and recover on subsequent requests. Report startup phases, elapsed time and heartbeat on stderr. Return 130 on startup interrupt and let Uvicorn drain active requests on shutdown.

## 3. Implement and test the renderer boundary

Use renderer.py for transport, policy.py for source and image checks, and tools.py for the MCP contract. Keep all rendering local. The [PlantUML guide](https://github.com/jashburn8020/plantuml-guide) gives useful examples of source files and encoded URLs.

1. Accept exactly one complete UTF-8 `@startuml` … `@enduml` block. Hash the exact input bytes before any normalisation. Reject empty or oversized input, extra blocks, filenames, newpage, embedded sources, includes, external assets, preprocessor directives and links outside the supported subset. Reject unknown unsafe forms. Permit normal MDR syntax including swimlanes, aliases, bracketed IDs, escaped line breaks and skinparam. Test attempts to bypass source checks. Retain JVM isolation regardless of filtering.
2. Follow [PlantUML encoding](https://plantuml.com/text-encoding) using raw DEFLATE and its custom six-bit alphabet. Verify against a known vector and the actual JAR. Use GET `/plantuml/png/{encoded}` or `/plantuml/svg/{encoded}`. Check the complete request-target length separately from raw source size. Return a size diagnostic if either cap is exceeded. Measure rejected diagrams before raising limits. Avoid assuming POST support across versions.
3. Set `trust_env=False`, disable redirects, enforce a concurrency semaphore with bounded queue wait, one overall deadline per call and streamed byte caps. Never accept a client-supplied URL, path, command or renderer options. Suppress HTTP client URL logs and redact exceptions, tracebacks and telemetry. Encoded URLs reveal the source.
4. Verify status, MIME, dimensions and content. Inspect `X-PlantUML-Diagram-Error` and `X-PlantUML-Diagram-Error-Line` even with HTTP 200. [PicoWeb source](https://github.com/plantuml/plantuml/blob/master/src/main/java/net/sourceforge/plantuml/picoweb/PicoWebServer.java) shows how an error can be an image. Pin behaviour with real negative fixtures and fail closed if the selected build cannot distinguish them. Keep only safe diagnostics with tested one-based line numbers.
5. Check PNG signature, decode under pixel limits and re-encode without text/source metadata. For SVG prohibit external resolution, entities and active content. Allow only reviewed static elements, attributes and local references, including safe marker and gradient references. Strip comments and embedded source metadata. Reject scripts, event handlers, external links, unsafe CSS and foreignObject. Reparse and check dimensions after sanitisation. Verify labels survive. Hash the final delivered bytes.

## 4. Define the MCP tools

Use typed [FastMCP tools](https://gofastmcp.com/docs/servers/tools) with explicit descriptions, read-only and idempotent hints, and closed input schemas. Keep native names unprefixed. Use the pinned SDK's ToolResult and MCP content blocks. Verify behaviour over the wire.

| Native tool | Input | Result |
|---|---|---|
| `validate` | `source: str` | Exercise the same guarded PNG pipeline and discard the image. Return valid, source_sha256, renderer_version and diagnostics. Invalid syntax yields valid=false. |
| `render` | `source: str`, `format: "png" or "svg" or "both" = "png"` | One image block per requested format and structured metadata. Both returns PNG first, SVG second, or a single failure without partial output. |

Example arguments for render

```json
{"source":"@startuml\nREQ -> SVC : TX-01 Opening instruction\n@enduml","format":"both"}
```

Use `image/png` and `image/svg+xml` with base64-encoded bytes in ImageContent.data. Provide structuredContent with source_sha256, renderer_version and an ordered images array of format, mime_type, byte_count, width, height and sha256. Avoid duplicating image data in JSON or text. Test SVG client handling. If a target client cannot display SVG, document saving the original decoded bytes and using PNG for preview. Budget for base64 expansion and measure the combined result against proxy and connector limits.

Use stable error codes INVALID_SOURCE, UNSUPPORTED_FEATURE, LIMIT_EXCEEDED, SYNTAX_ERROR, BUSY, TIMEOUT, RENDERER_UNAVAILABLE and INVALID_OUTPUT. Return an MCP tool error for render failures and for operational validation failures. Include a short safe message, retryability and line when known. Distinguish an unavailable renderer from invalid source. No server-side file writes or public image URLs.

### MDR remediation walkthrough

1. Use `mdr_get_diagram` and `mdr_get_diagram_provenance` through the proxy. Capture the diagram ID, source revision, citation, original source digest and variant. Extract the block without Markdown fences. Keep original and proposed text separately.
2. Validate the original. Record any syntax errors, edit a working copy and validate again. Review roles, directions, decisions and message identifiers against the MDR and Ecore evidence. A successful render establishes neither source-image fidelity nor ISO correctness.
3. Render the proposed source with `format="both"`. Provide scripts/smoke.py with a client-side export option that verifies hashes and writes .puml, .png, .svg and a JSON manifest into a user-selected local directory without overwriting existing work. Include both source digests, citation, revision, renderer version, image digests and review status. Keep generated artefacts outside docs/ and Git. Use PNG for document compatibility and SVG for scalable output.

## 5. Build and deploy documentation safely

- [ ] Add zensical.toml, docs/index.md and navigation for installation, configuration, tools, MDR walkthrough, renderer security, proxy integration, operations, troubleshooting and rollback. Use synthetic examples only. Keep real configs, test data and deployment credentials out of the published tree.

```toml
[project]
site_name = "plantuml-fastmcp"
site_url = "https://plantuml-fastmcp.perdl.com"
docs_dir = "docs"
site_dir = "site"
```

- [ ] Use the current [Zensical build CLI](https://zensical.org/docs/usage/build/). Run `.venv/bin/zensical build --clean --strict` in a fresh checkout after installing the locked docs dependencies. Check the pinned CLI's help in CI. Resolve incompatible pins instead of dropping strict checks. Verify site/index.html, internal links, canonical origin, static assets and absence of private inputs or symlinks. Local preview binds to loopback. Do not use a development server for publication.
- [ ] Write .github/workflows/docs.yml following [Zensical publishing](https://zensical.org/docs/publish-your-site/) and [GitHub Pages workflows](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages). Their example action majors differ. At implementation time check the official releases of actions/checkout, setup-python, configure-pages, upload-pages-artifact and deploy-pages. Select mutually compatible supported releases, pin each to a verified full upstream commit SHA and comment the version. Follow [GitHub Actions security guidance](https://docs.github.com/en/actions/reference/security/secure-use). Use a supported Ubuntu runner, Python 3.14.4, a fresh venv and `pip install --require-hashes -r requirements-docs.lock`. Disable persisted checkout credentials.
- [ ] On pull requests run build and checks with contents read only, no secrets, no Pages deployment or write tokens. Avoid pull_request_target. On a trusted default-branch push or manual run on that branch, build from that commit, configure Pages and upload only site/ using the Pages artifact action. Use a separate deploy job with needs on the successful build, github-pages environment, environment URL from the deployment output, pages write and id-token write scoped to deploy. Use a Pages concurrency group without interrupting live deployments. Never consume an untrusted PR artifact or force-push a generated branch.
- [ ] Operator setup before first publication: verify ownership of the domain, select GitHub Actions as the Pages source, set the custom domain in repository settings, confirm the DNS target for the actual Pages owner, wait for certificate issuance and enforce HTTPS. Follow [custom domain guidance](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site). Check the live URL, canonical links, navigation and assets after approved deployment. Roll back by rebuilding a reviewed known-good revision through the protected workflow.

## 6. Acceptance and handoff

```sh
.venv/bin/python -m pip check
.venv/bin/python -m pytest -q
RUN_PICOWEB=1 .venv/bin/python -m pytest -q -m picoweb
.venv/bin/zensical build --clean --strict
scripts/run-server.ksh --config config.toml --check
# Start the service in another terminal or via the installed unit.
.venv/bin/python scripts/smoke.py --url https://starlord.perdl.com:8445/mcp
```

- [ ] Unit tests cover config, encoding, UTF-8, unsupported syntax, malformed XML, SVG injection, error images, timeouts, busy limits, oversized requests and streams, MIME mismatch, metadata removal, cancellation and log redaction. Mock network failures. No live dependency in the default suite.
- [ ] Copy the three supplied fixtures from this plan's fixtures/ folder into tests/fixtures/. If executing from Markdown alone create equivalent synthetic inputs. Render all three in both formats using the pinned Java service. Check the context shows BR-01, BR-02 and BP-01, the activity shows both D-01 branches and ST-05, and the sequence retains TX-01, TX-02 and both acmt identifiers. Inspect the six outputs for clipping and legibility. Test invalid syntax, a multi-page input, a blocked include and recovery after renderer restart.
- [ ] Test actual MCP discovery and calls over HTTPS with trusted certificates, negative trust tests and no verification bypass. Exercise png, svg and both, decode bytes, verify media types and recompute hashes. Prove --check never opens 8445. Confirm PicoWeb is loopback-only and no source appears in logs.
- [ ] If the local MDR corpus is available, run a read-only compatibility assessment by diagram ID. Report counts by outcome and compare syntax, policy and size failures separately against the matching historical snapshot. Keep restricted data local.
- [ ] Deliver code, tests, dependency locks, operator examples, docs, workflow and a short verification report with versions, commands, results and outstanding deployment checks. Roll back by disabling the proxy upstream first, restoring the previous service, JAR and locks as a set, then repeating readiness checks. Report unexecuted checks explicitly.
