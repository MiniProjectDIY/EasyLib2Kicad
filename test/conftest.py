import logging
from weakref import WeakValueDictionary

import pytest

from easylib2kicad.easyeda import download

from .fake_easyeda import FakeEasyEDA


@pytest.fixture(autouse=True)
def restore_logging():
    """The command replaces the handlers of the messages"""
    root = logging.getLogger()
    handlers, level = root.handlers[:], root.level
    yield
    for handler in root.handlers:
        if isinstance(handler, logging.FileHandler):
            handler.close()
    root.handlers, root.level = handlers, level


@pytest.fixture
def new_downloads(monkeypatch):
    """
    Forget the other downloads, do not wait between the attempts, and use EasyEDA first
    """
    monkeypatch.setattr(download, "RETRY_DELAY", 0)
    monkeypatch.setattr(download, "_unreachable", set())
    monkeypatch.setattr(download, "_fastest", dict.fromkeys(download.MIRRORS))
    # An error can be kept until the next garbage collection
    monkeypatch.setattr(download, "_started", WeakValueDictionary())


@pytest.fixture
def easyeda(monkeypatch, new_downloads):
    """Fake EasyEDA, that has no file"""
    easyeda = FakeEasyEDA()
    monkeypatch.setattr(download, "_request", easyeda.request)
    return easyeda
