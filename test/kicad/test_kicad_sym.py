"""
Unit tests for the format of the symbols of KiCad.
"""

import re

import pytest

from easylib2kicad.kicad.kicad_sym import (
    Arc,
    Circle,
    Pin,
    Polyline,
    Property,
    Rectangle,
    Symbol,
    Text,
    Unit,
    update_file,
)

STROKE = "(stroke (width 0) (type default) (color 0 0 0 0))"
FILLED, UNFILLED = "(fill (type background))", "(fill (type none))"
FONT = "(font (size 1 1))"


@pytest.mark.parametrize(
    "node, expected",
    [
        (
            Rectangle((0, 1), (2.5, 3)),
            f"(rectangle (start 0 1) (end 2.5 3) {STROKE} {FILLED})",
        ),
        (Circle((0, 1), 2), f"(circle (center 0 1) (radius 2) {STROKE} {FILLED})"),
        (
            Polyline([(0, 1), (2, 3)]),
            f"(polyline (pts (xy 0 1) (xy 2 3)) {STROKE} {UNFILLED})",
        ),
        (
            Polyline([(0, 1)], is_filled=True, style="dash"),
            f"(polyline (pts (xy 0 1)) {STROKE.replace('default', 'dash')} {FILLED})",
        ),
        (
            Arc((0, 0), (1, 1), (2, 0)),
            f"(arc (start 0 0) (mid 1 1) (end 2 0) {STROKE} {UNFILLED})",
        ),
        (Text('5"', (0, 1), 1), rf'(text "5\"" (at 0 1 0) (effects {FONT}))'),
        (
            Text("A", (0, 1), 1, "left top", is_vertical=True),
            f'(text "A" (at 0 1 900) (effects {FONT} (justify left top)))',
        ),
        (
            Pin((0, 1), 180, 2.54, 'A"\\B', 1, "7", 1, kind="input", style="clock"),
            "(pin input clock (at 0 1 180) (length 2.54) "
            rf'(name "A\"\\B" (effects {FONT})) (number "7" (effects {FONT})))',
        ),
    ],
)
def test_nodes(node, expected):
    assert node.serialize() == expected


@pytest.mark.parametrize(
    "options, expected",
    [
        ({}, f"(effects {FONT})"),
        ({"justify": "right"}, f"(effects {FONT} (justify right))"),
        (
            {"is_italic": True, "is_hidden": True},
            "(effects (font (size 1 1) italic) hide)",
        ),
    ],
)
def test_property(options, expected):
    text = Property("MPN", 'A"', (0, 1), 1, **options).serialize(6)

    assert text == rf'(property "MPN" "A\"" (id 6) (at 0 1 0) {expected})'


def test_symbol():
    """The layout is the one of the files of KiCad"""
    properties = [Property(name, "", (0, 0), 1) for name in ("Reference", "Value")]
    units = [Unit("A_1_1", [Circle((0, 0), 1), Circle((1, 0), 1)]), Unit("A_2_1")]
    text = Symbol("A", properties, units).serialize()

    assert re.sub(r"(property|circle) .*", r"\1", text) == (
        '(symbol "A" (in_bom yes) (on_board yes)\n'
        "    (property\n"
        "    (property\n"
        '    (symbol "A_1_1"\n'
        "      (circle\n"
        "      (circle\n"
        "    )\n"
        '    (symbol "A_2_1"\n'
        "    )\n"
        "  )"
    )
    assert "(id 0)" in text and "(id 1)" in text


@pytest.mark.parametrize(
    "names, numbers, expected",
    [
        (True, True, ""),
        (False, True, "(pin_names hide) "),
        (True, False, "(pin_numbers hide) "),
        (False, False, "(pin_names hide) (pin_numbers hide) "),
    ],
)
def test_hidden_pin_texts(names, numbers, expected):
    symbol = Symbol("A", [], [], show_pin_names=names, show_pin_numbers=numbers)

    assert f'(symbol "A" {expected}(in_bom yes)' in symbol.serialize()


NEW = '(symbol "B" (in_bom yes)\n    (property "Reference" "\\\\1")\n  )'


@pytest.fixture
def update(tmp_path):
    """Update a file that has this content, and return the new one"""

    def update(content, name="B", skip_existing=False):
        path = tmp_path / "lib.kicad_symdir" / "B.kicad_sym"
        if content is not None:
            path.parent.mkdir()
            path.write_bytes(content.encode("utf-8"))
        update_file(str(path), name, NEW, skip_existing)
        return path.read_bytes().decode("utf-8")

    return update


def test_new_file(update):
    assert update(None) == (
        f"(kicad_symbol_lib (version 20210201) (generator easylib2kicad)\n  {NEW}\n)\n"
    )


# As KiCad saves it, with the ends of the lines of Windows. The strings and the units
# can look like a symbol.
BEFORE = (
    '(kicad_symbol_lib\r\n\t(version 20241209)\r\n\t(symbol "A Ω"\r\n'
    '\t\t(property "Value" "a \\") (symbol \\"B\\"")\r\n\t)\r\n'
)
OLD = '(symbol "B"\r\n\t\t(symbol "B_0_1")\r\n\t\t(property "x" ") \\" (")\r\n\t)'
AFTER = '\r\n\t(symbol "C"\r\n\t\t(symbol "B")\r\n\t)\r\n)\r\n'


def test_new_symbol(update):
    assert update(f"{BEFORE})\r\n") == f"{BEFORE}  {NEW}\n)\r\n"


def test_symbol_is_replaced(update):
    assert update(f"{BEFORE}\t{OLD}{AFTER}") == f"{BEFORE}\t{NEW}{AFTER}"


def test_existing_symbol_is_skipped(update):
    content = f"{BEFORE}\t{OLD}{AFTER}"

    assert update(content, skip_existing=True) == content


def test_only_existing_symbols_are_skipped(update):
    assert NEW in update(f"{BEFORE})\r\n", skip_existing=True)


@pytest.mark.parametrize(
    "name, similar",
    [
        ("2*3P(x)", "23Px"),
        ("SMAJ5.0A", "SMAJ5_0A"),
        ("ERA-2SM+", "ERA-2SMM"),
        ("A[1]?^$|", "A1"),
    ],
)
def test_names_with_special_characters(update, name, similar):
    content = f'(kicad_symbol_lib\n  (symbol "{similar}")\n  (symbol "{name}")\n)\n'

    expected = content.replace(f'(symbol "{name}")', NEW)
    assert update(content, name=name) == expected
