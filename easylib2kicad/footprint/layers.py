"""
Layers of KiCad for the drawings of EasyEDA.
"""

import logging

# EasyEDA gives the list of its layers in the "layers" field of each footprint
LAYERS = {
    "1": "F.Cu",  # TopLayer
    "2": "B.Cu",  # BottomLayer
    "3": "F.SilkS",  # TopSilkLayer
    "4": "B.SilkS",  # BottomSilkLayer
    "5": "F.Paste",  # TopPasteMaskLayer
    "6": "B.Paste",  # BottomPasteMaskLayer
    "7": "F.Mask",  # TopSolderMaskLayer
    "8": "B.Mask",  # BottomSolderMaskLayer
    # BoardOutLine : where the edge of the board has to be. These lines are not closed,
    # so the outline of the board would be malformed if they were on Edge.Cuts. The
    # KiCad libraries also use Dwgs.User for them.
    "10": "Dwgs.User",
    "11": "Cmts.User",  # Multi-Layer
    "12": "F.Fab",  # Document
    "13": "F.Fab",  # TopAssembly
    "14": "B.Fab",  # BottomAssembly
    "15": "Dwgs.User",  # Mechanical
    "99": "Cmts.User",  # ComponentShapeLayer
    "100": "Cmts.User",  # LeadShapeLayer
    "101": "Cmts.User",  # ComponentPolarityLayer
}
# Layer of the shapes that should not be in a footprint, e.g. on the inner layers. They
# must not be on a layer that is manufactured.
DEFAULT_LAYER = "Cmts.User"

BOARD_EDGE_LAYER = "10"


def get_layer(layer):
    """Return the KiCad layer of a drawing, from the number of its EasyEDA layer"""
    if layer not in LAYERS:
        logging.warning(
            f"footprint : unexpected drawing on the EasyEDA layer {layer}, "
            f"moved to {DEFAULT_LAYER}"
        )
    return LAYERS.get(layer, DEFAULT_LAYER)
