"""
Unit tests for the reference prefix and the value of the symbols.

EasyEDA has a prefix on both the package and the symbol of a component, and either
of them can be a generic "U?" or be wrong. The values below are the real ones of the
components.
"""

import pytest

from easylib2kicad.symbol.reference import get_displayed_value, get_reference_prefix


@pytest.mark.parametrize(
    "package_pre, symbol_pre, expected",
    [
        pytest.param("U?", "Q?", "Q", id="C20526 transistor"),
        pytest.param("U?", "D?", "D", id="C81598 diode"),
        pytest.param("U?", "LED?", "LED", id="C2286 LED"),
        pytest.param("U?", "SW?", "SW", id="C318884 switch"),
        pytest.param("U?", "CN?", "CN", id="C430532 connector"),
        pytest.param("U?", "U?", "U", id="C7950 IC"),
        # multi-unit symbols
        pytest.param("U?", "U?.1", "U", id="C157716 opamp, unit 1"),
        # a specific package prefix is kept
        pytest.param("R?", "R?", "R", id="C25804 resistor"),
        pytest.param("L?", "U?", "L", id="C281172 ferrite bead"),
        pytest.param("K?", "RLY?", "K", id="C35449 relay"),
        # missing data
        pytest.param(None, "Q?", "Q", id="no package prefix"),
        pytest.param("L?", None, "L", id="no symbol prefix"),
        pytest.param("U?", "", "U", id="empty symbol prefix"),
        pytest.param(None, None, "U", id="no prefix"),
    ],
)
def test_get_reference_prefix(package_pre, symbol_pre, expected):
    assert get_reference_prefix(package_pre, symbol_pre) == expected


@pytest.mark.parametrize(
    "package_pre, symbol_pre, package_name, expected",
    [
        # the prefix of the package is wrong
        ("REF?", "C?", "CAP-TH_BD10.0-P5.00-D1.0-FD", "C"),  # C106704
        ("REF?", "Q?", "TO-220-3_L10.5-W4.8-P2.54-L", "Q"),  # C508083
        ("REF?", "U?", "SOT-223-4_L6.5-W3.5-P2.30-LS7.0-BR", "U"),  # C347222
        ("C?", "L?", "IND-SMD_L2.0-W1.3", "L"),  # C252016
        ("R?", "LED?", "LED-ARRAY-SMD_0603-4P-L1.6-W1.5-TL-RD", "LED"),  # C154468
        ("P?", "CN?", "CONN-SMD_8P-P2.54_XH2.54-8AB", "CN"),  # C146131
        ("TXAL?", "X?", "FC-135R_L3.2-W1.5", "X"),  # C32346
        # the one of the symbol is wrong
        ("U?", "L?", "WIRELM-SMD_ESP32-S", "U"),  # C2991922
        ("U?", "L?", "BULETM-SMD_22P-L24.0-W16.0-P2.00", "U"),  # C2764070
        ("U?", "USB?", "HDMI-SMD_HDMI-001C", "HDMI"),  # C2836126
        ("U?", "Audio?", "HDMI-SMD_19P-P0.50-H-F", "HDMI"),  # C138388
        ("U?", "USB?", "DP-SMD_CAR06-201EN5F", "CN"),  # C908454
        # both are wrong or generic
        ("MK?", "MK?", "WIRELM-SMD_H5V4D-433M", "U"),  # C87492
        ("RJ?", "L?", "XFMR-SMD_15FB-36CNL", "T"),  # C123167
        ("KEY?", "U?", "OPTO-TH_TCST1030", "U"),  # C5123
        ("U?", "U?", "CAP-TH_L6.5-W4.0-P5.00-D0.5", "C"),  # C1620705
        ("U?", "U?", "OSC-SMD_8P-L7.0-W5.0-BL_ABRACON_AX7DCFX", "X"),  # C1686790
        ("U?", "U?", "CONN-TH_S2B-PH-K-S", "CN"),  # C173752
        ("U?", "U?", "USB-SMD_HDMI-005-19P", "CN"),  # C138389
        ("U?", "U?", "MICRO-USB-SMD_USB-111FF", "CN"),  # C2939568
        # both are right
        ("U?", "CN?", "HDMI-TH_HDMI-019A", "CN"),  # C369072
        ("U?", "USB?", "USB-C-SMD_TYPE-C16PIN", "USB"),  # C393939
        ("OPTO?", "U?", "OPTO-TH_DY-ITR8105", "OPTO"),  # C396664
        ("RT?", "RT?", "R0402", "RT"),
        ("U?", "FB?", "L0603", "FB"),
        # ICs with a name that looks like another kind
        ("U?", "U?", "MICROPAK-6_L1.5-W1.0-P0.50-BL", "U"),  # C463990
        ("U?", "U?", "DIP-8_L9.8-W6.6-P2.54-LS7.6-BL", "U"),  # C46749
        ("U?", "Q?", "DPAK-3_L6.6-W6.1-P2.28-LS9.9-BR", "Q"),  # C462930
        ("U?", "U?", None, "U"),
    ],
)
def test_package_name(package_pre, symbol_pre, package_name, expected):
    assert get_reference_prefix(package_pre, symbol_pre, package_name) == expected


@pytest.mark.parametrize(
    "prefix, value, expected",
    [
        pytest.param("R", "10kΩ", "10kΩ", id="C25804 resistor"),
        pytest.param("R", "680mΩ", "680mΩ", id="C149682 resistor"),
        pytest.param("R", "4.99\u2126", "4.99\u2126", id="ohm sign"),
        pytest.param("C", "100nF", "100nF", id="C1525 capacitor"),
        pytest.param("C", "4.7uF", "4.7uF", id="C15849 capacitor"),
        pytest.param("L", "4.7uH", "4.7uH", id="C167753 inductor"),
        pytest.param("L", "600Ω", "600Ω", id="C1002 ferrite bead"),
        pytest.param("R", "36Ω", "36Ω", id="C136837 resistor array"),
        pytest.param("X", "16MHz", "16MHz", id="C13738 crystal"),
        pytest.param("X", "32.768kHz", "32.768kHz", id="C32346 crystal"),
        # the part number is used for the other ones
        pytest.param("R", "-", "", id="C364861 unknown value"),
        pytest.param("R", None, "", id="C224872 no value"),
        pytest.param("U", "2.4GHz", "", id="C2764066 module"),
        pytest.param("U", "100kHz", "", id="C46749 NE555"),
        pytest.param("U", "10kΩ", "", id="digital potentiometer"),
        pytest.param("T", "350uH", "", id="C123167 transformer"),
    ],
)
def test_get_displayed_value(prefix, value, expected):
    assert get_displayed_value(prefix, {"Value": value}) == expected
