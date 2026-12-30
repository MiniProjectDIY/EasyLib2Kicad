"""
Unit tests for the arcs of the footprints.
"""

import pytest

from easylib2kicad.kicad.kicad_mod import Arc, Circle, Line

from .shapes import MM, arc, draw, draw_one, from_mm, region


def draw_arc(start, radius, large_arc, sweep, end):
    """Return what is drawn for an arc, whose dimensions are in mm"""
    radii = from_mm(radius, radius)
    path = f"M {from_mm(*start)} A {radii} 0 {large_arc} {sweep} {from_mm(*end)}"
    return draw_one(arc(path, width=from_mm(0.2)))


def get_points(arc):
    return [arc.start, arc.mid, arc.end]


def approx(*points):
    # the positions are rounded to 0.001 mm
    return [pytest.approx(point, abs=1e-3) for point in points]


# From (0, 0) to (4, 0), with a radius of 2.5 : the center is at 1.5 mm of the middle
# of the ends. The top is at 1 mm for the small arc, 4 mm for the large one.
@pytest.mark.parametrize(
    "large_arc, sweep, top",
    [(0, 1, (2, -1)), (0, 0, (2, 1)), (1, 1, (2, -4)), (1, 0, (2, 4))],
)
def test_part_of_the_circle_that_is_drawn(large_arc, sweep, top):
    node = draw_arc((0, 0), 2.5, large_arc, sweep, (4, 0))
    assert get_points(node) == approx((0, 0), top, (4, 0))


# The notch of an IC. The radius can be a bit too small, because it is rounded
@pytest.mark.parametrize("radius", [2, 1.9999, 2.0000001])
@pytest.mark.parametrize("large_arc", [0, 1])
@pytest.mark.parametrize("sweep, top", [(1, (2, -2)), (0, (2, 2))])
def test_half_circle(radius, large_arc, sweep, top):
    node = draw_arc((0, 0), radius, large_arc, sweep, (4, 0))
    points = get_points(node)
    assert [points[0], points[2]] == approx((0, 0), (4, 0))
    assert points[1] == pytest.approx(top, abs=0.01)


@pytest.mark.parametrize("sweep, top", [(1, (-2, 2)), (0, (2, 2))])
def test_vertical_half_circle(sweep, top):
    # with other directions, as the angles have a limit at 180 degrees
    node = draw_arc((0, 4), 2, 0, sweep, (0, 0))
    assert get_points(node) == approx((0, 4), top, (0, 0))


@pytest.mark.parametrize("sweep, side", [(0, -1), (1, 1)])
def test_dot_of_the_first_pin(sweep, side):
    # EasyEDA draws the circles as arcs, whose ends are not exactly the same. Here
    # they are on the left of the circle, one is just above the other.
    gap = 0.0025
    dot = draw_arc((0, 0), 0.2, 1, sweep, (0, side * gap))
    assert isinstance(dot, Circle)
    assert (dot.center, dot.radius) == (pytest.approx((0.2, 0), abs=2e-3), 0.2)


def test_circle_with_a_gap_is_an_arc():
    """The line is 0.2 mm wide"""
    node = draw_arc((0, 0), 2, 1, 1, (0, 0.3))
    assert get_points(node) == approx((0, 0), (3.994, 0.15), (0, 0.3))


def test_small_arc_is_not_a_circle():
    node = draw_arc((0, 0), 0.1, 0, 1, (0.1, 0.1))
    assert get_points(node) == approx((0, 0), (0.071, 0.029), (0.1, 0.1))


def test_arc_that_is_almost_flat_is_not_rounded():
    node = draw_arc((0, 0), 1000, 0, 1, (2, 0))
    assert node.mid == pytest.approx((1, -0.0005), abs=1e-5)


def test_points_are_rounded():
    """Notch of 60 mil, with the errors of the conversion"""
    node = draw_arc((-0.7620015, 0.00004), 0.762001, 0, 1, (0.7620015, 0.00004))
    assert get_points(node) == [(-0.762, 0), (0, -0.762), (0.762, 0)]


def test_outline_of_a_to_92():
    # C41464 : the arc is around the component, and its ends are at the flat side
    node = draw_arc((1.9812, 1.5011), 2.484, 1, 0, (-1.9812, 1.5011))
    start, top, end = get_points(node)
    assert top == pytest.approx((0, -2.48), abs=0.01)
    assert [start, end] == approx((1.9812, 1.5011), (-1.9812, 1.5011))


def test_no_radius():
    line = draw_arc((0, 0), 0, 0, 1, (4, 1))
    assert isinstance(line, Line)
    assert (line.start, line.end) == ((0, 0), (4, 1))


def test_arc_in_the_courtyard():
    drawing = draw(arc(f"M 0 0 A {MM} {MM} 0 0 1 {2 * MM} 0"))

    assert drawing.footprint.nodes == [Arc("F.SilkS", 0.15, (0, 0), (1, -1), (2, 0))]
    # The courtyard gets the lines that replace the arc
    assert len(drawing.courtyard.fallback["3"]) == 16


def test_ellipse_becomes_a_circle():
    drawing = draw(arc(f"M 0 0 A {4 * MM} {MM} 0 0 1 {4 * MM} 0"))

    # Same thing as an arc whose radius is sqrt(4 * 1) = 2
    assert drawing.footprint.nodes == [Arc("F.SilkS", 0.15, (0, 0), (2, -2), (4, 0))]
    # While the highest point of the ellipse is much lower
    top = min(rect[1] for rect in drawing.courtyard.fallback["3"])
    assert top == pytest.approx(-(1 - 0.75**0.5) - 0.075, abs=0.01)


@pytest.mark.parametrize("is_clockwise, x", [(1, 1), (0, -1)])
def test_closed_arc_is_a_circle(is_clockwise, x):
    drawing = draw(arc(f"M 0 0 A {MM} {MM} 0 1 {is_clockwise} 0 0", layer="99"))

    assert drawing.footprint.nodes == [Circle("Cmts.User", 0.15, (x, 0), 1)]
    assert drawing.courtyard.bodies[0][0] == pytest.approx((x + 1.075, 0))


def test_unreadable_arc(caplog):
    assert draw(arc("M 0 0 L 1 1"), region()).footprint.nodes == [draw_one(region())]
    assert [record.levelname for record in caplog.records] == ["ERROR"]
