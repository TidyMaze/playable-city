"""Terrain cut into roads, streets, footpaths, water, lawns and pavements, plus bridges and road paint."""

import numpy as np
import shapely

import fetch
from fetch import CELL, GRID, MARGIN
from mesh import ASPHALT, CONCRETE, GRASS, GRAVEL, RUBBLE, SETTS, SLABS, Mesh, polygons, surface, triangulate

TILE = 250
CURB = 0.12  # everything but roads and water stands this much higher
DECK = 0.8  # bridge thickness
PARAPET = 0.35  # solid part of the railing, which is 1 m high
RAIL = surface(CONCRETE, 0x5E686B)
TRUSTED = 1.0  # the ground survey wins over road altitudes up to this difference
BANK = 18  # metres from a road to the foot of its embankment
ABUTMENT = 8  # metres from a bridge where road altitudes count in full
RAMP = 0.1  # further away, what they add to the ground shrinks by this much per metre
HIGHEST = 12  # metres, the most they may add

PAVEMENT = 4  # metres on each side of a street

COVERS = {
    "road": surface(ASPHALT, 0x6A6B6E),
    "street": surface(SETTS, 0x8F8B83),
    "path": surface(GRAVEL, 0xA99B81),
    "water": surface(ASPHALT, 0x5E7F92),
    "grass": surface(GRASS, 0x5C6B35),
    "pavement": surface(SLABS, 0x958F84),
    "ballast": surface(GRAVEL, 0x86796B),
    "court": surface(CONCRETE, 0x8C877D),
    "curb": surface(CONCRETE, 0xA9A59C),
    "quay": surface(RUBBLE, 0x8D8779),
    "bridge": surface(CONCRETE, 0x9A9C9B),
    "paint": surface(ASPHALT, 0xD9D9D4),
}
LOW = ("road", "street")  # at road level; everything else but water stands on the curb


class Terrain:
    """Heights of one cell, interpolated between lattice points."""

    def __init__(self, heights: np.ndarray, x: int, y: int, roads: list[dict] = ()):
        self.x, self.y = x - MARGIN, y - MARGIN
        # Water is level: the lowest ground within 15 m, so it does not climb the banks.
        around = np.lib.stride_tricks.sliding_window_view(np.pad(heights, 3, mode="edge"), (7, 7))
        self.waters = around.min((2, 3))
        self.heights = heights + self._embankments(heights, roads)
        self._slope()

    def _embankments(self, heights: np.ndarray, roads: list[dict]) -> np.ndarray:
        """The bare-earth survey removes bridge abutments. Raise the ground to the surveyed altitude of the roads there.

        Only there: elsewhere the survey is right, and road altitudes are often metres too high."""
        points = []
        bridges = self._bridges() if roads else []
        for feature in roads:
            line = shapely.geometry.shape(feature["geometry"])
            if level(feature) == 0 and line.has_z:
                along = shapely.line_interpolate_point(line, np.arange(0, line.length, 4))
                points.append(shapely.get_coordinates(along, include_z=True))
        raised = np.zeros_like(heights)
        if not points or not bridges:
            return raised
        points = np.concatenate(points)
        points = points[points[:, 2] > -100]  # -1000 means unknown
        self.heights = heights
        missing = points[:, 2] - self._sample(heights, points[:, :2]) - TRUSTED
        missing = np.where((missing > 0) & (missing < HIGHEST), missing, 0)

        rows, columns = np.indices(heights.shape)
        lattice = shapely.points(self.x + columns.ravel() * GRID, self.y + rows.ravel() * GRID)
        # The nearest road decides, so a road passing under the bridge keeps its own level.
        (which, nearest), distance = shapely.STRtree(shapely.points(points[:, :2])).query_nearest(
            lattice, max_distance=BANK, return_distance=True, all_matches=False)
        raised.ravel()[which] = missing[nearest] * np.clip((BANK - distance) / (BANK - 7), 0, 1)

        away = np.full(len(lattice), np.inf)
        (close, _), distance = shapely.STRtree(bridges).query_nearest(lattice, max_distance=ABUTMENT + HIGHEST / RAMP, return_distance=True, all_matches=False)
        away[close] = distance
        return np.maximum(0, raised - RAMP * np.maximum(0, away - ABUTMENT).reshape(raised.shape))

    def _bridges(self) -> list[shapely.Geometry]:
        """Road bridges of this cell and of those around it: ramps cross the border. Cells outside the city are not on disk, and not needed."""
        x, y = self.x + MARGIN, self.y + MARGIN
        around = [(x + i * CELL, y + j * CELL) for i in (-1, 0, 1) for j in (-1, 0, 1)]
        return [shapely.force_2d(shapely.geometry.shape(f["geometry"])) for cell in around if fetch.on_disk("troncon_de_route", *cell)
                for f in fetch.features("troncon_de_route", *cell) if level(f) > 0 and not f["properties"]["fictif"]]

    def flatten(self, places: list[list[float]]):
        """Level the ground around each place: its centre, a point ahead, half its length and width, and its altitude."""
        rows, columns = np.indices(self.heights.shape)
        points = np.stack([self.x + columns * GRID, self.y + rows * GRID], -1)
        for *centre, east, north, length, width, altitude in places:
            ahead = np.subtract((east, north), centre)
            ahead /= np.linalg.norm(ahead)
            offset = points - centre
            beyond = np.maximum(np.abs(offset @ ahead) - length, np.abs(offset @ [-ahead[1], ahead[0]]) - width)
            share = np.clip(1 - beyond / 6, 0, 1)
            self.heights = self.heights * (1 - share) + altitude * share
        self._slope()

    def _slope(self):
        north, east = np.gradient(self.heights, GRID)
        self.slopes = np.stack([-east, -north, np.ones_like(self.heights)], -1)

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


def pedestrian(road: dict) -> bool:
    return road["acces_vehicule_leger"] == "Restreint aux ayants droit"


def surfaces(roads: list[dict], waters: list[dict], lawns: shapely.Geometry, paved: shapely.Geometry,
             dug: shapely.Geometry = shapely.Polygon(), laid: dict[str, shapely.Geometry] = {}) -> dict[str, shapely.Geometry]:
    """Non-overlapping areas for a whole cell. What none of them covers is a courtyard. Where it is `dug`, there is no ground at all.

    `laid`: what certain places are covered with, whatever the survey says. Only roads, streets, water and lawns stay as they are there.
    """

    def strips(wanted, wider=0.0):
        lines = [f for f in roads if level(f) == 0 and wanted(f["properties"])]
        shapes = [shapely.force_2d(shapely.geometry.shape(f["geometry"])) for f in lines]
        return shapely.union_all(shapely.buffer(shapes, [width(f["properties"]) / 2 + wider for f in lines], quad_segs=4), grid_size=0.01)

    def surfaces_only(area):
        """Cutting leaves stray lines behind."""
        return shapely.MultiPolygon([part for part in shapely.get_parts(area) if part.geom_type == "Polygon"])

    def without(area, *others):
        for other in others:
            area = surfaces_only(shapely.difference(area, other, grid_size=0.01))
        return area

    road = strips(lambda p: drivable(p) and not pedestrian(p))
    street = without(strips(lambda p: drivable(p) and pedestrian(p)), road)
    walks = without(strips(lambda p: not drivable(p)), road, street)
    path = without(surfaces_only(shapely.intersection(walks, shapely.buffer(lawns, 4, quad_segs=1), grid_size=0.01)), paved)  # gravel in parks, slabs elsewhere
    basins = [shapely.make_valid(shapely.force_2d(shapely.geometry.shape(f["geometry"]))) for f in waters if level(f) == 0]
    water = without(shapely.union_all(basins, grid_size=0.01), road, street, walks)
    grass = without(shapely.set_precision(lawns, 0.01), road, street, walks, water)
    pavement = without(shapely.union_all([strips(drivable, PAVEMENT), paved, walks], grid_size=0.01), road, street, path, water, grass)
    areas = {"road": road, "street": street, "path": path, "water": water, "grass": grass, "pavement": pavement, "ballast": shapely.Polygon()}
    for kind, place in laid.items():
        place = without(place, road, street, water, grass)
        areas = {other: without(area, place) for other, area in areas.items()}
        areas[kind] = surfaces_only(shapely.union(areas[kind], place, grid_size=0.01))
    if dug.is_empty:
        return areas
    return {kind: without(area, dug) for kind, area in areas.items()} | {"dug": dug}


def add_ground(mesh: Mesh, terrain: Terrain, areas: dict, x: int, y: int):
    """One tile. Shapes are cut along terrain squares, so they follow the slopes without gaps."""
    tile = shapely.box(x, y, x + TILE, y + TILE)
    east, north = np.meshgrid(np.arange(x, x + TILE, GRID), np.arange(y, y + TILE, GRID))
    corners = np.stack([east.ravel(), north.ravel()], 1).astype(float)
    squares = shapely.box(corners[:, 0], corners[:, 1], corners[:, 0] + GRID, corners[:, 1] + GRID)

    # Collected first, then given heights in one go: far faster than piece by piece.
    laid: dict[str, list[np.ndarray]] = {kind: [] for kind in ("court", *areas)}
    edges: dict[str, list[np.ndarray]] = {"curb": [], "quay": []}

    def lay_squares(mask: np.ndarray, kind: str):
        a = corners[mask]
        b, c, d = a + [GRID, 0], a + [GRID, GRID], a + [0, GRID]
        laid[kind] += [np.stack([a, b, c], 1), np.stack([a, c, d], 1)]

    def cut(area: shapely.Geometry) -> tuple[np.ndarray, np.ndarray]:
        """Squares inside the area, and squares across its border."""
        shapely.prepare(area)
        touched = shapely.intersects(area, squares)
        full = touched & shapely.covers(area, squares)
        return full, touched & ~full

    plain = np.ones(len(squares), bool)
    mixed = np.zeros(len(squares), bool)
    clipped = {kind: shapely.intersection(area, tile) for kind, area in areas.items()}
    taken = np.full((len(clipped), len(squares)), shapely.Polygon(), object)
    for row, (kind, area) in zip(taken, clipped.items()):
        if area.is_empty:
            continue
        full, partial = cut(area)
        lay_squares(full, kind)
        plain &= ~(full | partial)
        mixed |= partial
        row[partial] = shapely.intersection(squares[partial], area)
        for piece in row[partial]:
            laid[kind] += [triangulate(polygon) for polygon in polygons(piece)]
    lay_squares(plain, "court")
    for piece in shapely.difference(squares[mixed], shapely.union_all(taken[:, mixed], axis=0)):
        laid["court"] += [triangulate(polygon) for polygon in polygons(piece)]

    # Edges come from the joined low areas: there is no curb where a road meets a street.
    for name, area in (("curb", shapely.union_all([clipped[kind] for kind in LOW])), ("quay", clipped["water"])):
        if not area.is_empty:
            _, partial = cut(area)
            for square, piece in zip(corners[partial], shapely.intersection(squares[partial], area)):
                for polygon in polygons(piece):
                    edges[name] += curb_edges(polygon, square)

    for kind, pieces in laid.items():
        if pieces and kind != "dug":
            triangles = np.concatenate(pieces)
            if kind == "water":
                mesh.add(np.concatenate([triangles, terrain.water(triangles)[..., None]], -1), COVERS[kind], water=True)
                continue
            raised = 0 if kind in LOW else CURB
            points = np.concatenate([triangles, terrain.height(triangles)[..., None] + raised], -1)
            mesh.add(points, COVERS[kind], terrain.normal(triangles))
    for name, found in edges.items():
        if found:
            ends = np.array(found)
            foot = terrain.water(ends) if name == "quay" else terrain.height(ends)
            low, high = (np.concatenate([ends, height[..., None]], -1) for height in (foot, terrain.height(ends) + CURB + 0.01))
            mesh.quads(low[:, 1], low[:, 0], high[:, 0], high[:, 1], COVERS[name])
            # The stone's top, lying on the pavement.
            along = ends[:, 1] - ends[:, 0]
            along /= np.linalg.norm(along, axis=1, keepdims=True) + 1e-9
            out = np.column_stack([along[:, 1], -along[:, 0], np.zeros(len(along))]) * (0.4 if name == "quay" else 0.17)
            mesh.quads(high[:, 1], high[:, 0], high[:, 0] + out, high[:, 1] + out, COVERS["curb"])


def add_paint(mesh: Mesh, terrain: Terrain, roads: list[dict], x: int, y: int):
    """Centre lines on two-way roads, and a zebra crossing where a road reaches a junction."""
    roads = [f for f in roads if level(f) == 0 and drivable(f["properties"]) and not pedestrian(f["properties"])]
    lines = [shapely.force_2d(shapely.geometry.shape(f["geometry"])) for f in roads]
    key = lambda point: tuple(np.round(point, 1))
    meeting: dict[tuple, int] = {}
    for line in lines:
        for end in (line.coords[0], line.coords[-1]):
            meeting[key(end)] = meeting.get(key(end), 0) + 1

    strips: list[tuple[np.ndarray, np.ndarray, float]] = []  # start, end, width
    for feature, line in zip(roads, lines):
        facts, wide = feature["properties"], width(feature["properties"])
        if wide < 4.5 or facts["nature"] == "Rond-point" or line.length < 22:
            continue
        clear = [0.0, line.length]
        for side, end in enumerate((line.coords[0], line.coords[-1])):
            if meeting[key(end)] >= 3:
                at = wide / 2 + 3.5
                if side:
                    at = line.length - at - 2.5
                clear[side] = at + 3.5 if side == 0 else at - 1
                a, b = (np.array(line.interpolate(at + d).coords[0]) for d in (0, 2.5))
                along = (b - a) / (np.linalg.norm(b - a) + 1e-9)
                across = np.array([-along[1], along[0]])
                for offset in np.arange(-wide / 2 + 0.6, wide / 2 - 0.3, 1.0):
                    strips.append((a + across * offset, b + across * offset, 0.5))
        if facts["sens_de_circulation"] == "Double sens" and (facts["nombre_de_voies"] or 0) >= 2 and wide >= 5.5:
            for at in np.arange(clear[0] + 1, clear[1] - 3, 5):
                strips += [(np.array(line.interpolate(at + d).coords[0]), np.array(line.interpolate(at + d + 1.5).coords[0]), 0.13) for d in (0, 1.5)]
    strips = [strip for strip in strips if x <= strip[0][0] < x + TILE and y <= strip[0][1] < y + TILE]
    if not strips:
        return
    start, end = (np.array([strip[i] for strip in strips]) for i in (0, 1))
    along = (end - start) / (np.linalg.norm(end - start, axis=1, keepdims=True) + 1e-9)
    side = np.column_stack([-along[:, 1], along[:, 0]]) * np.array([strip[2] for strip in strips])[:, None] / 2
    lift = lambda points: np.column_stack([points, terrain.height(points) + 0.025])
    mesh.quads(lift(start - side), lift(end - side), lift(end + side), lift(start + side), COVERS["paint"])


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


def raised_lines(terrain: Terrain, roads: list[dict]) -> list[tuple[dict, np.ndarray]]:
    """Centre lines of raised roads with a point at least every 5 m, at their surveyed altitude, joined to the ground where they meet a ground road."""
    on_ground = [shapely.get_coordinates(shapely.geometry.shape(f["geometry"])) for f in roads if level(f) == 0]
    landings = {tuple(np.round(line[k], 1)) for line in on_ground for k in (0, -1)}
    found = []
    for feature in roads:
        if level(feature) <= 0:
            continue
        line = shapely.get_coordinates(shapely.geometry.shape(feature["geometry"]), include_z=True)
        steps = np.linalg.norm(np.diff(line[:, :2], axis=0), axis=1)
        line = line[np.append(True, steps > 0.01)]
        if len(line) < 2:
            continue
        along = np.append(0, np.cumsum(np.linalg.norm(np.diff(line[:, :2], axis=0), axis=1)))
        ground = terrain.height(line[:, :2])
        if line[:, 2].min() < -100:  # unknown altitude: straight from end to end
            line[:, 2] = np.interp(along, [0, along[-1]], [ground[0], ground[-1]])
        shift = [ground[k] - line[k, 2] if tuple(np.round(line[k, :2], 1)) in landings else 0 for k in (0, -1)]
        # An end far from the ground is a data error or another structure: leave it.
        shift = [s if abs(s) < 3 else 0 for s in shift]
        line[:, 2] += np.interp(along, [0, along[-1]], shift)
        extra = np.arange(5, along[-1], 5)
        every = np.sort(np.append(along, extra[np.abs(extra[:, None] - along).min(1) > 1]))
        found.append((feature, np.column_stack([np.interp(every, along, line[:, k]) for k in range(3)])))
    return found


def add_bridges(mesh: Mesh, terrain: Terrain, roads: list[dict], x: int, y: int):
    """Decks for raised roads. Lanes surveyed side by side become one deck, with a railing on its outer edges only."""
    lines = raised_lines(terrain, roads)
    paths = [shapely.LineString(line) for _, line in lines]
    halves = [width(feature["properties"]) / 2 + 0.6 for feature, _ in lines]
    tree = shapely.STRtree(paths)
    grey, down = COVERS["bridge"], np.array([0, 0, DECK])
    for me, (feature, line) in enumerate(lines):
        middle = line[:, :2].mean(0)
        if not (x <= middle[0] < x + TILE and y <= middle[1] < y + TILE):
            continue
        along = np.append(0, np.cumsum(np.linalg.norm(np.diff(line[:, :2], axis=0), axis=1)))
        direction = np.gradient(line[:, :2], along, axis=0) if len(line) > 2 else np.repeat(np.diff(line[:, :2], axis=0), 2, 0)
        direction /= np.linalg.norm(direction, axis=1, keepdims=True)
        beside = [other for other in tree.query(paths[me], predicate="dwithin", distance=14) if other != me]
        edges = []
        for sign in (1, -1):
            out = np.column_stack([-direction[:, 1], direction[:, 0]]) * sign
            reach, height, shared = np.full(len(line), halves[me]), line[:, 2].copy(), np.zeros(len(line), bool)
            for other in beside:
                at = lambda points: shapely.get_coordinates(shapely.line_interpolate_point(paths[other], shapely.line_locate_point(paths[other], shapely.points(points))), include_z=True)
                near = at(line[:, :2])
                gap = near[:, :2] - line[:, :2]
                far = np.linalg.norm(gap, axis=1)
                same = np.abs(near[:, 2] - line[:, 2]) < 0.8
                joined = same & (far > 1.5) & (far < halves[me] + halves[other] + 2.5) & ((gap * out).sum(1) > 0.9 * far) & (~shared | (far / 2 < reach))
                reach[joined], height[joined] = far[joined] / 2, (near[joined, 2] + line[joined, 2]) / 2
                edge = line[:, :2] + out * halves[me]
                shared |= joined | same & (np.linalg.norm(at(edge)[:, :2] - edge, axis=1) < halves[other] - 0.1)
            edges.append((np.column_stack([line[:, :2] + out * reach[:, None], height]), np.column_stack([out, np.zeros(len(line))]), shared))
        (left, *_), (right, *_) = edges
        mesh.quads(right[:-1], right[1:], left[1:], left[:-1], COVERS["road" if drivable(feature["properties"]) else "path"])
        mesh.quads(left[:-1] - down, left[1:] - down, right[1:] - down, right[:-1] - down, grey)
        for (edge, out, shared), sign in zip(edges, (1, -1)):
            free = ~(shared[:-1] & shared[1:])
            if free.any():
                a, b = (edge[1:], edge[:-1]) if sign > 0 else (edge[:-1], edge[1:])
                add_railing(mesh, a[free], b[free], out[:-1][free], grey)


def add_railing(mesh: Mesh, a: np.ndarray, b: np.ndarray, out: np.ndarray, cover):
    """A curb and two rails on posts, along segments from a to b that have the outside on their right."""
    up = lambda height: np.array([0, 0, height])
    mesh.quads(a - up(DECK), b - up(DECK), b + up(PARAPET), a + up(PARAPET), cover)  # outside
    mesh.quads(b, a, a + up(PARAPET), b + up(PARAPET), cover)  # inside
    for low, high in ((0.56, 0.62), (0.9, 0.98)):
        thick = out * 0.06
        mesh.quads(a + up(low), b + up(low), b + up(high), a + up(high), RAIL)
        mesh.quads(b - thick + up(low), a - thick + up(low), a - thick + up(high), b - thick + up(high), RAIL)
        mesh.quads(a + up(high), b + up(high), b - thick + up(high), a - thick + up(high), RAIL)
    along = (b - a) / np.linalg.norm(b - a, axis=1, keepdims=True) * 0.06
    for foot in (a, (a + b) / 2):
        corners = [foot, foot + along, foot + along - out * 0.06, foot - out * 0.06]
        for k in range(4):
            p, q = corners[k], corners[(k + 1) % 4]
            mesh.quads(p + up(PARAPET), q + up(PARAPET), q + up(0.9), p + up(0.9), RAIL)
