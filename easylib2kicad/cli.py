"""
Command line of easylib2kicad.
"""

import argparse
import logging
import os
import sys
from importlib.metadata import version

from .converter import create_components
from .options import Options

LOG_FILE = "easylib2kicad.log"
LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
LOG_FORMAT = "%(asctime)s - %(levelname)s - %(message)s"
# Exit status of a program that Ctrl+C stops
INTERRUPTED = 130


def main(argv=None):
    """Create the components of the command line. Exit with 1 if some of them failed"""
    arguments = _get_parser().parse_args(argv)
    _set_up_logging(arguments.logging_level, arguments.log_file)
    options = Options(
        output_dir=arguments.output_dir,
        footprint_dir=arguments.footprint_dir,
        symbol_dir=arguments.symbol_dir,
        model_dir=arguments.model_dir,
        model_path=arguments.model_path,
        with_footprint=arguments.with_footprint,
        with_symbol=arguments.with_symbol,
        with_models="STEP" in arguments.models,
        skip_existing=arguments.skip_existing,
    )

    try:
        failed = create_components(arguments.part_numbers, options)
    except KeyboardInterrupt:
        logging.error("interrupted")
        logging.shutdown()
        # sys.exit would wait for the downloads that are still running
        os._exit(INTERRUPTED)

    if failed:
        logging.error(
            f"{len(failed)} of {len(arguments.part_numbers)} components are not "
            f"created: {', '.join(failed)}"
        )
        sys.exit(1)


def _set_up_logging(level, with_file):
    console = logging.StreamHandler(sys.stdout)
    # The debug messages are only useful in the file
    console.setLevel(logging.INFO)
    handlers = [console]
    if with_file:
        handlers.append(logging.FileHandler(LOG_FILE, encoding="utf-8"))
    logging.basicConfig(level=level, format=LOG_FORMAT, handlers=handlers, force=True)


def _get_library_folder(suffix):
    """Return a function that reads the folder of a library, and adds its suffix"""

    def read(value):
        folder = os.path.normpath(value)
        if folder.endswith(suffix):
            folder = folder[: -len(suffix)]
        # e.g. "." : KiCad uses the name of the folder as the one of the library
        if os.path.basename(folder) in ("", ".", ".."):
            raise argparse.ArgumentTypeError(f"{value!r} has no folder name")
        return folder + suffix

    return read


def _get_parser():
    parser = argparse.ArgumentParser(
        prog="easylib2kicad",
        description="Create the symbol, footprint and 3D model of components of the "
        "shop LCSC for KiCad 10 or higher, with the data of EasyEDA.",
        epilog="example: easylib2kicad C20526 C2040 --dir my_lib --symbol-dir my_parts",
    )
    add = parser.add_argument
    add(
        "part_numbers",
        metavar="part_number",
        nargs="+",
        help="LCSC part number of a component, e.g. C20526",
    )
    add(
        "--dir",
        dest="output_dir",
        metavar="FOLDER",
        default=Options.output_dir,
        help="folder where everything is created (default: %(default)s)",
    )
    add(
        "--no-footprint",
        dest="with_footprint",
        action="store_false",
        help="do not create the footprint, nor the 3D model",
    )
    add(
        "--no-symbol",
        dest="with_symbol",
        action="store_false",
        help="do not create the symbol",
    )
    add(
        "--symbol-dir",
        type=_get_library_folder(".kicad_symdir"),
        metavar="FOLDER",
        default=Options.symbol_dir,
        help="symbol library, a folder in the one of --dir. The end .kicad_symdir is "
        "added if it is missing (default: %(default)s)",
    )
    add(
        "--footprint-dir",
        type=_get_library_folder(".pretty"),
        metavar="FOLDER",
        default=Options.footprint_dir,
        help="footprint library, a folder in the one of --dir. The end .pretty is "
        "added if it is missing (default: %(default)s)",
    )
    add(
        "--models",
        nargs="*",
        choices=["STEP"],
        default=["STEP"],
        help="format of the 3D models, there are none without a value (default: STEP)",
    )
    add(
        "--model-dir",
        metavar="FOLDER",
        default=Options.model_dir,
        help="folder of the 3D models, in the one of --footprint-dir "
        "(default: %(default)s)",
    )
    add(
        "--model-path",
        metavar="PATH",
        default=Options.model_path,
        help="path of the footprint library that KiCad uses to find the 3D models, "
        "e.g. '${KIPRJMOD}/my_lib/footprint.pretty' in the folder of the project. Only "
        "needed when the library is not in the list of KiCad (default: none)",
    )
    add(
        "--skip-existing",
        action="store_true",
        help="keep the footprints and the symbols that already exist",
    )
    add(
        "--logging-level",
        choices=LOG_LEVELS,
        default="INFO",
        help="least important messages to write, the DEBUG ones are only in the file "
        "(default: %(default)s)",
    )
    add(
        "--log-file",
        action="store_true",
        help=f"also write the messages in {LOG_FILE}, in the current folder",
    )
    add("--version", action="version", version=f"%(prog)s {version('easylib2kicad')}")
    return parser
