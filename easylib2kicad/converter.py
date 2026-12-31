"""
Creation of the components : their footprint, their 3D model and their symbol.
"""

import logging
import os
from functools import partial

from .easyeda import download, prefetch
from .easyeda.shapes import MODEL, get_kind, read_model
from .footprint.create import (
    create_footprint,
    get_footprint_name,
    get_footprint_path,
)
from .symbol.create import create_symbol


def create_components(part_numbers, options):
    """Create the components in order, and return the ones that failed"""
    start = partial(start_downloads, options=options)
    return [
        part_number
        for part_number in prefetch.in_advance(part_numbers, start)
        if not try_to_create(part_number, options)
    ]


def try_to_create(part_number, options):
    """Create a component, and return if it is created. The errors are logged."""
    try:
        create_component(part_number, options)
    except download.DownloadError as e:
        logging.error(f"{part_number} is not created: {e}")
    except Exception:
        logging.exception(f"{part_number} is not created")
    else:
        return True
    return False


def create_component(part_number, options):
    """Create everything that is wanted for a component"""
    logging.info(f"creating {part_number}")
    symbols, footprint = download.get_component_uuids(part_number)

    footprint_name = datasheet = ""
    if options.with_footprint:
        if footprint:
            footprint_name, datasheet = create_footprint(
                footprint, part_number, options
            )
        else:
            logging.warning(f"{part_number} has no footprint")

    if options.with_symbol:
        create_symbol(symbols, part_number, footprint_name, datasheet, options)


def start_downloads(part_number, start, options):
    """Start the downloads of all the files that `create_component` needs"""
    start(download.product_url(part_number))
    symbols, footprint = download.get_component_uuids(part_number)
    if options.with_footprint and footprint:
        start(download.component_url(footprint))
    if options.with_symbol:
        for symbol in symbols:
            start(download.component_url(symbol))

    if options.with_footprint and footprint and options.with_models:
        data = download.get_component(footprint)
        path = get_footprint_path(get_footprint_name(data), options)
        if options.skip_existing and os.path.isfile(path):
            return
        for shape in data["dataStr"]["shape"]:
            if get_kind(shape) == MODEL:
                uuid = read_model(shape)["attrs"]["uuid"]
                start(download.step_model_url(uuid))
                start(download.obj_model_url(uuid))
