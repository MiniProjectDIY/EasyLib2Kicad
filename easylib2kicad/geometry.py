"""
Calculations with points (x, y).
"""

from math import cos, sin
from typing import NamedTuple


class Box(NamedTuple):
    """Rectangle, from its lowest coordinates to its highest ones"""

    x1: float
    y1: float
    x2: float
    y2: float


def get_bounds(points):
    """Return the Box that contains all the points"""
    xs, ys = zip(*points)
    return Box(min(xs), min(ys), max(xs), max(ys))


def merge_boxes(boxes):
    """Return the Box that contains all the boxes (x1, y1, x2, y2)"""
    x1, y1, x2, y2 = zip(*boxes)
    return Box(min(x1), min(y1), max(x2), max(y2))


def rotate(points, angle):
    """Turn points around (0, 0), from the X axis to the Y one. It is in radians"""
    cos_a, sin_a = cos(angle), sin(angle)
    return [(x * cos_a - y * sin_a, x * sin_a + y * cos_a) for x, y in points]
