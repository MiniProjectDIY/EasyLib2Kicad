"""
Reference prefix of the components, and value that is displayed next to them.
"""

import re

# The value of the components with these prefixes is displayed instead of their part
# number, e.g. "10kΩ" or "16MHz". EasyEDA also gives one for some modules and ICs, e.g.
# "2.4GHz" or "-".
PASSIVE_VALUE = re.compile(r"\d+(\.\d+)?\s*[pnuµμmkKMG]?[Ω\u2126FH]")
CRYSTAL_VALUE = re.compile(r"\d+(\.\d+)?\s*[kKMG]?Hz")
DISPLAYED_VALUES = {
    **dict.fromkeys(["R", "C", "L"], PASSIVE_VALUE),
    **dict.fromkeys(["X", "Y", "XTAL"], CRYSTAL_VALUE),
}

# Reference prefixes of EasyEDA that do not tell what the component is
GENERIC_PREFIXES = ("", "U", "REF")
PREFIX_ALIASES = {"TXAL": "X", "BUZ": "BUZZER"}
# Kinds of packages (the start of their name, e.g. "CAP" for CAP-TH_BD10.0-P5.00), with
# the reference prefix of their components and the other prefixes that are also right
ANY = None
PACKAGE_PREFIXES = [
    # Radio modules
    ("WIFIM?|WIRELM?|BULETM|COMM", "U", ()),
    ("OPTO", "U", ("OPTO",)),
    ("XFMR", "T", ("TR",)),
    ("HDMI", "HDMI", ("CN", "J", "P")),
    ("DP", "CN", ("DP", "J", "P")),
    (
        r"CONN|HDR|FPC|FFC|USB|(MICRO|MINI)-(USB|SIM|SD)|TYPE-C|RJ\d+|PCIE|SIM|TF|SD"
        r"|AUDIO|DC-IN",
        "CN",
        ANY,
    ),
    (r"RES|R\d{4}", "R", ANY),
    (r"CAP|C\d{4}", "C", ANY),
    (r"IND|L\d{4}", "L", ANY),
    (r"CRYSTAL|XTAL|OSC|HC-49\w*", "X", ANY),
    (r"LED\d*", "LED", ANY),
    (r"FUSE|F\d{4}", "F", ANY),
    ("BAT", "BT", ANY),
    ("BUZ", "BUZZER", ANY),
]


def get_reference_prefix(package_pre, symbol_pre, package_name=""):
    """
    Return the reference prefix ("R", "Q", "U"...) of a component, from the "pre"
    attributes of its EasyEDA package and symbol (e.g. "Q?"), and from the name of its
    package.

    Both attributes are typed by hand, so one of them is often generic ("U" for a SOT-23
    transistor) or wrong ("L" for an ESP32 module). The name of the package tells the
    kind of many components, and is much more reliable. For the other ones, the first
    prefix that is not generic is used.
    """
    # The units of a multi-unit symbol are numbered after the "?", e.g. "U?.1"
    prefixes = [(pre or "").split("?")[0].strip() for pre in (package_pre, symbol_pre)]
    prefixes = [PREFIX_ALIASES.get(prefix, prefix) for prefix in prefixes]
    prefixes = [prefix for prefix in prefixes if prefix not in GENERIC_PREFIXES]

    for packages, expected, also_right in PACKAGE_PREFIXES:
        if re.match(rf"({packages})([-_]|$)", package_name or ""):
            if expected in prefixes:
                return expected
            if also_right is not ANY:
                prefixes = [prefix for prefix in prefixes if prefix in also_right]
            return prefixes[0] if prefixes else expected

    return prefixes[0] if prefixes else "U"


def get_displayed_value(reference_prefix, c_para):
    """
    Return the value of a resistor, a capacitor, an inductor or a crystal ("10kΩ",
    "100nF", "16MHz"...), from the "c_para" of its EasyEDA symbol. It is empty if
    EasyEDA does not give it, and for all the other components.
    """
    value = str(c_para.get("Value") or "").strip()
    pattern = DISPLAYED_VALUES.get(reference_prefix)
    return value if pattern and pattern.fullmatch(value) else ""
