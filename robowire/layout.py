"""World coordinates in metres: Z up, rack fronts face -Y."""

from math import pi

START = (0, -2.55)
DOCK = (-5.4, -3.6)
YAW = -pi / 3
BANKS = {"A": (-3.6, 2.55), "B": (3.6, 2.55),
         "C": (-3.6, -1.05), "D": (3.6, -1.05)}
RACKS = {
    f"{row}{i+1:02}": (round(x + (i - 2.5) * .8, 2), y)
    for row, (x, y) in BANKS.items() for i in range(6)
}
PROPS = [
    (29235, x, 4.28, .96, .84, 2.18) for x in (-6.3, -5.25, 5.25, 6.3)
] + [(29250, 0, 4.28, 2.0, .8, .94), (29251, 1.6, 4.28, .82, .76, 1.04)]
BLOCKS = [(x, y, 4.8, 1.16, 2.25) for x, y in BANKS.values()] + [
    prop[1:] for prop in PROPS
]
