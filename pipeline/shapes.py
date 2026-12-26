"""Solids that landmarks are made of."""

import numpy as np
import shapely

from mesh import Facade, Mesh, NO_FACADE, Surface, triangulate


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


def pitched(mesh: Mesh, frame: Frame, u0, u1, half, eaves, ridge, cover: Surface, gable: Surface):
    """A two-sided roof along u."""
    right, left, middle = (lift(frame([(u0, v), (u1, v)]), z) for v, z in ((-half, eaves), (half, eaves), (0, ridge)))
    mesh.quads(right[:1], right[1:], middle[1:], middle[:1], cover)
    mesh.quads(left[1:], left[:1], middle[:1], middle[1:], cover)
    mesh.add(np.stack([np.stack([left[0], right[0], middle[0]]), np.stack([right[1], left[1], middle[1]])]), gable)


def lathe(mesh: Mesh, centre, profile, cover: Surface, sides=16, start=0.0, turn=2 * np.pi):
    """Turn a list of (radius, height), from bottom to top, around a vertical axis."""
    angle = start + np.linspace(0, turn, sides + 1)
    rings = [lift(centre + r * np.column_stack([np.cos(angle), np.sin(angle)]), z) for r, z in profile]
    for low, high in zip(rings, rings[1:]):
        mesh.quads(low[:-1], low[1:], high[1:], high[:-1], cover)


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
    for low, high in zip(rings, rings[1:]):
        mesh.quads(low[1:], low[:-1], high[:-1], high[1:], cover)
    for ring, centre, order in ((rings[0], path[0], 1), (rings[-1], path[-1], -1)):
        fan = np.stack([np.broadcast_to(centre, ring[1:].shape), ring[:-1], ring[1:]], 1)
        mesh.add(fan if order > 0 else fan[:, [0, 2, 1]], cover)


def beam(mesh: Mesh, a, b, size: float, cover: Surface):
    """A square bar between two points."""
    tube(mesh, [a, b], size / 2 ** 0.5, cover, 4)


def lattice(mesh: Mesh, start: np.ndarray, end: np.ndarray, bays: int, cover: Surface, thick=0.3):
    """A girder between two four-cornered ends: chords, frames and diagonals."""
    at = [start + (end - start) * i / bays for i in range(bays + 1)]
    for k in range(4):
        beam(mesh, start[k], end[k], thick, cover)
    for i, (now, then) in enumerate(zip(at, at[1:])):
        for k in range(4):
            beam(mesh, now[k], now[(k + 1) % 4], thick * 0.6, cover)
            beam(mesh, now[k if i % 2 else (k + 1) % 4], then[(k + 1) % 4 if i % 2 else k], thick * 0.6, cover)


def steps(mesh: Mesh, frame: Frame, u0: float, u1: float, half: float, low: float, high: float, foot: float, cover: Surface):
    """A straight flight between u0 (at `low`) and u1 (at `high`), solid down to `foot`."""
    count = max(1, round((high - low) / 0.17))
    run = (u1 - u0) / count
    for i in range(count):
        mesh.box(frame([(u0 + (i + 0.5) * run, 0)])[0], frame.u, abs(run), half * 2, foot, low + (i + 1) * (high - low) / count, cover)


FIGURE = [(0.33, 0), (0.31, 0.2), (0.25, 0.7), (0.2, 1.02), (0.26, 1.28), (0.25, 1.44), (0.08, 1.54), (0.08, 1.6), (0.13, 1.68), (0.14, 1.8), (0.08, 1.9), (0, 1.92)]


def statue(mesh: Mesh, place: np.ndarray, base: float, size: float, cover: Surface, sides=10):
    """A draped standing figure, 1.92 m tall at size 1."""
    lathe(mesh, place, [(r * size, base + h * size) for r, h in FIGURE], cover, sides)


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
