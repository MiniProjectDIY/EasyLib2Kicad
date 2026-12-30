"""
Position of the 3D models, from their dimensions.
"""

import logging

from ..easyeda.svg import parse_points
from ..easyeda.units import from_mm, to_mm
from ..geometry import get_bounds
from .orientation import get_model_bounds

# Length (mm) that a pin needs to go through a 1.6mm board and to be soldered
PIN_LENGTH = 3
# Difference (mm) between the coordinates of the OBJ and STEP versions of a same model
SAME_MODEL_TOLERANCE = 0.05


def get_outline_center(data):
    """
    Return the center of the outline of the 3D model, in EasyEDA units.

    It should be c_origin, but this one is wrong for some components : it can be more
    than one meter away from the footprint (e.g. C20526).
    """
    points = []
    for node in data.get("childNodes") or []:
        points += parse_points(node["attrs"].get("points", ""))

    if not points:
        return tuple(float(coord) for coord in data["attrs"]["c_origin"].split(","))

    x1, y1, x2, y2 = get_bounds(points)
    return (x1 + x2) / 2, (y1 + y2) / 2


def is_same_model(points, displayed_points):
    """Return if the two models have the same dimensions, and the same origin"""
    low, high = get_model_bounds(points)
    displayed_low, displayed_high = get_model_bounds(displayed_points)
    return all(
        abs(a - b) <= SAME_MODEL_TOLERANCE
        for a, b in zip(low + high, displayed_low + displayed_high)
    )


def get_model_origin(points, center, bottom, rotation, displayed_points=()):
    """
    Return the position (x, y, z) of the origin of the 3D model, in EasyEDA units.

    EasyEDA does not use the origin of the model, that can be anywhere : it places the
    center of the model at `center`, and its lowest point at the height `bottom`. The
    latter is negative for the through-hole components, whose pins go through the board.

    `points` are the ones of the model that is placed. `displayed_points` are the ones
    of the OBJ model : it is the one that EasyEDA displays, and that `bottom` is made
    for. The STEP model is sometimes another one, e.g. with much shorter pins.
    """
    if not points:
        logging.warning(
            "The dimensions of the 3D model are unknown, its position may be wrong"
        )
        return center[0], center[1], bottom

    low, high = get_model_bounds(points, rotation)
    if displayed_points and to_mm(bottom) < -PIN_LENGTH:
        displayed_low, displayed_high = get_model_bounds(displayed_points, rotation)
        missing = (displayed_high[2] - displayed_low[2]) - (high[2] - low[2])
        if missing > 0:
            # Keep the top of the component at the same height, as long as the pins
            # still go through the board
            bottom = min(bottom + from_mm(missing), from_mm(-PIN_LENGTH))

    # The Y axis of the footprint is the opposite of the one of the model
    return (
        center[0] - from_mm((low[0] + high[0]) / 2),
        center[1] + from_mm((low[1] + high[1]) / 2),
        bottom - from_mm(low[2]),
    )
