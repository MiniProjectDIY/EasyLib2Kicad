"""
Conversion of the dimensions of EasyEDA to mm.
"""

# Largest errors (mm) of the sizes and positions of EasyEDA, rounded in its unit.
# Some positions were rounded more than once, e.g. the ones of C1552893.
SIZE_ERROR = 0.0003
POSITION_ERROR = 0.0008


def to_mm(value):
    """Convert the unit of EasyEDA (10 mil) to mm"""
    return float(value) / 3.937


def from_mm(value):
    """Convert mm to the unit of EasyEDA"""
    return value * 3.937


def _to_usual(value, step, error):
    """
    Convert a dimension of EasyEDA to a usual one, in mm.

    All of them are stored in the same unit, but most were drawn in mm and the others in
    mil. The multiples of 0.01 mm and of 5 mil (0.127 mm) are kept, without the error of
    the conversion. The other ones become a multiple of the step.
    """
    size = to_mm(value)
    for unit in (0.127, 0.01):
        usual = round(size / unit) * unit
        if abs(size - usual) < error:
            break
    else:
        usual = round(size / step) * step
    # -0.0 becomes 0.0
    return round(usual, 3) + 0.0


def to_size(value, step=0.01):
    """Convert a size of EasyEDA to a usual one, in mm, e.g. 6 mil to 0.15 mm"""
    return _to_usual(value, step, SIZE_ERROR)


def to_position(value):
    """
    Convert a position of EasyEDA, or the radius of a drawing, to mm.

    Only the error of the conversion is removed : the pitches would not be regular if
    the positions were a multiple of 0.01 mm.
    """
    return _to_usual(value, 0.001, POSITION_ERROR)
