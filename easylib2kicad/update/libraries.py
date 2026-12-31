"""
What is in the existing libraries : the symbols, their part numbers, and the files of
their footprints.
"""

from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass
from pathlib import Path

from ..kicad.sexpr import STRING, WORD, Expression, parse, unquote
from .files import find_files, read, read_all

PART_NUMBER = re.compile(r"C\d+", re.IGNORECASE)

# The excluded libraries can be large, and only this is needed in them : it is a lot
# faster than `parse`
SYMBOL_NAME = re.compile(rf"\(symbol\s+({STRING})", re.DOTALL)
FOOTPRINT_FIELD = re.compile(
    rf'\(property\s+(?:private\s+)?"Footprint"\s+({WORD})', re.DOTALL
)


class LibraryNotFoundError(Exception):
    """An excluded library does not exist"""


@dataclass
class ExistingSymbol:
    library: Path
    expression: Expression
    footprint: Path | None = None  # its file, when it has to be updated

    def __post_init__(self):
        self.name = self.expression.words[0].text
        self.part_number = get_part_number(self.expression)


def get_fields(symbol):
    """Return {name: (Word of the name, Word of the text, Expression)}"""
    fields = {}
    for item in symbol.all("property"):
        # KiCad 9 can write (property private "name" "text" ...)
        name, text = [word for word in item.words if word.raw != "private"][:2]
        fields[name.text] = name, text, item
    return fields


def get_part_number(symbol):
    """Return the LCSC part number of a symbol, or None"""
    fields = get_fields(symbol)
    names = [name for name in fields if re.search("lcsc|jlc", name, re.IGNORECASE)]
    # The field with the exact name is the first one to be used
    names.sort(key=lambda name: name.upper() != "LCSC")
    for name in [*names, "ki_keywords"]:
        text = fields[name][1].text.strip() if name in fields else ""
        if PART_NUMBER.fullmatch(text):
            return text.upper()
    return None


def read_symbols(files):
    """Return the ExistingSymbols of the libraries"""
    symbols = []
    for path in files:
        try:
            library = parse(read(path))
        except ValueError as e:
            logging.warning(f"{path}: {e}")
            continue
        symbols += [ExistingSymbol(path, item) for item in library.all("symbol")]
    return symbols


def find_excluded_files(name, symbol_dir, files):
    """
    Return the libraries that the user excludes, or raise LibraryNotFoundError.

    name : folder or file in symbol_dir, with or without its suffix, or its whole path
    files : all the libraries of symbols
    """
    for path in (
        *(symbol_dir / f"{name}{end}" for end in ("", ".kicad_symdir", ".kicad_sym")),
        Path(name).resolve(),
    ):
        path = Path(os.path.normpath(path))
        found = [file for file in files if path == file or path in file.parents]
        if found and symbol_dir in path.parents:
            return found
    # Never ignore a mistake : these symbols would be modified
    raise LibraryNotFoundError(
        f"no library of symbols in {name}, in the folder {symbol_dir}"
    )


def read_footprint_links(files):
    """
    Return the number of symbols of the libraries, and {text of the field Footprint:
    name of the first symbol}
    """
    count = 0
    links = {}
    for text in read_all(files):
        for footprint in FOOTPRINT_FIELD.finditer(text):
            count += 1
            link = unquote(footprint[1])
            if link not in links:
                # The name of the symbol is just before its fields
                start = text.rfind("(symbol", 0, footprint.start())
                name = SYMBOL_NAME.match(text, max(start, 0))
                links[link] = unquote(name[1]) if name else "?"
    return count, links


def get_footprint_link(symbol):
    """Return the text of the field Footprint, "library:name" """
    fields = get_fields(symbol)
    return fields["Footprint"][1].text if "Footprint" in fields else ""


def read_footprint_names(footprint_dir):
    """Return all the footprints, {name: files}"""
    footprints = {}
    for path in find_files(footprint_dir, ".kicad_mod"):
        footprints.setdefault(path.stem, []).append(path)
    return footprints


def find_footprints(link, footprints):
    """
    Return the files that can be the one of a footprint.

    link : text of the field Footprint
    footprints : {name: files}
    """
    library, _, name = link.rpartition(":")
    found = footprints.get(name, [])
    if len(found) > 1:
        # KiCad usually gives the name of its folder to the library
        found = [file for file in found if file.parent.stem == library] or found
    return found


def find_footprint(link, footprints):
    """Return the file of a footprint, or raise ValueError"""
    name = link.rpartition(":")[2]
    if not name:
        raise ValueError("the field Footprint is empty")
    found = find_footprints(link, footprints)
    if not found:
        raise ValueError(f"no file {name}.kicad_mod for the footprint {link}")
    if len(found) > 1:
        raise ValueError(f"several files for the footprint {link}")
    return found[0]


def get_footprint_sources(symbols):
    """
    Return {file of the footprint: part number to download}.

    Several symbols can have the same footprint. easylib2kicad writes in its tags the
    part number that it comes from.
    """
    part_numbers = {}
    for symbol in symbols:
        if symbol.footprint:
            part_numbers.setdefault(symbol.footprint, []).append(symbol.part_number)
    sources = {}
    for path, candidates in part_numbers.items():
        tags = re.search(r'\(tags\s+"([^"]*)"', read(path))
        words = tags[1].split() if tags else []
        sources[path] = next((c for c in candidates if c in words), candidates[0])
    return sources
