"""Passage Pommeraye: a covered arcade cut through a block, whose two streets are 8 m apart in height.

An upper gallery, a hall with a grand staircase and balconies, and a lower gallery. Lengths run from the upper street (u = 0) to the lower one.
"""

import numpy as np
import shapely

from buildings import NOBLE, TUFFEAU, Block
from ground import CURB, Terrain
from mesh import PLASTER, SLABS, Facade, Mesh, polygons, surface, triangulate
from shapes import Frame, beam, block, lathe, statue, steps

NARROW, WIDE = 2.1, 4.7  # half widths of the galleries and of the hall
HALL = (40.0, 63.0)
PORCH = 8.0  # metres of building kept above each entrance
OPENING = 5.2
WALL = 0.3  # room for our own walls inside the cut
TALL = 8.4  # walls above the upper floor

STONE = TUFFEAU[2]
FLOOR, IRON = surface(SLABS, 0xB3A78F), surface(PLASTER, 0x35443F)
MARBLE, LAMP, WOOD = surface(PLASTER, 0xD2CDC0), surface(PLASTER, 0xFFF0C4), surface(PLASTER, 0x5A3D28)


def _frame(place: np.ndarray) -> tuple[Frame, float]:
    return Frame(place[:2], place[2:4] - place[:2]), float(np.linalg.norm(place[2:4] - place[:2]))


def _strip(frame: Frame, u0: float, u1: float, half: float) -> shapely.Polygon:
    return shapely.Polygon(frame.rectangle(u0, u1, -half, half))


def outline(place: np.ndarray) -> shapely.Geometry:
    """What to take out of the buildings."""
    frame, length = _frame(place)
    return shapely.union(_strip(frame, -3, length + 3, NARROW + WALL), _strip(frame, HALL[0] - WALL, HALL[1] + WALL, WIDE + WALL))


def dug(place: np.ndarray, removed: list) -> shapely.Geometry:
    """Where the ground gives way to our own floors: up to the fronts of the buildings, not into the street."""
    frame, length = _frame(place)
    inner = shapely.intersection(outline(place), _strip(frame, 3, length - 3, 20))
    return shapely.union_all([inner, *(shapely.intersection(piece, outline(place)) for piece, _ in removed)], grid_size=0.01)


def _flat(mesh: Mesh, area, height: float, cover, under=False):
    for part in polygons(area):
        triangles = triangulate(part)
        lift = lambda t: np.concatenate([t, np.full((*t.shape[:-1], 1), height)], -1)
        mesh.add(lift(triangles), cover)
        if under:
            mesh.add(lift(triangles[:, ::-1]) - [0, 0, 0.3], cover)


def add_passage(mesh: Mesh, terrain: Terrain, place: np.ndarray, near: Block):
    frame, length = _frame(place)
    top_floor, low_floor = (float(terrain.height(frame([(u, 0)]))[0]) + CURB for u in (0, length))
    middle, ceiling = (top_floor + low_floor) / 2, top_floor + TALL
    low_ceiling = low_floor + 11.8
    hole = dug(place, near.removed)
    start, end = HALL

    def wall(a, b, low, high, floors, seed=2):
        """Seen from its left, walking from a to b, both (u, v)."""
        (p, q), wide = frame([a, b]), np.hypot(b[0] - a[0], b[1] - a[1])
        corners = [np.array([[*point, z]]) for point, z in ((q, low), (p, low), (p, high), (q, high))]
        count = max(1, round(wide / 3.0))
        bays = [np.array([pair], float) for pair in ((0, 0), (count, 0), (count, floors), (0, floors))] if floors else None
        mesh.quads(*corners, STONE, bays=bays, facade=Facade(NOBLE, floors, seed) if floors else Facade(0, 0, 0))

    # Floors, reaching a little under the pavement of both streets.
    _flat(mesh, shapely.intersection(hole.buffer(0.4), _strip(frame, -4, start, NARROW + WALL)), top_floor, FLOOR)
    _flat(mesh, _strip(frame, start - WALL, start + 2, WIDE + WALL), top_floor, FLOOR)
    _flat(mesh, _strip(frame, start - WALL, end + WALL, WIDE + WALL), low_floor, FLOOR)
    _flat(mesh, shapely.intersection(hole.buffer(0.4), _strip(frame, end, length + 4, NARROW + WALL)), low_floor, FLOOR)

    built = shapely.union_all([piece for piece, _ in near.removed], grid_size=0.01)
    for side in (-1, 1):
        # The fronts are not square to the passage: each wall stops where its own side meets the street.
        line = shapely.intersection(shapely.LineString(frame([(-3, side * NARROW), (length + 3, side * NARROW)])), built)
        inside = (shapely.get_coordinates(line) - frame.origin) @ frame.u
        first, last = inside.min() + 0.05, inside.max() - 0.05
        ways = lambda a, b: (a, b) if side > 0 else (b, a)  # keep the visible face inwards
        shown = lambda u0, u1, v, low, high, floors: wall(*ways((u1, side * v), (u0, side * v)), low, high, floors)
        shown(first, start, NARROW, top_floor, ceiling, 2)
        shown(end, last, NARROW, low_floor, low_ceiling, 3)
        shown(start, end, WIDE, low_floor, ceiling, 4)
        across = lambda u, low, high, back: wall(*((u, side * NARROW), (u, side * WIDE))[::-1 if (side > 0) != back else 1], low, high, 0)
        across(start, top_floor, ceiling, False)
        across(end, low_floor, ceiling, True)
    wall((start, -WIDE), (start, WIDE), low_floor, top_floor, 0)
    wall((start, WIDE), (start, -WIDE), low_floor, top_floor, 0)
    for a, b in (((end, -NARROW), (end, NARROW)), ((end, NARROW), (end, -NARROW))):
        wall(a, b, low_ceiling + 1.4, ceiling, 0)

    # Grand staircase: two flights and a landing that opens on the middle balconies.
    u0, u1, u2, u3 = start + 2, start + 9, start + 11.5, start + 18.5
    steps(mesh, frame, u1, u0, 1.6, middle, top_floor, low_floor - 0.1, STONE)
    steps(mesh, frame, u3, u2, 1.6, low_floor, middle, low_floor - 0.1, STONE)
    block(mesh, frame.rectangle(u1, u2, -1.6, 1.6), low_floor, middle, STONE, lid=FLOOR)
    _flat(mesh, _strip(frame, u1, u2, WIDE), middle, FLOOR, under=True)

    def railing(a, b):
        """Between two (u, v, height) points."""
        a, b = np.array(a, float), np.array(b, float)
        rise = np.array([0, 0, 1.0])
        beam(mesh, *frame.space([a + rise, b + rise]), 0.11, WOOD)
        beam(mesh, *frame.space([a + rise * 0.12, b + rise * 0.12]), 0.07, IRON)
        for t in np.linspace(0, 1, max(2, round(np.linalg.norm(b - a) / 0.45))):
            foot = a + (b - a) * t
            beam(mesh, *frame.space([foot, foot + rise]), 0.045, IRON)

    def lamp_bearer(u, v, height):
        spot = frame([(u, v)])[0]
        mesh.box(spot, frame.u, 0.5, 0.5, height, height + 1.15, STONE)
        statue(mesh, spot, height + 1.15, 0.72, MARBLE)
        lathe(mesh, spot, [(0.03, height + 2.5), (0.03, height + 2.85), (0.17, height + 2.95), (0.2, height + 3.12), (0.12, height + 3.28), (0, height + 3.32)], LAMP, 8)

    edge = WIDE - 2.0
    for side in (-1, 1):
        for height, reach in ((top_floor, start + 2), (middle, u2)):
            block(mesh, frame.rectangle(reach, end, *sorted((side * edge, side * WIDE))), height - 0.3, height, STONE, lid=FLOOR, under=True)
            railing((reach, side * edge, height), (end - (2 if height == top_floor else 0), side * edge, height))
        railing((u1, side * (WIDE - 0.02), middle), (u1, side * 1.6, middle))
        railing((u0, side * 1.6, top_floor), (u1, side * 1.6, middle))
        railing((u2, side * 1.6, middle), (u3, side * 1.6, low_floor))
        railing((u2, side * 1.6, middle), (u2, side * edge, middle))
        railing((u0, side * 1.6, top_floor), (u0, side * edge, top_floor))
        for u in (u0, start + 7.5, start + 13, start + 18.5):
            lamp_bearer(u, side * edge, top_floor)
        for u, height in ((u1, middle), (u2, middle), (u3, low_floor)):
            lamp_bearer(u, side * 1.75, height)
        for u in np.arange(start + 2.2, end, 5.2):
            lathe(mesh, frame([(u, side * edge)])[0], [(0.2, low_floor), (0.2, low_floor + 0.3), (0.12, low_floor + 0.45), (0.1, top_floor - 0.5), (0.2, top_floor - 0.3)], IRON, 8)
    block(mesh, frame.rectangle(end - 2, end, -edge, edge), top_floor - 0.3, top_floor, STONE, lid=FLOOR, under=True)
    railing((end - 2, -edge, top_floor), (end - 2, edge, top_floor))

    # Glazed roofs: only their ironwork, the panes would hide the sky.
    for a, b, half, eaves in ((PORCH, start, NARROW, ceiling), (start, end, WIDE, ceiling), (end, length - PORCH, NARROW, low_ceiling)):
        ridge = eaves + half * 0.55
        bars = np.linspace(a, b, round((b - a) / 1.15) + 1)
        for side in (-1, 1):
            for u in bars:
                beam(mesh, *frame.space([(u, side * half, eaves), (u, 0, ridge)]), 0.07, IRON)
            for t in (0, 0.5):
                beam(mesh, *frame.space([(u, side * half * (1 - t), eaves + (ridge - eaves) * t) for u in (a, b)]), 0.13 if t == 0 else 0.06, IRON)
        beam(mesh, *frame.space([(a, 0, ridge), (b, 0, ridge)]), 0.14, IRON)

    # The buildings go on above both entrances.
    for u0, u1, floor, face in ((-3, PORCH, top_floor, -1), (length - PORCH, length + 3, low_floor, 1)):
        for piece, gutter in near.removed:
            for part in polygons(shapely.intersection(piece, _strip(frame, u0, u1, NARROW + WALL))):
                if part.area < 4:
                    continue
                corners = shapely.get_coordinates(shapely.geometry.polygon.orient(part).exterior)[:-1]
                floors = max(2, round((gutter - floor) / 3.6))
                block(mesh, corners, floor + OPENING, gutter, STONE, NOBLE, 2.7, floors, first=1, seed=2, under=True, lid=surface(PLASTER, 0x6A6F76))
                sides = list(zip(corners, np.roll(corners, -1, axis=0)))
                a, b = max(sides, key=lambda s: ((s[0] + s[1]) / 2 - frame.origin) @ frame.u * face if np.linalg.norm(s[1] - s[0]) > 2 else -np.inf)
                along = (b - a) / np.linalg.norm(b - a)
                out = np.array([along[1], -along[0]])
                for corner, inward in ((a, along), (b, -along)):
                    mesh.box(corner + inward * 0.3 + out * 0.1, along, 0.6, 0.7, floor - 0.6, floor + OPENING, STONE)
                    statue(mesh, corner + inward * 0.35 + out * 0.25, floor + OPENING + 0.75, 0.8, MARBLE)
                wide = np.linalg.norm(b - a)
                mesh.box((a + b) / 2 + out * 0.2, along, wide + 0.3, 0.8, floor + OPENING, floor + OPENING + 0.75, STONE)
                mesh.box((a + b) / 2 + out * 0.35, along, wide - 1.4, 0.2, floor + OPENING - 0.75, floor + OPENING - 0.05, IRON)
                mesh.box((a + b) / 2 + out * 0.46, along, wide - 1.8, 0.04, floor + OPENING - 0.5, floor + OPENING - 0.3, surface(PLASTER, 0xC9A24A))
