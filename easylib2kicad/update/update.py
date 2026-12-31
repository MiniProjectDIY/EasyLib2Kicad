"""
Update of the existing libraries, with the last version of their components.
"""

import logging
import re
import tempfile
from pathlib import Path

from ..converter import start_downloads, try_to_create
from ..easyeda import prefetch
from ..kicad.sexpr import parse, replace
from ..options import Options
from .files import Changes, find_files, read
from .libraries import (
    find_excluded_files,
    find_footprint,
    find_footprints,
    get_footprint_link,
    get_footprint_sources,
    read_footprint_links,
    read_footprint_names,
    read_symbols,
)
from .merge import get_pins, merge_footprint, merge_symbol
from .models import find_model, read_model_links


def update_libraries(symbol_dir, footprint_dir, excluded=(), is_dry_run=False):
    """
    Update the symbols that have a part number, their footprints and their 3D models.
    Return the part numbers that failed.

    symbol_dir, footprint_dir : Path of the libraries, that can be in subfolders
    excluded : names of the libraries of symbols that are not modified
    is_dry_run : only write what would be updated
    """
    symbols, excluded_footprints = _find_symbols(symbol_dir, footprint_dir, excluded)
    sources = get_footprint_sources(symbols)
    print(f"{len(symbols)} symbols and {len(sources)} footprints to update")
    if is_dry_run:
        print("end of --dry-run: nothing is downloaded or modified")
    if is_dry_run or not symbols:
        return []

    with tempfile.TemporaryDirectory() as folder:
        # Several components can have the same name, so each one has its own folder
        new_files = Path(folder)
        part_numbers = list(dict.fromkeys(symbol.part_number for symbol in symbols))
        failed = _create_components(part_numbers, set(sources.values()), new_files)

        print("updating the libraries")
        changes = Changes(new_files)
        _update_symbols(symbols, failed, new_files, changes)
        _update_footprints(
            {path: number for path, number in sources.items() if number not in failed},
            read_model_links(excluded_footprints),
            footprint_dir,
            new_files,
            changes,
        )
        replaced, added = changes.apply()
    print(f"{replaced} files replaced, {added} files added")
    return failed


def _find_symbols(symbol_dir, footprint_dir, excluded):
    """
    Return the ExistingSymbols to update, with the files of their footprints, and the
    footprints that can not be modified, {file: name of an excluded symbol}
    """
    files = find_files(symbol_dir, ".kicad_sym")
    footprints = read_footprint_names(footprint_dir)
    excluded_files = set()
    excluded_footprints = {}
    for name in excluded:
        found = find_excluded_files(name, symbol_dir, files)
        count, links = read_footprint_links(found)
        print(f"{name} is excluded: {count} symbols")
        excluded_files.update(found)
        for link, symbol_name in links.items():
            for path in find_footprints(link, footprints):
                excluded_footprints.setdefault(path, symbol_name)

    symbols = read_symbols(file for file in files if file not in excluded_files)
    others = [symbol.name for symbol in symbols if not symbol.part_number]
    symbols = [symbol for symbol in symbols if symbol.part_number]
    if others:
        print(f"{len(others)} symbols without LCSC part number: {', '.join(others)}")
    for symbol in symbols:
        try:
            path = find_footprint(get_footprint_link(symbol.expression), footprints)
            result = path.relative_to(footprint_dir)
            if path in excluded_footprints:
                raise ValueError(
                    f"{result} is also the one of {excluded_footprints[path]}, that is "
                    "excluded"
                )
            symbol.footprint = path
        except ValueError as e:
            result = f"footprint not updated, {e}"
        print(f"{symbol.part_number} {symbol.name} -> {result}")
    return symbols, excluded_footprints


def _create_components(part_numbers, with_footprint, folder):
    """
    Create the components in folder/part_number, and return the ones that failed.

    with_footprint : the part numbers whose footprint is needed. The 3D models are
        nearly all of what is downloaded.
    """
    options = {
        part_number: Options(
            output_dir=str(folder / part_number),
            with_footprint=part_number in with_footprint,
        )
        for part_number in part_numbers
    }

    def start(part_number, start_download):
        start_downloads(part_number, start_download, options[part_number])

    print(
        f"downloading {len(part_numbers)} components, the libraries are not modified "
        "before the end (Ctrl+C to stop)"
    )
    failed = []
    for i, part_number in enumerate(prefetch.in_advance(part_numbers, start), 1):
        print(f"[{i}/{len(part_numbers)}] {part_number}")
        if not try_to_create(part_number, options[part_number]):
            failed.append(part_number)
    return failed


def _get_new_file(folder, suffix):
    """Return the file of a component, or None if it does not have one"""
    return next(iter(find_files(folder, suffix)), None)


def _update_symbols(symbols, failed, new_files, changes):
    libraries = {}
    for symbol in symbols:
        if symbol.part_number not in failed:
            libraries.setdefault(symbol.library, []).append(symbol)

    for path, items in libraries.items():
        text = read(path)
        edits = []
        for symbol in items:
            merged = _get_new_symbol(symbol, text, new_files)
            if merged:
                old = symbol.expression
                edits.append((old.start, old.end, merged))
        changes.add_text(path, replace(text, edits))


def _get_new_symbol(symbol, text, new_files):
    """
    Return the new text of a symbol, or None if it can not be updated.

    text : the one of its library
    """
    file = _get_new_file(new_files / symbol.part_number, ".kicad_sym")
    if not file:
        return None
    old = symbol.expression
    if old.all("extends"):
        logging.warning(
            f"symbol {symbol.name}: not updated, its drawing is the one of "
            f"{old.all('extends')[0].words[0].text}"
        )
        return None
    new_text = read(file)
    new = parse(new_text).all("symbol")[0]
    if get_pins(old) != get_pins(new):
        logging.warning(
            f"symbol {symbol.name}: its pins are not the same or have moved, check the "
            "wires when you update your schematics"
        )
    merged = merge_symbol(old, text, new, new_text)
    if "\r\n" in text:
        merged = re.sub(r"\r?\n", "\r\n", merged)
    return merged


def _update_footprints(sources, excluded_models, footprint_dir, new_files, changes):
    """
    Update the footprints and their 3D models.

    sources : {file of the footprint: part number}
    excluded_models : the ones that can not be modified, see `read_model_links`
    """
    models = {}  # content of the new ones
    for path, part_number in sources.items():
        file = _get_new_file(new_files / part_number, ".kicad_mod")
        if not file:
            continue
        model = _get_new_file(new_files / part_number, ".step")
        try:
            text, model_path = merge_footprint(
                read(path), read(file), path, model is not None, footprint_dir
            )
        except ValueError as e:
            logging.warning(f"{path}: not updated, {e}")
            continue
        if model:
            content = model.read_bytes()
            if (
                model_path.is_file()
                and model_path.read_bytes() != content
                and any(
                    find_model(link, folder, footprint_dir) == model_path
                    for link, folder in excluded_models.get(model_path.name.lower(), [])
                )
            ):
                logging.warning(
                    f"{path}: not updated, an excluded symbol has the same 3D model, "
                    f"{model_path}"
                )
                continue
            if models.setdefault(model_path, content) != content:
                logging.warning(
                    f"{path}: not updated, another footprint with the same name has a "
                    f"different 3D model in {model_path.parent}"
                )
                continue
            changes.add_file(model_path, model)
        changes.add_text(path, text)
