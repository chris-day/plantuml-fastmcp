# Operations

Install the JAR read-only at `/opt/plantuml/plantuml.jar`, install this checkout at `/opt/plantuml-fastmcp`, and place a private config in `/etc/plantuml-fastmcp/config.toml`. Create separate `plantuml-renderer` and `plantuml-mcp` accounts. The renderer account must have no access to TLS keys or MDR data. Review the sample systemd units in `deploy/` for local paths and service policy.

Start PicoWeb first, then run the server `--check` and start the MCP unit. Check `java -version`, `dot -V`, `fc-match 'DejaVu Sans'`, both render formats, the invalid syntax response, effective systemd properties, and the loopback listener. A timeout does not stop a Java render; restart the renderer unit if work becomes stuck. Check readiness again after restart.

For a read-only MDR compatibility count, run `.venv/bin/python scripts/mdr_assess.py --renderer-url http://127.0.0.1:8085` from the checkout. It reads a snapshot through the trusted MDR MCP endpoint and prints counts only. Keep any operational assessment output local.
