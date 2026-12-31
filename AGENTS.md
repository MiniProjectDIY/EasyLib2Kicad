# AGENTS.md

Guide for the AI agents, and the developers, that work on easylib2kicad. The [README](README.md) explains what the tool does for its users. This file explains how the code is made, what must not break, and how to check a change.

## The project in short

easylib2kicad is a Python package with one command:

* `easylib2kicad C20526 ...` creates the symbol, the footprint and the 3D model of components, from their LCSC part numbers;
* `easylib2kicad update ...` updates the components of existing KiCad libraries.

The data comes from EasyEDA and its Chinese version LCEDA. The files are for **KiCad 10 or higher**. The code runs on **Python 3.8 or higher**, only depends on `requests`, and is tested on Linux and Windows.

## Ask the owner first

* **Never push a `v*` tag without an explicit agreement for this version.** The tag publishes the package on PyPI, without any other confirmation, and a version can not be uploaded twice.
* Do not push, open a pull request or change the settings of the repository unless you are asked to.
* Do not add a dependency. The STEP files, the S-expressions and the arcs are read by our own code for this reason.
* Do not copy code from other converters or libraries, whatever their license is. All the code of this project is its own, under the MIT license. `kicad-library-utils` is a submodule with another license: it is only run by the integration tests, and is not in the published package.
* Do not put personal data in the files, the commits or the requests: names, email addresses, paths of a computer, parts of a private library.

## Commands

```bash
git submodule update --init    # only for the integration tests
uv sync --python 3.13          # or, without uv: pip install --group dev -e . (pip 25.1 or higher)

uv run pytest                                    # unit tests: offline, a few seconds
uv run pytest -m integration                     # real components: network, about 3 minutes
uv run pytest -m integration -k 3d_models        # only one case of component_cases.py
uv run ruff check easylib2kicad test             # linter
uv run ruff format easylib2kicad test            # formatter
```

Before each commit: the unit tests, `ruff check` and `ruff format` have to pass. Also run the integration tests when the generated files or the downloads can change. GitHub runs the unit tests on Linux and Windows with Python 3.8 and 3.13, and ruff, but never the integration tests.

The code has to work with Python 3.8, but the KLC scripts of the integration tests need Python 3.10 or higher: with an older one, `test_conventions_of_the_kicad_libraries` fails with a `Traceback` of these scripts.

The package has to be installed, even to run the tests, as its version is read from its metadata. After a change of version, install it again.

## Structure

```
easylib2kicad/
├── cli.py             command line. "update" as first argument goes to update/cli.py
├── options.py         Options: what to create, and where
├── converter.py       one component: footprint, 3D model, then symbol
├── geometry.py        Box, bounds, rotation
├── easyeda/           what comes from EasyEDA
│   ├── download.py      addresses, sites, new attempts, checks of the content
│   ├── prefetch.py      downloads of the next components, in the background
│   ├── shapes.py        texts of the shapes, "KIND~field~field..."
│   ├── svg.py, arcs.py  SVG paths and arcs
│   ├── units.py         dimensions, without the errors of their conversion
│   └── component.py     attributes, datasheet, description
├── kicad/             what is written for KiCad
│   ├── sexpr.py         S-expressions: writes them, and reads them with their positions
│   ├── kicad_mod.py     footprints (.kicad_mod)
│   └── kicad_sym.py     symbols (.kicad_sym), and their files
├── footprint/         create.py: the file. drawing.py: the shapes. courtyard.py with
│                      outline.py: the courtyard. layers.py, pad_geometry.py
├── model3d/           create.py: the files. placement.py: position. orientation.py: is
│                      the STEP model already rotated? step_reader.py, obj_reader.py
├── symbol/            create.py: the file and its fields. drawing.py: the shapes.
│                      pins.py. field_layout.py: position of the fields. reference.py:
│                      reference prefix and displayed value
└── update/            cli.py. update.py: all the steps. libraries.py: what exists.
                       merge.py: what is kept. models.py: folders of the 3D models.
                       files.py: backup and replacement
```

The packages only use the ones on their right, and there is no cycle:

```
cli  →  update  →  converter  →  symbol, footprint  →  model3d  →  easyeda, kicad  →  geometry
```

`easyeda` and `kicad` do not know each other. Keep it this way: the conversion from one to the other is the work of `footprint`, `symbol` and `model3d`.

### Creation of a component

1. `converter.create_components` gets the part numbers from `prefetch.in_advance`, that starts the downloads of the next 8 components in threads. The components are then created one at a time and in order, as several ones can have the same footprint.
2. `download.get_component_uuids` gives the uuids of the symbol, of its units, and of the footprint.
3. `create_footprint` reads the shapes with `FootprintDrawing`, adds the 3D models with `create_models`, then the courtyard and the texts, and writes the `.kicad_mod` file.
4. `create_symbol` reads the shapes with `SymbolDrawing`, places the fields around them, and writes the `.kicad_sym` file.

An error on a component is logged, and the next ones are still created. The exit status is 1 if some of them failed, 2 for wrong arguments, and 130 after Ctrl+C.

### Downloads

| File | Address |
|---|---|
| Parts of a component | `easyeda.com/api/products/<part number>/svgs` |
| Symbol or footprint | `easyeda.com/api/components/<uuid>` |
| STEP model, that is put in the library | `modules.easyeda.com/qAxj6KHrDKw4blvCG8QJPs7Y/<uuid>` |
| OBJ model, only used to place the STEP one | `modules.easyeda.com/3dmodel/<uuid>` |

* The same files are on `lceda.cn` and `modules.lceda.cn`. The first file of each kind is requested from both sites, and the fastest site is then used first. The other one is used if a file or a component is missing.
* These addresses are public, without account or key, but **not documented**. They can change, and an error can be a web page or `{"success": false}` with the code 200. So `_is_expected` checks each file: extend it for a new kind of file.
* `prefetch` is only an optimization: `download.get` returns the file if it is already there, or downloads it. A file that is not in `converter.start_downloads` works, but slows everything down.
* `_started` has weak references: the content is forgotten once the component is created, as the 3D models can be large.
* The pages of the EasyEDA editor refuse the automated requests. Do not try to go around it.

## What to know about the data

The data of EasyEDA is often wrong or not consistent. Most of the strange looking code is there for a real component, whose part number is usually in a comment or in a test. **Do not simplify it before you know which component it is for.**

* **Unit**: 10 mil everywhere, even for what was drawn in mm. Always use `units.to_position` for the positions and `units.to_size` for the sizes, that remove the error of the conversion. `to_mm` is only for the intermediate calculations.
* **Y axis**: down in EasyEDA and in the footprints of KiCad, up in its symbols and in the 3D models.
* **Rotation**: the pads turn counterclockwise, as in KiCad, but the texts of the symbols turn clockwise. A positive angle of a SVG arc is clockwise too.
* **Shapes**: texts with fields that are separated by `~`, and by `^^` between the parts of a pin. Some fields are empty, and the last ones can be missing. The `FIELDS` tables of the two `drawing.py` give the index of each one.
* **Layers**: the mapping is in `footprint/layers.py`. The edge of the board (layer 10) goes on `Dwgs.User` and not on `Edge.Cuts`, where its open lines would make a malformed outline. Only the holes inside the board (`npth`) are on `Edge.Cuts`. Nothing unknown goes on a layer that is manufactured.
* **Courtyard**: EasyEDA has none. It is made from the pads, the body (layer 99) and the leads, with the clearances of the [KLC](https://klc.kicad.org/footprint/f5/f5.3/). The kind of component is guessed from the name of the footprint.
* **3D models**: the STEP model can have another origin, other dimensions or another orientation than the OBJ one that EasyEDA displays, and `c_origin` can be far away from the footprint. The position is found from the real dimensions of the two models.
* **Symbols**: the rotation of a pin, the reference prefix and the origin can be wrong. See `get_pin_line`, `get_reference_prefix` and `get_symbol_origin`.

To see the raw data of a component:

```bash
uv run python -c "
from easylib2kicad.easyeda import download
symbols, footprint = download.get_component_uuids('C20526')
for uuid in (*symbols, footprint):
    print(*download.get_component(uuid)['dataStr']['shape'], sep='\n')"
```

## What must not break

### Generated files

* The files are in the formats of KiCad 6 (`FORMAT_VERSION`), that KiCad 10 opens. KiCad 9 and earlier are not supported: no workaround for them.
* A symbol library is a folder `.kicad_symdir`, with one file for each symbol. There is no option to put several symbols in one file.
* The 3D models are only STEP files. The WRL format was removed on purpose.
* A symbol file can have other symbols that the user added: `update_file` only replaces the one that is created.
* `LCSC` has the part number, and `MPN` the one of the manufacturer: they are used for the bill of materials, and `easylib2kicad update` needs the first one. The tags of a footprint also have the part number, for the same reason.

### `easylib2kicad update`

This command modifies the libraries of the users, that their schematics and their boards need:

* The names of the symbols, their field `Footprint` and the names of the files of the footprints **never change**. The new 3D models go in the folder of the old ones, and the links keep the same variables. The only exceptions are the folders of KiCad itself, and the ones that are not found.
* The own fields of the user, the settings of the later versions of KiCad, the ends of the lines and the bytes that are not in UTF-8 are kept. Only the parts of the files that are updated are written again: `sexpr.parse` gives the positions and `sexpr.replace` changes the text there. Never build a whole file again from what was read.
* `--exclude` protects the symbols, and also their footprints and their 3D models, even when another symbol uses them too.
* Nothing is written before the end of the downloads, then the files that are replaced are saved in a zip file. Ctrl+C during the downloads modifies nothing, and a component that fails keeps its old files.
* When something is not sure (no footprint, several ones, wrong name after `--exclude`), do nothing and say it.

### Command line

* Each option is `--long-name`, with dashes, and without other spelling.
* The table of the README, the help and the default values of `Options` have to say the same thing.
* `update` is a subcommand on purpose: a second command `easylib2kicad-...` would break the Tab completion of the first one.

## Tests

* The folders of `test/` are the ones of `easylib2kicad/`, plus `integration/`.
* The unit tests never use the network. The fixture `easyeda` replaces it by `FakeEasyEDA` (`test/fake_easyeda.py`), and `add_part(1)` adds all the files of the component `C1`.
* `test/footprint/shapes.py`, `test/symbol/shapes.py`, `test/model3d/models.py` and `test/update/libraries.py` make the shapes, the models and the libraries of the tests. Use them instead of long texts copied from EasyEDA.
* The integration tests create the components of `test/integration/component_cases.py`, and check them with the KLC scripts. When a component shows a new kind of problem, add it there with a comment, and add a unit test with a small shape.

The best check of a refactoring is that the files do not change. Create the same components before and after, and compare them:

```bash
uv run easylib2kicad C2040 C20526 C10418 C1019217 C157716 --dir ../before    # on master
uv run easylib2kicad C2040 C20526 C10418 C1019217 C157716 --dir ../after     # with the change
diff -r ../before ../after
```

Only some descriptions of the symbols can be different, as the two sites do not always word them the same way. When a change is meant to modify the files, look at all the differences, and open some of the files with KiCad 10. Without its window, `kicad-cli fp export svg` and `kicad-cli sym export svg` draw them.

## Style

* Simple and short English in the comments, the docstrings and the messages, that people who are not native speakers can read. The colons have a space before them in the comments and the docstrings.
* A comment says why, with the part number of a component that needs the code. The unit of a constant is in its comment.
* Each module has a docstring. The names of the functions that are only used in their module start with `_`.
* Functions by default, dataclasses for what has fields, and other classes only for what has a state. The type hints are only on the fields of the dataclasses, with `from __future__ import annotations` for Python 3.8.
* The numbers and the lists of values are constants at the beginning of the module.
* `logging` for the messages about a component. `print` is only for the progress of `easylib2kicad update`.
* Always give `encoding="utf-8"` to open a text file, and `newline` to write one: Windows has other default values.
* ruff formats the code, with lines of 88 characters.

## Common changes

| Change | Where |
|---|---|
| New kind of shape | `FIELDS` and the `draw_functions` of the `drawing.py` of the footprints or of the symbols |
| New layer of EasyEDA | `LAYERS` in `footprint/layers.py` |
| Clearance of a kind of component | `KIND_CLEARANCES` in `footprint/courtyard.py` |
| Wrong reference prefix | `PACKAGE_PREFIXES` in `symbol/reference.py` |
| New field of the symbols | `fields` and `HIDDEN_FIELDS` in `symbol/create.py` |
| New file to download | a function for its address and `_is_expected` in `easyeda/download.py`, then `start_downloads` in `converter.py`, and `FakeEasyEDA` |
| New option | `Options`, `cli.py`, the table of the README, and `test_all_options` |
| EasyEDA changed an address | the constants at the beginning of `easyeda/download.py` |

## Commits and releases

* The branch is `master`. The title of a commit is a short sentence in the imperative ("Download from the fastest site"), and its text says why.
* `master` can be pushed without publishing anything. A release is only made when the owner asks for it:
  1. Change the version in `pyproject.toml` **and** in `uv.lock`, in a commit "Version x.y.z".
  2. Push `master`, and wait until the workflow `tests.yml` passes.
  3. Create the annotated tag `vx.y.z` on this commit, and push it. `publish-pypi.yml` checks that it is the version of `pyproject.toml`, runs the unit tests, publishes on PyPI, then creates the GitHub release. Do not create the release by hand.
  4. Install the new version from PyPI in a new environment, and create a component with it.
* PyPI trusts the names of the file `publish-pypi.yml` and of its environment `pypi`: do not rename them.
