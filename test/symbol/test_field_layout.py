"""
Unit tests for the placement of the fields of the symbols.

They must not be on top of the drawings, nor of each other.
"""

from types import SimpleNamespace

import pytest

from easylib2kicad.geometry import Box
from easylib2kicad.kicad.kicad_sym import Pin
from easylib2kicad.symbol.field_layout import (
    FIELD_CLEARANCE,
    FIELD_SIZE,
    layout_fields,
    text_width,
)

HIDDEN_FIELDS = ["LCSC", "Footprint", "Datasheet", "MPN"]


def make_symbol(graphics=(), pins=(), show_names=False, show_numbers=False):
    return SimpleNamespace(
        graphics=list(graphics),
        pins=list(pins),
        show_pin_names=show_names,
        show_pin_numbers=show_numbers,
    )


def make_pin(x, y, rotation, length=2.54):
    return Pin((x, y), rotation, length, "NAME", 1, "12", 1)


def field_box(position, text):
    width = text_width(text, FIELD_SIZE)
    x1 = position.x - (width if position.justify == "right" else width / 2)
    half_height = FIELD_SIZE / 2
    return Box(x1, position.y - half_height, x1 + width, position.y + half_height)


def gap(a, b):
    """Distance between two boxes, negative if they overlap"""
    return max(a.x1 - b.x2, b.x1 - a.x2, a.y1 - b.y2, b.y1 - a.y2)


def test_fields_are_centered_around_a_body_without_vertical_pins():
    body = Box(-5.08, -7.62, 5.08, 7.62)
    pins = [make_pin(-7.62, 0, 0), make_pin(7.62, 0, 180)]

    positions = layout_fields(make_symbol([body], pins), "U", "LM358", HIDDEN_FIELDS)

    assert positions["Reference"] == (0, pytest.approx(8.89), None)
    assert positions["Value"] == (0, pytest.approx(-8.89), None)


def test_visible_fields_are_moved_to_the_left_of_vertical_pins():
    body = Box(0, -2.54, 2.54, 2.54)
    pins = [make_pin(2.54, 5.08, 270), make_pin(2.54, -5.08, 90)]

    positions = layout_fields(make_symbol([body], pins), "U", "MMBT3904", HIDDEN_FIELDS)

    for name, text in (("Reference", "U100"), ("Value", "MMBT3904")):
        assert positions[name].justify == "right"
        box = field_box(positions[name], text)
        assert box.x2 <= 2.54 - FIELD_CLEARANCE
        assert gap(box, body) >= FIELD_CLEARANCE


def test_visible_pin_numbers_are_avoided():
    body = Box(-5.08, -2.54, 5.08, 2.54)
    pins = [make_pin(0, 5.08, 270)]

    hidden = layout_fields(make_symbol([body], pins), "U", "X", [])
    shown = layout_fields(make_symbol([body], pins, show_numbers=True), "U", "X", [])

    # the number of a vertical pin is drawn on its left
    assert shown["Reference"].x < hidden["Reference"].x


def test_vertical_pins_out_of_the_way_do_not_move_the_fields():
    body = Box(-12.7, -2.54, 12.7, 2.54)
    pins = [make_pin(-10.16, 5.08, 270), make_pin(10.16, 5.08, 270)]

    positions = layout_fields(make_symbol([body], pins), "U", "X", [])

    assert positions["Reference"].x == 0
    assert positions["Reference"].justify is None


def test_hidden_fields_are_stacked_in_a_centered_column_under_the_symbol():
    body = Box(0, -2.54, 5.08, 2.54)
    pins = [make_pin(2.54, -7.62, 90, 5.08)]
    names = HIDDEN_FIELDS

    positions = layout_fields(make_symbol([body], pins), "R", "10k", names)

    column = [positions[name] for name in names]
    assert {(p.x, p.justify) for p in column} == {(2.54, None)}
    assert column[0].y + FIELD_SIZE / 2 <= -7.62 - FIELD_CLEARANCE
    for upper, lower in zip(column, column[1:]):
        assert upper.y - lower.y == pytest.approx(2.54)


def test_symbol_without_drawing():
    positions = layout_fields(make_symbol(), "U", "X", HIDDEN_FIELDS)

    rows = [positions[name].y for name in ["Reference", "Value", *HIDDEN_FIELDS]]
    assert rows == sorted(rows, reverse=True)
    assert len(set(rows)) == len(rows)
