"""
Fake EasyEDA, for the tests that do not need the network.
"""

import json
import threading
import time
from types import SimpleNamespace

from easylib2kicad.easyeda import download

STEP_MODEL = b"ISO-10303-21;"
OBJ_MODEL = b"v 0 0 0"


def make_component(title, *shapes, origin=(0, 0), attributes=None, **data):
    """Return the data of a symbol or of a footprint"""
    head = {"x": origin[0], "y": origin[1], "c_para": attributes}
    return {"title": title, "dataStr": {"head": head, "shape": shapes}, **data}


def make_model(uuid, origin="0,0", rotation="0,0,0", z="0", outline=()):
    """Return the shape of the 3D model of a footprint"""
    attributes = {"uuid": uuid, "c_origin": origin, "c_rotation": rotation, "z": z}
    nodes = [{"attrs": {"points": points}} for points in outline]
    return f"SVGNODE~{json.dumps({'attrs': attributes, 'childNodes': nodes})}"


class FakeEasyEDA:
    def __init__(self):
        self.files = {}  # content of the files, from their path on the sites
        self.broken = set()  # sites and addresses that only give errors
        self.delay = 0  # duration of a request, in seconds
        self.urls = []  # the requested ones
        self.max_requests = 0  # highest number of requests at the same time
        self._requests = 0
        self._lock = threading.Lock()

    def add(self, url, content):
        """Add a file, for EasyEDA and its mirror. The dicts are converted to JSON"""
        if isinstance(content, dict):
            content = json.dumps(content).encode()
        self.files[_get_path(url)] = content

    def add_product(self, part_number, **types):
        """Add the list of the parts of a component, {uuid: type}"""
        parts = [{"component_uuid": k, "docType": v} for k, v in types.items()]
        url = download.product_url(part_number)
        self.add(url, {"success": True, "result": parts})

    def add_component(self, uuid, data):
        """Add a symbol or a footprint"""
        self.add(download.component_url(uuid), {"result": data})

    def add_part(self, number):
        """Add all the files of C1, that has the symbol S1, the footprint F1..."""
        symbol, footprint, model = f"S{number}", f"F{number}", f"M{number}"
        self.add_product(f"C{number}", **{symbol: 2, footprint: 4})
        self.add_component(symbol, make_component(symbol))
        pad = "PAD~RECT~0~0~4~8~1~~1~0~~0~gge2~0~~Y~0~0~0.2~0,0"
        shapes = [pad, make_model(model, outline=["0 0 1 1"])]
        self.add_component(footprint, make_component(footprint, *shapes))
        self.add(download.step_model_url(model), STEP_MODEL)
        self.add(download.obj_model_url(model), OBJ_MODEL)

    def request(self, url):
        """Replace the function that sends the requests"""
        with self._lock:
            self.urls.append(url)
            self._requests += 1
            self.max_requests = max(self.max_requests, self._requests)
        time.sleep(self.delay)
        with self._lock:
            self._requests -= 1

        site = url.split("/")[2]
        if url in self.broken or site in self.broken:
            return SimpleNamespace(status_code=500, content=b"")
        if _get_path(url) not in self.files:
            return SimpleNamespace(status_code=404, content=b"")
        return SimpleNamespace(status_code=200, content=self.files[_get_path(url)])


def _get_path(url):
    return url.split("/", 3)[3]
