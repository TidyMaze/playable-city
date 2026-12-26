"""Lights of the city at night: street lamps along the roads and on the squares, floodlights around the landmarks."""

import numpy as np
import shapely

import monuments
from buildings import Block
from ground import Terrain, drivable, level, raised_lines, width

SPACING = 27  # metres between two lamps
APART = 15  # metres: never closer, at crossings
WALK = 25  # metres: footpaths are lit where a building is this near
SQUARE = 23  # metres between the lanterns of a paved square
POST, HIDDEN = 0, 1  # kinds: a lamp on its post, or light without a visible source

# Free-standing landmarks to light up: how far from their centre the lights stand, and how high they reach.
FLOODLIT = {"fountain": (10, 13), "elephant": (11, 15), "carousel": (17, 27), "royal column": (9, 32), "yellow crane": (8, 48), "grey crane": (8, 48),
            "biscuit tower": (10, 44), "memorial": (9, 7), "cable bridge": (9, 62)}
DARK = {"nothing", "stadium", "tower block", "platform roof"}


def _along(line: np.ndarray, offset: float) -> tuple[np.ndarray, np.ndarray]:
    """Points every SPACING metres on a line of (east, north, ...), and the direction of the line there."""
    lengths = np.append(0, np.cumsum(np.linalg.norm(np.diff(line[:, :2], axis=0), axis=1)))
    at = np.arange(offset, lengths[-1], SPACING)
    points = np.column_stack([np.interp(at, lengths, column) for column in line.T])
    ahead = np.column_stack([np.interp(at + 0.5, lengths, column) - np.interp(at - 0.5, lengths, column) for column in line[:, :2].T])
    return points, ahead / np.maximum(np.linalg.norm(ahead, axis=1, keepdims=True), 1e-6)


def _bearing(toward: np.ndarray) -> float:
    return float(np.degrees(np.arctan2(toward[0], toward[1])) % 360)


def street_lamps(terrain: Terrain, roads: list[dict], areas: dict, block: Block) -> list[tuple]:
    """(east, north, altitude, height lit, bearing of the arm, kind)"""
    blocked = shapely.union_all([areas["road"], areas["water"], *(b.footprint for b in block.buildings)]).buffer(0.35, quad_segs=1)
    shapely.prepare(blocked)
    lamps: list[tuple] = []
    towns = shapely.STRtree([b.footprint for b in block.buildings])
    lines = [(f, shapely.get_coordinates(shapely.geometry.shape(f["geometry"])), None) for f in roads if level(f) == 0]
    lines += [(f, line[:, :2], line[:, 2:]) for f, line in raised_lines(terrain, roads)]
    for feature, line, deck in sorted(lines, key=lambda entry: not drivable(entry[0]["properties"])):  # footpaths last, between the others
        road = feature["properties"]
        if len(line) < 2 or not drivable(road) and (deck is not None or not len(towns.query(shapely.LineString(line), predicate="dwithin", distance=WALK))):
            continue
        points, direction = _along(line if deck is None else np.hstack([line, deck]), SPACING / 3)
        across, tall = np.column_stack([-direction[:, 1], direction[:, 0]]), 8.0 if drivable(road) and width(road) >= 6.5 else 5.5
        for i, (point, side) in enumerate(zip(points, across)):
            here = np.array([(lamp[0], lamp[1]) for lamp in lamps[-4000:]]) if lamps else np.zeros((0, 2))
            if len(here) and np.hypot(*(here - point[:2]).T).min() < APART:
                continue
            if deck is not None:
                foot, kind = point[:2] + side * (width(road) / 2 + 0.3), POST
                height = float(point[2])
            else:
                choices = [point[:2] + side * sign * (width(road) / 2 + 0.8) for sign in ((1, -1) if i % 2 else (-1, 1))]
                free = [spot for spot in choices if not blocked.contains(shapely.Point(spot))]
                foot, kind = (free[0], POST) if free else (point[:2], HIDDEN)  # narrow street: as if hung from the walls
                height = float(terrain.height(foot[None])[0])
            lamps.append((*foot, height, tall, _bearing(point[:2] - foot) if kind == POST else 0.0, kind))
    return lamps


def square_lamps(terrain: Terrain, areas: dict, block: Block, special: dict, lamps: list[tuple]) -> list[tuple]:
    """Lanterns where a paved square is too wide for those along its streets."""
    middle = shapely.buffer(areas["pavement"], -4, quad_segs=1)
    if middle.is_empty:
        return []
    taken = shapely.union_all([*(b.footprint.buffer(3, quad_segs=1) for b in block.buildings),
                               *(shapely.Point(place[:2]).buffer(12) for kind in FLOODLIT for place in monuments.spots(special, kind))])
    west, south, east, north = middle.bounds
    grid = np.stack(np.meshgrid(np.arange(west // SQUARE * SQUARE, east, SQUARE), np.arange(south // SQUARE * SQUARE, north, SQUARE)), -1).reshape(-1, 2)
    shapely.prepare([middle, taken])
    grid = grid[shapely.contains_xy(middle, grid) & ~shapely.contains_xy(taken, grid)]
    if lamps and len(grid):
        posts = shapely.STRtree(shapely.points([lamp[:2] for lamp in lamps]))
        near = posts.query(shapely.points(grid), predicate="dwithin", distance=APART)[0]
        grid = np.delete(grid, np.unique(near), axis=0)
    return [(*spot, float(height), 5.5, 0.0, POST) for spot, height in zip(grid, terrain.height(grid))]


def floodlights(terrain: Terrain, block: Block, special: dict) -> list[tuple]:
    lights = []

    def add(spot, reach):
        lights.append((*spot, float(terrain.height(np.array(spot)[None])[0]), reach, 0.0, HIDDEN))

    for building in block.buildings:
        if special.get(building.name, "nothing") in DARK:
            continue
        edge = shapely.buffer(building.footprint, 2.5, quad_segs=2).exterior
        reach = min(95.0, (building.gutter + building.rise - building.base) * 1.25 + 4)
        for along in np.arange(0, edge.length, 13):
            add(shapely.get_coordinates(edge.interpolate(along))[0], reach)
    for kind, (away, reach) in FLOODLIT.items():
        for place in monuments.spots(special, kind):
            for turn in np.arange(6) * np.pi / 3:
                add(place[:2] + away * np.array([np.cos(turn), np.sin(turn)]), reach)
    for place in monuments.spots(special, "passage"):
        low = float(terrain.height(place[2:4][None])[0])
        for t in np.linspace(0.06, 0.94, 12):
            lights.append((*(place[:2] + (place[2:4] - place[:2]) * t), low, 17.0, 0.0, HIDDEN))
    return lights


def lights(terrain: Terrain, roads: list[dict], areas: dict, block: Block, special: dict) -> np.ndarray:
    found = street_lamps(terrain, roads, areas, block)
    found += square_lamps(terrain, areas, block, special, found)
    found += floodlights(terrain, block, special)
    return np.array(found, float).reshape(-1, 6)
