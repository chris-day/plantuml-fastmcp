# Renderer security

PicoWeb listens only on loopback and runs under a dedicated unprivileged account with the `SANDBOX` profile. The service rejects includes, preprocessor commands, external assets, links, extra blocks, and unsupported forms. The Java process still requires OS isolation because filtering is not a complete parser.

The server never accepts a user URL or command. It caps input bytes, encoded request-target length, concurrent work, elapsed time, streamed image bytes, and decoded pixels. PNG metadata is removed during re-encoding. SVG uses a static element and attribute allowlist and removes source metadata. PlantUML syntax errors may arrive as image responses, so error headers are checked before image content.

TLS authenticates the server, not the caller. Restrict port 8445 to trusted clients or an authenticated gateway. Do not log encoded renderer URLs; they contain the source.
