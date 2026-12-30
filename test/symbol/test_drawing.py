"""
Unit tests for the conversion of the shapes of the symbols.
"""

import math

import pytest

from easylib2kicad.geometry import Box

from .shapes import draw, get_data, pin, text, write_nodes

STROKE = "(stroke (width 0) (type default) (color 0 0 0 0))"
FILLED, UNFILLED = "(fill (type background))", "(fill (type none))"


def test_rectangle():
    drawing = draw("R~400~290~2~2~20~10~#880000~1~0~none~gge1~0~", origin=(400, 300))

    assert write_nodes(drawing) == [
        f"(rectangle (start 0 2.54) (end 5.08 0) {STROKE} {FILLED})"
    ]
    assert drawing.graphics == [Box(0, 0, 5.08, 2.54)]


def test_origin_without_pin_can_be_texts():
    drawing = draw("E~400~290~10~10~#880000", origin=("400", "300"))
    (line,) = write_nodes(drawing)

    assert line == f"(circle (center 0 2.54) (radius 2.54) {STROKE} {FILLED})"


def test_circle():
    assert draw("E~10~0~10~10~#880000~1~0").graphics == [Box(0, -2.54, 5.08, 2.54)]


@pytest.mark.parametrize("style, name", [("0", "default"), ("1", "dash"), ("2", "dot")])
def test_line_styles(style, name):
    line = f"PL~0 0 10 0~#880000~1~{style}~none~gge1~0"
    rectangle = f"R~0~0~~~10~10~#880000~1~{style}"

    for node in write_nodes(draw(line, rectangle)):
        assert f"(type {name})" in node


OPEN = f"(polyline (pts (xy 0 0) (xy 2.54 0) (xy 2.54 -2.54)) {STROKE} {UNFILLED})"
CLOSED = (
    f"(polyline (pts (xy 0 0) (xy 2.54 0) (xy 2.54 -2.54) (xy 0 0)) {STROKE} {FILLED})"
)


@pytest.mark.parametrize(
    "shape, expected",
    [
        ("PL~0 0 10 0 10 10~#880000~1~0", OPEN),
        ("PG~0 0 10 0 10 10~#880000~1~0", CLOSED),
        ("PT~M 0 0 L 10 0 L 10 10~#880000", OPEN),
        ("PT~M 0 0 L 10 0 L 10 10 Z~#880000", CLOSED),
        ("PT~M0,0 L10,0 L10,10z~#880000", CLOSED),
        ("AR~part_arrowhead~0~0~gge1~180~M 0 0 L 10 0 L 10 10~#880000", CLOSED),
    ],
)
def test_lines(shape, expected):
    drawing = draw(shape)

    assert write_nodes(drawing) == [expected]
    assert drawing.graphics == [Box(0, -2.54, 2.54, 0)]


def test_curve_is_not_a_polygon():
    """The curves of the HDMI connector C111617 were drawn as triangles"""
    path = "M390 420 C420 420 420 420 430 450"
    (content,) = write_nodes(draw(f"PT~{path}~#000000~1~0~none~gge1~0"))

    assert content.count("(xy ") > 10
    assert "(fill (type none))" in content


def test_nothing_to_draw(caplog):
    drawing = draw("PL~~#880000~1~0", "PT~~#880000", "A~M 0 0 A 5 5 0 0 1 0 0~~#880000")

    assert drawing.graphics == []
    assert not caplog.records


def test_arc():
    drawing = draw("A~M 0 0 A 10 10 0 0 1 10 10~~#880000")

    # A quarter of a circle around (0, 10)
    assert write_nodes(drawing) == [
        f"(arc (start 0 0) (mid 1.796 -0.744) (end 2.54 -2.54) {STROKE} {UNFILLED})"
    ]
    assert drawing.graphics == [Box(0, -2.54, 2.54, 0)]


def test_half_circle_is_two_arcs():
    drawing = draw("A~M 0 0 A 10 10 0 0 1 20 0~~#880000")

    first, second = write_nodes(drawing)
    assert "(start 0 0) (mid 0.744 1.796) (end 2.54 2.54)" in first
    assert "(start 2.54 2.54) (mid 4.336 1.796) (end 5.08 0)" in second
    assert drawing.graphics == [Box(0, 0, 5.08, 2.54)]


def arc_angle(start, mid, end):
    """Angle covered by an arc, in degrees, from the inscribed angle at its middle"""
    a, b = (math.atan2(p[1] - mid[1], p[0] - mid[0]) for p in (start, end))
    inscribed = abs((a - b + math.pi) % (2 * math.pi) - math.pi)
    return 360 - 2 * math.degrees(inscribed)


@pytest.mark.parametrize(
    "path, bump",
    [
        # turn of the coil of an inductor (C167753), slightly over 180°, bumping upwards
        ("M -4 0.07 A 4 3.9 0 1 1 3.965 0.074", 1),
        # the same one, drawn from right to left
        ("M 3.965 0.074 A 4 3.9 0 1 0 -4 0.07", 1),
        # exactly 180°, upwards and downwards
        ("M -5 0 A 5 5 0 0 1 5 0", 1),
        ("M -5 0 A 5 5 0 0 0 5 0", -1),
        # 270°
        ("M -5 5 A 7.0710678 7.0710678 0 1 1 5 5", 1),
    ],
)
def test_wide_arcs_are_split(path, bump):
    # KiCad turns the arcs over 180° to the other side with the file version we use
    drawing = draw(f"A~{path}~~#880000~1~0~none~id~0")
    first, second = drawing.units[0].nodes

    assert first.end == second.start
    assert first.end[0] == pytest.approx(0, abs=0.01)
    assert first.end[1] * bump > 0
    for arc in (first, second):
        assert arc_angle(arc.start, arc.mid, arc.end) < 175


def test_extent_of_an_arc():
    """Over 180°, only the drawn part of the circle counts"""
    (box,) = draw("A~M -8 6 A 10 10 0 1 1 8 6~~#880000~1~0~none~id~0").graphics

    assert box == pytest.approx((-2.54, -1.524, 2.54, 2.54), abs=0.01)


def test_unreadable_arc(caplog):
    assert draw("A~M 0 0 L 10 10~~#880000").units[0].nodes == []
    assert [record.levelname for record in caplog.records] == ["ERROR"]


def test_unexpected_kind(caplog):
    assert draw("PI~M 0 0~~#880000").units[0].nodes == []
    assert "PI" in caplog.text


@pytest.mark.parametrize(
    "size, expected",
    # Without unit, this is a number of pixels of 0.75 pt
    [("10pt", 2.54), ("40", 7.62), ("40px", 7.62), ("", 1.778)],
)
def test_text_size(size, expected):
    (line,) = write_nodes(draw(text(size=size)))

    assert f"(size {expected} {expected})" in line


# The text is 2 characters long, that are 2.54 mm wide
@pytest.mark.parametrize(
    "rotation, anchor, angle, justify, box",
    [
        ("0", "start", 0, "left bottom", (0, -2.54, 5.08, 2.54)),
        ("", "", 0, "left bottom", (0, -2.54, 5.08, 2.54)),
        ("0", "middle", 0, "bottom", (-2.54, -2.54, 2.54, 2.54)),
        ("0", "end", 0, "right bottom", (-5.08, -2.54, 0, 2.54)),
        ("180", "start", 0, "right top", (-5.08, -2.54, 0, 2.54)),
        ("180", "end", 0, "left top", (0, -2.54, 5.08, 2.54)),
        ("270", "start", 900, "left bottom", (-2.54, 0, 2.54, 5.08)),
        ("90", "start", 900, "right top", (-2.54, -5.08, 2.54, 0)),
        ("90", "middle", 900, "top", (-2.54, -2.54, 2.54, 2.54)),
    ],
)
def test_text_position(rotation, anchor, angle, justify, box):
    drawing = draw(text(rotation=rotation, anchor=anchor))

    assert write_nodes(drawing) == [
        f'(text "AB" (at 0 0 {angle}) '
        f"(effects (font (size 2.54 2.54)) (justify {justify})))"
    ]
    assert drawing.graphics == [pytest.approx(box)]


def test_hidden_text():
    assert draw(text(display="0")).graphics == []


def test_pin():
    drawing = draw(pin(size="10pt"))

    font = "(effects (font (size 2.54 2.54)))"
    assert write_nodes(drawing) == [
        "(pin unspecified line (at 0 0 0) (length 2.54) "
        f'(name "IN" {font}) (number "1" {font}))'
    ]
    assert drawing.pins == drawing.units[0].nodes
    assert drawing.graphics == []


@pytest.mark.parametrize(
    "kind, name",
    [
        ("0", "unspecified"),
        ("1", "input"),
        ("2", "output"),
        ("3", "bidirectional"),
        ("4", "power_in"),
        ("", "unspecified"),
    ],
)
def test_pin_type(kind, name):
    assert draw(pin(kind=kind)).pins[0].kind == name


@pytest.mark.parametrize(
    "dot, clock, style",
    [
        ("0", "0", "line"),
        ("1", "0", "inverted"),
        ("0", "1", "clock"),
        ("1", "1", "inverted_clock"),
    ],
)
def test_pin_style(dot, clock, style):
    assert draw(pin(dot=dot, clock=clock)).pins[0].style == style


def test_pin_texts():
    drawing = draw(pin(number="P2"), pin(number="", name="Factory\ntest"))

    first, second = drawing.pins
    # The number that is not displayed is only used without the other one
    assert (first.number, second.number) == ("P2", "9")
    assert second.name == "Factory test"
    assert (first.name_size, first.number_size) == (1, 1)


def test_pin_with_unknown_length(caplog):
    (added,) = draw(pin(path="M 0 0 L 5 5", rotation="0", number="A7")).pins

    assert (added.rotation, added.length) == (180, 2.54)
    assert "A7" in caplog.text and "IN" in caplog.text


def test_pin_without_last_parts():
    (added,) = draw("^^".join(pin().split("^^")[:4])).pins

    assert (added.name, added.number) == ("IN", "9")


def test_displayed_pin_texts():
    drawing = draw(pin(show_name="0", show_number="0"))
    assert (drawing.show_pin_names, drawing.show_pin_numbers) == (False, False)

    drawing.add_unit("NAME_2_1", get_data(pin(show_name="0")))
    assert (drawing.show_pin_names, drawing.show_pin_numbers) == (False, True)

    drawing.add_unit("NAME_3_1", get_data(pin(), pin(show_name="0")))
    assert drawing.show_pin_names
