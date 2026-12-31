"""
Unit tests for the texts of the files of KiCad.
"""

import pytest

from easylib2kicad.kicad.sexpr import expression, get_source, parse, quote, replace


@pytest.mark.parametrize(
    "value, expected",
    [
        ("A1", '"A1"'),
        ("(+)", '"(+)"'),
        ('5"', r'"5\""'),
        ("a\\", r'"a\\"'),
        ('a "b" (c) \\', r'"a \"b\" (c) \\"'),
        ("a\nb", r'"a\nb"'),
        ("a\n b", r'"a\n b"'),
        ("", '""'),
    ],
)
def test_quote(value, expected):
    """KiCad does not open a file with a parenthesis that is not in quotes"""
    assert quote(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [(1, "1"), (2.0, "2"), (0.5, "0.5"), (-0.0, "0"), (1e-9, "0"), (100, "100")],
)
def test_numbers(value, expected):
    assert expression("at", value, "b") == f"(at {expected} b)"


FILE = '(lib (symbol "a \\"b\\" (c)" (at 1 -2.5) (at 3 4) hide)\n  (other) )'


class TestParse:
    def test_values(self):
        symbol, other = parse(FILE).items[1:]

        assert symbol.name == "symbol" and other.name == "other"
        assert [word.text for word in symbol.words] == ['a "b" (c)', "hide"]
        assert [[word.raw for word in at.words] for at in symbol.all("at")] == [
            ["1", "-2.5"],
            ["3", "4"],
        ]
        assert other.words == other.all("at") == []

    def test_positions(self):
        symbol = parse(FILE).all("symbol")[0]

        assert FILE[symbol.start : symbol.end].startswith("(symbol ")
        assert FILE[symbol.start : symbol.end].endswith(" hide)")
        for word in symbol.words:
            assert FILE[word.start : word.end] == word.raw

    @pytest.mark.parametrize("text", ["", "text", "(a", "(a))", "(a) (b)", '(a "b)'])
    def test_damaged_file(self, text):
        with pytest.raises(ValueError, match="damaged"):
            parse(text)


def test_replace():
    assert replace("abcdef", [(0, 1, "x"), (3, 3, "--"), (4, 6, "")]) == "xbc--d"


def test_get_source():
    symbol = parse(FILE).all("symbol")[0]
    first = symbol.all("at")[0]

    assert get_source(FILE, first) == "(at 1 -2.5)"
    assert get_source(FILE, first, [(*first.words[0][:2], "7")]) == "(at 7 -2.5)"
