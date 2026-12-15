"""Drawings arrive as SVG written by a model, so they are treated as untrusted: only plain shapes get through."""

import re
from xml.etree import ElementTree as ET

SVG = "http://www.w3.org/2000/svg"
MAX_CHARS = 300_000
SHAPES = frozenset(
    """
svg g defs path rect circle ellipse line polyline polygon linearGradient radialGradient stop clipPath
mask pattern use filter feBlend feColorMatrix feComponentTransfer feFuncR feFuncG feFuncB feFuncA
feComposite feConvolveMatrix feDiffuseLighting feDisplacementMap feDistantLight feDropShadow feFlood
feGaussianBlur feMerge feMergeNode feMorphology feOffset fePointLight feSpecularLighting feSpotLight
feTile feTurbulence
""".split()  # noqa: SIM905  readable as text
)
OUTSIDE_REFERENCE = re.compile(r"url\(\s*(?!['\"]?#)|@import|expression\(|javascript:", re.IGNORECASE)

ET.register_namespace("", SVG)


class BadDrawing(ValueError):
    """The drawing cannot be used. The message is sent back to the model."""


def clean(text: str, width: int, height: int) -> str:
    """Returns the drawing with everything but shapes removed, sized to the frame."""
    root = _parse(text)
    if _name(root) != "svg":
        raise BadDrawing("The answer must be one <svg> element")
    if root.get("viewBox") != f"0 0 {width} {height}":
        raise BadDrawing(f'The viewBox must be "0 0 {width} {height}"')
    _strip(root)
    if sum(1 for _ in root.iter()) < 8:
        raise BadDrawing("The drawing is nearly empty")
    root.set("width", str(width))
    root.set("height", str(height))
    return ET.tostring(root, encoding="unicode")


def without(text: str, group_id: str) -> str:
    """The drawing without one named group."""
    root = _parse(text)
    found = False
    for parent in root.iter():
        for child in list(parent):
            if child.get("id") == group_id:
                parent.remove(child)
                found = True
    if not found:
        raise BadDrawing(f'The drawing needs a group with id="{group_id}"')
    return ET.tostring(root, encoding="unicode")


def _parse(text: str) -> ET.Element:
    if len(text) > MAX_CHARS:
        raise BadDrawing("The drawing is too large. Use fewer shapes.")
    if "<!" in text.replace("<!--", ""):
        raise BadDrawing("No DOCTYPE or ENTITY declarations")
    try:
        return ET.fromstring(text.strip())  # noqa: S314  declarations, the risky part of XML, are refused above
    except ET.ParseError as e:
        raise BadDrawing(f"The SVG is not valid XML: {e}") from e


def _strip(element: ET.Element) -> None:
    for key, value in list(element.attrib.items()):
        name = key.rsplit("}", 1)[-1].lower()
        outside_link = name == "href" and not value.startswith("#")
        if name.startswith("on") or outside_link or OUTSIDE_REFERENCE.search(value):
            del element.attrib[key]
    for child in list(element):
        if _name(child) in SHAPES:
            _strip(child)
        else:
            element.remove(child)


def _name(element: ET.Element) -> str:
    return element.tag.rsplit("}", 1)[-1] if isinstance(element.tag, str) else ""
