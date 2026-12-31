"""
Unit tests for the update of whole libraries, from the files of a fake EasyEDA.
"""

import logging

import pytest

from easylib2kicad.easyeda import download
from easylib2kicad.kicad.sexpr import parse
from easylib2kicad.update.libraries import get_footprint_link, read_symbols
from easylib2kicad.update.update import update_libraries

from ..fake_easyeda import STEP_MODEL
from .libraries import write_footprint, write_library, write_symbol


@pytest.fixture
def libraries(tmp_path, monkeypatch, easyeda):
    """Folder with two libraries of symbols, and two ones of footprints"""
    for number in range(1, 5):
        easyeda.add_part(number)
    std, own = (tmp_path / "sym" / f"{name}.kicad_symdir" for name in ("std", "own"))
    write_library(std / "A.kicad_sym", write_symbol("A", "std:X1", "C1"))
    write_library(
        std / "B.kicad_sym",
        write_symbol("B", "std:X2", "C2"),
        write_symbol("No number", "std:X2"),
    )
    write_library(own / "deep" / "Mine.kicad_sym", write_symbol("Mine", "own:Y", "C3"))
    for name in ("std.pretty/X1", "std.pretty/X2", "own.pretty/Y"):
        path = tmp_path / "fp" / f"{name}.kicad_mod"
        write_footprint(path, f"packages3d/{path.stem}.step")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def update(libraries, *excluded, **options):
    return update_libraries(
        libraries / "sym", libraries / "fp", excluded=excluded, **options
    )


def get_contents(folder):
    return {
        path.relative_to(folder).as_posix(): path.read_bytes()
        for path in folder.rglob("*")
        if path.is_file()
    }


def get_changes(folder, before):
    after = get_contents(folder)
    assert before.keys() <= after.keys()
    return {
        path
        for path, content in after.items()
        if before.get(path) != content and not path.endswith(".zip")
    }


def test_update(libraries, capsys):
    before = get_contents(libraries)
    assert update(libraries) == []

    assert get_changes(libraries, before) == {
        "sym/std.kicad_symdir/A.kicad_sym",
        "sym/std.kicad_symdir/B.kicad_sym",
        "sym/own.kicad_symdir/deep/Mine.kicad_sym",
        "fp/std.pretty/X1.kicad_mod",
        "fp/std.pretty/packages3d/X1.step",
        "fp/std.pretty/X2.kicad_mod",
        "fp/std.pretty/packages3d/X2.step",
        "fp/own.pretty/Y.kicad_mod",
        "fp/own.pretty/packages3d/Y.step",
    }
    # The links between the files are the same
    symbols = read_symbols(sorted((libraries / "sym").rglob("*.kicad_sym")))
    links = {symbol.name: get_footprint_link(symbol.expression) for symbol in symbols}
    assert links == {
        "A": "std:X1",
        "B": "std:X2",
        "No number": "std:X2",
        "Mine": "own:Y",
    }
    text = (libraries / "fp/std.pretty/X1.kicad_mod").read_text(encoding="utf-8")
    footprint = parse(text)
    assert footprint.words[0].text == "X1"
    assert footprint.all("model")[0].words[0].text == "packages3d/X1.step"
    assert "C1" in footprint.all("tags")[0].words[0].text
    assert (libraries / "fp/std.pretty/packages3d/X1.step").read_bytes() == STEP_MODEL

    output = capsys.readouterr().out
    assert "1 symbols without LCSC part number: No number" in output
    assert "3 symbols and 3 footprints to update" in output
    assert "6 files replaced, 3 files added" in output


def test_second_update_changes_nothing(libraries, capsys):
    update(libraries)
    before = get_contents(libraries)
    update(libraries)

    assert get_contents(libraries) == before
    assert "0 files replaced, 0 files added" in capsys.readouterr().out


def test_dry_run(libraries, easyeda, capsys):
    before = get_contents(libraries)
    assert update(libraries, is_dry_run=True) == []

    assert get_contents(libraries) == before
    assert not easyeda.urls
    assert "nothing is downloaded or modified" in capsys.readouterr().out


def test_failure(libraries, easyeda, caplog):
    easyeda.broken.update(download._get_addresses(download.product_url("C1")))
    before = get_contents(libraries)

    assert update(libraries) == ["C1"]
    changes = get_changes(libraries, before)
    assert changes and not any("A." in path or "X1" in path for path in changes)
    assert "C1 is not created" in caplog.text


def test_nothing_is_modified_before_the_end(libraries, monkeypatch):
    def interrupt(*_):
        raise KeyboardInterrupt

    before = get_contents(libraries)
    monkeypatch.setattr("easylib2kicad.update.update._update_footprints", interrupt)
    with pytest.raises(KeyboardInterrupt):
        update(libraries)
    assert get_contents(libraries) == before


@pytest.mark.parametrize(
    "link, reason",
    [("", "empty"), ("Resistor_SMD:R_0603_1608Metric", "no file R_0603_1608Metric")],
)
def test_symbol_without_footprint_file(libraries, easyeda, capsys, link, reason):
    write_library(libraries / "a.kicad_sym", write_symbol("A", link, "C1"))
    before = get_contents(libraries)
    update_libraries(libraries / "a.kicad_sym", libraries / "fp")

    assert get_changes(libraries, before) == {"a.kicad_sym"}
    (symbol,) = read_symbols([libraries / "a.kicad_sym"])
    assert get_footprint_link(symbol.expression) == link
    assert reason in capsys.readouterr().out
    # The 3D models are nearly all of what is downloaded
    assert not any("modules" in url for url in easyeda.urls)


def test_symbol_that_extends_another_one(libraries, caplog):
    path = libraries / "sym/std.kicad_symdir/A.kicad_sym"
    symbol = write_symbol("A", "std:X1", "C1", items=['(extends "B")'])
    write_library(path, symbol)
    before = get_contents(libraries)
    update(libraries)

    changes = get_changes(libraries, before)
    assert "sym/std.kicad_symdir/A.kicad_sym" not in changes
    assert "fp/std.pretty/X1.kicad_mod" in changes
    assert "its drawing is the one of B" in caplog.text


def test_moved_pins(libraries, caplog):
    """The fake symbols do not have the pin of the old ones"""
    update(libraries)
    assert "symbol A: its pins are not the same" in caplog.text


def test_ends_of_the_lines(libraries):
    path = libraries / "sym/std.kicad_symdir/B.kicad_sym"
    path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    update(libraries)

    content = path.read_bytes()
    assert b"(generator" not in content and content.count(b"\r\n") > 10
    assert content.count(b"\n") == content.count(b"\r\n")


class TestExcluded:
    @pytest.mark.parametrize("name", ["own", "own.kicad_symdir/deep"])
    def test_symbols_and_footprints(self, libraries, easyeda, capsys, name):
        before = get_contents(libraries)
        update(libraries, name)

        changes = get_changes(libraries, before)
        assert changes and not any("/own" in path for path in changes)
        assert f"{name} is excluded: 1 symbols" in capsys.readouterr().out
        assert download.product_url("C3") not in easyeda.urls

    def test_footprint_of_another_symbol(self, libraries, capsys):
        write_library(
            libraries / "sym/own.kicad_symdir/Mine.kicad_sym",
            write_symbol("Mine too", "std:X1"),
        )
        before = get_contents(libraries)
        update(libraries, "own")

        changes = get_changes(libraries, before)
        assert "sym/std.kicad_symdir/A.kicad_sym" in changes
        assert not any("X1" in path for path in changes)
        assert "is also the one of Mine too" in capsys.readouterr().out

    @pytest.mark.parametrize("content, is_updated", [(b"mine", False), (None, True)])
    def test_3d_model_of_another_footprint(
        self, libraries, caplog, content, is_updated
    ):
        """It is only a problem if the new 3D model is not the same"""
        write_footprint(
            libraries / "fp/own.pretty/Y.kicad_mod", "../std.pretty/packages3d/X1.step"
        )
        model = libraries / "fp/std.pretty/packages3d/X1.step"
        model.parent.mkdir()
        model.write_bytes(content or STEP_MODEL)
        before = get_contents(libraries)
        update(libraries, "own")

        changes = get_changes(libraries, before)
        assert ("fp/std.pretty/X1.kicad_mod" in changes) == is_updated
        assert "fp/std.pretty/packages3d/X1.step" not in changes
        assert ("same 3D model" in caplog.text) != is_updated


def test_same_name_in_two_libraries(libraries, easyeda, caplog):
    """Their 3D models would be the same file"""
    caplog.set_level(logging.WARNING)
    easyeda.add(download.step_model_url("M2"), STEP_MODEL + b" other")
    (libraries / "3d").mkdir()
    for name in ("a", "b"):
        path = libraries / "fp" / f"{name}.pretty" / "Z.kicad_mod"
        write_footprint(path, "../../3d/Z.step")
    write_library(
        libraries / "z.kicad_sym",
        write_symbol("A", "a:Z", "C1"),
        write_symbol("B", "b:Z", "C2"),
    )
    before = get_contents(libraries)
    update_libraries(libraries / "z.kicad_sym", libraries / "fp")

    changes = get_changes(libraries, before)
    assert changes == {"z.kicad_sym", "fp/a.pretty/Z.kicad_mod", "3d/Z.step"}
    assert (libraries / "3d/Z.step").read_bytes() == STEP_MODEL
    assert "has a different 3D model" in caplog.text
