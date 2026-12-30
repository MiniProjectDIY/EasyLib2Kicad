"""
Shapes of the footprints of EasyEDA, for the tests. Their dimensions are in its unit.
"""

from easylib2kicad.footprint.drawing import FootprintDrawing
from easylib2kicad.kicad.kicad_mod import Footprint

MM = 3.937  # 1 mm
SQUARE = f"M 0 0 L {MM} 0 L {MM} {MM} L 0 {MM} Z"


def from_mm(*values):
    """Text of some dimensions in mm, in the unit of EasyEDA"""
    return " ".join(f"{value * MM:.6f}" for value in values)


def pad(
    shape="RECT",
    x=0,
    y=0,
    width=2 * MM,
    height=MM,
    layer="1",
    number="1",
    radius="0",
    points="",
    rotation="0",
    length="0",
    ends="",
):
    return (
        f"PAD~{shape}~{x}~{y}~{width}~{height}~{layer}~~{number}~{radius}~{points}~"
        f"{rotation}~gge1~{length}~{ends}~Y"
    )


def text(value="AB", rotation="0", layer="3", height=MM, path="", display=""):
    return (
        f"TEXT~L~0~0~0.6~{rotation}~0~{layer}~~{height}~{value}~{path}~{display}~gge1"
    )


def region(layer="3", kind="solid", path=SQUARE):
    return f"SOLIDREGION~{layer}~~{path}~{kind}~gge1"


def arc(path, width=0.6, layer="3"):
    return f"ARC~{width}~{layer}~~{path}~~gge1~0"


def draw(*shapes, **arguments):
    """Return the drawing of a footprint that has these shapes"""
    drawing = FootprintDrawing(Footprint("NAME"), **arguments)
    drawing.draw(shapes)
    return drawing


def draw_one(shape):
    """Return what is drawn for a shape"""
    (node,) = draw(shape).footprint.nodes
    return node
