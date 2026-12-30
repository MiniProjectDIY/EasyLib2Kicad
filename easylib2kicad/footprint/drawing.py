"""
Conversion of the drawings of an EasyEDA footprint to a KiCad one.
"""

import logging
from math import dist, sqrt

from ..easyeda.arcs import arc_to_points, find_arc
from ..easyeda.shapes import MODEL, Fields, get_kind
from ..easyeda.svg import parse_arc, parse_points, path_to_points
from ..easyeda.units import to_mm, to_position, to_size
from ..geometry import get_bounds
from ..kicad.kicad_mod import Arc, Circle, Line, Pad, Polygon, Rectangle, Text
from .courtyard import Courtyard
from .layers import BOARD_EDGE_LAYER, get_layer
from .pad_geometry import HOLE_STEP, get_drill, get_point_inside, is_inside, rotate

FIELDS = {
    "TRACK": Fields({"width": 1}, {"layer": 2, "points": 4}),
    "ARC": Fields({"width": 1}, {"layer": 2, "path": 4}),
    "CIRCLE": Fields({"x": 1, "y": 2, "radius": 3, "width": 4}, {"layer": 5}),
    "RECT": Fields(
        {"x": 1, "y": 2, "width": 3, "height": 4, "line_width": 8}, {"layer": 5}
    ),
    "SOLIDREGION": Fields(texts={"layer": 1, "path": 3, "type": 4}),
    "PAD": Fields(
        {"x": 2, "y": 3, "width": 4, "height": 5, "rotation": 11},
        {
            "shape": 1,
            "layer": 6,
            "number": 8,
            "hole_radius": 9,
            "points": 10,
            "hole_length": 13,
            "hole_ends": 14,
        },
    ),
    "VIA": Fields({"x": 1, "y": 2, "diameter": 3, "hole_radius": 5}),
    "HOLE": Fields({"x": 1, "y": 2, "radius": 3}),
    "TEXT": Fields(
        {"x": 2, "y": 3, "width": 4, "rotation": 5, "height": 9},
        {"layer": 7, "text": 10, "path": 11, "display": 12},
    ),
}
# Kinds of shapes that can draw the edge of the board
EDGE_KINDS = ("TRACK", "ARC", "CIRCLE", "RECT", "SOLIDREGION")

# The leads and the balls of the component, that are on the center of the pads
LEAD_LAYER = "100"
HOLE_LAYERS = ("*.Cu", "*.Mask")
# Kind and layers of the pads, by EasyEDA layer
PAD_LAYERS = {
    "1": ("smd", ("F.Cu", "F.Mask", "F.Paste")),
    "2": ("smd", ("B.Cu", "B.Mask", "B.Paste")),
    "11": ("thru_hole", HOLE_LAYERS),
}
PAD_SHAPES = {"OVAL": "oval", "RECT": "rect", "ELLIPSE": "circle", "POLYGON": "custom"}
# Size (mm) of a custom pad, that its outline is added to : it has to be smaller
CUSTOM_PAD_SIZE = (0.1, 0.1)

# Width (mm) of the line around the filled shapes. EasyEDA does not draw any, so the
# copper and the openings of the paste and of the mask would be larger with one.
OUTLINE_WIDTHS = {
    **dict.fromkeys(["F.Cu", "B.Cu", "F.Paste", "B.Paste", "F.Mask", "B.Mask"], 0),
    **dict.fromkeys(["F.SilkS", "B.SilkS"], 0.12),
    **dict.fromkeys(["F.Fab", "B.Fab"], 0.1),
}
DEFAULT_OUTLINE_WIDTH = 0.15
# A filled shape would hide what is under it on the first ones, the last one is a cutout
UNFILLED_LAYERS = ("Cmts.User", "Dwgs.User", "Edge.Cuts")

TEXT_HEIGHT_STEP = 0.05  # mm
# Two points that are closer than this distance (mm) are the same one
SAME_POINT = 1e-6
# Dimension (mm) of an arc that can be lost once its points are rounded
MIN_ARC = 0.002


class FootprintDrawing:
    """
    Add the shapes of EasyEDA to a footprint, except the 3D models.

    footprint : the kicad_mod.Footprint
    origin : (x, y) of the origin of the footprint, in EasyEDA units
    clearance : the one of the courtyard, see courtyard.get_clearance
    """

    def __init__(self, footprint, origin=(0, 0), clearance=None):
        self.footprint = footprint
        self.origin = tuple(float(coord) for coord in origin)
        self.courtyard = Courtyard(clearance)
        self.pads = []  # (number, points of the outline in mm)
        self.has_board_edge = False

    def to_mm(self, points):
        """Convert points (x, y) of EasyEDA to the ones of the footprint"""
        return [
            tuple(to_position(float(c) - o) for c, o in zip(point, self.origin))
            for point in points
        ]

    def draw(self, shapes):
        """Add the shapes, a list of texts "KIND~...~..." """
        drawings = []  # (kind, fields)
        for shape in shapes:
            kind = get_kind(shape)
            if kind in FIELDS:
                drawings.append((kind, FIELDS[kind].read(shape)))
            elif kind != MODEL:
                logging.warning(f"footprint : unexpected shape {kind}, ignored")
        # The pads have to be known to add the vias
        drawings.sort(key=lambda drawing: drawing[0] == "VIA")

        if any(
            kind in EDGE_KINDS and fields.layer == BOARD_EDGE_LAYER
            for kind, fields in drawings
        ):
            self.has_board_edge = True
            logging.warning(
                "footprint : this component is on the edge of the board. This edge and "
                f"its cutouts are drawn on {get_layer(BOARD_EDGE_LAYER)}, the outline "
                "of the board (Edge.Cuts) has to follow it"
            )

        draw_functions = {
            "TRACK": self._draw_track,
            "ARC": self._draw_arc,
            "CIRCLE": self._draw_circle,
            "RECT": self._draw_rectangle,
            "SOLIDREGION": self._draw_region,
            "PAD": self._draw_pad,
            "VIA": self._draw_via,
            "HOLE": self._draw_hole,
            "TEXT": self._draw_text,
        }
        for kind, fields in drawings:
            draw_functions[kind](fields)

    def finish(self):
        """Add the courtyard and the texts, once all the shapes are added"""
        courtyard = self.courtyard.draw()
        if not courtyard:
            logging.warning("footprint : no pad and no body found, no courtyard added")
        self.footprint.nodes += courtyard

        above, center, below = self.courtyard.text_positions(courtyard)
        self.footprint.nodes += [
            Text("REF**", above, "F.SilkS", kind="reference"),
            Text("${REFERENCE}", center, "F.Fab"),
            Text(self.footprint.name, below, "F.Fab", kind="value"),
        ]

        # A SMD component can also have through-hole pads, e.g. the shield of a USB
        # connector : it is still in the position files
        kinds = {node.kind for node in self.footprint.nodes if isinstance(node, Pad)}
        is_through_hole = "thru_hole" in kinds and "smd" not in kinds
        self.footprint.kind = "through_hole" if is_through_hole else "smd"

    def _draw_track(self, shape):
        layer, width = get_layer(shape.layer), to_size(shape.width)
        points = self.to_mm(parse_points(shape.points))
        for start, end in zip(points, points[1:]):
            self.footprint.append(Line(layer, width, start, end))
            self.courtyard.add_line([start, end], width, shape.layer)

    def _draw_arc(self, shape):
        arc = parse_arc(shape.path)
        if arc is None:
            logging.error(f"footprint : unexpected arc {shape.path}, ignored")
            return

        width = to_size(shape.width)
        start, radii, *arguments, end = arc
        rounded_ends = self.to_mm([start, end])
        # The center of a half circle would move a lot if its ends were rounded
        start, end = (
            tuple(to_mm(c - o) for c, o in zip(point, self.origin))
            for point in (start, end)
        )
        rx, ry = (to_mm(abs(radius)) for radius in radii)

        if all(abs(a - b) < SAME_POINT for a, b in zip(start, end)):
            # EasyEDA draws a full circle, while SVG would not draw anything
            _, _, is_clockwise = arguments
            center = (start[0] + (rx if is_clockwise else -rx), start[1])
            self._add_circle(_round(center), round(rx, 3), width, shape.layer)
            return

        points = arc_to_points(start, (rx, ry), *arguments, end)
        self.courtyard.add_line([start, *points], width, shape.layer)
        # KiCad only has arcs of circles
        radius = sqrt(rx * ry)
        circle_arc = (start, (radius, radius), *arguments, end)
        self.footprint.append(
            _create_arc(get_layer(shape.layer), width, circle_arc, rounded_ends)
        )

    def _draw_circle(self, shape):
        if shape.layer == LEAD_LAYER:
            return
        (center,) = self.to_mm([(shape.x, shape.y)])
        radius, width = to_position(shape.radius), to_size(shape.width)
        self._add_circle(center, radius, width, shape.layer)

    def _add_circle(self, center, radius, width, layer):
        self.footprint.append(Circle(get_layer(layer), width, center, radius))
        self.courtyard.add_circle(center, radius + width / 2, layer)

    def _draw_rectangle(self, shape):
        layer, width = get_layer(shape.layer), to_size(shape.line_width)
        first, last = self.to_mm(
            [(shape.x, shape.y), (shape.x + shape.width, shape.y + shape.height)]
        )
        if width:
            self.footprint.append(Rectangle(layer, width, first, last))
        else:
            self._add_filled_shape(layer, _get_corners(*first, *last))

        half = width / 2
        corners = _get_corners(
            first[0] - half, first[1] - half, last[0] + half, last[1] + half
        )
        self.courtyard.add_polygon(corners, shape.layer)

    def _draw_region(self, shape):
        points = self.to_mm(path_to_points(shape.path))
        if not points:
            return
        if shape.type != "npth":
            self._add_filled_shape(get_layer(shape.layer), points)
            self.courtyard.add_polygon(points, shape.layer)
            return
        # This is a hole of the board. If its edge is drawn, the hole is a part of it
        layer = get_layer(BOARD_EDGE_LAYER) if self.has_board_edge else "Edge.Cuts"
        self._add_filled_shape(layer, points)
        self.courtyard.add_polygon(points)

    def _add_filled_shape(self, layer, points):
        width = OUTLINE_WIDTHS.get(layer, DEFAULT_OUTLINE_WIDTH)
        is_filled = layer not in UNFILLED_LAYERS
        self.footprint.append(Polygon(layer, width, points, is_filled))

    def _draw_pad(self, shape):
        kind, layers = _get_pad_layers(shape)
        pad_shape = _get_pad_shape(shape)
        (position,) = self.to_mm([(shape.x, shape.y)])
        size = to_size(shape.width), to_size(shape.height)
        rotation = shape.rotation
        hole = shape.hole_radius, shape.hole_length, shape.hole_ends
        drill = None if kind == "smd" else get_drill(*hole, size, rotation)

        relative_outline = []
        if pad_shape == "custom":
            outline = self.to_mm(parse_points(shape.points))
            self.courtyard.add_polygon(outline)
            if kind == "smd":
                position = get_point_inside(outline, position)
            size = CUSTOM_PAD_SIZE
            relative_outline = _to_relative(outline, position, rotation)
        else:
            self.courtyard.add_pad(position, size, rotation, pad_shape != "rect")
            half_x, half_y = size[0] / 2, size[1] / 2
            corners = _get_corners(-half_x, -half_y, half_x, half_y)
            outline = _to_absolute(corners, position, rotation)

        self.pads.append((shape.number, outline))
        self.footprint.append(
            Pad(
                shape.number,
                kind,
                pad_shape,
                position,
                size,
                layers,
                drill=drill,
                rotation=rotation,
                outline=relative_outline,
            )
        )

    def _draw_via(self, shape):
        (position,) = self.to_mm([(shape.x, shape.y)])
        numbers = [n for n, outline in self.pads if is_inside(outline, position)]
        if not numbers:
            logging.warning(
                "footprint : a via that is not on a pad is ignored, read the datasheet "
                "to know if it is needed"
            )
            return
        # Thermal via, that the solder mask covers on the other side
        diameter = to_size(shape.diameter, HOLE_STEP)
        hole = to_size(2 * shape.hole_radius, HOLE_STEP)
        self._add_round_pad(
            numbers[0], "thru_hole", position, diameter, hole, layers=("*.Cu",)
        )

    def _draw_hole(self, shape):
        (position,) = self.to_mm([(shape.x, shape.y)])
        diameter = to_size(2 * shape.radius, HOLE_STEP)
        self._add_round_pad(
            "", "np_thru_hole", position, diameter, diameter, layers=HOLE_LAYERS
        )
        self.courtyard.add_circle(position, diameter / 2)

    def _add_round_pad(self, number, kind, position, diameter, hole, layers):
        size, drill = (diameter, diameter), (hole, hole)
        self.footprint.append(
            Pad(number, kind, "circle", position, size, layers, drill)
        )

    def _draw_text(self, shape):
        if shape.display == "none":
            return
        layer, height = get_layer(shape.layer), to_size(shape.height, TEXT_HEIGHT_STEP)
        points = self.to_mm(path_to_points(shape.path))
        if not points:
            # Estimate its extent, from the start of its baseline
            (start,) = self.to_mm([(shape.x, shape.y)])
            corners = [(0, 0), (len(shape.text) * height, -height)]
            points = _to_absolute(corners, start, shape.rotation)

        bounds = get_bounds(points)
        self.courtyard.add_text(bounds)
        self.footprint.append(
            Text(
                shape.text,
                _round(((bounds.x1 + bounds.x2) / 2, (bounds.y1 + bounds.y2) / 2)),
                layer,
                size=height,
                thickness=to_size(shape.width),
                rotation=shape.rotation,
                is_mirrored=layer.startswith("B."),
            )
        )


def _get_pad_layers(shape):
    """Return the kind of a pad, and its layers"""
    if shape.layer not in PAD_LAYERS:
        logging.warning(
            f"footprint : pad {shape.number} on the unexpected EasyEDA layer "
            f"{shape.layer}, moved to F.Cu"
        )
    return PAD_LAYERS.get(shape.layer, PAD_LAYERS["1"])


def _get_pad_shape(shape):
    if shape.shape not in PAD_SHAPES:
        logging.error(
            f"footprint : pad {shape.number} has the unexpected shape {shape.shape}, "
            "replaced by an oval"
        )
    return PAD_SHAPES.get(shape.shape, "oval")


def _create_arc(layer, width, arguments, rounded_ends):
    """
    Return the drawing of an arc of a circle.

    arguments : the ones of `find_arc`, that are not rounded
    rounded_ends : the ends that the drawing has, unless this would change its shape
    """
    arc = find_arc(*arguments)
    if arc is None:
        return Line(layer, width, *rounded_ends)

    start, (radius, _), _, is_large, _, end = arguments
    if is_large and dist(start, end) < max(width, MIN_ARC):
        # Dot of the first pin, that is not exactly closed
        return Circle(layer, width, _round(arc.center), round(radius, 3))

    middle = arc.point_at(0.5)
    chord_middle = ((start[0] + end[0]) / 2, (start[1] + end[1]) / 2)
    if dist(middle, chord_middle) <= MIN_ARC:
        # So flat that the rounded points could be on a line
        return Arc(layer, width, start, middle, end)
    return Arc(layer, width, rounded_ends[0], _round(middle), rounded_ends[1])


def _get_corners(x1, y1, x2, y2):
    return [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]


def _to_absolute(points, position, rotation):
    """Turn points that are relative to a position, and return where they are"""
    turned = (rotate(point, rotation) for point in points)
    return [(position[0] + x, position[1] + y) for x, y in turned]


def _to_relative(points, position, rotation):
    """Opposite of `_to_absolute`"""
    return [rotate((x - position[0], y - position[1]), -rotation) for x, y in points]


def _round(point):
    return tuple(round(coord, 3) for coord in point)
