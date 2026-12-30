"""
Unit tests for the pins and the origin of the symbols.

The data are the ones of real components, as sent by EasyEDA.
"""

import pytest

from easylib2kicad.easyeda.units import to_mm
from easylib2kicad.symbol.pins import get_pin_line, get_symbol_origin

from .shapes import get_data


@pytest.mark.parametrize(
    "point, easyeda_rotation, line, expected",
    [
        # usual pins, on the left (C8734) and on the right of the symbol
        ((315, 185), "180", "M315,185h10", 0),
        ((450, 310), "0", "M 450 310 h -10", 180),
        # the line starts at the body of the symbol (C14663 and C390130)
        ((-20, 0), "180", "M -10 0 h -10", 0),
        ((20, 0), "0", "M 10 0 h 10", 180),
        ((390, 300), "90", "M 390 310 v -10", 270),
        ((390, 340), "270", "M 390 330 v 10", 90),
        # EasyEDA gives the opposite rotation (C89358 and C336466)
        ((350, 290), "0", "M 350 290 h 20", 0),
        ((450, 310), "180", "M 450 310 h -20", 180),
        ((400, 320), "90", "M 400 320 v -19", 90),
        ((400, 280), "270", "M 400 280 v 17", 270),
        # no direction in the line : the rotation is used
        ((315, 185), "180", "M 315 185 h 0", 0),
        ((315, 185), "", "M 315 185 h 0", 180),
    ],
)
def test_pin_points_to_the_body(point, easyeda_rotation, line, expected):
    rotation, _ = get_pin_line(line, point, easyeda_rotation)

    # the direction goes from the connection point to the body, 90 being upwards
    assert rotation == expected


def make_symbol_data(origin, pins):
    shapes = [f"P~show~0~{i}~{x}~{y}~0~id{i}~0" for i, (x, y) in enumerate(pins, 1)]
    return get_data(*shapes, "E~0~0~1~1", origin=origin)


@pytest.mark.parametrize(
    "origin, pins",
    [
        ((400, 300), [(380, 300), (420, 300)]),
        ((400, 300), [(365, 285), (365, 315)]),  # all the pins on one side (AP12N20-HV)
        ((0, 0), [(-20, 0), (20, 0)]),
        ((400, 300), []),
    ],
)
def test_easyeda_origin_is_used(origin, pins):
    assert get_symbol_origin(make_symbol_data(origin, pins)) == origin


@pytest.mark.parametrize(
    "pins, expected",
    [
        ([(-5, 0), (35, 0)], (15, 0)),  # C46550402
        ([(-20, 0), (20, 0)], (0, 0)),  # C3019067
        ([(-20, 0), (20, 0), (0, 13)], (0, 5)),  # the first pin stays on the grid
    ],
)
def test_origin_far_from_the_pins_is_replaced(pins, expected):
    origin = get_symbol_origin(make_symbol_data((400, 300), pins))

    assert origin == expected
    for step in (pins[0][0] - origin[0], pins[0][1] - origin[1]):
        steps = to_mm(step) / 1.27
        assert steps == pytest.approx(round(steps), abs=1e-2)
