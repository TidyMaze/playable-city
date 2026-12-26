"""The town hall: a former mansion around a court of honour, open to the street behind an iron grille, and the wings added since.

Heights were surveyed from the air, the rest was read from photographs.
"""

from dataclasses import replace

import numpy as np
import shapely

from buildings import NOBLE, PALACE, add_hip
from mesh import ASHLAR, PLASTER, SLATE, Mesh, glowing, ornament, polygons, surface
from shapes import Frame, arch, beam, block, lathe, prism, tube

STONE, BASE, SLATES = surface(ASHLAR, 0xDDD6C6), surface(ASHLAR, 0xA9A59C), surface(SLATE, 0x4A505B)
PANE, WOOD, IRON, GOLD = glowing(0x3F3E3A), surface(PLASTER, 0x4B3A2B), surface(PLASTER, 0x23282B), surface(PLASTER, 0xB8964A)
LANTERN, BRICK, POT = glowing(0xE8D9B0), surface(PLASTER, 0xB3A591), surface(PLASTER, 0xA0593E)
PALE = surface(PLASTER, 0xDCD8CC)
FLAG = [surface(PLASTER, c) for c in (0x24408E, 0xE8E6E0, 0xB8293A)]

BAND, CORNICE, GUTTER = 5.5, 10.9, 12.0  # metres above the court: top of the ground floor, foot of the cornice, gutter
BAY = 3.6

at = lambda *points: np.array(points, float) + [355000, 6689000]

# The footprint is cut into bodies with a roof of their own: outline, gutter, height of the roof. What is left is the eastern pavilion.
COURT_WINGS = at((440, 655), (493.3, 655), (492.4, 673), (500, 690), (514.7, 690), (514.7, 706.5), (440, 712))
LOW_RANGE = at((493.3, 655), (545, 655), (531, 688), (526.4, 694.3), (517.1, 687.5), (510, 684), (492.4, 673))
OLD_MANSION = at((505, 706.3), (519.6, 706.3), (521.6, 706.8), (524, 710), (531, 712.6), (553, 722), (545, 740), (505, 735))


def town_hall(mesh: Mesh, terrain, building, block_):
    court = float(terrain.height(at((468, 680)))[0]) + 0.1
    left = building.footprint
    for outline, gutter, rise, style, storeys, old in ((COURT_WINGS, court + GUTTER, 4.4, PALACE, 2, False), (LOW_RANGE, 18.0, 2.4, PALACE, 2, False),
                                                       (OLD_MANSION, 21.2, 6.2, NOBLE, 3, True), (None, 23.0, 3.4, PALACE, 3, False)):
        shape = left if outline is None else shapely.intersection(left, shapely.Polygon(outline))
        left = left if outline is None else shapely.difference(left, shapely.Polygon(outline))
        for part in polygons(shape):
            if part.area > 8:
                part = shapely.geometry.polygon.orient(part)
                add_hip(mesh, replace(building, footprint=part, gutter=gutter, rise=rise, style=style, old=old, wall=STONE, roof=SLATES, storeys=storeys, fronts=True), block_)

    west, east = at((454.4, 663.5), (457.6, 690.8)), at((478.3, 690.8), (482.6, 662.8))
    back = at((460.2, 694.7), (475.6, 694.4))
    for a, b in (west, east, at((444.1, 663.6), (454.4, 663.5)), at((482.6, 662.8), (493.2, 662.5))):
        dress(mesh, a, b, court)
    dress(mesh, *back, court + 0.48, doors=True, bays=5)
    entrance = Frame(back.mean(0), (0, -1))
    for i in range(3):
        block(mesh, entrance.rectangle(0.3, 3.2 - i * 0.45, -7.4 + i * 0.2, 7.4 - i * 0.2), court - 1, court + 0.16 * (i + 1), BASE)
    for centre in at((458.9, 693.1), (476.9, 692.9)):
        turret(mesh, centre, court)
    for spot, along in (((450.6, 671), (0.1, 1)), ((451.7, 687), (0.1, 1)), ((486.2, 672), (-0.15, 1)), ((483.6, 688), (-0.15, 1)), ((463, 700.4), (1, 0)), ((473, 700.4), (1, 0)), ((500, 700), (1, 0))):
        chimney(mesh, at(spot)[0], np.array(along) / np.linalg.norm(along), court)
    grille(mesh, *at((454.4, 663.5), (482.6, 662.8)), court)
    flags(mesh, Frame(back[0], back[1] - back[0]), court)


def dress(mesh: Mesh, a: np.ndarray, b: np.ndarray, base: float, doors=False, bays=0):
    """A front of the court: round arches below, twin pilasters between tall windows above. The wall runs from a to b with the building to its left."""
    wall = Frame(a, b - a)
    long = np.linalg.norm(b - a)
    bays = bays or max(1, round(long / BAY))
    pitch = long / bays
    foot = base if doors else base + 0.9
    holes = [arch((i + 0.5) * pitch, 0.95, foot, base + 3.2, 0.95) for i in range(bays)]
    prism(mesh, wall, shapely.box(0, base - 1.8, long, base + BAND).difference(shapely.union_all(holes)), -0.5, 0, STONE)
    block(mesh, wall.rectangle(0, long, -0.62, -0.5), base - 1.8, base + 0.7, BASE) if not doors else None
    for hole in holes:
        prism(mesh, wall, hole, -0.12, -0.04, PANE)
    block(mesh, wall.rectangle(0, long, -0.08, 0), base + BAND, base + CORNICE, STONE)
    for low, high, out in ((BAND, BAND + 0.75, 0.62), (CORNICE, CORNICE + 0.5, 0.55), (CORNICE + 0.5, GUTTER + 0.1, 0.95)):
        block(mesh, wall.rectangle(0, long, -out, 0), base + low, base + high, STONE, under=True)
    relief(mesh, wall, long, pitch, bays, base, foot, doors)


@ornament
def relief(mesh: Mesh, wall: Frame, long: float, pitch: float, bays: int, base: float, foot: float, doors: bool):
    line = lambda a, b, size, cover: beam(mesh, *wall.space([a, b]), size, cover)
    for i in range(bays):
        u = (i + 0.5) * pitch
        line((u, -0.14, foot), (u, -0.14, base + 4.1), 0.1, WOOD)
        for z in (base + 3.2, base + 1.9, *((base + 1.0,) if doors else ())):
            line((u - 0.95, -0.14, z), (u + 0.95, -0.14, z), 0.09, WOOD)
        mesh.box(wall([(u, -0.55)])[0], wall.u, 0.42, 0.3, base + 4.0, base + 4.75, STONE)  # keystone
        mesh.box(wall([(u, -0.15)])[0], wall.u, 1.9, 0.5, base + BAND + 0.75, base + BAND + 0.95, STONE)  # sill
        mesh.box(wall([(u, -0.12)])[0], wall.u, 1.9, 0.44, base + CORNICE - 0.55, base + CORNICE - 0.3, STONE)
        low, high = base + BAND + 0.95, base + CORNICE - 0.75
        prism(mesh, wall, shapely.box(u - 0.65, low, u + 0.65, high), -0.14, -0.1, PANE)
        for x in (-0.7, 0, 0.7):
            line((u + x, -0.15, low), (u + x, -0.15, high), 0.14 if x else 0.08, PALE)
        for z in (low + 1.1, low + 2.2, high):
            line((u - 0.7, -0.15, z), (u + 0.7, -0.15, z), 0.08, PALE)
    for i in range(bays + 1):
        for shift in (-0.36, 0.36):
            u = i * pitch + shift
            if not 0.2 < u < long - 0.2:
                continue
            mesh.box(wall([(u, -0.1)])[0], wall.u, 0.44, 0.4, base + BAND + 0.75, base + CORNICE - 0.45, STONE)
            for low, high, size in ((BAND + 0.75, BAND + 1.1, 0.56), (CORNICE - 0.45, CORNICE, 0.6)):
                mesh.box(wall([(u, -0.12)])[0], wall.u, size, 0.5, base + low, base + high, STONE)
        if 0 < i < bays:  # a lantern between two arches
            lathe(mesh, wall([(i * pitch, -0.85)])[0], [(0.05, base + 2.75), (0.13, base + 2.9), (0.2, base + 3.35), (0.03, base + 3.5)], LANTERN, 6)
            line((i * pitch, -0.5, base + 3.6), (i * pitch, -0.85, base + 3.5), 0.05, IRON)
    for u in np.arange(0.4, long - 0.2, 0.62):  # dentils
        mesh.box(wall([(u, -0.62)])[0], wall.u, 0.26, 0.24, base + CORNICE + 0.22, base + CORNICE + 0.5, STONE)


def turret(mesh: Mesh, centre: np.ndarray, base: float):
    """Eight sides on two floors in a corner of the court, under a slate dome."""
    turn = np.pi / 8
    lathe(mesh, centre, [(2.75, base - 1.5), (2.75, base + 0.7), (2.55, base + 0.75), (2.55, base + GUTTER)], STONE, 8, start=turn)
    decorate(mesh, centre, base, turn)


@ornament
def decorate(mesh: Mesh, centre: np.ndarray, base: float, turn: float):
    z = lambda *profile: [(r, base + h) for r, h in profile]
    lathe(mesh, centre, z((2.55, BAND), (2.8, BAND + 0.1), (2.8, BAND + 0.65), (2.55, BAND + 0.75)), STONE, 8, start=turn)
    lathe(mesh, centre, z((2.55, CORNICE), (2.75, CORNICE + 0.1), (3.05, CORNICE + 0.6), (3.05, GUTTER + 0.15), (2.6, GUTTER + 0.2)), STONE, 8, start=turn)
    lathe(mesh, centre, z((2.7, GUTTER + 0.15), (2.75, GUTTER + 1.0), (2.45, GUTTER + 2.1), (1.7, GUTTER + 3.1), (0.75, GUTTER + 3.7), (0.35, GUTTER + 4.0)), SLATES, 8, start=turn)
    lathe(mesh, centre, z((0.35, GUTTER + 3.9), (0.3, GUTTER + 4.4), (0.1, GUTTER + 4.6), (0.22, GUTTER + 4.9), (0.03, GUTTER + 5.2), (0.02, GUTTER + 6.1)), GOLD, 8)
    for side in range(8):
        out = np.array([np.cos(side * np.pi / 4), np.sin(side * np.pi / 4)])
        if out[1] > 0.1:
            continue  # towards the building
        face = Frame(centre + out * 2.55 * np.cos(turn), (-out[1], out[0]))
        for low, spring in ((1.0, 3.2), (BAND + 1.3, CORNICE - 1.5)):
            prism(mesh, face, arch(0, 0.55, base + low, base + spring, 0.55), -0.05, 0.05, PANE)
            for u in (-0.72, 0.72):
                mesh.box(face([(u, 0)])[0], face.u, 0.2, 0.24, base + low - 0.2, base + spring + 0.55, STONE)


@ornament
def chimney(mesh: Mesh, place: np.ndarray, along: np.ndarray, base: float):
    mesh.box(place, along, 1.7, 0.7, base + GUTTER + 1.5, base + GUTTER + 5.6, BRICK)
    mesh.box(place, along, 1.9, 0.9, base + GUTTER + 5.35, base + GUTTER + 5.6, STONE)
    for shift in (-0.5, 0, 0.5):
        lathe(mesh, place + along * shift, [(0.14, base + GUTTER + 5.6), (0.11, base + GUTTER + 6.1)], POT, 6)


def grille(mesh: Mesh, a: np.ndarray, b: np.ndarray, base: float):
    """Iron bars on a low wall between stone pillars. The gate in the middle stands open."""
    fence = Frame(a, b - a)
    long = np.linalg.norm(b - a)
    left, right = long / 2 - 2.9, long / 2 + 2.9
    for u in (0.7, left, right, long - 0.7):
        block(mesh, fence.rectangle(u - 0.45, u + 0.45, -0.45, 0.45), base - 1, base + 3.5, STONE)
        block(mesh, fence.rectangle(u - 0.6, u + 0.6, -0.6, 0.6), base + 3.5, base + 3.8, STONE, under=True)
        lathe(mesh, fence([(u, 0)])[0], [(0.3, base + 3.8), (0.18, base + 4.0), (0.42, base + 4.4), (0.34, base + 4.8), (0.1, base + 5.0), (0.02, base + 5.3)], STONE, 12)
    for low, high in ((1.15, left - 0.45), (right + 0.45, long - 1.15)):
        block(mesh, fence.rectangle(low, high, -0.25, 0.25), base - 1, base + 0.6, BASE)
        bars(mesh, fence, low, high, base + 0.6, base + 2.9)
    for u, turn in ((left + 0.5, 1), (right - 0.5, -1)):
        leaf = Frame(fence([(u, 0)])[0], fence.v)
        bars(mesh, leaf, 0, 2.3, base + 0.15, base + 2.9)
    crest(mesh, fence, left, right, base)


def bars(mesh: Mesh, frame: Frame, u0: float, u1: float, low: float, high: float):
    for z in (low + 0.12, low + 0.8, high - 0.35):
        beam(mesh, *frame.space([(u0, 0, z), (u1, 0, z)]), 0.07, IRON)
    spikes(mesh, frame, u0, u1, low, high)


@ornament
def spikes(mesh: Mesh, frame: Frame, u0: float, u1: float, low: float, high: float):
    for u in np.linspace(u0 + 0.08, u1 - 0.08, max(2, round((u1 - u0) / 0.2))):
        beam(mesh, *frame.space([(u, 0, low), (u, 0, high)]), 0.04, IRON)
        lathe(mesh, frame([(u, 0)])[0], [(0.02, high - 0.02), (0.05, high + 0.06), (0, high + 0.24)], GOLD, 4)


@ornament
def crest(mesh: Mesh, fence: Frame, left: float, right: float, base: float):
    """An arch of ironwork over the gate, with gilded scrolls around the arms of the city."""
    middle, half = (left + right) / 2, (right - left) / 2 - 0.4
    turn = np.linspace(0, np.pi, 13)
    curve = lambda rise, foot: fence.space(np.column_stack([middle - half * np.cos(turn), 0 * turn, foot + rise * np.sin(turn)]))
    tube(mesh, curve(0.9, base + 3.3), 0.05, IRON, 5)
    tube(mesh, curve(1.5, base + 3.5), 0.05, IRON, 5)
    spin = np.linspace(0, 1.6 * np.pi, 11)
    for u in np.linspace(-0.75, 0.75, 6) * half:
        z = base + 3.4 + 1.2 * np.sin(np.arccos(u / half))
        size = np.linspace(0.3, 0.06, len(spin))
        tube(mesh, fence.space(np.column_stack([middle + u + size * np.cos(spin) * np.sign(u), 0 * spin, z + size * np.sin(spin)])), 0.035, GOLD, 4)
    shield = shapely.Polygon([(middle - 0.42, base + 5.6), (middle - 0.42, base + 4.95), (middle, base + 4.5), (middle + 0.42, base + 4.95), (middle + 0.42, base + 5.6)])
    prism(mesh, fence, shield, -0.08, 0.08, GOLD)
    prism(mesh, fence, shield.buffer(-0.08), -0.11, 0.11, FLAG[2])


@ornament
def flags(mesh: Mesh, wall: Frame, base: float):
    """Three flags leaning out over the entrance."""
    for u in (5.0, 7.7, 10.4):
        foot, tip = (u, -0.5, base + BAND + 1.6), (u, -2.4, base + BAND + 4.4)
        beam(mesh, *wall.space([foot, tip]), 0.07, WOOD)
        for i, cover in enumerate(FLAG):  # blown along the wall
            left, right, sway = u + i * 0.6, u + (i + 1) * 0.6, np.sin(np.arange(4) * 1.4) * 0.12
            quad = [point[None] for point in wall.space([(left, tip[1] + sway[i], tip[2] - 1.35), (right, tip[1] + sway[i + 1], tip[2] - 1.35),
                                                         (right, tip[1] + sway[i + 1], tip[2] - 0.1), (left, tip[1] + sway[i], tip[2] - 0.1)])]
            mesh.quads(*quad, cover)
            mesh.quads(*quad[::-1], cover)
