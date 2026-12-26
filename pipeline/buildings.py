"""Walls and roofs from footprints and surveyed gutter and ridge altitudes."""

import zlib

import numpy as np
import shapely

from ground import Terrain
from mesh import Mesh, colour, polygons, triangulate

WALLS = [colour(c) for c in (0xD9D3C5, 0xCFC8B8, 0xE0DCD2, 0xC6C0B4, 0xD4CDC4, 0xBFBAB0)]
SLATE, TILE_ROOF, FLAT = colour(0x4B525B), colour(0xA8694C), colour(0x8E908E)


def add_building(mesh: Mesh, terrain: Terrain, feature: dict, streets: shapely.STRtree):
    facts = feature["properties"]
    shape = shapely.make_valid(shapely.force_2d(shapely.geometry.shape(feature["geometry"])))
    for footprint in polygons(shapely.simplify(shape, 0.15)):
        if footprint.area < 6:
            continue
        ring = shapely.get_coordinates(footprint)
        ground = terrain.height(ring)
        floor = facts["altitude_minimale_sol"] or ground.min()
        height = facts["hauteur"] or 3 * (facts["nombre_d_etages"] or 2)
        gutter = facts["altitude_minimale_toit"] or floor + height
        if abs(gutter - floor - height) > 3:  # the two surveys disagree (Tour Bretagne): trust the height
            gutter = floor + height
        gutter = max(gutter, ground.max() + 2)
        rise = max((facts["altitude_maximale_toit"] or gutter) - gutter, 0)
        if facts["usage_1"] != "Religieux":
            rise = min(rise, 8)  # the highest point may be a lift shaft or a turret, not the ridge
        base = ground.min() - 0.5

        tint = WALLS[zlib.crc32(facts["cleabs"].encode()) % len(WALLS)]
        cover = TILE_ROOF if (facts["materiaux_de_la_toiture"] or "").startswith("1") else SLATE
        tower = gutter - floor > 28 and facts["usage_1"] != "Religieux"
        if rise < 0.8 or tower:
            add_flat(mesh, footprint, base, gutter, tint)
        elif not add_gable(mesh, footprint, base, gutter, rise, tint, cover, streets):
            add_hip(mesh, footprint, base, gutter, rise, tint, cover)


def add_walls(mesh: Mesh, polygon: shapely.Polygon, base: float, top, tint, skip=None):
    """`top` maps points to heights. `skip` marks edges that are not walls."""
    polygon = shapely.geometry.polygon.orient(polygon)
    for ring in (polygon.exterior, *polygon.interiors):
        points = shapely.get_coordinates(ring)
        a, b = points[:-1], points[1:]
        if skip is not None:
            keep = ~skip(a, b)
            a, b = a[keep], b[keep]
        low = np.full((len(a), 1), base)
        mesh.quads(np.hstack([a, low]), np.hstack([b, low]), np.column_stack([b, top(b)]), np.column_stack([a, top(a)]), tint)


def add_flat(mesh: Mesh, footprint: shapely.Polygon, base: float, gutter: float, tint):
    level = lambda points: np.full(points.shape[:-1], gutter)
    add_walls(mesh, footprint, base, level, tint)
    roof = triangulate(footprint)
    mesh.add(np.concatenate([roof, level(roof)[..., None]], -1), FLAT)


def add_gable(mesh, footprint, base, gutter, rise, tint, cover, streets) -> bool:
    """Two slopes for box-like footprints. The ridge runs along the street when there is one."""
    frame = footprint.minimum_rotated_rectangle
    if frame.geom_type != "Polygon" or footprint.area / frame.area < 0.82 or footprint.interiors:
        return False
    corners = shapely.get_coordinates(frame)
    sides = [corners[1] - corners[0], corners[2] - corners[1]]
    lengths = [np.linalg.norm(side) for side in sides]
    along = int(lengths[1] > lengths[0])
    nearest = streets.query_nearest(footprint, max_distance=12, all_matches=False)
    if len(nearest):
        street = shapely.get_coordinates(shapely.shortest_line(footprint, streets.geometries[nearest[0]]))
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
    on_ridge = lambda a, b: (np.abs(offset(a)) < 1e-3) & (np.abs(offset(b)) < 1e-3)
    reach = lengths[along] + 2
    for sign in (1, -1):
        line = [centre - ridge * reach, centre + ridge * reach]
        halfplane = shapely.Polygon([*line, line[1] + across * sign * (half + 2), line[0] + across * sign * (half + 2)])
        for part in polygons(shapely.intersection(footprint, halfplane)):
            add_walls(mesh, part, base, top, tint, skip=on_ridge)
            roof = triangulate(part)
            mesh.add(np.concatenate([roof, top(roof)[..., None]], -1), cover)
    return True


def add_hip(mesh, footprint, base, gutter, rise, tint, cover):
    """Slopes inward from every wall, up to a flat top."""
    inset = rise
    for _ in range(7):
        top = max(polygons(footprint.buffer(-inset, join_style="mitre")), key=lambda p: p.area, default=None)
        if top is not None and top.area > 0.5:
            break
        inset *= 0.65
    else:
        return add_flat(mesh, footprint, base, gutter, tint)
    rise = min(rise, inset * 1.4)
    tops = polygons(footprint.buffer(-inset, join_style="mitre"))
    add_walls(mesh, footprint, base, lambda points: np.full(len(points), gutter), tint)
    upper = shapely.union_all(tops)
    for slope in polygons(shapely.difference(footprint, upper)):
        triangles = triangulate(slope)
        distance = shapely.distance(shapely.points(triangles), footprint.boundary)
        mesh.add(np.concatenate([triangles, (gutter + rise * np.minimum(distance / inset, 1))[..., None]], -1), cover)
    for flat in tops:
        triangles = triangulate(flat)
        mesh.add(np.concatenate([triangles, np.full((*triangles.shape[:-1], 1), gutter + rise)], -1), cover)
