"""
Creation of the 3D models of a footprint.
"""

import logging
import os
import posixpath

from ..easyeda import download
from ..easyeda.shapes import MODEL, get_kind, read_model
from ..easyeda.units import to_position
from ..kicad.kicad_mod import Model
from .obj_reader import get_obj_faces, get_obj_points
from .orientation import is_already_rotated
from .placement import get_model_origin, get_outline_center, is_same_model
from .step_reader import get_step_faces, get_step_points


def create_models(shapes, origin, name, options):
    """
    Create the files of the 3D models that are in the shapes of a footprint, and return
    the kicad_mod.Model of each one.

    origin : (x, y) of the origin of the footprint, in EasyEDA units
    name : the one of the footprint
    """
    models = []
    for shape in shapes:
        if get_kind(shape) != MODEL:
            continue
        try:
            data = read_model(shape)
        except ValueError as e:
            logging.error(f"footprint : the 3D model can not be read, ignored ({e})")
            continue
        step_model = get_step_model(data["attrs"]["uuid"])
        if step_model is not None:
            offset, rotation = place_model(data, step_model, origin)
            path = write_step_model(step_model, name, options)
            models.append(Model(path, offset, rotation))
    return models


def place_model(data, step_model, origin):
    """
    Return the offset (x, y, z) and the rotation of a STEP model on its footprint.

    data : 3D model of the EasyEDA footprint
    origin : (x, y) of the origin of the footprint, in EasyEDA units
    """
    center = get_outline_center(data)
    bottom = float(data["attrs"]["z"])
    rotation = data["attrs"]["c_rotation"]

    # The STEP model does not always have the same origin as the OBJ one, that EasyEDA
    # displays, nor the same dimensions or the same orientation
    obj_model = get_obj_model(data["attrs"]["uuid"])
    obj_points = get_obj_points(obj_model)
    step_text = step_model.decode(errors="replace")
    step_points = get_step_points(step_text)
    step_rotation = rotation
    if step_points and obj_points and not is_same_model(step_points, obj_points):
        if is_already_rotated(
            get_step_faces(step_text), get_obj_faces(obj_model), rotation
        ):
            step_rotation = "0,0,0"
        logging.warning(
            "The STEP model is not the one that EasyEDA displays, check its "
            f"orientation (rotation : {step_rotation}, EasyEDA : {rotation})"
        )

    x, y, z = get_model_origin(
        step_points or obj_points, center, bottom, step_rotation, obj_points
    )
    # The Y axis of the models points up
    offset = to_position(x - origin[0]), -to_position(y - origin[1]), to_position(z)
    return offset, tuple(-float(angle) for angle in step_rotation.split(","))


def write_step_model(step_model, name, options):
    """Write the file of the STEP model, and return its path for the footprint"""
    filename = f"{options.model_dir}/{name}.step"

    path = os.path.join(options.output_dir, options.footprint_dir, filename)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(step_model)
    logging.info(f"STEP model created at {path}")

    return posixpath.join(options.model_path, filename)


def get_obj_model(uuid):
    """
    Download the OBJ model. Return its content, or None if it is not available.
    """
    content = _get_model(
        download.obj_model_url(uuid),
        error="the position of the STEP model can not be checked, no OBJ model found",
    )
    return None if content is None else content.decode()


def get_step_model(uuid):
    """
    Download the STEP model. Return its content (bytes), or None if it is not available.
    """
    return _get_model(
        download.step_model_url(uuid),
        error="the footprint has no 3D model, no STEP model found",
    )


def _get_model(url, error):
    try:
        return download.get(url)
    except download.DownloadError as e:
        logging.error(f"{error}: {e}")
        return None
