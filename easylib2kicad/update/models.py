"""
Files of the 3D models of the existing footprints, from their links.

A link can contain variables of KiCad, be relative to the footprint, or be the path of
the file on another computer.
"""

import functools
import json
import logging
import os
import re
from pathlib import Path

from ..kicad.sexpr import WORD, unquote
from ..options import Options
from .files import read_all

MODEL_LINK = re.compile(rf"\(model\s+({WORD})", re.DOTALL)
# "${NAME}", or "$(NAME)" in the old files
VARIABLE = re.compile(r"\$[{(](\w+)[})]")
# The 3D models that are installed with KiCad
KICAD_MODELS = re.compile(
    r"\$[{(](KICAD\d*_3DMODEL_DIR|KISYS3DMOD)[})]"
    r"|/share/kicad/(3dmodels|modules/packages3d)/|/KiCad\.app/",
    re.IGNORECASE,
)


def get_model_folder(footprint, folder, footprint_dir):
    """
    Return the folder of the 3D model of a footprint, and how to write it in the link,
    e.g. "${KIPRJMOD}/libs/my_parts.pretty/packages3d/".

    footprint : Expression of the old footprint
    folder : the one of the footprint
    """
    not_found = None
    for model in footprint.all("model"):
        link = model.words[0].text.replace("\\", "/")
        file = find_model(link, folder, footprint_dir)
        if file:
            return file.parent, link[: len(link) - len(file.name)]
        if not _is_model_of_kicad(link, folder):
            not_found = link
    default = folder / Options.model_dir
    if not_found:
        logging.warning(
            f"footprint {footprint.words[0].text}: the folder of its 3D model, "
            f"{not_found}, is not found or is read-only. The new 3D model is in "
            f"{default}, and its link is changed"
        )
    return default, f"{Options.model_dir}/"


def find_model(link, folder, footprint_dir):
    """
    Return the file of a 3D model, that can be missing in its folder. Return None if its
    folder is not found, or is the one of KiCad.

    folder : the one of the footprint
    """
    if _is_model_of_kicad(link, folder):
        return None
    root = folder.parent if folder == footprint_dir else footprint_dir
    *parts, filename = Path(_replace_variables(link, folder)).parts
    # The first one is the folder of the link. The other ones are for the unknown
    # variables, and for the paths of another computer
    for start in range(len(parts)):
        for parent in (folder, *folder.parents):
            found = Path(os.path.normpath(parent.joinpath(*parts[start:])))
            is_sure = (start == 0 and parent == folder) or root in found.parents
            if (
                found.is_dir()
                and os.access(found, os.W_OK)
                # "/lib" is not the folder of "${UNKNOWN}/lib/R0603.step"
                and (is_sure or (found / filename).is_file())
            ):
                return found / filename
    return next(folder.rglob(re.sub(r"([*?[])", r"[\1]", filename)), None)


def read_model_links(footprint_files):
    """
    Return the 3D models of these footprints, {name of the file in lower case: list of
    (link, folder of the footprint)}
    """
    links = {}
    for path, text in zip(footprint_files, read_all(footprint_files)):
        for model in MODEL_LINK.finditer(text):
            link = unquote(model[1]).replace("\\", "/")
            name = link.rpartition("/")[2].lower()
            links.setdefault(name, []).append((link, path.parent))
    return links


def _is_model_of_kicad(link, folder):
    path = _replace_variables(link, folder)
    return any(KICAD_MODELS.search(text) for text in (link, path))


def _replace_variables(link, folder):
    """
    Return the link of a 3D model with the values of its variables, when they are known.

    folder : the one of the footprint
    """
    variables = dict(_get_kicad_variables())
    for parent in (folder, *folder.parents):
        if any(parent.glob("*.kicad_pro")):
            variables["KIPRJMOD"] = str(parent)
            break
    path = VARIABLE.sub(lambda name: variables.get(name[1]) or name[0], link)
    return path.replace("\\", "/")


@functools.lru_cache(maxsize=None)
def _get_kicad_variables():
    """Return the paths of "Configure Paths" in KiCad, and the environment variables"""
    folders = [
        Path(os.environ.get("APPDATA") or Path.home() / "AppData/Roaming"),
        Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"),
        Path.home() / "Library/Preferences",
    ]
    files = [
        file for folder in folders for file in folder.glob("kicad/*/kicad_common.json")
    ]
    # The last version of KiCad has priority : "10.0" is after "9.0"
    files.sort(key=lambda file: [int(n) for n in re.findall(r"\d+", file.parent.name)])
    variables = {}
    for file in files:
        try:
            settings = json.loads(file.read_text(encoding="utf-8"))
            variables.update(settings["environment"]["vars"] or {})
        except (OSError, ValueError, KeyError, TypeError):
            logging.warning(f"the paths of KiCad can not be read in {file}")
    return {**variables, **os.environ}
