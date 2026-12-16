# Proxy integration

The companion proxy plan adds the optional `plantuml` upstream at `https://starlord.perdl.com:8445/mcp` and exposes only `plantuml_validate` and `plantuml_render`. Add the upstream on the deployment host only after direct HTTPS checks succeed. Preserve the existing MDR and Ecore upstreams and evidence routing.
