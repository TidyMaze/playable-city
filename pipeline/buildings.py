"""Walls, roofs, dormers and chimneys from footprints and surveyed gutter and ridge altitudes."""

import zlib
from dataclasses import dataclass, replace

import numpy as np
import shapely

from fetch import MARGIN
from ground import Terrain
from mesh import (ASHLAR, CONCRETE, PLASTER, ROOFING, RUBBLE, SLATE, TILES, Facade, Mesh, NO_FACADE, Surface, polygons, surface, triangulate)

# Facade styles, in the order of the table in game/src/material.ts. 0 is a blank wall.
BLANK, NOBLE, TOWN, HOUSE, MODERN, OFFICE, CHURCH, INDUSTRIAL, BACK, DORMER, PALACE = range(11)
BAY = {NOBLE: 2.7, TOWN: 2.5, HOUSE: 3.4, MODERN: 3.3, OFFICE: 2.8, CHURCH: 5.5, INDUSTRIAL: 5, BACK: 3.0, PALACE: 3.6}

TUFFEAU = [surface(ASHLAR, c) for c in (0xCDBE9E, 0xC3B493, 0xD2C5A9, 0xBCAE90, 0xC8BCA2)]
RENDER = [surface(PLASTER, c) for c in (0xCDC3AE, 0xC4B79E, 0xD3CABA, 0xBDAF97, 0xCBB896, 0xB8B0A2, 0xD0BFA8)]
PALE = [surface(PLASTER, c) for c in (0xCFC9BC, 0xD6D0C4, 0xC5BDAC, 0xC2BBAE)] + [surface(CONCRETE, c) for c in (0xB9B6AE, 0xC6C2B9)]
CLAD = [surface(CONCRETE, c) for c in (0xB5B8BA, 0xC5C6C4, 0x9FA5AA, 0xBBB4A6)]
BESIDE = 0.35  # metres from a wall to the neighbour that hides it
CHIMNEY, POTS = surface(PLASTER, 0xB3A591), surface(PLASTER, 0xA0593E)


@dataclass
class Building:
    name: str  # its identifier at IGN
    key: int
    footprint: shapely.Polygon
    corner: tuple[float, float]  # of the feature, to assign it to one tile
    base: float
    floor: float
    gutter: float
    rise: float
    style: int
    old: bool
    wall: Surface
    roof: Surface
    storeys: int
    fronts: bool = False  # every side is a front, not only the one on the street


class Block:
    """All the buildings of a cell, so that walls know their neighbours and the street."""

    def __init__(self, features: list[dict], terrain: Terrain, streets: shapely.STRtree, photo: np.ndarray, x: int, y: int,
                 cuts: shapely.Geometry = shapely.Polygon(), special: dict = {}):
        self.special = special  # landmarks: their own shape may be open or narrower than surveyed, so they hide no wall
        self.streets = streets
        self.terrain = terrain
        ages = self.ages(features)
        self.removed: list[tuple[shapely.Geometry, float]] = []  # what the cuts took away, and its gutter altitude
        self.buildings = [part for f, age in zip(features, ages) for b in measure(f, age, terrain, photo, x, y) for part in self.cut(b, cuts)]
        self.tree = shapely.STRtree([b.footprint for b in self.buildings])
        self.gutters = np.array([b.gutter for b in self.buildings])

    def cut(self, building: Building, cuts: shapely.Geometry) -> list[Building]:
        """What is left of a building where a passage or a monument takes its place."""
        if not building.footprint.intersects(cuts):
            return [building]
        self.removed.append((building.footprint.intersection(cuts), building.gutter))
        left = [part for part in polygons(building.footprint.difference(cuts).simplify(0.05)) if part.area > 6]
        return [replace(building, footprint=shapely.geometry.polygon.orient(part)) for part in left]

    @staticmethod
    def ages(features: list[dict]) -> list[bool]:
        """Whether each building is old. Where the registry does not say, it is like most of its neighbours.

        So are recent ones with a pitched roof among old ones: the centre was rebuilt after 1943 to look as before.
        """
        known = [is_old(f["properties"]) for f in features]
        places = [shapely.geometry.shape(f["geometry"]).centroid for f in features]
        sure = [i for i, old in enumerate(known) if old is not None]
        if not sure:
            return [False] * len(features)
        tree = shapely.STRtree([places[i] for i in sure])
        near = lambda place: [known[sure[i]] for i in tree.query(place, predicate="dwithin", distance=60)]
        guess = lambda votes: bool(votes) and sum(votes) * 2 > len(votes)
        pitched = [(f["properties"]["altitude_maximale_toit"] or 0) - (f["properties"]["altitude_minimale_toit"] or 1e9) > 1.5 for f in features]
        return [old or ((old is None or roof) and guess(near(place))) for old, roof, place in zip(known, pitched, places)]

    def paved(self) -> shapely.Geometry:
        """Around the buildings of an old centre, squares are paved."""
        old = [b.footprint.simplify(1) for b in self.buildings if b.style in (NOBLE, CHURCH) and b.footprint.area > 60]
        around = shapely.union_all(shapely.buffer(old, 48, quad_segs=2), grid_size=0.01)
        return shapely.buffer(around, -18, quad_segs=2)  # 30 m, without leaving a hole in the middle of a square

    def hides(self, other: Building, building: Building) -> bool:
        return other.name != building.name and other.name not in self.special

    def beside(self, points: np.ndarray, building: Building) -> np.ndarray:
        """Gutter altitude of whatever stands at these points, -inf when nothing does."""
        found = np.full(len(points), -np.inf)
        which, others = self.tree.query(shapely.points(points), predicate="intersects")
        other = np.array([self.hides(self.buildings[i], building) for i in others], bool)
        np.maximum.at(found, which[other], self.gutters[others[other]])
        return found

    def split(self, a: np.ndarray, b: np.ndarray, building: Building) -> tuple[np.ndarray, np.ndarray]:
        """The same walls, cut where a neighbour begins or ends: it hides only what it touches."""
        length = np.linalg.norm(b - a, axis=1)
        out = np.column_stack([(b - a)[:, 1], -(b - a)[:, 0]]) / length[:, None] * BESIDE
        lines = shapely.linestrings(np.stack([a + out, b + out], 1))
        cuts: dict[int, list[float]] = {}
        for wall, other in zip(*self.tree.query(lines, predicate="intersects")):
            if self.hides(self.buildings[other], building):
                touched = shapely.get_coordinates(shapely.intersection(lines[wall], self.buildings[other].footprint))
                cuts.setdefault(int(wall), []).extend((touched - a[wall] - out[wall]) @ (b[wall] - a[wall]) / length[wall])
        starts, ends = [], []
        for wall in range(len(a)):
            at = [0.0]
            for cut in sorted(cuts.get(wall, [])):
                if cut - at[-1] > 0.1 and length[wall] - cut > 0.1:
                    at.append(cut)
            points = a[wall] + np.outer(np.array(at) / length[wall], b[wall] - a[wall])
            starts.append(points)
            ends.append(np.vstack([points[1:], b[wall]]))
        return np.concatenate(starts), np.concatenate(ends)

    def facing(self, middle: np.ndarray, out: np.ndarray) -> np.ndarray:
        """Whether these walls look at a street less than 15 m away."""
        if not len(self.streets.geometries):
            return np.zeros(len(middle), bool)
        near = np.full(len(middle), np.inf)
        (which, _), distance = self.streets.query_nearest(shapely.points(middle + out * 3), max_distance=12, return_distance=True, all_matches=False)
        near[which] = distance
        behind = np.full(len(middle), np.inf)
        (which, _), distance = self.streets.query_nearest(shapely.points(middle), max_distance=20, return_distance=True, all_matches=False)
        behind[which] = distance
        return near < behind - 1


def is_old(facts: dict) -> bool | None:
    """Wall codes come from the land registry: 1 and 2 are stone, 3 concrete, 4 brick, 5 blocks."""
    walls, year = facts["materiaux_des_murs"] or "", int((facts["date_d_apparition"] or "0")[:4])
    if walls[:1] in ("1", "2") or 0 < year < 1945:
        return True
    return False if year or walls[:1] in ("3", "4", "5", "6") else None


def measure(feature: dict, old: bool, terrain: Terrain, photo: np.ndarray, x: int, y: int) -> list[Building]:
    facts = feature["properties"]
    shape = shapely.make_valid(shapely.force_2d(shapely.geometry.shape(feature["geometry"])))
    centre = shape.centroid
    key = zlib.crc32(facts["cleabs"].encode())
    found = []
    for footprint in polygons(shapely.simplify(shape, 0.15)):
        if footprint.area < 6:
            continue
        footprint = shapely.geometry.polygon.orient(footprint)
        ground = terrain.height(shapely.get_coordinates(footprint))
        around = terrain.height(shapely.get_coordinates(shapely.segmentize(footprint, 2)))  # it may dip between two corners
        floor = facts["altitude_minimale_sol"] or ground.min()
        height = facts["hauteur"] or 3 * (facts["nombre_d_etages"] or 2)
        gutter = facts["altitude_minimale_toit"] or floor + height
        if abs(gutter - floor - height) > 3:  # the two surveys disagree (Tour Bretagne): trust the height
            gutter = floor + height
        gutter = max(gutter, ground.max() + 2)
        rise = max((facts["altitude_maximale_toit"] or gutter) - gutter, 0)
        if facts["usage_1"] != "Religieux":
            rise = min(rise, 8)  # the highest point may be a lift shaft or a turret, not the ridge
        if rise < 0.8 or (gutter - floor > 28 and facts["usage_1"] != "Religieux"):
            rise = 0

        storeys = facts["nombre_d_etages"] or 0
        if not storeys or not 2.4 < (gutter - ground.mean()) / storeys < 4.8:
            storeys = max(1, round((gutter - ground.mean()) / (3.6 if old else 3.1)))
        style = choose_style(facts, old, footprint.area, storeys, key)
        walls = {NOBLE: TUFFEAU, CHURCH: TUFFEAU, TOWN: RENDER, HOUSE: PALE if not old else RENDER, MODERN: PALE, OFFICE: PALE, INDUSTRIAL: CLAD}
        wall = walls.get(style, RENDER)[key % 5 % len(walls.get(style, RENDER))]
        if facts["nature"] in ("Château", "Tour, donjon"):
            style, wall = BLANK, surface(RUBBLE, 0xA49A88)
        if style == CHURCH:
            storeys = 1
        found.append(Building(facts["cleabs"], key, footprint, (centre.x, centre.y), around.min() - 0.5, float(ground.mean()), gutter, rise, style, old, wall,
                              choose_roof(facts, rise, footprint, photo, x, y), storeys))
    return found


def choose_style(facts: dict, old: bool, area: float, storeys: int, key: int) -> int:
    usage = facts["usage_1"]
    if usage == "Religieux" or facts["nature"] in ("Eglise", "Chapelle"):
        return CHURCH
    if usage == "Industriel" or facts["nature"].startswith("Industriel"):
        return INDUSTRIAL
    if usage == "Annexe" or area < 25:
        return BLANK
    if old and storeys >= 3:
        return NOBLE if key % 10 < 6 else TOWN
    if storeys <= 2 and area < 400:
        return HOUSE
    if usage == "Commercial et services" and not old:
        return OFFICE
    return TOWN if old else MODERN


def choose_roof(facts: dict, rise: float, footprint, photo: np.ndarray, x: int, y: int) -> Surface:
    """The material the aerial photo shows."""
    inner = footprint.buffer(-1)
    inner = footprint if inner.is_empty else inner
    left, bottom, right, top = inner.bounds
    step = max(1.0, (right - left) * (top - bottom) / 200) ** 0.5
    east, north = (grid.ravel() for grid in np.meshgrid(np.arange(left, right + step, step), np.arange(bottom, top + step, step)))
    within = shapely.contains_xy(inner, east, north)
    column, row = np.floor(east[within] - x + MARGIN).astype(int), np.floor(north[within] - y + MARGIN).astype(int)
    seen = (row >= 0) & (column >= 0) & (row < photo.shape[0]) & (column < photo.shape[1])
    red, green, blue = np.median(photo[row[seen], column[seen]], 0) if seen.any() else (110, 112, 118)
    bright = (red + green + blue) / 3
    if rise and red - blue > 32:
        return surface(TILES, 0xA8664A)
    if rise and bright < 150:
        return surface(SLATE, 0x4A505B if bright < 105 else 0x5C636D)
    if rise:
        return surface(CONCRETE, 0x8B9298)  # zinc
    grey = int(np.clip(bright, 90, 200))
    return surface(ROOFING, grey << 16 | grey << 8 | grey - 4)


def add_building(mesh: Mesh, building: Building, block: Block):
    if not building.rise:
        return add_flat(mesh, building, block)
    if not add_gable(mesh, building, block):
        add_hip(mesh, building, block)


def add_walls(mesh: Mesh, building: Building, block: Block, polygon: shapely.Polygon, top, skip=None) -> list[tuple]:
    """`top` maps points to heights. `skip` marks edges that are not walls.

    Walls hidden by a neighbour are left out, party walls are blank. Returns the walls worth decorating:
    (start, end, faces the street, is a party wall).
    """
    polygon = shapely.geometry.polygon.orient(polygon)
    decorated = []
    storey = (building.gutter - building.floor) / building.storeys
    for ring in (polygon.exterior, *polygon.interiors):
        points = shapely.get_coordinates(ring)
        a, b = points[:-1], points[1:]
        if skip is not None:
            keep = ~skip(a, b)
            a, b = a[keep], b[keep]
        length = np.linalg.norm(b - a, axis=1)
        a, b, length = a[length > 0.02], b[length > 0.02], length[length > 0.02]
        if not len(a):
            continue
        a, b = block.split(a, b, building)
        length = np.linalg.norm(b - a, axis=1)
        out = np.column_stack([(b - a)[:, 1], -(b - a)[:, 0]]) / length[:, None]
        middle = (a + b) / 2
        beside = block.beside(middle + out * BESIDE, building)
        party = beside > -np.inf
        base = np.where(party, np.maximum(building.base, beside - 0.6), building.base)
        high_a, high_b = top(a), top(b)
        shown = base < np.maximum(high_a, high_b) - 0.05
        street = block.facing(middle, out) | building.fronts

        # On a slope each wall counts its floors from the ground before it. Counting down from the gutter keeps them in line around a corner.
        ground = block.terrain.height(middle + out)
        storeys = np.clip(np.round((building.gutter - ground) / storey), 1, 255).astype(int)

        styles = np.where(party | (length < 1.5), BLANK, np.where(street | ~np.isin(building.style, (NOBLE, TOWN)), building.style, BACK))
        for style, shared, floors in sorted(set(zip(styles[shown].tolist(), party[shown].tolist(), storeys[shown].tolist()))):
            chosen = shown & (styles == style) & (party == shared) & (storeys == floors)
            low, right, left = base[chosen], high_b[chosen], high_a[chosen]
            cover, facade, bays = building.wall, NO_FACADE, None
            if style != BLANK:
                facade = Facade(int(style), floors, building.key % 256)
                count = np.maximum(1, np.round(length[chosen] / BAY[style]))
                floor = lambda height: floors - (building.gutter - height) / storey
                bays = [np.column_stack([u, floor(v)]) for u, v in ((0 * count, low), (count, low), (count, np.maximum(right, low)), (0 * count, np.maximum(left, low)))]
            if (shared or style == BACK) and building.old and building.style in (NOBLE, TOWN):
                cover = RENDER[building.key % len(RENDER)]  # cut stone was for the street only
            stack = lambda points, height: np.column_stack([points, height])
            mesh.quads(stack(a[chosen], low), stack(b[chosen], low), stack(b[chosen], np.maximum(right, low)), stack(a[chosen], np.maximum(left, low)),
                       cover, bays=bays, facade=facade)
        decorated += list(zip(a, b, street & ~party, party))
    return decorated


def add_flat(mesh: Mesh, building: Building, block: Block):
    level = lambda points: np.full(points.shape[:-1], building.gutter)
    add_walls(mesh, building, block, building.footprint, level)
    roof = triangulate(building.footprint)
    cover = building.roof if building.roof.layer == ROOFING else surface(ROOFING, 0x8E908E)
    mesh.add(np.concatenate([roof, level(roof)[..., None]], -1), cover)


def add_gable(mesh: Mesh, building: Building, block: Block) -> bool:
    """Two slopes for box-like footprints. The ridge runs along the street when there is one."""
    footprint, gutter, rise = building.footprint, building.gutter, building.rise
    frame = footprint.minimum_rotated_rectangle
    if frame.geom_type != "Polygon" or footprint.area / frame.area < 0.82 or footprint.interiors:
        return False
    corners = shapely.get_coordinates(frame)
    sides = [corners[1] - corners[0], corners[2] - corners[1]]
    lengths = [np.linalg.norm(side) for side in sides]
    along = int(lengths[1] > lengths[0])
    nearest = block.streets.query_nearest(footprint, max_distance=12, all_matches=False)
    if len(nearest):
        street = shapely.get_coordinates(shapely.shortest_line(footprint, block.streets.geometries[nearest[0]]))
        gap = street[1] - street[0]
        if np.linalg.norm(gap) > 0.1:  # the ridge is square to the way out of the building
            along = int(abs(sides[1] @ gap) / lengths[1] < abs(sides[0] @ gap) / lengths[0])
    half = lengths[1 - along] / 2
    if half < 1 or rise / half > 1.6 or rise / half < 0.12:
        return False

    ridge = sides[along] / lengths[along]
    across = np.array([-ridge[1], ridge[0]])
    centre = corners[:4].mean(0)
    offset = lambda points: (points - centre) @ across
    top = lambda points: gutter + rise * np.clip(1 - np.abs(offset(points)) / half, 0, 1)
    inside = lambda points: shapely.distance(shapely.points(points), footprint.boundary) > 0.01  # a wall may stand right under the ridge
    on_ridge = lambda a, b: (np.abs(offset(a)) < 1e-3) & (np.abs(offset(b)) < 1e-3) & inside((a + b) / 2)
    reach = lengths[along] + 2
    for sign in (1, -1):
        line = [centre - ridge * reach, centre + ridge * reach]
        halfplane = shapely.Polygon([*line, line[1] + across * sign * (half + 2), line[0] + across * sign * (half + 2)])
        for part in polygons(shapely.intersection(footprint, halfplane)):
            walls = add_walls(mesh, building, block, part, top, skip=on_ridge)
            roof = triangulate(part)
            mesh.add(np.concatenate([roof, top(roof)[..., None]], -1), building.roof)
            add_dormers(mesh, building, [wall for wall in walls if abs((wall[1] - wall[0]) @ ridge) > abs((wall[1] - wall[0]) @ across)], half)
    if building.old and lengths[along] > 5:
        for sign in (1, -1):
            add_chimney(mesh, building, centre + ridge * sign * (lengths[along] / 2 - 0.4), across, min(2.2, half))
    return True


def add_hip(mesh: Mesh, building: Building, block: Block, steepest=1.4):
    """Slopes inward from every wall, up to a flat top."""
    footprint, gutter = building.footprint, building.gutter
    inset = building.rise
    for _ in range(7):
        top = max(polygons(footprint.buffer(-inset, join_style="mitre")), key=lambda p: p.area, default=None)
        if top is not None and top.area > 0.5:
            break
        inset *= 0.65
    else:
        return add_flat(mesh, building, block)
    building.rise = rise = min(building.rise, inset * steepest)
    tops = polygons(footprint.buffer(-inset, join_style="mitre"))
    walls = add_walls(mesh, building, block, footprint, lambda points: np.full(len(points), gutter))
    upper = shapely.union_all(tops)
    for slope in polygons(shapely.difference(footprint, upper)):
        triangles = triangulate(slope)
        distance = shapely.distance(shapely.points(triangles), footprint.boundary)
        mesh.add(np.concatenate([triangles, (gutter + rise * np.minimum(distance / inset, 1))[..., None]], -1), building.roof)
    for flat in tops:
        triangles = triangulate(flat)
        mesh.add(np.concatenate([triangles, np.full((*triangles.shape[:-1], 1), gutter + rise)], -1), building.roof)
    add_dormers(mesh, building, walls, inset, hipped=True)
    if building.old:
        party = sorted((wall for wall in walls if wall[3]), key=lambda wall: -np.linalg.norm(wall[1] - wall[0]))[:2]
        for a, b, _, _ in party:
            along = (b - a) / np.linalg.norm(b - a)
            if np.linalg.norm(b - a) > 4:
                add_chimney(mesh, building, (a + b) / 2 + np.array([-along[1], along[0]]) * 0.4, along, 1.8)


def add_chimney(mesh: Mesh, building: Building, at: np.ndarray, along: np.ndarray, length: float):
    if building.rise > 9 or not building.footprint.buffer(0.3).contains(shapely.Point(at)):
        return
    top = building.gutter + building.rise + 0.9
    mesh.box(at, along, length, 0.5, building.gutter - 0.2, top, CHIMNEY)
    mesh.box(at, along, length * 0.8, 0.22, top, top + 0.35, POTS)


def add_dormers(mesh: Mesh, building: Building, walls: list[tuple], run: float, hipped=False):
    """Windows standing on the roof slope above every second bay of the street front. `run`: horizontal depth of the slope.

    A hipped roof also slopes up from both ends of the wall: there they would hang in the air.
    """
    pitch = building.rise / run
    if not building.old or building.style not in (NOBLE, TOWN, PALACE) or building.rise < 2 or not 0.35 < pitch:
        return
    wide, tall, back = 1.15, 1.65, 0.45
    deep = min(back + (tall + 0.1) / pitch, run)
    facade = Facade(DORMER, 1, building.key % 256)
    clear = deep + wide / 2 if hipped else 1.2
    for a, b, street, _ in walls:
        length = np.linalg.norm(b - a)
        if not street or length < 4.5:
            continue
        along = (b - a) / length
        inward = np.array([-along[1], along[0]])
        bays = round(length / BAY[building.style])
        for bay in range(building.key % 2, bays, 2):
            middle = a + along * length * (bay + 0.5) / bays
            if min(np.linalg.norm(middle - a), np.linalg.norm(middle - b)) < clear:
                continue
            place = lambda side, depth, height: np.array([[*(middle + along * side * wide / 2 + inward * depth), building.gutter + height]])
            foot, head = back * pitch - 0.05, back * pitch + tall
            end = min(head, deep * pitch)
            left, right = place(-1, back, foot), place(1, back, foot)
            left_top, right_top = place(-1, back, head), place(1, back, head)
            corners = [np.array([corner], float) for corner in ((0, 0), (1, 0), (1, 1), (0, 1))]
            mesh.quads(left, right, right_top, left_top, building.wall, bays=corners, facade=facade)
            for sign, tip in ((-1, left_top), (1, right_top)):
                ends = [place(sign, back, foot), tip, place(sign, deep, max(end, head - 0.05)), place(sign, deep, deep * pitch - 0.05)]
                mesh.quads(*(ends if sign < 0 else [ends[0], ends[3], ends[2], ends[1]]), building.roof)
            lid = lambda side, depth, height: np.array([[*(middle + along * side * (wide / 2 + 0.12) + inward * depth), building.gutter + height]])
            mesh.quads(lid(-1, back - 0.2, head), lid(1, back - 0.2, head), lid(1, deep, head + 0.1), lid(-1, deep, head + 0.1), building.roof)
