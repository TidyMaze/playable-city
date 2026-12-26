"""The Nefs: the halls where ships were built, now an open street under glass around the workshop of the machines.

Heights were surveyed from the air, the rest was read from photographs.
"""

import numpy as np

from buildings import OFFICE
from mesh import ASHLAR, CONCRETE, PLASTER, Mesh, glowing, ornament, surface
from shapes import Frame, beam, block

# u runs south along the halls, v is measured eastwards from their western edge.
HALLS = Frame((354645, 6688417.2), (40.5, -174.8))
LENGTH, BAYS = 176.0, 22
NAVES = [(0.6, 20.4, 8.8, 25.8, 19.0, 19.5), (19.0, 19.5, 24.6, 23.4, 31.0, 19.5), (31.0, 19.5, 42.0, 26.4, 52.0, 19.6)]  # gutter, ridge, gutter: (v, altitude)
ROWS = (0.6, 19.0, 31.0, 52.0)
RAIL = 14.2  # altitude of the beams on which the cranes rolled

RAW, STEEL, PALE_GLASS, DARK_GLASS = surface(CONCRETE, 0xA99A82), surface(PLASTER, 0x3A3B3C), surface(CONCRETE, 0xC3CDD0), surface(CONCRETE, 0x7F929A)
WOOD, PLANKS, BLACK, STONE = surface(PLASTER, 0x7A4E33), surface(PLASTER, 0x9A6B45), surface(CONCRETE, 0x2B2D30), surface(ASHLAR, 0xC9BDA3)
LAMP = glowing(0xE8E2D0)


def halls(mesh: Mesh, terrain, building, block_):
    ground = float(terrain.height(HALLS([(LENGTH / 2, 26)]))[0])
    frames = np.linspace(0, LENGTH, BAYS + 1)

    for v in ROWS:  # two legs side by side carry the crane beam, a third one the roof
        cover = STEEL if v == 0.6 else RAW
        for u in frames:
            for side in (-0.7, 0.7):
                mesh.box(HALLS([(u, v + side)])[0], HALLS.u, 0.55, 0.45, ground - 1, RAIL, cover)
        for side in (-0.7, 0.7):
            block(mesh, HALLS.rectangle(-0.4, LENGTH + 0.4, v + side - 0.3, v + side + 0.3), RAIL, RAIL + 0.9, cover, under=True)
    for u in frames[4:]:
        mesh.box(HALLS([(u, 59)])[0], HALLS.u, 0.5, 0.5, ground - 1, 16.3, RAW)
    roof(mesh, ground, frames)
    gallery(mesh, ground)
    workshop(mesh, ground)


@ornament
def roof(mesh: Mesh, ground: float, frames: np.ndarray):
    line = lambda a, b, size, cover: beam(mesh, *HALLS.space([a, b]), size, cover)
    for v in ROWS:
        cover = STEEL if v == 0.6 else RAW
        for u in frames:
            for z in np.arange(ground + 3.4, RAIL - 1, 3.4):
                mesh.box(HALLS([(u, v)])[0], HALLS.u, 0.4, 1.4, z, z + 0.4, cover)
            mesh.box(HALLS([(u, v)])[0], HALLS.u, 0.5, 0.5, RAIL, 19.6, cover)
        line((0, v, 19.4), (LENGTH, v, 19.4), 0.35, STEEL)

    for left, low, top, high, right, low2 in NAVES:
        slope = lambda v: np.interp(v, (left, top, right), (low, high, low2))
        across = np.linspace(left, right, 9)
        for u in frames:  # light steel trusses
            line((u, left, low - 0.9), (u, right, low2 - 0.9), 0.16, STEEL)
            line((u, left, low), (u, top, high), 0.2, STEEL)
            line((u, top, high), (u, right, low2), 0.2, STEEL)
            for i, (a, b) in enumerate(zip(across, across[1:])):
                ends = (a, b) if i % 2 else (b, a)
                line((u, ends[0], low - 0.9), (u, ends[1], slope(ends[1])), 0.11, STEEL)
        for v in np.linspace(left, right, round((right - left) / 1.7) + 1):
            line((0, v, slope(v) - 0.06), (LENGTH, v, slope(v) - 0.06), 0.13, STEEL)
        for v0, z0, v1, z1, cover in ((left, low, top, high, PALE_GLASS), (top, high, right, low2, DARK_GLASS)):
            glaze(mesh, v0, z0, v1, z1, 0, LENGTH, cover)
        for u in frames[1:-1:2]:
            mesh.box(HALLS([(u, (left + right) / 2)])[0], HALLS.u, 2.4, 0.3, low - 1.5, low - 1.3, LAMP)
            mesh.quads(*HALLS.space([(u + x, (left + right) / 2 + y, low - 1.5) for x, y in ((-1.2, 0.15), (1.2, 0.15), (1.2, -0.15), (-1.2, -0.15))])[:, None], LAMP)

    # A lower roof on the river side of the island, on a row of single posts.
    for u in frames[4:]:
        line((u, 52, 19.2), (u, 59.4, 16.4), 0.2, STEEL)
    for v in (54.5, 57, 59.2):
        z = 19.2 - (v - 52) * 0.378
        line((frames[4], v, z - 0.06), (LENGTH, v, z - 0.06), 0.13, STEEL)
    glaze(mesh, 52, 19.2, 59.6, 16.33, frames[4], LENGTH, PALE_GLASS)


def glaze(mesh: Mesh, v0, z0, v1, z1, u0, u1, cover):
    """Panes seen from above only: from below, the sky shows between the bars."""
    a, b, c, d = HALLS.space([(u0, v0, z0), (u1, v0, z0), (u1, v1, z1), (u0, v1, z1)])
    mesh.quads(a[None], b[None], c[None], d[None], cover)


def gallery(mesh: Mesh, ground: float):
    """The gallery of the machines, in the middle nave: a long wooden box on two floors, with planters all along."""
    block(mesh, HALLS.rectangle(18, 82, 21.4, 28.6), ground - 0.5, ground + 4.2, STONE, OFFICE, 4, 1)
    block(mesh, HALLS.rectangle(17, 83, 20.6, 30.0), ground + 4.2, ground + 4.6, PLANKS, under=True)
    block(mesh, HALLS.rectangle(20, 80, 21.8, 28.2), ground + 4.6, ground + 8.4, WOOD, OFFICE, 3.2, 1)
    block(mesh, HALLS.rectangle(19, 81, 21.0, 29.0), ground + 8.4, ground + 8.7, PLANKS, under=True)
    dice = np.random.default_rng(1987)
    for u in np.arange(17.6, 83, 1.3):
        for v in (20.5, 30.1):  # beams sticking out, and a rail
            mesh.box(HALLS([(u, v)])[0], HALLS.v, 0.7 + dice.uniform(0, 0.7), 0.24, ground + 3.85, ground + 4.2, WOOD)
            mesh.box(HALLS([(u, v)])[0], HALLS.u, 0.1, 0.1, ground + 4.6, ground + 5.65, WOOD)
    for v in (20.5, 30.1):
        beam(mesh, *HALLS.space([(17.2, v, ground + 5.65), (82.8, v, ground + 5.65)]), 0.12, PLANKS)


def workshop(mesh: Mesh, ground: float):
    """The workshop where the machines are built, behind glass in a black steel frame."""
    block(mesh, HALLS.rectangle(44, 124, 2.6, 10.4), ground - 0.5, ground + 6.8, BLACK, OFFICE, 2.6, 2)
    block(mesh, HALLS.rectangle(43.4, 124.6, 2.0, 11.0), ground + 6.8, ground + 7.2, BLACK, under=True)
    for u in np.arange(44, 125, 8.0):
        mesh.box(HALLS([(u, 10.6)])[0], HALLS.u, 0.3, 0.3, ground - 0.5, ground + 6.8, STEEL)
