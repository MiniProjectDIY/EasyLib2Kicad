"""
Unit tests for the files of the footprints.
"""

import logging

import pytest

from easylib2kicad.easyeda import download
from easylib2kicad.footprint.create import get_footprint_name

from ..fake_easyeda import STEP_MODEL, make_model
from .shapes import MM, pad

LINK = "https://a.com/a b.pdf"


def test_file(create, tmp_path):
    footprint = create(
        pad(x=400, y=300),
        title="座子 1*2P",
        tags=["Connectors", "", "Ω"],
        link=LINK,
        origin=("400", "300"),
    )

    assert footprint.path == tmp_path / "footprint.pretty" / "座子_1_2P.kicad_mod"
    assert (footprint.name, footprint.datasheet) == ("footprint:座子_1_2P", LINK)
    content = footprint.content
    assert content.startswith('(footprint "座子_1_2P" (')
    assert f'(descr "座子_1_2P, Connectors, Ω, {LINK}")' in content
    assert '(tags "座子_1_2P footprint C1")' in content
    assert "(attr smd)" in content
    assert "(at 0 0)" in content
    assert "F.CrtYd" in content
    assert "\r" not in content


@pytest.mark.parametrize(
    "link, expected", [(None, ""), ("", ""), ("-", "-"), ("see the shop",) * 2]
)
@pytest.mark.parametrize("tags", [None, [""]])
def test_datasheet_that_is_not_an_address(create, link, expected, tags):
    footprint = create(pad(), link=link, tags=tags)

    assert footprint.datasheet == expected
    assert '(descr "NAME")' in footprint.content


@pytest.mark.parametrize(
    "folder, name",
    [
        ("lib.pretty", "lib"),
        # KiCad does not use the other folders in the name of the library
        ("sub/lib.pretty", "lib"),
        ("my.pretty.lib.pretty", "my.pretty.lib"),
    ],
)
def test_name_of_the_library(create, folder, name):
    assert create(pad(), footprint_dir=folder).name == f"{name}:NAME"


@pytest.mark.parametrize(
    "title, name",
    [
        ("SOT-23-3_L2.9-W1.3", "SOT-23-3_L2.9-W1.3"),
        ('A b/(c)\\d:e*f?g"h<i>j|k', "A_b__c__d_e_f_g_h_i_j_k"),
        ("", "NoName"),
        (None, "NoName"),
    ],
)
def test_footprint_name(title, name):
    assert get_footprint_name({"title": title}) == name


def test_footprint_without_name(create, caplog):
    assert create(pad(), title="").name == "footprint:NoName"
    assert "C1" in caplog.text


def test_existing_footprint(create, tmp_path, caplog):
    caplog.set_level(logging.INFO)
    path = tmp_path / "footprint.pretty" / "NAME.kicad_mod"
    path.parent.mkdir()
    path.write_text("mine", encoding="utf-8")

    footprint = create(pad(), link=LINK, skip_existing=True)
    assert (footprint.name, footprint.datasheet) == ("footprint:NAME", LINK)
    assert footprint.content == "mine"
    assert "already exists" in caplog.text

    assert create(pad()).content != "mine"


def test_model(create, easyeda, tmp_path, caplog):
    easyeda.add(download.step_model_url("1234"), STEP_MODEL)
    model = make_model("1234", origin=f"{400 + MM},{300 + MM}", rotation="0,0,90")
    # The first one can not be read
    footprint = create("SVGNODE~{", model, origin=(400, 300), model_path="${VAR}")

    expected = '(model "${VAR}/packages3d/NAME.step" (offset (xyz 1 -1 0))'
    assert expected in footprint.content
    assert footprint.content.count("(model ") == 1
    path = tmp_path / "footprint.pretty" / "packages3d" / "NAME.step"
    assert path.read_bytes() == STEP_MODEL
    assert "the 3D model can not be read" in caplog.text


def test_no_model(create, easyeda):
    footprint = create(pad(), make_model("1234"), with_models=False)

    assert "(model " not in footprint.content
    assert easyeda.urls == [download.component_url("uuid")]
