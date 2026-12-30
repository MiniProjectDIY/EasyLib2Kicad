"""
Unit tests for the holes of the pads, and for the points of the polygon pads.
"""

import pytest

from easylib2kicad.footprint.pad_geometry import get_drill, get_point_inside, rotate

L_SHAPE = [(0, 0), (4, 0), (4, 1), (1, 1), (1, 4), (0, 4)]


@pytest.mark.parametrize(
    "radius, length, ends, size, rotation, expected",
    [
        pytest.param("2", "0", "", (4, 4), 0, [1.016, 1.016], id="round"),
        pytest.param(
            "2", "4.01", "0 0 0.01 0", (4, 4), 0, [1.016, 1.016], id="C508083"
        ),
        pytest.param("2", "8", "8 0 12 0", (8, 8), 0, [2.032, 1.016], id="C10456 slot"),
        pytest.param("2", "8", "0 8 0 12", (8, 8), 0, [1.016, 2.032], id="vertical"),
        pytest.param("2", "8", "0 8 0 12", (12, 8), 90, [2.032, 1.016], id="turned"),
        pytest.param(
            "2", "8", "", (12, 8), 0, [2.032, 1.016], id="no ends, horizontal"
        ),
        pytest.param("2", "8", "", (8, 12), 0, [1.016, 2.032], id="no ends, vertical"),
        # both 0.9906 and 1.0084 mm become 1 mm
        pytest.param(
            "1.95", "3.97", "0 0 0.07 0", (8, 8), 0, [1, 1], id="almost round"
        ),
    ],
)
def test_drill(radius, length, ends, size, rotation, expected):
    assert get_drill(radius, length, ends, size, rotation) == expected


def test_position_of_a_polygon_pad():
    assert get_point_inside(L_SHAPE, [0.5, 0.5]) == [0.5, 0.5]

    # the center of the pad is not on its copper
    x, y = get_point_inside(L_SHAPE, [2, 2])
    assert 0 < x < 4 and 0 < y < 4
    assert x < 1 or y < 1


@pytest.mark.parametrize(
    "angle, expected", [(0, (2, 1)), (90, (1, -2)), (180, (-2, -1)), (-90, (-1, 2))]
)
def test_rotate(angle, expected):
    assert rotate((2, 1), angle) == pytest.approx(expected)
