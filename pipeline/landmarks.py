"""Buildings worth more than a footprint and a height. Each city file says which building gets which shape."""

from collections.abc import Callable
from dataclasses import replace

import numpy as np
import shapely
import shapely.affinity

import station
from buildings import CHURCH, NOBLE, OFFICE, PALACE, TUFFEAU, Block, Building, add_hip
from castle import castle
from churches import DOOR, PALE, RED_DOOR, SLATES, STONE, basilica, buttresses, cathedral, portal
from ground import Terrain
from halls import halls
from mesh import ASHLAR, CONCRETE, GRASS, PLASTER, ROOFING, RUBBLE, SLABS, SLATE, Mesh, Surface, ornament, polygons, surface, triangulate
from shapes import Frame, arch, balustrade, beam, block, column, lathe, lift, panel, pitched, portico, prism, railing, statue, steps, tube, wall
from townhall import town_hall

HOLE = surface(PLASTER, 0x2A2522)


def tower_block(mesh: Mesh, terrain: Terrain, building: Building, block_: Block):
    """Tour Bretagne: brown glass between dark ribs, pale stone on the corners. Its roof is a lookout behind a rail too high to jump over."""
    ring = shapely.get_coordinates(shapely.minimum_rotated_rectangle(building.footprint).exterior)[:-1]
    ring = ring if shapely.is_ccw(shapely.LinearRing(ring)) else ring[::-1]
    top = building.gutter
    glass, rib, pale = surface(CONCRETE, 0x5E5048), surface(CONCRETE, 0x3A3431), surface(CONCRETE, 0xCFC6AE)
    brown, white = surface(CONCRETE, 0x5B4238), surface(CONCRETE, 0xD5D7D6)
    floors = round((top - building.floor) / 3.35)
    block(mesh, ring, building.base, top, glass, OFFICE, 1.8, floors, lid=surface(ROOFING, 0x55524E))
    for a, b in zip(ring, np.roll(ring, -1, axis=0)):
        length = np.linalg.norm(b - a)
        along = (b - a) / length
        out = np.array([along[1], -along[0]])
        for at in (0.6, length - 0.6):
            mesh.box(a + along * at, along, 2.4, 1.2, building.base, top + 0.6, pale)
        for at in np.linspace(1.8, length - 1.8, round((length - 3.6) / 1.8) + 1)[1:-1]:
            mesh.box(a + along * at + out * 0.1, along, 0.28, 0.5, building.base, top + 0.6, rib)
        mesh.box((a + b) / 2 + out * 0.1, along, length, 0.5, top - 0.8, top + 0.8, rib)
    crown = np.array(shapely.get_coordinates(shapely.Polygon(ring).buffer(-3.5, join_style="mitre").exterior)[:-1])
    crown = crown if shapely.is_ccw(shapely.LinearRing(crown)) else crown[::-1]
    block(mesh, crown, top, top + 7, brown, lid=surface(SLABS, 0xA9A59B))
    for a, b in zip(crown, np.roll(crown, -1, axis=0)):  # ribbed metal
        along = (b - a) / np.linalg.norm(b - a)
        for at in np.arange(0.6, np.linalg.norm(b - a), 1.2):
            mesh.box(a + along * at + np.array([along[1], -along[0]]) * 0.05, along, 0.5, 0.24, top, top + 6.6, brown)
    edge = np.array(shapely.Polygon(crown).buffer(-0.2, join_style="mitre").exterior.coords)[::-1]
    ornament(railing)(mesh, lift(edge, top + 7), (0.45, 0.9, 1.4), surface(PLASTER, 0x4A4F52), 0.05, 1.6)
    edge = np.array(shapely.geometry.polygon.orient(shapely.Polygon(crown).buffer(-0.35, join_style="mitre")).exterior.coords)
    # Glass behind the bars, or they would serve as a ladder. Seen from outside only, so that it does not hide the city.
    mesh.quads(lift(edge[:-1], top + 7), lift(edge[1:], top + 7), lift(edge[1:], top + 9.2), lift(edge[:-1], top + 9.2), glass)
    # The white water tank that stands above everything, with its aerials.
    frame = Frame(shapely.Polygon(ring).centroid.coords[0], ring[1] - ring[0])
    side = -1 if (frame([(0, -1)])[0] - frame.origin) @ (-0.6, 0.8) > 0 else 1  # away from the lookout
    block(mesh, frame.rectangle(-2.6, 2.6, side * 1.8 - 1.9, side * 1.8 + 1.9), top + 7, top + 16, white)
    for u, height in ((-1.8, 24), (0.4, 28), (1.9, 21)):
        lathe(mesh, frame([(u, side * 1.8)])[0], [(0.14, top + 16), (0.12, top + height), (0.03, top + height + 2)], surface(PLASTER, 0xB9B4AC), 6)


def theatre(mesh: Mesh, terrain: Terrain, building: Building, block_: Block):
    """Theatre Graslin: a bare wall behind eight Corinthian columns, eight muses on the attic, a flight of steps along the whole front."""
    frame = Frame((354894.7, 6689204.0), (-0.08, -0.997))
    front = shapely.Polygon(frame.rectangle(0, 8, -16.5, 16.5))
    body = max(polygons(shapely.difference(building.footprint, front)), key=lambda part: part.area)
    foot = float(terrain.height(frame([(9, 0)]))[0])
    base, half, deep = foot + 1.6, 12.6, 4.4
    crown = base + 13.3
    add_hip(mesh, replace(building, footprint=body, gutter=crown - 0.3, rise=5, style=NOBLE, old=False, wall=STONE, roof=SLATES, storeys=3, fronts=True), block_)

    face = Frame(frame([(1.05, -16.1)])[0], frame.v)  # along the wall, seen from the square
    doors = [shapely.box(16.1 + v - 1.35, base, 16.1 + v + 1.35, base + 9.6) for v in np.linspace(-7.2, 7.2, 5)]
    wall(mesh, face, shapely.box(0, foot - 1.5, 32.2, crown), doors, STONE, HOLE, 0.9)
    for door in doors:
        for z in (3.4, 6.6):
            panel(mesh, face, shapely.box(door.bounds[0], base + z, door.bounds[2], base + z + 0.18), 0.8, STONE)
    steps(mesh, frame, 9.2, deep + 0.5, 15.2, foot, base, foot - 1.5, STONE)
    block(mesh, frame.rectangle(0, deep + 0.5, -15.2, 15.2), foot - 1.5, base, STONE)
    for side in (-1, 1):  # a lamp on a plinth at both ends of the steps
        block(mesh, frame.rectangle(deep, 9.2, side * 15.7 - 0.5, side * 15.7 + 0.5), foot - 1.5, base + 0.3, STONE)
    leaves = ornament(lathe)
    for v in np.linspace(-half, half, 8):
        at = frame([(deep - 0.8, v)])[0]
        column(mesh, at, base, base + 10.9, 0.56, STONE, 14, along=frame.u)
        for low, wide in ((9.35, 0.62), (9.85, 0.7), (10.3, 0.84)):  # three rows of leaves
            leaves(mesh, at, [(0.5, base + low - 0.1), (wide, base + low + 0.42), (0.5, base + low + 0.45)], STONE, 10)
        statue(mesh, frame([(deep - 0.75, v)])[0], base + 15.4, 1.15, STONE, ahead=frame.u)
        block(mesh, frame.rectangle(deep - 1.2, deep - 0.3, v - 0.45, v + 0.45), base + 13.3, base + 15.4, STONE)
    for out, low, high in ((0, 10.9, 12.5), (0.3, 12.5, 12.8), (0.65, 12.8, 13.3)):
        block(mesh, frame.rectangle(-0.3, deep + out, -half - 0.8 - out, half + 0.8 + out), base + low, base + high, STONE, under=True)
        if out:  # the cornice goes on over both ends of the front
            block(mesh, frame.rectangle(-0.3, 0.7 + out, -16.1 - out, 16.1 + out), base + low, base + high, STONE, under=True)
    ornament(teeth)(mesh, frame, deep + 0.3, half + 1.1, base + 12.5, STONE)
    block(mesh, frame.rectangle(-0.5, deep - 0.5, -half - 0.6, half + 0.6), base + 13.3, base + 14.9, STONE)
    block(mesh, frame.rectangle(-0.5, deep - 1.3, -half, half), base + 14.9, base + 15.9, STONE)


def teeth(mesh: Mesh, frame: Frame, u: float, half: float, top: float, cover: Surface, size=0.28):
    """The row of small blocks under a cornice."""
    for v in np.arange(-half + size, half, size * 2.2):
        mesh.box(frame([(u, v)])[0], frame.v, size, size, top - size, top, cover)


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
    """Musee d'arts: statues in the bays of a palace front, set back between two pavilions, under glass roofs."""
    pale, glazed, pane = surface(ASHLAR, 0xD8CDB6), surface(CONCRETE, 0xA4B9C0), surface(CONCRETE, 0x2F3A40)
    middle = Frame((356070.95, 6689798.25), (0.4505, -0.8928))  # from the middle of the recess towards the street
    foot = float(terrain.height(middle([(7, 0)]))[0])
    base = foot + 1.6
    band, order, top = base + 6.4, base + 7.4, base + 13.6
    gutter = top + 1.5
    add_hip(mesh, replace(building, gutter=gutter, rise=4.5, style=PALACE, old=False, wall=pale, roof=glazed, storeys=2, fronts=True), block_)
    points = shapely.get_coordinates(shapely.simplify(building.footprint, 0.3).exterior)
    points = points if shapely.is_ccw(building.footprint.exterior) else points[::-1]
    for a, b in zip(points[:-1], points[1:]):
        length = np.linalg.norm(b - a)
        out = np.array([(b - a)[1], -(b - a)[0]]) / max(length, 1e-9)
        if length > 4 and out @ middle.u < 0.9 and ((a + b) / 2 - middle.origin) @ middle.u < 0:
            along = (b - a) / length
            mesh.box((a + b) / 2 + out * 0.3, along, length + 0.6, 0.7, gutter - 1.1, gutter + 0.5, pale)
            for at in np.arange(3.6, length - 2, 7.2):
                mesh.box(a + along * at + out * 0.12, along, 0.9, 0.4, building.base, gutter - 1.1, pale)

    def front(a, b, below: list, above: list, pairs: list, niches: list):
        """One stretch of the front: openings of both storeys, pairs of columns, statues; all placed in metres from a."""
        a, b = np.array(a), np.array(b)
        length = np.linalg.norm(b - a)
        out = np.array([(b - a)[1], -(b - a)[0]]) / length
        face = Frame(a + out * 0.75, b - a)
        wall(mesh, face, shapely.box(0, foot - 1.5, length, band), below, pale, pane)
        recesses = [arch(x, 1.25, order + 0.3, order + 3.6, 1.25) for x in niches]
        wall(mesh, face, shapely.box(0, band, length, gutter), above, pale, pane)
        for shape in recesses:
            panel(mesh, face, shape, -0.03, surface(ASHLAR, 0xA99E88))
        for hole in above + below:
            for x in np.linspace(hole.bounds[0], hole.bounds[2], 4)[1:-1]:
                panel(mesh, face, hole.intersection(shapely.box(x - 0.05, 0, x + 0.05, 99)), 0.5, pale)
        courses = np.arange(base - 0.2, band - 0.5, 0.62)
        for z in courses:
            ornament(wall)(mesh, face, shapely.box(0, z, length, z + 0.52), [shapely.buffer(hole, 0.25, join_style="mitre") for hole in below], pale, None, -0.09)
        for low, high, wide in ((band - 0.1, band + 0.35, 0.35), (order - 0.25, order, 0.22), (top, top + 0.9, 0.25), (top + 0.9, gutter + 0.1, 0.7)):
            block(mesh, face.rectangle(-0.02, length + 0.02, -wide, 0.3), low, high, pale, under=True)
        for x in pairs:
            for shift in (-0.62, 0.62):
                column(mesh, face([(x + shift, -0.42)])[0], order, top, 0.36, pale, 12, along=face.u)
            block(mesh, face.rectangle(x - 1.25, x + 1.25, -0.95, 0.1), band + 0.35, order, pale)
            block(mesh, face.rectangle(x - 1.25, x + 1.25, -0.95, 0.1), top, top + 0.9, pale, under=True)
        for x in niches:
            block(mesh, face.rectangle(x - 0.7, x + 0.7, -0.85, 0.1), band + 0.35, order + 0.35, pale)
            statue(mesh, face([(x, -0.45)])[0], order + 0.35, 1.35, pale, ahead=out)
        return face, length

    west, inner_west, inner_east, east = (356046.2, 6689777.7), (356054.8, 6689790.1), (356087.1, 6689806.4), (356102.4, 6689805.0)
    corner_west, corner_east = (356057.7, 6689783.3), (356091.2, 6689799.6)
    length = float(np.hypot(*np.subtract(inner_east, inner_west)))
    bays = length / 2 + np.linspace(-2, 2, 5) * 6.6
    windows = [arch(x, 1.7 if i == 2 else 1.25, base if i == 2 else base + 1.3, base + (3.6 if i == 2 else 3.7), 1.7 if i == 2 else 1.25) for i, x in enumerate(bays)]
    face, _ = front(inner_west, inner_east, windows, [], [*(bays[:-1] + 3.3), 1.3, length - 1.3], list(bays))
    balustrade(mesh, face, 0, length, gutter + 0.1, gutter + 1.2, pale, 0.55)
    for a, b in ((corner_west, inner_west), (inner_east, corner_east)):
        run = float(np.hypot(*np.subtract(b, a)))
        face, _ = front(a, b, [arch(run / 2, 1.2, base + 1.3, base + 3.7, 1.2)], [], [], [run / 2])
        balustrade(mesh, face, 0, run, gutter + 0.1, gutter + 1.2, pale, 0.55)
    for a, b in ((west, corner_west), (corner_east, east)):
        run = float(np.hypot(*np.subtract(b, a)))
        window = shapely.box(run / 2 - 1.1, order + 0.2, run / 2 + 1.1, order + 4.4)
        face, _ = front(a, b, [arch(run / 2, 1.3, base + 1.0, base + 3.6, 1.3)], [window], [run / 2 - 2.6, run / 2 + 2.6], [])
        gable = shapely.Polygon([(-0.4, gutter + 0.1), (run + 0.4, gutter + 0.1), (run / 2, gutter + 3.4)])
        prism(mesh, face, gable, -0.3, 1.5, pale)
        ornament(prism)(mesh, face, gable.difference(shapely.affinity.scale(gable, 0.8, 0.74, origin=(run / 2, gutter + 0.55))), -0.8, -0.3, pale)
        block(mesh, face.rectangle(run / 2 - 1.8, run / 2 + 1.8, -1.3, 0), band + 0.05, band + 0.35, pale, under=True)
        balustrade(mesh, face, run / 2 - 1.8, run / 2 + 1.8, band + 0.35, band + 1.35, pale, 0.45, -1.3)
    steps(mesh, middle, 5.6, 2.6, 13.5, foot, base, foot - 1.5, pale)
    block(mesh, middle.rectangle(0.3, 2.6, -13.5, 13.5), foot - 1.5, base, pale)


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
