"""
Unit tests for the OBJ reader.
"""

import pytest

from easylib2kicad.model3d.obj_reader import get_obj_faces, get_obj_points


@pytest.mark.parametrize("obj_model", [None, "", "newmtl 1\nendmtl\n"])
def test_empty_model(obj_model):
    assert get_obj_points(obj_model) == get_obj_faces(obj_model) == []


def test_points():
    assert get_obj_points("vn 1 1 1\nv 1 -2.5 3e-1\nf 1//1 \n") == [(1, -2.5, 0.3)]


def test_a_face_is_the_triangles_of_a_material():
    obj_model = (
        "v 0 0 0\nv 1 0 0\nv 0 1 0\nv 1 1 0\nv 0 0 1\n"
        "usemtl 1\nf 1//1 2//1 3//1 \nf 2//1 4//1 3//1 \n"
        "usemtl 2\nusemtl 1\nf 1 2 5\n"
    )
    a, b, c, d, e = get_obj_points(obj_model)
    assert get_obj_faces(obj_model) == [[a, b, c, b, d, c], [a, b, e]]
