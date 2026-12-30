"""
Unit tests for the conversion of the shapes of the footprints, except the arcs.
"""

from math import cos, radians, sin

import pytest

from easylib2kicad.easyeda.units import to_mm
from easylib2kicad.footprint.drawing import FootprintDrawing
from easylib2kicad.kicad.kicad_mod import (
    Circle,
    Footprint,
    Line,
    Pad,
    Polygon,
    Rectangle,
    Text,
)

from .shapes import MM, arc, draw, draw_one, pad, region, text


def test_origin_can_be_texts():
    drawing = FootprintDrawing(Footprint("NAME"), origin=("400", "300"))

    assert drawing.to_mm([("410", "305"), (400, 300)]) == [(2.54, 1.27), (0, 0)]


@pytest.mark.parametrize(
    "pitch, expected", [(5, 1.27), (10, 2.54), (1.9685, 0.5), (2.5591, 0.65)]
)
@pytest.mark.parametrize("count", [7, 8])
def test_pitch_is_regular(pitch, expected, count):
    """Also when the origin is between two pads, e.g. -0.635 and 0.635"""
    columns = [round(4000 + (i - (count - 1) / 2) * pitch, 4) for i in range(count)]
    drawing = draw(
        *(f"PAD~RECT~{x}~3000~1~4~1~~1~0~~0~gge1~0~~Y~0~0~0.2~0,0" for x in columns),
        origin=(4000, 3000),
    )

    positions = [pad.at.x for pad in drawing.footprint.nodes]
    pitches = [b - a for a, b in zip(positions, positions[1:])]
    assert pitches == [pytest.approx(expected, abs=1e-9)] * (count - 1)


def test_track():
    drawing = draw("TRACK~0.6~3~~0 0 10 0 10 10~gge1~0")

    assert drawing.footprint.nodes == [
        Line("F.SilkS", 0.15, (0, 0), (2.54, 0)),
        Line("F.SilkS", 0.15, (2.54, 0), (2.54, 2.54)),
    ]
    assert len(drawing.courtyard.fallback["3"]) == 2


def test_empty_number_is_zero():
    assert draw_one("TRACK~~3~~0 0 10 0~gge1").width == 0


def test_circle():
    drawing = draw(f"CIRCLE~{MM}~0~{MM}~{MM / 5}~99~gge1~0~~")

    assert drawing.footprint.nodes == [Circle("Cmts.User", 0.2, (1, 0), 1)]
    ((point, *_),) = drawing.courtyard.bodies
    assert point == pytest.approx((2.1, 0))


def test_leads_are_ignored_without_message(caplog):
    drawing = draw("CIRCLE~0~0~1~1~100~gge1")

    assert drawing.footprint.nodes == []
    assert drawing.courtyard.boxes == []
    assert not caplog.records


@pytest.mark.parametrize("layer, kicad_layer", [("3", "F.SilkS"), ("5", "F.Paste")])
def test_rectangle(layer, kicad_layer):
    drawing = draw(f"RECT~0~0~{2 * MM}~{MM}~{layer}~gge1~0~{MM / 5}~none")

    assert drawing.footprint.nodes == [Rectangle(kicad_layer, 0.2, (0, 0), (2, 1))]


def test_line_of_a_rectangle_is_in_the_courtyard():
    drawing = draw(f"RECT~0~0~{2 * MM}~{MM}~3~gge1~0~{MM / 5}~none")

    assert drawing.courtyard.fallback["3"] == [pytest.approx((-0.1, -0.1, 2.1, 1.1))]


@pytest.mark.parametrize("end", ["0~0~none", "0~~none", "0"])
@pytest.mark.parametrize(
    "layer, kicad_layer, width", [("5", "F.Paste", 0), ("3", "F.SilkS", 0.12)]
)
def test_rectangle_without_line_is_filled(end, layer, kicad_layer, width):
    node = draw_one(f"RECT~0~0~{2 * MM}~{MM}~{layer}~gge1~{end}")

    assert node == Polygon(kicad_layer, width, [(0, 0), (2, 0), (2, 1), (0, 1)])


# The regions have no line in EasyEDA : it would make the copper and the solder mask
# larger. The body and the pins of the component must not hide what is under them.
@pytest.mark.parametrize(
    "layer, kicad_layer, width, is_filled",
    [
        ("1", "F.Cu", 0, True),
        ("2", "B.Cu", 0, True),
        ("5", "F.Paste", 0, True),
        ("6", "B.Paste", 0, True),
        ("7", "F.Mask", 0, True),
        ("8", "B.Mask", 0, True),
        ("3", "F.SilkS", 0.12, True),
        ("4", "B.SilkS", 0.12, True),
        ("12", "F.Fab", 0.1, True),
        ("14", "B.Fab", 0.1, True),
        ("15", "Dwgs.User", 0.15, False),
        ("99", "Cmts.User", 0.15, False),
        ("100", "Cmts.User", 0.15, False),
        ("101", "Cmts.User", 0.15, False),
    ],
)
def test_region(layer, kicad_layer, width, is_filled):
    corners = [(0, 0), (1, 0), (1, 1), (0, 1)]

    assert draw_one(region(layer)) == Polygon(kicad_layer, width, corners, is_filled)


def test_region_without_point():
    assert draw(region(path="")).footprint.nodes == []


@pytest.mark.parametrize("layer", ["1", "11"])
def test_hole_of_the_board(layer, caplog):
    drawing = draw(region(layer, "npth"))

    (node,) = drawing.footprint.nodes
    assert (node.layer, node.width, node.is_filled) == ("Edge.Cuts", 0.15, False)
    # Always in the courtyard, whatever its layer is
    assert drawing.courtyard.boxes == [(0, 0, 1, 1)]
    assert not caplog.records


# EasyEDA shows where the edge of the board has to be under a component, e.g. around a
# USB-C connector. It is not closed : on Edge.Cuts, KiCad reports a malformed outline.
@pytest.mark.parametrize(
    "edge",
    [
        "TRACK~1~10~~0 0 10 0~gge1",
        arc("M 0 0 A 5 5 0 0 1 10 0", layer="10"),
        "CIRCLE~0~0~5~1~10~gge1",
        "RECT~0~0~5~5~10~gge1~0~1",
        region("10"),
    ],
)
def test_board_edge(edge, caplog):
    # The hole is before the edge that it is a part of
    drawing = draw(region("11", "npth"), edge)

    assert drawing.has_board_edge
    assert {node.layer for node in drawing.footprint.nodes} == {"Dwgs.User"}
    (record,) = caplog.records
    assert "Edge.Cuts" in record.message and "Dwgs.User" in record.message


def test_board_edge_is_not_a_part_of_the_component():
    drawing = draw(pad(), "TRACK~1~10~~-10 20 -10 0 10 0 10 20~gge3~0")

    assert drawing.courtyard.draw() == draw(pad()).courtyard.draw()


def test_no_board_edge():
    # A text, and some shapes that have the number of the layer in other fields
    shapes = [text(layer="10"), "HOLE~10~10~10~gge1~0", pad(x=10, y=10, number="10")]
    edges = ["TRACK~10~12~~0 0 10 0~gge1", "RECT~10~10~10~10~12~gge1~0~1", region("3")]

    assert not draw(*shapes, *edges).has_board_edge


@pytest.mark.parametrize(
    "layer, kind, layers",
    [
        ("1", "smd", ("F.Cu", "F.Mask", "F.Paste")),
        ("2", "smd", ("B.Cu", "B.Mask", "B.Paste")),
        ("11", "thru_hole", ("*.Cu", "*.Mask")),
    ],
)
def test_pad_layer(layer, kind, layers):
    node = draw_one(pad(layer=layer, radius=MM / 4))

    assert (node.kind, node.layers) == (kind, layers)
    assert node.drill == (None if kind == "smd" else (0.5, 0.5))


def test_pad_on_unexpected_layer(caplog):
    node = draw_one(pad(layer="5", number="A7"))

    assert (node.kind, node.layers[0]) == ("smd", "F.Cu")
    assert "A7" in caplog.text


@pytest.mark.parametrize(
    "shape, expected, is_round",
    [("OVAL", "oval", True), ("RECT", "rect", False), ("ELLIPSE", "circle", True)],
)
def test_pad_shape(shape, expected, is_round):
    drawing = draw(pad(shape, rotation="45"))

    (node,) = drawing.footprint.nodes
    assert (node.shape, node.size, node.rotation) == (expected, (2, 1), 45)
    # Half of the width, once a pad of 2 x 1 mm is turned
    half = 0.5 * 0.5**0.5 + 0.5 if is_round else 1.5 * 0.5**0.5
    assert drawing.courtyard.boxes[0][2] == pytest.approx(half)


def test_unexpected_pad_shape(caplog):
    assert draw_one(pad("STAR", number="A7")).shape == "oval"
    assert caplog.records[0].levelname == "ERROR" and "A7" in caplog.text


def test_slot():
    # The ends are vertical once the pad is turned : the slot is along the pad
    node = draw_one(
        pad("OVAL", layer="11", radius=MM / 4, rotation="90", length=MM, ends="0 0 0 5")
    )

    assert node.drill == (1, 0.5)


def test_pad_outline_is_turned():
    ((number, outline),) = draw(pad(x=MM, rotation="90", number="3")).pads

    assert number == "3"
    # 1 x 2 mm, around (1, 0)
    corners = {(round(x, 3), round(y, 3)) for x, y in outline}
    assert corners == {(0.5, -1), (0.5, 1), (1.5, -1), (1.5, 1)}


def test_polygon_pad():
    points = f"0 0 {4 * MM} 0 {4 * MM} {2 * MM} 0 {2 * MM}"
    drawing = draw(pad("POLYGON", 2 * MM, MM, points=points, rotation="90"))

    (node,) = drawing.footprint.nodes
    assert (node.shape, node.at, node.size) == ("custom", (2, 1), (0.1, 0.1))
    # KiCad turns it by 90° counterclockwise : (1, -2) goes to (-2, -1)
    assert node.outline[0] == pytest.approx((1, -2))
    assert drawing.pads == [("1", [(0, 0), (4, 0), (4, 2), (0, 2)])]
    assert drawing.courtyard.boxes == [(0, 0, 4, 2)]


@pytest.mark.parametrize("layer, is_moved", [("1", True), ("11", False)])
def test_position_of_polygon_pad(layer, is_moved):
    # L-shaped pad, whose center is outside of it
    corners = [(0, 0), (4, 0), (4, 1), (1, 1), (1, 4), (0, 4)]
    points = " ".join(f"{x * MM} {y * MM}" for x, y in corners)
    drawing = draw(pad("POLYGON", 2 * MM, 2 * MM, layer=layer, points=points))

    (node,) = drawing.footprint.nodes
    assert (node.at != (2, 2)) == is_moved
    x, y = node.at
    assert node.outline[1] == pytest.approx((4 - x, 0 - y))
    assert drawing.courtyard.boxes


@pytest.mark.parametrize("rotation", [0, 45, 90, 180, 270])
def test_polygon_pad_is_turned_only_once(rotation):
    """The copper drawn by KiCad must be at the points given by EasyEDA"""
    points = [(4020, 2996), (4040, 2998), (4040, 3002), (4020, 3004)]
    nodes = " ".join(f"{x} {y}" for x, y in points)
    shape = f"PAD~POLYGON~4024~3000~8~20~1~~2~0~{nodes}~{rotation}~gge1~0"

    (pad,) = draw(shape).footprint.nodes
    assert pad.rotation == rotation
    # KiCad turns the points counterclockwise, with the Y axis downwards
    cos_rot, sin_rot = cos(radians(rotation)), sin(radians(rotation))
    copper = [
        (
            pad.at.x + node.x * cos_rot + node.y * sin_rot,
            pad.at.y - node.x * sin_rot + node.y * cos_rot,
        )
        for node in pad.outline
    ]
    assert len(copper) == len(points)
    for drawn, point in zip(copper, points):
        assert drawn == pytest.approx([to_mm(v) for v in point], abs=1e-3)


# Pads that are 10 long and 4 high before their rotation, on (100, 50)
EXPOSED_PADS = {
    "rectangle": "PAD~RECT~100~50~10~4~1~~57~0~~0~gge1~0~~Y~0~0~0.2~100,50",
    "turned": "PAD~RECT~100~50~4~10~1~~57~0~~90~gge1~0~~Y~0~0~0.2~100,50",
    "polygon": "PAD~POLYGON~100~50~10~4~1~~57~0~95 48 105 48 105 52 95 52~0~gge1~0",
}


@pytest.mark.parametrize("exposed_pad", EXPOSED_PADS.values(), ids=EXPOSED_PADS)
def test_thermal_via(exposed_pad):
    """C2844252 : the via has the number of the pad that it is on"""
    # It can be before its pad
    drawing = draw(pad(), "VIA~104~51~2.4~~0.6~gge3~0", exposed_pad)
    size, hole = (0.6, 0.6), (0.3, 0.3)  # 24 and 12 mil

    assert drawing.footprint.nodes[2:] == [
        Pad("57", "thru_hole", "circle", (26.416, 12.954), size, ("*.Cu",), hole)
    ]
    assert len(drawing.courtyard.boxes) == 2


def test_via_on_several_pads():
    drawing = draw(
        pad(number="9"), pad(number="10", rotation="90"), "VIA~0~0~2.4~~0.6~gge1"
    )

    assert drawing.footprint.nodes[-1].number == "9"


@pytest.mark.parametrize("exposed_pad", EXPOSED_PADS.values(), ids=EXPOSED_PADS)
def test_via_that_is_not_on_a_pad(exposed_pad, caplog):
    drawing = draw(exposed_pad, "VIA~101~54~2.4~~0.6~gge3~0")

    assert len(drawing.footprint.nodes) == 1
    assert "datasheet" in caplog.text


def test_hole():
    drawing = draw(f"HOLE~{MM}~0~{MM / 2}~gge1~0")

    assert drawing.footprint.nodes == [
        Pad("", "np_thru_hole", "circle", (1, 0), (1, 1), ("*.Cu", "*.Mask"), (1, 1))
    ]
    assert drawing.courtyard.boxes == [pytest.approx((0.5, -0.5, 1.5, 0.5))]


def test_text():
    path = f"M 0 0 L {MM} {2 * MM} M {3 * MM} 0 L 0 0"
    drawing = draw(text(path=path, rotation="90"))

    assert drawing.footprint.nodes == [
        Text("AB", (1.5, 1), "F.SilkS", size=1, thickness=0.15, rotation=90)
    ]
    assert drawing.courtyard.annotations == [(0, 0, 3, 2)]


@pytest.mark.parametrize(
    "rotation, center", [("", (3, -1)), ("90", (-1, -3)), ("180", (-3, 1))]
)
def test_text_without_drawing(rotation, center):
    # 3 characters of 2 mm, above the baseline that starts at (0, 0)
    node = draw_one(text("ABC", rotation, height=2 * MM))

    assert node.at == pytest.approx(center)


def test_text_of_the_bottom_is_mirrored():
    assert draw_one(text(layer="4")).is_mirrored


def test_hidden_text():
    drawing = draw(text(display="none"))

    assert drawing.footprint.nodes == drawing.courtyard.annotations == []


def test_unexpected_kind(caplog):
    assert draw("DIMENSION~3~M 0 0~gge1").footprint.nodes == []
    assert "DIMENSION" in caplog.text


def test_models_are_not_drawn(caplog):
    assert draw("SVGNODE~{}").footprint.nodes == []
    assert caplog.text == ""


def test_finish():
    drawing = draw(pad())
    drawing.finish()

    _, *courtyard, reference, user, value = drawing.footprint.nodes
    assert {node.layer for node in courtyard} == {"F.CrtYd"}
    # The pad is 1 mm high, with a clearance of 0.25 mm
    assert reference == Text("REF**", (0, -1.45), "F.SilkS", kind="reference")
    assert user == Text("${REFERENCE}", (0, 0), "F.Fab", kind="user")
    assert value == Text("NAME", (0, 1.45), "F.Fab", kind="value")


def test_no_courtyard(caplog):
    drawing = draw()
    drawing.finish()

    assert len(drawing.footprint.nodes) == 3
    assert "no courtyard" in caplog.text


@pytest.mark.parametrize(
    "shapes, kind",
    [
        ([pad()], "smd"),
        ([pad(layer="11", radius="1")], "through_hole"),
        ([pad(), pad(layer="11", radius="1")], "smd"),
        (["HOLE~0~0~1~gge1"], "smd"),
    ],
)
def test_kind_of_footprint(shapes, kind):
    drawing = draw(*shapes)
    drawing.finish()

    assert drawing.footprint.kind == kind
