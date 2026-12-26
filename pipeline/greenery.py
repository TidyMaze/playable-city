"""Lawns and trees, found by comparing the infrared photo (leaves shine) with the height survey."""

import numpy as np
import shapely

import fetch
from fetch import CELL, MARGIN

CONIFERS = {"Pinus", "Cedrus", "Cupressus", "Picea", "Abies", "Sequoia", "Sequoiadendron", "Taxus", "Chamaecyparis", "Cupressocyparis",
            "Thuja", "Metasequoia", "Taxodium", "Cryptomeria", "Calocedrus", "Pseudotsuga", "Araucaria"}


def _window(field: np.ndarray, radius: int) -> np.ndarray:
    size = 2 * radius + 1
    return np.lib.stride_tricks.sliding_window_view(np.pad(field, radius, mode="edge"), (size, size))


def _shapes(mask: np.ndarray, x: int, y: int, smallest: float) -> list[shapely.Polygon]:
    """Outlines of a one-metre mask, softened so the pixels do not show."""
    for _ in range(2):  # each pixel follows the majority around it: no specks, no ragged edges
        mask = _window(mask, 1).mean((2, 3)) > 0.5
    padded = np.pad(mask, ((0, 0), (1, 1))).astype(np.int8)
    rows, starts = np.nonzero(np.diff(padded, axis=1) == 1)
    _, ends = np.nonzero(np.diff(padded, axis=1) == -1)
    if not len(rows):
        return []
    left, bottom = x - MARGIN, y - MARGIN
    union = shapely.union_all(shapely.box(left + starts, bottom + rows, left + ends, bottom + rows + 1))
    soft = shapely.simplify(shapely.buffer(shapely.buffer(union, -0.8), 1.2, quad_segs=2), 0.6)
    return [part for part in shapely.get_parts(soft) if part.area > smallest]


def survey(x: int, y: int) -> tuple[np.ndarray, np.ndarray]:
    """What is green, and how high everything stands."""
    infrared = fetch.photo(x, y, infrared=True)
    near, red = infrared[..., 0], infrared[..., 1]
    return (near - red) / (near + red + 1) > 0.1, fetch.canopy(x, y)


def lawns(x: int, y: int) -> shapely.Geometry:
    green, height = survey(x, y)
    low = green & (height < 1.2)
    # Deep inside a clump of trees the ground is hidden, and it is a park rather than a pavement.
    under = _window(green & (height > 2.5), 3).all((2, 3))
    return shapely.union_all(_shapes(low | under, x, y, 20))


def trees(x: int, y: int, listed: np.ndarray, blocked: shapely.Geometry) -> np.ndarray:
    """Rows of east, north, height, crown width, kind (0 leaves, 1 needles). `listed` has the same columns, height 0 if unknown."""
    green, height = survey(x, y)
    inside = (listed[:, 0] >= x - MARGIN + 4) & (listed[:, 0] < x + CELL + MARGIN - 4) & (listed[:, 1] >= y - MARGIN + 4) & (listed[:, 1] < y + CELL + MARGIN - 4)
    listed = listed[inside].copy()
    top = _window(height, 2).max((2, 3))
    column, row = ((listed[:, i] - (x, y)[i] + MARGIN).astype(int) for i in (0, 1))
    measured = np.where(green[row, column], top[row, column], 0)
    listed[:, 2] = np.where(measured > 2.5, measured, np.clip(listed[:, 2], 4, 9))

    smooth = _window(np.where(green, height, 0), 1).mean((2, 3))
    peak = (smooth > 3) & (smooth >= _window(smooth, 3).max((2, 3)) - 1e-6)
    row, column = np.nonzero(peak)
    found = np.column_stack([column + x - MARGIN + 0.5, row + y - MARGIN + 0.5, top[row, column], np.zeros(len(row)), np.zeros(len(row))])
    if len(listed) and len(found):
        far = shapely.distance(shapely.points(found[:, :2]), shapely.multipoints(listed[:, :2])) > 5
        found = found[far]
    kept = np.concatenate([listed, found])
    kept[:, 3] = np.where(kept[:, 3] > 1, kept[:, 3], np.clip(0.5 * kept[:, 2] + 0.5, 2.5, 13))
    kept[:, 3] = np.minimum(kept[:, 3], kept[:, 2] * 0.9 + 2)  # the inventory holds a few typing errors, up to 130 m
    shapely.prepare(blocked)
    kept = kept[~shapely.contains_xy(blocked, kept[:, 0], kept[:, 1])]
    own = (kept[:, 0] >= x) & (kept[:, 0] < x + CELL) & (kept[:, 1] >= y) & (kept[:, 1] < y + CELL)
    return kept[own]


def lambert93(longitude: np.ndarray, latitude: np.ndarray) -> np.ndarray:
    """Degrees to national metres (EPSG:2154)."""
    n, c, e = 0.7256077650532670, 11754255.426096, 0.0818191910428158
    phi, turn = np.radians(latitude), n * np.radians(longitude - 3)
    sine = e * np.sin(phi)
    radius = c * np.exp(-n * (np.log(np.tan(np.pi / 4 + phi / 2)) + e / 2 * np.log((1 - sine) / (1 + sine))))
    return np.column_stack([700000 + radius * np.sin(turn), 12655612.049876 - radius * np.cos(turn)])


def listed_trees(url: str | None, municipality: str) -> np.ndarray:
    """The city's inventory in the columns `trees` uses."""
    if not url:
        return np.zeros((0, 5))
    rows = [row for row in fetch.inventory(url, municipality) if row["geo_point_2d"]]
    place = lambert93(*(np.array([row["geo_point_2d"][k] for row in rows]) for k in ("lon", "lat")))

    def height(text: str | None) -> float:
        ends = [float(part) for part in (text or "").replace("m", "").split("-") if part.strip().isdigit()]
        return sum(ends) / len(ends) if ends else 0

    facts = [[height(row["lib_hauteur_totale"]), row["diametre_estime_couronne"] or 0, row["lib_genre"] in CONIFERS] for row in rows]
    return np.column_stack([place, np.array(facts, float)])
