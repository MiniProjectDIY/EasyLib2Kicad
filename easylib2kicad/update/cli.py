"""
Command line of `easylib2kicad update`.
"""

import argparse
import logging
import sys
from pathlib import Path

from .libraries import LibraryNotFoundError
from .update import update_libraries


def update(argv):
    """Update the libraries of the command line, and return the ones that failed"""
    # The names can have characters that the console does not have
    sys.stdout.reconfigure(errors="backslashreplace", line_buffering=True)
    # The messages are under the name of the component
    logging.basicConfig(
        level=logging.WARNING,
        format="    %(levelname)s %(message)s",
        stream=sys.stdout,
        force=True,
    )
    parser = _get_parser()
    arguments = parser.parse_args(argv)
    symbol_dir = arguments.symbol_dir.resolve()
    footprint_dir = arguments.footprint_dir.resolve()
    if not symbol_dir.exists():
        parser.error(f"{symbol_dir} does not exist")
    if not footprint_dir.is_dir():
        parser.error(f"{footprint_dir} is not a folder")

    try:
        failed = update_libraries(
            symbol_dir, footprint_dir, arguments.exclude, arguments.dry_run
        )
    except LibraryNotFoundError as e:
        parser.error(f"--exclude: {e}")
    if failed:
        print(f"{len(failed)} components are not updated: {', '.join(failed)}")
    return failed


def _get_parser():
    parser = argparse.ArgumentParser(
        prog="easylib2kicad update",
        description="""\
Update the symbols, the footprints and the 3D models of existing KiCad
libraries, from the LCSC part numbers of the symbols.

The names of the symbols and of the footprints, the field Footprint and your own
fields are kept. The previous files are saved in a zip file, in the current
folder.""",
        epilog="""\
examples:
  easylib2kicad update --symbol-dir symbols --footprint-dir footprints --dry-run
  easylib2kicad update --symbol-dir sym --footprint-dir fp --exclude mine my_ics""",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    add = parser.add_argument
    add(
        "--symbol-dir",
        required=True,
        type=Path,
        metavar="FOLDER",
        help="folder of the symbol libraries, that can be in subfolders, or one "
        ".kicad_sym file",
    )
    add(
        "--footprint-dir",
        required=True,
        type=Path,
        metavar="FOLDER",
        help="folder of the footprint libraries, that can be in subfolders",
    )
    add(
        "--exclude",
        nargs="+",
        action="extend",
        default=[],
        metavar="FOLDER",
        help="folders in the one of --symbol-dir, or .kicad_sym files, whose symbols "
        "are not modified, nor their footprints and their 3D models",
    )
    add(
        "--dry-run",
        action="store_true",
        help="only show what would be updated, without any download",
    )
    return parser
