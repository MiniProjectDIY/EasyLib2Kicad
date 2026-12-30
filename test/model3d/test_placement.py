"""
Unit tests for the position of the 3D models.
"""

import pytest

from easylib2kicad.model3d.placement import (
    get_model_origin,
    get_outline_center,
    is_same_model,
)

from .models import box

MM = 3.937  # 1 mm in the unit of EasyEDA


def get_origin(points, bottom=0, rotation="0,0,0", displayed_points=()):
    """Position of the origin for a component centered on (0, 0), in mm"""
    bottom = bottom * MM
    position = get_model_origin(points, (0, 0), bottom, rotation, displayed_points)
    return pytest.approx([coord / MM for coord in position], abs=1e-6)


def test_centered_model():
    assert get_origin(box((-1, -2, 0), (1, 2, 3))) == [0, 0, 0]


def test_model_is_centered_from_its_dimensions():
    # Y goes down in EasyEDA
    assert get_origin(box((0, 1, 0), (4, 9, 3))) == [-2, 5, 0]


def test_smd_component_is_on_the_board():
    assert get_origin(box((-1, -1, -0.8), (1, 1, 0.8))) == [0, 0, 0.8]


@pytest.mark.parametrize("lowest, expected", [(-3.5, 0), (-7, 3.5), (0, -3.5)])
def test_pins_of_through_hole_component_go_through_the_board(lowest, expected):
    # wherever the origin of the model is, the pins end 3.5mm under the surface
    model = box((-1, -1, lowest), (1, 1, lowest + 10))
    assert get_origin(model, bottom=-3.5) == [0, 0, expected]


@pytest.mark.parametrize(
    "rotation, expected",
    [
        ("0,0,90", [2, 1, -5]),
        ("0,0,180", [1, -2, -5]),
        ("0,0,270", [-2, -1, -5]),
        ("90,0,0", [-1, -5.5, 0]),
        ("0,90,0", [-5.5, 2, 2]),
        # X first, then Z
        ("90,0,90", [-5.5, 1, 0]),
    ],
)
def test_rotated_model(rotation, expected):
    assert get_origin(box((0, 0, 5), (2, 4, 6)), rotation=rotation) == expected


def test_position_of_the_component():
    origin = get_model_origin(box((0, 0, 0), (2, 2, 2)), (4000, 3000), 0, "0,0,0")
    assert origin == pytest.approx((4000 - MM, 3000 + MM, 0))


def test_unknown_dimensions(caplog):
    assert get_model_origin([], (1, 2), 3, "0,0,90") == (1, 2, 3)
    assert "position may be wrong" in caplog.text


@pytest.mark.parametrize(
    "bottom, height, expected",
    [
        # The top of the component stays at the same height : C49420321
        (-20, 13.8, -3),
        (-20, 20, -9.2),
        # The pins have to go through the board
        (-5, 18.5, -3),
        (-4, 21, -3),
        # Already short, or SMD component
        (-2.5, 10, -2.5),
        (0, 1, 0),
        # The model is higher than the displayed one
        (-5, 40, -5),
    ],
)
def test_shorter_pins_than_the_displayed_model(bottom, height, expected):
    displayed_height = {-20: 30.8, -5: 24, -4: 24}.get(bottom, 11)
    # the lowest point of the model is its origin
    assert get_origin(
        box((-1, -1, 0), (1, 1, height)),
        bottom,
        displayed_points=box((-1, -1, -7), (1, 1, displayed_height - 7)),
    ) == [0, 0, expected]


MODEL = box((-1, -1, 0), (1, 1, 3))


@pytest.mark.parametrize(
    "model, expected",
    [
        (MODEL, True),
        (box((-1.01, -1, 0), (1, 1.01, 3.02)), True),
        (box((0, -1, 0), (2, 1, 3)), False),  # other origin
        (box((-1, -1, 0), (1, 1, 3.1)), False),  # other dimensions
    ],
)
def test_is_same_model(model, expected):
    assert is_same_model(model, MODEL) is expected


def test_outline_is_used_instead_of_c_origin():
    # c_origin is far from the footprint, like the one of C20526
    data = {
        "attrs": {"c_origin": "608.0,-319.99"},
        "childNodes": [
            {"attrs": {"points": "3990 2990 3995 3000"}},
            {"attrs": {"points": "4000 3010 4010 3005 "}},
        ],
    }
    assert get_outline_center(data) == (4000, 3000)


@pytest.mark.parametrize(
    "outline",
    [
        {},
        {"childNodes": None},
        {"childNodes": []},
        {"childNodes": [{"attrs": {}}]},
    ],
)
def test_c_origin_is_used_without_outline(outline):
    data = {"attrs": {"c_origin": "4033,3028.133"}, **outline}
    assert get_outline_center(data) == (4033, 3028.133)
