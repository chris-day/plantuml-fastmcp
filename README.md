# plantuml-fastmcp

A guarded local PlantUML renderer exposed as two FastMCP tools over Streamable HTTP. `validate` checks a single complete diagram; `render` returns PNG, SVG, or both as MCP image blocks with SHA-256 metadata. The service does not write rendered files.

The reviewed renderer is the [PlantUML 1.2026.10 MIT JAR](https://github.com/plantuml/plantuml/releases/tag/v1.2026.10), SHA-256 `30a66b81a16127fd3ec560992f31964fe9ae3f1233c614ef4558a4558a21489e`. The repository ignores local JAR copies. `scripts/install-jar.ksh` verifies the hash before installation.

## Local development

Use CPython 3.14.4, ksh, Java, Graphviz, and DejaVu fonts. Install the package and run the Java service on loopback:

```sh
python3.14 -m venv .venv
.venv/bin/python -m pip install -c constraints.txt -e '.[test,docs]'
scripts/install-jar.ksh
java -Xmx512m -Djava.awt.headless=true -DPLANTUML_SECURITY_PROFILE=SANDBOX \
  -jar local/plantuml.jar -picoweb:8085:127.0.0.1
```

In another terminal, run `scripts/run-server.ksh --config fixture.toml --check`, then `scripts/run-server.ksh --config fixture.toml` and `.venv/bin/python scripts/smoke.py --url http://127.0.0.1:8445/mcp --fixture`. The fixture binds only to loopback. Production requires a certificate and private key in `config.toml`.

Run `scripts/test.ksh -q`, `RUN_PICOWEB=1 scripts/test.ksh -q -m picoweb`, and `scripts/docs.ksh build --clean --strict`. Documentation and operator guidance are under [docs](docs/index.md). The optional proxy integration is described in [PROXY-INTEGRATION.md](PROXY-INTEGRATION.md).

## Optional systemd integration

Use `Type=notify` and `NotifyAccess=main` with the foreground server command.
Allow enough `TimeoutStartSec` for a cold start. Startup phases appear in
`systemctl --user status mcp-plantuml.service`. Readiness follows ASGI startup
and listener binding. Shutdown reports draining before Uvicorn closes
connections. A bounded check refreshes dependency status every minute. Changes are logged without restarting the process.
Use `journalctl --user -u mcp-plantuml.service -f` for logs.
Without `NOTIFY_SOCKET` the normal standalone launch path is unchanged.
