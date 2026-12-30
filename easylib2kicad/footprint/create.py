"""
Creation of the file of a footprint.
"""

import logging
import os
import re

from ..easyeda import download
from ..easyeda.component import get_attributes
from ..kicad.kicad_mod import Footprint
from ..model3d.create import create_models
from .courtyard import get_clearance
from .drawing import FootprintDrawing

# Characters that are replaced in the names, as they are also the ones of the files
REPLACED_CHARACTERS = re.compile(r'[ /()\\:*?"<>|]')


def create_footprint(uuid, part_number, options):
    """
    Create the footprint of a component, and its 3D model.

    Return the name of the footprint for the symbol, "library:name", and the address of
    the datasheet, or "" if there is none.
    """
    component = download.get_component(uuid)
    name = get_footprint_name(component)
    if not component.get("title"):
        logging.warning(f"the footprint of {part_number} has no name, {name} is used")

    attributes = get_attributes(component)
    datasheet = attributes.get("link") or ""
    library = re.sub(r"\.pretty$", "", os.path.basename(options.footprint_dir))
    result = f"{library}:{name}", datasheet

    path = get_footprint_path(name, options)
    if options.skip_existing and os.path.isfile(path):
        logging.info(f"footprint {name} already exists, skipped")
        return result

    description = [name, *(component.get("tags") or [])]
    if datasheet.startswith("http"):
        description.append(datasheet)
    footprint = Footprint(
        name,
        description=", ".join(filter(None, description)),
        tags=f"{name} footprint {part_number}",
    )

    head, shapes = component["dataStr"]["head"], component["dataStr"]["shape"]
    origin = float(head["x"]), float(head["y"])
    clearance = get_clearance(name, attributes.get("pre") or "")
    drawing = FootprintDrawing(footprint, origin, clearance)
    drawing.draw(shapes)
    if options.with_models:
        footprint.nodes += create_models(shapes, origin, name, options)
    drawing.finish()

    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(footprint.serialize())
    logging.info(f"footprint created at {path}")
    return result


def get_footprint_name(component):
    """Return the name of a footprint, that is also the one of its file"""
    return REPLACED_CHARACTERS.sub("_", component.get("title") or "") or "NoName"


def get_footprint_path(name, options):
    """Return the path of the file of a footprint"""
    return os.path.join(options.output_dir, options.footprint_dir, f"{name}.kicad_mod")
