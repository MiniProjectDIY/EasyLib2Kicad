"""
OBJ and STEP models, for the tests. Their dimensions are in mm.
"""

import itertools


def box(min_corner, max_corner):
    """Corners of a box"""
    return list(itertools.product(*zip(min_corner, max_corner)))


def obj_box(min_corner, max_corner):
    """OBJ model of a box"""
    return "".join(f"v {x} {y} {z}\n" for x, y, z in box(min_corner, max_corner))


def step_box(min_corner, max_corner):
    """STEP model that has the same dimensions as a box"""
    points = box(min_corner, max_corner)
    lines = ["#1 = ( LENGTH_UNIT ( ) SI_UNIT ( .MILLI., .METRE. ) ) ;"]
    for i, (x, y, z) in enumerate(points):
        lines.append(f"#{10 + i} = CARTESIAN_POINT ( 'NONE', ( {x}, {y}, {z} ) ) ;")
        lines.append(f"#{20 + i} = VERTEX_POINT ( 'NONE', #{10 + i} ) ;")
    for i in range(0, len(points), 2):
        lines.append(
            f"#{30 + i} = EDGE_CURVE ( 'NONE', #{20 + i}, #{21 + i}, #99, .T. ) ;"
        )
    return "\n".join(lines)


def step_faces(*faces):
    """STEP model with flat faces, that are lists of points"""
    lines = [step_box((0, 0, 0), (0, 0, 0)).split("\n")[0]]
    for i, points in enumerate(faces, start=1):
        n = 1000 * i
        for j, (x, y, z) in enumerate(points):
            lines += [
                f"#{n + j} = CARTESIAN_POINT ( 'NONE', ( {x}, {y}, {z} ) ) ;",
                f"#{n + 100 + j} = VERTEX_POINT ( 'NONE', #{n + j} ) ;",
                f"#{n + 200 + j} = EDGE_CURVE ( 'NONE', #{n + 100 + j}, "
                f"#{n + 100 + (j + 1) % len(points)}, #99, .T. ) ;",
                f"#{n + 300 + j} = ORIENTED_EDGE ( 'NONE', *, *, "
                f"#{n + 200 + j}, .T. ) ;",
            ]
        edges = ", ".join(f"#{n + 300 + j}" for j in range(len(points)))
        lines += [
            f"#{n + 400} = EDGE_LOOP ( 'NONE', ( {edges} ) ) ;",
            f"#{n + 401} = FACE_OUTER_BOUND ( 'NONE', #{n + 400}, .T. ) ;",
            f"#{n + 402} = ADVANCED_FACE ( 'NONE', ( #{n + 401} ), #98, .F. ) ;",
        ]
    return "\n".join(lines)
