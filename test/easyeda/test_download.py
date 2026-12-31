"""
Unit tests for the downloads : timeouts, new attempts, downloads in the background, and
choice of the site.

They use a local server that does not always answer, or a list of answers.
"""

import gc
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import pytest
import requests

from easylib2kicad.easyeda import download

from ..fake_easyeda import OBJ_MODEL, STEP_MODEL

pytestmark = pytest.mark.usefixtures("new_downloads")

WEB_PAGE = b"<html>Not found</html>"
NO_COMPONENT = b'{"success": false, "code": 404, "message": "Not found"}'


@pytest.fixture
def server(monkeypatch):
    """Server that gives the next answer of `answers` to each request"""
    monkeypatch.setattr(download, "TIMEOUT", (1, 0.2))
    stop = threading.Event()
    answers = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            answer = answers[server.requests]
            server.requests += 1
            if answer == "silent":
                stop.wait(5)
                return
            self.send_response(200 if isinstance(answer, str) else answer)
            self.send_header("Content-Length", "4")
            self.end_headers()
            if answer == "incomplete":
                self.wfile.write(b"da")
                self.wfile.flush()
                stop.wait(5)
            else:
                self.wfile.write(b"data")

        def log_message(self, *args):
            pass

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, args=(0.01,), daemon=True).start()
    server = SimpleNamespace(
        url=f"http://127.0.0.1:{httpd.server_port}/", answers=answers, requests=0
    )
    yield server
    stop.set()
    httpd.shutdown()
    httpd.server_close()


class TestGet:
    @pytest.mark.parametrize(
        "answers",
        [
            ["ok"],
            ["silent", "ok"],
            ["incomplete", "ok"],
            [503, 429, "ok"],
        ],
    )
    def test_new_attempts(self, server, answers):
        server.answers += answers

        assert download.get(server.url) == b"data"
        assert server.requests == len(answers)

    @pytest.mark.parametrize("answer", ["silent", "incomplete", 500])
    def test_it_does_not_wait_forever(self, server, answer):
        server.answers += [answer] * 10

        begin = time.monotonic()
        with pytest.raises(download.DownloadError, match=server.url):
            download.get(server.url)

        assert time.monotonic() - begin < 3
        assert server.requests == download.ATTEMPTS

    def test_missing_file(self, server):
        server.answers += [404, "ok"]

        with pytest.raises(download.DownloadError, match="404"):
            download.get(server.url)
        assert server.requests == 1

    def test_download_in_the_background(self, server):
        server.answers += ["ok"] * 3

        with ThreadPoolExecutor(2) as pool:
            futures = [download.start(pool, server.url) for _ in range(2)]
        assert download.get(server.url) == b"data"
        assert download.get(server.url) == b"data"
        assert server.requests == 1

        # nothing is kept once the component is created
        del futures
        gc.collect()
        download.get(server.url)
        assert server.requests == 2


@pytest.fixture
def requested(monkeypatch):
    """
    Give the next answer of `answers` to each request : an error code, an exception or
    a content. The requested addresses are added to `urls`.
    """
    requested = SimpleNamespace(answers=[], urls=[])

    def request(url):
        requested.urls.append(url)
        answer = requested.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, int):
            return SimpleNamespace(status_code=answer, content=b"")
        return SimpleNamespace(status_code=200, content=answer)

    monkeypatch.setattr(download, "_request", request)
    return requested


class TestMirror:
    COMPONENT = "https://easyeda.com/api/components/S1"
    MIRROR = "https://lceda.cn/api/components/S1"
    TIMEOUTS = [requests.Timeout()] * download.ATTEMPTS

    def test_it_is_not_used_when_easyeda_answers(self, requested):
        requested.answers += [503, b"{}"]
        assert download.get(self.COMPONENT) == b"{}"
        assert requested.urls == [self.COMPONENT] * 2

    @pytest.mark.parametrize(
        "url, mirror, content",
        [
            (
                download.product_url("C1"),
                "https://lceda.cn/api/products/C1/svgs",
                b"{}",
            ),
            (download.component_url("S1"), MIRROR, b"{}"),
            (
                download.obj_model_url("M1"),
                "https://modules.lceda.cn/3dmodel/M1",
                OBJ_MODEL,
            ),
            (
                download.step_model_url("M1"),
                "https://modules.lceda.cn/qAxj6KHrDKw4blvCG8QJPs7Y/M1",
                STEP_MODEL,
            ),
        ],
    )
    @pytest.mark.parametrize("answer", [403, 404, WEB_PAGE, b""])
    def test_it_is_used_at_once_when_easyeda_does_not_give_the_file(
        self, requested, url, mirror, content, answer
    ):
        requested.answers += [answer, content]
        assert download.get(url) == content
        assert requested.urls == [url, mirror]

    def test_it_is_used_after_all_the_attempts(self, requested, caplog):
        requested.answers += [500, 503, 429, b"{}"]
        assert download.get(self.COMPONENT) == b"{}"
        assert requested.urls == [self.COMPONENT] * 3 + [self.MIRROR]
        assert "trying https://lceda.cn" in caplog.text

    def test_a_site_that_does_not_answer_is_not_used_first_anymore(self, requested):
        requested.answers += [*self.TIMEOUTS, b"{}", b"{}"]
        download.get(self.COMPONENT)
        download.get(self.COMPONENT)
        assert requested.urls[-2:] == [self.MIRROR] * 2

    def test_easyeda_is_used_first_when_no_site_answers(self, requested):
        """e.g. when the network is not available for some time"""
        requested.answers += [*self.TIMEOUTS, *self.TIMEOUTS, b"{}"]
        with pytest.raises(download.DownloadError) as error:
            download.get(self.COMPONENT)
        assert self.COMPONENT in str(error.value) and self.MIRROR in str(error.value)

        assert download.get(self.COMPONENT) == b"{}"
        assert requested.urls[-1] == self.COMPONENT

    def test_unexpected_content(self, requested):
        requested.answers += [WEB_PAGE] * 2
        with pytest.raises(download.DownloadError, match="unexpected content"):
            download.get(download.step_model_url("M1"))

    def test_component_that_easyeda_does_not_have(self, requested):
        requested.answers += [NO_COMPONENT, b'{"result": {"dataStr": {}}}']
        assert download.get_component("S1") == {"dataStr": {}}
        assert requested.urls == [self.COMPONENT, self.MIRROR]

    @pytest.mark.parametrize("answer", [NO_COMPONENT, 404, *TIMEOUTS[:1]])
    def test_component_that_no_site_has(self, requested, answer):
        requested.answers += [NO_COMPONENT, *[answer] * download.ATTEMPTS]
        with pytest.raises(download.DownloadError, match="Not found"):
            download.get_component("S1")

    def test_a_site_that_does_not_answer_is_not_asked_for_a_missing_component(
        self, requested
    ):
        requested.answers += [*self.TIMEOUTS, NO_COMPONENT, NO_COMPONENT]
        for _ in range(2):
            with pytest.raises(download.DownloadError, match="Not found"):
                download.get_component("S1")
        assert requested.urls[-2:] == [self.MIRROR] * 2


@pytest.fixture
def sites(monkeypatch):
    """
    EasyEDA and LCEDA, that are not compared yet. `answers` contains the ones of each
    site, and `delays` their duration in seconds. The requested sites are added to
    `requested`.
    """
    sites = SimpleNamespace(answers={}, delays={}, requested=[])

    def request(url):
        site = url.split("/")[2]
        sites.requested.append(site)
        time.sleep(sites.delays.get(site, 0))
        answer = sites.answers.get(site, b"{}" if "/api/" in url else STEP_MODEL)
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, int):
            return SimpleNamespace(status_code=answer, content=b"")
        return SimpleNamespace(status_code=200, content=answer)

    monkeypatch.setattr(download, "_request", request)
    monkeypatch.setattr(download, "_fastest", {})
    return sites


class TestFastestSite:
    @pytest.mark.parametrize(
        "slow, fast", [("easyeda.com", "lceda.cn"), ("lceda.cn", "easyeda.com")]
    )
    def test_it_is_used_for_the_next_files(self, sites, slow, fast):
        sites.delays[slow] = 0.5
        sites.answers = {slow: b'{"from": "slow"}', fast: b'{"from": "fast"}'}

        begin = time.monotonic()
        contents = [download.get(download.component_url(f"S{i}")) for i in range(3)]

        assert time.monotonic() - begin < 0.4
        assert contents == [sites.answers[fast]] * 3
        assert sorted(sites.requested[:2]) == ["easyeda.com", "lceda.cn"]
        assert sites.requested[2:] == [fast] * 2

    def test_the_components_and_the_3d_models_are_compared_separately(self, sites):
        sites.delays = {"easyeda.com": 0.2, "modules.lceda.cn": 0.2}
        for url in (download.component_url("S1"), download.step_model_url("M1")):
            download.get(url)
        sites.requested.clear()

        download.get(download.component_url("S2"))
        download.get(download.step_model_url("M2"))
        assert sites.requested == ["lceda.cn", "modules.easyeda.com"]

    def test_there_is_only_one_comparison(self, sites):
        sites.delays = {"easyeda.com": 0.2, "lceda.cn": 0.05}
        urls = [download.component_url(f"S{i}") for i in range(8)]
        with ThreadPoolExecutor(8) as pool:
            assert list(pool.map(download.get, urls)) == [b"{}"] * 8
        assert sites.requested.count("easyeda.com") == 1

    @pytest.mark.parametrize("answer", [requests.Timeout(), 403, 500, WEB_PAGE])
    def test_a_site_that_does_not_give_the_file_is_not_the_fastest(self, sites, answer):
        sites.answers["easyeda.com"] = answer
        sites.delays["lceda.cn"] = 0.1
        for uuid in ("S1", "S2"):
            assert download.get(download.component_url(uuid)) == b"{}"
        assert sites.requested[2:] == ["lceda.cn"]

    def test_no_site_gives_the_first_file(self, sites):
        sites.answers = {"easyeda.com": 404, "lceda.cn": 404}
        with pytest.raises(download.DownloadError, match="404"):
            download.get(download.component_url("S1"))

        sites.answers.clear()
        sites.requested.clear()
        assert download.get(download.component_url("S2")) == b"{}"
        assert sites.requested == ["easyeda.com"]

    def test_the_first_component_is_only_on_the_slowest_site(self, sites):
        sites.answers = {"easyeda.com": NO_COMPONENT, "lceda.cn": b'{"result": 1}'}
        sites.delays["lceda.cn"] = 0.1
        assert download.get(download.product_url("C1")) == b'{"result": 1}'

    def test_other_addresses_are_not_compared(self, sites):
        download.get("https://example.com/file")
        assert sites.requested == ["example.com"]
        assert not download._fastest


class TestGetComponentUuids:
    @pytest.mark.parametrize(
        "parts, expected",
        [
            (dict(S1=2, F1=4), (["S1"], "F1")),
            (dict(F1=4, S1=2), (["S1"], "F1")),
            (dict(S1="2", F1="4"), (["S1"], "F1")),
            # The units of the component follow its symbol
            (dict(S1=2, A=6, B=6, F1=4), (["S1", "A", "B"], "F1")),
            (dict(S1=2, F1=4, X=99), (["S1"], "F1")),
            (dict(S1=2), (["S1"], None)),
            (dict(F1=4), ([], "F1")),
        ],
    )
    def test_parts_are_found_from_their_type(self, easyeda, parts, expected):
        easyeda.add_product("C1", **parts)
        assert download.get_component_uuids("C1") == expected

    @pytest.mark.parametrize(
        "parts", [[], None, [{"component_uuid": "X", "docType": 9}]]
    )
    def test_no_known_part(self, easyeda, parts):
        content = {"success": True, "result": parts}
        easyeda.add(download.product_url("C1"), content)
        with pytest.raises(download.DownloadError, match="no symbol and no footprint"):
            download.get_component_uuids("C1")

    def test_wrong_component(self, easyeda):
        easyeda.add(download.product_url("C1"), {"success": False, "code": 422})
        with pytest.raises(download.DownloadError, match="part number"):
            download.get_component_uuids("C1")
