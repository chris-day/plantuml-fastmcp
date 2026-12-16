import hashlib
from io import BytesIO

import pytest
from PIL import Image, PngImagePlugin

from plantuml_fastmcp.policy import DiagramError, check_source, clean_png, clean_svg
from plantuml_fastmcp.renderer import encode


def test_source_hash_exact_bytes():
    source = "@startuml\nAlice -> Bob : café\n@enduml"
    raw, digest = check_source(source, 1000)
    assert digest == hashlib.sha256(raw).hexdigest()


@pytest.mark.parametrize("source", [
    "@startuml\n!include /etc/passwd\n@enduml",
    "@startuml\nAlice -> Bob\nnewpage\n@enduml",
    "@startuml\nAlice -> Bob : [[https://example.org]]\n@enduml",
    "@startuml\nAlice -> Bob\n@enduml\n@startuml\nx\n@enduml",
    "@startuml\nAlice -> Bob : @startuml hidden\n@enduml",
    "@startuml\n!includeurl https://example.org/a\n@enduml",
])
def test_rejected_sources(source):
    with pytest.raises(DiagramError):
        check_source(source, 1000)


def test_png_metadata_removed():
    im = Image.new("RGB", (2, 2), "white")
    meta = PngImagePlugin.PngInfo()
    meta.add_text("source", "SECRET")
    stream = BytesIO()
    im.save(stream, format="PNG", pnginfo=meta)
    data, width, height = clean_png(stream.getvalue(), 4)
    assert (width, height) == (2, 2)
    assert b"SECRET" not in data


@pytest.mark.parametrize("payload", [
    b'<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"><script/></svg>',
    b'<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"><a href="https://example.org"/></svg>',
    b'<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1" font-family="url(//example.org/font)"/>',
    b'<!DOCTYPE svg [<!ENTITY x SYSTEM "file:///etc/passwd">]><svg xmlns="http://www.w3.org/2000/svg" width="1" height="1">&x;</svg>',
])
def test_svg_rejects_active_content(payload):
    with pytest.raises(DiagramError) as caught:
        clean_svg(payload, 100)
    assert caught.value.code == "INVALID_OUTPUT"


def test_svg_strips_metadata():
    payload = b'<svg xmlns="http://www.w3.org/2000/svg" width="10px" height="20px" data-source="SECRET"><text x="1" y="2">label</text></svg>'
    output, width, height = clean_svg(payload, 1000)
    assert (width, height) == (10, 20)
    assert b"SECRET" not in output and b"label" in output


def test_encoding_known_vector():
    assert encode(b"@startuml\nAlice -> Bob : hello\n@enduml") == "SoWkIImgAStDuNBCoKnELT2rKt3AJrAmKiX8pSd9vt98pKi1IW80"
