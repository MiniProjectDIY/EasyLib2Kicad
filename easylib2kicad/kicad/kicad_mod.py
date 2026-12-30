"""
Footprints of KiCad (.kicad_mod), with the kinds of drawings that easylib2kicad needs.

They are written in the format of KiCad 6, that all the later versions can open :
https://dev-docs.kicad.org/en/file-formats/sexpr-footprint/

All the dimensions are in mm and the angles in degrees. The Y axis goes down, except the
one of the 3D models.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .sexpr import Point, expression, quote, write_points

FORMAT_VERSION = 20211014


@dataclass
class Drawing:
    """Base of the drawings that have a line"""

    layer: str
    width: float

    def _write(self, name, *values, fill=None):
        style = [expression("layer", quote(self.layer))]
        style.append(expression("width", self.width))
        if fill:
            style.append(expression("fill", fill))
        return expression(name, *values, *style)


@dataclass
class Line(Drawing):
    start: Point
    end: Point

    def __post_init__(self):
        self.start, self.end = Point(*self.start), Point(*self.end)

    def serialize(self):
        start, end = expression("start", *self.start), expression("end", *self.end)
        return self._write("fp_line", start, end)


@dataclass
class Rectangle(Line):
    """Rectangle that is not filled, from two opposite corners"""

    def serialize(self):
        start, end = expression("start", *self.start), expression("end", *self.end)
        return self._write("fp_rect", start, end, fill="none")


@dataclass
class Arc(Drawing):
    start: Point
    mid: Point
    end: Point

    def __post_init__(self):
        self.start, self.mid = Point(*self.start), Point(*self.mid)
        self.end = Point(*self.end)

    def serialize(self):
        return self._write(
            "fp_arc",
            expression("start", *self.start),
            expression("mid", *self.mid),
            expression("end", *self.end),
        )


@dataclass
class Circle(Drawing):
    """Circle that is not filled"""

    center: Point
    radius: float

    def __post_init__(self):
        self.center = Point(*self.center)

    def serialize(self):
        x, y = self.center
        center, end = (
            expression("center", x, y),
            expression("end", x + self.radius, y),
        )
        return self._write("fp_circle", center, end, fill="none")


@dataclass
class Polygon(Drawing):
    points: list[Point]
    is_filled: bool = True

    def __post_init__(self):
        self.points = [Point(*point) for point in self.points]

    def serialize(self):
        fill = "solid" if self.is_filled else "none"
        return self._write("fp_poly", write_points(self.points), fill=fill)


@dataclass
class Text:
    """Text, that is centered on its position"""

    text: str
    at: Point
    layer: str
    kind: str = "user"  # or "reference", "value"
    size: float = 1
    thickness: float = 0.15
    rotation: float = 0
    is_mirrored: bool = False

    def __post_init__(self):
        self.at = Point(*self.at)

    def serialize(self):
        size = expression("size", self.size, self.size)
        font = expression("font", size, expression("thickness", self.thickness))
        effects = [font, "(justify mirror)"] if self.is_mirrored else [font]
        return expression(
            "fp_text",
            self.kind,
            quote(self.text),
            _position(self.at, self.rotation),
            expression("layer", quote(self.layer)),
            expression("effects", *effects),
        )


@dataclass
class Pad:
    """
    Pad, or hole without copper.

    The outline of a pad with a custom shape is relative to its position, and is turned
    with the pad. The position has to be on the copper.
    """

    number: str
    kind: str  # "smd", "thru_hole" or "np_thru_hole"
    shape: str  # "rect", "circle", "oval" or "custom"
    at: Point
    size: Point
    layers: tuple[str, ...]
    drill: Point | None = None  # two dimensions, that are not the same for a slot
    rotation: float = 0
    outline: list[Point] = field(default_factory=list)

    def __post_init__(self):
        self.at, self.size = Point(*self.at), Point(*self.size)
        self.drill = self.drill and Point(*self.drill)
        self.outline = [Point(*point) for point in self.outline]

    def serialize(self):
        values = [
            quote(self.number),
            self.kind,
            self.shape,
            _position(self.at, self.rotation),
            expression("size", *self.size),
        ]
        if self.drill:
            x, y = self.drill
            drill = [x] if x == y else ["oval", x, y]
            values.append(expression("drill", *drill))
        values.append(expression("layers", *map(quote, self.layers)))
        if self.shape == "custom":
            outline = f"(gr_poly {write_points(self.outline)} (width 0) (fill yes))"
            values.append("(options (clearance outline) (anchor circle))")
            values.append(expression("primitives", outline))
        return expression("pad", *values)


@dataclass
class Model:
    """3D model. The Y and Z axes go up."""

    path: str
    offset: tuple[float, float, float]
    rotation: tuple[float, float, float]

    def serialize(self):
        return expression(
            "model",
            quote(self.path),
            expression("offset", expression("xyz", *self.offset)),
            expression("scale", expression("xyz", 1, 1, 1)),
            expression("rotate", expression("xyz", *self.rotation)),
        )


@dataclass
class Footprint:
    name: str
    description: str = ""
    tags: str = ""
    kind: str = "smd"  # or "through_hole"
    nodes: list = field(default_factory=list)

    def append(self, node):
        self.nodes.append(node)

    def serialize(self):
        lines = [
            f"(footprint {quote(self.name)} (version {FORMAT_VERSION}) "
            "(generator easylib2kicad)",
            expression("layer", quote("F.Cu")),
            expression("descr", quote(self.description)),
            expression("tags", quote(self.tags)),
            expression("attr", self.kind),
            *(node.serialize() for node in self.nodes),
        ]
        return "\n  ".join(lines) + "\n)\n"


def _position(at, rotation):
    return expression("at", *at, *([rotation] if rotation % 360 else []))
