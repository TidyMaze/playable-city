"""The cathedral and the basilica Saint-Nicolas, and what gothic churches are made of."""

import numpy as np
import shapely

from buildings import CHURCH, TUFFEAU, Block, Building
from ground import Terrain
from mesh import ASHLAR, CONCRETE, PLASTER, SLATE, Mesh, Surface, ornament, polygons, surface
from shapes import Frame, balustrade, beam, block, lace, lathe, lift, panel, pitched, pointed, prism, stage, statue, tracery, wall

STONE, SLATES, PALE = TUFFEAU[2], surface(SLATE, 0x4A505B), surface(ASHLAR, 0xDDD6C6)
DOOR, RED_DOOR = surface(PLASTER, 0x3B2A20), surface(PLASTER, 0x7C2C27)
PANES, LOUVRES = surface(CONCRETE, 0x2B333B), surface(CONCRETE, 0x37332F)


def portal(mesh: Mesh, frame: Frame, u: float, v: float, wide: float, tall: float, base: float, cover: Surface, leaves: Surface = DOOR,
           inner: float | None = None, doors: float | None = None, peak=3.2):
    """A porch facing backwards (-u): nested pointed arches around a door, under a gable `peak` higher than them.
    `inner`: half the width left inside the arches. `doors`: their height; a stone tympanum and a statue between two leaves fill the rest."""
    # Seen from the front, "right" is towards -v.
    face = Frame(frame([(u, v)])[0], -frame.v)
    outer, count = pointed(0, wide / 2, base, base + tall), 4
    shrink = (wide / 2 - inner) / count if inner else 0.38
    front = shapely.Polygon([(-wide / 2 - 0.9, base), (wide / 2 + 0.9, base), (wide / 2 + 0.9, base + tall * 0.7), (0, base + tall + peak), (-wide / 2 - 0.9, base + tall * 0.7)]).union(outer.buffer(0.5).intersection(shapely.box(-99, base, 99, 999)))
    prism(mesh, face, front.difference(outer), -2.05, -0.05, cover)
    for i in range(1, count + 1):
        now, then = (pointed(0, wide / 2 - k * shrink, base, base + tall - k * shrink * 1.45) for k in (i - 1, i))
        shade = Surface(cover.layer, np.append(cover.tint[:3] * (0.96 - 0.09 * i), 255).astype(np.uint8))  # no light finds its way in there
        prism(mesh, face, now.difference(then), -2.05 + i * 0.4, -0.05, shade)
    hole = pointed(0, wide / 2 - count * shrink, base, base + tall - count * shrink * 1.45)
    if not doors:
        panel(mesh, face, hole, -0.1, leaves)
        return
    panel(mesh, face, hole, -0.1, Surface(cover.layer, np.append(cover.tint[:3] * 0.75, 255).astype(np.uint8)))
    crest = front.difference(outer.buffer(0.7)).intersection(shapely.box(-wide / 2, base + tall * 0.7, wide / 2, base + 99)).buffer(-0.25)
    for part in polygons(crest):  # carved stone over the arch, and under it
        ornament(prism)(mesh, face, lace(part, 1.3, 0.3), -2.3, -2.05, cover)
    ornament(prism)(mesh, face, lace(hole.intersection(shapely.box(-99, base + doors + 0.4, 99, 999)), 0.9, 0.25), -0.28, -0.1, cover)
    half = hole.bounds[2]
    for side in (-1, 1):
        panel(mesh, face, shapely.box(min(side * 0.3, side * (half - 0.25)), base, max(side * 0.3, side * (half - 0.25)), base + doors), -0.14, leaves)
    block(mesh, face.rectangle(-0.25, 0.25, -0.6, -0.1), base, base + doors * 0.55, cover)
    statue(mesh, face([(0, -0.35)])[0], base + doors * 0.55, doors * 0.26, cover, ahead=-frame.u)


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


@ornament
def spike(mesh: Mesh, place: np.ndarray, base: float, top: float, size: float, cover: Surface, turn=0.0, sides=4):
    """A slender pinnacle with knobs along its edges."""
    lathe(mesh, place, [(size, base), (size * 1.25, base + 0.25), (size * 0.9, base + 0.4), (0.04, top)], cover, sides, start=turn)
    for z in np.linspace(0.2, 0.8, 4):
        lathe(mesh, place, [(size * (1 - z) * 0.9, base + (top - base) * z), (size * (1 - z) * 1.05 + 0.05, base + (top - base) * z + 0.12), (size * (1 - z) * 0.9, base + (top - base) * z + 0.25)], cover, sides, start=turn)


def cathedral(mesh: Mesh, terrain: Terrain, building: Building, block_: Block):
    """Nantes cathedral: two square towers with bare walls around one huge window, a high nave with flying buttresses, a transept and a round choir."""
    frame = Frame((355783.5, 6689696.6), (104, 13.5))
    ground = float(terrain.height(frame.rectangle(0, 100, -20, 20)).min()) - 1
    z = lambda height: ground + 1 + height
    nave, aisle, turn = 8.2, 18.5, np.arctan2(frame.u[1], frame.u[0]) + np.pi / 4
    face = Frame(frame([(1, 0)])[0], -frame.v)  # along the front, seen from the square

    for side in (-1, 1):
        inside, outside = 6.4, 19.0
        low, high = sorted((side * inside, side * outside))
        middle = (low + high) / 2
        ring = frame.rectangle(1, 14, low, high)
        block(mesh, frame.rectangle(1.7, 13.3, low + 0.7, high - 0.7), ground, z(54), PALE)
        # Bare up to the bells, but for one narrow window in front.
        lancet = pointed(-middle + side * 1.2, 0.8, z(22.3), z(27.8))
        wall(mesh, face, shapely.box(-high, ground, -low, z(41)), [lancet], PALE, PANES)
        tracery(mesh, face, lancet, 2, PALE)
        for a, b in ((1, 2), (2, 3), (3, 0)):
            wall(mesh, Frame(ring[a], ring[b] - ring[a]), shapely.box(0, ground, np.linalg.norm(ring[b] - ring[a]), z(41)), [], PALE)
        for x in (-2.7, 0, 2.7):  # flat strips on the bare wall
            block(mesh, face.rectangle(-middle + x - 0.18, -middle + x + 0.18, -0.22, 0.1), z(28.8 if x == 0 else 21), z(40.4), PALE)
        stage(mesh, ring, z(41), z(54), PALE, LOUVRES, lambda length: [pointed(length / 2, 1.7, z(42.4), z(50.4))])
        for a, b in zip(ring, np.roll(ring, -1, axis=0)):
            side_face, length = Frame(a, b - a), np.linalg.norm(b - a)
            opening = pointed(length / 2, 1.7, z(42.4), z(50.4))
            tracery(mesh, side_face, opening, 2, PALE, bar=0.3)
            ornament(prism)(mesh, side_face, pointed(length / 2, 2.5, z(42.4), z(51.8)).difference(pointed(length / 2, 2.0, z(42.3), z(51))), -0.2, 0, PALE)
            balustrade(mesh, side_face, 0, length, z(54.6), z(55.7), PALE, 0.7)
        for level, out in ((20.2, 0.4), (40.6, 0.45), (53.9, 0.5)):
            block(mesh, frame.rectangle(1 - out, 14 + out, low - out, high + out), z(level), z(level + 0.7), PALE, under=True)
        for u in (1, 14):
            for v in (low, high):
                place = frame([(u, v)])[0]
                for top, size in ((12, 3.5), (22, 3.1), (41, 2.6), (56, 2.1)):
                    mesh.box(place, frame.u, size, size, ground, z(top), PALE)
                for level, size in ((12, 3.8), (17, 3.4), (22, 3.4), (33, 2.9), (41, 2.9)):  # small gables and mouldings
                    mesh.box(place, frame.u, size, size, z(level - 0.3), z(level + 0.25), PALE)
                spike(mesh, place, z(56), z(63), 1.25, PALE, turn)
                for i, j in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
                    spike(mesh, place + frame.u * i * 1.0 + frame.v * j * 1.0, z(55), z(58.3), 0.4, PALE, turn)
                if u == 1:  # statues under canopies, on the front of every buttress
                    for level in (5.2, 13.2):
                        at = frame([(-0.9 if level < 12 else -0.7, v)])[0]
                        statue(mesh, at, z(level), 1.0, PALE, ahead=-frame.u)
                        ornament(block)(mesh, Frame(at, frame.u).rectangle(-0.45, 0.5, -0.5, 0.5), z(level - 0.5), z(level), PALE, under=True)
                        spike(mesh, at, z(level + 2.2), z(level + 4.4), 0.5, PALE, turn)
        portal(mesh, frame, 1, middle, 6.6, 12.6, z(0), PALE, RED_DOOR, inner=1.9, doors=5.2, peak=5.2)

    # Between the towers: the great door, a gallery, the great window and a pierced gable.
    block(mesh, frame.rectangle(1.7, 13, -6.5, 6.5), ground, z(41), PALE)
    window = pointed(0, 3.9, z(25.4), z(36))
    wall(mesh, face, shapely.box(-6.5, ground, 6.5, z(41)), [window], PALE, PANES)
    tracery(mesh, face, window, 6, PALE)
    for i in range(3):
        ornament(prism)(mesh, face, pointed(0, 4.6 + i * 0.55, z(25.4), z(37 + i * 0.85)).difference(pointed(0, 4.25 + i * 0.55, z(25.3), z(36.5 + i * 0.85))), -0.14 - i * 0.12, 0, PALE)
    for level, out in ((17.2, 0.9), (24.5, 0.5), (40.6, 0.45)):
        block(mesh, frame.rectangle(1 - out, 2, -5.4, 5.4), z(level), z(level + 0.5), PALE, under=True)
    balustrade(mesh, face, -5.3, 5.3, z(17.7), z(20.3), PALE, 0.95, -0.8)
    balustrade(mesh, face, -5.3, 5.3, z(25), z(26), PALE, 0.7, -0.45)
    balustrade(mesh, face, -5.3, 5.3, z(41.3), z(42.3), PALE, 0.7, -0.4)
    gable = shapely.Polygon([(-5.2, z(41.2)), (5.2, z(41.2)), (0, z(50.6))])
    prism(mesh, face, gable, 0.7, 1.1, PALE)
    ornament(prism)(mesh, face, lace(gable, 1.5, 0.28), 0.4, 0.7, PALE)
    spike(mesh, frame([(1.6, 0)])[0], z(50.2), z(52.6), 0.3, PALE, turn)
    portal(mesh, frame, 1, 0, 11.4, 16.2, z(0), PALE, RED_DOOR, inner=2.9, doors=5.6, peak=8.4)

    # Nave and choir stand above the aisles.
    lead = surface(CONCRETE, 0x7E8487)
    block(mesh, frame.rectangle(13, 92, -aisle, aisle), ground, z(18), PALE, CHURCH, 6.2, 1, lid=lead)
    block(mesh, frame.rectangle(10, 92, -nave, nave), z(18), z(38), PALE, CHURCH, 6.2, 1)
    pitched(mesh, frame, 2.1, 92, nave + 0.5, z(38), z(50), SLATES, PALE)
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


def basilica(mesh: Mesh, terrain: Terrain, building: Building, block_: Block):
    """Saint-Nicolas: a tall neo-gothic nave behind a single tower of darker stone, whose spire reaches 85 m, between two turrets."""
    frame = Frame((355244.4, 6689384.2), (0, 1))
    ground = float(terrain.height(frame.rectangle(0, 78, -16, 16)).min()) - 1
    z = lambda height: ground + 1 + height
    nave, aisle, lead, white, dark = 5.2, 14.6, surface(CONCRETE, 0x7E8487), surface(ASHLAR, 0xCDC6B8), surface(ASHLAR, 0xA99B88)
    block(mesh, frame.rectangle(5, 58, -aisle, aisle), ground, z(13.5), white, CHURCH, 6, 1, lid=lead)
    block(mesh, frame.rectangle(5, 58, -nave, nave), z(13.5), z(26), white, CHURCH, 6, 1)
    pitched(mesh, frame, 9, 58, nave + 0.4, z(26), z(33), SLATES, white)
    block(mesh, frame.rectangle(34, 44.5, -16.4, 16.4), ground, z(26), white, CHURCH, 6, 1)
    pitched(mesh, Frame(frame([(39.2, 0)])[0], frame.v), -16.4, 16.4, 5.6, z(26), z(33), SLATES, white)
    half = np.linspace(-np.pi / 2, np.pi / 2, 9)
    apse = lambda radius: frame(np.column_stack([58 + radius * np.cos(half), radius * np.sin(half)]))
    block(mesh, apse(aisle), ground, z(13.5), white, CHURCH, 5.7, 1, lid=lead)
    block(mesh, apse(nave), z(13.5), z(26), white, CHURCH, 2.1, 1)
    rim = lift(apse(nave + 0.4), z(26))
    mesh.add(np.stack([rim[:-1], rim[1:], np.broadcast_to(lift(frame([(58, 0)]), z(33)), rim[1:].shape)], 1), SLATES)
    buttresses(mesh, frame, [16.5, 22.5, 28.5, 50, 56], aisle, nave, ground, z(0), (15.5, 22), white)
    lathe(mesh, frame([(39.2, 0)])[0], [(1.1, z(31)), (1.0, z(37)), (0.1, z(48))], SLATES, 8)

    # The front of the aisles, which rises towards the tower, and a turret at each end.
    face = Frame(frame([(4, 0)])[0], -frame.v)
    for side in (-1, 1):
        x = lambda near, far: tuple(sorted((side * near, side * far)))
        shape = shapely.Polygon([(side * 4.5, ground), (side * 14, ground), (side * 14, z(13.8)), (side * 4.5, z(18.5))])
        gallery = [pointed(side * at, 0.4, z(10.8), z(13)) for at in (7.3, 8.5, 9.7, 10.9, 12.1)]
        wall(mesh, face, shape, gallery, white, PANES, 1.0)
        block(mesh, face.rectangle(*x(5, 13.5), -0.3, 0.1), z(10), z(10.4), white, under=True)
        turret = frame([(5, -side * 14)])[0]
        lathe(mesh, turret, [(2.0, ground), (1.9, z(14.5)), (2.2, z(14.7)), (2.2, z(15.2)), (1.3, z(15.2)), (1.3, z(18.4)), (1.9, z(18.4)), (1.9, z(18.9)), (0.05, z(26.5))], white, 8, start=np.pi / 8)
        for i in range(8):  # the open lantern under its spire
            way = np.array([np.cos(i * np.pi / 4), np.sin(i * np.pi / 4)])
            beam(mesh, [*(turret + way * 1.75), z(15.2)], [*(turret + way * 1.75), z(18.4)], 0.32, white)
        pier = frame([(3.6, -side * 6.8)])[0]
        mesh.box(pier, frame.u, 1.8, 1.3, ground, z(17), white)
        spike(mesh, pier, z(17), z(23.5), 0.95, white, np.pi / 4)
        portal(mesh, frame, 4, -side * 10.2, 4.0, 7.4, z(0), white, inner=1.0, peak=1.0)

    # The tower over the main door: a tall blind arch with the clock, the bells, then a lantern under the spire.
    ring = frame.rectangle(0, 10, -5.2, 5.2)
    front = Frame(ring[3], ring[0] - ring[3])
    block(mesh, frame.rectangle(0.7, 9.3, -4.5, 4.5), ground, z(40), dark)
    niche = pointed(5.2, 3.1, z(12.2), z(23.5))
    wall(mesh, front, shapely.box(0, ground, 10.4, z(25)), [niche], dark, white, 0.6)
    for x in (3.55, 6.85):
        for low, high, wide in ((12.9, 15.0, 0.28), (16, 19.8, 0.32)):
            for shift in (-0.6, 0.6):
                panel(mesh, front, pointed(x + shift, wide, z(low), z(high)), 0.55, PANES)
        ornament(prism)(mesh, front, pointed(x, 1.45, z(15.6), z(21)).difference(pointed(x, 1.2, z(15.5), z(20.6))), 0.4, 0.58, white)
    ornament(prism)(mesh, front, pointed(5.2, 3.8, z(12.2), z(24.7)).difference(pointed(5.2, 3.4, z(12.1), z(24.1))), -0.2, 0, dark)
    dial = shapely.Point(5.2, z(21.7)).buffer(0.75)
    panel(mesh, front, dial, 0.5, surface(PLASTER, 0x3A3A3C))
    for angle, length in ((1.1, 0.5), (2.6, 0.62)):
        panel(mesh, front, shapely.LineString([(5.2, z(21.7)), (5.2 + np.cos(angle) * length, z(21.7) + np.sin(angle) * length)]).buffer(0.06), 0.46, surface(PLASTER, 0xD8B45A))
    for a, b in ((0, 1), (1, 2), (2, 3)):
        wall(mesh, Frame(ring[a], ring[b] - ring[a]), shapely.box(0, ground, np.linalg.norm(ring[b] - ring[a]), z(25)), [], dark, None, 0.5)
    bells = lambda length: [pointed(length / 2 + shift, 0.85, z(27), z(36.5)) for shift in (-2.3, 0, 2.3)]
    stage(mesh, ring, z(25), z(40), white, LOUVRES, bells)
    for a, b in zip(ring, np.roll(ring, -1, axis=0)):
        side_face, length = Frame(a, b - a), np.linalg.norm(b - a)
        balustrade(mesh, side_face, 0, length, z(40.6), z(41.8), white, 0.7)
        for hole in bells(length):
            tracery(mesh, side_face, hole, 2, white, bar=0.14)
    for level, cover in ((11, dark), (24.6, white), (39.9, white)):
        block(mesh, frame.rectangle(-0.4, 10.4, -5.6, 5.6), z(level), z(level + 0.6), cover, under=True)
    for u in (0, 10):
        for v in (-5.2, 5.2):
            place = frame([(u, v)])[0]
            for top, size in ((14, 2.7), (25, 2.2)):
                mesh.box(place, frame.u, size, size, ground, z(top), dark)
            mesh.box(place, frame.u, 1.7, 1.7, z(25), z(41), white)
            lathe(mesh, place, [(1.1, z(41)), (1.1, z(45)), (1.4, z(45.2))], white, 8, start=np.pi / 8)
            spike(mesh, place, z(45.2), z(54), 1.2, white, np.pi / 8, 8)
    middle = frame([(5, 0)])[0]
    lathe(mesh, middle, [(3.0, z(40.5)), (3.0, z(50))], LOUVRES, 8, start=np.pi / 8)
    turn = np.pi / 8 + np.arange(8) * np.pi / 4
    stage(mesh, middle + 4.0 * np.column_stack([np.cos(turn), np.sin(turn)]), z(40.5), z(50), white, LOUVRES, lambda length: [pointed(length / 2, 0.85, z(42.5), z(48.6))], 0.5)
    lathe(mesh, middle, [(4.4, z(50)), (4.4, z(50.6)), (3.8, z(50.8)), (0.12, z(84)), (0, z(85))], surface(ASHLAR, 0xBFB6A3), 8, start=np.pi / 8)
    for angle in turn:  # small gables at the foot of the spire
        spike(mesh, middle + 4.0 * np.array([np.cos(angle), np.sin(angle)]), z(50.6), z(56), 0.45, white, angle)
    portal(mesh, frame, 0, 0, 7.0, 10.4, z(0), dark, inner=2.2, doors=4.6, peak=0.6)
