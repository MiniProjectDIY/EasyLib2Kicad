"""
Unit tests for the calculations with arcs.
"""

from math import pi

import pytest

from easylib2kicad.easyeda.arcs import arc_to_points, find_arc

ORIGIN, RIGHT, BELOW = (0, 0), (2, 0), (1, 1)


@pytest.mark.parametrize(
    "is_clockwise, middle, angle",
    # The Y axis goes down : from the left to the right, clockwise is above
    [(True, (1, -1), pi), (False, (1, 1), -pi)],
)
def test_half_circle(is_clockwise, middle, angle):
    arc = find_arc(ORIGIN, (1, 1), 0, False, is_clockwise, RIGHT)

    assert arc.center == pytest.approx((1, 0))
    assert arc.radii == pytest.approx((1, 1))
    assert arc.angle == pytest.approx(angle)
    assert arc.point_at(0) == pytest.approx(ORIGIN)
    assert arc.point_at(0.5) == pytest.approx(middle)
    assert arc.point_at(1) == pytest.approx(RIGHT)


@pytest.mark.parametrize(
    "is_large, is_clockwise, center, angle",
    [
        (False, True, (0, 1), pi / 2),
        (True, True, (1, 0), 3 * pi / 2),
        (False, False, (1, 0), -pi / 2),
        (True, False, (0, 1), -3 * pi / 2),
    ],
)
def test_flags_choose_the_center(is_large, is_clockwise, center, angle):
    arc = find_arc(ORIGIN, (1, 1), 0, is_large, is_clockwise, BELOW)

    assert arc.center == pytest.approx(center)
    assert arc.angle == pytest.approx(angle)
    assert arc.point_at(1) == pytest.approx(BELOW)


@pytest.mark.parametrize("radii, rotation", [((2, 1), 0), ((1, 2), 90), ((-2, -1), 0)])
def test_ellipse(radii, rotation):
    arc = find_arc(ORIGIN, radii, rotation, False, True, (4, 0))

    assert arc.center == pytest.approx((2, 0))
    assert arc.point_at(0.5) == pytest.approx((2, -1))
    assert min(arc.radii) > 0


def test_small_radii_are_enlarged():
    arc = find_arc(ORIGIN, (1, 0.5), 0, False, True, (4, 0))

    assert arc.radii == pytest.approx((2, 1))
    assert arc.center == pytest.approx((2, 0))
    assert arc.point_at(0.5) == pytest.approx((2, -1))


@pytest.mark.parametrize("is_clockwise", [True, False])
def test_nearly_closed_arc_is_not_more_than_a_turn(is_clockwise):
    arc = find_arc(ORIGIN, (1, 1), 0, True, is_clockwise, (1e-6, 0))

    assert abs(arc.angle) == pytest.approx(2 * pi, abs=1e-4)
    assert abs(arc.angle) <= 2 * pi


@pytest.mark.parametrize(
    "radii, end, points",
    [((0, 1), RIGHT, [RIGHT]), ((1, 0), RIGHT, [RIGHT]), ((1, 1), ORIGIN, [])],
)
def test_no_arc(radii, end, points):
    assert find_arc(ORIGIN, radii, 0, False, True, end) is None
    assert arc_to_points(ORIGIN, radii, 0, False, True, end) == points


def test_arc_to_points():
    points = arc_to_points(ORIGIN, (1, 1), 0, False, True, RIGHT)

    # 32 lines for a full turn
    assert len(points) == 16
    assert points[7] == pytest.approx((1, -1))
    assert points[-1] == RIGHT


def test_short_arc_has_at_least_8_lines():
    assert len(arc_to_points(ORIGIN, (100, 100), 0, False, True, (1, 0))) == 8
