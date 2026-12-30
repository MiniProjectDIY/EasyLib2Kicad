"""
Read the dimensions and the faces of an OBJ model.
"""


def get_obj_points(obj_model):
    """Return the vertices (x, y, z) of the OBJ model, in mm"""
    return [
        tuple(float(coord) for coord in line.split()[1:4])
        for line in (obj_model or "").splitlines()
        if line.startswith("v ")
    ]


def get_obj_faces(obj_model):
    """
    Return the faces of the OBJ model, as lists of points (x, y, z), in mm.

    They are made of all the triangles that follow the choice of a material.
    """
    points = get_obj_points(obj_model)
    faces = [[]]
    for line in (obj_model or "").splitlines():
        if line.startswith("usemtl"):
            faces.append([])
        elif line.startswith("f "):
            # 1//1 : the first number is the vertex
            faces[-1] += [points[int(i.split("/")[0]) - 1] for i in line.split()[1:]]
    return [face for face in faces if face]
