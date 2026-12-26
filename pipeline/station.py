"""The station: a glazed hall by Rudy Ricciotti lying across the tracks since 2020, the building of 1968 beside it, the south halls and the platforms.

Heights were surveyed from the air, the rest was read from photographs.
"""

import numpy as np
import shapely

from buildings import OFFICE
from mesh import CONCRETE, PLASTER, ROOFING, SLABS, Mesh, glowing, ornament, surface
from shapes import Frame, beam, block, lace, lathe, lettering, pitched, railing, slab, steps, tube

# u runs south across the tracks, v eastwards.
HALL = Frame((356380.5, 6689575.3), (34.8, -155.7))
LONG, WIDE = 159.5, 24.5
UNDER, FLOOR, GLASS, RIM, RIDGE = 16.2, 18.0, 23.9, 25.8, 28.1  # altitudes
WELL = (8.2, 16.3)  # both flights from the squares arrive in the middle of the floor
FLIGHTS = {51.5: (12.1, 50.5), 71.9: (12.6, 51.1), 87.9: (6.4, 59.7), 101.6: (5.1, 58.8)}  # stairs to the platforms: their width, where their roof begins
RUN = 17.0  # metres from the hall to the foot of those stairs
STEP = 0.62  # height of the platforms

WHITE, GREY, RAW = surface(PLASTER, 0xE6E4DE), surface(CONCRETE, 0xC9C7C0), surface(CONCRETE, 0xAFACA5)
MEMBRANE, FLOORING, STEEL = surface(PLASTER, 0xE9EBEA), surface(SLABS, 0xC6C1B6), surface(PLASTER, 0x5B6064)
PANES, DARK, WOOD = surface(CONCRETE, 0x8FA3AB), surface(CONCRETE, 0x3B4247), surface(PLASTER, 0xA98A5E)
LAMP, AMBER = glowing(0xEDE6D4), glowing(0xC98A2B)


def ceiling(u, v):
    """Altitude of the roof: it slopes up from all four sides."""
    inside = np.minimum(np.minimum(u, LONG - u), np.minimum(v, WIDE - v))
    return RIM + (RIDGE - RIM) * np.clip(inside / (WIDE / 2), 0, 1)


def hall(mesh: Mesh, terrain, building, block_):
    ground = lambda u, v: float(terrain.height(HALL([(u, v)]))[0]) + 0.12
    middle = Frame(HALL([(0, sum(WELL) / 2)])[0], HALL.u)
    entries = [(3.0, 21.0, ground(3, 12)), (LONG - 3, LONG - 21, ground(LONG - 3, 12))]
    wells = [shapely.box(min(top, top + way * 9), WELL[0], max(top, top + way * 9), WELL[1]) for _, top, _, way in ((*entries[0], -1), (*entries[1], 1))]
    deck = shapely.box(0, 0, LONG, WIDE).difference(shapely.union_all(wells))
    slab(mesh, shapely.transform(deck, HALL), UNDER, FLOOR, GREY, FLOORING)

    for low, top, foot in entries:
        steps(mesh, middle, low, top, (WELL[1] - WELL[0]) / 2, foot, FLOOR, foot - 1, FLOORING)
        for side in (-3.95, 0, 3.95):
            railing(mesh, middle.space([(low, side, foot), (top, side, FLOOR)]), (0.55, 1.05), STEEL, 0.06)
        back = top + np.sign(low - top) * 9
        railing(mesh, HALL.space([(top, WELL[0] - 0.1, FLOOR), (back, WELL[0] - 0.1, FLOOR), (back, WELL[1] + 0.1, FLOOR), (top, WELL[1] + 0.1, FLOOR)]), (0.55, 1.1), STEEL)

    for u in (14, 33, 51.5, 71.9, 87.9, 101.6, 117, 133, 148):  # round pillars between the tracks
        for v in (3.2, WIDE - 3.2):
            lathe(mesh, HALL([(u, v)])[0], [(0.55, ground(u, v) - 1), (0.55, UNDER)], WHITE, 14)
    for u, (width, end) in FLIGHTS.items():
        base = ground(u, 34)
        block(mesh, HALL.rectangle(u - width / 2, u + width / 2, -4, end), base - 0.6, base + STEP, GREY)
        flight(mesh, u, base + STEP)

    gaps = [0, *(edge for u in FLIGHTS for edge in (u - 1.9, u + 1.9)), LONG]
    walls = [((0, 0), (LONG, 0)), ((0, 0), (0, WIDE)), ((LONG, 0), (LONG, WIDE)), *(((a, WIDE), (b, WIDE)) for a, b in zip(gaps[::2], gaps[1::2]))]
    for a, b in walls:
        railing(mesh, HALL.space([(*a, FLOOR), (*b, FLOOR)]), (0.5, 1.1), WHITE, 0.08, 2.45)
    for u0, u1, v0, v1 in ((-0.3, 0.3, -0.3, WIDE + 0.3), (LONG - 0.3, LONG + 0.3, -0.3, WIDE + 0.3), (0, LONG, -0.3, 0.3), (0, LONG, WIDE - 0.3, WIDE + 0.3)):
        block(mesh, HALL.rectangle(u0, u1, v0, v1), GLASS, RIM - 0.2, WHITE, under=True)

    dice = np.random.default_rng(2020)
    for u in 9 + np.arange(9) * 17.7:
        for v in (5.0, WIDE - 5.0):
            foot = HALL([(u, v)])[0]
            lathe(mesh, foot, [(0.52, FLOOR), (0.44, FLOOR + 1.6), (0.46, FLOOR + 3.4)], WHITE, 12)
            branches(mesh, u, v, dice)
            if abs(v - sum(WELL) / 2) > 5 and 24 < u < LONG - 24:  # a round bench
                lathe(mesh, foot, [(1.25, FLOOR), (1.25, FLOOR + 0.45), (0.5, FLOOR + 0.46)], WOOD, 16)
    envelope(mesh)


@ornament
def envelope(mesh: Mesh):
    """Mullions, the white roof, what hangs below it, and the pierced canopy all around."""
    line = lambda a, b, size, cover: beam(mesh, *HALL.space([a, b]), size, cover)
    for v in (0, WIDE):
        for u in np.linspace(0, LONG, 66):
            line((u, v, FLOOR), (u, v, GLASS), 0.09, WHITE)
        line((0, v, 21.2), (LONG, v, 21.2), 0.09, WHITE)
    for u in (0, LONG):
        for v in np.linspace(0, WIDE, 11):
            line((u, v, FLOOR), (u, v, GLASS), 0.09, WHITE)
        line((u, 0, 21.2), (u, WIDE, 21.2), 0.09, WHITE)

    half, out = WIDE / 2, 0.8
    corners = [(-out, -out, RIM), (LONG + out, -out, RIM), (LONG + out, WIDE + out, RIM), (-out, WIDE + out, RIM)]
    a, b, c, d, north, south = HALL.space([*corners, (half, half, RIDGE), (LONG - half, half, RIDGE)])
    for face in ((a, b, south, north), (c, d, north, south), (b, c, south), (d, a, north)):
        face = np.array(face)
        for part in (face[:3], face[[0, 2, 3]] if len(face) == 4 else face[:0]):
            if len(part):
                mesh.add(part[None], MEMBRANE)
                mesh.add(part[None, ::-1] - [0, 0, 0.25], MEMBRANE)
    for start, end in zip((a, b, c, d), (b, c, d, a)):
        drop = np.array([0, 0, 0.25])
        mesh.quads((start - drop)[None], (end - drop)[None], end[None], start[None], WHITE)
    for u in np.linspace(half + 4, LONG - half - 4, 12):
        mesh.box(HALL([(u, half - 1.5)])[0], HALL.u, 2.4, 1.3, RIDGE - 0.5, RIDGE + 0.35, WHITE)

    joints = np.linspace(0, LONG, 37)  # triangles of thin bars under the roof
    for i, (now, then) in enumerate(zip(joints, joints[1:])):
        for side in (0, WIDE):
            start, end = (now, then) if i % 2 else (then, now)
            line((start, side, float(ceiling(start, side)) - 0.5), (end, half, float(ceiling(end, half)) - 0.5), 0.13, WHITE)
    line((half, half, RIDGE - 0.5), (LONG - half, half, RIDGE - 0.5), 0.2, WHITE)
    for u in np.arange(6, LONG - 5, 8.85):
        for v in (8.6, WIDE - 8.6):
            z = float(ceiling(u, v)) - 0.75
            mesh.quads(*HALL.space([(u + x, v + y, z) for x, y in ((-1.6, 0.12), (1.6, 0.12), (1.6, -0.12), (-1.6, -0.12))])[:, None], LAMP)
    for u, way in ((40.0, -1), (LONG - 40, 1)):  # departures
        board = Frame(HALL([(u, half)])[0], HALL.v * way)
        block(mesh, board.rectangle(-3, 3, -0.15, 0.15), 21.9, 24.2, DARK, under=True)
        for side in (-1, 1):
            face = Frame(board.origin, board.u * side)
            lettering(mesh, "DEPARTS", *face([(-2.7, -0.2), (-0.6, -0.2)]), 23.75, WHITE)
            for row in range(4):
                for low, high in ((-2.7, -1.9), (-1.6, 1.0), (1.9, 2.6)):
                    mesh.quads(*face.space([(x, -0.17, 22.15 + row * 0.38 + z) for x, z in ((low, 0), (high, 0), (high, 0.17), (low, 0.17))])[:, None], AMBER)

    canopy = shapely.box(-2.6, -6.4, LONG + 2.6, WIDE + 5).difference(shapely.box(0.3, -0.3, LONG - 0.3, WIDE + 0.3))
    pierced = shapely.transform(lace(canopy, 1.9, 0.3), HALL)
    for part in shapely.get_parts(pierced):
        if part.area > 1:
            slab(mesh, part, RIM - 0.95, RIM - 0.65, WHITE)
    for u in np.linspace(0, LONG, 19):
        line((u, -6.2, RIM - 0.8), (u, 0, RIM - 1.3), 0.16, WHITE)
        line((u, WIDE + 4.8, RIM - 0.8), (u, WIDE, RIM - 1.3), 0.16, WHITE)


@ornament
def branches(mesh: Mesh, u: float, v: float, dice: np.random.Generator):
    """A pillar opens like a tree and carries the roof."""
    for i in range(6):
        turn = i * np.pi / 3 + dice.uniform(-0.25, 0.25)
        reach, start = dice.uniform(3.2, 4.0), FLOOR + dice.uniform(2.6, 3.4)
        at = lambda far, bend=0.0: (u + far * np.cos(turn + bend), v + far * np.sin(turn + bend))
        top = lambda far, bend=0.0: float(ceiling(*at(far, bend))) - 0.45
        rise = lambda share: start + (top(reach) - start) * share
        tube(mesh, HALL.space([(*at(0.1), start - 0.4), (*at(0.55), rise(0.3)), (*at(1.5), rise(0.68)), (*at(reach), top(reach))]), np.array([0.3, 0.25, 0.18, 0.1]), WHITE, 7)
        for bend in (-0.42, 0.42):
            tube(mesh, HALL.space([(*at(1.3), rise(0.6)), (*at(2.6, bend * 0.8), rise(0.88)), (*at(reach + 0.6, bend), top(min(reach + 0.6, 4.4), bend))]), np.array([0.14, 0.11, 0.07]), WHITE, 5)


def flight(mesh: Mesh, u: float, low: float):
    """Covered stairs from the hall down to a platform."""
    way = Frame(HALL([(u, WIDE)])[0], HALL.v)
    steps(mesh, way, RUN, 0, 1.8, low, FLOOR, low - 0.3, GREY)
    for side in (-1.75, 1.75):
        railing(mesh, way.space([(0, side, FLOOR), (RUN, side, low)]), (0.5, 1.05), STEEL)
        for along in np.linspace(0, RUN, 6):
            z = FLOOR + (low - FLOOR) * along / RUN
            beam(mesh, *way.space([(along, side, z), (along, side, z + 2.9)]), 0.1, WHITE)
    cover = [(0, FLOOR), (RUN + 0.6, low - 0.3)]
    for lift_, order in ((3.05, (0, 1, 2, 3)), (2.85, (3, 2, 1, 0))):
        points = way.space([(cover[0][0], -2, cover[0][1] + lift_), (cover[1][0], -2, cover[1][1] + lift_), (cover[1][0], 2, cover[1][1] + lift_), (cover[0][0], 2, cover[0][1] + lift_)])
        mesh.quads(*(points[i][None] for i in order), MEMBRANE)


def front(mesh: Mesh, terrain, building, block_):
    """The north building: a dark glazed storey with the name of the station, over a lighter one at street level."""
    ring = shapely.get_coordinates(shapely.geometry.polygon.orient(building.footprint).exterior)[:-1]
    upper = shapely.get_coordinates(shapely.geometry.polygon.orient(building.footprint.buffer(0.5, join_style="mitre")).exterior)[:-1]
    block(mesh, ring, building.base, 12.6, PANES, OFFICE, 3.6, 1)
    block(mesh, upper, 12.6, 18.1, DARK, OFFICE, 3.0, 1, lid=surface(ROOFING, 0x7E807F), under=True)
    face = Frame((356483.8, 6689592.2), (-78.1, -17.3))  # u runs west along the square, v into the building
    for low, high, out in ((12.5, 13.3, 0.9), (17.4, 18.4, 0.9)):
        block(mesh, face.rectangle(-0.6, 80.6, -out, 0), low, high, GREY, under=True)
    lettering(mesh, "GARE DE NANTES", *face([(23, -0.95), (57, -0.95)]), 14.1, WHITE)
    block(mesh, face.rectangle(5, 77, -6, -0.4), 11.6, 11.85, PANES, under=True)
    for u in np.arange(6, 77, 10):
        place = face([(u, -5.4)])[0]
        lathe(mesh, place, [(0.14, float(terrain.height(place[None])[0]) - 0.5), (0.14, 11.6)], STEEL, 8)
        beam(mesh, *face.space([(u, -5.4, 11.95), (u, -0.4, 13.0)]), 0.1, STEEL)


def wing(mesh: Mesh, terrain, building, block_):
    """The south halls: glass under a white membrane in narrow folds."""
    ring = shapely.get_coordinates(shapely.geometry.polygon.orient(building.footprint).exterior)[:-1]
    block(mesh, ring, building.base, 13.9, PANES, OFFICE, 3.4, 1, lid=MEMBRANE)
    box = shapely.get_coordinates(shapely.geometry.polygon.orient(shapely.minimum_rotated_rectangle(building.footprint)))
    sides = np.diff(box, axis=0)
    first = int(np.argmax(np.linalg.norm(sides[:2], axis=1)))
    long, short = np.linalg.norm(sides[first]), np.linalg.norm(sides[first + 1])
    along, across = sides[first] / long, sides[first + 1] / short
    folds = round(long / 6.4)
    for i in range(folds):
        fold = Frame(box[first] + along * long * (i + 0.5) / folds, across)
        pitched(mesh, fold, -0.9, short + 0.9, long / folds / 2, 14.2, 15.5, MEMBRANE, WHITE)
    slab(mesh, shapely.Polygon(Frame(box[first], along).rectangle(-0.3, long + 0.3, -0.9, short + 0.9)), 13.9, 14.2, WHITE)


def shelter(mesh: Mesh, terrain, building, block_):
    """A long roof over a platform, on a row of posts."""
    box = shapely.get_coordinates(shapely.minimum_rotated_rectangle(building.footprint))
    a, b, c = box[:3] if np.linalg.norm(box[1] - box[0]) > np.linalg.norm(box[2] - box[1]) else box[1:4]
    long, wide = np.linalg.norm(b - a), np.linalg.norm(c - b)
    axis = Frame(a + (c - b) / 2, b - a)
    footprint = shapely.geometry.polygon.orient(building.footprint)
    ground = lambda u: float(terrain.height(axis([(u, 0)]))[0]) + 0.12
    if wide > 4:
        levels = [ground(u) for u in np.linspace(0, long, 9)]
        block(mesh, shapely.get_coordinates(footprint.exterior)[:-1], min(levels) - 0.6, float(np.median(levels)) + STEP, GREY)
    top = ground(long / 2) + 3.9
    slab(mesh, footprint, top, top + 0.3, WHITE, surface(ROOFING, 0xA9ABA9))
    for u in np.arange(4, long - 2, 9):
        spread = [-wide / 4, wide / 4] if wide > 9 else [0]
        for v in spread:
            place = axis([(u, v)])[0]
            if building.footprint.contains(shapely.Point(place)):
                lathe(mesh, place, [(0.16, ground(u) - 0.5), (0.16, top)], STEEL, 8)
