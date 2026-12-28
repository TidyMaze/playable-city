"""Solids that landmarks are made of."""

import numpy as np
import shapely

from mesh import Facade, Mesh, NO_FACADE, Surface, ornament, polygons, triangulate


class Frame:
    """Local metres: u forward, v to the left."""

    def __init__(self, origin, ahead):
        self.origin = np.array(origin, float)
        self.u = np.array(ahead, float) / np.linalg.norm(ahead)
        self.v = np.array([-self.u[1], self.u[0]])

    def __call__(self, points) -> np.ndarray:
        points = np.atleast_2d(np.array(points, float))
        return self.origin + points[:, :1] * self.u + points[:, 1:2] * self.v

    def rectangle(self, u0, u1, v0, v1) -> np.ndarray:
        return self([(u0, v0), (u1, v0), (u1, v1), (u0, v1)])

    def space(self, points) -> np.ndarray:
        """The same for (u, v, altitude)."""
        points = np.atleast_2d(np.array(points, float))
        return np.column_stack([self(points[:, :2]), points[:, 2]])


def lift(points: np.ndarray, height) -> np.ndarray:
    return np.column_stack([points, np.broadcast_to(height, len(points))])


def block(mesh: Mesh, ring: np.ndarray, base: float, top: float, cover: Surface, style=0, bay=5.5, floors=1, lid: Surface | None = None,
          first=0, seed=7, under=False):
    """Walls around a counter-clockwise ring, and a flat top. `first`: the lowest floor shown. `under`: close it below too."""
    a, b = ring, np.roll(ring, -1, axis=0)
    bays, facade = None, NO_FACADE
    if style:
        count = np.maximum(1, np.round(np.linalg.norm(b - a, axis=1) / bay))
        zero, low, full = np.zeros(len(a)), np.full(len(a), float(first)), np.full(len(a), float(floors))
        bays = [np.column_stack(pair) for pair in ((zero, low), (count, low), (count, full), (zero, full))]
        facade = Facade(style, floors, seed)
    mesh.quads(lift(a, base), lift(b, base), lift(b, top), lift(a, top), cover, bays=bays, facade=facade)
    roof = triangulate(shapely.Polygon(ring))
    mesh.add(np.concatenate([roof, np.full((*roof.shape[:-1], 1), top)], -1), lid or cover)
    if under:
        mesh.add(np.concatenate([roof[:, ::-1], np.full((*roof.shape[:-1], 1), base)], -1), cover)


def slab(mesh: Mesh, shape: shapely.Polygon, low: float, high: float, cover: Surface, lid: Surface | None = None):
    """A level plate of any outline, closed on both sides. Holes go right through."""
    face = triangulate(shape)
    mesh.add(np.concatenate([face, np.full((*face.shape[:-1], 1), high)], -1), lid or cover)
    mesh.add(np.concatenate([face[:, ::-1], np.full((*face.shape[:-1], 1), low)], -1), cover)
    shape = shapely.geometry.polygon.orient(shape)
    for ring in (shape.exterior, *shape.interiors):
        points = shapely.get_coordinates(ring)
        a, b = points[:-1], points[1:]
        mesh.quads(lift(a, low), lift(b, low), lift(b, high), lift(a, high), cover)


def lace(shape: shapely.Polygon, size: float, bar: float, seed=7) -> shapely.Geometry:
    """A shape pierced with rounded holes of about this size, which leave irregular bars between them."""
    west, south, east, north = shape.bounds
    grid = np.stack(np.meshgrid(np.arange(west, east + size, size), np.arange(south, north + size, size)), -1).reshape(-1, 2)
    points = grid + np.random.default_rng(seed).uniform(-0.4, 0.4, grid.shape) * size
    cells = shapely.intersection(shapely.get_parts(shapely.voronoi_polygons(shapely.multipoints(points))), shape.buffer(-bar / 2, join_style="mitre"))
    holes = shapely.buffer(shapely.buffer(cells, -bar / 2 - size * 0.18, quad_segs=2), size * 0.18, quad_segs=2)
    return shape.difference(shapely.union_all(shapely.simplify(holes, size * 0.03)))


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


def pointed(middle: float, half: float, foot: float, top: float) -> shapely.Polygon:
    """An opening under a pointed arch."""
    t = np.linspace(0, 1, 7)
    across, up = half * (1 - t ** 2.2), top - half * 1.6 * (1 - np.sin(t * np.pi / 2))
    return shapely.Polygon([(middle + half, foot), *zip(middle + across, up), *zip(middle - across[-2::-1], up[-2::-1]), (middle - half, foot)]).buffer(0)


def wall(mesh: Mesh, frame: Frame, shape: shapely.Polygon, holes: list, cover: Surface, back: Surface | None = None, depth=0.6):
    """A wall drawn as (u, altitude) with openings, seen from the right of u. `back`: closes the openings at the far side."""
    for part in polygons(shape.difference(shapely.union_all(holes))):
        prism(mesh, frame, part, 0, depth, cover)
    for hole in holes if back else []:
        panel(mesh, frame, hole, depth - 0.02, back)


def panel(mesh: Mesh, frame: Frame, shape: shapely.Polygon, v: float, cover: Surface):
    """A flat shape drawn as (u, altitude), seen from the right of u."""
    face = triangulate(shape).reshape(-1, 2)
    mesh.add(frame.space(np.column_stack([face[:, 0], np.full(len(face), v), face[:, 1]])).reshape(-1, 3, 3), cover)


def stage(mesh: Mesh, ring: np.ndarray, low: float, high: float, cover: Surface, back: Surface, holes, depth=0.6):
    """One storey of a tower with openings on every side. `holes(length)` gives them for a wall of that length."""
    for a, b in zip(ring, np.roll(ring, -1, axis=0)):
        length = np.linalg.norm(b - a)
        wall(mesh, Frame(a, b - a), shapely.box(0, low, length, high), holes(length), cover, back, depth)


@ornament
def tracery(mesh: Mesh, frame: Frame, hole: shapely.Polygon, lights: int, cover: Surface, v=0.25, bar=0.16):
    """Stone bars in a church window: upright ones below, a net of round holes in the arch."""
    left, foot, right, top = hole.bounds
    spring = top - (right - left) * 0.8
    head = hole.intersection(shapely.box(left, spring, right, top))
    bars = [shapely.box(x - bar / 2, foot, x + bar / 2, spring + 0.1) for x in np.linspace(left, right, lights + 1)[1:-1]]
    bars += [lace(part, (right - left) / lights * 0.85, bar) for part in polygons(head)] + [shapely.box(left, spring - bar / 2, right, spring + bar / 2)]
    for part in polygons(shapely.union_all(bars).intersection(hole)):
        prism(mesh, frame, part, v, v + 0.15, cover)


@ornament
def balustrade(mesh: Mesh, frame: Frame, u0: float, u1: float, low: float, high: float, cover: Surface, pitch=0.8, v=0.0):
    """A pierced stone parapet."""
    count = max(1, round((u1 - u0) / pitch))
    pitch = (u1 - u0) / count
    holes = [shapely.box(u0 + (i + 0.2) * pitch, low + 0.15, u0 + (i + 0.8) * pitch, high - 0.2) for i in range(count)]
    for part in polygons(shapely.box(u0, low, u1, high).difference(shapely.union_all(holes))):
        prism(mesh, frame, part, v, v + 0.25, cover)


def pitched(mesh: Mesh, frame: Frame, u0, u1, half, eaves, ridge, cover: Surface, gable: Surface):
    """A two-sided roof along u."""
    right, left, middle = (lift(frame([(u0, v), (u1, v)]), z) for v, z in ((-half, eaves), (half, eaves), (0, ridge)))
    mesh.quads(right[:1], right[1:], middle[1:], middle[:1], cover)
    mesh.quads(left[1:], left[:1], middle[:1], middle[1:], cover)
    mesh.add(np.stack([np.stack([left[0], right[0], middle[0]]), np.stack([right[1], left[1], middle[1]])]), gable)


def lathe(mesh: Mesh, centre, profile, cover: Surface, sides=16, start=0.0, turn=2 * np.pi):
    """Turn a list of (radius, height), from bottom to top, around a vertical axis. More than eight sides look round."""
    angle = start + np.linspace(0, turn, sides + 1)
    way = np.column_stack([np.cos(angle), np.sin(angle)])
    rings = [lift(centre + r * way, z) for r, z in profile]
    if sides <= 8:
        for low, high in zip(rings, rings[1:]):
            mesh.quads(low[:-1], low[1:], high[1:], high[:-1], cover)
        return
    slopes = np.diff(np.array(profile, float), axis=0)
    along, up = angle * max(r for r, _ in profile), np.append(0, np.cumsum(np.linalg.norm(slopes, axis=1)))
    out = np.column_stack([slopes[:, 1], -slopes[:, 0]]) / np.maximum(np.linalg.norm(slopes, axis=1, keepdims=True), 1e-9)
    for i, (low, high) in enumerate(zip(rings, rings[1:])):
        # Shared with the next part of the profile unless there is an edge between them.
        ends = [out[i] + (out[k] if 0 <= k < len(out) and out[i] @ out[k] > 0.7 else 0) for k in (i - 1, i + 1)]
        below, above = (np.column_stack([way * end[0], np.full(len(way), end[1])]) for end in ends)
        mesh.smooth((low[:-1], low[1:], high[1:], high[:-1]), (below[:-1], below[1:], above[1:], above[:-1]),
                    unroll(along[:-1], along[1:], up[i], up[i + 1]), cover)


def unroll(left, right, low, high):
    return [np.column_stack([side, np.full(len(side), height)]) for side, height in ((left, low), (right, low), (right, high), (left, high))]


def tube(mesh: Mesh, path, radii, cover: Surface, sides=8, flat=1.0):
    """A closed tube along a line of points. `flat` stretches it sideways."""
    path = np.array(path, float)
    radii = np.broadcast_to(radii, len(path))
    along = np.gradient(path, axis=0)
    along /= np.linalg.norm(along, axis=1, keepdims=True)
    span = path[-1] - path[0]
    up = np.array([0, 0, 1.0]) if abs(span[2]) < 0.9 * np.linalg.norm(span) else np.array([1.0, 0, 0])
    side = np.cross(along, up)
    side /= np.linalg.norm(side, axis=1, keepdims=True) + 1e-9
    top = np.cross(side, along)
    turn = np.linspace(0, 2 * np.pi, sides + 1) + np.pi / sides
    rings = [p + r * (np.cos(turn)[:, None] * s * flat + np.sin(turn)[:, None] * t) for p, r, s, t in zip(path, radii, side, top)]
    slope = np.gradient(radii) / np.maximum(np.linalg.norm(np.gradient(path, axis=0), axis=1), 1e-9)
    ways = [ring - p - t * r * s for ring, p, t, r, s in zip(rings, path, along, radii, slope)]
    around, up = turn * float(radii.max()), np.append(0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1)))
    for i, (low, high, below, above) in enumerate(zip(rings, rings[1:], ways, ways[1:])):
        if sides <= 8:
            mesh.quads(low[1:], low[:-1], high[:-1], high[1:], cover)
        else:
            mesh.smooth((low[1:], low[:-1], high[:-1], high[1:]), (below[1:], below[:-1], above[:-1], above[1:]),
                        unroll(around[1:], around[:-1], up[i], up[i + 1]), cover)
    for ring, centre, order in ((rings[0], path[0], 1), (rings[-1], path[-1], -1)):
        fan = np.stack([np.broadcast_to(centre, ring[1:].shape), ring[:-1], ring[1:]], 1)
        mesh.add(fan if order > 0 else fan[:, [0, 2, 1]], cover)


def beam(mesh: Mesh, a, b, size: float, cover: Surface):
    """A square bar between two points."""
    tube(mesh, [a, b], size / 2 ** 0.5, cover, 4)


def railing(mesh: Mesh, path, heights, cover: Surface, size=0.06, spacing=2.4):
    """Bars at these heights along a line of points, on posts."""
    for a, b in zip(np.array(path, float)[:-1], np.array(path, float)[1:]):
        for height in heights:
            beam(mesh, a + [0, 0, height], b + [0, 0, height], size, cover)
        count = max(1, round(np.linalg.norm(b - a) / spacing))
        for i in range(count + 1):
            foot = a + (b - a) * i / count
            beam(mesh, foot, foot + [0, 0, max(heights)], size, cover)


def lattice(mesh: Mesh, start: np.ndarray, end: np.ndarray, bays: int, cover: Surface, thick=0.3):
    """A girder between two four-cornered ends: chords, frames and diagonals."""
    at = [start + (end - start) * i / bays for i in range(bays + 1)]
    for k in range(4):
        beam(mesh, start[k], end[k], thick, cover)
    for i, (now, then) in enumerate(zip(at, at[1:])):
        for k in range(4):
            beam(mesh, now[k], now[(k + 1) % 4], thick * 0.6, cover)
            beam(mesh, now[k if i % 2 else (k + 1) % 4], then[(k + 1) % 4 if i % 2 else k], thick * 0.6, cover)


# Strokes of capital letters, 1 high and 0.6 wide. Only those that a sign needs so far.
LETTERS = {
    "A": [[(0, 0), (0.3, 1), (0.6, 0)], [(0.12, 0.4), (0.48, 0.4)]],
    "D": [[(0, 0), (0, 1), (0.4, 1), (0.6, 0.8), (0.6, 0.2), (0.4, 0), (0, 0)]],
    "E": [[(0.6, 1), (0, 1), (0, 0), (0.6, 0)], [(0, 0.5), (0.45, 0.5)]],
    "G": [[(0.6, 1), (0, 1), (0, 0), (0.6, 0), (0.6, 0.45), (0.35, 0.45)]],
    "M": [[(0, 0), (0, 1), (0.3, 0.4), (0.6, 1), (0.6, 0)]],
    "N": [[(0, 0), (0, 1), (0.6, 0), (0.6, 1)]],
    "O": [[(0, 0), (0, 1), (0.6, 1), (0.6, 0), (0, 0)]],
    "P": [[(0, 0), (0, 1), (0.6, 1), (0.6, 0.5), (0, 0.5)]],
    "R": [[(0, 0), (0, 1), (0.6, 1), (0.6, 0.5), (0, 0.5)], [(0.2, 0.5), (0.6, 0)]],
    "S": [[(0.6, 1), (0, 1), (0, 0.5), (0.6, 0.5), (0.6, 0), (0, 0)]],
    "T": [[(0, 1), (0.6, 1)], [(0.3, 1), (0.3, 0)]],
    "Y": [[(0, 1), (0.3, 0.5), (0.6, 1)], [(0.3, 0.5), (0.3, 0)]],
}


@ornament
def lettering(mesh: Mesh, text: str, a: np.ndarray, b: np.ndarray, height: float, cover: Surface):
    """Capitals filling the line from a to b, on a wall seen with a to its left."""
    pitch = np.linalg.norm(b - a) / len(text)
    along, size = (b - a) / np.linalg.norm(b - a), pitch / 0.85
    for i, letter in enumerate(text):
        for stroke in LETTERS.get(letter, []):
            points = [[*(a + along * (i * pitch + x * size)), height + z * size] for x, z in stroke]
            for now, then in zip(points, points[1:]):
                beam(mesh, now, then, size * 0.16, cover)


def steps(mesh: Mesh, frame: Frame, u0: float, u1: float, half: float, low: float, high: float, foot: float, cover: Surface):
    """A straight flight between u0 (at `low`) and u1 (at `high`), solid down to `foot`."""
    count = max(1, round((high - low) / 0.17))
    run = (u1 - u0) / count
    for i in range(count):
        mesh.box(frame([(u0 + (i + 0.5) * run, 0)])[0], frame.u, abs(run), half * 2, foot, low + (i + 1) * (high - low) / count, cover)


FIGURE = [(0.36, 0), (0.31, 0.25), (0.24, 0.75), (0.19, 1.05), (0.23, 1.28), (0.21, 1.42), (0.07, 1.53), (0.07, 1.6), (0.12, 1.68), (0.13, 1.79), (0.08, 1.9), (0, 1.92)]


@ornament
def statue(mesh: Mesh, place: np.ndarray, base: float, size: float, cover: Surface, sides=10, ahead=(1.0, 0.0), raised=False):
    """A draped standing figure, 1.92 m tall at size 1. `raised`: one arm up."""
    lathe(mesh, place, [(r * size, base + h * size) for r, h in FIGURE], cover, sides)
    frame = Frame(place, ahead)
    for side in (-1, 1):
        up = raised and side < 0
        arm = [(0, 0.2, 1.4), (0.12, 0.42, 1.62), (0.16, 0.44, 2.0)] if up else [(0, 0.2, 1.4), (0.06, 0.33, 1.12), (0.24, 0.2, 0.98)]
        tube(mesh, frame.space([(u * size, side * v * size, base + h * size) for u, v, h in arm]), np.array([0.075, 0.062, 0.045]) * size, cover, 6)


@ornament
def reclining(mesh: Mesh, place: np.ndarray, ahead, base: float, size: float, cover: Surface):
    """A figure lying on one elbow, 2.3 m long at size 1, its feet ahead."""
    frame = Frame(place, ahead)
    limb = lambda points, radii: tube(mesh, frame.space([(u * size, v * size, base + h * size) for u, v, h in points]), np.array(radii) * size, cover, 10)
    limb([(0.12, 0, 0.24), (-0.25, 0, 0.36), (-0.6, 0, 0.72), (-0.72, 0, 0.95), (-0.76, 0, 1.04)], [0.27, 0.25, 0.25, 0.17, 0.07])
    limb([(-0.76, 0, 1.0), (-0.76, 0, 1.1), (-0.75, 0, 1.22), (-0.74, 0, 1.34)], [0.07, 0.13, 0.14, 0.05])
    limb([(0.0, -0.12, 0.24), (0.62, -0.14, 0.48), (1.1, -0.12, 0.14), (1.36, -0.1, 0.1)], [0.2, 0.14, 0.1, 0.06])
    limb([(0.0, 0.12, 0.22), (0.7, 0.16, 0.2), (1.3, 0.16, 0.1), (1.5, 0.16, 0.12)], [0.2, 0.14, 0.1, 0.06])
    limb([(-0.68, -0.22, 0.88), (-0.86, -0.3, 0.45), (-0.62, -0.3, 0.1)], [0.09, 0.075, 0.06])
    limb([(-0.66, 0.22, 0.88), (-0.28, 0.34, 0.68), (0.12, 0.28, 0.6)], [0.09, 0.07, 0.05])


def column(mesh: Mesh, place: np.ndarray, base: float, top: float, radius: float, cover: Surface, sides=12, along=(1.0, 0.0)):
    square = np.array(along)
    mesh.box(place, square, radius * 2.7, radius * 2.7, base, base + radius * 0.6, cover)
    lathe(mesh, place, [(radius * 1.2, base + radius * 0.6), (radius, base + radius), (radius * 0.86, top - radius * 2), (radius * 1.25, top - radius * 0.5)], cover, sides)
    mesh.box(place, square, radius * 2.7, radius * 2.7, top - radius * 0.5, top, cover)


def portico(mesh: Mesh, frame: Frame, half: float, deep: float, base: float, tall: float, count: int, cover: Surface, roof: Surface | None = None, rise=0.0):
    """Columns in front of a wall. The frame starts at the foot of the wall and points away from it."""
    top = base + tall
    for i in range(3):
        block(mesh, frame.rectangle(0, deep + 1.4 - i * 0.4, -half - 0.8 + i * 0.3, half + 0.8 - i * 0.3), base - 1.5, base - 0.32 + i * 0.16, cover)
    for v in np.linspace(-half + 0.8, half - 0.8, count):
        column(mesh, frame([(deep - 0.8, v)])[0], base, top, tall / 19, cover, along=frame.u)
    block(mesh, frame.rectangle(0, deep, -half, half), top, top + tall * 0.17, cover, under=True)
    block(mesh, frame.rectangle(0, deep + 0.35, -half - 0.35, half + 0.35), top + tall * 0.17, top + tall * 0.21, cover, under=True)
    if rise:
        pitched(mesh, frame, 0, deep + 0.35, half + 0.35, top + tall * 0.21, top + tall * 0.21 + rise, roof or cover, cover)
