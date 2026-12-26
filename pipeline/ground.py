"""Terrain cut into roads, footpaths, water and pavement, plus bridges."""

import numpy as np
import shapely

from fetch import GRID, MARGIN
from mesh import Mesh, colour, polygons, triangulate

TILE = 250
CURB = 0.12  # everything but roads and water stands this much higher
DECK = 0.8  # bridge thickness
PARAPET = 0.9
TRUSTED = 1.0  # the ground survey wins over road altitudes up to this difference
BANK = 18  # metres from a road to the foot of its embankment

COLOURS = {
    "road": colour(0x5F6469),
    "path": colour(0xB3A894),
    "water": colour(0x5E7F92),
    "ground": colour(0xA3A5A2),
    "curb": colour(0xC2C4C2),
    "bridge": colour(0x9A9C9B),
}


class Terrain:
    """Heights of one cell, interpolated between lattice points."""

    def __init__(self, heights: np.ndarray, x: int, y: int, roads: list[dict] = ()):
        self.x, self.y = x - MARGIN, y - MARGIN
        # Water is level: the lowest ground within 15 m, so it does not climb the banks.
        around = np.lib.stride_tricks.sliding_window_view(np.pad(heights, 3, mode="edge"), (7, 7))
        self.waters = around.min((2, 3))
        self.heights = heights = heights + self._embankments(heights, roads)
        north, east = np.gradient(heights, GRID)
        self.slopes = np.stack([-east, -north, np.ones_like(heights)], -1)

    def _embankments(self, heights: np.ndarray, roads: list[dict]) -> np.ndarray:
        """The bare-earth survey removes bridge abutments. Raise the ground to the surveyed altitude of the roads there."""
        points = []
        for feature in roads:
            line = shapely.geometry.shape(feature["geometry"])
            if level(feature) == 0 and line.has_z:
                along = shapely.line_interpolate_point(line, np.arange(0, line.length, 4))
                points.append(shapely.get_coordinates(along, include_z=True))
        raised = np.zeros_like(heights)
        if not points:
            return raised
        points = np.concatenate(points)
        points = points[points[:, 2] > -100]  # -1000 means unknown
        self.heights = heights
        missing = points[:, 2] - self._sample(heights, points[:, :2]) - TRUSTED
        missing = np.where((missing > 0) & (missing < 12), missing, 0)

        rows, columns = np.indices(heights.shape)
        lattice = shapely.points(self.x + columns.ravel() * GRID, self.y + rows.ravel() * GRID)
        # The nearest road decides, so a road passing under the bridge keeps its own level.
        (which, nearest), distance = shapely.STRtree(shapely.points(points[:, :2])).query_nearest(
            lattice, max_distance=BANK, return_distance=True, all_matches=False)
        raised.ravel()[which] = missing[nearest] * np.clip((BANK - distance) / (BANK - 7), 0, 1)
        return raised

    def _sample(self, field: np.ndarray, points: np.ndarray) -> np.ndarray:
        column, row = (points[..., 0] - self.x) / GRID, (points[..., 1] - self.y) / GRID
        i = np.clip(np.floor(row).astype(int), 0, field.shape[0] - 2)
        j = np.clip(np.floor(column).astype(int), 0, field.shape[1] - 2)
        v, u = row - i, column - j
        if field.ndim == 3:
            v, u = v[..., None], u[..., None]
        return (field[i, j] * (1 - u) + field[i, j + 1] * u) * (1 - v) + (field[i + 1, j] * (1 - u) + field[i + 1, j + 1] * u) * v

    def height(self, points: np.ndarray) -> np.ndarray:
        return self._sample(self.heights, points)

    def water(self, points: np.ndarray) -> np.ndarray:
        return self._sample(self.waters, points)

    def normal(self, points: np.ndarray) -> np.ndarray:
        normal = self._sample(self.slopes, points)
        return normal / np.linalg.norm(normal, axis=-1, keepdims=True)


def drivable(road: dict) -> bool:
    return road["acces_vehicule_leger"] != "Physiquement impossible" and road["nature"] not in ("Sentier", "Escalier", "Chemin")


def width(road: dict) -> float:
    return max(road["largeur_de_chaussee"] or 4, 3) if drivable(road) else 2


def level(feature: dict) -> int:
    value = feature["properties"].get("position_par_rapport_au_sol") or "0"
    return int(value) if value.lstrip("-").isdigit() else 0


def surfaces(roads: list[dict], waters: list[dict]) -> dict[str, shapely.Geometry]:
    """Non-overlapping areas for a whole cell. What none of them covers is plain ground."""

    def strips(wanted: bool):
        lines = [f for f in roads if level(f) == 0 and drivable(f["properties"]) == wanted]
        shapes = [shapely.force_2d(shapely.geometry.shape(f["geometry"])) for f in lines]
        return shapely.union_all(shapely.buffer(shapes, [width(f["properties"]) / 2 for f in lines], quad_segs=4), grid_size=0.01)

    road = strips(True)
    path = shapely.difference(strips(False), road, grid_size=0.01)
    basins = [shapely.make_valid(shapely.force_2d(shapely.geometry.shape(f["geometry"]))) for f in waters if level(f) == 0]
    water = shapely.difference(shapely.union_all(basins, grid_size=0.01), shapely.union(road, path), grid_size=0.01)
    return {"road": road, "path": path, "water": water}


def add_ground(mesh: Mesh, terrain: Terrain, areas: dict, x: int, y: int):
    """One tile. Shapes are cut along terrain squares, so they follow the slopes without gaps."""
    tile = shapely.box(x, y, x + TILE, y + TILE)
    east, north = np.meshgrid(np.arange(x, x + TILE, GRID), np.arange(y, y + TILE, GRID))
    corners = np.stack([east.ravel(), north.ravel()], 1).astype(float)
    squares = shapely.box(corners[:, 0], corners[:, 1], corners[:, 0] + GRID, corners[:, 1] + GRID)

    # Collected first, then given heights in one go: far faster than piece by piece.
    laid: dict[str, list[np.ndarray]] = {kind: [] for kind in ("ground", *areas)}
    edges: dict[str, list[np.ndarray]] = {"road": [], "water": []}

    def lay_squares(mask: np.ndarray, kind: str):
        a = corners[mask]
        b, c, d = a + [GRID, 0], a + [GRID, GRID], a + [0, GRID]
        laid[kind] += [np.stack([a, b, c], 1), np.stack([a, c, d], 1)]

    plain = np.ones(len(squares), bool)
    mixed = np.zeros(len(squares), bool)
    clipped = {kind: shapely.intersection(area, tile) for kind, area in areas.items()}
    for kind, area in clipped.items():
        if area.is_empty:
            continue
        shapely.prepare(area)
        touched = shapely.intersects(area, squares)
        full = touched & shapely.covers(area, squares)
        lay_squares(full, kind)
        plain &= ~touched
        mixed |= touched & ~full
        partial = np.flatnonzero(touched & ~full)
        for square, piece in zip(corners[partial], shapely.intersection(squares[partial], area)):
            for polygon in polygons(piece):
                laid[kind].append(triangulate(polygon))
                if kind in edges:
                    edges[kind] += curb_edges(polygon, square)
    lay_squares(plain, "ground")
    covered = shapely.union_all(list(clipped.values()))
    for piece in shapely.difference(squares[mixed], covered):
        laid["ground"] += [triangulate(polygon) for polygon in polygons(piece)]

    for kind, pieces in laid.items():
        if pieces:
            triangles = np.concatenate(pieces)
            if kind == "water":
                mesh.add(np.concatenate([triangles, terrain.water(triangles)[..., None]], -1), COLOURS[kind], solid=False)
                continue
            raised = CURB if kind in ("ground", "path") else 0
            points = np.concatenate([triangles, terrain.height(triangles)[..., None] + raised], -1)
            mesh.add(points, COLOURS[kind], terrain.normal(triangles))
    for kind, found in edges.items():  # curbs and quays
        if found:
            ends = np.array(found)
            foot = terrain.water(ends) if kind == "water" else terrain.height(ends)
            low, high = (np.concatenate([ends, height[..., None]], -1) for height in (foot, terrain.height(ends) + CURB))
            mesh.quads(low[:, 1], low[:, 0], high[:, 0], high[:, 1], COLOURS["curb"])


def curb_edges(polygon: shapely.Polygon, square: np.ndarray) -> list[np.ndarray]:
    """Edges of a sunken piece, except those along the square, where it continues next door."""
    polygon = shapely.geometry.polygon.orient(polygon)
    found = []
    for ring in (polygon.exterior, *polygon.interiors):
        points = shapely.get_coordinates(ring)
        low, high = np.abs(points - square) < 1e-6, np.abs(points - square - GRID) < 1e-6
        border = ((low[:-1] & low[1:]) | (high[:-1] & high[1:])).any(1)
        found += list(np.stack([points[:-1], points[1:]], 1)[~border])
    return found


def add_bridges(mesh: Mesh, terrain: Terrain, roads: list[dict], x: int, y: int):
    """Decks for raised roads, at their surveyed altitude, joined to the ground where they meet a ground road."""
    raised = [f for f in roads if level(f) > 0]
    lines = [shapely.get_coordinates(shapely.geometry.shape(f["geometry"]), include_z=True) for f in raised]
    on_ground = [shapely.get_coordinates(shapely.geometry.shape(f["geometry"])) for f in roads if level(f) == 0]
    landings = {tuple(np.round(line[k], 1)) for line in on_ground for k in (0, -1)}
    for feature, line in zip(raised, lines):
        middle = line[:, :2].mean(0)
        if not (x <= middle[0] < x + TILE and y <= middle[1] < y + TILE) or len(line) < 2:
            continue
        steps = np.linalg.norm(np.diff(line[:, :2], axis=0), axis=1)
        line = line[np.append(True, steps > 0.01)]
        along = np.append(0, np.cumsum(np.linalg.norm(np.diff(line[:, :2], axis=0), axis=1)))
        if len(line) < 2:
            continue
        ground = terrain.height(line[:, :2])
        if line[:, 2].min() < -100:  # unknown altitude: straight from end to end
            line[:, 2] = np.interp(along, [0, along[-1]], [ground[0], ground[-1]])
        shift = [ground[k] - line[k, 2] if tuple(np.round(line[k, :2], 1)) in landings else 0 for k in (0, -1)]
        # An end far from the ground is a data error or another structure: leave it.
        shift = [s if abs(s) < 3 else 0 for s in shift]
        line[:, 2] += np.interp(along, [0, along[-1]], shift)

        direction = np.gradient(line[:, :2], along, axis=0) if len(line) > 2 else np.repeat(np.diff(line[:, :2], axis=0), 2, 0)
        direction /= np.linalg.norm(direction, axis=1, keepdims=True)
        side = np.column_stack([-direction[:, 1], direction[:, 0], np.zeros(len(line))]) * (width(feature["properties"]) / 2 + 0.6)
        left, right, down, up = line + side, line - side, [0, 0, DECK], [0, 0, PARAPET]
        surface = COLOURS["road" if drivable(feature["properties"]) else "path"]
        grey = COLOURS["bridge"]
        mesh.quads(right[:-1], right[1:], left[1:], left[:-1], surface)
        mesh.quads(left[:-1] - down, left[1:] - down, right[1:] - down, right[:-1] - down, grey)
        for edge, sign in ((left, 1), (right, -1)):
            a, b = (edge[1:], edge[:-1]) if sign > 0 else (edge[:-1], edge[1:])
            mesh.quads(a - down, b - down, b + up, a + up, grey)  # outside
            mesh.quads(b, a, a + up, b + up, grey)  # inside
