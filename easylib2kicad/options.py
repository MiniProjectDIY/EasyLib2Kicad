"""
Options of the user.
"""

from dataclasses import dataclass


@dataclass
class Options:
    """What to create, and where. The command line has the same default values."""

    output_dir: str = "easylib2kicad_lib"
    footprint_dir: str = "footprint.pretty"  # footprint library, in output_dir
    symbol_dir: str = "symbol.kicad_symdir"  # symbol library, in output_dir
    model_dir: str = "packages3d"  # folder of the 3D models, in footprint_dir
    model_path: str = ""  # footprint library, in the links to the 3D models
    with_footprint: bool = True
    with_symbol: bool = True
    with_models: bool = True
    skip_existing: bool = False
