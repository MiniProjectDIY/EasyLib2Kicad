"""
Arcs of the SVG paths.

A SVG path gives the ends of an arc, but not its center. It is found as described in
https://www.w3.org/TR/SVG11/implnote.html#ArcImplementationNotes

The Y axis goes down, so a positive angle is clockwise on the screen.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import atan2, cos, pi, radians, sin, sqrt

from ..geometry import rotate

FULL_TURN = 2 * pi
# Number of lines that replace a full turn, and the least for any arc
SEGMENTS_PER_TURN = 32
MIN_SEGMENTS = 8


@dataclass
class Arc:
    """Part of an ellipse. The angles are in radians, positive if they are clockwise"""

    center: tuple[float, float]
    radii: tuple[float, float]
    rotation: float
    start_angle: float
    angle: float

    def point_at(self, fraction):
        """Return the point (x, y) at this fraction of the arc, from 0 to 1"""
        angle = self.start_angle + fraction * self.angle
        rx, ry = self.radii
        ((x, y),) = rotate([(rx * cos(angle), ry * sin(angle))], self.rotation)
        return self.center[0] + x, self.center[1] + y


def find_arc(start, radii, rotation, is_large, is_clockwise, end):
    """
    Return the Arc between two points, or None if there is nothing to draw.

    The arguments are the ones of the "A" command of SVG, the rotation being in degrees.
    """
    rx, ry = (abs(radius) for radius in radii)
    if not rx or not ry or tuple(start) == tuple(end):
        return None

    # Start of the arc, from the middle of its two ends and along the axes of the
    # ellipse (x1' and y1' for the W3C). The end is on the opposite side.
    rotation = radians(rotation)
    half = (start[0] - end[0]) / 2, (start[1] - end[1]) / 2
    ((x, y),) = rotate([half], -rotation)

    # The ends are too far away for these radii if this is more than 1
    distance = x**2 / rx**2 + y**2 / ry**2
    if distance > 1:
        rx, ry = rx * sqrt(distance), ry * sqrt(distance)

    # There are two ellipses, that are on each side of the line between the ends
    factor = sqrt(max(0, 1 / ((x / rx) ** 2 + (y / ry) ** 2) - 1))
    if is_large == is_clockwise:
        factor = -factor
    center_x, center_y = factor * rx * y / ry, -factor * ry * x / rx

    start_angle = atan2((y - center_y) / ry, (x - center_x) / rx)
    end_angle = atan2((-y - center_y) / ry, (-x - center_x) / rx)
    angle = (end_angle - start_angle) % FULL_TURN
    if not is_clockwise:
        angle -= FULL_TURN

    ((center_x, center_y),) = rotate([(center_x, center_y)], rotation)
    center = (
        (start[0] + end[0]) / 2 + center_x,
        (start[1] + end[1]) / 2 + center_y,
    )
    return Arc(center, (rx, ry), rotation, start_angle, angle)


def arc_to_points(start, radii, rotation, is_large, is_clockwise, end):
    """
    Return the points (x, y) of the short lines that replace an arc, without its start.

    The arguments are the ones of `find_arc`.
    """
    arc = find_arc(start, radii, rotation, is_large, is_clockwise, end)
    if arc is None:
        return [] if tuple(start) == tuple(end) else [end]

    # Without the first rounding, half a turn could give one segment less than 16
    segments = int(round(SEGMENTS_PER_TURN * abs(arc.angle) / FULL_TURN, 6))
    segments = max(MIN_SEGMENTS, segments)
    return [arc.point_at(i / segments) for i in range(1, segments)] + [end]
