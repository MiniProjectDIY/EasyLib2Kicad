"""
S-expressions, the text format of the files of KiCad.

https://dev-docs.kicad.org/en/file-formats/sexpr-intro/

What is read keeps its position in the file. So a part of a file can be replaced without
any change in the other ones, that easylib2kicad does not always know.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import NamedTuple

STRING = r'"(?:[^"\\]|\\.)*"'
WORD = rf'{STRING}|[^\s()"]+'
# The last quote is the one of a string without end
TOKEN = re.compile(rf'[()]|{WORD}|"', re.DOTALL)


class Point(NamedTuple):
    x: float
    y: float


def quote(text):
    """Write a text as a string of a KiCad file"""
    escaped = str(text).replace("\\", "\\\\").replace('"', '\\"')
    # KiCad does not open a file with a string on several lines
    escaped = escaped.replace("\r", "").replace("\n", "\\n")
    return f'"{escaped}"'


def number(value):
    # -0.0 becomes 0.0
    text = f"{round(value, 6) + 0.0:.6f}"
    return text.rstrip("0").rstrip(".")


def expression(name, *values):
    """Write "(name value value ...)". The texts have to be already in quotes."""
    values = (value if isinstance(value, str) else number(value) for value in values)
    return f"({name} {' '.join(values)})"


def write_points(points):
    return expression("pts", *(expression("xy", *point) for point in points))


class Word(NamedTuple):
    """Value of an expression, that is not itself an expression"""

    start: int
    end: int
    raw: str  # as it is in the file

    @property
    def text(self):
        return unquote(self.raw)


@dataclass
class Expression:
    """(name value value ...)"""

    start: int
    end: int = 0
    items: list[Word | Expression] = field(default_factory=list)  # name, then values

    @property
    def name(self):
        return self.items[0].raw if self.items else None

    @property
    def words(self):
        """The values that are not expressions"""
        return [item for item in self.items[1:] if isinstance(item, Word)]

    def all(self, name):
        """The values that are expressions with this name"""
        values = (item for item in self.items if isinstance(item, Expression))
        return [value for value in values if value.name == name]


def parse(text):
    """Return the Expression that a file contains, or raise ValueError"""
    root = Expression(0)
    parents = [root]
    for token in TOKEN.finditer(text):
        if token[0] == "(":
            child = Expression(token.start())
            parents[-1].items.append(child)
            parents.append(child)
        elif token[0] == ")":
            parents.pop().end = token.end()
            if not parents:
                break
        elif token[0] == '"':
            break
        else:
            parents[-1].items.append(Word(token.start(), token.end(), token[0]))
    if len(parents) != 1 or len(root.items) != 1 or isinstance(root.items[0], Word):
        raise ValueError("this is not a file of KiCad, or it is damaged")
    return root.items[0]


def unquote(raw):
    """Return the text of a value, that can be in quotes in the file"""
    if not raw.startswith('"'):
        return raw
    return re.sub(r"\\(.)", r"\1", raw[1:-1], flags=re.DOTALL)


def replace(text, edits):
    """Return the text once modified. edits : list of (start, end, new text)"""
    for start, end, new in sorted(edits, reverse=True):
        text = text[:start] + new + text[end:]
    return text


def get_source(text, expression, edits=()):
    """
    Return the text of an expression, once modified.

    text, edits : the ones of the whole file
    """
    start, end = expression.start, expression.end
    return replace(
        text[start:end], [(a - start, b - start, new) for a, b, new in edits]
    )
