"""
Unit tests for the files of the symbols, and for their fields.
"""

import re

import pytest

from easylib2kicad.options import Options
from easylib2kicad.symbol.create import create_symbol, get_symbol_name

from ..fake_easyeda import make_component
from .shapes import pin

# Real shapes of the MMBT3904 (C20526), with a pin going up and another going down
NPN_SHAPES = [
    "P~show~0~3~10~-20~90~gge2~0^^10~-20^^M 10 -20 v 10~#880000^^0~13~-7~270~C~end"
    "~~~#0000FF^^0~9~-16~270~3~start~~~#0000FF^^0~10~-13^^0~M 7 -10 L 10 -7 L 13 -10",
    "P~show~0~1~-10~0~180~gge9~0^^-10~0^^M -10 0 h 10~#880000^^0~3~3~0~B~start"
    "~~~#0000FF^^0~-6~-1~0~1~end~~~#0000FF^^0~-3~0^^0~M 0 3 L 3 0 L 0 -3",
    "P~show~0~2~10~20~270~gge18~0^^10~20^^M 10 20 v -10~#880000^^0~13~7~270~E~start"
    "~~~#0000FF^^0~9~16~270~2~end~~~#0000FF^^0~10~13^^0~M 13 10 L 10 7 L 7 10",
    "PL~10 -10 0 -3~#880000~1~0~none~gge25~0",
    "PL~0 3 10 10~#880000~1~0~none~gge26~0",
    "PL~0 -9 0 9~#880000~1~0~none~gge27~0",
    "PG~10 10 7 5 4 9~#880000~1~0~#880000~gge28~0",
]


def test_file(create):
    package = make_component("SOT-23", attributes={"pre": "Q?"})
    attributes = {"Manufacturer Part": "AB-1", "pre": "U?"}
    symbol = create(
        make_component(
            "A/B",
            pin(),
            attributes=attributes,
            packageDetail=package,
            tags=["MOSFETs"],
        ),
        datasheet="http://a",
    )

    assert symbol.path.name == "A{slash}B.kicad_sym"
    lines = symbol.content.splitlines()
    assert lines[0] == "(kicad_symbol_lib (version 20210201) (generator easylib2kicad)"
    assert lines[1] == '  (symbol "A{slash}B" (in_bom yes) (on_board yes)'
    assert list(symbol.fields.items()) == [
        ("Reference", "Q"),
        ("Value", "A{slash}B"),
        ("Footprint", r"lib:a\"b"),
        ("Datasheet", "http://a"),
        ("ki_keywords", "C1"),
        ("LCSC", "C1"),
        ("MPN", "AB-1"),
        ("ki_description", "MOSFETs"),
    ]
    properties = [line for line in lines if "(property" in line]
    is_hidden = [line.endswith(" hide))") for line in properties]
    assert is_hidden == [False] * 2 + [True] * 6
    assert ["italic" in line for line in properties].index(True) == 2
    assert lines[10] == '    (symbol "A{slash}B_0_1"'
    assert lines[-3:] == ["    )", "  )", ")"]


def test_missing_data(create):
    symbol = create(make_component("X", packageDetail=None))

    assert (symbol.fields["Reference"], symbol.fields["MPN"]) == ("U", "")
    assert "(pin_names hide) (pin_numbers hide) (in_bom yes)" in symbol.content


def test_units(create):
    """KiCad names the units <name of the symbol>_<unit>_<style>"""
    symbol = create(
        make_component("LM2.5", pin(name="WHOLE")),
        make_component("LM2.5.1", pin(name="FIRST")),
        make_component("LM2.5.2", pin(name="SECOND")),
    )

    assert re.findall(r'\((?:symbol|name) "(.*?)"', symbol.content) == [
        *("LM2.5", "LM2.5_1_1", "FIRST", "LM2.5_2_1", "SECOND")
    ]


def test_library_folder(create, tmp_path):
    symbol = create(make_component("X"), symbol_dir="mine.kicad_symdir")

    assert symbol.path == tmp_path / "mine.kicad_symdir" / "X.kicad_sym"


def test_symbol_that_is_created_twice(create):
    # Windows does not allow the star in the name of a file
    contents = set()
    for _ in range(2):
        symbol = create(make_component("R 1/4W 5*7"))
        assert symbol.path.name == "R_1{slash}4W_5_7.kicad_sym"
        assert symbol.name == "R_1{slash}4W_5*7"
        contents.add(symbol.content)

    assert len(contents) == 1


def test_existing_symbol(create):
    old = create(make_component("X"))
    new = make_component("X", pin())

    assert create(new, skip_existing=True).content == old.content
    assert create(new).content != old.content


def test_no_symbol(tmp_path, caplog):
    create_symbol([], "C1", "", "", Options(output_dir=str(tmp_path)))

    assert list(tmp_path.iterdir()) == []
    assert "C1" in caplog.text


@pytest.mark.parametrize(
    "title, expected",
    [
        pytest.param("SMAJ5.0A", "SMAJ5.0A", id="C19077523 dot"),
        pytest.param("24.243.1", "24.243.1", id="C7437321 several dots"),
        pytest.param("HX PZ2.54-1X4P ZZ", "HX_PZ2.54-1X4P_ZZ", id="C32713270 spaces"),
        pytest.param("U.FL-R-SMT-1(10)", "U.FL-R-SMT-1(10)", id="C88373 parentheses"),
        pytest.param(
            'a/b\\c<d>e:f"g',
            "a{slash}b{backslash}c{lt}d{gt}e{colon}f{dblquote}g",
            id="characters that KiCad does not allow",
        ),
    ],
)
def test_get_symbol_name(title, expected):
    assert get_symbol_name(title) == expected


@pytest.mark.parametrize(
    "title, attributes, expected",
    [
        pytest.param(
            "0603WAF1002T5E",
            {"pre": "R?", "Value": "10kΩ", "Manufacturer Part": "0603WAF1002T5E"},
            ("R", "10kΩ", "0603WAF1002T5E"),
            id="C25804 resistor",
        ),
        pytest.param(
            "SR151A331KAR",
            {"pre": "U?", "package": "CAP-TH_L4.0-W2.5-P2.54", "Value": "330pF"},
            ("C", "330pF", ""),
            id="C1620705 capacitor with a generic prefix",
        ),
        pytest.param(
            "SMAJ24CA_C132587",
            {"pre": "D?", "Manufacturer Part": "SMAJ24CA"},
            ("D", "SMAJ24CA_C132587", "SMAJ24CA"),
            id="C132587 part number that is not the name",
        ),
    ],
)
def test_value_and_part_number(create, title, attributes, expected):
    symbol = create(make_component(title, attributes=attributes))

    assert symbol.name == title
    names = ("Reference", "Value", "MPN")
    assert tuple(symbol.fields[name] for name in names) == expected


def test_positions_of_the_fields(create):
    symbol = create(make_component("MMBT3904", *NPN_SHAPES, attributes={"pre": "Q?"}))

    pattern = r'\(property "(.*?)" ".*?" \(id \d+\) \(at (\S+) (\S+) 0\) (.*)\)\n'
    fields = {
        name: ((float(x), float(y)), "(justify right)" in effects)
        for name, x, y, effects in re.findall(pattern, symbol.content)
    }
    assert fields["Reference"] == ((1.27, 3.81), True)
    assert fields["Value"] == ((1.27, -3.81), True)
    for row, name in enumerate(["LCSC", "Footprint", "Datasheet", "MPN"]):
        assert fields[name] == ((0, pytest.approx(-6.35 - 2.54 * row)), False)
