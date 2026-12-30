"""
Symbols of KiCad (.kicad_sym), with the kinds of drawings that easylib2kicad needs.

They are written in the format of KiCad 6, that all the later versions can open :
https://dev-docs.kicad.org/en/file-formats/sexpr-symbol-lib/

A library is a folder (.kicad_symdir), with one file for each symbol. All the dimensions
are in mm and the angles in degrees. The Y axis goes up.
"""

from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass, field

from .sexpr import Point, expression, quote, write_points

FORMAT_VERSION = 20210201
HEADER = f"(kicad_symbol_lib (version {FORMAT_VERSION}) (generator easylib2kicad)"

STRING = re.compile(r'"(?:[^"\\]|\\.)*"', re.DOTALL)
STRING_OR_PARENTHESIS = re.compile(STRING.pattern + "|[()]", re.DOTALL)


@dataclass
class Rectangle:
    """Filled rectangle, from two opposite corners"""

    start: Point
    end: Point
    style: str = "default"  # or "dash", "dot"

    def serialize(self):
        return expression(
            "rectangle",
            expression("start", *self.start),
            expression("end", *self.end),
            _write_stroke(self.style),
            _write_fill(True),
        )


@dataclass
class Circle:
    """Filled circle"""

    center: Point
    radius: float

    def serialize(self):
        return expression(
            "circle",
            expression("center", *self.center),
            expression("radius", self.radius),
            _write_stroke(),
            _write_fill(True),
        )


@dataclass
class Polyline:
    points: list[Point]
    is_filled: bool = False
    style: str = "default"  # or "dash", "dot"

    def serialize(self):
        return expression(
            "polyline",
            write_points(self.points),
            _write_stroke(self.style),
            _write_fill(self.is_filled),
        )


@dataclass
class Arc:
    """Arc of less than 180 degrees : KiCad draws the other side of the circle above"""

    start: Point
    mid: Point
    end: Point

    def serialize(self):
        return expression(
            "arc",
            expression("start", *self.start),
            expression("mid", *self.mid),
            expression("end", *self.end),
            _write_stroke(),
            _write_fill(False),
        )


@dataclass
class Text:
    text: str
    at: Point
    size: float
    justify: str = ""  # e.g. "left bottom", centered by default
    is_vertical: bool = False

    def serialize(self):
        return expression(
            "text",
            quote(self.text),
            # This angle is in tenths of a degree
            expression("at", *self.at, 900 if self.is_vertical else 0),
            _write_effects(self.size, self.justify),
        )


@dataclass
class Pin:
    """Pin, from its connection point to the body of the symbol"""

    at: Point
    rotation: int  # 0 if the body is on the right of the connection point
    length: float
    name: str
    name_size: float
    number: str
    number_size: float
    kind: str = "unspecified"
    style: str = "line"

    def __post_init__(self):
        self.at = Point(*self.at)

    def serialize(self):
        return expression(
            "pin",
            self.kind,
            self.style,
            expression("at", *self.at, self.rotation),
            expression("length", self.length),
            expression("name", quote(self.name), _write_effects(self.name_size)),
            expression("number", quote(self.number), _write_effects(self.number_size)),
        )


@dataclass
class Property:
    """Field of a symbol"""

    name: str
    text: str
    at: Point
    size: float
    justify: str = ""  # "right", centered by default
    is_italic: bool = False
    is_hidden: bool = False

    def serialize(self, number):
        return expression(
            "property",
            quote(self.name),
            quote(self.text),
            expression("id", number),
            expression("at", *self.at, 0),
            _write_effects(self.size, self.justify, self.is_italic, self.is_hidden),
        )


@dataclass
class Unit:
    """Part of a symbol. Its name is the one of the symbol, followed by _1_1, _2_1..."""

    name: str
    nodes: list = field(default_factory=list)

    def serialize(self):
        lines = [f"(symbol {quote(self.name)}"]
        lines += [f"  {node.serialize()}" for node in self.nodes]
        return "\n    ".join([*lines, ")"])


@dataclass
class Symbol:
    name: str
    properties: list[Property]
    units: list[Unit]
    show_pin_names: bool = True
    show_pin_numbers: bool = True

    def serialize(self):
        settings = ["(in_bom yes)", "(on_board yes)"]
        if not self.show_pin_numbers:
            settings.insert(0, "(pin_numbers hide)")
        if not self.show_pin_names:
            settings.insert(0, "(pin_names hide)")
        lines = [f"(symbol {quote(self.name)} {' '.join(settings)}"]
        lines += [f"  {item.serialize(i)}" for i, item in enumerate(self.properties)]
        lines += [f"  {unit.serialize()}" for unit in self.units]
        return "\n  ".join([*lines, ")"])


def _write_effects(size, justify="", is_italic=False, is_hidden=False):
    """Write the font and the position of a text"""
    font = [expression("size", size, size)]
    if is_italic:
        font.append("italic")
    effects = [expression("font", *font)]
    if justify:
        effects.append(expression("justify", justify))
    if is_hidden:
        effects.append("hide")
    return expression("effects", *effects)


def _write_stroke(style="default"):
    return expression(
        "stroke",
        expression("width", 0),
        expression("type", style),
        expression("color", 0, 0, 0, 0),
    )


def _write_fill(is_filled):
    return expression("fill", expression("type", "background" if is_filled else "none"))


def find_symbol(library, name):
    """
    Return the start and the end of a symbol in the content of a library, or None.

    The layout of the file does not matter, as KiCad changes it when it saves a library.
    """
    # the name can hold characters that are special in a regex : "(", "+"...
    for symbol in re.finditer(rf'\(\s*symbol\s+"{re.escape(name)}"', library):
        # The parentheses that are in a string do not count
        before = STRING.sub("", library[: symbol.start()])
        if before.count("(") - before.count(")") != 1:
            # Only the symbols are directly in (kicad_symbol_lib ...) : this is a unit
            continue

        depth = 0
        for token in STRING_OR_PARENTHESIS.finditer(library, symbol.start()):
            depth += {"(": 1, ")": -1}.get(token[0], 0)
            if depth == 0:
                return symbol.start(), token.end()
    return None


def update_file(path, name, symbol, skip_existing):
    """
    Write a symbol in its file, or replace it if it is already there.

    symbol : text of the symbol, "(symbol "name" ...)"

    The user can have added other symbols to the file, so they are not modified.
    """
    if os.path.isfile(path):
        # Without newline="", Python would change the ends of the lines
        with open(path, encoding="utf-8", newline="") as f:
            library = f.read()
    else:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        library = f"{HEADER}\n)\n"

    position = find_symbol(library, name)
    if position and skip_existing:
        logging.info(f"symbol {name} already exists in {path}, skipped")
        return
    if position:
        start, end = position
    else:
        start = end = library.rindex(")")
        symbol = f"  {symbol}\n"

    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(library[:start] + symbol + library[end:])
    logging.info(f"symbol {name} {'replaced' if position else 'added'} in {path}")
