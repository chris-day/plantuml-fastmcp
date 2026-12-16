# Implementation verification — 2026-12-16

## Baselines and dependencies

- PlantUML checkout: `main` at `7da20fdaf08596c7e5b6c71eafc12766c32eadd6` before edits. The user's untracked plans and fixtures were preserved.
- Proxy checkout: `main` at `a349796e4ee1de500509c4bc586e10efee1e635f` before edits. Existing local `.gitignore` and `config-proxy.toml` changes were preserved.
- CPython 3.14.4; OpenJDK 25.0.4.1; active `dot` 2.46.0; fontconfig package 2.17.1; DejaVu fonts package 2.37. `fc-match 'DejaVu Sans'` selected DejaVuSans.ttf.
- PlantUML MIT JAR 1.2026.10, release commit `a00edda`, SHA-256 `30a66b81a16127fd3ec560992f31964fe9ae3f1233c614ef4558a4558a21489e`. The local copy and verified installation copy matched the [upstream release asset](https://github.com/plantuml/plantuml/releases/tag/v1.2026.10).
- FastMCP 4.2.8, MCP 2.3.0, Uvicorn 0.56.0, HTTPX 0.29.0, Pillow 12.3.0, defusedxml 0.7.1, Zensical 0.1.6. The docs lock includes transitive wheels and SHA-256 hashes for CPython 3.14 on Linux x86_64. Divergence from the proxy baseline: Pillow, defusedxml, and pytest-asyncio are additional direct requirements.

## Results

| Check | Result |
|---|---|
| Fresh project install and `pip check` | Passed |
| PlantUML unit suite | 26 passed, 1 PicoWeb test skipped in default run |
| PicoWeb fixture suite using pinned JAR | 1 passed; all three synthetic fixtures rendered in PNG and SVG |
| Direct loopback MCP discovery and smoke | Passed: `validate`, `render`, PNG, SVG, both, image hashes, invalid syntax error |
| Renderer outage and recovery | Service returned `RENDERER_UNAVAILABLE`; next smoke succeeded after Java restart |
| `--check` listener behaviour | Passed; port 8445 remained closed after `--check` |
| PlantUML docs | Strict Zensical build passed, including a fresh venv installed from the hashed docs lock |
| Proxy regression suite | 123 passed; optional provider filter test used an actual FastMCP proxy provider |
| Proxy docs | Strict Zensical build passed |

The fixture PNGs were visually inspected and were legible without visible clipping. Their sanitized SVGs retained BR-01, BR-02, BP-01, D-01, ST-05, TX-01, TX-02 and both acmt identifiers. The six generated examples were held under `/tmp/plantuml-preview`, outside Git and the docs tree.

## Read-only MDR compatibility assessment

The assessment used the running MDR MCP service at `https://starlord.perdl.com:8446/mcp` with normal certificate verification, snapshot-bound pagination, and the local pinned PicoWeb renderer. No MDR source or image bytes were saved.

| Outcome | Diagrams |
|---|---:|
| Rendered PNG successfully | 885 |
| PlantUML syntax error | 159 |
| Rejected by source policy | 9 |
| Source or request-target size failure | 0 |
| Source SHA-256 mismatch | 0 |
| Total | 1,053 |

Snapshot: `97943c67d41adf27b334d14215120aa83b3426add54839c1bd98f2d50c17c0b2`. The MDR service reported historical statuses of 1,052 `NOT_ASSESSED` and 1 `UNSUPPORTED` for this snapshot. The published 1.2026.2 assessment covers a different 1,124-diagram snapshot, so its totals are not a like-for-like comparison. The 159 syntax errors and 9 policy rejections should be reviewed by diagram ID before using this utility for a bulk MDR export; this service is intended for one proposed working copy at a time.

## Deployment checks still required

- Confirm production host address, TLS certificate and key paths, caller access controls, firewall rules, and systemd isolation on the deployment host.
- Run the production `--check` and trusted HTTPS direct smoke against port 8445, then enable the optional proxy upstream and run its strict check and `--expect-plantuml` smoke. Neither live service was restarted here.
- Verify real connector display or download of SVG and PNG and the combined response budget through the proxy.
- Configure the GitHub Pages domain and DNS, approve deployment, and check the live documentation URL. No push, publish, DNS change, or live restart was performed.
