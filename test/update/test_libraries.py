from pathlib import Path

import pytest

from easylib2kicad.kicad.sexpr import parse
from easylib2kicad.update.libraries import (
    LibraryNotFoundError,
    find_excluded_files,
    find_footprint,
    get_footprint_link,
    get_footprint_sources,
    get_part_number,
    read_footprint_links,
    read_footprint_names,
    read_symbols,
)

from .libraries import write_footprint, write_library, write_symbol


@pytest.mark.parametrize(
    "fields, expected",
    [
        ({"LCSC": "C12"}, "C12"),
        ({"LCSC": " c12 "}, "C12"),
        ({"LCSC Part #": "C12"}, "C12"),
        ({"JLCPCB": "C12"}, "C12"),
        ({"LCSC Part": "C1", "LCSC": "C12"}, "C12"),
        ({"LCSC": "", "ki_keywords": "C12"}, "C12"),
        ({"LCSC": "none", "Value": "C12"}, None),
        ({"ki_keywords": "resistor C12"}, None),
        ({}, None),
    ],
)
def test_part_number(fields, expected):
    items = "".join(f'(property "{name}" "{text}")' for name, text in fields.items())
    assert get_part_number(parse(f'(symbol "S" {items})')) == expected


def test_private_field():
    """KiCad 9 can write them"""
    assert get_part_number(parse('(symbol "S" (property private "LCSC" "C1"))')) == "C1"


def test_a_damaged_library_is_ignored(tmp_path, caplog):
    (tmp_path / "bad.kicad_sym").write_text("(kicad_symbol_lib")
    write_library(tmp_path / "good.kicad_sym", write_symbol("A", part_number="C1"))

    symbols = read_symbols(sorted(tmp_path.iterdir()))
    assert [(symbol.name, symbol.part_number) for symbol in symbols] == [("A", "C1")]
    assert "bad.kicad_sym" in caplog.text


class TestExcludedFiles:
    @pytest.fixture
    def files(self, tmp_path):
        names = ("a.kicad_symdir/1", "a.kicad_symdir/b/c/2", "a b/3", "d", "e/4")
        files = [tmp_path / "lib" / f"{name}.kicad_sym" for name in names]
        for file in files:
            write_library(file)
        return files

    @pytest.mark.parametrize(
        "name, expected",
        [
            ("a", [0, 1]),
            ("a.kicad_symdir", [0, 1]),
            ("a.kicad_symdir/", [0, 1]),
            ("a.kicad_symdir/b", [1]),
            ("a b", [2]),
            ("d", [3]),
            ("d.kicad_sym", [3]),
            # From the current folder, e.g. completed by the shell
            ("lib/e", [4]),
        ],
    )
    def test_names(self, files, tmp_path, monkeypatch, name, expected):
        monkeypatch.chdir(tmp_path)
        found = find_excluded_files(name, tmp_path / "lib", files)
        assert found == [files[i] for i in expected]

    def test_whole_path(self, files, tmp_path):
        path = str(tmp_path / "lib" / "e")
        assert find_excluded_files(path, tmp_path / "lib", files) == [files[4]]

    @pytest.mark.parametrize("name", ["x", "b", "", ".", "..", "/"])
    def test_wrong_name(self, files, tmp_path, name):
        with pytest.raises(LibraryNotFoundError, match="no library of symbols"):
            find_excluded_files(name, tmp_path / "lib", files)


def test_footprint_links(tmp_path):
    """They are read without parsing the files, that can be large"""
    path = tmp_path / "a.kicad_sym"
    write_library(
        path,
        write_symbol("A", "lib:X"),
        write_symbol("B", 'lib:Y (\\"1\\")'),
        write_symbol("C", "lib:X"),
        write_symbol("D"),
    )
    count, links = read_footprint_links([path])

    assert count == 4
    assert links == {"lib:X": "A", 'lib:Y ("1")': "B", "": "D"}
    symbols = parse(path.read_text(encoding="utf-8")).all("symbol")
    assert {get_footprint_link(symbol) for symbol in symbols} == set(links)


class TestFindFootprint:
    @pytest.fixture
    def footprints(self, tmp_path):
        for name in ("a.pretty/X", "a.pretty/Y", "b.pretty/X"):
            write_footprint(tmp_path / f"{name}.kicad_mod")
        return read_footprint_names(tmp_path)

    @pytest.mark.parametrize(
        "link, expected",
        [("a:X", "a.pretty/X"), ("b:X", "b.pretty/X"), ("old name:Y", "a.pretty/Y")],
    )
    def test_file(self, footprints, tmp_path, link, expected):
        assert find_footprint(link, footprints) == tmp_path / f"{expected}.kicad_mod"

    @pytest.mark.parametrize(
        "link, error",
        [("", "empty"), ("a:", "empty"), ("a:Z", "no file Z"), ("c:X", "several")],
    )
    def test_no_file(self, footprints, link, error):
        with pytest.raises(ValueError, match=error):
            find_footprint(link, footprints)


@pytest.mark.parametrize(
    "tags, expected", [("X footprint C2", "C2"), ("C3", "C1"), ("", "C1")]
)
def test_source_of_a_footprint_with_several_symbols(tmp_path, tags, expected):
    path = tmp_path / "X.kicad_mod"
    write_footprint(path, tags=tags)
    library = tmp_path / "a.kicad_sym"
    write_library(library, *(write_symbol(c, "", c) for c in ("C1", "C2", "C4")))
    symbols = read_symbols([library])
    for symbol in symbols[:2]:
        symbol.footprint = path

    assert get_footprint_sources(symbols) == {Path(path): expected}
