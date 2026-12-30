"""
Outline of the area that some shapes cover, for the courtyard.

The shapes are converted to rectangles, that are then merged.
"""

from fractions import Fraction
from itertools import combinations
from math import ceil, floor, hypot

from ..geometry import Box, get_bounds, merge_boxes

GRID = 0.01  # mm, required by the KLC for the courtyards

# The following dimensions are in GRID units
# Narrower gaps are filled : the courtyard of a 0603 barely fits in there
MIN_GAP = 150
# Edges that are closer than this are aligned, to avoid useless small steps
MIN_STEP = 10
# Edges with a smaller slope (3 degrees) are considered as horizontal or vertical
MIN_SLOPE = 0.05
# Number of slices used to follow the slanted edges of a shape
SLICES = 20


def get_area(points):
    """Return the area of a polygon (shoelace formula)"""
    return (
        abs(
            sum(
                points[i - 1][0] * y - x * points[i - 1][1]
                for i, (x, y) in enumerate(points)
            )
        )
        / 2
    )


def is_round(points):
    """Return if the polygon is a circle, or nearly one"""
    min_x, min_y, max_x, max_y = get_bounds(points)
    center = ((min_x + max_x) / 2, (min_y + max_y) / 2)
    distances = [hypot(x - center[0], y - center[1]) for x, y in points]
    return len(points) >= 16 and min(distances) > 0.97 * max(distances)


def _is_slope(width, height):
    width, height = abs(width), abs(height)
    return min(width, height) > MIN_SLOPE * max(width, height)


def polygon_to_boxes(points):
    """
    Return rectangles that cover a polygon, and the corners of them that follow a
    slanted edge.

    The rectangles match exactly the polygons that only have horizontal and vertical
    edges. The corners are ((x, y), side_x, side_y), the sides being -1 for the left and
    top ones of the rectangle and 1 for the right and bottom ones.
    """
    bounds = get_bounds(points)
    edges = [(points[i - 1], point) for i, point in enumerate(points)]
    is_slanted = any(
        min(abs(a[0] - b[0]), abs(a[1] - b[1])) > GRID / 2 for a, b in edges
    )
    box_area = (bounds[2] - bounds[0]) * (bounds[3] - bounds[1])
    if is_slanted and get_area(points) > 0.75 * box_area:
        # Round, or rectangle with cut corners. Following it would make a lot of steps
        # without freeing any usable space.
        return [bounds], []

    # Cut the polygon in horizontal slices, with no point inside a slice. They must be
    # thin to follow the slanted edges.
    boxes, slopes = [], []
    ys = {p[1] for p in points}
    for (x1, y1), (x2, y2) in edges:
        if _is_slope(x2 - x1, y2 - y1):
            cuts = (
                bounds[1] + (bounds[3] - bounds[1]) * i / SLICES
                for i in range(1, SLICES)
            )
            ys |= {y for y in cuts if min(y1, y2) < y < max(y1, y2)}
    ys = sorted(ys)
    for top, bottom in zip(ys[:-1], ys[1:]):
        sides = []
        for (x1, y1), (x2, y2) in edges:
            if min(y1, y2) <= top and max(y1, y2) >= bottom:
                at_top = x1 + (x2 - x1) * (top - y1) / (y2 - y1)
                at_bottom = x1 + (x2 - x1) * (bottom - y1) / (y2 - y1)
                sides.append((at_top + at_bottom, at_top, at_bottom))
        sides.sort()
        for left, right in zip(sides[::2], sides[1::2]):
            box = Box(min(left[1:]), top, max(right[1:]), bottom)
            boxes.append(box)
            for x, side_x, side in ((box.x1, -1, left), (box.x2, 1, right)):
                if _is_slope(side[2] - side[1], bottom - top):
                    slopes += [((x, top), side_x, -1), ((x, bottom), side_x, 1)]
    return boxes or [bounds], slopes


def _align(values):
    """Map each value to the first one that is closer than MIN_STEP"""
    aligned = {}
    reference = None
    for value in values:
        if reference is None or abs(value - reference) > MIN_STEP:
            reference = value
        aligned[value] = reference
    return aligned


def _fill_gaps(grid, coords):
    """Fill the gaps narrower than MIN_GAP in the rows of the grid"""
    changed = False
    for row in grid:
        filled = [i for i, cell in enumerate(row) if cell]
        for a, b in zip(filled[:-1], filled[1:]):
            if b - a > 1 and coords[b] - coords[a + 1] < MIN_GAP:
                row[a + 1 : b] = [True] * (b - a - 1)
                changed = True
    return changed


def _connected_cells(grid, start):
    """Return all the cells connected to start that have the same value"""
    value = grid[start[1]][start[0]]
    found, to_visit = {start}, [start]
    while to_visit:
        x, y = to_visit.pop()
        for cell in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if (
                cell not in found
                and 0 <= cell[1] < len(grid)
                and 0 <= cell[0] < len(grid[0])
                and grid[cell[1]][cell[0]] == value
            ):
                found.add(cell)
                to_visit.append(cell)
    return found


def _distance(point, line):
    """Distance of a point to a line, positive if it is outside (outline clockwise)"""
    (x1, y1), (x2, y2) = line
    cross = (y2 - y1) * (point[0] - x1) - (x2 - x1) * (point[1] - y1)
    return cross / hypot(x2 - x1, y2 - y1)


def _line_ends(line, first, last):
    """
    Return the points where a line that goes around the steps between two corners starts
    and ends, in line with the edges before the first one and after the last one.

    They are rounded towards the outside, so that the clearance is never reduced.
    """
    (x1, y1), (x2, y2) = line
    dx, dy = x2 - x1, y2 - y1

    def x_at(y, up):
        return (ceil if up else floor)(x1 + Fraction((y - y1) * dx, dy))

    def y_at(x, up):
        return (ceil if up else floor)(y1 + Fraction((x - x1) * dy, dx))

    if dx * dy > 0:  # top right or bottom left : the edge before is horizontal
        return (x_at(first[1], dx > 0), first[1]), (last[0], y_at(last[0], dy < 0))
    return (first[0], y_at(first[0], dy > 0)), (x_at(last[1], dx < 0), last[1])


def _line_around(points):
    """
    Return the line around the corners of some steps that leaves the most space outside.

    A 45° one is preferred, unless it leaves much less space.
    """

    def space(line):
        (x1, y1), (x2, y2) = line
        is_45 = abs(x2 - x1) == abs(y2 - y1)
        (x1, y1), (x2, y2) = _line_ends(line, points[0], points[-1])
        return abs((x2 - x1) * (y2 - y1)) * (1.25 if is_45 else 1)

    way_x = 1 if points[-1][0] > points[0][0] else -1
    way_y = 1 if points[-1][1] > points[0][1] else -1
    lines = [((x, y), (x + way_x, y + way_y)) for x, y in points]
    lines += combinations(points, 2)
    return max(
        (line for line in lines if all(_distance(p, line) <= 0 for p in points)),
        key=space,
    )


def _follow_slopes(corners, slopes):
    """
    Replace the steps of an outline that are made by a slanted edge, or by a curve, by a
    single line around them.

    corners are the points of the outline, clockwise, and slopes the ones of them that
    follow a slanted edge.
    """
    count = len(corners)

    def is_convex(i):
        (x1, y1), (x2, y2), (x3, y3) = (corners[(i + k) % count] for k in (-1, 0, 1))
        return (x2 - x1) * (y3 - y2) > (y2 - y1) * (x3 - x2)

    def next_step(i, way):
        """Index of the corner at the other side of the next step, None if no step"""
        after = (i + 2 * way) % count
        return after if not is_convex(i + way) and is_convex(after) else None

    def is_slope(i):
        if i is None or i in replaced:
            return False
        return is_convex(i) and corners[i] in slopes

    lines = {}  # start and end of the lines, by index of the first corner they replace
    replaced = set()
    for index in range(count):
        if not is_slope(index) or is_slope(next_step(index, -1)):
            continue
        run = [index]
        while is_slope(next_step(run[-1], 1)):
            run.append(next_step(run[-1], 1))
        if len(run) < 3:
            continue
        line = _line_around([corners[i] for i in run])

        # Include the small steps next to the slope if they hardly move the line, as the
        # one of a pad that is at the end of it
        for way in (-1, 1):
            while True:
                end = run[0 if way < 0 else -1]
                after = next_step(end, way)
                if after is None or after in replaced:
                    break
                size = max(abs(u - v) for u, v in zip(corners[end], corners[after]))
                if size >= MIN_GAP or _distance(corners[after], line) > MIN_STEP:
                    break
                run.insert(0 if way < 0 else len(run), after)
                line = _line_around([corners[i] for i in run])

        steps = {(run[0] + i) % count for i in range(2 * len(run) - 1)}
        min_x, min_y, max_x, max_y = get_bounds([corners[run[0]], corners[run[-1]]])
        if any(
            min_x <= x <= max_x and min_y <= y <= max_y
            for i, (x, y) in enumerate(corners)
            if i not in steps
        ):
            continue  # there is something else in front of the slope
        lines[run[0]] = _line_ends(line, corners[run[0]], corners[run[-1]])
        replaced |= steps

    return [
        point
        for i, corner in enumerate(corners)
        for point in lines.get(i, () if i in replaced else (corner,))
    ]


def get_outline(boxes, slopes=()):
    """
    Return the points of the outline of the merged rectangles.

    The coordinates of the rectangles must be integers. slopes are the corners of the
    rectangles that follow a slanted edge, as (x, y, side_x, side_y).
    """
    # Edges are only moved outward, so that the clearance is never reduced
    lefts = _align(sorted(box.x1 for box in boxes))
    tops = _align(sorted(box.y1 for box in boxes))
    rights = _align(sorted((box.x2 for box in boxes), reverse=True))
    bottoms = _align(sorted((box.y2 for box in boxes), reverse=True))
    boxes = {
        Box(lefts[box.x1], tops[box.y1], rights[box.x2], bottoms[box.y2])
        for box in boxes
    }

    # Split the area in cells along the edges of the rectangles, with an empty border.
    # Cell x, y goes from xs[x], ys[y] to xs[x + 1], ys[y + 1]
    min_x, min_y, max_x, max_y = merge_boxes(boxes)
    xs = sorted({min_x - 1, max_x + 1} | {x for box in boxes for x in (box.x1, box.x2)})
    ys = sorted({min_y - 1, max_y + 1} | {y for box in boxes for y in (box.y1, box.y2)})
    x_index = {x: i for i, x in enumerate(xs)}
    y_index = {y: i for i, y in enumerate(ys)}
    grid = [[False] * (len(xs) - 1) for _ in ys[1:]]
    for left, top, right, bottom in boxes:
        x1, x2 = x_index[left], x_index[right]
        for row in grid[y_index[top] : y_index[bottom]]:
            row[x1:x2] = [True] * (x2 - x1)

    changed = True
    while changed:
        changed = _fill_gaps(grid, xs)
        columns = [list(column) for column in zip(*grid)]
        if _fill_gaps(columns, ys):
            changed = True
            grid = [list(row) for row in zip(*columns)]

    # Everything that can not be reached from outside is part of the courtyard
    outside = _connected_cells(grid, (0, 0))
    inside = {
        (x, y)
        for y in range(len(grid))
        for x in range(len(grid[0]))
        if (x, y) not in outside
    }
    grid = [[(x, y) in inside for x in range(len(grid[0]))] for y in range(len(grid))]
    if _connected_cells(grid, min(inside)) != inside:
        # Separate parts, with nothing known about what is in between
        return [(min_x, min_y), (max_x, min_y), (max_x, max_y), (min_x, max_y)]

    # Follow the sides between the inside and the outside
    next_point = {}
    for x, y in inside:
        if (x, y - 1) not in inside:
            next_point[x, y] = (x + 1, y)
        if (x + 1, y) not in inside:
            next_point[x + 1, y] = (x + 1, y + 1)
        if (x, y + 1) not in inside:
            next_point[x + 1, y + 1] = (x, y + 1)
        if (x - 1, y) not in inside:
            next_point[x, y + 1] = (x, y)
    path = [min(next_point)]
    while next_point[path[-1]] != path[0]:
        path.append(next_point[path[-1]])

    # Only keep the corners
    corners = []
    for i, point in enumerate(path):
        before, after = path[i - 1], path[(i + 1) % len(path)]
        if before[0] != after[0] and before[1] != after[1]:
            corners.append((xs[point[0]], ys[point[1]]))

    return _follow_slopes(
        corners,
        {
            (
                (lefts if side_x < 0 else rights)[x],
                (tops if side_y < 0 else bottoms)[y],
            )
            for x, y, side_x, side_y in slopes
        },
    )
