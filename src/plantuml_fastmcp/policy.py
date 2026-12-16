"""Source and image boundary checks. No renderer supplied markup is trusted."""
from __future__ import annotations

import hashlib
from io import BytesIO
import re
import xml.etree.ElementTree as ET

from defusedxml import ElementTree as SafeET
from PIL import Image, ImageFile


class DiagramError(Exception):
    def __init__(self, code: str, message: str, line: int | None = None, retryable: bool = False):
        super().__init__(message)
        self.code, self.message, self.line, self.retryable = code, message, line, retryable


_FORBIDDEN = re.compile(
    r"(?i)(?:^\s*!(?:include|import|pragma|define|function|procedure|theme|log|dump|assert|if|while|foreach|$)|"
    r"^\s*(?:!|#include|newpage|@start(?!uml)|@end(?!uml))|"
    r"\b(?:file:|https?://|ftp:|data:|javascript:|<\s*(?:script|iframe|img|object|foreignObject)\b|"
    r"<\s*link\b|\[\[|\b(?:sprite|salt|ditaa|latex)\b))"
)


def check_source(source: str, max_bytes: int) -> tuple[bytes, str]:
    if not isinstance(source, str):
        raise DiagramError("INVALID_SOURCE", "source must be text")
    try:
        data = source.encode("utf-8", "strict")
    except UnicodeError:
        raise DiagramError("INVALID_SOURCE", "source must be valid UTF-8") from None
    if not data or len(data) > max_bytes:
        raise DiagramError("LIMIT_EXCEEDED", "source size is outside allowed limits")
    if "\x00" in source or "\r" in source:
        raise DiagramError("INVALID_SOURCE", "source contains a disallowed character")
    lines = source.splitlines()
    if not lines or lines[0].strip() != "@startuml" or lines[-1].strip() != "@enduml":
        raise DiagramError("INVALID_SOURCE", "one complete @startuml block is required")
    if sum(line.strip().lower() == "@startuml" for line in lines) != 1 or sum(line.strip().lower() == "@enduml" for line in lines) != 1:
        raise DiagramError("INVALID_SOURCE", "exactly one diagram is required")
    if not any(line.strip() for line in lines[1:-1]):
        raise DiagramError("INVALID_SOURCE", "diagram is empty")
    for number, line in enumerate(lines[1:-1], 2):
        if _FORBIDDEN.search(line) or re.search(r"(?i)@(?:start|end)uml", line):
            raise DiagramError("UNSUPPORTED_FEATURE", "source feature is not supported", number)
    return data, hashlib.sha256(data).hexdigest()


def clean_png(data: bytes, max_pixels: int) -> tuple[bytes, int, int]:
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise DiagramError("INVALID_OUTPUT", "renderer returned invalid PNG")
    try:
        Image.MAX_IMAGE_PIXELS = max_pixels
        ImageFile.LOAD_TRUNCATED_IMAGES = False
        with Image.open(BytesIO(data)) as im:
            im.load()
            if im.format != "PNG" or im.width * im.height > max_pixels:
                raise ValueError()
            width, height = im.size
            clean = im.convert("RGBA")
        out = BytesIO()
        clean.save(out, format="PNG")
        return out.getvalue(), width, height
    except Exception:
        raise DiagramError("INVALID_OUTPUT", "renderer returned invalid PNG") from None


_TAGS = {"svg", "g", "path", "rect", "circle", "ellipse", "line", "polyline", "polygon", "text", "tspan", "defs", "marker", "linearGradient", "radialGradient", "stop", "title", "desc", "use", "clipPath"}
_ATTRS = {"version", "width", "height", "viewBox", "x", "y", "x1", "y1", "x2", "y2", "cx", "cy", "r", "rx", "ry", "d", "points", "transform", "fill", "stroke", "stroke-width", "stroke-dasharray", "stroke-linecap", "stroke-linejoin", "stroke-miterlimit", "opacity", "fill-opacity", "stroke-opacity", "font-family", "font-size", "font-weight", "font-style", "text-anchor", "dominant-baseline", "id", "class", "marker-start", "marker-mid", "marker-end", "gradientUnits", "gradientTransform", "offset", "stop-color", "stop-opacity", "orient", "markerWidth", "markerHeight", "refX", "refY", "preserveAspectRatio", "clip-path", "href", "textLength", "lengthAdjust", "zoomAndPan", "contentStyleType"}
_LOCAL_REF = re.compile(r"url\(#[A-Za-z_][\w.-]*\)|#[A-Za-z_][\w.-]*")
_DIM = re.compile(r"^\d+(?:\.\d+)?(?:px|pt)?$")


def clean_svg(data: bytes, max_pixels: int) -> tuple[bytes, int, int]:
    try:
        root = SafeET.fromstring(data)
        if root.tag != "{http://www.w3.org/2000/svg}svg":
            raise ValueError()
        for el in root.iter():
            tag = el.tag.rsplit("}", 1)[-1]
            if tag not in _TAGS:
                raise ValueError()
            style = el.attrib.pop("style", "")
            for item in filter(None, style.split(";")):
                name, sep, value = item.partition(":")
                name, value = name.strip(), value.strip()
                if not sep or name not in {"stroke", "stroke-width", "stroke-dasharray", "stroke-linecap", "stroke-linejoin", "stroke-miterlimit", "fill", "fill-opacity", "opacity"} or not re.fullmatch(r"[\w#.,() %+-]+", value):
                    if name == "width" or name == "height" or name == "background":
                        continue
                    raise ValueError()
                el.set(name, value)
            for attr, value in list(el.attrib.items()):
                if attr.startswith("data-"):
                    del el.attrib[attr]
                    continue
                key = attr.rsplit("}", 1)[-1] if attr.startswith("{http://www.w3.org/1999/xlink}") else attr
                if key not in _ATTRS or key.startswith("on"):
                    raise ValueError()
                reference_keys = {"href", "marker-start", "marker-mid", "marker-end", "fill", "stroke", "clip-path"}
                if "url(" in value and key not in reference_keys:
                    raise ValueError()
                if key in reference_keys and ("url(" in value or key == "href"):
                    if not _LOCAL_REF.fullmatch(value):
                        raise ValueError()
                if re.search(r"(?i)(?:javascript:|https?:|data:|file:|@import|expression\s*\()", value):
                    raise ValueError()
        width_raw, height_raw = root.get("width", ""), root.get("height", "")
        if not _DIM.fullmatch(width_raw) or not _DIM.fullmatch(height_raw):
            raise ValueError()
        width, height = int(float(re.sub(r"[a-z]+$", "", width_raw))), int(float(re.sub(r"[a-z]+$", "", height_raw)))
        if width <= 0 or height <= 0 or width * height > max_pixels:
            raise ValueError()
        result = ET.tostring(root, encoding="utf-8", xml_declaration=True)
        SafeET.fromstring(result)
        return result, width, height
    except Exception:
        raise DiagramError("INVALID_OUTPUT", "renderer returned unsafe SVG") from None
