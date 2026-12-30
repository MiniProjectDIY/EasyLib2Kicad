"""
Components of the integration tests, that download them from EasyEDA.

Together they have all the kinds of shapes, layers, pads and pins of the samples.
"""

from __future__ import annotations

from typing import NamedTuple


class Case(NamedTuple):
    """Components that are created together, with the same options"""

    name: str
    part_numbers: list[str]
    with_footprint: bool = True
    with_symbol: bool = True
    with_models: bool = False
    skip_existing: bool = False


TEST_CASES = [
    Case(
        "passive_components",
        ["C1002", "C1015", "C1035", "C103163", "C106704", "C107393", "C119310"],
    ),
    Case(
        "through_hole_components",
        # C10457, C10646 and C11755 have slots
        ["C10058", "C10063", "C10065", "C10076", "C10457", "C10646", "C11755"],
    ),
    Case(
        "integrated_circuits",
        [
            "C2040",  # pins of all the electrical types, centered texts
            "C201599",  # pin with a clock symbol
            "C12616",  # vertical texts, inputs and outputs
            "C51631",
            "C116268",
            "C1015262",
            "C189499",  # thermal vias
            "C219872",
        ],
    ),
    Case(
        "several_units",
        ["C157716", "C544578", "C42394221", "C1552893", "C527553"],
    ),
    Case(
        "smallest_and_largest_footprints",
        ["C81276", "C9900011273", "C124375", "C97670", "C48946901"],
    ),
    Case(
        "connectors_and_board_edge",
        [
            "C10418",
            "C54408",  # the numbers of the pins are not the ones of the first field
            "C5823894",
            "C168695",  # circles on the paste layer
            "C25168871",
            "C42377162",  # arc on the edge of the board
            "C42434136",  # pads on both sides
            "C711355",
            "C49173733",
        ],
    ),
    Case(
        "unusual_drawings",
        [
            "C1019217",  # pads with a custom shape
            "C1558305",  # same, with copper and names of pins on several lines
            "C125106",  # hole of the board
            "C111196",  # holes without copper
            "C2055768",  # mechanical layer
            "C404969",  # inner layer
            "C17209540",
            "C2818375",  # dashed lines
            "C224994",  # texts in all the directions
            "C382853",
            "C94599",
            "C1019218",  # long vertical text
            "C89358",  # wrong rotation of the pins
            "C3019067",  # origin far away from the pins
        ],
    ),
    Case(
        "same_component_twice",
        ["C1002", "C1002"],
        with_models=True,
    ),
    Case(
        "existing_component_is_skipped",
        ["C2040", "C2040"],
        skip_existing=True,
    ),
    Case(
        "3d_models",
        # The origin that EasyEDA gives for the model of C20526 is wrong
        ["C20526", "C10418", "C10058", "C1015262"],
        with_models=True,
    ),
]
