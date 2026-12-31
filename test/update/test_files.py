import zipfile

import pytest

from easylib2kicad.update.files import Changes, read


@pytest.fixture
def changes(tmp_path, monkeypatch):
    (tmp_path / "new").mkdir()
    monkeypatch.chdir(tmp_path)
    return Changes(tmp_path / "new")


def test_previous_files_are_saved(changes, tmp_path):
    old, same, added = (tmp_path / "lib" / name for name in ("old", "same", "a/added"))
    old.parent.mkdir()
    old.write_text("before")
    same.write_text("same")
    for path, text in ((old, "after"), (same, "same"), (added, "new")):
        changes.add_text(path, text)
    assert old.read_text() == "before" and not added.exists()

    assert changes.apply() == (1, 1)
    assert [path.read_text() for path in (old, same, added)] == ["after", "same", "new"]
    (backup,) = tmp_path.glob("kicad_library_backup_*.zip")
    with zipfile.ZipFile(backup) as file:
        (name,) = file.namelist()
        assert name.endswith("lib/old") and ":" not in name
        assert file.read(name) == b"before"


def test_nothing_to_change(changes, tmp_path):
    (tmp_path / "file").write_text("same")
    changes.add_text(tmp_path / "file", "same")

    assert changes.apply() == (0, 0)
    assert not list(tmp_path.glob("*.zip"))


def test_the_bytes_are_kept(changes, tmp_path):
    """The ends of the lines of Windows, and the characters that are not in UTF-8"""
    content = "电阻\r\n".encode() + "电阻\r\n".encode("gbk")
    (tmp_path / "file").write_bytes(content)
    changes.add_text(tmp_path / "copy", read(tmp_path / "file"))
    changes.apply()

    assert (tmp_path / "copy").read_bytes() == content
