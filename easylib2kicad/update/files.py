"""
Reading of the files of the libraries, and replacement once everything is ready.
"""

import shutil
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

FILES_READ_AT_THE_SAME_TIME = 8


def find_files(path, suffix):
    """Return the files of a folder and of its subfolders, or the file itself"""
    return [path] if path.is_file() else sorted(path.rglob(f"*{suffix}"))


def read(path):
    # Without newline="", Python would change the ends of the lines. The bytes that are
    # not in UTF-8 are kept as they are.
    with open(path, encoding="utf-8", errors="surrogateescape", newline="") as f:
        return f.read()


def read_all(paths):
    """Return the texts of several files"""
    with ThreadPoolExecutor(FILES_READ_AT_THE_SAME_TIME) as pool:
        return list(pool.map(read, paths))


class Changes:
    """
    Files to replace or to add in the libraries.

    folder : temporary folder for the new files, until `apply`
    """

    def __init__(self, folder):
        self._folder = folder
        self._files = {}  # {path in the libraries: new file}

    def add_text(self, path, text):
        file = self._folder / f"{len(self._files)}{path.suffix}"
        with open(
            file, "w", encoding="utf-8", errors="surrogateescape", newline=""
        ) as f:
            f.write(text)
        self.add_file(path, file)

    def add_file(self, path, file):
        """Add a file, if it is not the same one in the libraries"""
        if not path.is_file() or path.read_bytes() != file.read_bytes():
            self._files[path] = file

    def apply(self):
        """
        Write the files, once the ones that they replace are saved.

        Return the number of files that are replaced, and added.
        """
        replaced = [path for path in self._files if path.exists()]
        if replaced:
            print(f"previous files saved in {_save(replaced)}")
        for path, file in self._files.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, path)
        return len(replaced), len(self._files) - len(replaced)


def _save(paths):
    """Save the files in a new zip file, in the current folder, and return its name"""
    name = f"kicad_library_backup_{datetime.now():%Y%m%d_%H%M%S_%f}.zip"
    with zipfile.ZipFile(name, "x", zipfile.ZIP_DEFLATED) as backup:
        for path in paths:
            # The whole path, without the ":" of Windows
            backup.write(path, path.as_posix().replace(":", ""))
    return name
