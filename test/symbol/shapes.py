"""
Shapes of the symbols of EasyEDA, for the tests. 10 of its units are 2.54 mm, and its Y
axis is the opposite of the one of KiCad.
"""

from easylib2kicad.symbol.drawing import SymbolDrawing

from ..fake_easyeda import make_component


def pin(
    number="1",
    name="IN",
    kind="0",
    rotation="180",
    path="M 0 0 h 10",
    show_name="1",
    show_number="1",
    size="",
    dot="0",
    clock="0",
    spice_number="9",
):
    return "^^".join(
        [
            f"P~show~{kind}~{spice_number}~0~0~{rotation}~gge1~0",
            "0~0",
            f"{path}~#880000",
            f"{show_name}~14~3~0~{name}~start~~{size}~#0000FF",
            f"{show_number}~9~-1~0~{number}~end~~{size}~#0000FF",
            f"{dot}~7~0",
            f"{clock}~M 10 3 L 13 0 L 10 -3",
        ]
    )


def text(value="AB", rotation="0", size="10pt", display="1", anchor="start"):
    return (
        f"T~L~0~0~{rotation}~#0000FF~~{size}~~~~comment~{value}~{display}~{anchor}"
        "~gge1~0~pinpart"
    )


def get_data(*shapes, origin=(0, 0)):
    """Return the data that `SymbolDrawing` needs"""
    return make_component("NAME", *shapes, origin=origin)["dataStr"]


def draw(*shapes, origin=(0, 0)):
    """Return the drawing of a symbol that has these shapes"""
    drawing = SymbolDrawing()
    drawing.add_unit("NAME_0_1", get_data(*shapes, origin=origin))
    return drawing


def write_nodes(drawing):
    """Return the texts of what is drawn in the last unit of a symbol"""
    return [node.serialize() for node in drawing.units[-1].nodes]
