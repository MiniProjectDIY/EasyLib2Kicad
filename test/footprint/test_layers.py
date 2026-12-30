"""
Unit tests for the KiCad layers of the drawings of the footprints.
"""

import pytest

from easylib2kicad.footprint.layers import LAYERS

from .shapes import draw_one

# One drawing of each kind, without its layer
DRAWINGS = {
    "TRACK": "TRACK~1~{}~~0 0 39.37 0~gge1~0",
    "ARC": "ARC~1~{}~~M 0 0 A 10 10 0 0 1 20 0~~gge1~0",
    "CIRCLE": "CIRCLE~0~0~10~1~{}~gge1~0~~",
    "RECT": "RECT~0~0~20~10~{}~gge1~0~1~none~~~",
    "SOLIDREGION": "SOLIDREGION~{}~~M 0 0 L 20 0 L 20 10 Z ~solid~gge1~~~~0",
    "TEXT": "TEXT~L~0~0~0.8~0~0~{}~~8~A1~M 0 0 L 1 1~~gge1~~0~",
}
# KiCad does not recognize the other names, e.g. B.Silks
KICAD_LAYERS = {
    *(f"{side}.{name}" for side in "FB" for name in ("Cu", "SilkS", "Paste", "Mask")),
    *("F.Fab", "B.Fab", "Cmts.User", "Dwgs.User"),
}


def test_all_the_layers_exist_in_kicad():
    assert set(LAYERS.values()) <= KICAD_LAYERS


@pytest.mark.parametrize("kind", DRAWINGS)
@pytest.mark.parametrize(
    "easyeda_layer, layer",
    [
        ("3", "F.SilkS"),
        ("4", "B.SilkS"),
        ("10", "Dwgs.User"),
        ("12", "F.Fab"),
        ("13", "F.Fab"),
        ("14", "B.Fab"),
        ("15", "Dwgs.User"),
    ],
)
def test_layer_of_the_drawings(kind, easyeda_layer, layer):
    assert draw_one(DRAWINGS[kind].format(easyeda_layer)).layer == layer


@pytest.mark.parametrize("kind", DRAWINGS)
@pytest.mark.parametrize("easyeda_layer", ["9", "19", "22", "Hole"])
def test_unexpected_layers_are_not_manufactured(kind, easyeda_layer, caplog):
    assert draw_one(DRAWINGS[kind].format(easyeda_layer)).layer == "Cmts.User"
    assert f"layer {easyeda_layer}" in caplog.text
