"""
New version of a symbol or of a footprint, with what has to be kept from the old one.

What links the files together never changes : the name of the symbol, its field
Footprint, the name of the footprint, and the folder of its 3D model.
"""

import logging

from ..kicad.sexpr import Expression, get_source, parse, quote, replace
from .libraries import get_fields
from .models import get_model_folder

# What easylib2kicad writes in a symbol. The later versions of KiCad have other
# settings.
KNOWN_ITEMS = {"pin_names", "pin_numbers", "property", "symbol", "in_bom", "on_board"}


def merge_symbol(old, old_text, new, new_text):
    """
    Return the text of the new symbol, with the name, the footprint, the settings and
    the own fields of the old one.

    old, new : Expression of the symbols
    old_text, new_text : text of their files
    """
    old_name, new_name = quote(old.words[0].text), new.words[0].raw
    edits = [(*new.words[0][:2], old_name)]
    for unit in new.all("symbol"):
        # "name_1_1"
        end = unit.words[0].raw[len(new_name) - 1 :]
        edits.append((*unit.words[0][:2], old_name[:-1] + end))

    for setting in ("in_bom", "on_board"):
        for before, after in zip(old.all(setting), new.all(setting)):
            edits.append((*after.words[0][:2], before.words[0].raw))

    old_fields, new_fields = get_fields(old), get_fields(new)
    if "Description" in old_fields and "ki_description" in new_fields:
        # Since KiCad 8, the description is a field like the other ones
        name, text, item = new_fields.pop("ki_description")
        new_fields["Description"] = name, text, item
        edits.append((*name[:2], '"Description"'))
    for name, (_, text, _) in new_fields.items():
        _, old_field, _ = old_fields.pop(name, (None, None, None))
        if name == "Footprint":
            edits.append((*text[:2], old_field.raw if old_field else '""'))
        elif old_field and text.text == "" and old_field.text != "~":
            edits.append((*text[:2], old_field.raw))

    own_items = []
    for number, (_, _, item) in enumerate(old_fields.values(), len(new_fields)):
        # KiCad 6 has a number for each field
        ids = [(*old_id.words[0][:2], str(number)) for old_id in item.all("id")]
        own_items.append(get_source(old_text, item, ids))
    for item in old.items:
        if isinstance(item, Expression) and item.name not in KNOWN_ITEMS:
            own_items.append(get_source(old_text, item))
    end = new.all("property")[-1].end
    edits.append((end, end, "".join(f"\n    {item}" for item in own_items)))
    return get_source(new_text, new, edits)


def merge_footprint(old_text, new_text, path, has_model, footprint_dir):
    """
    Return the text of the new footprint, with the name and the folder of the 3D model
    of the old one, and the file where the 3D model has to be, or None.

    path : file of the old footprint
    has_model : if there is a new 3D model. If not, the old one is kept.
    """
    old, new = parse(old_text), parse(new_text)
    if _get_pads(old) != _get_pads(new):
        logging.warning(
            f"footprint {path.stem}: the numbers of the pads are not the same as before"
        )

    name = quote(path.stem)
    edits = [(*new.words[0][:2], name)]
    for text in new.all("fp_text"):
        if text.words[0].raw == "value":
            edits.append((*text.words[1][:2], name))

    if not has_model:
        models = [get_source(old_text, item) for item in old.all("model")]
        end = new.end - 1
        edits.append((end, end, "".join(f"  {item}\n" for item in models)))
        return replace(new_text, edits), None

    folder, link = get_model_folder(old, path.parent, footprint_dir)
    model_path = folder / f"{path.stem}.step"
    for item in new.all("model"):
        edits.append((*item.words[0][:2], quote(f"{link}{model_path.name}")))
    return replace(new_text, edits), model_path


def get_pins(symbol):
    """Return the set of the (number, x, y) of the pins"""
    pins = set()
    for unit in symbol.all("symbol"):
        for pin in unit.all("pin"):
            x, y = (
                round(float(word.raw), 2) + 0 for word in pin.all("at")[0].words[:2]
            )
            pins.add((pin.all("number")[0].words[0].text, x, y))
    return pins


def _get_pads(footprint):
    return {pad.words[0].text for pad in footprint.all("pad")} - {""}
