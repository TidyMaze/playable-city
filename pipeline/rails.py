"""Railway lines: rails on sleepers in a bed of ballast. Trams share the streets and are left out, and so are bridges and tunnels."""

import numpy as np
import shapely

from ground import CURB, TILE, Terrain, level
from mesh import CONCRETE, PLASTER, Mesh, ornament, surface

GAUGE = 1.5  # metres between the middles of both rails
APART = 3.8  # metres between two tracks
SLEEPERS = 0.65  # metres from one to the next
STEEL, WOOD = surface(PLASTER, 0x6E6661), surface(CONCRETE, 0xA29C90)


def tracks(features: list[dict]) -> list[tuple[shapely.LineString, int]]:
    """Centre lines on the ground, and how many tracks each stands for."""
    return [(shapely.force_2d(shapely.geometry.shape(f["geometry"])), f["properties"]["nombre_de_voies"] or 1) for f in features
            if level(f) == 0 and f["properties"]["nature"].startswith(("Voie", "LGV")) and f["properties"]["etat_de_l_objet"] == "En service"]


def bed(lines: list[tuple[shapely.LineString, int]]) -> shapely.Geometry:
    """Ballast under the tracks, and between two that run side by side."""
    strips = shapely.union_all([line.buffer((count - 1) * APART / 2 + 2.3, quad_segs=2) for line, count in lines], grid_size=0.01)
    return strips.buffer(5, quad_segs=2).buffer(-5, quad_segs=2)


@ornament
def add_rails(mesh: Mesh, terrain: Terrain, lines: list[tuple[shapely.LineString, int]], ballast: shapely.Geometry, x: int, y: int):
    """The part of the tracks in one tile, wherever the ballast was laid."""
    shapely.prepare(ballast)
    corner = np.array([x, y])

    def here(points):
        return (points // TILE * TILE == corner).all(1) & shapely.contains_xy(ballast, points)

    def place(points, height):
        return np.column_stack([points, terrain.height(points) + CURB + height])

    for line, count in lines:
        points = shapely.get_coordinates(shapely.segmentize(line, 5))
        if (points.max(0) < corner).any() or (points.min(0) > corner + TILE).any():
            continue
        ahead = np.gradient(points, axis=0)
        ahead /= np.linalg.norm(ahead, axis=1, keepdims=True)
        side = np.column_stack([-ahead[:, 1], ahead[:, 0]])
        for middle in (np.arange(count) - (count - 1) / 2) * APART:
            for offset in (middle - GAUGE / 2, middle + GAUGE / 2):
                left, right = points + side * (offset + 0.04), points + side * (offset - 0.04)
                there = here((points[:-1] + points[1:]) / 2 + side[:-1] * offset)
                for a, b, low, high in ((right, left, 0.16, 0.16), (left, left, 0.16, 0), (right, right, 0, 0.16)):  # top, and both sides
                    mesh.quads(place(a[:-1], low)[there], place(a[1:], low)[there], place(b[1:], high)[there], place(b[:-1], high)[there], STEEL)
            along = np.append(0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1)))
            at = np.arange(SLEEPERS / 2, along[-1], SLEEPERS)
            centres, way = (np.column_stack([np.interp(at, along, column) for column in values.T]) for values in (points + side * middle, ahead))
            there = here(centres)
            centres, long, wide = centres[there], way[there] * 0.12, np.column_stack([-way[there][:, 1], way[there][:, 0]]) * 1.25
            mesh.quads(*(place(centres + i * long + j * wide, 0.03) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))), WOOD)
