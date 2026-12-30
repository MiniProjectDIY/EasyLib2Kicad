"""
Unit tests for the courtyard of the footprints.

EasyEDA has no courtyard. The one that is generated is the contour of the body of the
component and of its pads, plus a clearance : https://klc.kicad.org/footprint/f5/f5.3/
"""

import re
from math import cos, hypot, pi, radians, sin

import pytest

from easylib2kicad.footprint.courtyard import Courtyard, get_clearance
from easylib2kicad.kicad.kicad_mod import Circle, Polygon

from .shapes import draw, from_mm

F_CU, F_SILK, F_PASTE, F_FAB = "1", "3", "5", "12"
BODY, PINS, MARKING = "99", "100", "101"


def rectangle(min_x, min_y, max_x, max_y):
    return [(min_x, min_y), (max_x, min_y), (max_x, max_y), (min_x, max_y)]


def circle(radius, center=(0, 0)):
    return [
        (center[0] + radius * cos(i * pi / 16), center[1] + radius * sin(i * pi / 16))
        for i in range(32)
    ]


def corners(nodes, slanted=False):
    """Check that the lines make a single closed outline, and return its corners"""
    assert nodes
    for before, node in zip([nodes[-1], *nodes[:-1]], nodes):
        assert tuple(before.end) == tuple(node.start)
        assert node.layer == "F.CrtYd"
        assert node.width == 0.05
        # horizontal or vertical
        assert slanted or (node.start.x == node.end.x) != (node.start.y == node.end.y)
    points = [(node.end.x, node.end.y) for node in nodes]
    assert len(set(points)) == len(points)
    for value in (v for point in points for v in point):
        assert value == round(value, 2)  # KLC grid
    return points


def bounds(nodes):
    points = corners(nodes)
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return min(xs), min(ys), max(xs), max(ys)


class TestPads:
    """The real dimensions of the pads are used, whatever their shape is."""

    @pytest.mark.parametrize(
        "rotation, half_x, half_y", [(0, 2, 1), (90, 1, 2), (180, 2, 1), (-90, 1, 2)]
    )
    @pytest.mark.parametrize("is_round", [True, False])
    def test_right_angles(self, rotation, half_x, half_y, is_round):
        courtyard = Courtyard()
        courtyard.add_pad((0, 0), (4, 2), rotation, is_round)

        expected = (-half_x - 0.25, -half_y - 0.25, half_x + 0.25, half_y + 0.25)
        assert bounds(courtyard.draw()) == expected

    def test_rotated_rect_pad(self):
        courtyard = Courtyard()
        courtyard.add_pad((0, 0), (4, 2), 30)

        half_x = 2 * cos(radians(30)) + 1 * sin(radians(30)) + 0.25
        assert bounds(courtyard.draw())[2] == pytest.approx(half_x, abs=0.005)

    def test_rotated_oval_pad(self):
        courtyard = Courtyard()
        courtyard.add_pad((0, 0), (4, 2), 45, is_round=True)

        # 2mm segment, with 1mm radius ends
        half = 1 * cos(radians(45)) + 1 + 0.25
        assert bounds(courtyard.draw())[2] == pytest.approx(half, abs=0.005)

    def test_circular_pad_rotation_is_ignored(self):
        courtyard = Courtyard()
        courtyard.add_pad((0, 0), (2, 2), 45, is_round=True)
        assert bounds(courtyard.draw()) == (-1.25, -1.25, 1.25, 1.25)


class TestOutline:
    def test_follows_the_body_and_the_pads(self):
        courtyard = Courtyard()
        courtyard.add_polygon(rectangle(-1, -3, 1, 3), BODY)
        courtyard.add_pad((2, 0), (3, 1))

        assert set(corners(courtyard.draw())) == {
            (-1.25, -3.25),
            (1.25, -3.25),
            (1.25, -0.75),
            (3.75, -0.75),
            (3.75, 0.75),
            (1.25, 0.75),
            (1.25, 3.25),
            (-1.25, 3.25),
        }

    @pytest.mark.parametrize("pitch, count", [(1.27, 8), (2.5, 8), (3.2, 12)])
    def test_only_wide_gaps_between_pads_are_kept(self, pitch, count):
        """A gap is useless if no other component fits in it"""
        courtyard = Courtyard()
        courtyard.add_polygon(rectangle(-1, -5, 1, 5), BODY)
        courtyard.add_pad((2, -pitch / 2), (3, 0.6))
        courtyard.add_pad((2, pitch / 2), (3, 0.6))

        assert len(corners(courtyard.draw())) == count

    def test_small_steps_are_removed(self):
        """The pads of a resistor are slightly larger than its body"""
        courtyard = Courtyard()
        courtyard.add_polygon(rectangle(-1, -0.6, 1, 0.6), BODY)
        courtyard.add_pad((-1, 0), (1, 1.3))
        courtyard.add_pad((1, 0), (1, 1.3))

        assert len(corners(courtyard.draw())) == 4
        assert bounds(courtyard.draw()) == (-1.75, -0.9, 1.75, 0.9)

    def test_enclosed_area_is_filled(self):
        courtyard = Courtyard()
        for x, y, size in [
            (0, -5, (11, 1)),
            (0, 5, (11, 1)),
            (-5, 0, (1, 11)),
            (5, 0, (1, 11)),
        ]:
            courtyard.add_pad((x, y), size)

        assert len(corners(courtyard.draw())) == 4

    def test_separate_parts_are_in_the_same_courtyard(self):
        courtyard = Courtyard()
        courtyard.add_pad((0, 0), (1, 1))
        courtyard.add_pad((5, 5), (1, 1))

        assert len(corners(courtyard.draw())) == 4
        assert bounds(courtyard.draw()) == (-0.75, -0.75, 5.75, 5.75)

    @pytest.mark.parametrize("x", [0, 1, 2])
    def test_clearance_is_not_reduced_by_the_grid(self, x):
        """The edges of the pad are in the middle of the grid"""
        courtyard = Courtyard()
        courtyard.add_pad((x, 0), (0.65, 0.65))
        expected = (x - 0.58, -0.58, x + 0.58, 0.58)
        assert bounds(courtyard.draw()) == pytest.approx(expected)

    def test_nothing_to_draw(self):
        assert Courtyard().draw() == []


class TestBody:
    def test_l_shaped_body(self):
        courtyard = Courtyard()
        points = [(0, 0), (10, 0), (10, 3), (3, 3), (3, 10), (0, 10)]
        courtyard.add_polygon(points, BODY)

        assert set(corners(courtyard.draw())) == {
            (-0.25, -0.25),
            (10.25, -0.25),
            (10.25, 3.25),
            (3.25, 3.25),
            (3.25, 10.25),
            (-0.25, 10.25),
        }

    def test_cut_corners_do_not_make_steps(self):
        courtyard = Courtyard()
        courtyard.add_polygon([(0, 0), (6, 0), (8, 2), (8, 8), (0, 8)], BODY)
        assert len(corners(courtyard.draw())) == 4

    def test_mostly_empty_slanted_body(self):
        """The outline follows the slanted edges, without cutting them"""
        courtyard = Courtyard()
        courtyard.add_polygon([(0, 0), (10, 0), (0, 10)], BODY)

        points = corners(courtyard.draw(), slanted=True)

        assert {(-0.25, -0.25), (10.25, -0.25), (-0.25, 10.25)} <= set(points)
        assert len(points) == 5
        assert 10.5 <= min(x + y for x, y in points if min(x, y) > 0) <= 11.1

    @pytest.mark.parametrize("turned", [False, True])
    def test_curves_do_not_make_steps(self, turned):
        """
        Body of the inductor C19632966 : a circle, with a pad at the end of two corners
        """
        courtyard = Courtyard()
        angles = [radians(a) for a in range(-45, 46, 9)]
        arc = [(7.5 * sin(a), -7.5 * cos(a)) for a in angles]
        body = [(-9.3, -1.5), *arc, (9.3, -1.5)]
        body += [(-x, -y) for x, y in body]
        pads = [((-8.4, 0), (3.4, 2.9)), ((8.4, 0), (3.4, 2.9))]
        if turned:
            body = [(-y, x) for x, y in body]
            pads = [((-y, x), (height, width)) for (x, y), (width, height) in pads]
        courtyard.add_polygon(body, BODY)
        for at, size in pads:
            courtyard.add_pad(at, size)

        points = corners(courtyard.draw(), slanted=True)

        assert len(points) == 8
        xs, ys = zip(*points)
        size = (10.35, 7.75) if not turned else (7.75, 10.35)
        assert (max(xs), max(ys)) == size and (min(xs), min(ys)) == (-size[0], -size[1])
        # the clearance is kept all around the body
        for (x1, y1), (x2, y2) in zip([points[-1], *points[:-1]], points):
            length = hypot(x2 - x1, y2 - y1)
            for x, y in body:
                distance = ((x2 - x1) * (y - y1) - (y2 - y1) * (x - x1)) / length
                assert distance > 0.25 - 0.005

    def test_only_the_slanted_steps_are_replaced(self):
        """The tab of a SOT-89 has cut corners, but the step next to it is a real one"""
        courtyard = Courtyard()
        courtyard.add_polygon(rectangle(0, -2.3, 2.5, 2.3), BODY)
        tab = [(-0.5, -0.4), (-0.4, -0.6), (-0.2, -0.75), (0.1, -0.85), (2, -0.85)]
        courtyard.add_polygon(tab + [(2, 0), (2, 0.85), (-0.5, 0.85)], PINS)
        assert len(corners(courtyard.draw())) == 8

        courtyard = Courtyard()
        courtyard.add_polygon(rectangle(0, -2.3, 2.5, 2.3), BODY)
        tab = [(-1.5, -0.2), (-1.3, -0.5), (-1.0, -0.8), (-0.6, -1), (2, -1), (3, -0.2)]
        courtyard.add_polygon(tab + [(3, 0.2), (2, 1), (-1.5, 1)], PINS)
        points = corners(courtyard.draw(), slanted=True)
        assert {(-0.25, -2.55), (-0.25, -1.25)} <= set(points)

    def test_nearly_vertical_edges_are_not_slanted(self):
        """The side of the card holder C266612 is 0.1mm larger at its bottom"""
        courtyard = Courtyard()
        side = [(10, 0), (10.1, 4), (10.4, 4.3), (10.8, 4.7), (11.2, 5.2), (11.2, 9)]
        slot = [(8, 9), (8, 5), (2, 5), (2, 9)]
        courtyard.add_polygon([(0, 0), *side, *slot, (0, 9)], BODY)

        points = corners(courtyard.draw(), slanted=True)

        # long vertical edge, up to where the side is really slanted
        assert sum(10.35 <= x <= 10.45 and y in (-0.25, 3.75) for x, y in points) == 2

    @pytest.mark.parametrize(
        "size, clearance", [(1.0, 0.15), (1.4, 0.15), (1.6, 0.25), (5, 0.25)]
    )
    def test_clearance_depends_on_the_body_size(self, size, clearance):
        courtyard = Courtyard()
        courtyard.add_polygon(rectangle(0, 0, size, 0.5), BODY)
        assert bounds(courtyard.draw())[0] == -clearance

    def test_round_body(self):
        courtyard = Courtyard()
        courtyard.add_polygon(circle(5, center=(1, 2)), BODY)
        courtyard.add_pad((-1.5, 2), (2, 2), is_round=True)
        courtyard.add_pad((3.5, 2), (2, 2), is_round=True)

        (node,) = courtyard.draw()
        assert isinstance(node, Circle)
        assert tuple(node.center) == (1, 2)
        assert node.radius == 5.25
        assert node.layer == "F.CrtYd"
        assert node.width == 0.05

    def test_round_body_with_pads_outside(self):
        courtyard = Courtyard()
        courtyard.add_polygon(circle(3), BODY)
        courtyard.add_pad((0, 0), (10, 1))

        assert len(corners(courtyard.draw())) == 12
        assert bounds(courtyard.draw()) == (-5.25, -3.25, 5.25, 3.25)


class TestKindOfComponent:
    """Clearances of https://klc.kicad.org/footprint/f5/f5.3/, on real names"""

    @pytest.mark.parametrize(
        "name",
        [
            "CONN-SMD_4P-P1.00_SM04B-SRSS-TB-LF-SN",
            "HDR-TH_4P-P2.54-V-M",
            "USB-C_SMD-TYPE-C-31-M-12_1",
            "USB-3.1-SMD_U262-161N-4BVC11",
            "MICRO-USB-SMD_MICROXNJ_1",
            "TF-SMD_TF-01A",
            "RJ45-TH_HR911130A",
            "FPC-SMD_8P-P1.00_FPC1.0-8P-SJ",
            "HDMI-SMD_19P-P0.50-H-F",
            "AUDIO-SMD_PJ-320D-1",
            "DC-IN-TH_DC-005-5.5-2.0",
            "RF-SMD_FRF05002-JSS103M",
            "SMA-TH_BWSMA-KE-Z001",
            "ANT-SMD_UFL-R-SMT-1-10",
            "ANT-TH_KH-BNC75-3511",
            # crystals and oscillators
            "CRYSTAL-SMD_4P-L3.2-W2.5-BL",
            "OSC-TH_L10.0-W4.5-P5.00",
            # canned capacitors
            "CAP-SMD_BD6.3-L6.6-W6.6-FD",
            "CAP-TH_BD10.0-P5.00-D1.0-FD",
        ],
    )
    def test_connectors_crystals_and_canned_capacitors(self, name):
        assert get_clearance(name, "U?") == 50

    @pytest.mark.parametrize(
        "name",
        [
            "FBGA-484_L23.0-W23.0-R22-C22-P1.00-TL",
            "UFBGA-100_L7.0-W7.0-P0.50-TL_ST_STM32",
            "BGA-64_L9.0-W9.0",
            "WLCSP-12_L1.4-W1.6",
        ],
    )
    def test_bga(self, name):
        assert get_clearance(name, "U?") == 100

    @pytest.mark.parametrize(
        "name",
        [
            "SMA_L4.3-W2.6-LS5.2-RD",  # diode, not a coaxial connector
            "LFCSP-20_L4.0-W4.0",  # has leads
            "SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR",
            "CAP-SMD_L3.2-W1.6-RD-C7171",
            "CAP-TH_L18.0-W8.5-P15.00-D0.8",
            "IND-SMD_L7.0-W7.0_SMDRS70XX",
            "SW-TH_SS-12D10L5",
            "BUZ-TH_BD12.0-P7.60-D0.6-FD",
            "C0402",
            "",
        ],
    )
    def test_other_components(self, name):
        assert get_clearance(name, "U?") is None

    @pytest.mark.parametrize(
        "prefix, clearance",
        [("TXAL?", 50), ("X?", 50), ("CN?", 50), ("U?", None), ("", None)],
    )
    def test_prefix_is_used_when_the_name_is_unknown(self, prefix, clearance):
        assert get_clearance("FC-135R_L3.2-W1.5", prefix) == clearance

    def test_kind_has_priority_over_the_size(self):
        courtyard = Courtyard(clearance=100)
        courtyard.add_polygon(rectangle(0, 0, 1, 1), BODY)
        assert bounds(courtyard.draw()) == (-1, -1, 2, 2)


class TestTextPositions:
    def positions(self, courtyard):
        return courtyard.text_positions(courtyard.draw())

    def test_texts_are_out_of_the_courtyard(self):
        courtyard = Courtyard()
        courtyard.add_polygon(rectangle(-2, -3, 4, 1), BODY)

        assert self.positions(courtyard) == [
            (1, -3.95),
            (1, -1),
            (1, 1.95),
        ]

    def test_round_component(self):
        courtyard = Courtyard()
        courtyard.add_polygon(circle(5), BODY)
        assert self.positions(courtyard) == [(0, -5.95), (0, 0), (0, 5.95)]

    @pytest.mark.parametrize("layer", [F_SILK, F_FAB])
    def test_texts_do_not_overlap_the_drawings(self, layer):
        courtyard = Courtyard()
        courtyard.add_polygon(rectangle(-1, -1, 1, 1), BODY)
        courtyard.add_line([(0, 0), (5, 3)], 0.2, layer)
        courtyard.add_circle((-2, -2), 0.1, layer)  # pin 1 marker

        # still centered on the component
        assert self.positions(courtyard) == [(0, -2.8), (0, 0), (0, 3.8)]

    def test_texts_do_not_overlap_other_texts(self):
        position = "~".join(from_mm(-1, -2.4).split())
        path = f"M {from_mm(-1, -2.4)} L {from_mm(1, -3.6)}"
        text = f"TEXT~L~{position}~0.8~0~0~3~~4.5~ON~{path}~~id"
        courtyard = draw(text).courtyard
        courtyard.add_polygon(rectangle(-1, -1, 1, 1), BODY)

        assert self.positions(courtyard)[0] == (0, -4.3)

    def test_empty_footprint(self):
        assert self.positions(Courtyard()) == [(0, -0.7), (0, 0), (0, 0.7)]


class TestLayers:
    @pytest.mark.parametrize("layer", [F_FAB, F_SILK, F_PASTE, MARKING, "15"])
    def test_drawings_are_ignored(self, layer):
        courtyard = Courtyard()
        courtyard.add_polygon(rectangle(-1, -1, 1, 1), BODY)
        courtyard.add_polygon(rectangle(-3, -3, 3, 3), layer)
        courtyard.add_circle((5, 5), 1, layer)
        courtyard.add_line([(-9, 0), (9, 0)], 0.1, layer)

        assert bounds(courtyard.draw()) == (-1.25, -1.25, 1.25, 1.25)

    @pytest.mark.parametrize("layer", [F_CU, PINS, None])
    def test_part_of_the_component(self, layer):
        courtyard = Courtyard()
        courtyard.add_polygon(rectangle(-1, -1, 1, 1), BODY)
        courtyard.add_polygon(rectangle(0, 0, 3, 1), layer)

        assert bounds(courtyard.draw()) == (-1.25, -1.25, 3.25, 1.25)

    def test_body_is_guessed_from_the_drawings(self):
        courtyard = Courtyard()
        courtyard.add_pad((0, 0), (1, 1))
        silkscreen = [(-3, -2), (3, -2), (3, 2), (-3, 2), (-3, -2)]
        courtyard.add_line(silkscreen, 0.2, F_SILK)
        courtyard.add_circle((-3.5, -2.5), 0.1, F_SILK)  # pin 1 marker
        assert bounds(courtyard.draw()) == (-3.35, -2.35, 3.35, 2.35)

        # more reliable than the silkscreen
        courtyard.add_polygon(rectangle(-2.5, -1.5, 2.5, 1.5), F_FAB)
        assert bounds(courtyard.draw()) == (-2.75, -1.75, 2.75, 1.75)


class TestShapes:
    """The shapes of the footprints give the right dimensions to the courtyard"""

    def bounds(self, *shapes):
        return bounds(draw(*shapes).courtyard.draw())

    @pytest.mark.parametrize("shape", ["RECT", "OVAL"])
    @pytest.mark.parametrize(
        "rotation, expected",
        [(0, (-0.25, 0.25, 2.25, 1.75)), (90, (0.25, -0.25, 1.75, 2.25))],
    )
    def test_pad(self, shape, rotation, expected):
        position, size = from_mm(1, 1).split(), from_mm(2, 1).split()
        fields = [shape, *position, *size, F_CU, "", "1", "0", "", str(rotation)]
        assert self.bounds("PAD~" + "~".join(fields)) == expected

    def test_polygon_pad(self):
        points = from_mm(0, 0, 3, 0, 3, 2, 0, 2)
        pad = f"PAD~POLYGON~0~0~0~0~{F_CU}~~1~0~{points}~0"
        assert self.bounds(pad) == (-0.25, -0.25, 3.25, 2.25)

    def test_hole(self):
        hole = f"HOLE~0~0~{from_mm(1)}~id"
        assert self.bounds(hole) == (-1.25, -1.25, 1.25, 1.25)

    def test_track(self):
        track = f"TRACK~{from_mm(0.2)}~{F_CU}~~{from_mm(0, 0, 2, 0, 2, 1)}~id"
        assert self.bounds(track) == (-0.35, -0.35, 2.35, 1.35)

    def test_rectangle(self):
        size = "~".join(from_mm(3, 2).split())
        shape = f"RECT~0~0~{size}~{F_CU}~id~0~{from_mm(0.1)}"
        assert self.bounds(shape) == (-0.3, -0.3, 3.3, 2.3)

    def test_circle(self):
        dimensions = "~".join(from_mm(1, 1, 0.5, 0.2).split())
        assert self.bounds(f"CIRCLE~{dimensions}~{F_CU}") == (0.15, 0.15, 1.85, 1.85)

    @pytest.mark.parametrize(
        "shape",
        [
            f"TRACK~1~22~~{from_mm(0, 0, 1, 1)}~id",
            f"CIRCLE~0~0~{from_mm(1)}~{from_mm(0.1)}~22",
        ],
        ids=["track", "circle"],
    )
    def test_unexpected_layer(self, shape):
        assert draw(shape).courtyard.draw() == []

    def arc(self, is_large, sweep, *end):
        path = f"M 0 0 A {from_mm(2, 2)} 0 {is_large} {sweep} {from_mm(*end)}"
        return f"ARC~0~{F_CU}~~{path}~~id"

    @pytest.mark.parametrize("sweep, min_x", [(1, 0), (0, -4)])
    def test_full_circle(self, sweep, min_x):
        assert self.bounds(self.arc(1, sweep, 0, 0)) == pytest.approx(
            (min_x - 0.25, -2.25, min_x + 4.25, 2.25)
        )

    @pytest.mark.parametrize(
        "sweep, expected",
        [(1, (-0.25, -2.25, 4.25, 0.25)), (0, (-0.25, -0.25, 4.25, 2.25))],
    )
    def test_only_the_drawn_part_of_an_arc_counts(self, sweep, expected):
        assert self.bounds(self.arc(0, sweep, 4, 0)) == expected

    @pytest.mark.parametrize(
        "path",
        [
            "M {0} {0} L {4} {0} L {4} {2} L {0} {2} Z",
            # several points after the same command
            "M {0} {0} L {4} {0} {4} {2} {0} {2} Z",
            "M {0} {0} {4} {0} {4} {2} {0} {2} Z",
            "M{0},{0} L{4},{0},{4},{2} L{0},{2}Z",
        ],
    )
    def test_body(self, path):
        path = path.format(*from_mm(*range(5)).split())
        drawing = draw(f"SOLIDREGION~{BODY}~~{path}~solid~id")

        assert bounds(drawing.courtyard.draw()) == (-0.25, -0.25, 4.25, 2.25)
        (polygon,) = drawing.footprint.nodes
        assert isinstance(polygon, Polygon)
        assert len(polygon.points) == 4

    def test_cutout_of_the_board(self):
        path = f"M 0 0 L {from_mm(4, 0)} L {from_mm(4, 2)} L {from_mm(0, 2)} Z"
        cutout = f"SOLIDREGION~{F_SILK}~~{path}~npth~id"
        assert self.bounds(cutout) == (-0.25, -0.25, 4.25, 2.25)


# Shapes of real components, as sent by EasyEDA. The origin of the footprints is 4000,
# 3000.
SOT_23 = [  # C20526
    "CIRCLE~4005.748~3004.331~0.394~0.7874~12~gge1012~0~~",
    "SOLIDREGION~99~~M 3997.4409 3005.7087 L 3997.4409 2994.2913 L 4002.5591 2994.2913 "
    "L 4002.5591 3005.7087 Z ~solid~gge999~~~~0",
    "TRACK~0.6~3~~4002.8591 2993.9913 3997.1409 2993.9913 3997.1409 2998.0528~id~0",
    "PAD~RECT~4003.937~3003.74~3.937~2.5591~1~~1~0~~0~gge1002~0~~Y~0",
    "PAD~RECT~4003.937~2996.26~3.937~2.5591~1~~2~0~~0~gge1005~0~~Y~0",
    "PAD~RECT~3996.063~3000~3.937~2.5591~1~~3~0~~0~gge1008~0~~Y~0",
]
SLIDE_SWITCH = [  # C319012
    "CIRCLE~3974.5~3013.689~0.118~0.2362~101~gge34~0~~",
    "SOLIDREGION~99~~M 3974.5 2986.311 L 4025.5 2986.311 L 4025.5 3013.689 "
    "L 3974.5 3013.689 Z~solid~gge30~~~~0",
    "RECT~3975~2986.811~50~26.378~3~gge25~0~1~none~~~",
    "PAD~OVAL~3981.496~3000~7.874~11.811~11~~1~2.5591~~0~gge5~7.874~~Y~0",
    "PAD~OVAL~4000~3000~7.874~11.811~11~~2~2.5591~~0~gge10~7.874~~Y~0",
    "PAD~OVAL~4018.504~3000~7.874~11.811~11~~3~2.5591~~0~gge15~7.874~~Y~0",
]


class TestCreateFootprint:
    """The courtyard and the texts in the file of a footprint"""

    @pytest.fixture
    def generate(self, create):
        def run(shapes, name="test_footprint", prefix="U?"):
            origin = (4000, 3000)
            content = create(*shapes, title=name, pre=prefix, origin=origin).content
            run.texts = re.findall(r"\(fp_text (\w+) .* \(at (\S+) (\S+)\)", content)
            return [line for line in content.splitlines() if "F.CrtYd" in line]

        return run

    def points(self, lines):
        number = r"(-?[\d.]+)"
        found = set()
        for line in lines:
            assert "(width 0.05)" in line
            match = re.search(
                rf"\(fp_line \(start {number} {number}\) \(end {number} {number}\)",
                line,
            )
            found.add((float(match[1]), float(match[2])))
        return found

    def test_space_around_a_single_pin_is_free(self, generate):
        assert self.points(generate(SOT_23)) == {
            # pin 3
            (-0.9, -0.58),
            (-1.75, -0.58),
            (-1.75, 0.58),
            (-0.9, 0.58),
            # body
            (-0.9, 1.7),
            (0.9, 1.7),
            (0.9, -1.7),
            (-0.9, -1.7),
            # pins 1 and 2
            (0.9, 1.53),
            (1.75, 1.53),
            (1.75, -1.53),
            (0.9, -1.53),
        }

    def test_body_larger_than_the_pads(self, generate):
        assert self.points(generate(SLIDE_SWITCH)) == {
            (-6.73, -3.73),
            (6.73, -3.73),
            (6.73, 3.73),
            (-6.73, 3.73),
        }

    def test_texts_do_not_overlap_the_component(self, generate):
        generate(SLIDE_SWITCH)
        assert [(kind, float(x), float(y)) for kind, x, y in generate.texts] == [
            ("reference", 0, -4.43),
            ("user", 0, 0),
            ("value", 0, 4.43),
        ]

    @pytest.mark.parametrize(
        "name, prefix, half_x, half_y",
        [
            ("CONN-TH_3P", "U?", 6.98, 3.98),
            ("unknown", "CN?", 6.98, 3.98),
            ("BGA-3", "U?", 7.48, 4.48),
        ],
    )
    def test_clearance_depends_on_the_kind(
        self, generate, name, prefix, half_x, half_y
    ):
        points = self.points(generate(SLIDE_SWITCH, name, prefix))
        assert points == {
            (-half_x, -half_y),
            (half_x, -half_y),
            (half_x, half_y),
            (-half_x, half_y),
        }

    def test_round_component(self, generate):
        body = (
            "SOLIDREGION~99~~M 3980.315 3000 A 19.685 19.685 0 1 1 4019.685 3000 "
            "A 19.685 19.685 0 1 1 3980.315 3000 Z ~solid~gge109~~~~0"
        )
        (line,) = generate([body])
        assert "(fp_circle (center 0" in line
        assert "(end 5.25 0" in line

    def test_no_pad_and_no_body(self, generate, caplog):
        assert generate(["TEXT~L~4000~3000~0.8~0~0~3~~4.5~ON~~~id~~0~pinpart"]) == []
        assert "no courtyard" in caplog.text
