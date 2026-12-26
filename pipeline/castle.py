"""The castle of the dukes of Brittany: moat bridge, gate, ramparts and everything around the courtyard.

Positions and altitudes were read from IGN's footprints, aerial photo and height survey, the rest from photographs.
"""

import numpy as np
import shapely

from buildings import PALACE
from mesh import ASHLAR, CONCRETE, PLASTER, SLABS, SLATE, Mesh, Surface, polygons, surface, triangulate
from shapes import Frame, beam, block, lathe

WHITE, TAN, BUFF = surface(ASHLAR, 0xE4DED0), surface(ASHLAR, 0x9C8B70), surface(ASHLAR, 0xC2B08E)
SLATES, HOLE, BRICK = surface(SLATE, 0x4A505B), surface(PLASTER, 0x2A2522), surface(PLASTER, 0x8F6F5E)
WALK, PAVING, WOOD = surface(CONCRETE, 0x8A857B), surface(SLABS, 0x9A9282), surface(PLASTER, 0x6E4A34)
MOAT, COURT = 3.6, 10.2  # altitudes: below the bottom of the moat, and of the courtyard

at = lambda x, y: np.array([355000.0 + x, 6689000.0 + y])
area = lambda points: shapely.geometry.polygon.orient(shapely.Polygon([at(*p) for p in points]))

# The two wings of the palace: along the courtyard, and to the left away from it.
GOVERNMENT, LODGE = Frame(at(842.3, 445.5), (14, 35)), Frame(at(859.0, 407.7), (-8.6, 29.3))
SMALL, HARNESS = Frame(at(908.1, 414.7), (25.5, 12.7)), Frame(at(915.2, 446.6), (13.8, 43.8))
BRIDGE = Frame(at(836.3, 475.9), (-35, 8.4))  # from the gate to the street
POSTERN = shapely.Polygon(Frame(at(882.1, 402.5), (6.5, -12.2)).rectangle(-9, 4, -1.5, 1.5))  # a way out to the south
YARD = area([(858, 412), (866, 399), (905, 418), (904, 424), (931, 437), (914, 446), (930, 492), (955, 486), (956, 493), (931, 498), (903, 502),
             (903, 495), (897, 482), (886, 490), (888, 508), (866, 508), (852, 496), (849, 487), (857, 481), (842, 445), (850, 438)])
INSIDE = shapely.union_all([YARD.buffer(3), shapely.Polygon(BRIDGE.rectangle(-18, 44, -4, 4))])  # no surveyed road is drawn here
TREES = np.array([[*at(872 + 4.4 * i + 0.5 * k, 456.5 + 4.6 * k), 4.3, 2.9, 0] for k in range(5) for i in range(7)])  # five rows in wooden boxes

# The survey smooths the edges of the courtyard down towards the moat. Level again under the buildings: see Terrain.flatten.
LEVEL = [[*frame([(u, v)])[0], *frame([(u + 1, v)])[0], half, wide, height] for frame, u, v, half, wide, height in (
    (GOVERNMENT, 12.5, 3.5, 25.5, 6.5, 10.1), (LODGE, 15, 2, 15, 5, 10.0), (HARNESS, 23, -9, 23, 6, 9.7), (SMALL, 14.5, 7, 14, 2, 9.3))]


def castle(mesh: Mesh, terrain, building, block_):
    ramparts(mesh)
    gate(mesh)
    palace(mesh)
    outbuildings(mesh)
    for spot in TREES[:, :2]:
        ground = float(terrain.height(spot[None])[0])
        mesh.box(spot, np.array([1.0, 0]), 1.5, 1.5, ground - 0.2, ground + 1.15, WOOD)


corners = lambda area: shapely.get_coordinates(shapely.geometry.polygon.orient(area).exterior)[:-1]


def ramparts(mesh: Mesh):
    round_tower(mesh, at(824.7, 436), 9.3, MOAT, 25.6)
    round_tower(mesh, at(852.6, 387.9), 7.6, MOAT, 17.6, 12.6)
    round_tower(mesh, at(940.6, 430), 7.2, MOAT, 20, 15)
    round_tower(mesh, at(975.5, 492), 14.3, MOAT, 18, 13)
    for crest, wall in (
        (24.6, shapely.Polygon(LODGE.rectangle(-1, 30, 12.5, 17.2))), (24.2, shapely.Polygon(GOVERNMENT.rectangle(-7, 11, 13, 17))),
        (17, area([(859, 407.7), (846.6, 401.7), (850, 394.5), (860.1, 390.1), (908.1, 414.7), (907, 416.9), (866.4, 396.9), (866, 397.7), (862.3, 396.8)])),
        (17, area([(907, 413.5), (934, 426.5), (933, 429.5), (905.5, 417)])),
        (20, area([(940.2, 434.5), (944.4, 437.9), (958.7, 481.6), (959.2, 484.9), (955.1, 485.7), (939.2, 435.8)])),
        # On both sides of the way out to the north.
        (19, area([(903.4, 502.1), (926.4, 499.1), (927.4, 507), (905.9, 508.5)])),
        (19, area([(929.9, 498.6), (956.8, 493.3), (962, 495), (962, 502.9), (954.3, 500.6), (933, 506.3), (930.9, 506.5)])),
        (17, area([(886.2, 505), (904.5, 505), (906, 510.5), (903.8, 511.1), (907, 528.7), (885.6, 522.9), (886.9, 515.7)])),
        (16.6, shapely.LineString([at(*p) for p in ((845.5, 488.5), (849.5, 497.5), (857, 506.5), (866.5, 510.8), (877, 511.8), (888, 509.5))]).buffer(1.6, cap_style="flat")),
    ):
        for part in polygons(wall.difference(POSTERN)):
            rampart(mesh, part, crest)
        for part in polygons(wall.intersection(POSTERN)):
            block(mesh, corners(part), 9.4, 16, TAN, lid=WALK, under=True)
    block(mesh, corners(area([(926.2, 499.1), (930.1, 498.5), (931.1, 506.4), (927.2, 507)])), 12.8, 18, TAN, lid=WALK, under=True)
    block(mesh, corners(area([(925.6, 495.8), (929.7, 495.2), (931.5, 508.4), (927.4, 509)])), MOAT, 9.85, PAVING)


def rampart(mesh: Mesh, area: shapely.Polygon, crest: float):
    """A stone wall, the top standing out on a row of corbels."""
    block(mesh, corners(area), MOAT, crest - 1, TAN, lid=WALK)
    wall = corners(area.buffer(0.5, join_style="mitre"))
    for a, b in zip(wall, np.roll(wall, -1, axis=0)):
        length = np.linalg.norm(b - a)
        if length < 0.3:
            continue
        along = (b - a) / length
        inside = np.array([-along[1], along[0]]) * 0.3
        mesh.box((a + b) / 2 + inside, along, length + 0.1, 0.6, crest - 2.4, crest - 0.6, TAN)
        for spot in np.arange(0.5, length, 1.1):
            mesh.box(a + along * spot + inside * 1.4, along, 0.45, 0.55, crest - 3.3, crest - 2.4, TAN)
        for spot in np.arange(1.7, length - 1, 3.4):
            mesh.box(a + along * spot + inside, along, 2.6, 0.6, crest - 0.6, crest + 0.3, TAN)


def round_tower(mesh: Mesh, centre: np.ndarray, radius: float, base: float, crest: float, belt: float | None = None, upper: Surface = TAN, roof: float | None = None):
    """`belt`: altitude of the corbels, which carry a wider drum up to `crest`. `roof`: altitude of its point; without one, a terrace."""
    belt = belt or crest - 7
    lathe(mesh, centre, [(radius + 0.9, base), (radius + 0.1, base + 5), (radius, belt - 1.2)], TAN, 40)
    lathe(mesh, centre, [(radius, belt - 1.2), (radius, belt)], TAN, 40)
    if roof:
        lathe(mesh, centre, [(radius, belt), (radius + 0.75, belt), (radius + 0.75, belt + 0.5)], TAN, 40)
        lathe(mesh, centre, [(radius + 0.7, belt + 0.5), (radius + 0.7, crest - 0.5), (radius + 1.0, crest - 0.3), (radius + 1.0, crest)], upper, 40)
        lathe(mesh, centre, [(radius + 1.25, crest - 0.1), (radius * 0.55, crest + (roof - crest) * 0.5), (0, roof)], SLATES, 40)
    else:
        lathe(mesh, centre, [(radius, belt), (radius + 0.75, belt), (radius + 0.75, crest - 1.4), (radius + 0.95, crest - 1.3), (radius + 0.95, crest - 0.9), (radius + 0.75, crest - 0.8),
                             (radius + 0.75, crest), (radius - 0.2, crest), (radius - 0.2, crest - 1.1), (0, crest - 1.1)], upper, 40)
        lathe(mesh, centre, [(radius - 0.2, crest - 1.08), (0, crest - 1.08)], WALK, 40)
    around = lambda turn: np.array([np.cos(turn), np.sin(turn)])
    count = round(2 * np.pi * radius / 1.15)
    for i in range(count):
        way = around(2 * np.pi * i / count)
        side = np.array([-way[1], way[0]])
        mesh.box(centre + way * (radius + 0.3), side, 0.5, 0.8, belt - 0.75, belt, TAN)
        mesh.box(centre + way * (radius + 0.12), side, 0.5, 0.45, belt - 1.4, belt - 0.75, TAN)
    for i in range(7):
        for low, tall, wide, shift, out in ((belt + (crest - belt) * 0.42, 1.0, 0.7, 0.2, 0.72), (base + (belt - base) * 0.62, 1.7, 1.2, 0.62, 0.0)):
            way = around(i * 2 * np.pi / 7 + shift)
            window(mesh, centre + way * (radius + out), way, low, wide, tall)


def window(mesh: Mesh, spot: np.ndarray, out: np.ndarray, low: float, wide: float, tall: float, cross=False):
    side = np.array([-out[1], out[0]])
    mesh.box(spot, side, wide + 0.35, 0.16, low - 0.2, low + tall + 0.25, WHITE)
    mesh.box(spot + out * 0.02, side, wide, 0.18, low, low + tall, HOLE)
    if cross:  # stone bars
        mesh.box(spot + out * 0.04, side, 0.13, 0.2, low, low + tall, WHITE)
        mesh.box(spot + out * 0.04, side, wide, 0.2, low + tall * 0.6, low + tall * 0.6 + 0.13, WHITE)


def prism(mesh: Mesh, frame: Frame, shape: shapely.Polygon, v0: float, v1: float, cover: Surface):
    """A shape drawn on an upright plane, as (u, altitude), given a thickness from v0 to v1. Holes go right through."""
    face = triangulate(shape)
    place = lambda flat, v: frame.space(np.column_stack([flat[:, 0], np.full(len(flat), v), flat[:, 1]]))
    mesh.add(place(face.reshape(-1, 2), v0).reshape(-1, 3, 3), cover)
    mesh.add(place(face[:, ::-1].reshape(-1, 2), v1).reshape(-1, 3, 3), cover)
    shape = shapely.geometry.polygon.orient(shape)
    for ring in (shape.exterior, *shape.interiors):
        points = shapely.get_coordinates(ring)
        a, b = points[:-1], points[1:]
        mesh.quads(place(b, v0), place(a, v0), place(a, v1), place(b, v1), cover)


def arch(middle: float, half: float, foot: float, spring: float, rise: float) -> shapely.Polygon:
    turn = np.linspace(0, np.pi, 13)
    return shapely.Polygon([(middle - half, foot), (middle + half, foot), *zip(middle + half * np.cos(turn), spring + rise * np.sin(turn))])


def roofed(mesh: Mesh, frame: Frame, u0: float, u1: float, profile: list, gable: Surface = WHITE):
    """A slate roof along u. `profile` crosses it from one gutter to the other, as (v, altitude)."""
    now, then = (frame.space([(u, v, z) for v, z in profile]) for u in (u0, u1))
    mesh.quads(now[:-1], then[:-1], then[1:], now[1:], SLATES)
    end = triangulate(shapely.Polygon(profile))
    for u, face in ((u1, end), (u0, end[:, ::-1])):
        mesh.add(frame.space([(u, v, z) for v, z in face.reshape(-1, 2)]).reshape(-1, 3, 3), gable)
        for (v, z), (v2, z2) in zip(profile, profile[1:]):  # the stone edge of the gable
            beam(mesh, *frame.space([(u, v, z + 0.1), (u, v2, z2 + 0.1)]), 0.45, gable)


def hipped(mesh: Mesh, frame: Frame, u0: float, u1: float, v0: float, v1: float, gutter: float, ridge: float):
    half = (v1 - v0) / 2
    a, b, c, d = frame.space([(u, v, gutter) for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))])
    e, f = frame.space([(u0 + half * 0.8, v0 + half, ridge), (u1 - half * 0.8, v0 + half, ridge)])
    mesh.quads(a[None], b[None], f[None], e[None], SLATES)
    mesh.quads(c[None], d[None], e[None], f[None], SLATES)
    mesh.add(np.array([[b, c, f], [d, a, e]]), SLATES)


def chimney(mesh: Mesh, frame: Frame, u: float, v: float, low: float, high: float, wide=2.0, cover: Surface = BRICK):
    spot = frame([(u, v)])[0]
    mesh.box(spot, frame.v, wide, 0.9, low, high, cover)
    mesh.box(spot, frame.v, wide + 0.3, 1.2, high - 0.7, high - 0.35, WHITE)
    mesh.box(spot, frame.v, wide * 0.7, 0.4, high, high + 0.5, BRICK)


def dormer(mesh: Mesh, spot: np.ndarray, out: np.ndarray, gutter: float, wide=2.3, tall=3.4):
    """A stone window standing on the wall in front of a steep roof, under a gable between two pinnacles."""
    along = np.array([-out[1], out[0]])
    mesh.box(spot - out * 0.55, along, wide, 1.3, gutter - 0.6, gutter + tall, WHITE)
    window(mesh, spot + out * 0.1, out, gutter + 0.3, wide - 1.0, tall - 0.9, cross=True)
    back = Frame(spot - out * 3, out)
    roofed(mesh, back, 0, 3.2, [(-wide / 2 - 0.15, gutter + tall), (0, gutter + tall + 2.7), (wide / 2 + 0.15, gutter + tall)])
    for side in (-1, 1):
        lathe(mesh, spot + along * side * wide / 2 + out * 0.05, [(0.2, gutter + 0.2), (0.2, gutter + tall + 0.7), (0.02, gutter + tall + 2.3)], WHITE, 4)


def gate(mesh: Mesh):
    """A stone bridge over the moat, and a way in between two towers whose white tops carry low slate cones."""
    for centre in (at(833.2, 465.5), at(840.3, 483.8)):
        round_tower(mesh, centre, 7.0, MOAT, 25, 20.4, WHITE, 29.6)
        west = GOVERNMENT.v
        spot = centre + west * 7.05
        mesh.box(spot, GOVERNMENT.u, 2.6, 0.5, 14.2, 18.6, WHITE)  # a carved panel
        mesh.box(spot + west * 0.1, GOVERNMENT.u, 1.5, 0.5, 14.8, 17.6, BUFF)
    door = arch(25.9, 1.9, COURT + 0.05, 13.0, 1.6)
    prism(mesh, GOVERNMENT, shapely.box(20.5, MOAT, 29.5, 22.5).difference(door), 15.2, 17.4, TAN)
    prism(mesh, GOVERNMENT, shapely.box(23.4, 9.4, 28.4, 17).difference(door), 0.45, 15.2, TAN)

    line = [(-1.2, COURT + 0.05), (34, 10.95), (43.5, 10.6)]  # its road, as (u, altitude)
    raised = lambda by: [(u, z + by) for u, z in line[::-1]]
    side = shapely.Polygon([(-1.2, MOAT), (43.5, MOAT), *raised(0)])
    for middle in (6.5, 17.6, 28.7):
        side = side.difference(arch(middle, 4.2, MOAT - 1, 5.6, 3.3))
    for part in polygons(side):
        prism(mesh, BRIDGE, part, -2.7, 2.7, TAN)
    right, left = (BRIDGE.space([(u, v, z + 0.02) for u, z in line]) for v in (-2.7, 2.7))
    mesh.quads(right[:-1], right[1:], left[1:], left[:-1], PAVING)
    for v in (-2.7, 2.35):
        prism(mesh, BRIDGE, shapely.Polygon([*raised(-0.3)[::-1], *raised(0.95)]).intersection(shapely.box(0, 0, 42, 99)), v, v + 0.35, TAN)


def palace(mesh: Mesh):
    """White stone under steep slates: the government wing over the gate, the great lodge, and the staircase tower between them."""
    wing, foot = GOVERNMENT, COURT - 0.7
    # Five floors of 3.2 m. Over the way in, the lowest two are missing.
    for u0, u1, low, first in ((13, 24, foot, 0), (27.8, 38, foot, 0), (24, 27.8, foot + 6.7, 2)):
        block(mesh, wing.rectangle(u0, u1, 0.6, 15), low, 26, WHITE, PALACE, 3.6, 5, first=first, under=first > 0)
    roofed(mesh, wing, 13, 38, [(0.2, 26), (2, 30.4), (7.8, 34.6), (13.2, 30.4), (15.3, 26)])
    block(mesh, wing.rectangle(-13, 13, 3.4, 13.6), foot, 26, WHITE, PALACE, 3.7, 5)
    roofed(mesh, wing, -13, 13, [(3.0, 26), (8.5, 35.2), (14, 26)])
    for u in (15.4, 19.2, 23, 26.8, 30.6, 34.4):
        dormer(mesh, wing([(u, 0.6)])[0], -wing.v, 26, 1.9, 2.6)
    for u in (-1.5, 2.2, 5.9, 9.6):
        dormer(mesh, wing([(u, 3.4)])[0], -wing.v, 26, 1.9, 2.6)
    for u, v, high in ((13, 7.8, 38.5), (21, 8.5, 38), (38, 7.8, 38.5), (0, 8.5, 38.5)):
        chimney(mesh, wing, u, v, 28, high)

    for middle, half, front in ((14.5, 3.5, 19.4), (34.2, 3.8, 20.4)):  # two high gables behind the towers
        gable = Frame(wing([(middle, 0)])[0], wing.v)
        block(mesh, gable.rectangle(9, front, -half, half), 20, 28.5, WHITE)
        roofed(mesh, gable, 9, front, [(-half - 0.2, 28.5), (0, 38.2), (half + 0.2, 28.5)])
        chimney(mesh, gable, front - 0.6, 0, 35, 41.2, 1.7, WHITE)
        for side in (-1.5, 1.5):
            window(mesh, gable([(front, side)])[0], gable.u, 29.4, 1.1, 1.9, cross=True)
        window(mesh, gable([(front, 0)])[0], gable.u, 33, 0.8, 1.3)
    bell = wing([(24.6, 13.6)])[0]
    lathe(mesh, bell, [(1.0, 29), (1.0, 35.4), (1.3, 35.6), (1.2, 36), (0.8, 37.4), (0.8, 38.6), (0.05, 41.5)], SLATES, 8)

    lodge = LODGE
    block(mesh, lodge.rectangle(-0.5, 30, 1.2, 13), foot, 27, WHITE, PALACE, 3.75, 5)
    roofed(mesh, lodge, -0.5, 30, [(0.8, 27), (7.1, 40.2), (13.4, 27)])
    for i in range(8):
        for v, out in ((1.2, -lodge.v), (13, lodge.v)):
            dormer(mesh, lodge([(1.4 + 3.75 * i, v)])[0], out, 27)
    for u in (0, 9, 18, 27):
        chimney(mesh, lodge, u, 7.1, 34, 43.5, 2.4)

    # The tower of the golden crown: a staircase with open galleries towards the courtyard, and two spires.
    tower = Frame(at(841.8, 437.6), lodge.u)
    block(mesh, tower.rectangle(-3.9, 3.9, -3.9, 3.9), foot, 34, WHITE)
    for z, wider in ((22.4, 0.25), (27.4, 0.25), (32.6, 0.45), (33.4, 0.8)):
        block(mesh, tower.rectangle(-3.9 - wider, 3.9 + wider, -3.9 - wider, 3.9 + wider), z, z + 0.7, WHITE, under=True)
    for out in (tower.u, -tower.v):
        side = np.array([-out[1], out[0]])
        for z in (23.4, 28.4):
            for shift in (-1.75, 1.75):
                spot = tower.origin + out * 3.86 + side * shift
                mesh.box(spot, side, 2.7, 0.2, z, z + 3.0, HOLE)
                for edge in (-0.75, 0, 0.75):
                    lathe(mesh, spot + side * edge * 1.9 + out * 0.2, [(0.13, z), (0.11, z + 3.2)], WHITE, 8)
                mesh.box(spot + out * 0.2, side, 3.0, 0.3, z, z + 0.8, WHITE)
        for z in (12, 16, 19.4):
            window(mesh, tower.origin + out * 3.9, out, z, 1.3, 2.0, cross=True)
        for shift in np.arange(-4.2, 4.3, 1.2):  # battlements
            mesh.box(tower.origin + out * 4.5 + side * shift, side, 0.7, 0.35, 34, 35, WHITE)
    hipped(mesh, tower, -3.9, 3.9, -3.9, 3.9, 34, 38.5)
    for u, high in ((3.1, 45), (-3.1, 43)):
        spot = tower([(u, -3.1)])[0]
        lathe(mesh, spot, [(1.35, 33.6), (1.35, 36.6), (1.6, 36.8)], WHITE, 8)
        lathe(mesh, spot, [(1.65, 36.8), (0.75, 40), (0.04, high)], SLATES, 8)
    horseshoe(mesh, Frame(wing([(6.4, 3.4)])[0], -wing.v))


def horseshoe(mesh: Mesh, porch: Frame):
    """Two curved flights up to a small roofed landing on the first floor. u points away from the wall."""
    top, down = 14.6, COURT - 0.4
    block(mesh, porch.rectangle(0, 2.7, -2.1, 2.1), down, top, WHITE)
    prism(mesh, Frame(porch([(2.75, 0)])[0], -porch.v), arch(0, 0.85, down, 12.4, 0.8), -0.06, 0, HOLE)
    for side in (-1, 1):
        for u in (0.3, 2.45):
            lathe(mesh, porch([(u, side * 1.85)])[0], [(0.2, top), (0.16, top + 2.7), (0.26, top + 2.9)], WHITE, 10)
    block(mesh, porch.rectangle(-0.1, 2.9, -2.3, 2.3), top + 2.9, top + 3.3, WHITE, under=True)
    hipped(mesh, porch, -0.6, 3.2, -2.6, 2.6, top + 3.3, top + 5.6)
    count = 27
    for side in (-1, 1):
        turn = np.linspace(0, np.pi / 2, count + 1)
        # A quarter of an ellipse, from the landing outwards and then away from the wall.
        path = np.column_stack([1.35 + 6.2 * (1 - np.cos(turn)), side * (2.1 + 5.4 * np.sin(turn))])
        for i in range(count):
            a, b = porch(path[i:i + 2])
            along, high = (b - a) / np.linalg.norm(b - a), top - (top - COURT) * (i + 1) / (count + 1)
            out = np.array([-along[1], along[0]])
            mesh.box((a + b) / 2, along, np.linalg.norm(b - a) + 0.12, 2.3, down, high, WHITE)
            for edge in (-1.15, 1.15):
                mesh.box((a + b) / 2 + out * edge, along, np.linalg.norm(b - a) + 0.16, 0.26, down, high + 1.0, WHITE)


def outbuildings(mesh: Mesh):
    """Around the courtyard: the little government, the harness house, the porter's lodge and the old keep."""
    small, harness, foot = SMALL, HARNESS, 8.0
    block(mesh, small.rectangle(0.5, 19, 1.5, 10.5), foot, 19, WHITE, PALACE, 3.6, 3)
    roofed(mesh, small, 0.5, 19, [(1.1, 19), (6, 25.6), (10.9, 19)])
    block(mesh, small.rectangle(19, 29, 0, 11), foot, 23.8, WHITE, PALACE, 3.4, 4)
    roofed(mesh, small, 19, 29, [(-0.4, 23.8), (5.5, 30.6), (11.4, 23.8)])
    for u, v, gutter in ((3.5, 10.5, 19), (9.7, 10.5, 19), (15.9, 10.5, 19), (21.5, 11, 23.8), (26.5, 11, 23.8)):
        dormer(mesh, small([(u, v)])[0], small.v, gutter, 1.9, 2.4)
    for u, high in ((0.6, 28), (19, 33), (28.9, 33)):
        chimney(mesh, small, u, 6, 20, high)

    block(mesh, harness.rectangle(0, 46.2, -17.8, 0), foot, 26.6, BUFF, PALACE, 3.9, 4)
    block(mesh, harness.rectangle(-0.35, 46.55, -18.15, 0.35), 26.2, 26.9, WHITE, under=True)
    hipped(mesh, harness, -0.5, 46.7, -18.3, 0.5, 26.9, 35)

    keep = at(895.5, 500.4)
    lathe(mesh, keep, [(8.0, foot), (7.7, 23.4), (8.3, 24), (8.3, 26.6)], TAN, 8, start=np.pi / 8)
    lathe(mesh, keep, [(8.9, 26.5), (4.4, 30.6), (0, 34.6)], SLATES, 8, start=np.pi / 8)
    for turn, z in ((np.pi, 14), (np.pi, 20), (np.pi * 1.25, 18), (np.pi / 4, 15), (0, 20)):
        way = np.array([np.cos(turn), np.sin(turn)])
        window(mesh, keep + way * 7.25, way, z, 1.3, 1.9, cross=True)

    porter = Frame(at(887.4, 490.5), (9.8, -6.8))
    block(mesh, porter.rectangle(0, 12.2, 0, 9.4), foot, 22.8, WHITE, PALACE, 3.0, 4)
    hipped(mesh, porter, -0.4, 12.6, -0.4, 9.8, 22.8, 31)
    for u in (3.4, 8.8):
        dormer(mesh, porter([(u, 0)])[0], -porter.v, 22.8, 1.7, 2.2)
    for u, v in ((1.8, 7.5), (11.4, 5)):
        chimney(mesh, porter, u, v, 24, 33.4, 1.8)
    spire = porter([(-0.6, 4.4)])[0]
    lathe(mesh, spire, [(1.7, foot), (1.7, 28.2), (1.95, 28.5)], WHITE, 8)
    lathe(mesh, spire, [(2.0, 28.5), (0.9, 32.5), (0.04, 39)], SLATES, 8)
