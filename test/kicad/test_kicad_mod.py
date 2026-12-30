"""
Unit tests for the files of the footprints (`kicad_mod.py`).

The expected texts were read by KiCad 9.
"""

import pytest

from easylib2kicad.kicad.kicad_mod import (
    Arc,
    Circle,
    Footprint,
    Line,
    Model,
    Pad,
    Polygon,
    Rectangle,
    Text,
)

STYLE = {"layer": "F.SilkS", "width": 0.15}
LAYERS = ("F.Cu", "F.Mask")
TRIANGLE = [(0, 0), (1, 0), (1, 0.5)]


@pytest.mark.parametrize(
    "node, expected",
    [
        (
            Line(start=(0, -1.27), end=(2.54, 1e-9), **STYLE),
            '(fp_line (start 0 -1.27) (end 2.54 0) (layer "F.SilkS") (width 0.15))',
        ),
        (
            Rectangle(start=(-1, -2), end=(1, 2), **STYLE),
            '(fp_rect (start -1 -2) (end 1 2) (layer "F.SilkS") (width 0.15) '
            "(fill none))",
        ),
        (
            Arc(start=(-1, 0), mid=(0, -1), end=(1, 0), **STYLE),
            '(fp_arc (start -1 0) (mid 0 -1) (end 1 0) (layer "F.SilkS") (width 0.15))',
        ),
        (
            Circle(center=(1, 2), radius=0.5, **STYLE),
            '(fp_circle (center 1 2) (end 1.5 2) (layer "F.SilkS") (width 0.15) '
            "(fill none))",
        ),
        (
            Polygon(points=TRIANGLE, **STYLE),
            "(fp_poly (pts (xy 0 0) (xy 1 0) (xy 1 0.5)) "
            '(layer "F.SilkS") (width 0.15) (fill solid))',
        ),
        (
            Polygon(points=TRIANGLE, is_filled=False, **STYLE),
            "(fp_poly (pts (xy 0 0) (xy 1 0) (xy 1 0.5)) "
            '(layer "F.SilkS") (width 0.15) (fill none))',
        ),
        (
            Text(text='A "1"', at=(0, 1), layer="F.Fab"),
            r'(fp_text user "A \"1\"" (at 0 1) (layer "F.Fab") '
            "(effects (font (size 1 1) (thickness 0.15))))",
        ),
        (
            Text("REF**", (0, 1), "B.SilkS", "reference", 2, 0.3, 90, True),
            '(fp_text reference "REF**" (at 0 1 90) (layer "B.SilkS") '
            "(effects (font (size 2 2) (thickness 0.3)) (justify mirror)))",
        ),
        (
            Pad("(+)", "smd", "rect", (1, 2), (0.5, 0.6), LAYERS),
            '(pad "(+)" smd rect (at 1 2) (size 0.5 0.6) (layers "F.Cu" "F.Mask"))',
        ),
        (
            Pad("A1", "thru_hole", "circle", (1, 2), (2, 2), ("*.Cu",), (1, 1), 360),
            '(pad "A1" thru_hole circle (at 1 2) (size 2 2) (drill 1) (layers "*.Cu"))',
        ),
        (
            Pad("2", "thru_hole", "oval", (0, 0), (2, 3), ("*.Cu",), (1, 2), 45),
            '(pad "2" thru_hole oval (at 0 0 45) (size 2 3) (drill oval 1 2) '
            '(layers "*.Cu"))',
        ),
        (
            Pad("3", "smd", "custom", (0, 0), (1, 1), LAYERS, outline=TRIANGLE),
            '(pad "3" smd custom (at 0 0) (size 1 1) (layers "F.Cu" "F.Mask") '
            "(options (clearance outline) (anchor circle)) (primitives "
            "(gr_poly (pts (xy 0 0) (xy 1 0) (xy 1 0.5)) (width 0) (fill yes))))",
        ),
        (
            Model("${KIPRJMOD}/a b.step", offset=(0, -1.5, 0.1), rotation=(0, 0, -90)),
            '(model "${KIPRJMOD}/a b.step" (offset (xyz 0 -1.5 0.1)) '
            "(scale (xyz 1 1 1)) (rotate (xyz 0 0 -90)))",
        ),
    ],
    ids=lambda value: type(value).__name__ if not isinstance(value, str) else "",
)
def test_drawings(node, expected):
    assert node.serialize() == expected


def test_footprint():
    footprint = Footprint("A(1)", 'with "quotes"', "tag", "through_hole")
    footprint.append(Text(text="1", at=(0, 0), layer="F.Fab"))

    assert footprint.serialize() == (
        '(footprint "A(1)" (version 20211014) (generator easylib2kicad)\n'
        '  (layer "F.Cu")\n'
        '  (descr "with \\"quotes\\"")\n'
        '  (tags "tag")\n'
        "  (attr through_hole)\n"
        '  (fp_text user "1" (at 0 0) (layer "F.Fab") '
        "(effects (font (size 1 1) (thickness 0.15))))\n"
        ")\n"
    )
