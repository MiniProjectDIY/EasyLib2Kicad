"""
Drawings of EasyEDA, given as lists of points or as SVG paths.
"""

import re

from .arcs import arc_to_points

COMMANDS = re.compile(r"([MLACZ])([^MLACZ]*)", re.IGNORECASE)
NUMBERS = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?", re.IGNORECASE)
# Number of lines that replace a Bezier curve
CURVE_SEGMENTS = 16


def parse_points(text):
    """Return the points (x, y) of a list of coordinates : "x1 y1 x2 y2..." """
    numbers = [float(number) for number in NUMBERS.findall(text)]
    return list(zip(numbers[::2], numbers[1::2]))


def parse_arc(path):
    """
    Return the arguments of `arcs.find_arc` for a path that is an arc, or None if it is
    something else. The path is "M x y A rx ry rotation is_large is_clockwise x y".
    """
    commands = COMMANDS.findall(path)[:2]
    if [command for command, _ in commands] != ["M", "A"]:
        return None
    start, arc = (NUMBERS.findall(parameters) for _, parameters in commands)
    if len(start) != 2 or len(arc) < 7:
        return None
    x1, y1, *numbers = (float(number) for number in start + arc[:7])
    return (x1, y1), *_arc_arguments(numbers)


def _arc_arguments(numbers):
    rx, ry, rotation, is_large, is_clockwise, x, y = numbers
    return (rx, ry), rotation, bool(is_large), bool(is_clockwise), (x, y)


def path_to_points(path):
    """
    Return the points (x, y) of a SVG path, the curves being replaced by short lines.

    A closed path does not end with its first point.
    """
    points = []
    for command, parameters in COMMANDS.findall(path):
        command = command.upper()
        values = [float(number) for number in NUMBERS.findall(parameters)]

        if command in ("M", "L"):
            # Both can be followed by the coordinates of more lines : L x1 y1 x2 y2 ...
            points += parse_points(parameters)

        elif command == "A" and points:
            for i in range(0, len(values) - 6, 7):
                points += arc_to_points(points[-1], *_arc_arguments(values[i : i + 7]))

        elif command == "C" and points:
            # x1 y1 x2 y2 x y : the two control points, and the end of the curve
            for i in range(0, len(values) - 5, 6):
                points += _curve_to_points(points[-1], *values[i : i + 6])

    return points


def _curve_to_points(start, x1, y1, x2, y2, x3, y3):
    points = []
    for i in range(1, CURVE_SEGMENTS + 1):
        t = i / CURVE_SEGMENTS
        a, b, c, d = (1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t**2 * (1 - t), t**3
        points.append(
            (
                a * start[0] + b * x1 + c * x2 + d * x3,
                a * start[1] + b * y1 + c * y2 + d * y3,
            )
        )
    return points
