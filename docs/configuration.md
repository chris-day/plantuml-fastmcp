# Configuration

Copy `config.example.toml` to an untracked `config.toml`, confirm the bind address, `public_host`, and certificate paths on the deployment host, then run `scripts/run-server.ksh --config config.toml --check`. `public_host` must match the hostname clients use in the HTTPS URL so the Host check accepts them.

The renderer URL must point to an HTTP loopback address. TLS is required except in `fixture.toml`, which binds only to loopback. Initial source, request-target, image, pixel, and concurrency limits should be measured against the intended MDR samples before raising them.
