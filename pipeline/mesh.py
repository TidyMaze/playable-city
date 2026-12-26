"""Triangle collection and a minimal GLB writer: one mesh, custom vertex data, custom data in the scene extras.

Besides position, normal and colour, every vertex carries
- _SURFACE: texture layer, facade style, number of floors, a random number per building
- _BAYS: horizontal position counted in bays, vertical position counted in floors, in 1/128
"""

import json
import struct
from functools import wraps
from typing import NamedTuple

import mapbox_earcut
import numpy as np
import shapely


UNIT = 64  # positions are stored as whole 1/64 m, the same lattice for every tile so borders match

# Texture layers, in the order of models/pack.py.
ASPHALT, SLABS, SETTS, GRAVEL, GRASS, ASHLAR, PLASTER, RUBBLE, SLATE, TILES, CONCRETE, ROOFING = range(12)


SOLID, ORNAMENT, WATER = range(3)


class Surface(NamedTuple):
    layer: int
    tint: np.ndarray


class Facade(NamedTuple):
    style: int
    floors: int
    seed: int


NO_FACADE = Facade(0, 0, 0)
ROUND = Facade(0, 0, 1)  # no windows either: the bays are metres along and up a round surface, for its texture


def surface(layer: int, hex_value: int) -> Surface:
    return Surface(layer, colour(hex_value))


def glowing(hex_value: int) -> Surface:
    """Shines at night: the game reads it from the opacity, which nothing else uses."""
    return Surface(PLASTER, np.append(colour(hex_value)[:3], 0).astype(np.uint8))


def colour(hex_value: int) -> np.ndarray:
    """sRGB hex to the linear 8-bit colour that glTF expects."""
    srgb = np.array([hex_value >> 16, hex_value >> 8 & 255, hex_value & 255]) / 255
    linear = np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4)
    return np.append(np.round(linear * 255), 255).astype(np.uint8)


def triangulate(polygon: shapely.Polygon) -> np.ndarray:
    """Counter-clockwise triangles as an (n, 3, 2) array."""
    rings = [shapely.get_coordinates(ring)[:-1] for ring in (polygon.exterior, *polygon.interiors)]
    points = np.concatenate(rings)
    ends = np.cumsum([len(ring) for ring in rings]).astype(np.uint32)
    triangles = points[mapbox_earcut.triangulate_float64(points, ends)].reshape(-1, 3, 2)
    a, b, c = triangles[:, 0], triangles[:, 1], triangles[:, 2]
    area = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    triangles[area < 0] = triangles[area < 0][:, ::-1]
    return triangles[np.abs(area) > 1e-6]


def polygons(geometry) -> list[shapely.Polygon]:
    parts = shapely.get_parts(np.atleast_1d(shapely.get_parts(geometry)))
    return [part for part in parts if part.geom_type == "Polygon" and part.area > 0.005]


def ornament(build):
    """Marks a function that draws on a mesh what nobody can touch: it is seen, but left out when the game makes a tile solid, which takes time."""

    @wraps(build)
    def draw(mesh: "Mesh", *args, **kwargs):
        before, mesh.within_reach = mesh.within_reach, False
        try:
            return build(mesh, *args, **kwargs)
        finally:
            mesh.within_reach = before

    return draw


class Mesh:
    """Coordinates go in as (east, north, height) and come out as Y-up game axes."""

    def __init__(self):
        self.points: list[np.ndarray] = []
        self.normals: list[np.ndarray] = []
        self.colours: list[np.ndarray] = []
        self.surfaces: list[np.ndarray] = []
        self.bays: list[np.ndarray] = []
        self.kinds: list[int] = []  # in the order they are written: SOLID, ORNAMENT, WATER
        self.within_reach = True

    def add(self, points: np.ndarray, cover: Surface, normals: np.ndarray | None = None, water=False,
            bays: np.ndarray | None = None, facade: Facade = NO_FACADE):
        """Add (n, 3, 3) triangles. Flat normals are computed unless given."""
        if len(points) == 0:
            return
        if bays is None:
            bays = np.zeros((len(points), 3, 2))
        if normals is None:
            flat = np.cross(points[:, 1] - points[:, 0], points[:, 2] - points[:, 0])
            length = np.linalg.norm(flat, axis=1)
            keep = length > 1e-9
            points, bays, flat, length = points[keep], bays[keep], flat[keep], length[keep]
            normals = np.repeat((flat / length[:, None])[:, None], 3, axis=1)
        self.points.append(points.reshape(-1, 3))
        self.normals.append(normals.reshape(-1, 3))
        self.colours.append(np.broadcast_to(cover.tint, (points.shape[0] * 3, 4)))
        self.surfaces.append(np.broadcast_to(np.array([cover.layer, *facade], np.uint8), (points.shape[0] * 3, 4)))
        self.bays.append(bays.reshape(-1, 2))
        self.kinds.append(WATER if water else SOLID if self.within_reach else ORNAMENT)

    def quads(self, a, b, c, d, cover: Surface, normals=None, bays=None, facade: Facade = NO_FACADE):
        """Add (n, 3) corner arrays, counter-clockwise seen from the visible side. `bays`: the same four corners, (n, 2) each."""
        split = lambda a, b, c, d: np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
        self.add(split(a, b, c, d), cover, normals, bays=None if bays is None else split(*bays), facade=facade)

    def smooth(self, corners, normals, unrolled, cover: Surface):
        """Quads like `quads`, but with a normal for each corner, so that they look like one round surface. `unrolled`: metres along and up."""
        split = lambda a, b, c, d: np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
        points, normals, unrolled = split(*corners), split(*normals), split(*unrolled)
        wide = np.linalg.norm(np.cross(points[:, 1] - points[:, 0], points[:, 2] - points[:, 0]), axis=1) > 1e-6
        self.add(points[wide], cover, normals[wide] / np.maximum(np.linalg.norm(normals[wide], axis=2, keepdims=True), 1e-9),
                 bays=unrolled[wide], facade=ROUND)

    def box(self, centre, along, length: float, thickness: float, bottom: float, top: float, cover: Surface):
        """An upright box, `along` being the unit vector of its length. No underside."""
        across = np.array([-along[1], along[0]])
        ring = [centre + along * length / 2 * i + across * thickness / 2 * j for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        low, high = (np.array([[*p, z] for p in ring]) for z in (bottom, top))
        after = [1, 2, 3, 0]
        self.quads(low, low[after], high[after], high, cover)
        self.quads(*(high[i:i + 1] for i in range(4)), cover)

    def glb(self, origin: tuple[float, float], extras: dict) -> bytes:
        order = sorted(range(len(self.points)), key=lambda i: self.kinds[i])
        points = np.concatenate([self.points[i] for i in order]) - [origin[0], origin[1], 0]
        normals = np.concatenate([self.normals[i] for i in order])
        until = lambda last: sum(len(part) for part, kind in zip(self.points, self.kinds) if kind <= last)
        extras = extras | {"solid": until(SOLID), "dry": until(ORNAMENT)}  # where each kind ends in the list of indices
        vertex = np.zeros(len(points), dtype=[("position", "<i2", 4), ("normal", "i1", 4), ("colour", "u1", 4), ("surface", "u1", 4), ("bays", "<i2", 2)])
        vertex["position"][:, :3] = np.clip(np.round(points[:, [0, 2, 1]] * [UNIT, UNIT, -UNIT]), -32767, 32767)
        vertex["surface"] = np.concatenate([self.surfaces[i] for i in order])
        vertex["bays"] = np.clip(np.round(np.concatenate([self.bays[i] for i in order]) * 128), -32767, 32767)
        vertex["normal"][:, :3] = np.round(normals[:, [0, 2, 1]] * [1, 1, -1] * 127)
        vertex["colour"] = np.concatenate([self.colours[i] for i in order])
        unique, index = np.unique(vertex.view(np.dtype((np.void, vertex.itemsize))), return_inverse=True)
        vertex = unique.view(vertex.dtype)
        index = index.astype("<u4")

        body = vertex.tobytes() + index.tobytes()
        accessor = {"bufferView": 0, "count": len(vertex)}
        document = {
            "asset": {"version": "2.0", "generator": "playable-city"},
            "extensionsUsed": ["KHR_mesh_quantization"],
            "extensionsRequired": ["KHR_mesh_quantization"],
            "scene": 0,
            "scenes": [{"nodes": [0], "extras": extras}],
            "nodes": [{"mesh": 0, "scale": [1 / UNIT] * 3}],
            "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "COLOR_0": 2, "_SURFACE": 3, "_BAYS": 4}, "indices": 5}]}],
            "accessors": [
                accessor | {"componentType": 5122, "type": "VEC3",
                            "min": vertex["position"][:, :3].min(0).tolist(), "max": vertex["position"][:, :3].max(0).tolist()},
                accessor | {"componentType": 5120, "type": "VEC3", "byteOffset": 8, "normalized": True},
                accessor | {"componentType": 5121, "type": "VEC4", "byteOffset": 12, "normalized": True},
                accessor | {"componentType": 5121, "type": "VEC4", "byteOffset": 16},
                accessor | {"componentType": 5122, "type": "VEC2", "byteOffset": 20},
                {"bufferView": 1, "componentType": 5125, "type": "SCALAR", "count": len(index)},
            ],
            "bufferViews": [
                {"buffer": 0, "byteLength": vertex.nbytes, "byteStride": vertex.itemsize, "target": 34962},
                {"buffer": 0, "byteOffset": vertex.nbytes, "byteLength": index.nbytes, "target": 34963},
            ],
            "buffers": [{"byteLength": len(body)}],
        }
        head = json.dumps(document, separators=(",", ":"), ensure_ascii=False).encode()
        head += b" " * (-len(head) % 4)
        size = 12 + 8 + len(head) + 8 + len(body)
        return (struct.pack("<4sII", b"glTF", 2, size) + struct.pack("<I4s", len(head), b"JSON") + head
                + struct.pack("<I4s", len(body), b"BIN\0") + body)
