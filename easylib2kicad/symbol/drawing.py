"""
Conversion of the drawings of an EasyEDA symbol to a KiCad one.
"""

import logging
import re
from math import degrees

from ..easyeda.arcs import find_arc
from ..easyeda.shapes import Fields, get_kind
from ..easyeda.svg import parse_arc, parse_points, path_to_points
from ..easyeda.units import to_position
from ..geometry import get_bounds
from ..kicad.kicad_sym import Arc, Circle, Pin, Polyline, Rectangle, Text, Unit
from .field_layout import text_width
from .pins import PIN, get_pin_line, get_symbol_origin, read_pin

FIELDS = {
    "R": Fields({"x": 1, "y": 2, "width": 5, "height": 6}, {"style": 9}),
    "E": Fields({"x": 1, "y": 2, "radius": 3}),
    "PL": Fields(texts={"points": 1, "style": 4}),
    "PG": Fields(texts={"points": 1}),
    "PT": Fields(texts={"path": 1}),
    "A": Fields(texts={"path": 1}),
    "AR": Fields(texts={"path": 6}),
    "T": Fields(
        {"x": 2, "y": 3, "rotation": 4},
        {"font_size": 7, "text": 12, "display": 13, "anchor": 14},
    ),
}

HIDDEN, DISPLAYED = "0", "1"
LINE_STYLES = {"1": "dash", "2": "dot"}  # "default" for the other ones
PIN_TYPES = {"1": "input", "2": "output", "3": "bidirectional", "4": "power_in"}
DEFAULT_PIN_LENGTH = 2.54  # mm

# Without unit, the size of a font is in pixels
FONT_SIZE = re.compile(r"\s*(\d+\.?\d*|\.\d+)\s*(pt)?")
POINTS_PER_PIXEL = 0.75
TEXT_SIZE = to_position(7)  # mm, for the texts whose size is not given
PIN_TEXT_SIZE = 1  # mm, same thing for the pins

# KiCad draws the other side of the circle for the arcs of 180° and more
MAX_ARC_ANGLE = 175
# Number of points of an arc that are used to find its extent
ARC_POINTS = 33


class SymbolDrawing:
    """
    Convert the shapes of EasyEDA to the units of a KiCad symbol.

    The other attributes are the ones that `field_layout` needs to place the fields.
    """

    def __init__(self):
        self.units = []
        self.graphics = []  # Box of each drawing
        self.pins = []
        self.show_pin_names = False
        self.show_pin_numbers = False
        self._origin = (0, 0)  # origin of the last unit, in EasyEDA units

    def add_unit(self, name, data):
        """Add a unit, from the "dataStr" of a symbol of EasyEDA"""
        draw_functions = {
            "R": self._draw_rectangle,
            "E": self._draw_circle,
            "PL": self._draw_lines,
            "PG": self._draw_polygon,
            "PT": self._draw_path,
            "A": self._draw_arc,
            "AR": self._draw_arrow,
            "T": self._draw_text,
        }
        self._origin = tuple(float(coord) for coord in get_symbol_origin(data))
        self.units.append(Unit(name))
        for shape in data["shape"]:
            kind = get_kind(shape)
            if kind == PIN:
                self._add_pin(shape)
            elif kind in draw_functions:
                draw_functions[kind](FIELDS[kind].read(shape))
            else:
                logging.warning(f"symbol : unexpected shape {kind}, ignored")

    def _to_mm(self, points):
        # The Y axis goes up in KiCad
        origin_x, origin_y = self._origin
        return [
            (to_position(x - origin_x), to_position(origin_y - y)) for x, y in points
        ]

    def _add(self, points, *nodes):
        """Add what draws a shape, whose extent is the one of the points"""
        self.units[-1].nodes += nodes
        self.graphics.append(get_bounds(points))

    def _draw_rectangle(self, shape):
        start, end = self._to_mm(
            [(shape.x, shape.y), (shape.x + shape.width, shape.y + shape.height)]
        )
        self._add([start, end], Rectangle(start, end, _get_line_style(shape.style)))

    def _draw_circle(self, shape):
        ((x, y),) = self._to_mm([(shape.x, shape.y)])
        radius = to_position(shape.radius)
        extent = [(x - radius, y - radius), (x + radius, y + radius)]
        self._add(extent, Circle((x, y), radius))

    def _draw_lines(self, shape):
        self._add_polyline(parse_points(shape.points), False, shape.style)

    def _draw_polygon(self, shape):
        self._add_polyline(parse_points(shape.points), True)

    def _draw_path(self, shape):
        is_closed = "Z" in shape.path.upper()
        self._add_polyline(path_to_points(shape.path), is_closed)

    def _draw_arrow(self, shape):
        self._add_polyline(path_to_points(shape.path), True)

    def _add_polyline(self, points, is_closed, style=""):
        if not points:
            return
        points = self._to_mm(points)
        if is_closed:
            points.append(points[0])
        self._add(points, Polyline(points, is_closed, _get_line_style(style)))

    def _draw_arc(self, shape):
        arguments = parse_arc(shape.path)
        if arguments is None:
            logging.error(f"symbol : unexpected arc {shape.path}, ignored")
            return
        arc = find_arc(*arguments)
        if arc is None:
            return

        extent = self._to_mm(
            arc.point_at(i / (ARC_POINTS - 1)) for i in range(ARC_POINTS)
        )
        parts = 2 if abs(degrees(arc.angle)) > MAX_ARC_ANGLE else 1
        points = self._to_mm(
            arc.point_at(i / (2 * parts)) for i in range(2 * parts + 1)
        )
        arcs = [Arc(*points[i : i + 3]) for i in range(0, 2 * parts, 2)]
        self._add(extent, *arcs)

    def _draw_text(self, shape):
        if shape.display == HIDDEN:
            return
        ((x, y),) = self._to_mm([(shape.x, shape.y)])
        size = _get_font_size(shape.font_size, TEXT_SIZE)

        # The rotation of EasyEDA is clockwise. A text of KiCad can not be upside down,
        # so it is written on the other sides of its position instead.
        quarters = round(shape.rotation / 90) % 4
        is_vertical, is_upside_down = quarters in (1, 3), quarters in (1, 2)
        # Side of the position where the text is : 1 after it, -1 before, 0 on both
        side = {"middle": 0, "end": -1}.get(shape.anchor, 1)
        if is_upside_down:
            side = -side
        justify = {1: "left ", 0: "", -1: "right "}[side]
        justify += "top" if is_upside_down else "bottom"

        length = text_width(shape.text, size)
        start = (side - 1) * length / 2
        corners = [(start, -size), (start + length, size)]
        if is_vertical:
            corners = [(across, along) for along, across in corners]
        self._add(
            [(x + dx, y + dy) for dx, dy in corners],
            Text(shape.text, (x, y), size, justify, is_vertical),
        )

    def _add_pin(self, shape):
        parts = read_pin(shape)
        pin, name, number = parts.pin, parts.name, parts.number
        # The first number is a copy of the name of the pin for some connectors, e.g.
        # C54408 : the one that is displayed is right
        number_text = number.text or pin.number
        # Some names have several lines, e.g. the ones of C1558305
        name_text = " ".join(name.text.splitlines())

        position = pin.x, pin.y
        rotation, length = get_pin_line(parts.line.path, position, pin.rotation)
        if length is None:
            logging.warning(
                f"symbol : the length of the pin {number_text} ({name_text}) is "
                f"unknown, {DEFAULT_PIN_LENGTH} mm is used"
            )
            length = DEFAULT_PIN_LENGTH
        else:
            length = to_position(length)

        symbols = [("inverted", parts.dot), ("clock", parts.clock)]
        style = "_".join(word for word, part in symbols if part.display == DISPLAYED)
        kicad_pin = Pin(
            *self._to_mm([position]),
            rotation,
            length,
            name_text,
            _get_font_size(name.font_size, PIN_TEXT_SIZE),
            number_text,
            _get_font_size(number.font_size, PIN_TEXT_SIZE),
            kind=PIN_TYPES.get(pin.type, "unspecified"),
            style=style or "line",
        )
        self.units[-1].nodes.append(kicad_pin)
        self.pins.append(kicad_pin)
        self.show_pin_names |= name.display != HIDDEN
        self.show_pin_numbers |= number.display != HIDDEN


def _get_line_style(style):
    return LINE_STYLES.get(style, "default")


def _get_font_size(text, default):
    """Convert the size of a font of EasyEDA, e.g. "7pt" or "10", to mm"""
    size = FONT_SIZE.match(text)
    if not size:
        return default
    return to_position(float(size[1]) * (1 if size[2] else POINTS_PER_PIXEL))
