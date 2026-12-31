# easylib2kicad

[![PyPI](https://img.shields.io/pypi/v/easylib2kicad)](https://pypi.org/project/easylib2kicad/)
[![Python 3.8+](https://img.shields.io/badge/Python-3.8%2B-blue.svg)](https://www.python.org/)
[![KiCad 10+](https://img.shields.io/badge/KiCad-10%2B-314CB0.svg?logo=kicad)](https://www.kicad.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/MiniProjectDIY/EasyLib2Kicad/blob/master/LICENSE)
[![Linter: ruff](https://img.shields.io/badge/Linter-Ruff-D7FF64?logo=ruff)](https://github.com/astral-sh/ruff)

easylib2kicad generates the KiCad symbol, footprint and 3D model of a component from its LCSC / JLCPCB part number, with the data of LCEDA (立创EDA) / EasyEDA. It is inspired by [JLC2KiCadLib](https://github.com/TousstNicolas/JLC2KiCad_lib) by TousstNicolas, but its code has been entirely rewritten.

```
easylib2kicad C20526 C165948
```

It can also [update your existing libraries](https://github.com/MiniProjectDIY/EasyLib2Kicad#updating-existing-libraries), and keep their links with your schematics and your boards.

## What you get

In the pictures and the tables below, *before* is the result without the improvements of easylib2kicad, and *after* with them.

### Courtyards that follow the component

The courtyard (magenta) is the contour of the pads and of the body, with the clearances of the [KiCad Library Convention](https://klc.kicad.org/footprint/f5/f5.3/). It contains the whole component, and leaves the space around the pins free. The drawings of `Cmts.User` (blue) do not hide the footprint, and the reference and the value are placed out of the component.

![Courtyards before and after](https://raw.githubusercontent.com/MiniProjectDIY/EasyLib2Kicad/master/images/courtyards.png)

### 3D models in the right place

The models are placed from their real dimensions, which are read from the STEP file. They sit on the board and on their pads, and the pins of the through-hole components go through it.

![Position of the 3D models before and after, from the top and from the side](https://raw.githubusercontent.com/MiniProjectDIY/EasyLib2Kicad/master/images/3d-models.png)

Some STEP models are not in the same orientation as the model that EasyEDA displays. They are detected from their dimensions and their marks, so the cathode and the pin 1 are on the right side.

![Orientation of the 3D models before and after](https://raw.githubusercontent.com/MiniProjectDIY/EasyLib2Kicad/master/images/3d-orientation.png)

### Footprints true to EasyEDA

The arcs of the silkscreen, with the notches and the pin 1 marks:

![Arcs before and after](https://raw.githubusercontent.com/MiniProjectDIY/EasyLib2Kicad/master/images/arcs.png)

The pads with a custom shape (green):

![Polygon pads before and after](https://raw.githubusercontent.com/MiniProjectDIY/EasyLib2Kicad/master/images/polygon-pads.png)

The stencil openings, which keep their real size on the fine pitch components:

![Stencil openings before and after](https://raw.githubusercontent.com/MiniProjectDIY/EasyLib2Kicad/master/images/stencil-openings.png)

The thermal vias of the exposed pads are generated too, and are covered by the solder mask.

### Round dimensions

EasyEDA stores all the dimensions in units of 10 mil, even the ones drawn in millimeters, so a plain conversion gives values like `0.499873`. easylib2kicad removes this error:

| Drawn in EasyEDA | before | after |
|---|---|---|
| Pitch of 0.5 mm | 0.499873 or 0.500127 | **0.5** |
| Pitch of 100 mil | 2.540005 | **2.54** |
| Line of 10 mil | 0.254001 | **0.254** |
| Line of 6 mil | 0.1524 | **0.15** |
| Hole of 36 mil | 0.914402 | **0.9** |
| Via of 24 mil, hole of 12 mil | not generated | **0.6**, hole of **0.3** |

The multiples of 5 mil keep their exact value. The other sizes become a multiple of 0.01 mm, or of 0.05 mm for the holes. The pads and the drawings do not move by more than 0.001 mm, so the pitches are kept.

### Clean symbols

The pins are connected to the body:

![Pins of the symbols before and after](https://raw.githubusercontent.com/MiniProjectDIY/EasyLib2Kicad/master/images/symbol-pins.png)

The coils of the inductors are on the right side:

![Coils of the symbols before and after](https://raw.githubusercontent.com/MiniProjectDIY/EasyLib2Kicad/master/images/symbol-coils.png)

The symbols are also centered on their origin, and keep the dots of the part numbers (`SMAJ5.0A`).

The resistors, the capacitors, the inductors and the crystals show their value (`10kΩ`, `100nF`, `10uH`, `16MHz`), and the other components their name. The exact part number of the manufacturer is always in the hidden field `MPN`, and the LCSC one in `LCSC`, so both can be columns of the bill of materials.

The symbols have a description, e.g. `Ferrite Beads, 600Ω ±25% 100MHz`, that can be searched in KiCad.

The reference prefix comes from the kind of package when the one of EasyEDA is missing or wrong: `U` for an ESP32 module instead of `L`, `C` for a capacitor instead of `REF`.

### Checked on real components

| | before | after |
|---|---|---|
| Courtyards that do not contain all the pads and the body | 44 / 140 | **0 / 140** |
| Footprints with the reference or the value over a pad or a drawing | 14 / 140 | **0 / 140** |
| Footprints with a wrong arc | 11 / 140 | **0 / 140** |
| Footprints with stencil openings larger than in EasyEDA | 21 / 21 | **0 / 21** |
| STEP models more than 0.1 mm away from their position in EasyEDA | 81 / 138 | **0 / 138** |
| Symbols with the coils upside down | 29 / 287 | **0 / 287** |

The footprints and the symbols of 874 components were also opened with KiCad 10.0.

## Installation

```
pip install easylib2kicad
```

easylib2kicad requires Python 3.8 or higher, and the libraries **KiCad 10 or higher**. KiCad 9 and earlier are not supported.

## Usage

Give one or several LCSC part numbers. They are on the page of each component on LCSC and in the JLCPCB part library.

For example, to add two components to the libraries of a KiCad project, from the folder of the project:

```
easylib2kicad C20526 C165948 --dir libs --symbol-dir my_parts --footprint-dir my_parts
```

This generates:

```
libs
├── my_parts.kicad_symdir
│   ├── MMBT3904.kicad_sym
│   └── TYPE-C-31-M-12.kicad_sym
└── my_parts.pretty
    ├── SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR.kicad_mod
    ├── USB-C_SMD-TYPE-C-31-M-12_1.kicad_mod
    └── packages3d
        ├── SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR.step
        └── USB-C_SMD-TYPE-C-31-M-12_1.step
```

The symbol library is a folder with one file for each symbol, like the official libraries of KiCad. Add the two libraries in the *Preferences* menu of KiCad:

- `my_parts.kicad_symdir` in *Manage Symbol Libraries*, with the arrow next to the folder button, then *KiCad (folder with .kicad_sym files)*;
- `my_parts.pretty` in *Manage Footprint Libraries*. Keep its nickname `my_parts`, because the symbols use it to find their footprint.

KiCad then finds the 3D models by itself. To share the project with someone who does not have this library in KiCad, add `--model-path` to the command. It is the path of the footprint library for KiCad, where `${KIPRJMOD}` is the folder of the project:

```
--model-path '${KIPRJMOD}/libs/my_parts.pretty'
```

In the Windows command prompt (`cmd`), replace the single quotes by double quotes.

The next components can be added to the same libraries with the same command. The ones that are already there are updated, or kept as they are with `--skip-existing`.

| Option | Effect | Default |
|---|---|---|
| `--dir` | Folder of the generated files | `easylib2kicad_lib` |
| `--symbol-dir` | Folder of the symbol library, in `--dir`. The end `.kicad_symdir` is added if it is missing | `symbol.kicad_symdir` |
| `--footprint-dir` | Folder of the footprint library, in `--dir`. The end `.pretty` is added if it is missing | `footprint.pretty` |
| `--models` | 3D models to generate: `STEP`, or none if it is empty | `STEP` |
| `--model-dir` | Folder of the 3D models, in the footprint library | `packages3d` |
| `--model-path` | Path of the footprint library that KiCad uses to find the 3D models, see above. It is written as it is | none |
| `--no-symbol` | Do not generate the symbol | |
| `--no-footprint` | Do not generate the footprint and the 3D model | |
| `--skip-existing` | Do not update the symbols and the footprints that already exist | |
| `--logging-level` | `DEBUG`, `INFO`, `WARNING`, `ERROR` or `CRITICAL` | `INFO` |
| `--log-file` | Also write the logs to `easylib2kicad.log` | |
| `--version` | Print the version | |

`easylib2kicad --help` also shows these options, and `easylib2kicad update --help` the ones of the next section.

## Updating existing libraries

`easylib2kicad update` downloads again the components of your libraries, even the ones that another tool created, if their symbols have a field with the LCSC part number (`LCSC`, `LCSC Part #`, `JLCPCB`...):

```
easylib2kicad update --symbol-dir libs/symbols --footprint-dir libs/footprints --dry-run
```

Remove `--dry-run` to update them.

| Option | Effect |
|---|---|
| `--symbol-dir` | Folder of the symbol libraries, that can be in subfolders, or one `.kicad_sym` file. Required |
| `--footprint-dir` | Folder of the footprint libraries, that can be in subfolders. Required |
| `--exclude` | Folders in `--symbol-dir`, or `.kicad_sym` files, that are not modified |
| `--dry-run` | Only show what would be updated, without any download |

What is updated, and what is kept:

| Updated | Kept |
|---|---|
| Drawing and pins of the symbols | Names of the symbols |
| Fields that easylib2kicad creates, e.g. `Value`, `MPN`, `LCSC` | Field `Footprint`, and your own fields |
| Drawing, pads and courtyard of the footprints | Names of the files of the footprints |
| 3D models, that are added if there were none | Folder of the 3D models, and how it is written in the links |

So your schematics and your boards still find their symbols and their footprints. They only change when you use *Update Symbols from Library* and *Update Footprints from Library* in KiCad.

* The footprint of a symbol is the file of `--footprint-dir` that its field `Footprint` names. If there is none, e.g. for a footprint of KiCad, only the symbol is updated.
* `--exclude` protects the symbols that you drew or modified yourself. Give the names of their folders, or of their `.kicad_sym` files, in `--symbol-dir`: `--exclude my_parts my_modules`. The footprints and the 3D models that they use are not modified either.
* Nothing is modified before the end of the downloads. The previous files are then saved in `kicad_library_backup_<date>.zip`, in the current folder.
* A warning is displayed when the pins of a symbol have moved, or when the pads of a footprint do not have the same numbers as before.

## Good to know

* The data comes from the public addresses of EasyEDA, without any account. They are not documented, so they can change: update easylib2kicad if nothing can be downloaded anymore. The same components are also on LCEDA (`lceda.cn`), its Chinese version: the site that gives the first files faster is used, and the other one when it does not have a file. Only some descriptions are not worded the same way on the two sites.
* Always check the footprints before you order a board. The data comes from EasyEDA, which can also be wrong.
* The clearance of the courtyard is 1 mm for the BGAs, 0.5 mm for the connectors, the crystals and the canned capacitors, 0.15 mm for the components smaller than 1.5 mm, and 0.25 mm for the others. EasyEDA does not give the kind of component, so it is guessed from the name of the footprint.
* Some connectors are sunk in the board or placed on its edge. EasyEDA shows where this edge has to be: it is drawn on `Dwgs.User`, and a warning is displayed. Make the outline of your board (`Edge.Cuts`) follow it. The holes inside the board, e.g. under the reverse mount LEDs, are directly on `Edge.Cuts`.
* The orientation of a STEP model can not always be checked. A warning is displayed when the model is not the same as the one of EasyEDA.

If something is wrong with a component, please open an [issue](https://github.com/MiniProjectDIY/EasyLib2Kicad/issues) with its part number.

## Development

The symbols and the footprints are written in the format of KiCad 6, that KiCad 10 can open. The unit tests run offline, and the integration tests generate real components and check them with the [KLC](https://klc.kicad.org/) scripts of KiCad.

```bash
git clone --recurse-submodules https://github.com/MiniProjectDIY/EasyLib2Kicad.git
cd EasyLib2Kicad
uv sync
uv run pytest                           # unit tests
uv run pytest -m integration            # integration tests, with network access
uv run ruff check easylib2kicad test    # linter
uv run ruff format easylib2kicad test   # formatter
```

## License

[MIT](https://github.com/MiniProjectDIY/EasyLib2Kicad/blob/master/LICENSE)
