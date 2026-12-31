"""
Downloads from EasyEDA.

Nearly all the time needed to create a component is spent waiting for EasyEDA. `start`
downloads a file in the background, and `get` returns its content : it waits for the
end of the download, or does it if it was not started.

The files are on two sites, EasyEDA and LCEDA. Which one is the fastest depends on the
country, so the first files are downloaded from both. The other site is used when the
fastest one does not give a file, or does not have a component.

EasyEDA does not document these addresses, and changed some of them in the past. So the
content of the files is checked.
"""

import json
import logging
import queue
import re
import threading
import time
from importlib.metadata import version
from weakref import WeakValueDictionary

import requests

REPOSITORY = "https://github.com/MiniProjectDIY/EasyLib2Kicad"
USER_AGENT = f"easylib2kicad/{version('easylib2kicad')} ({REPOSITORY})"
# Seconds to connect, and seconds without receiving anything
TIMEOUT = (10, 20)
# EasyEDA sometimes stops answering on a connection, but answers to a new one
ATTEMPTS = 3
RETRY_DELAY = 1
RETRY_STATUS = (429, 500, 502, 503, 504)

API = "https://easyeda.com/api"
MODULES = "https://modules.easyeda.com"
# LCEDA is the Chinese version of EasyEDA : it has the same components and 3D models
MIRRORS = {API: "https://lceda.cn/api", MODULES: "https://modules.lceda.cn"}
# EasyEDA does not give the folders of the STEP and OBJ models with the components :
# they are constants in the script of its 3D viewer, smt-gl-engine.js
STEP_MODELS = f"{MODULES}/qAxj6KHrDKw4blvCG8QJPs7Y"
OBJ_MODELS = f"{MODULES}/3dmodel"

# `docType` of the parts of a component. When it has several units, its symbol is
# followed by the ones of the units.
SYMBOL, FOOTPRINT, SYMBOL_UNIT = "2", "4", "6"

# The downloads in the background, as long as something else keeps a reference to them
_started = WeakValueDictionary()
_lock = threading.Lock()
_local = threading.local()
# The sites that did not answer are the last ones to be used for the next files
_unreachable = set()
# {API or MODULES: fastest site, or None if no one gave the first file}
_fastest = {}
_comparison = threading.Lock()


class DownloadError(Exception):
    """EasyEDA does not answer, or does not give what is expected"""


def product_url(part_number):
    return f"{API}/products/{part_number}/svgs"


def component_url(uuid):
    """URL of the data of a footprint or of a symbol"""
    return f"{API}/components/{uuid}"


def obj_model_url(uuid):
    return f"{OBJ_MODELS}/{uuid}"


def step_model_url(uuid):
    return f"{STEP_MODELS}/{uuid}"


def get(url):
    """Return the content (bytes) of the file. Raise DownloadError if it fails"""
    with _lock:
        future = _started.get(url)
    return _download(url) if future is None else future.result()


def get_component_uuids(part_number):
    """
    Return the uuids of the symbol of a component, followed by the ones of its units if
    there are several, and the uuid of its footprint, or None if it has no footprint
    """
    url = product_url(part_number)
    data = json.loads(get(url))
    if not data.get("success"):
        raise DownloadError(
            "EasyEDA does not have this component, or its symbol is not drawn yet. "
            "Check the part number"
        )

    parts = [
        (str(part.get("docType")), part["component_uuid"])
        for part in data.get("result") or []
    ]
    symbols = [uuid for kind, uuid in parts if kind in (SYMBOL, SYMBOL_UNIT)]
    footprint = next((uuid for kind, uuid in parts if kind == FOOTPRINT), None)
    if not symbols and not footprint:
        raise DownloadError(f"no symbol and no footprint in {url}")
    return symbols, footprint


def get_component(uuid):
    """Return the data of a footprint or of a symbol"""
    url = component_url(uuid)
    data = json.loads(get(url))
    if not data.get("result"):
        # There is no HTTP error, but {"success": false, "message": "..."}
        raise DownloadError(f"{data.get('message')} for {url}")
    if "dataStr" not in data["result"]:
        raise DownloadError(f"no drawing in {url}")
    return data["result"]


def start(pool, url):
    """
    Download the file in a thread of the pool, for the next calls of `get`.

    The content is forgotten with the returned Future, so it has to be kept.
    """
    with _lock:
        future = _started.get(url)
        if future is None:
            future = _started[url] = pool.submit(_download, url)
    return future


def _download(url):
    content = _compare_sites(url)
    if content is not None:
        return content

    errors = []
    missing = None
    for address in _get_addresses(url):
        if missing and _get_site(address) in _unreachable:
            break
        if errors:
            logging.warning(f"{errors[-1]}, trying {_get_site(address)}")
        try:
            content = _download_from(address)
        except DownloadError as e:
            errors.append(str(e))
            continue
        if not _is_missing(address, content):
            return content
        # A few components are only on one of the sites
        missing = missing or content

    if missing:
        return missing
    raise DownloadError(", ".join(errors))


def _compare_sites(url):
    """
    Download the first file of each kind from the two sites at the same time. The site
    that gives it first is then the first one to be used.

    Return the content of the file, or None if the sites are already compared, or if
    they do not have the file.
    """
    kind = _get_kind(url)
    if kind is None or kind in _fastest:
        return None
    # The other threads wait to know which site to use
    with _comparison:
        if kind in _fastest:
            return None
        answers = queue.SimpleQueue()
        addresses = _get_addresses(url)
        for address in addresses:
            # As a daemon, the slowest one does not delay the end of the program
            threading.Thread(
                target=lambda address=address: answers.put(
                    (_get_site(address), _try_once(address))
                ),
                daemon=True,
            ).start()
        for _ in addresses:
            site, content = answers.get()
            if content is not None:
                logging.debug(f"{site} is the fastest site")
                _fastest[kind] = site
                return None if _is_missing(url, content) else content
        _fastest[kind] = None
    return None


def _try_once(url):
    """Return the content of a file, or None if there is any error"""
    try:
        response = _request(url)
    except requests.RequestException:
        return None
    is_ok = response.status_code == requests.codes.ok
    return response.content if is_ok and _is_expected(url, response.content) else None


def _get_addresses(url):
    """Return the address of the file on each site, in the order they have to be used"""
    addresses = [url]
    kind = _get_kind(url)
    if kind:
        addresses.append(url.replace(kind, MIRRORS[kind], 1))

    def get_priority(address):
        site = _get_site(address)
        return site in _unreachable, site not in _fastest.values()

    return sorted(addresses, key=get_priority)


def _get_kind(url):
    """Return API or MODULES, or None if the file is not on two sites"""
    return next((site for site in MIRRORS if url.startswith(f"{site}/")), None)


def _get_site(url):
    return "/".join(url.split("/")[:3])


def _is_expected(url, content):
    """
    Return if this is the kind of file of this address. It can be a web page instead,
    e.g. if the address changed, and EasyEDA does not always give an error code then.
    """
    folder = url.rsplit("/", 1)[0]
    if folder.endswith(STEP_MODELS[len(MODULES) :]):
        return content.lstrip().startswith(b"ISO-10303-21")
    if folder.endswith(OBJ_MODELS[len(MODULES) :]):
        return re.search(rb"^v ", content, re.MULTILINE) is not None
    if "/api/" in url:
        try:
            return isinstance(json.loads(content), dict)
        except ValueError:
            return False
    return True


def _is_missing(url, content):
    """Return if the site answers that it does not have the component"""
    return "/api/" in url and json.loads(content).get("success") is False


def _download_from(url):
    for attempt in range(1, ATTEMPTS + 1):
        try:
            response = _request(url)
        except requests.RequestException as e:
            error = f"{type(e).__name__} for {url}"
            if attempt == ATTEMPTS:
                _unreachable.add(_get_site(url))
        else:
            if response.status_code == requests.codes.ok:
                if _is_expected(url, response.content):
                    return response.content
                error = f"unexpected content for {url}"
                break
            error = f"error code {response.status_code} for {url}"
            if response.status_code not in RETRY_STATUS:
                break

        if attempt < ATTEMPTS:
            logging.warning(f"{error}, new attempt")
            time.sleep(RETRY_DELAY * attempt)

    raise DownloadError(error)


def _request(url):
    # a session keeps its connections open, but can not be shared between threads
    if not hasattr(_local, "session"):
        _local.session = requests.Session()
        _local.session.headers["User-Agent"] = USER_AGENT
    return _local.session.get(url, timeout=TIMEOUT)
