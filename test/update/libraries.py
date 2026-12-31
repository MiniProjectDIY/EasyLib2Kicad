"""
Existing libraries, for the tests.
"""


def write_symbol(name, footprint="", part_number="", items=()):
    """Return a symbol with a pin, like easylib2kicad writes them"""
    fields = {"Footprint": footprint, "LCSC": part_number}
    return "\n    ".join(
        [
            f'(symbol "{name}" (in_bom yes) (on_board yes)',
            *(
                f'(property "{field}" "{text}" (id {i}) (at 0 0 0))'
                for i, (field, text) in enumerate(fields.items())
            ),
            *items,
            f'(symbol "{name}_0_1"',
            '  (pin input line (at 0 0 0) (length 1) (name "A") (number "1")))',
            ")",
        ]
    )


def write_library(path, *symbols):
    path.parent.mkdir(parents=True, exist_ok=True)
    content = "\n  ".join(["(kicad_symbol_lib (version 20210201)", *symbols]) + "\n)\n"
    path.write_bytes(content.encode())


def write_footprint(path, model=None, tags="", pad="1"):
    path.parent.mkdir(parents=True, exist_ok=True)
    items = [f'(footprint "{path.stem}" (layer "F.Cu")', f'  (tags "{tags}")']
    items += [f'  (pad "{pad}" smd rect (at 0 0) (size 1 1))']
    if model:
        items += [f'  (model "{model}" (offset (xyz 0 0 7)))']
    path.write_text("\n".join([*items, ")\n"]), encoding="utf-8")
