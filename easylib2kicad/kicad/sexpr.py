"""
S-expressions, the text format of the files of KiCad.

https://dev-docs.kicad.org/en/file-formats/sexpr-intro/
"""

from typing import NamedTuple


class Point(NamedTuple):
    x: float
    y: float


def quote(text):
    """Write a text as a string of a KiCad file"""
    escaped = str(text).replace("\\", "\\\\").replace('"', '\\"')
    # KiCad does not open a file with a string on several lines
    escaped = escaped.replace("\r", "").replace("\n", "\\n")
    return f'"{escaped}"'


def number(value):
    # -0.0 becomes 0.0
    text = f"{round(value, 6) + 0.0:.6f}"
    return text.rstrip("0").rstrip(".")


def expression(name, *values):
    """Write "(name value value ...)". The texts have to be already in quotes."""
    values = (value if isinstance(value, str) else number(value) for value in values)
    return f"({name} {' '.join(values)})"


def write_points(points):
    return expression("pts", *(expression("xy", *point) for point in points))
