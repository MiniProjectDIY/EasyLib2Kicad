"""
Unit tests for the datasheet and the description of the components.
"""

import pytest

from easylib2kicad.easyeda.component import get_datasheet, get_description

from ..fake_easyeda import make_component

FALLBACK = "http://example.com/fallback"


@pytest.mark.parametrize(
    "component, expected",
    [
        pytest.param(
            {"title": "CH334P", "szlcsc": {"id": 6226077}, "lcsc": {"id": 1}},
            "https://item.szlcsc.com/datasheet/CH334P/6226077.html",
            id="szlcsc",
        ),
        pytest.param(
            {"title": "STM32L431CCU6", "lcsc": {"id": 1427537}},
            "https://item.szlcsc.com/datasheet/STM32L431CCU6/1427537.html",
            id="lcsc",
        ),
        pytest.param(
            {"title": "ESP32-WROOM-32D/N4 (4MB)~", "szlcsc": {"id": 12345}},
            "https://item.szlcsc.com/datasheet/ESP32-WROOM-32D%2FN4%20%284MB%29~/"
            "12345.html",
            id="special characters",
        ),
        pytest.param(
            {"title": "", "szlcsc": None, "lcsc": {"id": 12345}},
            "https://item.szlcsc.com/12345.html",
            id="no title",
        ),
        pytest.param(
            {"szlcsc": {"url": " https://www.szlcsc.com/product/details_123.html"}},
            "https://www.szlcsc.com/product/details_123.html",
            id="page of the shop",
        ),
        pytest.param(
            {"szlcsc": {"url": "//a"}, "lcsc": {"url": "http://b"}},
            "http://b",
            id="address without protocol",
        ),
        pytest.param({"title": "CustomPart", "szlcsc": []}, FALLBACK, id="no link"),
        pytest.param({}, FALLBACK, id="no data"),
        pytest.param(None, FALLBACK, id="no component"),
    ],
)
def test_get_datasheet(component, expected):
    assert get_datasheet(component, FALLBACK) == expected


@pytest.mark.parametrize(
    "attributes, expected",
    [
        ({"link": "-", "url": " https://example.com/c"}, "https://example.com/c"),
        ({"url": "http://b", "link": "http://a"}, "http://a"),
        ({"link": "see http://a"}, FALLBACK),
        ({"link": None}, FALLBACK),
        (None, FALLBACK),
    ],
)
def test_datasheet_of_the_attributes(attributes, expected):
    component = make_component("CustomPart", attributes=attributes)

    assert get_datasheet(component, FALLBACK) == expected


@pytest.mark.parametrize(
    "name",
    [
        *("链接", "link", "Datasheet", "datasheet", "BOM_Datasheet", "Datasheet_URL"),
        *("URL", "url"),
    ],
)
def test_attributes_that_can_have_the_datasheet(name):
    component = make_component("X", attributes={name: "https://example.com/a.pdf"})

    assert get_datasheet(component, FALLBACK) == "https://example.com/a.pdf"


@pytest.mark.parametrize(
    "title, tags, description, expected",
    [
        pytest.param("RP2040", ["MCUs"], "", "MCUs", id="category"),
        pytest.param(
            "X49SM", ["Crystals"], "16MHZ  20PF", "Crystals, 16MHZ 20PF", id="C16212"
        ),
        pytest.param("SS54", ["Diodes"], " 1A\n\n 40V  ", "Diodes, 1A 40V", id="lines"),
        pytest.param("SS54", ["", "SS54"], "SS54", "", id="only the name"),
        pytest.param("SS54", None, None, "", id="nothing"),
    ],
)
def test_description(title, tags, description, expected):
    component = {"title": title, "tags": tags, "description": description}

    assert get_description(component) == expected


def test_description_without_data():
    assert get_description({}) == ""
