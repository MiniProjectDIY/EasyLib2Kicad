"""
Creation of a symbol, with its fields.
"""

import logging
import os
import re

from ..easyeda import download
from ..easyeda.component import get_attributes, get_datasheet, get_description
from ..kicad.kicad_sym import Property, Symbol, update_file
from .drawing import SymbolDrawing
from .field_layout import FIELD_SIZE, FieldPosition, layout_fields
from .reference import get_displayed_value, get_reference_prefix

# The characters that KiCad does not allow in the name of a symbol, and how it writes
# them
ESCAPED_CHARACTERS = {
    " ": "_",
    "/": "{slash}",
    "\\": "{backslash}",
    "<": "{lt}",
    ">": "{gt}",
    ":": "{colon}",
    '"': "{dblquote}",
}

# The hidden fields that are placed under the symbol, from top to bottom
HIDDEN_FIELDS = ("LCSC", "Footprint", "Datasheet", "MPN")


def create_symbol(uuids, part_number, footprint_name, datasheet, options):
    """
    Create the symbol of a component, in its own file of the library.

    uuids : the symbol, followed by its units if there are several
    footprint_name, datasheet : the ones that `create_footprint` returns
    """
    if not uuids:
        logging.warning(f"{part_number} has no symbol")
        return

    component, *units = (download.get_component(uuid) for uuid in uuids)
    name = get_symbol_name(component["title"])
    drawing = SymbolDrawing()
    if units:
        for i, unit in enumerate(units, 1):
            drawing.add_unit(f"{name}_{i}_1", unit["dataStr"])
    else:
        drawing.add_unit(f"{name}_0_1", component["dataStr"])

    attributes = get_attributes(component)
    reference = get_reference_prefix(
        get_attributes(component.get("packageDetail")).get("pre"),
        attributes.get("pre"),
        attributes.get("package"),
    )
    # KiCad reads the ki_ ones as the keywords and the description of the symbol
    fields = {
        "Reference": reference,
        "Value": get_displayed_value(reference, attributes) or name,
        "Footprint": footprint_name,
        "Datasheet": get_datasheet(component, datasheet),
        "ki_keywords": part_number,
        "LCSC": part_number,
        "MPN": attributes.get("Manufacturer Part") or "",
        "ki_description": get_description(component),
    }

    # Windows does not allow these characters in the name of a file
    filename = re.sub(r"[*?|]", "_", name) + ".kicad_sym"
    path = os.path.join(options.output_dir, options.symbol_dir, filename)
    symbol = Symbol(
        name,
        _get_properties(fields, drawing),
        drawing.units,
        drawing.show_pin_names,
        drawing.show_pin_numbers,
    )
    update_file(path, name, symbol.serialize(), options.skip_existing)


def get_symbol_name(title):
    """Return the name of a symbol, from the title of the component"""
    return "".join(ESCAPED_CHARACTERS.get(character, character) for character in title)


def _get_properties(fields, drawing):
    """Return the kicad_sym.Property of the fields {name: text}, once placed"""
    positions = layout_fields(
        drawing, fields["Reference"], fields["Value"], HIDDEN_FIELDS
    )
    properties = []
    for name, text in fields.items():
        x, y, justify = positions.get(name, FieldPosition(0, 0, None))
        properties.append(
            Property(
                name,
                text,
                (round(x, 3), round(y, 3)),
                FIELD_SIZE,
                justify,
                is_italic=name == "Footprint",
                is_hidden=name not in ("Reference", "Value"),
            )
        )
    return properties
