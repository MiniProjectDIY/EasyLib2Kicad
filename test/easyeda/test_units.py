"""
Unit tests for the conversion of the dimensions of EasyEDA to mm.

EasyEDA stores all of them in the same unit (10 mil, 3.937 for 1 mm), with 3 or 4
decimals. The values are the ones of real components.
"""

import pytest

from easylib2kicad.easyeda.units import to_position, to_size
from easylib2kicad.footprint.pad_geometry import HOLE_STEP


@pytest.mark.parametrize(
    "value, expected",
    [
        pytest.param("2.5591", 0.65, id="mm"),
        pytest.param("3.4016", 0.86, id="0.864 mm"),
        pytest.param("4.7559", 1.21, id="1.208 mm"),
        pytest.param("1", 0.254, id="10 mil"),
        pytest.param("0.5", 0.127, id="5 mil"),
        pytest.param("6", 1.524, id="60 mil"),
        pytest.param("0.6", 0.15, id="6 mil"),
        pytest.param("0.8", 0.2, id="8 mil"),
        pytest.param("0", 0, id="nothing"),
    ],
)
def test_lines_and_pads(value, expected):
    assert to_size(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        pytest.param("4.0158", 1.02, id="mm"),
        pytest.param("1.2", 0.3, id="12 mil, via"),
        pytest.param("2.4", 0.6, id="24 mil, via"),
        pytest.param("3.6", 0.9, id="36 mil, pin header"),
        pytest.param("3", 0.762, id="30 mil"),
        pytest.param("8.66", 2.2, id="2.1996 mm"),
    ],
)
def test_holes(value, expected):
    assert to_size(value, HOLE_STEP) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        pytest.param(-1.968, -0.5, id="-0.499873 mm"),
        pytest.param(1.9715, 0.5, id="0.500762 mm, C1552893"),
        pytest.param(2.5, 0.635, id="25 mil"),
        pytest.param(-7.5, -1.905, id="75 mil"),
        pytest.param(100, 25.4, id="1 inch"),
        pytest.param(13.4153, 3.407, id="other"),
        pytest.param(-0.0001, 0, id="nothing"),
    ],
)
def test_positions(value, expected):
    position = to_position(value)

    assert position == expected
    assert str(position) != "-0.0"
