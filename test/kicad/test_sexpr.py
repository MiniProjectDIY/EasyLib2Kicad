"""
Unit tests for the texts of the files of KiCad.
"""

import pytest

from easylib2kicad.kicad.sexpr import expression, quote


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
