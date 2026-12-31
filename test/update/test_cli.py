"""
Unit tests for the command line of `easylib2kicad update`.
"""

import logging
import os

import pytest

from easylib2kicad.cli import main
from easylib2kicad.update import cli
from easylib2kicad.update.libraries import LibraryNotFoundError


@pytest.fixture
def folders(tmp_path, monkeypatch):
    """Options with folders that exist"""
    monkeypatch.chdir(tmp_path)
    for name in ("sym", "fp"):
        (tmp_path / name).mkdir()
    return ["update", "--symbol-dir", "sym", "--footprint-dir", "fp"]


@pytest.fixture
def set_result(monkeypatch):
    """Replace the update. Its arguments are added to the returned list"""
    calls = []

    def set_result(result):
        def update_libraries(*arguments):
            calls.append(arguments)
            logging.warning("ΩΩ")
            if isinstance(result, BaseException):
                raise result
            return result

        monkeypatch.setattr(cli, "update_libraries", update_libraries)
        return calls

    return set_result


def test_options(folders, set_result, tmp_path, capsys):
    calls = set_result([])
    main(folders)
    main([*folders, "--exclude", "a", "b c", "--exclude", "d", "--dry-run"])

    paths = tmp_path / "sym", tmp_path / "fp"
    assert calls == [(*paths, [], False), (*paths, ["a", "b c", "d"], True)]
    assert capsys.readouterr().out == "    WARNING ΩΩ\n" * 2


@pytest.mark.parametrize(
    "arguments, error",
    [
        ([], "--symbol-dir, --footprint-dir"),
        (["--symbol-dir", "x", "--footprint-dir", "fp"], "x does not exist"),
        (["--symbol-dir", "sym", "--footprint-dir", "x"], "x is not a folder"),
    ],
)
def test_wrong_arguments(folders, set_result, capsys, arguments, error):
    calls = set_result([])
    with pytest.raises(SystemExit) as status:
        main(["update", *arguments])

    assert status.value.code == 2 and not calls
    assert error in capsys.readouterr().err


def test_wrong_excluded_library(folders, set_result, capsys):
    set_result(LibraryNotFoundError("no library of symbols in x"))
    with pytest.raises(SystemExit) as status:
        main(folders)

    assert status.value.code == 2
    assert "--exclude: no library of symbols in x" in capsys.readouterr().err


def test_failures(folders, set_result, capsys):
    set_result(["C1", "C2"])
    with pytest.raises(SystemExit) as status:
        main(folders)

    assert status.value.code == 1
    assert "2 components are not updated: C1, C2" in capsys.readouterr().out


def test_interruption(folders, set_result, monkeypatch, capsys):
    def stop(status):
        raise SystemExit(status)

    set_result(KeyboardInterrupt())
    monkeypatch.setattr(os, "_exit", stop)
    with pytest.raises(SystemExit) as status:
        main(folders)

    assert status.value.code == 130
    assert capsys.readouterr().out.endswith("interrupted\n")


def test_help(capsys):
    with pytest.raises(SystemExit) as status:
        main(["update", "--help"])

    assert not status.value.code
    assert capsys.readouterr().out.startswith("usage: easylib2kicad update [-h]")
