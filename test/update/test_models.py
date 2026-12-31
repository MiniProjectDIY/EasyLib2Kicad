import json
import os

import pytest

from easylib2kicad.kicad.sexpr import parse
from easylib2kicad.update import models
from easylib2kicad.update.models import get_model_folder, read_model_links

from .libraries import write_footprint

FOLDER = "libs/fp/a.pretty"  # the one of the footprint


@pytest.fixture(autouse=True)
def variables(monkeypatch, tmp_path):
    """Variables of KiCad and of the system"""
    config = tmp_path / "config"
    for version, folder in (("9.0", "wrong"), ("10.0", "shared")):
        (config / "kicad" / version).mkdir(parents=True)
        (tmp_path / folder / "sub").mkdir(parents=True)
        paths = {"environment": {"vars": {"MY_LIB": str(tmp_path / folder)}}}
        file = config / "kicad" / version / "kicad_common.json"
        file.write_text(json.dumps(paths), encoding="utf-8")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(config))
    monkeypatch.setenv("APPDATA", str(tmp_path / "none"))
    monkeypatch.setenv("SYSTEM_LIB", str(tmp_path / "shared"))
    models._get_kicad_variables.cache_clear()
    yield
    models._get_kicad_variables.cache_clear()


@pytest.fixture
def find(tmp_path):
    """
    Return the folder of the new 3D model of a footprint, from tmp_path, and its link.

    files : the ones that exist
    """

    def find(link, *files, footprint_dir="libs/fp"):
        folder = tmp_path / FOLDER
        folder.mkdir(parents=True)
        for file in files:
            (tmp_path / file).parent.mkdir(parents=True, exist_ok=True)
            (tmp_path / file).touch()
        model = f'(model "{link}")' if link else ""
        footprint = parse(f'(footprint "R" {model})')
        found, prefix = get_model_folder(footprint, folder, tmp_path / footprint_dir)
        return found.relative_to(tmp_path).as_posix(), prefix

    return find


DEFAULT = f"{FOLDER}/packages3d", "packages3d/"


@pytest.mark.parametrize(
    "link, files, folder",
    [
        ("packages3d/R.wrl", [f"{FOLDER}/packages3d/R.wrl"], f"{FOLDER}/packages3d"),
        ("../../3d/R.step", ["libs/3d/R.step"], "libs/3d"),
        # The folder of the project is the one of the .kicad_pro file
        ("${KIPRJMOD}/libs/3d/R.step", ["x.kicad_pro", "libs/3d/R.step"], "libs/3d"),
        ("$(KIPRJMOD)/libs/3d/R.step", ["x.kicad_pro", "libs/3d/R.step"], "libs/3d"),
        ("${KIPRJMOD}/3d/R.step", ["x.kicad_pro", "3d/another"], "3d"),
        ("${KIPRJMOD}/3d/R.step", ["3d/R.step"], "3d"),
        ("${MY_LIB}/R.step", [], "shared"),
        ("${MY_LIB}/sub/R.step", [], "shared/sub"),
        ("${SYSTEM_LIB}/sub/R.step", [], "shared/sub"),
        ("${UNKNOWN}/libs/3d/R.step", ["libs/3d/R.step"], "libs/3d"),
        # Path on another computer
        ("C:/Users/me/libs/3d/R.step", ["libs/3d/R.step"], "libs/3d"),
        # The user folder of KiCad is not the one of its own 3D models
        ("${UNKNOWN}/KiCad/3dmodels/R.step", ["KiCad/3dmodels/R.step"], None),
        ("${KIPRJMOD}/我的 库/R.step", ["x.kicad_pro", "我的 库/R.step"], "我的 库"),
    ],
)
def test_the_folder_of_the_link_is_kept(find, link, files, folder):
    prefix = link.rpartition("/")[0] + "/"
    assert find(link, *files) == (folder or "KiCad/3dmodels", prefix)


def test_absolute_path(find, tmp_path):
    link = f"{(tmp_path / 'shared').as_posix()}/R.step"
    assert find(link) == ("shared", link[: -len("R.step")])


def test_path_of_windows(find):
    # The backslashes are doubled in the files
    assert find(r"D:\\libs\\3d\\R.step", "libs/3d/R.step") == ("libs/3d", "D:/libs/3d/")


@pytest.mark.parametrize(
    "link",
    [
        "",
        "${KICAD10_3DMODEL_DIR}/R.3dshapes/R.step",
        "${KISYS3DMOD}/R.3dshapes/R.wrl",
        "/usr/share/kicad/3dmodels/R.3dshapes/R.step",
        r"C:\\Program Files\\KiCad\\10.0\\share\\kicad\\3dmodels\\R.3dshapes\\R.step",
        "/Applications/KiCad/KiCad.app/Contents/SharedSupport/3dmodels/R.step",
    ],
)
def test_no_model_or_model_of_kicad(find, caplog, link):
    assert find(link, "libs/R.3dshapes/R.step") == DEFAULT
    assert not caplog.text


@pytest.mark.parametrize(
    "link", ["${UNKNOWN}/R.step", "${UNKNOWN}/tmp/R.step", "${KIPRJMOD}/no/R.step"]
)
def test_folder_that_is_not_found(find, caplog, link):
    """A folder with the same name is not enough, e.g. /tmp"""
    assert find(link, "x.kicad_pro") == DEFAULT
    assert "is not found" in caplog.text


@pytest.mark.skipif(
    os.name == "nt" or not hasattr(os, "getuid") or os.getuid() == 0,
    reason="the permissions do not apply",
)
def test_read_only_folder(find, tmp_path, caplog):
    (tmp_path / "shared").chmod(0o555)
    assert find("${MY_LIB}/R.step") == DEFAULT
    assert "read-only" in caplog.text


def test_damaged_settings_of_kicad(find, tmp_path, caplog):
    file = tmp_path / "config/kicad/9.0/kicad_common.json"
    file.write_text("{", encoding="utf-8")
    assert find("${MY_LIB}/R.step")[0] == "shared"
    assert "can not be read" in caplog.text


def test_links(tmp_path):
    paths = [tmp_path / f"{name}.kicad_mod" for name in "abc"]
    for path, link in zip(paths, ("x/M.step", r"y\\m.STEP", None)):
        write_footprint(path, link)

    assert read_model_links(paths) == {
        "m.step": [("x/M.step", tmp_path), ("y/m.STEP", tmp_path)]
    }
