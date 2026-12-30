"""
Checks of the KiCad library conventions (KLC), with the scripts of kicad-library-utils.

The one of the symbols only reads the files of the current version of KiCad : it gets a
copy with another version number.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "kicad-library-utils" / "klc-check"

# Rules that depend on the drawings and on the data of EasyEDA
EXCLUDED_SYMBOL_RULES = [
    "EC01",  # lines drawn twice
    "G1.1",  # characters of the names
    "S3.1",  # origin
    "S3.2",  # size of the texts
    "S3.3",  # width of the lines, 0 is the default one of KiCad
    "S4.1",  # grid and length of the pins
    "S4.2",  # position of the pins
    "S4.4",  # type of the pins
    "S4.5",  # pins that are not drawn, e.g. the missing pin 6 of a DIP-7
    "S4.6",  # pins that are not connected
    "S5.1",  # footprint filters
    "S5.2",
    "S6.2",  # other properties, e.g. LCSC
]
EXCLUDED_FOOTPRINT_RULES = [
    "EC01",  # lines that are almost horizontal or vertical
    "F5.1",  # width of the lines
    "F5.2",
    "F5.4",  # lines drawn twice
    "F6.2",  # origin
    "F6.3",  # rounded pads
    "F7.2",  # origin
    "F7.3",  # shape of the first pad
    "F7.4",  # the thermal vias are covered by the solder mask
    "F7.5",  # width of the copper around the holes
    "F9.1",  # some components have no datasheet
    "F9.3",  # path of the 3D models
]


def check(path, tmp_path):
    """Return the violations of a symbol library or of a footprint, as a text"""
    content = path.read_text(encoding="utf-8")
    if path.suffix == ".kicad_sym":
        script, excluded = "check_symbol.py", EXCLUDED_SYMBOL_RULES
        content = content.replace("(version 20210201)", "(version 20241209)")
    else:
        script, excluded = "check_footprint.py", EXCLUDED_FOOTPRINT_RULES
    # The name of the file is checked too
    copy = tmp_path / path.name
    copy.write_text(content, encoding="utf-8")

    command = [sys.executable, script, "--nocolor", "-vv"]
    command += ["--exclude", ",".join(excluded), str(copy)]
    result = subprocess.run(command, capture_output=True, text=True, cwd=SCRIPTS)
    # The return code is also 0 when the file cannot be read
    output = result.stdout + result.stderr
    return output if result.returncode or "Could not parse" in output else ""
