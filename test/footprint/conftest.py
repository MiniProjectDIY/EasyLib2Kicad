from types import SimpleNamespace

import pytest

from easylib2kicad.footprint.create import create_footprint
from easylib2kicad.options import Options

from ..fake_easyeda import make_component


@pytest.fixture
def create(easyeda, tmp_path):
    """
    Create a footprint that has some shapes, and return its name for the symbol, the
    address of its datasheet, the path of its file and its content.
    """

    def create(
        *shapes, title="NAME", tags=None, link="", pre="U?", origin=(0, 0), **options
    ):
        attributes = {"pre": pre, "link": link}
        component = make_component(
            title, *shapes, origin=origin, attributes=attributes, tags=tags
        )
        easyeda.add_component("uuid", component)

        options = Options(output_dir=str(tmp_path), **options)
        name, datasheet = create_footprint("uuid", "C1", options)
        (path,) = (tmp_path / options.footprint_dir).glob("*.kicad_mod")
        content = path.read_bytes().decode("utf-8")
        return SimpleNamespace(
            name=name, datasheet=datasheet, path=path, content=content
        )

    return create
