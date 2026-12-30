"""
Unit tests for the calculations with points.
"""

from math import radians

import pytest

from easylib2kicad.geometry import Box, get_bounds, merge_boxes, rotate


def test_get_bounds():
    assert get_bounds([(1, 5), (-2, 3), (0, 4)]) == Box(-2, 3, 1, 5)


def test_merge_boxes():
    assert merge_boxes([(0, 1, 2, 3)]) == Box(0, 1, 2, 3)
    assert merge_boxes([(0, 1, 2, 3), (-1, 2, 1, 5)]) == Box(-1, 1, 2, 5)


@pytest.mark.parametrize(
    "angle, expected", [(0, [(1, 0), (0, 2)]), (90, [(0, 1), (-2, 0)])]
)
def test_rotate(angle, expected):
    points = rotate([(1, 0), (0, 2)], radians(angle))

    assert points == [pytest.approx(point) for point in expected]
