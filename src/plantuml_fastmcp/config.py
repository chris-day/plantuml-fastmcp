"""Strict TOML configuration with no implicit production plaintext mode."""
from __future__ import annotations

from dataclasses import dataclass
import ipaddress
import math
from pathlib import Path
import re
import ssl
import tomllib
from urllib.parse import urlsplit


def _keys(value: dict, allowed: set[str], label: str) -> None:
    if not isinstance(value, dict) or set(value) - allowed:
        raise ValueError(f"invalid {label} keys")


def _positive(value: object, label: str) -> int | float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
        raise ValueError(f"{label} must be positive")
    return value


@dataclass(frozen=True)
class ServerSettings:
    service_name: str
    host: str
    public_host: str
    port: int
    mcp_path: str
    startup_heartbeat_seconds: int | None
    certfile: str | None
    keyfile: str | None
    fixture_mode: bool


@dataclass(frozen=True)
class RendererSettings:
    base_url: str
    timeout_seconds: float
    max_concurrent: int
    max_source_bytes: int
    max_request_target_bytes: int
    max_image_bytes: int
    max_pixels: int


@dataclass(frozen=True)
class Settings:
    server: ServerSettings
    renderer: RendererSettings


def load(path: str | Path) -> Settings:
    raw = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    _keys(raw, {"server", "renderer"}, "root")
    server = raw["server"]
    renderer = raw["renderer"]
    _keys(server, {"service_name", "host", "public_host", "port", "mcp_path", "startup_heartbeat_seconds", "tls", "fixture_mode"}, "server")
    _keys(renderer, {"base_url", "timeout_seconds", "max_concurrent", "max_source_bytes", "max_request_target_bytes", "max_image_bytes", "max_pixels"}, "renderer")
    fixture = server.get("fixture_mode", False)
    if not isinstance(fixture, bool):
        raise ValueError("fixture_mode must be boolean")
    host = server["host"]
    ip = ipaddress.ip_address(host)
    public_host = server.get("public_host", host)
    if not isinstance(public_host, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]{0,252}", public_host) or ".." in public_host:
        raise ValueError("invalid public_host")
    if fixture and not ip.is_loopback:
        raise ValueError("fixture mode must bind loopback")
    if not isinstance(server["service_name"], str) or not server["service_name"]:
        raise ValueError("service_name required")
    port = server["port"]
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("invalid port")
    mcp_path = server["mcp_path"]
    if not isinstance(mcp_path, str) or not mcp_path.startswith("/") or mcp_path != "/mcp":
        raise ValueError("mcp_path must be /mcp")
    heartbeat = server["startup_heartbeat_seconds"]
    if heartbeat == "never":
        heartbeat = None
    elif type(heartbeat) is not int or heartbeat <= 0:
        raise ValueError("invalid heartbeat")
    tls = server.get("tls", {})
    _keys(tls, {"certfile", "keyfile"}, "TLS")
    certfile, keyfile = tls.get("certfile"), tls.get("keyfile")
    if bool(certfile) != bool(keyfile) or (not fixture and not certfile):
        raise ValueError("a TLS certificate and key are required")
    if certfile:
        for filename in (certfile, keyfile):
            if not isinstance(filename, str) or not Path(filename).is_absolute():
                raise ValueError("TLS paths must be absolute")
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(certfile, keyfile)
    base_url = renderer["base_url"]
    try:
        url = urlsplit(base_url)
        valid_url = (url.scheme == "http" and not url.username and not url.password and not url.path
                     and not url.query and not url.fragment and bool(url.hostname) and
                     ipaddress.ip_address(url.hostname).is_loopback and bool(url.port))
    except (ValueError, TypeError):
        valid_url = False
    if not valid_url:
        raise ValueError("renderer must be an HTTP loopback endpoint with a port")
    values = {k: _positive(renderer[k], k) for k in ("timeout_seconds", "max_concurrent", "max_source_bytes", "max_request_target_bytes", "max_image_bytes", "max_pixels")}
    for key in ("max_concurrent", "max_source_bytes", "max_request_target_bytes", "max_image_bytes", "max_pixels"):
        if type(values[key]) is not int:
            raise ValueError(f"{key} must be an integer")
    if (values["timeout_seconds"] > 120 or values["max_concurrent"] > 32 or
            values["max_source_bytes"] > 1024 * 1024 or
            values["max_request_target_bytes"] > 65536 or
            values["max_image_bytes"] > 64 * 1024 * 1024 or
            values["max_pixels"] > 64 * 1024 * 1024):
        raise ValueError("renderer limits exceed hard ceiling")
    return Settings(ServerSettings(server["service_name"], host, public_host, port, mcp_path, heartbeat, certfile, keyfile, fixture), RendererSettings(base_url, **values))
