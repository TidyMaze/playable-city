"""Triangle collection and a minimal GLB writer: one mesh, vertex colours, custom data in the scene extras."""

import json
import struct

import mapbox_earcut
import numpy as np
import shapely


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


class Mesh:
    """Coordinates go in as (east, north, height) and come out as Y-up game axes."""

    def __init__(self):
        self.points: list[np.ndarray] = []
        self.normals: list[np.ndarray] = []
        self.colours: list[np.ndarray] = []
        self.solid: list[bool] = []

    def add(self, points: np.ndarray, tint: np.ndarray, normals: np.ndarray | None = None, solid=True):
        """Add (n, 3, 3) triangles. Flat normals are computed unless given."""
        if len(points) == 0:
            return
        if normals is None:
            flat = np.cross(points[:, 1] - points[:, 0], points[:, 2] - points[:, 0])
            length = np.linalg.norm(flat, axis=1)
            points, flat, length = points[length > 1e-9], flat[length > 1e-9], length[length > 1e-9]
            normals = np.repeat((flat / length[:, None])[:, None], 3, axis=1)
        self.points.append(points.reshape(-1, 3))
        self.normals.append(normals.reshape(-1, 3))
        self.colours.append(np.broadcast_to(tint, (points.shape[0] * 3, 4)))
        self.solid.append(solid)

    def quads(self, a, b, c, d, tint, normals=None):
        """Add (n, 3) corner arrays, counter-clockwise seen from the visible side."""
        self.add(np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)]), tint, normals)

    def glb(self, origin: tuple[float, float], extras: dict) -> bytes:
        order = sorted(range(len(self.points)), key=lambda i: not self.solid[i])  # solid triangles first
        points = np.concatenate([self.points[i] for i in order]) - [origin[0], origin[1], 0]
        normals = np.concatenate([self.normals[i] for i in order])
        extras = extras | {"solid": sum(len(part) for part, solid in zip(self.points, self.solid) if solid)}
        vertex = np.zeros(len(points), dtype=[("position", "<f4", 3), ("normal", "i1", 4), ("colour", "u1", 4)])
        vertex["position"] = np.round(points[:, [0, 2, 1]] * [1, 1, -1], 3)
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
            "nodes": [{"mesh": 0}],
            "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "COLOR_0": 2}, "indices": 3}]}],
            "accessors": [
                accessor | {"componentType": 5126, "type": "VEC3",
                            "min": vertex["position"].min(0).tolist(), "max": vertex["position"].max(0).tolist()},
                accessor | {"componentType": 5120, "type": "VEC3", "byteOffset": 12, "normalized": True},
                accessor | {"componentType": 5121, "type": "VEC4", "byteOffset": 16, "normalized": True},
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
