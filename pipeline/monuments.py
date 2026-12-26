"""Things that are no building at IGN. Each city file says where they stand: x, y, then a point they face when that matters."""

from collections.abc import Callable

import numpy as np
import shapely

import passage
from buildings import OFFICE, TUFFEAU, Block
from ground import CURB, Terrain
from mesh import ASPHALT, CONCRETE, PLASTER, Mesh, surface
from shapes import Frame, beam, block, lathe, lattice, pitched, statue, tube

paint = lambda colour: surface(PLASTER, colour)
STONE, GRANITE, WATER = TUFFEAU[2], surface(CONCRETE, 0x8F8A84), surface(ASPHALT, 0x3E5250)
BRONZE, MARBLE, WHITE, STEEL = paint(0x3F5148), paint(0xC9C5BB), paint(0xDEDEDA), paint(0x54585C)
WOOD, LEATHER, DARK, GOLD = paint(0x9C6E42), paint(0x6E4C34), paint(0x33291F), paint(0xB98F3C)
RED, BLUE, GLASS = paint(0xB4402E), paint(0x2F5E8C), paint(0x8FB6BE)


def facing(place: np.ndarray) -> Frame:
    return Frame(place[:2], place[2:4] - place[:2])


def fountain(mesh: Mesh, terrain: Terrain, place: np.ndarray, near: Block):
    """Place Royale: a wide granite basin, a tiered rock with bronze river figures, and the white city standing on top."""
    ground = float(terrain.height(place[None])[0]) + 0.1
    at = lambda profile: [(r, ground + h) for r, h in profile]
    lathe(mesh, place, at([(9.2, -0.3), (9.2, 0.25), (8.4, 0.25), (8.4, 0.5), (7.7, 0.5), (7.6, 1.15), (7.7, 1.25), (7.2, 1.25), (7.15, 0.8)]), GRANITE, 32)
    lathe(mesh, place, at([(7.15, 0.8), (0, 0.8)]), WATER, 32)
    lathe(mesh, place, at([(3.6, 0.5), (3.4, 1.9), (2.6, 2.2), (2.5, 3.0), (3.1, 3.3), (3.15, 3.5), (1.5, 3.55), (1.3, 5.0), (1.6, 5.2), (1.6, 5.4), (0, 5.4)]), GRANITE, 20)
    statue(mesh, place, ground + 5.4, 1.45, MARBLE, 12)
    mesh.box(place + np.array([0.55, 0.2]), np.array([1.0, 0]), 0.1, 0.1, ground + 5.4, ground + 9.0, MARBLE)
    around = lambda radius, turn: place + radius * np.array([np.cos(turn), np.sin(turn)])
    for i in range(8):
        statue(mesh, around(2.95, i * np.pi / 4), ground + (1.7 if i % 2 else 1.9), 0.85, BRONZE)
    for i in range(4):
        spot = around(5.2, i * np.pi / 2 + 0.4)
        lathe(mesh, spot, at([(1.0, 0.5), (0.8, 1.1), (0, 1.2)]), GRANITE, 10)
        statue(mesh, spot, ground + 1.15, 1.0, BRONZE)


def elephant(mesh: Mesh, terrain: Terrain, place: np.ndarray, near: Block):
    """The Grand Elephant: 12 m high, 21 m long, wood and leather, with a terrace on its back."""
    frame = facing(place)
    ground = float(terrain.height(place[None, :2])[0]) + CURB
    at = lambda points: frame.space([(u, v, ground + z) for u, v, z in points])
    part = lambda points, radii, cover, sides=12, flat=1.0: tube(mesh, at(points), radii, cover, sides, flat)

    part([(-7.4, 0, 6.2), (-6.6, 0, 6.2), (-4.5, 0, 6.1), (-1, 0, 6.0), (2.5, 0, 6.3), (4.6, 0, 6.8), (5.6, 0, 7.1)], [0.5, 1.9, 2.8, 3.1, 2.9, 2.3, 1.7], WOOD, 16)
    for u in (-5.4, -3.2, -1, 1.2, 3.4):  # steel hoops
        size = np.interp(u, [-6.6, -4.5, -1, 2.5, 4.6], [1.9, 2.8, 3.1, 2.9, 2.3]) + 0.06
        part([(u - 0.12, 0, 6.05 + max(u, 0) * 0.1), (u + 0.12, 0, 6.05 + max(u, 0) * 0.1)], size, STEEL, 16)
    part([(4.8, 0, 7.3), (5.8, 0, 7.8), (7.2, 0, 7.9), (8.6, 0, 7.2), (9.3, 0, 6.4)], [1.3, 2.0, 2.1, 1.6, 1.0], WOOD, 14)
    trunk = [(8.7, 0, 6.7), (10.0, 0, 6.1), (10.9, 0, 4.9), (11.3, 0, 3.6), (11.7, 0, 2.5), (12.5, 0, 1.9), (13.4, 0, 2.2)]
    part(trunk, [1.0, 0.85, 0.72, 0.6, 0.5, 0.42, 0.34], LEATHER, 10)
    for now, then in zip(trunk, trunk[1:]):
        middle, along = (np.add(now, then) / 2, np.subtract(then, now) * 0.06)
        part([middle - along, middle + along], np.interp(middle[0], [8.7, 13.4], [1.0, 0.42]), STEEL, 10)
    for side in (-1, 1):
        bend = np.linspace(0, 1, 9)
        tusk = np.column_stack([8.4 + 4.1 * bend, side * (0.95 + 1.9 * bend * (1.15 - bend)), 6.3 - 4.6 * bend * (1 - bend) - 0.1 * bend])
        part(tusk, 0.27 - 0.22 * bend ** 1.5, WHITE, 10)
        ear = at([(6.6, side * 1.9, 9.2), (5.4, side * 3.4, 9.4), (4.3, side * 4.0, 7.8), (4.6, side * 3.7, 5.9), (5.6, side * 2.7, 5.2), (6.5, side * 1.8, 6.4)])
        fan = np.stack([np.broadcast_to(ear.mean(0), ear.shape), ear, np.roll(ear, -1, axis=0)], 1)
        mesh.add(np.concatenate([fan, fan[:, [0, 2, 1]]]), LEATHER)
        lathe(mesh, frame([(8.05, side * 1.62)])[0], [(0, ground + 7.75), (0.22, ground + 7.9), (0.22, ground + 8.1), (0, ground + 8.25)], DARK, 8)
        for u, lean in ((-5.0, -0.5), (3.2, 0.6)):
            part([(u, side * 1.75, 6.0), (u + lean, side * 1.95, 3.4), (u + lean * 0.4, side * 1.95, 1.3), (u + lean * 0.4, side * 1.95, 0.35), (u + lean * 0.4, side * 1.95, 0)],
                 [1.35, 1.0, 0.72, 0.95, 1.0], WOOD, 10)
            part([(u + lean - 0.05, side * 1.95, 3.6), (u + lean, side * 1.95, 3.2)], 1.08, STEEL, 10)
        # Terraces hanging on the flanks.
        block(mesh, frame.rectangle(-4.2, 2.6, *sorted((side * 2.7, side * 4.0))), ground + 6.5, ground + 6.75, WOOD, under=True)
        for z in (7.2, 7.7):
            beam(mesh, *at([(-4.2, side * 3.95, z), (2.6, side * 3.95, z)]), 0.07, DARK)
        for u in np.linspace(-4.2, 2.6, 8):
            beam(mesh, *at([(u, side * 3.95, 6.7), (u, side * 3.95, 7.7)]), 0.07, DARK)
    part([(-7.2, 0, 6.6), (-8.0, 0, 5.0), (-8.1, 0, 3.4)], [0.22, 0.13, 0.2], LEATHER, 6)
    block(mesh, frame.rectangle(-4.6, 2.8, -2.5, 2.5), ground + 8.6, ground + 9.3, LEATHER, under=True)
    for u in np.linspace(-4.2, 2.4, 5):
        for v in (-2.2, 2.2):
            beam(mesh, *at([(u, v, 9.3), (u, v, 11.2)]), 0.14, GOLD)
    for v in (-2.35, 2.35):
        beam(mesh, *at([(-4.5, v, 10.1), (2.7, v, 10.1)]), 0.08, GOLD)
    pitched(mesh, frame, -4.8, 3.0, 2.8, ground + 11.1, ground + 12, RED, GOLD)
    block(mesh, frame.rectangle(-4.8, 3.0, -2.8, 2.8), ground + 11.0, ground + 11.1, GOLD, under=True)


def carousel(mesh: Mesh, terrain: Terrain, place: np.ndarray, near: Block):
    """Carrousel des Mondes marins: three decks of sea creatures under a red canvas, 22 m across."""
    ground = float(terrain.height(place[None, :2])[0]) + CURB
    centre = place[:2]
    ring = lambda radius, turn: centre + radius * np.array([np.cos(turn), np.sin(turn)])
    deck = surface(CONCRETE, 0xA39A8C)
    lathe(mesh, centre, [(11.6, ground - 0.6), (11.6, ground + 0.35), (0, ground + 0.35)], deck, 32)
    lathe(mesh, centre, [(1.9, ground), (1.9, ground + 19)], WOOD, 12)
    for z in (6.6, 12.8):
        lathe(mesh, centre, [(3.2, ground + z), (11.2, ground + z), (11.2, ground + z + 0.45), (3.2, ground + z + 0.45)], STONE, 32)
        for height in (0.95, 1.5):
            tube(mesh, [[*ring(11.0, t), ground + z + height] for t in np.linspace(0, 2 * np.pi, 33)], 0.05, GOLD, 4)
    for i in range(16):
        spot = ring(10.7, i * np.pi / 8)
        lathe(mesh, spot, [(0.32, ground + 0.3), (0.2, ground + 1.2), (0.2, ground + 17.6), (0.34, ground + 18.2)], STONE, 8)
        if i % 2 == 0:
            statue(mesh, ring(11.3, i * np.pi / 8), ground + 18.3, 0.9, GOLD)
    lathe(mesh, centre, [(10.6, ground + 18.1), (12.0, ground + 17.9), (12.0, ground + 18.5), (6.2, ground + 21.4), (1.0, ground + 23.2), (0.9, ground + 24), (0, ground + 25.2)], RED, 32)
    lathe(mesh, centre, [(0, ground + 18.4), (11.8, ground + 17.9)], paint(0x8E3B2C), 32)
    colours = [paint(c) for c in (0x3E7F86, 0xB7703A, 0x7C4E7A, 0x4E7A4A, 0xA8433A, 0xC0A050)]
    for level, z in enumerate((0.35, 7.05, 13.25)):
        for i in range(10):
            turn = i * np.pi / 5 + level * 0.3
            ahead, spot = np.array([-np.sin(turn), np.cos(turn)]), ring(7.6 if i % 2 else 5.2, turn)
            high, size = ground + z + (1.8 if level == 0 else 2.6), 1.0 if i % 3 else 1.35
            at = lambda u, h: [*(spot + ahead * u * size), high + h * size]
            cover = colours[(i + level * 2) % 6]
            tube(mesh, [at(1.7, 0.05), at(1.2, 0.05), at(0.2, 0), at(-1.0, 0.1), at(-1.7, 0.3)], [0.1, 0.5 * size, 0.75 * size, 0.4 * size, 0.12], cover, 8, 0.6)
            fin = np.array([[at(-1.5, 0.3), at(-2.4, 1.1), at(-2.3, -0.5)], [at(0.5, 0.6), at(-0.5, 1.35), at(-0.7, 0.5)]])
            mesh.add(np.concatenate([fin, fin[:, ::-1]]), cover)
            beam(mesh, [*spot, ground + z], [*spot, high], 0.12, STEEL)


def crane(tint: int, front: float, back: float) -> Callable:
    """A Titan: a lattice tower on four legs under a long level jib. The place faces the way the jib points."""

    def build(mesh: Mesh, terrain: Terrain, place: np.ndarray, near: Block):
        frame, cover = facing(place), paint(tint)
        ground = float(terrain.height(place[None, :2])[0]) + CURB
        at = lambda points: frame.space([(u, v, ground + z) for u, v, z in points])
        square = lambda half, z: at([(-half, -half, z), (half, -half, z), (half, half, z), (-half, half, z)])
        for foot, knee in zip(square(4.6, 0), square(3.4, 9)):
            tube(mesh, [foot, knee], [0.75, 0.5], cover, 4)
            mesh.box(foot[:2], frame.u, 2.4, 1.2, ground - 0.5, ground + 0.8, STEEL)
        for k, (a, b) in enumerate(zip(square(3.4, 9), np.roll(square(3.4, 9), -1, axis=0))):
            beam(mesh, a, b, 0.8, cover)
        lattice(mesh, square(3.3, 9), square(1.9, 27), 5, cover, 0.34)
        lathe(mesh, place[:2], [(2.6, ground + 26.8), (2.8, ground + 27.2), (2.8, ground + 28.4), (0, ground + 28.4)], STEEL, 16)
        block(mesh, frame.rectangle(-3.2, 2.6, -1.9, 1.9), ground + 28.4, ground + 31.6, cover, OFFICE, 1.6, 1)
        end = lambda u, half, low, high: at([(u, -half, low), (u, half, low), (u, half, high), (u, -half, high)])
        lattice(mesh, end(-3, 1.5, 31.6, 35), end(front, 0.8, 33, 34.2), round(front / 3.2), cover, 0.32)
        lattice(mesh, end(-3, 1.5, 31.6, 35), end(-back, 1.4, 31.8, 34), round(back / 4), cover, 0.32)
        block(mesh, frame.rectangle(-back - 0.5, -back + 4, -2, 2), ground + 29.4, ground + 34.2, STEEL, under=True)
        for v in (-1.4, 1.4):
            beam(mesh, *at([(-3, v, 35), (0, v * 0.3, 43)]), 0.4, cover)
            beam(mesh, *at([(3, v, 34.8), (0, v * 0.3, 43)]), 0.4, cover)
            beam(mesh, *at([(0, v * 0.3, 43), (front * 0.62, v * 0.5, 34.4)]), 0.14, STEEL)
            beam(mesh, *at([(0, v * 0.3, 43), (-back + 1, v, 34.2)]), 0.14, STEEL)
        beam(mesh, *at([(front * 0.8, 0, 33), (front * 0.8, 0, 17)]), 0.09, STEEL)
        block(mesh, frame.rectangle(front * 0.8 - 0.6, front * 0.8 + 0.6, -0.4, 0.4), ground + 15.6, ground + 17, STEEL, under=True)

    return build


def ring(mesh: Mesh, terrain: Terrain, place: np.ndarray, near: Block):
    """One of the Anneaux of Buren and Bouchain: a white ring 4 m across at the edge of the quay, facing along it."""
    frame = facing(place)
    inland = place[:2] + np.array([[0, 0], *(3 * np.array([[1, 0], [-1, 0], [0, 1], [0, -1]]))])
    middle = float(terrain.height(inland).max()) + 2.0
    turn = np.linspace(0, 2 * np.pi, 29)
    for u, radius, thick, cover in ((0, 2.0, 0.16, WHITE), (0.13, 2.0, 0.07, RED), (-0.13, 2.0, 0.07, BLUE)):
        tube(mesh, frame.space(np.column_stack([np.full(29, u), radius * np.cos(turn), middle + radius * np.sin(turn)])), thick, cover, 8)


def destroyer(mesh: Mesh, terrain: Terrain, place: np.ndarray, near: Block):
    """Maille-Breze, 133 m long. The place is its stern, facing its bow."""
    frame = facing(place)
    water = float(terrain.water(place[None, :2])[0])
    grey, deck, dark = paint(0x87919A), surface(CONCRETE, 0x5F666B), paint(0x2A2D30)
    at = lambda points: frame.space([(u, v, water + z) for u, v, z in points])
    # Position along the ship, half width at the water and on deck, height of the deck.
    hull = np.array([(0, 3.2, 4.4, 3.9), (8, 4.6, 5.6, 3.9), (30, 5.7, 6.3, 4), (60, 5.9, 6.35, 4.3), (85, 5.2, 5.9, 5), (105, 3.6, 4.6, 6), (120, 1.7, 2.8, 6.9), (129, 0.3, 1.3, 7.6), (133, 0.05, 0.1, 8)])
    foot = lambda s: np.column_stack([np.minimum(hull[:, 0], 129.5), s * hull[:, 1]])
    for low, high, cover in ((-0.6, 0.5, dark), (0.5, 1, grey)):
        for side in (-1, 1):
            rail = np.column_stack([hull[:, 0], side * hull[:, 2], hull[:, 3]])
            base = np.column_stack([foot(side), np.full(len(hull), 0.5)])
            lower, upper = (at(base - [0, 0, 1.1]), at(base)) if high < 1 else (at(base), at(rail))
            quad = lower[:-1], lower[1:], upper[1:], upper[:-1]
            mesh.quads(*(quad if side < 0 else quad[::-1]), cover)
    left, right = (at(np.column_stack([hull[:, 0], s * hull[:, 2], hull[:, 3]])) for s in (1, -1))
    mesh.quads(right[:-1], right[1:], left[1:], left[:-1], deck)
    mesh.quads(at([(0, 3.2, -0.6)]), at([(0, -3.2, -0.6)]), at([(0, -4.4, 3.9)]), at([(0, 4.4, 3.9)]), grey)

    house = lambda u0, u1, half, low, high, windows=0: block(mesh, frame.rectangle(u0, u1, -half, half), water + low, water + high, grey, OFFICE if windows else 0, 1.5, 1, lid=deck, first=0)
    for shape in ((33, 86, 4.1, 3.8, 6.8), (84, 99, 4.3, 4.6, 8.6), (85.5, 97, 3.8, 8.6, 11), (87, 95.5, 3.2, 11, 13.4, 1), (60, 66, 3, 6.8, 9.2), (40, 47, 2.8, 6.8, 9.6), (20, 27, 3, 3.8, 6)):
        house(*shape)
    for u, high in ((53, 14.2), (75, 15.4)):  # funnels
        tube(mesh, at([(u, 0, 6.6), (u - 0.8, 0, high)]), [2.3, 1.9], grey, 14, 1.0)
        tube(mesh, at([(u - 0.75, 0, high - 0.8), (u - 0.85, 0, high + 0.25)]), 1.98, dark, 14)
    for u, high in ((80.5, 31), (47.5, 24)):  # masts and radars
        tube(mesh, at([(u, 0, 6.8), (u, 0, high)]), [0.45, 0.12], grey, 8)
        for side in (-1, 1):
            beam(mesh, *at([(u - 3, side * 2, 6.8), (u, 0, high * 0.66)]), 0.22, grey)
        for z, half in ((high * 0.66, 2.6), (high * 0.82, 1.7)):
            beam(mesh, *at([(u, -half, z), (u, half, z)]), 0.14, grey)
        block(mesh, frame.rectangle(u - 0.4, u + 0.4, -2.3, 2.3), water + high * 0.72, water + high * 0.72 + 1.3, STEEL, under=True)
    for u, z, way in ((108, 6.2, 1), (13, 3.9, -1)):  # guns
        lathe(mesh, frame([(u, 0)])[0], [(2.3, water + z), (2.3, water + z + 0.5), (1.9, water + z + 2.3), (0, water + z + 2.7)], grey, 12)
        beam(mesh, *at([(u + way, 0, z + 1.5), (u + way * 7.2, 0, z + 2.5)]), 0.26, STEEL)
    tube(mesh, at([(27.5, 0, 6.6), (35, 0, 8.4)]), [0.55, 0.35], WHITE, 8)  # its anti-submarine missile
    for side in (-1, 1):
        for low, high in zip(hull[:-1], hull[1:]):
            beam(mesh, *at([(low[0], side * (low[2] - 0.15), low[3] + 1), (high[0], side * max(high[2] - 0.15, 0.05), high[3] + 1)]), 0.05, WHITE)
    # The visitors' gangway, up to the quay on the port side.
    quay = frame([(58, 24)])[0]
    end = np.array([*quay, float(terrain.height(quay[None])[0]) + 0.3])
    start = at([(58, 6, 4.4)])[0]
    side = np.append(frame.u, 0) * 0.9
    mesh.quads((start - side)[None], (end - side)[None], (end + side)[None], (start + side)[None], deck)
    mesh.quads((start + side)[None], (end + side)[None], (end - side)[None], (start - side)[None], STEEL)
    for s in (side, -side):
        beam(mesh, start + s + [0, 0, 1], end + s + [0, 0, 1], 0.07, WHITE)


def cable_bridge(mesh: Mesh, terrain: Terrain, place: np.ndarray, near: Block):
    """The mast and eighteen stays of Pont Eric Tabarly. The place is the mast, facing the long span, then the altitude of the deck."""
    frame, deck = facing(place), place[4]
    top = deck + 48
    foot, middle, head = frame.space([(0, 0, deck - 9), (0, 0, deck + 20), (0, 0, top)])
    tube(mesh, [foot, middle, head], [1.9, 1.7, 1.0], WHITE, 4)
    for i in range(9):  # the farther a stay lands, the higher it starts
        high = top - 1.5 - (8 - i) * 1.7
        for u in (17 + 12.3 * i, -(17 + 12.3 * i if i < 4 else 53.9 + 3 * (i - 3))):
            beam(mesh, *frame.space([(0, 0, high), (u, 0, deck + 0.4)]), 0.22, WHITE)
            mesh.box(frame([(u, 0)])[0], frame.u, 1.2, 0.5, deck - 0.2, deck + 0.9, WHITE)


def memorial(mesh: Mesh, terrain: Terrain, place: np.ndarray, near: Block):
    """Memorial to the abolition of slavery: glass plaques set in the quay, and tall glass blades leaning over the way down."""
    frame = facing(place)
    ground = lambda points: terrain.height(points) + CURB
    dice = np.random.default_rng(1848)
    for u in np.arange(-44, 34, 1.1):  # two thousand in reality, each named after a slave ship
        for v in dice.uniform(-7, 7, 4):
            spot = frame([(u + dice.uniform(-0.4, 0.4), v)])[0]
            z = float(ground(spot[None])[0])
            mesh.box(spot, frame.u, 0.42, 0.12, z - 0.1, z + 0.012, GLASS)
    floor = float(ground(frame.rectangle(36, 50, -7, 7)).max())
    block(mesh, frame.rectangle(35.5, 36.1, -7, 7), floor - 1, floor + 1.1, surface(CONCRETE, 0xB9B6AE))
    block(mesh, frame.rectangle(49.4, 50, -7, 7), floor - 1, floor + 1.1, surface(CONCRETE, 0xB9B6AE))
    for u in (39, 42.2, 45.4):
        for v in np.arange(-6.4, 6, 2.1):
            low, high = [(u, v), (u, v + 1.95)], [(u + 2.4, v), (u + 2.4, v + 1.95)]
            a, b = frame.space([(*p, floor - 0.1) for p in low])
            d, c = frame.space([(*p, floor + 3.6 + 0.25 * v) for p in high])
            mesh.quads(a[None], b[None], c[None], d[None], GLASS)
            mesh.quads(d[None], c[None], b[None], a[None], GLASS)


def biscuit_tower(mesh: Mesh, terrain: Terrain, place: np.ndarray, near: Block):
    """The tower of the LU factory: white stone, a balcony, a blue and gold dome and a lantern."""
    centre = place[:2]
    ground = float(terrain.height(centre[None])[0])
    at = lambda profile: [(r, ground + h) for r, h in profile]
    around = lambda radius, turn: centre + radius * np.array([np.cos(turn), np.sin(turn)])
    lathe(mesh, centre, at([(5.4, -1), (5.4, 1.2), (5.0, 1.4), (5.0, 9.4), (5.5, 9.8), (5.5, 10.4), (4.7, 10.7), (4.7, 21.5), (5.3, 22.4), (6.0, 23.2), (6.0, 23.6), (4.2, 23.6)]), STONE, 24)
    lathe(mesh, centre, at([(4.2, 23.6), (4.2, 28.4), (5.0, 29.0), (5.0, 29.5), (4.4, 29.6)]), WHITE, 24)
    lathe(mesh, centre, at([(4.4, 29.6), (4.35, 31), (3.8, 32.6), (2.7, 34), (1.5, 34.8)]), BLUE, 24)
    lathe(mesh, centre, at([(1.5, 34.7), (1.7, 35), (1.7, 35.3), (0, 35.3)]), GOLD, 16)
    lathe(mesh, centre, at([(1.6, 37.7), (1.6, 38), (0.9, 38.8), (0.15, 39.4), (0.1, 41), (0, 41)]), GOLD, 16)
    for i in range(8):
        turn = i * np.pi / 4 + 0.2
        out = np.array([-np.sin(turn), np.cos(turn)])
        lathe(mesh, around(1.25, turn), at([(0.14, 35.3), (0.14, 37.7)]), WHITE, 6)
        tube(mesh, [[*around(r + 0.05, turn), ground + z] for r, z in ((4.4, 29.6), (4.35, 31), (3.8, 32.6), (2.7, 34), (1.5, 34.8))], 0.14, GOLD, 6)
        for radius, low, high, wide in ((4.72, 12, 14.6, 1.1), (4.72, 16.2, 19.4, 1.1), (4.22, 24.4, 27.4, 1.2), (5.0, 3, 7.4, 1.5)):
            mesh.box(around(radius, turn), out, wide + 0.4, 0.3, ground + low - 0.25, ground + high + 0.3, WHITE)
            mesh.box(around(radius + 0.06, turn), out, wide, 0.32, ground + low, ground + high, paint(0x2B343C))
        statue(mesh, around(5.1, turn + np.pi / 8), ground + 10.4, 1.0, WHITE)
        mesh.box(around(4.85, turn + np.pi / 8), out, 1.1, 0.3, ground + 20, ground + 21.4, RED if i % 2 else BLUE)
    for i in range(24):
        beam(mesh, [*around(5.8, i * np.pi / 12), ground + 23.6], [*around(5.8, i * np.pi / 12), ground + 24.6], 0.12, STONE)
    tube(mesh, [[*around(5.8, t), ground + 24.65] for t in np.linspace(0, 2 * np.pi, 25)], 0.12, STONE, 4)


MONUMENTS: dict[str, Callable] = {
    "fountain": fountain, "elephant": elephant, "carousel": carousel, "yellow crane": crane(0xD9A92E, 38, 21), "grey crane": crane(0x8E979C, 49, 20), "ring": ring,
    "destroyer": destroyer, "cable bridge": cable_bridge, "memorial": memorial, "biscuit tower": biscuit_tower, "passage": passage.add_passage,
}
CLEARINGS = {"elephant": 13, "carousel": 14, "yellow crane": 7, "grey crane": 7, "biscuit tower": 7}  # metres without trees around


def spots(special: dict, kind: str) -> list[np.ndarray]:
    return [np.array(place, float) for place in special.get("monuments", {}).get(kind, [])]


def clearings(special: dict) -> shapely.Geometry:
    """Where no tree may stand."""
    circles = [shapely.Point(place[:2]).buffer(radius) for kind, radius in CLEARINGS.items() for place in spots(special, kind)]
    return shapely.union_all([*circles, passage_holes(special)])


def passage_holes(special: dict) -> shapely.Geometry:
    return shapely.union_all([passage.outline(place) for place in spots(special, "passage")])


def cuts(special: dict) -> shapely.Geometry:
    """What must be taken out of the surveyed buildings."""
    return shapely.union_all([passage_holes(special), *(shapely.Point(place[:2]).buffer(12.4) for place in spots(special, "carousel"))])
