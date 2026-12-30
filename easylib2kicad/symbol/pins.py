"""
Pins of the symbols of EasyEDA.
"""

import math
import re
from types import SimpleNamespace

from ..easyeda.shapes import Fields, get_kind

PIN = "P"  # kind of these shapes
# Parts of a pin, separated by "^^"
PIN_PARTS = {
    "pin": Fields({"x": 4, "y": 5}, {"type": 2, "number": 3, "rotation": 6}),
    "connection": Fields(),  # same position as the pin
    "line": Fields(texts={"path": 0}),
    "name": Fields(texts={"display": 0, "text": 4, "font_size": 7}),
    "number": Fields(texts={"display": 0, "text": 4, "font_size": 7}),
    "dot": Fields(texts={"display": 0}),  # inversion circle
    "clock": Fields(texts={"display": 0}),  # clock symbol
}

# In EasyEDA units, 10 of them are 2.54 mm
PIN_GRID = 5
MAX_ORIGIN_DISTANCE = 100

# Line of a pin, e.g. "M 350 290 h 20" or "M350,290h20"
PIN_LINE = re.compile(r"M\s*(-?[\d.]+)[\s,]+(-?[\d.]+)\s*([hv])\s*(-?[\d.]+)\s*$")


def read_pin(shape):
    """Return the fields of the parts of a pin, e.g. `read_pin(shape).name.text`"""
    parts = shape.split("^^") + [""] * len(PIN_PARTS)
    return SimpleNamespace(
        **{name: PIN_PARTS[name].read(part) for name, part in zip(PIN_PARTS, parts)}
    )


def get_pin_line(path, position, rotation):
    """
    Return the direction of a pin, from its connection point to the body of the symbol,
    and its length in EasyEDA units, or None if it is unknown.

    path : drawing of the pin
    position : its connection point (x, y)
    rotation : the one that EasyEDA gives, as a text that can be empty

    The direction is read from the line of the pin, which can start at either of its
    ends. The rotation that EasyEDA gives is the opposite one for some components (e.g.
    C89358), so it is only used if there is no such line.
    """
    line = PIN_LINE.search(path)
    if not line or not float(line[4]):
        direction = (round(float(rotation or 0)) + 180) % 360
        return direction, abs(float(line[4])) if line else None

    length = float(line[4])
    start = float(line[1]), float(line[2])
    connection_point = tuple(float(coord) for coord in position)
    starts_at_body = math.dist(start, connection_point) > abs(length) / 2

    # The y axis points down in EasyEDA, up in the KiCad symbols
    direction = 0 if line[3] == "h" else 270
    if (length < 0) != starts_at_body:
        direction = (direction + 180) % 360
    return direction, abs(length)


def get_symbol_origin(symbol_data):
    """
    Return the (x, y) EasyEDA coordinates to use as the origin of the KiCad symbol, from
    the "dataStr" of the EasyEDA symbol.

    This is the origin given by EasyEDA, unless it is far away from the pins. The origin
    is then a leftover of the EasyEDA canvas (e.g. C46550402, C3019067), and the center
    of the pins is used instead.
    """
    origin = tuple(float(symbol_data["head"][axis]) for axis in "xy")

    shapes = [shape for shape in symbol_data["shape"] if get_kind(shape) == PIN]
    pins = [(pin.x, pin.y) for pin in (read_pin(shape).pin for shape in shapes)]
    if not pins:
        return origin

    bounds = [(min(axis), max(axis)) for axis in zip(*pins)]
    if all(
        low - MAX_ORIGIN_DISTANCE <= position <= high + MAX_ORIGIN_DISTANCE
        for position, (low, high) in zip(origin, bounds)
    ):
        return origin

    # Stay a whole number of grid steps away from the first pin, to keep the pins on the
    # KiCad grid
    return tuple(
        pin + round(((low + high) / 2 - pin) / PIN_GRID) * PIN_GRID
        for pin, (low, high) in zip(pins[0], bounds)
    )
