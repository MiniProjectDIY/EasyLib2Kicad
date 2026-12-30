"""
Generation of the courtyard (F.CrtYd) of a footprint.

EasyEDA does not provide any courtyard, but it describes everything that defines one :
the pads, the component body ("Component shape layer") and its pins ("Pin soldering
layer"). The courtyard is the contour of all of these, plus a clearance, as described
in https://klc.kicad.org/footprint/f5/f5.3/ :

1. Each shape is converted to rectangles (boxes) with its real dimensions, and the
   clearance is added around them.
2. The rectangles are merged. The gaps that are too narrow to be used by another
   component, such as the ones between the pins, are filled. The free space in the
   corners is not part of the courtyard.
3. The outline of the result is drawn. The steps that the rectangles make along the
   slanted edges are replaced by a line around them. A circle is used instead of the
   outline for the round components, if it takes less space.

Texts, silkscreen and pin 1 markers are not part of the component, and are ignored.
"""

import re
from math import ceil, cos, hypot, pi, radians, sin

from ..geometry import Box, get_bounds, merge_boxes
from ..kicad.kicad_mod import Circle, Line
from .outline import GRID, get_area, get_outline, is_round, polygon_to_boxes

# EasyEDA layers
BODY_LAYER = "99"  # Component shape layer
LAND_LAYERS = {
    "1",  # F.Cu
    "2",  # B.Cu
    "100",  # Pin soldering layer
}
# Layers used to guess the body when it is missing, by order of preference
FALLBACK_LAYERS = ("12", "3")  # F.Fab, F.SilkS

LAYER = "F.CrtYd"
WIDTH = 0.05  # mm, required by the KLC

# The following dimensions are in GRID units
CLEARANCE = 25
# Clearance of the components that are smaller than SMALL_BODY in both directions
SMALL_CLEARANCE = 15
SMALL_BODY = 150
# Clearance of some kinds of components, found from the name of their footprint. It
# starts with the kind of package : USB-C-SMD_..., FBGA-484_..., CAP-SMD_BD6.3-...
KIND_CLEARANCES = [
    # BGA, WLCSP. Not LFCSP, that has leads
    (100, re.compile(r"^([^_]*-)?([A-Z]*BGA|(W|WL|U|UF|F|FC|D|T)?CSP)([-_]|$)")),
    # Connectors
    (
        50,
        re.compile(
            r"^([^_]*-)?(CONN|HDR|IDC|FPC|FFC|USB|TYPE-C|HDMI|DVI|VGA|SATA|RJ\d+|AUDIO"
            r"|DC-IN|TF|SD|SIM|CARD|RF)([-_]|$)"
            # coaxial connectors. SMA_... is a diode
            r"|^SMA-|IPEX|U\.?FL|BNC"
        ),
    ),
    # Crystals and oscillators
    (50, re.compile(r"^([^_]*-)?(CRYSTAL|XTAL|OSC)([-_]|$)")),
    # Canned capacitors : the only ones that have a body diameter
    (50, re.compile(r"^CAP-(SMD|TH)_BD")),
]
# Same, from the reference prefix, for the names that do not follow this convention
PREFIX_CLEARANCES = {
    **dict.fromkeys(["CN", "J", "JP", "USB"], 50),  # Connectors
    **dict.fromkeys(["X", "Y", "XTAL", "TXAL"], 50),  # Crystals
}
# Smaller circles (mm) are pin 1 markers, not the outline of a component
MARKER_RADIUS = 0.5
# Distance (mm) between the drawings and the center of the reference and value texts.
# They are 1mm high, plus the thickness of the lines.
TEXT_DISTANCE = 0.7


def get_clearance(footprint_name, prefix=""):
    """
    Return the clearance required by the KLC for this kind of component, in GRID units,
    or None if there is no specific requirement.
    """
    for clearance, pattern in KIND_CLEARANCES:
        if pattern.search(footprint_name.upper()):
            return clearance
    return PREFIX_CLEARANCES.get(prefix.rstrip("?").upper())


class Courtyard:
    """
    Collect the shapes of a footprint, to draw its courtyard.

    All the dimensions are in mm, except the clearance that is in GRID units. By default
    it depends on the size of the component.
    """

    def __init__(self, clearance=None):
        self.clearance = clearance
        self.boxes = []  # the ones of the pads, holes, pins...
        self.slopes = []  # corners of the boxes that follow a slanted edge
        self.bodies = []  # points of the polygons that describe the component body
        self.fallback = {layer: [] for layer in FALLBACK_LAYERS}
        self.annotations = []  # drawings that say nothing about the component

    def add_pad(self, at, size, rotation=0, is_round=False):
        """Add a rectangular pad, or an oval/circular one if is_round is set"""
        width, height = size
        cos_r, sin_r = abs(cos(radians(rotation))), abs(sin(radians(rotation)))
        # an oval is a segment with round ends : only the segment is rotated
        radius = min(width, height) / 2 if is_round else 0
        width, height = width - 2 * radius, height - 2 * radius
        half_x = (width * cos_r + height * sin_r) / 2 + radius
        half_y = (width * sin_r + height * cos_r) / 2 + radius
        self.boxes.append(_get_box(at, half_x, half_y))

    def add_polygon(self, points, layer=None):
        """Add a filled polygon. Without layer, it is always part of the component"""
        if layer == BODY_LAYER:
            self.bodies.append(points)
        elif layer is None or layer in LAND_LAYERS:
            boxes, slopes = polygon_to_boxes(points)
            self.boxes += boxes
            self.slopes += slopes
        elif layer in self.fallback:
            self.fallback[layer].append(get_bounds(points))

    def add_circle(self, center, radius, layer=None):
        if layer in self.fallback and radius < MARKER_RADIUS:
            self.annotations.append(_get_box(center, radius, radius))
            return
        angles = [2 * pi * i / 32 for i in range(32)]
        self.add_polygon(
            [
                (center[0] + radius * cos(a), center[1] + radius * sin(a))
                for a in angles
            ],
            layer,
        )

    def add_line(self, points, width, layer):
        """Add a line that goes through the points"""
        for start, end in zip(points[:-1], points[1:]):
            x1, y1, x2, y2 = get_bounds([start, end])
            half = width / 2
            box = Box(x1 - half, y1 - half, x2 + half, y2 + half)
            if layer == BODY_LAYER or layer in LAND_LAYERS:
                self.boxes.append(box)
            elif layer in self.fallback:
                self.fallback[layer].append(box)

    def add_text(self, bounds):
        """Add a text, from its Box"""
        self.annotations.append(bounds)

    def draw(self):
        """
        Return the drawings of the courtyard.

        The list is empty if there is nothing to draw a courtyard around.
        """
        boxes, slopes, clearance = self._get_shapes()
        if not boxes:
            return []

        outline = get_outline(
            [
                Box(x1 - clearance, y1 - clearance, x2 + clearance, y2 + clearance)
                for x1, y1, x2, y2 in boxes
            ],
            [
                (
                    _to_grid(x, side_x) + side_x * clearance,
                    _to_grid(y, side_y) + side_y * clearance,
                    side_x,
                    side_y,
                )
                for (x, y), side_x, side_y in slopes
            ],
        )

        if len(self.bodies) == 1 and is_round(self.bodies[0]):
            center, radius = self._get_circle()
            radius += clearance
            if pi * radius**2 < get_area(outline):
                center = [_to_mm(coord) for coord in center]
                return [Circle(LAYER, WIDTH, center, _to_mm(radius))]

        points = [(_to_mm(x), _to_mm(y)) for x, y in outline]
        return [
            Line(LAYER, WIDTH, points[i - 1], point) for i, point in enumerate(points)
        ]

    def _get_shapes(self):
        """
        Return the boxes of the component, in GRID units, the corners of them that
        follow a slanted edge, in mm, and the clearance
        """
        body, slopes = [], list(self.slopes)
        for points in self.bodies:
            body_boxes, body_slopes = polygon_to_boxes(points)
            body += [_box_to_grid(box) for box in body_boxes]
            slopes += body_slopes

        clearance = self.clearance or CLEARANCE
        if body:
            x1, y1, x2, y2 = merge_boxes(body)
            if max(x2 - x1, y2 - y1) < SMALL_BODY and not self.clearance:
                clearance = SMALL_CLEARANCE
        else:
            # Body not drawn. Use the size of the drawings, as the KLC checker does
            drawings = next(filter(None, self.fallback.values()), None)
            body = [_box_to_grid(merge_boxes(drawings))] if drawings else []

        return body + [_box_to_grid(box) for box in self.boxes], slopes, clearance

    def _get_circle(self):
        """Return the center and the radius of a round component, in GRID units"""
        x1, y1, x2, y2 = _box_to_grid(get_bounds(self.bodies[0]))
        center = round((x1 + x2) / 2), round((y1 + y2) / 2)
        # The body is round, but not its bounding box : do not use its corners
        corners = [
            (x, y)
            for box in map(_box_to_grid, self.boxes)
            for x in (box.x1, box.x2)
            for y in (box.y1, box.y2)
        ]
        distances = [hypot(x - center[0], y - center[1]) for x, y in corners]
        return center, ceil(max([(x2 - x1) / 2, (y2 - y1) / 2, *distances]))

    def text_positions(self, courtyard):
        """
        Return the positions of the texts to put above, on, and below the component.

        The first and last ones do not overlap the given courtyard (the result of draw),
        nor any drawing.
        """
        outline = [
            _get_box(node.center, node.radius, node.radius)
            if isinstance(node, Circle)
            else get_bounds([node.start, node.end])
            for node in courtyard
        ]
        drawings = sum(self.fallback.values(), self.annotations)
        if not outline and not drawings:
            outline = [Box(0, 0, 0, 0)]

        left, top, right, bottom = merge_boxes(outline or drawings)
        x, y = (left + right) / 2, (top + bottom) / 2
        _, top, _, bottom = merge_boxes(outline + drawings)
        return [
            (round(x, 2), round(text_y, 2))
            for text_y in (top - TEXT_DISTANCE, y, bottom + TEXT_DISTANCE)
        ]


def _get_box(center, half_width, half_height):
    x, y = center
    return Box(x - half_width, y - half_height, x + half_width, y + half_height)


def _to_grid(position, side):
    """Convert mm to GRID units"""
    # What is halfway goes to the outside, that is given by the side (-1 or 1)
    return round(position / GRID + side * 0.001)


def _box_to_grid(box):
    return Box(*map(_to_grid, box, (-1, -1, 1, 1)))


def _to_mm(value):
    """Convert GRID units to mm"""
    return round(value * GRID, 2)
