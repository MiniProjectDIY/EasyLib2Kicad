import re

import pytest

from easylib2kicad.kicad.sexpr import parse
from easylib2kicad.update.libraries import get_fields
from easylib2kicad.update.merge import get_pins, merge_footprint, merge_symbol

from .libraries import write_footprint


def merge(old, new):
    """Merge two symbols, that are not at the beginning of their files"""
    old, new = f"(lib {old})", f"(library (version 1) {new})"
    symbols = (parse(text).all("symbol")[0] for text in (old, new))
    merged = merge_symbol(next(symbols), old, next(symbols), new)
    return parse(merged), merged


def get_texts(symbol):
    return {name: text.text for name, (_, text, _) in get_fields(symbol).items()}


NEW = """(symbol "NEW" (in_bom yes) (on_board yes)
    (property "Value" "10kΩ" (id 0))
    (property "Footprint" "footprint:NEW" (id 1))
    (property "Datasheet" "" (id 2))
    (property "ki_description" "Resistor" (id 3))
    (symbol "NEW_0_1" (rectangle))
    (symbol "NEW_1_1" (pin line (at 0 0 0) (number "1")))
  )"""


class TestSymbol:
    def test_what_is_kept(self):
        old = r"""(symbol "OLD (\"a\")" (in_bom no) (on_board yes)
            (property "Value" "R1206" (id 0)) (property "Footprint" "my:R" (id 1))
            (property "Datasheet" "http://a" (id 2)) (property "Price" "1 €" (id 3)))"""
        symbol, text = merge(old, NEW)

        assert symbol.words[0].text == 'OLD ("a")'
        units = [unit.words[0].text for unit in symbol.all("symbol")]
        assert units == ['OLD ("a")_0_1', 'OLD ("a")_1_1']
        assert symbol.all("in_bom")[0].words[0].raw == "no"
        assert get_texts(symbol) == {
            "Value": "10kΩ",
            "Footprint": "my:R",
            # The new one is empty
            "Datasheet": "http://a",
            "ki_description": "Resistor",
            "Price": "1 €",
        }
        assert re.findall(r"\(id (\d)\)", text) == list("01234")
        assert "(rectangle)" in text

    @pytest.mark.parametrize("fields", ["", '(property "Footprint" "")'])
    def test_empty_footprint(self, fields):
        symbol, _ = merge(f'(symbol "OLD" {fields})', NEW)
        assert get_texts(symbol)["Footprint"] == ""

    def test_later_versions_of_kicad(self):
        old = """(symbol "OLD" (exclude_from_sim no) (in_bom yes) (on_board yes)
            (in_pos_files yes) (property "Footprint" "my:R" (at 0 0 0))
            (property "Description" "old") (symbol "OLD_1_1" (pin old)))"""
        symbol, text = merge(old, NEW)

        texts = get_texts(symbol)
        assert texts["Description"] == "Resistor" and "ki_description" not in texts
        assert text.count("(exclude_from_sim no)") == 1
        assert text.count("(in_pos_files yes)") == 1
        assert text.count("(in_bom yes)") == 1
        assert "old" not in text


def test_pins():
    pin = '(symbol "S_1_1" (pin input line (at {} 0) (number "{}")))'
    symbols = [
        parse(f'(symbol "S" {pin.format(at, number)})')
        for at, number in (("2.54 0", 1), ("2.5400 -0.0", 1), ("5.08 0", 1), ("0 0", 2))
    ]
    pins = [get_pins(symbol) for symbol in symbols]
    assert pins[0] == pins[1] == {("1", 2.54, 0)}
    assert pins[2] == {("1", 5.08, 0)} and pins[3] == {("2", 0, 0)}


class TestFootprint:
    NEW = """(footprint "NEW" (layer "F.Cu")
  (fp_text reference "REF**" (at 0 0)) (fp_text value "NEW" (at 0 0))
  (pad "1" smd rect (at 0 0)){}
)
"""
    MODEL = '\n  (model "packages3d/NEW.step" (offset (xyz 0 0 1)))'

    @pytest.fixture
    def path(self, tmp_path):
        """Old footprint, with a 3D model in another folder"""
        path = tmp_path / "a.pretty" / "My name.kicad_mod"
        write_footprint(path, "../3d/old.wrl")
        (tmp_path / "3d").mkdir()
        return path

    def merge(self, path, new, has_model):
        old = path.read_text(encoding="utf-8")
        text, model = merge_footprint(old, new, path, has_model, path.parents[1])
        return parse(text), model

    def test_new_model(self, path, tmp_path, caplog):
        footprint, model_path = self.merge(path, self.NEW.format(self.MODEL), True)

        assert footprint.words[0].text == "My name"
        texts = [text.words[1].text for text in footprint.all("fp_text")]
        assert texts == ["REF**", "My name"]
        (model,) = footprint.all("model")
        assert model.words[0].text == "../3d/My name.step"
        assert model.all("offset")[0].all("xyz")[0].words[2].raw == "1"
        assert model_path == tmp_path / "3d" / "My name.step"
        assert not caplog.text

    def test_no_new_model(self, path):
        footprint, model_path = self.merge(path, self.NEW.format(""), False)

        (model,) = footprint.all("model")
        assert model.words[0].text == "../3d/old.wrl"
        assert model.all("offset")[0].all("xyz")[0].words[2].raw == "7"
        assert model_path is None

    def test_other_pads(self, path, caplog):
        self.merge(path, self.NEW.format("").replace('pad "1"', 'pad "2"'), False)
        assert "numbers of the pads are not the same" in caplog.text
