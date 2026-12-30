"""
Unit tests for the paths of SVG.
"""

import pytest

from easylib2kicad.easyeda.svg import CURVE_SEGMENTS, path_to_points


@pytest.mark.parametrize(
    "path, expected",
    [
        ("M 1 2 L 3 4 L 5 6 Z", [(1, 2), (3, 4), (5, 6)]),
        ("M1,2L3,4L5,6Z", [(1, 2), (3, 4), (5, 6)]),
        ("M 1 2 L 3 4 5 6", [(1, 2), (3, 4), (5, 6)]),
        ("M-1-2L.5-3.5", [(-1, -2), (0.5, -3.5)]),
        ("M 1e-5 2 L 3 1.5E2", [(1e-5, 2), (3, 150)]),
        ("", []),
    ],
)
def test_lines(path, expected):
    assert path_to_points(path) == expected


def test_arc():
    points = path_to_points("M 0 0 A 10 10 0 0 1 20 0 L 20 5")

    assert points[0] == (0, 0)
    assert points[-1] == (20, 5)
    assert points[-2] == pytest.approx((20, 0))
    # half a circle, on the side of the negative y
    assert min(y for _, y in points) == pytest.approx(-10)


def test_curve():
    """Half of the drawing of the fuse C70069"""
    points = path_to_points("M -15 0 C -10 -10 -5 0 -5 0")

    assert len(points) == 1 + CURVE_SEGMENTS
    assert points[0] == (-15, 0)
    assert points[-1] == (-5, 0)
    # the control points are not on the curve
    assert min(y for _, y in points) == pytest.approx(-40 / 9, abs=0.1)
