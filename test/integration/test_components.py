"""
Integration tests : libraries of real components, downloaded from EasyEDA.

    pytest -m integration

The submodule kicad-library-utils is needed to check the files.
"""

import re
from types import SimpleNamespace

import pytest

from easylib2kicad.converter import create_component
from easylib2kicad.options import Options

from .component_cases import TEST_CASES
from .klc_checker import check

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module", params=TEST_CASES, ids=lambda case: case.name)
def library(request, tmp_path_factory):
    """Files of the components of a test case, and the errors of the ones that failed"""
    case = request.param
    output_dir = tmp_path_factory.mktemp("library")
    options = Options(
        output_dir=str(output_dir),
        with_footprint=case.with_footprint,
        with_symbol=case.with_symbol,
        with_models=case.with_models,
        skip_existing=case.skip_existing,
    )
    errors = {}
    for part_number in case.part_numbers:
        try:
            create_component(part_number, options)
        except Exception as e:
            errors[part_number] = repr(e)

    return SimpleNamespace(
        case=case,
        errors=errors,
        symbols=list(output_dir.rglob("*.kicad_sym")),
        footprints=list(output_dir.rglob("*.kicad_mod")),
        models=list(output_dir.rglob("*.step")),
    )


def test_files_are_generated(library):
    assert library.errors == {}
    assert bool(library.footprints) == library.case.with_footprint
    assert bool(library.symbols) == library.case.with_symbol
    assert bool(library.models) == library.case.with_models

    # Each component has its own file, even if it is created twice
    if library.case.with_symbol:
        part_numbers = [
            re.findall(r'\(property "LCSC" "(.*?)"', path.read_text(encoding="utf-8"))
            for path in library.symbols
        ]
        expected = [[number] for number in set(library.case.part_numbers)]
        assert sorted(part_numbers) == sorted(expected)


def test_footprints_have_a_courtyard(library):
    for footprint in library.footprints:
        assert "F.CrtYd" in footprint.read_text(encoding="utf-8"), footprint.name


def test_conventions_of_the_kicad_libraries(library, tmp_path):
    files = library.symbols + library.footprints
    violations = {path.name: check(path, tmp_path) for path in files}

    assert "".join(violations.values()) == ""
