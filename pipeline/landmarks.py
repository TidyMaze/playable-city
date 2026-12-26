"""Buildings worth more than a footprint and a height. Each city file says which building gets which shape."""

from collections.abc import Callable
from dataclasses import replace

import numpy as np
import shapely

import station
from buildings import CHURCH, NOBLE, OFFICE, PALACE, TUFFEAU, Block, Building, add_hip
from castle import castle
from ground import Terrain
from halls import halls
from mesh import ASHLAR, CONCRETE, GRASS, PLASTER, ROOFING, RUBBLE, SLABS, SLATE, Mesh, Surface, ornament, polygons, surface, triangulate
from shapes import Frame, arch, beam, block, lathe, lift, pitched, portico, prism, railing, statue, tube
from townhall import town_hall

STONE, SLATES, PALE = TUFFEAU[2], surface(SLATE, 0x4A505B), surface(ASHLAR, 0xDDD6C6)
HOLE = surface(PLASTER, 0x2A2522)
DOOR, RED_DOOR = surface(PLASTER, 0x3B2A20), surface(PLASTER, 0x7C2C27)


def portal(mesh: Mesh, frame: Frame, u: float, v: float, wide: float, tall: float, base: float, cover: Surface, leaves: Surface = DOOR):
    """A porch facing backwards (-u): nested pointed arches around a door."""

    def arch(half, height, n=7):
        """Half-circles meeting in a point, from the bottom right over the top to the bottom left."""
        spring = height - half * 1.6
        t = np.linspace(0, 1, n)
        side = np.column_stack([half * (1 - t ** 2.2), spring + half * 1.6 * np.sin(t * np.pi / 2)])
        return np.concatenate([[(half, 0)], side, side[-2::-1] * [-1, 1], [(-half, 0)]])

    # Seen from the front, "right" is towards -v.
    place = lambda flat, depth: np.column_stack([frame(np.column_stack([np.full(len(flat), u - 0.25 + depth), v - flat[:, 0]])), base + flat[:, 1]])
    front = shapely.Polygon([(-wide / 2 - 0.9, 0), (wide / 2 + 0.9, 0), (wide / 2 + 0.9, tall + 0.4), (0, tall + 3.2), (-wide / 2 - 0.9, tall + 0.4)])
    face = triangulate(front.difference(shapely.Polygon(arch(wide / 2, tall))))
    mesh.add(place(face.reshape(-1, 2), -1.8).reshape(-1, 3, 3), cover)
    outline = shapely.get_coordinates(front.exterior)[:-1]
    outline = outline if shapely.is_ccw(front.exterior) else outline[::-1]
    a, b = outline, np.roll(outline, -1, axis=0)
    mesh.quads(place(b, -1.8), place(a, -1.8), place(a, 0.2), place(b, 0.2), cover)
    steps = 4
    for i in range(steps):
        now, then = (arch(wide / 2 - k * 0.38, tall - k * 0.55) for k in (i, i + 1))
        depth = -1.8 + i * 0.5
        shade = Surface(cover.layer, np.append(cover.tint[:3] * (0.86 - 0.13 * i), 255).astype(np.uint8))  # no light finds its way in there
        mesh.quads(place(now[:-1], depth), place(now[1:], depth), place(now[1:], depth + 0.5), place(now[:-1], depth + 0.5), shade)
        mesh.quads(place(now[:-1], depth + 0.5), place(now[1:], depth + 0.5), place(then[1:], depth + 0.5), place(then[:-1], depth + 0.5), shade)
    door = triangulate(shapely.Polygon(arch(wide / 2 - steps * 0.38, tall - steps * 0.55)))
    mesh.add(place(door.reshape(-1, 2), 0.19).reshape(-1, 3, 3), leaves)


def buttresses(mesh: Mesh, frame: Frame, places, aisle: float, nave: float, ground: float, floor: float, rests: tuple[float, float], cover: Surface = STONE):
    """Flying buttresses on both sides, from the aisle wall up to the nave wall. `rests`: their heights at both ends."""
    low, high = floor + rests[0], floor + rests[1]
    for side in (-1, 1):
        for u in places:
            pier = frame([(u, side * (aisle + 0.6))])[0]
            mesh.box(pier, frame.v, 2.6, 1.2, ground, low + 2.5, cover)
            mesh.box(pier, frame.v, 0.8, 0.8, low + 2.5, low + 6, cover)
            for shift in (-0.35, 0.35):  # both faces of the leaning arch
                quad = list(frame.space([(u + shift, side * v, h) for v, h in ((aisle, low), (nave, high), (nave, high + 2), (aisle, low + 2.3))])[:, None])
                mesh.quads(*(quad if (side > 0) == (shift < 0) else quad[::-1]), cover)
            top = list(frame.space([(u + s, side * v, h) for s, v, h in ((-0.35, aisle, low + 2.3), (0.35, aisle, low + 2.3), (0.35, nave, high + 2), (-0.35, nave, high + 2))])[:, None])
            mesh.quads(*(top if side < 0 else top[::-1]), cover)


def cathedral(mesh: Mesh, terrain: Terrain, building: Building, block_: Block):
    """Nantes cathedral: two flat towers, a high nave with flying buttresses, a transept and a round choir."""
    frame = Frame((355783.5, 6689696.6), (104, 13.5))
    ground = float(terrain.height(frame.rectangle(0, 100, -20, 20)).min()) - 1
    z = lambda height: ground + 1 + height
    nave, aisle = 8.2, 18.5

    for side in (-1, 1):
        centre = side * 10.3
        low, high = centre - 5.6, centre + 5.6
        block(mesh, frame.rectangle(0, 13, low, high), ground, z(16), PALE)
        block(mesh, frame.rectangle(0.2, 12.8, low + 0.2, high - 0.2), z(16), z(61), PALE, CHURCH, 5.6, 3)
        for level in (15.6, 30.6, 45.6, 60.4):
            block(mesh, frame.rectangle(-0.35, 13.35, low - 0.35, high + 0.35), z(level), z(level + 0.7), PALE)
        block(mesh, frame.rectangle(-0.2, 13.2, low - 0.2, high + 0.2), z(61), z(62.6), PALE)
        for u in (0, 13):
            for v in (low, high):
                for top, size in ((24, 2.6), (44, 2.1), (57, 1.6)):
                    mesh.box(frame([(u, v)])[0], frame.u, size, size, ground, z(top), PALE)
                lathe(mesh, frame([(u, v)])[0], [(0.75, z(57)), (0.7, z(63)), (0.95, z(63.3)), (0.05, z(69))], PALE, 4, start=np.pi / 4)
        portal(mesh, frame, 0, centre, 5.6, 10.5, z(0), PALE, RED_DOOR)
    block(mesh, frame.rectangle(1, 13, -4.8, 4.8), ground, z(15), PALE)
    block(mesh, frame.rectangle(1.6, 13, -4.8, 4.8), z(15), z(41), PALE, CHURCH, 9.6, 1)
    block(mesh, frame.rectangle(1.1, 13, -4.8, 4.8), z(41), z(42.2), PALE)
    pitched(mesh, frame, 1.7, 13, 4.8, z(42.2), z(53), SLATES, PALE)  # the gable between the towers
    for height in (16.8, 42.2):  # balustrades
        beam(mesh, *frame.space([(1.2, -4.7, z(height + 1.2)), (1.2, 4.7, z(height + 1.2))]), 0.22, PALE)
        for v in np.linspace(-4.5, 4.5, 13):
            beam(mesh, *frame.space([(1.2, v, z(height)), (1.2, v, z(height + 1.2))]), 0.16, PALE)
    portal(mesh, frame, 1, 0, 6.8, 13, z(0), PALE, RED_DOOR)

    # Nave and choir stand above the aisles.
    lead = surface(CONCRETE, 0x7E8487)
    block(mesh, frame.rectangle(13, 92, -aisle, aisle), ground, z(18), PALE, CHURCH, 6.2, 1, lid=lead)
    block(mesh, frame.rectangle(10, 92, -nave, nave), z(18), z(38), PALE, CHURCH, 6.2, 1)
    pitched(mesh, frame, 3, 92, nave + 0.5, z(38), z(50), SLATES, PALE)
    block(mesh, frame.rectangle(63, 77, -26, 26), ground, z(38), PALE, CHURCH, 7, 1)
    across = Frame(frame([(70, 0)])[0], frame.v)
    pitched(mesh, across, -26, 26, 7.5, z(38), z(50), SLATES, PALE)
    half = np.linspace(-np.pi / 2, np.pi / 2, 10)
    round_end = lambda radius: frame(np.column_stack([92 + radius * np.cos(half), radius * np.sin(half)]))
    block(mesh, round_end(aisle), ground, z(18), PALE, CHURCH, 6, 1, lid=lead)
    block(mesh, round_end(nave), z(18), z(38), PALE, CHURCH, 2.8, 1)
    rim = lift(round_end(nave + 0.5), z(38))
    tip = np.broadcast_to(lift(frame([(92, 0)]), z(50)), rim[1:].shape)
    mesh.add(np.stack([rim[:-1], rim[1:], tip], 1), SLATES)

    buttresses(mesh, frame, [*np.arange(19.2, 62, 6.2), 83.2, 89.4], aisle, nave, ground, z(0), (21.5, 30), PALE)


def tower_block(mesh: Mesh, terrain: Terrain, building: Building, block_: Block):
    """Tour Bretagne: glass behind close vertical ribs, on a wide base. Its roof is a lookout behind a rail too high to jump over."""
    ring = shapely.get_coordinates(shapely.simplify(building.footprint, 1.6).exterior)[:-1]
    top = building.gutter
    glass, rib = surface(CONCRETE, 0x9FA3A3), surface(CONCRETE, 0xB9B7AF)
    floors = round((top - building.floor) / 3.35)
    block(mesh, ring, building.base, top, glass, OFFICE, 2.6, floors)
    for a, b in zip(ring, np.roll(ring, -1, axis=0)):
        length = np.linalg.norm(b - a)
        along = (b - a) / length
        for at in np.linspace(0, length, max(2, round(length / 2.6) + 1)):
            mesh.box(a + along * at + np.array([along[1], -along[0]]) * 0.15, along, 0.4, 0.7, building.base, top + 1.2, rib)
    crown = np.array(shapely.get_coordinates(building.footprint.buffer(-3.5, join_style="mitre").simplify(1.5).exterior)[:-1])
    crown = crown if shapely.is_ccw(shapely.LinearRing(crown)) else crown[::-1]
    block(mesh, crown, top, top + 7, rib, lid=surface(SLABS, 0xA9A59B))
    edge = np.array(shapely.Polygon(crown).buffer(-0.2, join_style="mitre").exterior.coords)[::-1]
    ornament(railing)(mesh, lift(edge, top + 7), (0.45, 0.9, 1.4), surface(PLASTER, 0x4A4F52), 0.05, 1.6)
    edge = np.array(shapely.geometry.polygon.orient(shapely.Polygon(crown).buffer(-0.35, join_style="mitre")).exterior.coords)
    # Glass behind the bars, or they would serve as a ladder. Seen from outside only, so that it does not hide the city.
    mesh.quads(lift(edge[:-1], top + 7), lift(edge[1:], top + 7), lift(edge[1:], top + 9.2), lift(edge[:-1], top + 9.2), glass)
    mast = np.array(building.footprint.centroid.coords[0])
    lathe(mesh, mast, [(0.7, top + 7), (0.5, top + 18), (0.15, top + 30)], surface(PLASTER, 0xB04A3A), 8)


def theatre(mesh: Mesh, terrain: Terrain, building: Building, block_: Block):
    """Theatre Graslin: eight Corinthian columns under eight muses, taking the front of the building."""
    frame = Frame((354894.7, 6689204.0), (-0.08, -0.997))
    front = shapely.Polygon(frame.rectangle(0, 8, -14, 14))
    body = max(polygons(shapely.difference(building.footprint, front)), key=lambda part: part.area)
    base = float(terrain.height(frame([(5, 0)]))[0]) + 0.6
    add_hip(mesh, replace(building, footprint=body, gutter=base + 13.6, rise=5, style=NOBLE, old=False, wall=STONE, roof=SLATES, storeys=3, fronts=True), block_)
    portico(mesh, frame, 11.8, 4.7, base, 10.4, 8, STONE)
    for v in np.linspace(-11, 11, 8):
        statue(mesh, frame([(3.9, v)])[0], base + 12.6, 1.25, STONE)
    block(mesh, frame.rectangle(-0.5, 1.2, -11.8, 11.8), base + 12.5, base + 15.2, STONE)


def courthouse(mesh: Mesh, terrain: Terrain, building: Building, block_: Block):
    """Palais de justice by Jean Nouvel: a black steel grid, and a great roof on fifteen thin columns towards the river."""
    frame = Frame((354908.1, 6688610.6), (-0.0943, 0.9955))
    half, deep = 57.2, 81.0
    ground = float(terrain.height(frame.rectangle(-deep, 0, -half, half)).min()) - 1
    top = building.floor + 21.4
    black, glass = surface(CONCRETE, 0x2C2E31), surface(CONCRETE, 0x3A3E42)
    block(mesh, frame.rectangle(-deep, 0, -half, half), top - 1.6, top, black, lid=surface(CONCRETE, 0x74787C), under=True)
    block(mesh, frame.rectangle(-deep + 1, -14, -half + 1, half - 1), ground, top - 1.6, glass, OFFICE, 4, 5)
    for v in np.linspace(-half + 1.2, half - 1.2, 15):
        lathe(mesh, frame([(-1.4, v)])[0], [(0.34, ground), (0.34, top - 1.6)], black, 10)
    sides = [((-14, -half + 1), (-14, half - 1)), ((-deep + 1, -half + 1), (-deep + 1, half - 1)), ((-deep + 1, -half + 1), (-14, -half + 1)), ((-deep + 1, half - 1), (-14, half - 1))]
    for a, b in (np.array(side, float) for side in sides):
        count = round(np.linalg.norm(b - a) / 8)
        for i in range(count + 1):
            beam(mesh, *frame.space([(*(a + (b - a) * i / count), z) for z in (ground, top - 1.6)]), 0.55, black)
        for level in np.linspace(building.floor + 4, top - 1.6, 5):
            beam(mesh, *frame.space([(*a, level), (*b, level)]), 0.4, black)


def museum(mesh: Mesh, terrain: Terrain, building: Building, block_: Block):
    """Musee d'arts: a white stone palace lit from above through glass roofs."""
    pale = surface(ASHLAR, 0xD8CDB6)
    glazed = surface(CONCRETE, 0xA4B9C0)
    gutter = building.floor + 15.5
    add_hip(mesh, replace(building, gutter=gutter, rise=4.5, style=PALACE, old=False, wall=pale, roof=glazed, storeys=2, fronts=True), block_)
    for ring in (building.footprint.exterior,):
        points = shapely.get_coordinates(ring)
        for a, b in zip(points[:-1], points[1:]):
            length = np.linalg.norm(b - a)
            if length > 4:
                along = (b - a) / length
                out = np.array([along[1], -along[0]])
                mesh.box((a + b) / 2 + out * 0.3, along, length + 0.6, 0.7, gutter - 1.1, gutter + 0.5, pale)
                for at in np.arange(3.6, length - 2, 7.2):
                    mesh.box(a + along * at + out * 0.12, along, 0.9, 0.4, building.base, gutter - 1.1, pale)
    frame = Frame((356065.2, 6689795.5), (0.456, -0.89))  # between both wings
    portico(mesh, frame, 9.5, 3.4, float(terrain.height(frame([(4, 0)]))[0]) + 0.6, 11.5, 6, pale, rise=3.6)


def basilica(mesh: Mesh, terrain: Terrain, building: Building, block_: Block):
    """Saint-Nicolas: a tall neo-gothic nave behind a single tower, whose spire reaches 85 m."""
    frame = Frame((355244.4, 6689384.2), (0, 1))
    ground = float(terrain.height(frame.rectangle(0, 78, -16, 16)).min()) - 1
    z = lambda height: ground + 1 + height
    nave, aisle, lead = 5.2, 14.6, surface(CONCRETE, 0x7E8487)
    block(mesh, frame.rectangle(4, 58, -aisle, aisle), ground, z(13.5), STONE, CHURCH, 6, 1, lid=lead)
    block(mesh, frame.rectangle(4, 58, -nave, nave), z(13.5), z(26), STONE, CHURCH, 6, 1)
    pitched(mesh, frame, 9, 58, nave + 0.4, z(26), z(33), SLATES, STONE)
    block(mesh, frame.rectangle(34, 44.5, -16.4, 16.4), ground, z(26), STONE, CHURCH, 6, 1)
    pitched(mesh, Frame(frame([(39.2, 0)])[0], frame.v), -16.4, 16.4, 5.6, z(26), z(33), SLATES, STONE)
    half = np.linspace(-np.pi / 2, np.pi / 2, 9)
    apse = lambda radius: frame(np.column_stack([58 + radius * np.cos(half), radius * np.sin(half)]))
    block(mesh, apse(aisle), ground, z(13.5), STONE, CHURCH, 5.7, 1, lid=lead)
    block(mesh, apse(nave), z(13.5), z(26), STONE, CHURCH, 2.1, 1)
    rim = lift(apse(nave + 0.4), z(26))
    mesh.add(np.stack([rim[:-1], rim[1:], np.broadcast_to(lift(frame([(58, 0)]), z(33)), rim[1:].shape)], 1), SLATES)
    buttresses(mesh, frame, [10.5, 16.5, 22.5, 28.5, 50, 56], aisle, nave, ground, z(0), (15.5, 22))
    lathe(mesh, frame([(39.2, 0)])[0], [(1.1, z(31)), (1.0, z(37)), (0.1, z(48))], SLATES, 8)

    # The tower over the main door.
    block(mesh, frame.rectangle(0, 10, -5, 5), ground, z(17), STONE)
    block(mesh, frame.rectangle(0.2, 9.8, -4.8, 4.8), z(17), z(47), STONE, CHURCH, 4.8, 2)
    for level in (16.6, 31.8, 46.6):
        block(mesh, frame.rectangle(-0.35, 10.35, -5.35, 5.35), z(level), z(level + 0.7), STONE)
    lathe(mesh, frame([(5, 0)])[0], [(4.7, z(47.3)), (4.5, z(51)), (0.12, z(84)), (0, z(85))], surface(ASHLAR, 0xB9AE97), 8, start=np.pi / 8)
    for u in (0, 10):
        for v in (-5, 5):
            place = frame([(u, v)])[0]
            for top, size in ((22, 2.4), (38, 1.9), (47, 1.5)):
                mesh.box(place, frame.u, size, size, ground, z(top), STONE)
            lathe(mesh, place, [(0.95, z(47)), (0.9, z(52)), (0.05, z(60))], STONE, 8)
    portal(mesh, frame, 0, 0, 5.6, 11, z(0), STONE)
    for v in (-10, 10):
        portal(mesh, frame, 4, v, 3.6, 7, z(0), STONE)


def domed_church(mesh: Mesh, terrain: Terrain, building: Building, block_: Block):
    """Notre-Dame-de-Bon-Port: a square church under a great ribbed dome, 46 m high."""
    centre = np.array([354371.0, 6688897.6])
    ground = float(terrain.height(centre[None])[0])
    zinc, gold = surface(CONCRETE, 0x7C858D), surface(PLASTER, 0xB59A55)
    add_hip(mesh, replace(building, gutter=ground + 14.8, rise=3, style=NOBLE, old=False, wall=STONE, roof=zinc, storeys=2, fronts=True), block_)
    at = lambda profile: [(r, ground + h) for r, h in profile]
    lathe(mesh, centre, at([(10.4, 12), (10.4, 16.5), (9.6, 16.8), (9.6, 25), (10.6, 25.6), (10.6, 26.6), (9.7, 26.7)]), STONE, 32)
    dome = [(9.7, 26.7), (9.5, 29), (8.7, 32), (7.2, 35), (5.0, 37.6), (2.4, 39.2)]
    lathe(mesh, centre, at(dome), surface(SLATE, 0x59616B), 32)
    lathe(mesh, centre, at([(2.6, 39), (2.6, 39.6), (1.7, 39.8), (1.7, 43), (2.1, 43.3), (1.6, 44), (0.4, 45.2), (0.08, 46.5), (0.05, 49)]), STONE, 16)
    for i in range(16):
        turn = i * np.pi / 8
        way = np.array([np.cos(turn), np.sin(turn)])
        side = np.array([-way[1], way[0]])
        tube(mesh, [[*(centre + way * (r + 0.05)), ground + h] for r, h in dome], 0.24, gold, 6)
        lathe(mesh, centre + way * 9.95, at([(0.5, 16.8), (0.42, 24.4), (0.6, 25)]), STONE, 8)
        middle = np.array([np.cos(turn + np.pi / 16), np.sin(turn + np.pi / 16)])
        mesh.box(centre + middle * 9.55, np.array([-middle[1], middle[0]]), 1.6, 0.3, ground + 18, ground + 23.4, surface(PLASTER, 0x2B343C))
    frame = Frame((354377.9, 6688879.6), (0.32, -0.947))
    portico(mesh, frame, 8, 3.6, float(terrain.height(frame([(5, 0)]))[0]) + 0.6, 10.5, 4, STONE, roof=zinc, rise=3.4)


def belfry_church(mesh: Mesh, terrain: Terrain, building: Building, block_: Block):
    """Sainte-Croix: a baroque front in three stages under the town's old belfry, where lead angels blow their trumpets."""
    front = Frame((355510.4, 6689387.8), (0, -1))  # u along the front, v into the church
    centre, ground = np.array([355515.0, 6689387.8]), building.floor
    lead, gold, dial = surface(CONCRETE, 0x59626A), surface(PLASTER, 0xB59A55), surface(PLASTER, 0xEDE9DC)
    nave = shapely.intersection(building.footprint, shapely.box(355512, 6689370, 355546, 6689410))
    behind = shapely.intersection(building.footprint, shapely.box(355546, 6689370, 355560, 6689410))
    for part, top in ((nave, 21.4), (behind, 16)):
        for piece in polygons(part):
            ring = shapely.get_coordinates(shapely.geometry.polygon.orient(piece.simplify(0.5)).exterior)[:-1]
            block(mesh, ring, building.base, top, STONE, CHURCH, 5.6, 1, lid=surface(CONCRETE, 0x7E8487))
    pitched(mesh, Frame((355512, 6689388.3), (1, 0)), 0, 34.2, 11.6, 21.3, 31.2, SLATES, STONE)

    band = lambda half, low, high, out: block(mesh, front.rectangle(-half, half, -out, 2.6), low, high, STONE, under=True)
    pilasters = lambda places, low, high, wide=0.9: [mesh.box(front([(u, -0.1)])[0], front.u, wide, 0.7, low, high, STONE) for u in places]
    door, window_ = arch(0, 1.6, ground - 1, ground + 4.2, 1.6), arch(0, 1.5, 19.2, 23, 1.5)
    prism(mesh, front, shapely.box(-9.8, building.base, 9.8, 17).difference(door), 0, 2.6, STONE)
    prism(mesh, front, door, 0.7, 0.8, DOOR)
    prism(mesh, front, shapely.Polygon([(-2.8, 16.1), (2.8, 16.1), (0, 17.7)]), -0.7, 0, STONE)  # over the door
    pilasters((-9.2, -6.8, -4.4, 4.4, 6.8, 9.2), building.base, 17)
    pilasters((-2.4, 2.4), building.base, 16.1, 0.6)
    band(10.2, 17, 18.2, 0.8)
    prism(mesh, front, shapely.box(-9.4, 18.2, 9.4, 25).difference(window_), 0, 2.6, STONE)
    prism(mesh, front, window_, 0.6, 0.7, HOLE)
    pilasters((-8.8, -7.2, -3.4, 3.4, 7.2, 8.8), 18.2, 25)
    band(9.8, 25, 26, 0.8)
    turn = np.linspace(0, np.pi, 17)
    prism(mesh, front, shapely.Polygon([(-7, 26), (7, 26), *zip(7 * np.cos(turn), 26 + 3.4 * np.sin(turn))]), -0.6, 1.2, STONE)
    prism(mesh, front, shapely.Polygon(np.column_stack([0.9 * np.cos(2 * turn), 27.6 + 0.65 * np.sin(2 * turn)])), -0.7, -0.6, HOLE)
    for side in (-1, 1):  # scrolls between the wide stage and the narrow one
        bend = np.linspace(0, 1, 9)
        prism(mesh, front, shapely.Polygon([(side * 5, 26), (side * 9.4, 26), *zip(side * (9.4 - 4 * bend), 26 + 6 * bend ** 2.2)]).buffer(0), 0.2, 2.2, STONE)
        for u, low in ((9.1, 26), (5.1, 36.3)):
            lathe(mesh, front([(side * u, 0.9)])[0], [(0.6, low), (0.6, low + 0.7), (0.3, low + 0.9), (0.75, low + 1.6), (0.6, low + 2.2), (0.1, low + 2.7)], STONE, 12)
        for u, low, size in ((5.4, 20.2, 1.5), (3.9, 30.4, 1.3)):  # saints in niches
            prism(mesh, front, arch(side * u, 0.75, low - 0.3, low + 2.4, 0.75), -0.03, 0, HOLE)
            statue(mesh, front([(side * u, -0.25)])[0], low, size, PALE, ahead=(-1.0, 0))
    prism(mesh, front, shapely.box(-5.6, 26, 5.6, 35.4), 0.1, 2.6, STONE)
    pilasters((-5.2, -2.4, 2.4, 5.2), 29, 35.4, 0.7)
    prism(mesh, front, arch(0, 1.5, 29.6, 33, 1.5), 0, 0.1, HOLE)
    for z in np.arange(30, 34, 0.5):
        mesh.box(front([(0, 0)])[0], front.u, 2.7, 0.3, z, z + 0.14, PALE)
    band(6, 35.4, 36.3, 0.7)

    square = Frame(centre, (-1, 0))
    block(mesh, square.rectangle(-3.4, 3.4, -3.4, 3.4), 21, 41.4, STONE)
    block(mesh, square.rectangle(-3.9, 3.9, -3.9, 3.9), 41.4, 42.1, STONE, under=True)
    for out in (square.u, square.v, -square.u, -square.v):  # a clock on every side
        face = Frame(centre + out * 3.4, (-out[1], out[0]))
        circle = lambda radius: shapely.Point(0, 39).buffer(radius)
        for radius, depth, cover in ((1.95, 0.25, STONE), (1.6, 0.3, dial)):
            prism(mesh, face, circle(radius), -0.05, depth, cover)
            prism(mesh, Frame(face.origin, -face.u), circle(radius), -depth, 0.05, cover)
        for angle, long in ((0.9, 1.0), (2.6, 1.35)):
            tip = centre + out * 3.74 + face.u * long * np.cos(angle)
            beam(mesh, [*(centre + out * 3.74), 39], [*tip, 39 + long * np.sin(angle)], 0.14, HOLE)
    lathe(mesh, centre, [(3.2, 42.1), (3.0, 43.4), (3.5, 43.9), (3.5, 44.3), (1.3, 44.3), (1.2, 47.8), (3.2, 48), (3.2, 48.5), (2.7, 48.7), (2.4, 49.7), (1.5, 50.6), (0.7, 51), (0.6, 51.8), (0.1, 52.4), (0.05, 54.4), (0, 54.4)], lead, 24)
    beam(mesh, [*(centre - [0, 0.5]), 53.6], [*(centre + [0, 0.5]), 53.6], 0.1, gold)
    for i in range(8):
        way = np.array([np.cos(i * np.pi / 4), np.sin(i * np.pi / 4)])
        statue(mesh, centre + way * 2.75, 44.3, 1.45, lead, 10, way, raised=True)
        beam(mesh, [*(centre + way * 2.9), 46.7], [*(centre + way * 4.4), 47.2], 0.12, gold)
        lathe(mesh, centre + way * 3.1, [(0.3, 48.4), (0.35, 48.9), (0.05, 49.8)], gold, 8)


def exchange(mesh: Mesh, terrain: Terrain, building: Building, block_: Block):
    """Palais de la Bourse: four Doric columns towards Place du Commerce, ten Ionic ones at the back, statues above both."""
    at = lambda x, y: np.array([355000.0 + x, 6689000.0 + y])
    body = shapely.geometry.polygon.orient(shapely.Polygon([at(144.1, 118.9), at(167.8, 99.7), at(200.1, 139.6), at(176.2, 158.8)]))
    base = float(terrain.height(at(191, 153)[None])[0]) + 0.5
    add_hip(mesh, replace(building, footprint=body, gutter=base + 14.6, rise=5, style=PALACE, old=True, wall=PALE, roof=SLATES, storeys=2, fronts=True), block_)
    ring = shapely.get_coordinates(body.exterior)
    for a, b in zip(ring[:-1], ring[1:]):
        along = (b - a) / np.linalg.norm(b - a)
        for low, high, deep in ((6.9, 7.5, 0.5), (13.7, 14.8, 0.9)):
            mesh.box((a + b) / 2, along, np.linalg.norm(b - a) + deep, deep, base + low, base + high, PALE)
    square, back = Frame(at(188.2, 149.2), (0.627, 0.779)), Frame(at(156, 109.3), (-0.63, -0.777))
    portico(mesh, square, 5.4, 3.4, base, 6.3, 4, PALE)
    for v in np.linspace(-5.1, 5.1, 12):
        mesh.box(square([(3.2, v)])[0], square.v, 0.25, 0.25, base + 7.6, base + 8.5, PALE)
    beam(mesh, *square.space([(3.2, -5.2, base + 8.6), (3.2, 5.2, base + 8.6)]), 0.3, PALE)
    for v in np.linspace(-4.6, 4.6, 4):  # four sailors
        statue(mesh, square([(0.7, v)])[0], base + 14.8, 1.25, STONE, ahead=square.u)
    portico(mesh, back, 14.6, 2.6, base, 11, 10, PALE)
    for v in np.linspace(-13.6, 13.6, 10):
        statue(mesh, back([(1.7, v)])[0], base + 13.3, 1.25, STONE, ahead=back.u)


def stadium(mesh: Mesh, terrain: Terrain, building: Building, block_: Block):
    """La Beaujoire: a wavy concrete ring, high along both sides of the pitch and low behind the goals. Its corners are open."""
    shape = shapely.union_all([b.footprint for b in block_.buildings if b.name in STADIUM]).buffer(1.5).buffer(-1.5)
    outer = shapely.convex_hull(shape)
    middle = np.array([357998.0, 6693768.0])
    hollow = [shapely.Polygon(hole) for part in polygons(shape) for hole in part.interiors]
    inner = max(hollow, key=lambda part: part.area) if hollow else outer.buffer(-32)
    count = 72
    angle = np.linspace(0, 2 * np.pi, count + 1)
    way = np.column_stack([np.cos(angle), np.sin(angle)])
    reach = lambda area: np.array([shapely.length(shapely.intersection(shapely.LineString([middle, middle + w * 200]), area)) for w in way])
    far, close = reach(outer), reach(inner)
    known = np.arange(0, 361, 30)  # heights surveyed from the air, every 30 degrees
    rim = np.interp(np.degrees(angle), known, [20, 18, 14.5, 13.5, 22, 34, 36, 30, 14.5, 13.5, 14.5, 19, 20])
    lip = np.interp(np.degrees(angle), known, [24.5, 21, 15.5, 15, 27, 34, 34.5, 31.5, 16.5, 15, 18, 23, 24.5])
    floor = float(terrain.height(middle[None])[0]) + 0.15
    ring = lambda radius, height: np.column_stack([middle + way * np.broadcast_to(radius, len(way))[:, None], floor + np.broadcast_to(height, len(way))])
    band = lambda low, high, cover, mask=slice(None): mesh.quads(low[:-1][mask], low[1:][mask], high[1:][mask], high[:-1][mask], cover)
    concrete, white, roof = surface(CONCRETE, 0xB4B1A8), surface(CONCRETE, 0xE2E2DE), surface(ROOFING, 0x5C5E60)
    yellow, green = surface(PLASTER, 0xD9B92C), surface(PLASTER, 0x2E7046)

    band(ring(far, rim), ring(close, lip), roof)
    band(ring(close, lip - 0.8), ring(far, rim - 0.8), concrete)
    band(ring(far + 0.4, rim - 1.6), ring(far + 0.4, rim + 0.5), white)
    band(ring(close, lip), ring(close, lip - 0.8), white)
    degrees = np.degrees(angle[:-1]) + 2.5
    closed = np.abs((degrees - 52 + 45) % 90 - 45) > 5.1  # ways in at four corners
    back = far - 7
    split = [close + 0.8 + (back - close - 0.8) * t for t in (0, 0.45, 1)]
    top = np.maximum(rim - 6, 7)
    band(ring(split[0], -1), ring(split[0], 1.3), concrete, closed)  # seen from outside the stand
    mesh.quads(ring(split[0], -1)[1:][closed], ring(split[0], -1)[:-1][closed], ring(split[0], 1.3)[:-1][closed], ring(split[0], 1.3)[1:][closed], concrete)
    band(ring(split[1], 1.3 + (top - 1.3) * 0.42), ring(split[0], 1.3), yellow, closed)
    band(ring(split[2], top), ring(split[1], 1.3 + (top - 1.3) * 0.42), green, closed)
    band(ring(back, -1.5), ring(back, rim - 0.8), concrete, closed)
    mesh.quads(ring(back, top)[1:][closed], ring(back, top)[:-1][closed], ring(back, rim - 0.8)[:-1][closed], ring(back, rim - 0.8)[1:][closed], concrete)
    for i in range(0, count):
        if closed[i] and closed[i - 1]:
            mesh.box(middle + way[i] * (far[i] - 3.6), way[i], 7.6, 0.7, floor - 1.5, floor + rim[i] - 0.8, white)
        elif closed[i] != closed[i - 1]:  # side walls of the ways in
            mesh.box(middle + way[i] * (close[i] + back[i]) / 2, way[i], back[i] - close[i], 0.5, floor - 1, floor + 5, concrete)

    pitch = Frame(middle + [2, 3], (0.129, 0.992))
    level = float(terrain.height(pitch.rectangle(-56, 56, -37, 37)).max()) + 0.16
    block(mesh, pitch.rectangle(-56, 56, -37, 37), level - 0.6, level, surface(GRASS, 0x4F7A34))
    lines = [((-52.5, -34), (52.5, -34)), ((-52.5, 34), (52.5, 34)), ((0, -34), (0, 34))]
    for end in (-52.5, 52.5):
        inside = -np.sign(end)
        lines += [((end, -34), (end, 34)), *(((end, v), (end + inside * deep, v)) for deep, v in ((16.5, -20.2), (16.5, 20.2), (5.5, -9.2), (5.5, 9.2))),
                  ((end + inside * 16.5, -20.2), (end + inside * 16.5, 20.2)), ((end + inside * 5.5, -9.2), (end + inside * 5.5, 9.2))]
        for a, b in (((end, -3.7, 0), (end, -3.7, 2.5)), ((end, 3.7, 0), (end, 3.7, 2.5)), ((end, -3.7, 2.5), (end, 3.7, 2.5))):
            beam(mesh, *pitch.space([(u, v, level + z) for u, v, z in (a, b)]), 0.14, white)
    turn = np.linspace(0, 2 * np.pi, 33)
    circle = np.column_stack([9.15 * np.cos(turn), 9.15 * np.sin(turn)])
    for a, b in [*lines, *zip(circle, circle[1:])]:
        a, b = pitch([a, b])
        mesh.box((a + b) / 2, (b - a) / np.linalg.norm(b - a), np.linalg.norm(b - a), 0.14, level - 0.1, level + 0.02, white)


STADIUM = ("BATIMENT0000000304021997", "BATIMENT0000000304022001")


def nothing(mesh: Mesh, terrain: Terrain, building: Building, block_: Block):
    """Already part of another landmark. "covered" ones still have floodlights around them."""


SHAPES: dict[str, Callable] = {
    "cathedral": cathedral, "tower block": tower_block, "castle": castle, "halls": halls, "belfry church": belfry_church, "exchange": exchange, "theatre": theatre, "courthouse": courthouse, "museum": museum,
    "basilica": basilica, "domed church": domed_church, "stadium": stadium, "town hall": town_hall,
    "station": station.hall, "station front": station.front, "station wing": station.wing, "platform roof": station.shelter, "nothing": nothing, "covered": nothing,
}
