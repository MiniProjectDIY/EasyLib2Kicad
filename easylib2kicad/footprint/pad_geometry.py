"""
Holes and outlines of the pads.
"""

from math import radians

from .. import geometry
from ..easyeda.units import to_mm, to_size

# Difference (mm) between the length and the width of a hole to make it a slot
MIN_SLOT = 0.01
# The holes that are neither a multiple of 0.01 mm nor of 5 mil become a multiple of
# this one (mm), e.g. 0.3 mm for a via whose hole is 12 mil
HOLE_STEP = 0.05


def rotate(point, angle):
    """
    Turn a point around (0, 0) the same way as KiCad turns the pads and the texts :
    counterclockwise, with the Y axis downwards. The angle is in degrees.
    """
    return geometry.rotate([point], -radians(angle))[0]


def get_drill(radius, length, ends, size, rotation):
    """
    Return the dimensions [x, y] of the hole of a pad, the same ones if it is round.

    radius, length : dimensions of the hole in EasyEDA, the length is only for a slot
    ends : "x1 y1 x2 y2", the ends of the slot
    size : size of the pad, before its rotation
    """
    diameter, length = 2 * float(radius or 0), float(length or 0)
    is_slot = to_mm(length - diameter) > MIN_SLOT
    diameter = to_size(diameter, HOLE_STEP)
    length = to_size(length, HOLE_STEP)
    if not is_slot or length <= diameter:
        return [diameter, diameter]

    ends = [float(coord) for coord in ends.split()]
    if len(ends) == 4:
        # They are given once the pad is turned
        x, y = rotate((ends[2] - ends[0], ends[3] - ends[1]), -rotation)
        is_horizontal = abs(x) > abs(y)
    else:
        is_horizontal = size[0] > size[1]
    return [length, diameter] if is_horizontal else [diameter, length]


def _crossings(polygon, y):
    """Return where the horizontal line at y enters and leaves the polygon"""
    xs = sorted(
        x1 + (y - y1) * (x2 - x1) / (y2 - y1)
        for (x1, y1), (x2, y2) in zip(polygon, polygon[1:] + polygon[:1])
        if (y1 > y) != (y2 > y)
    )
    return list(zip(xs[::2], xs[1::2]))


def is_inside(polygon, point):
    return any(x1 < point[0] < x2 for x1, x2 in _crossings(polygon, point[1]))


def get_point_inside(polygon, point):
    """
    Return the point if it is inside the polygon, or another one that is inside.

    KiCad needs the position of a custom pad to be on its copper, while EasyEDA gives
    the center of its bounding box : it is outside of a L-shaped pad.
    """
    if is_inside(polygon, point):
        return point

    # Middle of the largest part of the polygon between two of its corners
    ys = sorted({y for _, y in polygon})
    middles = [
        (
            min(x2 - x1, high - low),
            [round((x1 + x2) / 2, 3), round((low + high) / 2, 3)],
        )
        for low, high in zip(ys, ys[1:])
        for x1, x2 in _crossings(polygon, (low + high) / 2)
    ]
    return max(middles)[1] if middles else point
