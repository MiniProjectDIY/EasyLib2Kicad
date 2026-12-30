"""
Unit tests for the creation of whole components, from the files of a fake EasyEDA.
"""

import logging
import re
from collections import Counter

import pytest

from easylib2kicad import converter
from easylib2kicad.converter import create_component, create_components
from easylib2kicad.easyeda import download, prefetch
from easylib2kicad.options import Options

from .fake_easyeda import STEP_MODEL


@pytest.fixture
def create(easyeda, tmp_path):
    """Create some components of EasyEDA, and return the ones that failed"""

    def create(*part_numbers, **options):
        return create_components(
            part_numbers, Options(output_dir=str(tmp_path), **options)
        )

    for number in range(1, 21):
        easyeda.add_part(number)
    return create


def get_files(folder):
    return sorted(path.name for path in folder.rglob("*") if path.is_file())


def test_components_in_the_same_libraries(create, easyeda, tmp_path):
    part_numbers = [f"C{i}" for i in range(1, 21)]
    folders = {"symbol_dir": "a.kicad_symdir", "footprint_dir": "b.pretty"}

    assert create(*part_numbers, **folders) == []
    # KiCad reads all the files of the folder
    assert {path.name for path in tmp_path.iterdir()} == set(folders.values())
    for i in range(1, 21):
        path = tmp_path / "a.kicad_symdir" / f"S{i}.kicad_sym"
        content = path.read_text(encoding="utf-8")
        assert re.findall(r'^  \(symbol "(.*?)"', content, re.M) == [f"S{i}"]
        assert f'"b:F{i}"' in content
    assert len(get_files(tmp_path / "a.kicad_symdir")) == 20
    assert len(get_files(tmp_path / "b.pretty")) == 2 * 20


def test_each_file_is_downloaded_once(create, easyeda):
    """All of them are known in advance, so several ones are downloaded together"""
    easyeda.delay = 0.005
    create(*(f"C{i}" for i in range(1, 21)))

    assert set(Counter(easyeda.urls).values()) == {1}
    assert len(easyeda.urls) == 5 * 20
    assert 1 < easyeda.max_requests <= prefetch.MAX_DOWNLOADS


@pytest.mark.parametrize(
    "broken",
    [
        download.product_url("C2"),
        download.component_url("F2"),
        download.component_url("S2"),
    ],
)
def test_a_failure_does_not_stop_the_other_components(
    create, easyeda, tmp_path, caplog, broken
):
    easyeda.broken.update(download._get_addresses(broken))

    assert create("C1", "C2", "C3", with_models=False) == ["C2"]
    assert "C2 is not created" in caplog.text
    # The traceback is only for the errors that are not expected
    assert "Traceback" not in caplog.text
    symbols = get_files(tmp_path / "symbol.kicad_symdir")
    assert symbols == ["S1.kicad_sym", "S3.kicad_sym"]
    footprints = get_files(tmp_path / "footprint.pretty")
    assert {"F1.kicad_mod", "F3.kicad_mod"} <= set(footprints)
    # e.g. a footprint without name
    assert ".kicad_mod" not in get_files(tmp_path)


@pytest.mark.parametrize(
    "url, content",
    [
        # EasyEDA does not use the HTTP errors
        (download.product_url("C2"), {"success": False}),
        (download.component_url("S2"), {"success": False, "message": "Not found"}),
        (download.component_url("F2"), {"result": {"title": "F2"}}),
    ],
)
def test_unexpected_data_does_not_stop_the_other_components(
    create, easyeda, tmp_path, caplog, url, content
):
    easyeda.add(url, content)

    assert create("C1", "C2", "C3") == ["C2"]
    assert "C2 is not created" in caplog.text
    symbols = get_files(tmp_path / "symbol.kicad_symdir")
    assert symbols == ["S1.kicad_sym", "S3.kicad_sym"]


def test_unexpected_error(create, monkeypatch, caplog):
    def create_component(part_number, options):
        if part_number == "C1":
            raise ValueError("bug")

    monkeypatch.setattr(converter, "create_component", create_component)

    assert create("C1", "C2") == ["C1"]
    assert "Traceback" in caplog.text and "ValueError: bug" in caplog.text


def test_missing_model(create, easyeda, tmp_path, caplog):
    easyeda.broken.update(download._get_addresses(download.step_model_url("M1")))

    assert create("C1") == []
    assert "no STEP model found" in caplog.text
    assert get_files(tmp_path) == ["F1.kicad_mod", "S1.kicad_sym"]


def test_only_the_mirror_answers(create, easyeda, tmp_path):
    easyeda.broken.update(["easyeda.com", "modules.easyeda.com"])

    assert create("C1", "C2") == []
    names = ["F1.kicad_mod", "F1.step", "F2.kicad_mod", "F2.step"]
    assert get_files(tmp_path) == [*names, "S1.kicad_sym", "S2.kicad_sym"]
    model = tmp_path / "footprint.pretty" / "packages3d" / "F1.step"
    assert model.read_bytes() == STEP_MODEL


@pytest.mark.parametrize(
    "options, expected",
    [
        ({}, {"F1", "S1", "M1"}),
        ({"with_models": False}, {"F1", "S1"}),
        ({"with_footprint": False}, {"S1"}),
        ({"with_symbol": False}, {"F1", "M1"}),
        ({"with_symbol": False, "with_models": False}, {"F1"}),
    ],
)
def test_only_what_is_needed_is_downloaded(create, easyeda, caplog, options, expected):
    create("C1", **options)

    assert {url.split("/")[-1] for url in easyeda.urls} == {"svgs", *expected}
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]


def test_models_of_the_existing_footprints_are_not_downloaded(
    create, easyeda, tmp_path
):
    (tmp_path / "footprint.pretty").mkdir()
    (tmp_path / "footprint.pretty" / "F1.kicad_mod").touch()
    create("C1", skip_existing=True)

    assert not any("M1" in url for url in easyeda.urls)


@pytest.mark.parametrize("with_footprint, warnings", [(True, 1), (False, 0)])
def test_component_without_footprint(
    create, easyeda, tmp_path, caplog, with_footprint, warnings
):
    easyeda.add_product("C1", S1=2)

    assert create("C1", with_footprint=with_footprint) == []
    assert get_files(tmp_path) == ["S1.kicad_sym"]
    assert '"Footprint" ""' in next(tmp_path.rglob("S1.*")).read_text(encoding="utf-8")
    assert caplog.text.count("C1 has no footprint") == warnings


def test_data_of_the_footprint_are_given_to_the_symbol(easyeda, monkeypatch):
    calls = []

    def create_footprint(*arguments):
        calls.append(("footprint", *arguments))
        return "footprint:NAME", "http://a"

    def create_symbol(*arguments):
        calls.append(("symbol", *arguments))

    monkeypatch.setattr(converter, "create_footprint", create_footprint)
    monkeypatch.setattr(converter, "create_symbol", create_symbol)
    easyeda.add_product("C1", S1=2, U1=6, F1=4)
    options = Options()
    create_component("C1", options)

    assert calls == [
        ("footprint", "F1", "C1", options),
        ("symbol", ["S1", "U1"], "C1", "footprint:NAME", "http://a", options),
    ]
