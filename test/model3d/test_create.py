"""
Unit tests for the creation of the 3D models : their file, their position and their
orientation.
"""

import pytest

from easylib2kicad.easyeda import download
from easylib2kicad.model3d.create import create_models, write_step_model
from easylib2kicad.options import Options

from ..fake_easyeda import STEP_MODEL, make_model
from .models import box, obj_box, step_box, step_faces

NAME = "test_footprint"
# dimensions of the model of C91145 (TF card socket)
DIMENSIONS = (-8.052, -4.4, -0.747), (8.048, 10.603, 1.803)
OBJ_MODEL = obj_box(*DIMENSIONS)


@pytest.mark.parametrize("times", [1, 2])
def test_file(tmp_path, times):
    options = Options(output_dir=str(tmp_path))
    for _ in range(times):
        path = write_step_model(STEP_MODEL, NAME, options)

    assert path == "packages3d/test_footprint.step"
    assert (tmp_path / "footprint.pretty" / path).read_bytes() == STEP_MODEL


@pytest.mark.parametrize(
    "model_path, expected",
    [
        ("${KIPRJMOD}/lib", "${KIPRJMOD}/lib/packages3d/test_footprint.step"),
        ("/home/me/lib/", "/home/me/lib/packages3d/test_footprint.step"),
        ("lib", "lib/packages3d/test_footprint.step"),
    ],
)
def test_model_path(tmp_path, model_path, expected):
    options = Options(output_dir=str(tmp_path), model_path=model_path)

    assert write_step_model(STEP_MODEL, NAME, options) == expected


@pytest.fixture
def run(easyeda, tmp_path):
    """
    Create the model of C91145 with these files, that can be None. Return its offset, in
    a list that is empty without model.
    """

    def run(step_model="step", obj_model=OBJ_MODEL, rotation="0,0,0"):
        if step_model is not None:
            content = f"ISO-10303-21;\n{step_model}".encode()
            easyeda.add(download.step_model_url("uuid-1"), content)
        if obj_model is not None:
            easyeda.add(download.obj_model_url("uuid-1"), obj_model.encode())

        shape = make_model(
            "uuid-1",
            origin="4033,3028.133",
            rotation=rotation,
            z="-2.3622",
            outline=["4001.307 2998.6 4064.693 2998.6 4064.693 3057.666"],
        )
        options = Options(output_dir=str(tmp_path))
        models = create_models([shape], (4033, 3019.57), NAME, options)
        run.rotations = [model.rotation[2] for model in models]
        return [pytest.approx(model.offset, abs=0.006) for model in models]

    return run


def test_model_is_aligned_with_the_footprint(run):
    assert run() == [[0, -5.28, 0.15]]


def test_dimensions_of_the_step_model_are_used(run, caplog):
    # same model, but its origin is moved by (1, 2, 3)
    moved = step_box((-7.052, -2.4, 2.253), (9.048, 12.603, 4.803))
    assert run(step_model=moved) == [[-1, -7.28, -2.85]]
    assert "check its orientation" in caplog.text


def test_step_model_is_placed_without_obj_model(run, caplog):
    step_model = step_box(*DIMENSIONS)
    result = run(obj_model=None, step_model=step_model)
    assert result == [[0, -5.28, 0.15]]
    assert "position may be wrong" not in caplog.text


def test_step_model_is_added_with_unknown_dimensions(run, caplog):
    assert run(obj_model=None) == [[0, -2.175, -0.6]]
    assert "position may be wrong" in caplog.text


def test_missing_step_model(run, easyeda):
    assert run(step_model=None) == []
    # the OBJ model is only used to place the STEP one
    assert not any("3dmodel" in url for url in easyeda.urls)


@pytest.mark.parametrize(
    "band, expected_rotation, expected_position",
    [
        # The band is at the same place as on the OBJ model
        ((3, -1, 3.5, 1), -180, [0.13, -2.175, -0.6]),
        # On the other side : the STEP model does not need the rotation. Its center
        # is on the other side of the origin.
        ((-3.5, -1, -3, 1), 0, [-0.13, -2.175, -0.6]),
    ],
)
def test_orientation_of_the_step_model(
    run, caplog, band, expected_rotation, expected_position
):
    x1, y1, x2, y2 = band
    step_model = step_faces(
        box((-4, -2, 0), (4.26, 2, 0)),
        box((-4, -2, 1), (4.26, 2, 1)),
        box((x1, y1, 1), (x2, y2, 1)),
    )
    obj_model = "".join(
        obj_box(*corners) + f"usemtl 1\nf {i + 1} {i + 4} {i + 8}\n"
        for i, corners in (
            (0, ((-4, -2, 0), (4, 2, 0))),
            (8, ((-4, -2, 1), (4, 2, 1))),
            (16, ((3, -1, 1), (3.5, 1, 1))),
        )
    )
    models = {"step_model": step_model, "obj_model": obj_model}
    assert run(rotation="0,0,180", **models) == [expected_position]
    assert run.rotations == [expected_rotation]
    assert "check its orientation" in caplog.text


def test_rotation_of_the_same_step_model(run, caplog):
    run(step_model=step_box(*DIMENSIONS), rotation="0,0,90")
    assert run.rotations == [-90]
    assert "check its orientation" not in caplog.text
