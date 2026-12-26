"""Things that are no building at IGN. Each city file says where they stand: x, y, then a point they face when that matters."""

from collections.abc import Callable

import numpy as np
import shapely

import castle
import passage
from buildings import OFFICE, TUFFEAU, Block
from ground import CURB, Terrain
from mesh import ASHLAR, ASPHALT, CONCRETE, PLASTER, Mesh, glowing, surface
from shapes import Frame, beam, block, lathe, lattice, pitched, reclining, statue, tube

paint = lambda colour: surface(PLASTER, colour)
STONE, GRANITE, WATER = TUFFEAU[2], surface(CONCRETE, 0x8F8A84), surface(ASPHALT, 0x3E5250)
BRONZE, MARBLE, WHITE, STEEL = paint(0x3F5148), paint(0xC9C5BB), paint(0xDEDEDA), paint(0x54585C)
WOOD, LEATHER, DARK, GOLD = paint(0xA98A68), paint(0x57443A), paint(0x33291F), paint(0xB98F3C)
RED, BLUE, GLASS = paint(0xB4402E), paint(0x2F5E8C), paint(0x8FB6BE)


def facing(place: np.ndarray) -> Frame:
    return Frame(place[:2], place[2:4] - place[:2])


def fountain(mesh: Mesh, terrain: Terrain, place: np.ndarray, near: Block):
    """Place Royale: in a wide granite basin, the Loire on her throne and four rivers lying around her, under a bowl and the white city of Nantes."""
    ground = float(terrain.height(place[None, :2])[0]) + 0.1
    frame, centre = Frame(place[:2], (0.72, 0.69)), place[:2]
    at = lambda profile: [(r, ground + h) for r, h in profile]
    lathe(mesh, centre, at([(9.6, -0.3), (9.6, 0.2), (8.9, 0.2), (8.9, 0.4), (8.2, 0.4), (8.1, 1.3), (8.3, 1.4), (8.3, 1.55), (7.7, 1.55), (7.6, 1.1)]), GRANITE, 40)
    lathe(mesh, centre, at([(7.6, 1.15), (0, 1.15)]), WATER, 40)
    lathe(mesh, centre, at([(2.7, 0.5), (2.7, 2.2), (2.5, 2.35), (1.9, 2.5), (1.8, 3.9), (2.1, 4.1), (2.1, 4.3), (0.9, 4.4), (0.8, 4.9)]), GRANITE, 24)
    lathe(mesh, centre, at([(0.8, 4.9), (1.6, 5.15), (2.7, 5.5), (2.95, 5.75), (2.95, 5.9), (2.7, 5.85), (0.7, 5.7)]), BRONZE, 32)
    lathe(mesh, centre, at([(2.6, 5.84), (0.6, 5.84)]), WATER, 24)
    lathe(mesh, centre, at([(0.7, 5.7), (0.6, 6.6), (0.85, 6.8), (0.85, 7.0), (0, 7.0)]), GRANITE, 16)
    statue(mesh, centre, ground + 7.0, 1.55, MARBLE, 14, frame.u, raised=True)
    hand = frame([(0.25, -0.68)])[0]
    beam(mesh, [*hand, ground + 8.6], [*hand, ground + 11.0], 0.07, GOLD)
    beam(mesh, [*(hand - frame.v * 0.25), ground + 10.7], [*(hand + frame.v * 0.25), ground + 10.7], 0.06, GOLD)
    for i in range(4):  # the Erdre, the Sevre, the Cher and the Loiret
        turn = np.pi / 4 + i * np.pi / 2
        out = np.cos(turn) * frame.u + np.sin(turn) * frame.v
        mesh.box(centre + out * 4.1, out, 3.7, 1.7, ground + 0.5, ground + 2.0, GRANITE)
        mesh.box(centre + out * 4.1, out, 3.9, 1.9, ground + 2.0, ground + 2.15, GRANITE)
        reclining(mesh, centre + out * 4.1, out, ground + 2.15, 1.2, BRONZE)
    for side in (-1, 1):  # the Loire, and a figure behind her
        out = frame.u * side
        mesh.box(centre + out * 3.0, out, 1.6, 1.8, ground + 0.5, ground + 2.4, GRANITE)
        seat = Frame(centre + out * 3.0, out)
        limb = lambda points, radii: tube(mesh, seat.space([(u, v, ground + h) for u, v, h in points]), radii, BRONZE, 12)
        limb([(1.0, 0, 1.3), (0.85, 0, 2.3), (0.6, 0, 2.95), (0, 0, 3.05)], [0.7, 0.62, 0.5, 0.5])
        limb([(-0.05, 0, 2.7), (-0.05, 0, 3.6), (-0.05, 0, 4.15), (-0.05, 0, 4.3)], [0.42, 0.36, 0.33, 0.1])
        limb([(-0.05, 0, 4.25), (-0.05, 0, 4.45), (-0.05, 0, 4.75), (-0.05, 0, 4.9)], [0.12, 0.2, 0.2, 0.07])
        for arm in (-1, 1):
            limb([(-0.05, arm * 0.35, 4.0), (0.25, arm * 0.8, 3.5), (0.7, arm * 1.0, 3.1)], [0.14, 0.11, 0.08])
            lathe(mesh, seat([(0.75, arm * 1.05)])[0], at([(0.1, 2.75), (0.24, 2.9), (0.2, 3.15), (0.08, 3.2)]), BRONZE, 10)
    for i in range(8):  # children riding dolphins
        turn = np.pi / 8 + i * np.pi / 4
        out = np.array([np.cos(turn), np.sin(turn)])
        spot = Frame(centre + out * 2.35, out)
        tube(mesh, spot.space([(0.35, 0, ground + 2.9), (0.1, 0, ground + 2.65), (-0.25, 0, ground + 2.9), (-0.3, 0, ground + 3.4)]), [0.2, 0.24, 0.16, 0.05], BRONZE, 10)
        statue(mesh, spot.origin, ground + 2.75, 0.62, BRONZE, 10, out)


def royal_column(mesh: Mesh, terrain: Terrain, place: np.ndarray, near: Block):
    """Louis XVI, alone in the middle of Place Marechal-Foch on a column 28 m high."""
    frame, centre = facing(place), place[:2]
    ground = float(terrain.height(centre[None])[0]) + CURB
    pale = surface(ASHLAR, 0xDDD8CB)
    for half, low, high in ((4.6, -0.6, 0.2), (4.1, 0.2, 0.45), (3.6, 0.45, 0.7), (2.1, 0.7, 1.7), (1.8, 1.7, 5.4), (2.15, 5.4, 6.0), (1.7, 6.0, 6.5)):
        block(mesh, frame.rectangle(-half, half, -half, half), ground + low, ground + high, pale, under=True)
    lathe(mesh, centre, [(1.55, ground + 6.5), (1.55, ground + 6.9), (1.25, ground + 7.2), (1.22, ground + 13), (1.08, ground + 21.6), (1.2, ground + 21.8), (1.5, ground + 22.5), (1.5, ground + 22.7)], pale, 32)
    for i in range(16):  # fluting
        way = np.array([np.cos(i * np.pi / 8), np.sin(i * np.pi / 8)])
        tube(mesh, [[*(centre + way * 1.22), ground + 7.4], [*(centre + way * 1.07), ground + 21.4]], [0.09, 0.08], pale, 6)
    block(mesh, frame.rectangle(-1.65, 1.65, -1.65, 1.65), ground + 22.7, ground + 23.2, pale, under=True)
    lathe(mesh, centre, [(1.0, ground + 23.2), (1.0, ground + 24.2), (1.1, ground + 24.3), (0, ground + 24.3)], pale, 20)
    statue(mesh, centre, ground + 24.3, 1.9, pale, 14, frame.u)


def elephant(mesh: Mesh, terrain: Terrain, place: np.ndarray, near: Block):
    """The Grand Elephant: 12 m high, 21 m long, wood and leather, with a terrace on its back."""
    frame = facing(place)
    ground = float(terrain.height(place[None, :2])[0]) + CURB
    at = lambda points: frame.space([(u, v, ground + z) for u, v, z in points])
    part = lambda points, radii, cover, sides=12, flat=1.0: tube(mesh, at(points), radii, cover, sides, flat)

    part([(-7.4, 0, 6.2), (-6.6, 0, 6.2), (-4.5, 0, 6.1), (-1, 0, 6.0), (2.5, 0, 6.3), (4.6, 0, 6.8), (5.6, 0, 7.1)], [0.5, 1.9, 2.8, 3.1, 2.9, 2.3, 1.7], WOOD, 28)
    for u in (-5.4, -3.2, -1, 1.2, 3.4):  # steel hoops
        size = np.interp(u, [-6.6, -4.5, -1, 2.5, 4.6], [1.9, 2.8, 3.1, 2.9, 2.3]) + 0.06
        part([(u - 0.12, 0, 6.05 + max(u, 0) * 0.1), (u + 0.12, 0, 6.05 + max(u, 0) * 0.1)], size, STEEL, 28)
    part([(4.8, 0, 7.3), (5.8, 0, 7.8), (7.2, 0, 7.9), (8.6, 0, 7.2), (9.3, 0, 6.4)], [1.3, 2.0, 2.1, 1.6, 1.0], WOOD, 24)
    trunk = [(8.7, 0, 6.7), (10.0, 0, 6.1), (10.9, 0, 4.9), (11.3, 0, 3.6), (11.7, 0, 2.5), (12.5, 0, 1.9), (13.4, 0, 2.2)]
    part(trunk, [1.0, 0.85, 0.72, 0.6, 0.5, 0.42, 0.34], LEATHER, 16)
    for now, then in zip(trunk, trunk[1:]):
        middle, along = (np.add(now, then) / 2, np.subtract(then, now) * 0.06)
        part([middle - along, middle + along], np.interp(middle[0], [8.7, 13.4], [1.0, 0.42]), STEEL, 16)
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
                 [1.35, 1.0, 0.72, 0.95, 1.0], WOOD, 18)
            part([(u + lean - 0.05, side * 1.95, 3.6), (u + lean, side * 1.95, 3.2)], 1.08, STEEL, 16)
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
    """Carrousel des Mondes marins: three decks of sea creatures in a ring of white lattice, under a red canvas and a crown of fishermen."""
    ground = float(terrain.height(place[None, :2])[0]) + CURB
    centre = place[:2]
    ring = lambda radius, turn: centre + radius * np.array([np.cos(turn), np.sin(turn)])
    hoop = lambda radius, z, size, cover: tube(mesh, [[*ring(radius, t), ground + z] for t in np.linspace(0, 2 * np.pi, 33)], size, cover, 6)
    turned = lambda profile, cover, sides=32: lathe(mesh, centre, [(r, ground + h) for r, h in profile], cover, sides)
    navy, teal, ivory = paint(0x2C3E50), paint(0x3E7F86), paint(0xD9D2C0)
    turned([(12.6, -0.6), (12.6, 0.35), (0, 0.35)], surface(CONCRETE, 0xA39A8C))
    turned([(1.9, 0), (1.9, 19)], WOOD, 12)
    turned([(11.4, 5.3), (13.4, 4.7), (13.4, 5.0), (11.4, 5.7)], navy)  # an awning around the abysses
    for z in (6.6, 12.8):
        turned([(3.2, z), (11.3, z), (11.5, z + 0.1), (11.5, z + 0.5), (3.2, z + 0.5)], ivory)
        for height in (1.0, 1.55):
            hoop(11.2, z + height, 0.05, GOLD)
    for z in (6.9, 11.9):
        hoop(11.35, z, 0.16, ivory)
    for i in range(32):  # the white lattice of the middle deck
        a, b = ring(11.35, i * np.pi / 16), ring(11.35, (i + 1) * np.pi / 16)
        for low, high in ((6.9, 11.9), (11.9, 6.9)):
            beam(mesh, [*a, ground + low], [*b, ground + high], 0.15, ivory)
        if i % 2 == 0:
            spot = ring(11.0, i * np.pi / 16)
            lathe(mesh, spot, [(0.32, ground + 0.3), (0.2, ground + 1.2), (0.2, ground + 17.6), (0.36, ground + 18.2)], ivory, 8)
            out = (spot - centre) / 11.0
            mesh.box(spot + out * 0.1, np.array([-out[1], out[0]]), 0.9, 0.3, ground + 13.2, ground + 16.6, RED if i % 4 else teal)
            lathe(mesh, ring(12.6, i * np.pi / 16), [(0, ground + 17.7), (0.4, ground + 18.1), (0.4, ground + 18.6), (0, ground + 19)], glowing(0xE9C77A), 8)
        if i % 4 == 0:
            statue(mesh, ring(12.0, i * np.pi / 16), ground + 19.3, 1.25, GOLD, ahead=ring(1, i * np.pi / 16) - centre, raised=i % 8 == 0)
        # scallops all along the crown
        lathe(mesh, ring(12.7, (i + 0.5) * np.pi / 16), [(0, ground + 17.4), (0.5, ground + 17.8), (0.62, ground + 18.4), (0.35, ground + 19.1), (0, ground + 19.6)], (ivory, GOLD)[i % 2], 10)
    turned([(10.8, 18.1), (12.3, 17.9), (12.7, 18.2), (12.7, 19.0), (12.2, 19.3), (11.0, 19.3), (6.2, 21.4), (2.6, 22.6), (2.6, 23)], RED)
    turned([(0, 18.4), (12.2, 17.9)], paint(0x8E3B2C))
    turned([(2.6, 23), (2.9, 23.2), (2.9, 23.5), (1.4, 23.5), (1.4, 25.8), (2.6, 26), (2.6, 26.3), (1.9, 27), (0.7, 27.6), (0.15, 28), (0.08, 30), (0, 30)], navy, 20)
    for i in range(8):
        lathe(mesh, ring(2.3, i * np.pi / 4), [(0.16, ground + 23.5), (0.12, ground + 26)], GOLD, 8)
    for turn in (2.2, 2.2 + np.pi):  # both stair towers
        spot, out = ring(15.2, turn), ring(1, turn) - centre
        mesh.box(spot, out, 3.6, 4.2, ground - 0.5, ground + 12.6, paint(0x8A6246))
        mesh.box(spot, out, 4.0, 4.6, ground + 12.6, ground + 13.0, navy)
        for z in (1.2, 7.2):
            mesh.box(spot + out * 1.75, np.array([-out[1], out[0]]), 2.8, 0.3, ground + z, ground + z + 4.2, RED)
        for z in (6.65, 12.85):
            mesh.box(ring(12.4, turn), out, 2.6, 2.2, ground + z, ground + z + 0.2, WOOD)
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
    for u, radius, thick, cover in ((0, 2.0, 0.16, glowing(0xF2F2EE)), (0.13, 2.0, 0.07, RED), (-0.13, 2.0, 0.07, BLUE)):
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
    """The tower of the LU factory: a cream drum with pink panels, eight great arched windows under a ribbed bell, a lantern and a small blue dome."""
    centre = place[:2]
    ground = float(terrain.height(centre[None])[0])
    at = lambda profile: [(r, ground + h) for r, h in profile]
    around = lambda radius, turn: centre + radius * np.array([np.cos(turn), np.sin(turn)])
    cream, pink, panes = surface(ASHLAR, 0xDCCFB2), paint(0xC99A92), glowing(0x4C4A3E)
    sky, wine = paint(0x4F8FA6), paint(0x6E2A2A)
    bell = [(5.05, 13.2), (5.0, 16), (4.75, 18.6), (4.2, 21), (3.4, 23.2), (2.6, 24.8), (2.2, 25.6)]
    size = lambda height: float(np.interp(height, [h for _, h in bell], [r for r, _ in bell]))
    lathe(mesh, centre, at([(5.7, -1), (5.7, 1.2), (5.3, 1.5), (5.15, 11.2), (5.7, 11.8), (5.7, 12.5), (5.3, 12.7), (5.3, 13.2), (5.05, 13.2)]), cream, 40)
    lathe(mesh, centre, at(bell), cream, 40)
    lathe(mesh, centre, at([(2.2, 25.6), (2.9, 26.1), (2.9, 26.5), (1.9, 26.6), (1.8, 27.2), (0.9, 27.3), (0.9, 30.6)]), cream, 24)
    lathe(mesh, centre, at([(0.9, 30.6), (2.2, 30.9), (2.2, 31.3), (1.8, 31.4)]), cream, 24)
    lathe(mesh, centre, at([(1.8, 31.4), (1.85, 32.2), (1.6, 33.2), (1.0, 34.1), (0.45, 34.6), (0.4, 35)]), sky, 24)
    lathe(mesh, centre, at([(0.4, 35), (0.95, 35.4), (1.1, 36.1), (0.9, 36.9), (0.3, 37.3), (0.12, 37.6), (0.06, 42), (0, 42)]), wine, 14)
    for turn in np.arange(4) * np.pi / 2:
        lathe(mesh, around(1.0, turn), at([(0, 35.8), (0.2, 36.05), (0, 36.3)]), GOLD, 6)
    heights = np.array([14.0, 15.5, 17, 18.2, 19.2, 20, 20.6, 21.0])
    halves = np.array([0.28, 0.28, 0.28, 0.275, 0.25, 0.2, 0.13, 0.02])  # of an arched window, in radians
    for i in range(8):
        turn = i * np.pi / 4 + 0.2
        edge = lambda side, out, scale=1.0: np.array([[*around(size(h) + out, turn + side * half * scale), ground + h] for h, half in zip(heights, halves)])
        left, middle, right = edge(1, 0.1), edge(0, 0.22), edge(-1, 0.1)
        for a, b in ((right, middle), (middle, left)):
            mesh.quads(a[:-1], b[:-1], b[1:], a[1:], panes)
        tube(mesh, np.concatenate([right, left[::-1]]), 0.17, WHITE, 6)
        for side in (-0.35, 0.35):
            tube(mesh, edge(side, 0.24)[:-1], 0.05, WHITE, 4)
        for h in (15.6, 17.4, 19):
            wide = float(np.interp(h, heights, halves))
            tube(mesh, [[*around(size(h) + (0.12 if s else 0.24), turn + s * wide), ground + h] for s in (-1, 0, 1)], 0.05, WHITE, 4)
        between = turn + np.pi / 8
        tube(mesh, [[*around(r + 0.12, between), ground + h] for r, h in bell], [0.42, 0.42, 0.4, 0.34, 0.28, 0.22, 0.2], WHITE, 10)
        lathe(mesh, around(5.45, between), at([(0.45, 12.6), (0.5, 13.4), (0.25, 13.9), (0.35, 14.5), (0.1, 15.3)]), GOLD, 10)
        lathe(mesh, around(1.6, turn), at([(0.2, 27.2), (0.15, 27.5), (0.14, 30.4), (0.24, 30.9)]), WHITE, 10)
        out = np.array([-np.sin(turn), np.cos(turn)])
        mesh.box(around(5.18, turn), out, 2.5, 0.3, ground + 2.2, ground + 10.4, pink)
        for low, high in ((2.8, 6.0), (7.0, 9.8)):
            mesh.box(around(5.24, turn), out, 1.5, 0.32, ground + low - 0.15, ground + high + 0.15, WHITE)
            mesh.box(around(5.28, turn), out, 1.2, 0.34, ground + low, ground + high, panes)
    for i in range(24):
        beam(mesh, [*around(2.75, i * np.pi / 12), ground + 26.5], [*around(2.75, i * np.pi / 12), ground + 27.3], 0.1, WHITE)
    tube(mesh, [[*around(2.75, t), ground + 27.35] for t in np.linspace(0, 2 * np.pi, 25)], 0.1, WHITE, 4)


MONUMENTS: dict[str, Callable] = {
    "fountain": fountain, "royal column": royal_column, "elephant": elephant, "carousel": carousel, "yellow crane": crane(0xD9A92E, 38, 21), "grey crane": crane(0x8E979C, 49, 20), "ring": ring,
    "destroyer": destroyer, "cable bridge": cable_bridge, "memorial": memorial, "biscuit tower": biscuit_tower, "passage": passage.add_passage,
}
CLEARINGS = {"elephant": 13, "carousel": 19, "royal column": 7, "yellow crane": 7, "grey crane": 7, "biscuit tower": 7}  # metres without trees around


def spots(special: dict, kind: str) -> list[np.ndarray]:
    return [np.array(place, float) for place in special.get("monuments", {}).get(kind, [])]


def clearings(special: dict) -> shapely.Geometry:
    """Where no tree may stand."""
    circles = [shapely.Point(place[:2]).buffer(radius) for kind, radius in CLEARINGS.items() for place in spots(special, kind)]
    return shapely.union_all([*circles, passage_holes(special), castle_yard(special)])


def castle_yard(special: dict) -> shapely.Geometry:
    """Where the castle brings its own bridge, gravel and trees."""
    return castle.INSIDE if "castle" in special.values() else shapely.Polygon()


def laid(special: dict) -> dict[str, shapely.Geometry]:
    """Squares and yards whose ground the survey does not describe, by kind of cover (see COVERS in ground.py)."""
    places = {kind: [shapely.Polygon(np.array(outline).reshape(-1, 2)) for outline in outlines] for kind, outlines in special.get("ground", {}).items()}
    if "castle" in special.values():
        places.setdefault("path", []).append(castle.YARD)
    return {kind: shapely.union_all(shapes) for kind, shapes in places.items()}


def levels(special: dict) -> list[list[float]]:
    """Ground to level, as Terrain.flatten takes it."""
    return [*special.get("level", []), *(castle.LEVEL if "castle" in special.values() else [])]


def planted(special: dict) -> np.ndarray:
    """Trees that landmarks bring along, in the columns of greenery.trees."""
    return castle.TREES if "castle" in special.values() else np.zeros((0, 5))


def passage_holes(special: dict) -> shapely.Geometry:
    return shapely.union_all([passage.outline(place) for place in spots(special, "passage")])


def cuts(special: dict) -> shapely.Geometry:
    """What must be taken out of the surveyed buildings."""
    return shapely.union_all([passage_holes(special), *(shapely.Point(place[:2]).buffer(12.4) for place in spots(special, "carousel"))])
