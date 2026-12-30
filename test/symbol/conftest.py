import re
from types import SimpleNamespace

import pytest

from easylib2kicad.options import Options
from easylib2kicad.symbol.create import create_symbol


@pytest.fixture
def create(easyeda, tmp_path):
    """
    Create a symbol from the ones of EasyEDA, and return its name, the path of its file,
    its content and its fields.
    """

    def create(*components, datasheet="", **options):
        uuids = [f"S{i}" for i in range(len(components))]
        for uuid, component in zip(uuids, components):
            easyeda.add_component(uuid, component)

        options = Options(output_dir=str(tmp_path), **options)
        create_symbol(uuids, "C1", 'lib:a"b', datasheet, options)
        (path,) = (tmp_path / options.symbol_dir).iterdir()
        content = path.read_text(encoding="utf-8")
        return SimpleNamespace(
            name=re.search(r'\(symbol "(.*?)"', content)[1],
            path=path,
            content=content,
            fields=dict(re.findall(r'\(property "(\w+)" "(.*?)" \(id', content)),
        )

    return create
