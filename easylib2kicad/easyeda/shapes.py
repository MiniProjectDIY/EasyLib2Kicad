"""
Shapes of EasyEDA : the texts that describe the drawings of a footprint or of a symbol.
"""

import json
from types import SimpleNamespace

# Kind of the shapes that are a 3D model
MODEL = "SVGNODE"


class Fields:
    """
    Names of the fields that are used in a kind of shape, with their index.

    The fields are separated by "~". The first one, at the index 0, is usually the kind.
    """

    def __init__(self, numbers=None, texts=None):
        self.numbers = numbers or {}
        self.texts = texts or {}

    def read(self, shape):
        """
        Return the fields of a shape, as the attributes of an object.

        Some fields are empty, and the last ones can be missing : a number is then 0.
        """
        values = dict(enumerate(shape.split("~")))
        return SimpleNamespace(
            **{name: float(values.get(i) or 0) for name, i in self.numbers.items()},
            **{name: values.get(i, "") for name, i in self.texts.items()},
        )


def get_kind(shape):
    """Return the kind of a shape, e.g. "TRACK" """
    return shape.split("~", 1)[0]


def read_model(shape):
    """Return the data of a 3D model. Raise ValueError if they can not be read"""
    return json.loads(shape.split("~")[1])
