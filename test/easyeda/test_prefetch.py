"""
Unit tests for the downloads of several components at the same time.
"""

import time

import pytest

from easylib2kicad.easyeda import download, prefetch

from ..fake_easyeda import make_component

PART_NUMBERS = [f"C{i}" for i in range(30)]


@pytest.fixture(autouse=True)
def files(easyeda):
    easyeda.delay = 0.005
    for part_number in PART_NUMBERS:
        easyeda.add_product(part_number, **{f"S{part_number}": 2})
        easyeda.add_component(f"S{part_number}", make_component(part_number))


def start_downloads(part_number, start):
    """The address of the second file is in the first one"""
    start(download.product_url(part_number))
    (symbol,), _ = download.get_component_uuids(part_number)
    start(download.component_url(symbol))


def test_components_are_downloaded_at_the_same_time_and_in_order(easyeda):
    order = []
    for part_number in prefetch.in_advance(PART_NUMBERS, start_downloads):
        order.append(part_number)
        # Already started, so there is no other request
        assert download.get_component(f"S{part_number}")["title"] == part_number

    assert order == PART_NUMBERS
    assert len(easyeda.urls) == len(set(easyeda.urls)) == 2 * len(PART_NUMBERS)
    assert 1 < easyeda.max_requests <= prefetch.MAX_DOWNLOADS


def test_only_the_next_components_are_downloaded(easyeda):
    part_numbers = prefetch.in_advance(PART_NUMBERS, start_downloads)
    next(part_numbers)
    time.sleep(0.2)
    products = [url for url in easyeda.urls if url.endswith("/svgs")]
    part_numbers.close()

    assert len(products) == prefetch.COMPONENTS_IN_ADVANCE


def test_errors_are_left_for_the_creation_of_the_component(easyeda):
    easyeda.broken.update(download._get_addresses(download.product_url("C1")))

    assert list(prefetch.in_advance(["C1", "C2"], start_downloads)) == ["C1", "C2"]
    with pytest.raises(download.DownloadError):
        download.get_component_uuids("C1")
