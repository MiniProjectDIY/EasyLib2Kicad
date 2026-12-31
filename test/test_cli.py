"""
Unit tests for the command line.
"""

import logging
import os
import re
import runpy
import sys
from importlib.metadata import version

import pytest

from easylib2kicad import cli
from easylib2kicad.options import Options


@pytest.fixture
def created(monkeypatch):
    """List of the (part numbers, options) that the command creates"""
    calls = []

    def create_components(*arguments):
        calls.append(arguments)
        return []

    monkeypatch.setattr(cli, "create_components", create_components)
    return calls


def test_default_options(created):
    cli.main(["C1", "C2"])

    assert created == [(["C1", "C2"], Options())]


def test_all_options(created):
    arguments = (
        "C1 --dir out --no-footprint --no-symbol --symbol-dir syms "
        "--footprint-dir sub/fp --models --model-dir 3d "
        "--model-path $X/a --skip-existing --logging-level ERROR"
    )
    cli.main(arguments.split())

    assert created[0][1] == Options(
        output_dir="out",
        footprint_dir=os.path.join("sub", "fp.pretty"),
        symbol_dir="syms.kicad_symdir",
        model_dir="3d",
        model_path="$X/a",
        with_footprint=False,
        with_symbol=False,
        with_models=False,
        skip_existing=True,
    )


@pytest.mark.parametrize(
    "option, suffix", [("symbol", ".kicad_symdir"), ("footprint", ".pretty")]
)
def test_suffix_of_the_libraries(created, option, suffix):
    # The first one is e.g. completed by the shell
    for value in ("a.b/", "a.b", f"a.b{suffix}", f"a.b{suffix}/"):
        cli.main(["C1", f"--{option}-dir", value])

    folders = {getattr(options, f"{option}_dir") for _, options in created}
    assert folders == {f"a.b{suffix}"}


@pytest.mark.parametrize("value", ["", ".", "..", "a/..", "/", ".pretty"])
def test_library_without_name(created, capsys, value):
    with pytest.raises(SystemExit) as error:
        cli.main(["C1", "--footprint-dir", value])

    assert error.value.code == 2
    assert f"--footprint-dir: {value!r} has no folder name" in capsys.readouterr().err
    assert not created


def test_update_is_only_a_command_at_the_beginning(created, monkeypatch):
    updated = []
    monkeypatch.setattr(cli, "update", updated.append)
    cli.main(["update", "--dry-run", "C1"])
    assert updated == [["--dry-run", "C1"]] and not created

    cli.main(["C1", "--dir", "update"])
    assert len(updated) == 1 and created[0][1].output_dir == "update"


@pytest.mark.parametrize("arguments", [["--help"], []])
def test_the_help_shows_the_two_commands(capsys, arguments):
    with pytest.raises(SystemExit):
        cli.main(arguments)

    output = "".join(capsys.readouterr())
    assert "usage: easylib2kicad part_number" in output
    assert "\n       easylib2kicad update --symbol-dir" in output


def test_step_models(created):
    cli.main(["C1", "--models", "STEP"])

    assert created[0][1].with_models


@pytest.mark.parametrize(
    "arguments",
    [
        [],
        ["C1", "--models", "WRL"],
        ["C1", "--logging-level", "X"],
        # All the options have the same style
        ["C1", "-dir", "out"],
        ["C1", "--no_symbol"],
        # There is one file for each symbol
        ["C1", "--symbol-lib", "lib"],
    ],
)
def test_wrong_arguments(created, arguments):
    with pytest.raises(SystemExit) as error:
        cli.main(arguments)

    assert error.value.code == 2
    assert not created


def test_version(capsys, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["easylib2kicad", "--version"])
    with pytest.raises(SystemExit) as error:
        runpy.run_module("easylib2kicad", run_name="__main__")

    assert not error.value.code
    assert capsys.readouterr().out == f"easylib2kicad {version('easylib2kicad')}\n"


def test_failures(monkeypatch, capsys):
    monkeypatch.setattr(cli, "create_components", lambda *_: ["C1", "C3"])
    with pytest.raises(SystemExit) as error:
        cli.main(["C1", "C2", "C3"])

    assert error.value.code == 1
    (line,) = capsys.readouterr().out.splitlines()
    assert re.fullmatch(
        r"\d{4}-\d\d-\d\d .* - ERROR - 2 of 3 components are not created: C1, C3", line
    )


def test_interruption(monkeypatch, capsys):
    def interrupt(*arguments):
        raise KeyboardInterrupt

    def stop(status):
        statuses.append(status)
        raise SystemExit

    statuses = []
    monkeypatch.setattr(cli, "create_components", interrupt)
    monkeypatch.setattr(os, "_exit", stop)
    with pytest.raises(SystemExit):
        cli.main(["C1", "C2"])

    assert statuses == [130]
    assert capsys.readouterr().out.endswith("ERROR - interrupted\n")


def test_log_file(created, monkeypatch, capsys, tmp_path):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "easylib2kicad.log").write_text("before\n", encoding="utf-8")

    cli.main(["C1", "--log-file", "--logging-level", "DEBUG"])
    logging.debug("details")
    logging.info("10kΩ")

    output = capsys.readouterr().out
    assert "10kΩ" in output and "details" not in output
    content = (tmp_path / "easylib2kicad.log").read_text(encoding="utf-8")
    assert content.startswith("before\n")
    assert "INFO - 10kΩ" in content and "DEBUG - details" in content


def test_no_log_file(created, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    cli.main(["C1"])

    assert list(tmp_path.iterdir()) == []
