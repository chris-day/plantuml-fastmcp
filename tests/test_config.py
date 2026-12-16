from pathlib import Path

import pytest

from plantuml_fastmcp.config import load


def test_fixture_config():
    settings = load("fixture.toml")
    assert settings.server.fixture_mode
    assert settings.server.certfile is None
    assert settings.server.public_host == "127.0.0.1"


def test_public_host_rejects_url(tmp_path: Path):
    text = Path("fixture.toml").read_text().replace('host = "127.0.0.1"', 'host = "127.0.0.1"\npublic_host = "https://example.org"')
    path = tmp_path / "bad.toml"
    path.write_text(text)
    with pytest.raises(ValueError):
        load(path)


def test_unknown_key(tmp_path: Path):
    text = Path("fixture.toml").read_text().replace('fixture_mode = true', 'fixture_mode = true\nunknown = true')
    path = tmp_path / "bad.toml"
    path.write_text(text)
    with pytest.raises(ValueError):
        load(path)


def test_no_plaintext_production(tmp_path: Path):
    text = Path("fixture.toml").read_text().replace('fixture_mode = true', 'fixture_mode = false')
    path = tmp_path / "bad.toml"
    path.write_text(text)
    with pytest.raises(ValueError):
        load(path)
