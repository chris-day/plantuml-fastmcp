# Tools

`validate(source)` runs the guarded PNG pipeline and returns `valid`, the SHA-256 of the exact UTF-8 source, the renderer version, and diagnostics. Syntax errors return `valid=false` with a one-based line number when available.

`render(source, format="png")` accepts `png`, `svg`, or `both`. It returns MCP image blocks, PNG before SVG, plus metadata containing format, MIME type, byte count, dimensions, and SHA-256 for each delivered image. `both` fails as a whole if either image fails.

Both tools take one complete `@startuml` to `@enduml` block. The service emits no public image URL and writes no image file. An SVG client that cannot preview the SVG block should save the original decoded bytes and use PNG for preview.
