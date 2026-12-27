"""Generate the tiles of a city.  Usage: uv run build.py nantes [--full | --index]"""

import argparse
import gzip
import json
import os
import re
import shutil
import time
import tomllib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import shapely

import fetch
import greenery
import landmarks
import lighting
import monuments
import passage
import rails
from buildings import Block, add_building
from fetch import CELL
from ground import TILE, Terrain, add_bridges, add_ground, add_paint, drivable, level, surfaces
from mesh import Mesh

ROOT = Path(__file__).parent.parent


ABBREVIATIONS = {"ALL": "Allée", "AV": "Avenue", "BD": "Boulevard", "CHE": "Chemin", "CRS": "Cours", "IMP": "Impasse", "JARD": "Jardin",
                 "PAS": "Passage", "PL": "Place", "QU": "Quai", "R": "Rue", "RLE": "Ruelle", "RTE": "Route", "SQ": "Square"}


def street_name(road: dict) -> str:
    name = road.get("nom_voie_ban_gauche") or road.get("nom_voie_ban_droite")
    if name:
        return name
    kind, _, rest = (road.get("nom_collaboratif_gauche") or "").partition(" ")
    rest = re.sub(r"\b(De|Des|Du|La|Le|Les|L|D|Et|Aux?)\b", lambda word: word[0].lower(), rest.title())
    return f"{ABBREVIATIONS.get(kind, kind.title())} {rest}".strip()


def tile_of(point: shapely.Point) -> tuple[int, int]:
    return int(point.x // TILE * TILE), int(point.y // TILE * TILE)


def build_cell(x: int, y: int, wanted: list[tuple[int, int]], origin: tuple[int, int], output: Path, listed: np.ndarray, special: dict,
               drawn: set[tuple[int, int]]) -> tuple[dict, float]:
    """Write the wanted tiles (south-west corners) of one square kilometre. `drawn`: all those of the city."""
    yard = monuments.castle_yard(special)
    roads = [f for f in fetch.features("troncon_de_route", x, y)
             if not f["properties"]["fictif"] and not yard.contains(shapely.force_2d(shapely.geometry.shape(f["geometry"])))]
    waters = fetch.features("surface_hydrographique", x, y)
    tracks = rails.tracks(fetch.features("troncon_de_voie_ferree", x, y))
    terrain = Terrain(x, y)
    roads = terrain.split(roads)
    terrain.flatten(monuments.levels(special))
    lines = [shapely.force_2d(shapely.geometry.shape(f["geometry"])) for f in roads]
    streets = shapely.STRtree([line for line, f in zip(lines, roads) if level(f) == 0])
    # Beyond the limit of the city nothing is drawn: no wall may count on a neighbour there.
    houses = [f for f in fetch.features("batiment", x, y) if tile_of(shapely.make_valid(shapely.force_2d(shapely.geometry.shape(f["geometry"]))).centroid) in drawn]
    block = Block(houses, terrain, streets, fetch.photo(x, y), x, y, monuments.cuts(special), special)
    near = shapely.box(x - TILE, y - TILE, x + CELL + TILE, y + CELL + TILE)
    dug = shapely.union_all([passage.dug(place, block.removed) for place in monuments.spots(special, "passage") if near.contains(shapely.Point(place[:2]))])
    areas = surfaces(roads, waters, greenery.lawns(x, y), block.paved(), dug, monuments.laid(special) | {"ballast": rails.bed(tracks)})

    by_tile: dict[tuple[int, int], list] = {}
    for building in block.buildings:
        by_tile.setdefault(tuple(int(v // TILE * TILE) for v in building.corner), []).append(building)
    trunks = shapely.union_all([areas["road"], areas["street"], areas["water"], areas["ballast"], monuments.clearings(special), *(b.footprint for b in block.buildings)])
    trees = np.concatenate([greenery.trees(x, y, listed, trunks), monuments.planted(special)])

    lamps = lighting.lights(terrain, roads, areas, block, special)

    count = {"tiles": 0, "buildings": 0, "trees": 0, "lamps": 0, "triangles": 0, "bytes": 0}
    lowest = float(min(terrain.waters.min(), terrain.heights.min()))
    for corner in wanted:
        mesh = Mesh()
        add_ground(mesh, terrain, areas, *corner)
        add_bridges(mesh, terrain, roads, *corner)
        add_paint(mesh, terrain, roads, *corner)
        rails.add_rails(mesh, terrain, tracks, areas["ballast"], *corner)
        for building in by_tile.get(corner, []):
            if building.name in special:
                landmarks.SHAPES[special[building.name]](mesh, terrain, building, block)
            else:
                add_building(mesh, building, block)
        for shape, build in monuments.MONUMENTS.items():
            for place in monuments.spots(special, shape):
                if (place[0] // TILE * TILE, place[1] // TILE * TILE) == corner:
                    build(mesh, terrain, place, block)
        planted = trees[(trees[:, 0] // TILE * TILE == corner[0]) & (trees[:, 1] // TILE * TILE == corner[1])]
        height = terrain.height(planted[:, :2])
        # East, north and altitude in decimetres from the tile corner, height and crown width in decimetres, kind.
        rows = np.column_stack([(planted[:, 0] - corner[0]) * 10, (planted[:, 1] - corner[1]) * 10, height * 10, planted[:, 2:4] * 10, planted[:, 4]])

        lit = lamps[(lamps[:, 0] // TILE * TILE == corner[0]) & (lamps[:, 1] // TILE * TILE == corner[1])]
        # East and north from the tile corner, altitude and height in decimetres, bearing of the arm, kind.
        lamp_rows = np.column_stack([(lit[:, :2] - corner) * 10, lit[:, 2:4] * 10, lit[:, 4:]])

        box = shapely.box(*corner, corner[0] + TILE, corner[1] + TILE)
        names = []
        for line, feature in zip(lines, roads):
            name = street_name(feature["properties"])
            if name and line.intersects(box):
                points = shapely.get_coordinates(shapely.simplify(line, 0.5))
                names.append([name, np.round((points - origin) * [1, -1], 1).ravel().tolist()])
        data = gzip.compress(mesh.glb(corner, {"streets": names, "trees": np.round(rows).astype(int).ravel().tolist(),
                                              "lamps": np.round(lamp_rows).astype(int).ravel().tolist()}), 9, mtime=0)
        (output / f"{(corner[0] - origin[0]) // TILE}_{(corner[1] - origin[1]) // TILE}.glb.gz").write_bytes(data)
        count["tiles"] += 1
        count["trees"] += len(planted)
        count["lamps"] += int((lit[:, 5] == lighting.POST).sum())
        count["buildings"] += len(by_tile.get(corner, []))
        count["triangles"] += sum(len(points) for points in mesh.points) // 3
        count["bytes"] += len(data)
    return count, lowest


def find_spawn(point: list[int], origin: tuple[int, int]) -> dict:
    """The open road nearest to a point, facing along it. Heading 0 is north, positive turns left."""
    x, y = (int(v // CELL * CELL) for v in point)
    network = [f for f in fetch.features("troncon_de_route", x, y) if not f["properties"]["fictif"]]
    roads = [f for f in network
             if level(f) == 0 and drivable(f["properties"]) and f["properties"]["acces_vehicule_leger"] == "Libre"
             and (f["properties"]["largeur_de_chaussee"] or 0) >= 5 and shapely.geometry.shape(f["geometry"]).length > 25]
    line = min((shapely.force_2d(shapely.geometry.shape(f["geometry"])) for f in roads), key=shapely.Point(point).distance)
    at = np.clip(line.project(shapely.Point(point)), 8, line.length - 8)
    here, ahead = (shapely.get_coordinates(line.interpolate(at + d))[0] for d in (0, 3))
    height = Terrain(x, y).height(here)
    east, north = ahead - here
    return {"x": round(here[0] - origin[0], 2), "y": round(float(height), 2), "z": round(origin[1] - here[1], 2),
            "heading": round(float(np.arctan2(-east, north)), 3)}


def find_places(places: list[dict], origin: tuple[int, int]) -> list[dict]:
    """The places of the tour in game coordinates, with the altitude of the ground."""
    found = []
    for place in places:
        east, north = place["at"]
        x, y = (int(v // CELL * CELL) for v in (east, north))
        height = Terrain(x, y).height(np.array([east, north]))
        found.append({"name": place["name"], "about": place["about"], "foot": place.get("foot", False),
                      "x": round(east - origin[0], 1), "y": round(float(height), 1), "z": round(origin[1] - north, 1)})
    return found


def find_sight(place: dict, origin: tuple[int, int]) -> dict:
    """Somewhere to stand and look at a landmark. `y` is the ground there, unless the altitude is given. The heading is as in find_spawn."""
    (east, north), ahead = place["at"], np.subtract(place["facing"], place["at"])
    x, y = (int(v // CELL * CELL) for v in (east, north))
    height = place.get("altitude")
    if height is None:
        height = round(float(Terrain(x, y).height(np.array([east, north]))), 1)
    return {"name": place["name"], "x": round(east - origin[0], 1), "y": height, "z": round(origin[1] - north, 1),
            "heading": round(float(np.arctan2(-ahead[0], ahead[1])), 3)}


def choose(config: dict) -> dict:
    """The start and the places. The ground there depends on the cells around: they must be on disk."""
    origin = tuple(config["origin"])
    chosen = {"spawn": find_spawn(config["spawn"], origin), "places": find_places(config["places"], origin),
              "sights": [find_sight(place, origin) for place in config.get("sights", [])]}
    if "lookout" in config:
        chosen["lookout"] = find_sight(config["lookout"], origin)
    return chosen


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("city")
    parser.add_argument("--full", action="store_true", help="whole municipality instead of the pilot area")
    parser.add_argument("--index", action="store_true", help="only the start and the places, on the tiles already there")
    options = parser.parse_args()
    config = tomllib.loads((ROOT / "cities" / f"{options.city}.toml").read_text(encoding="utf-8"))
    origin = tuple(config["origin"])

    output = ROOT / "game" / "public" / "cities" / options.city
    if options.index:
        index = json.loads((output / "index.json").read_text(encoding="utf-8"))
        (output / "index.json").write_text(json.dumps(index | choose(config)), encoding="utf-8")
        return

    if options.full:
        area = shapely.force_2d(shapely.geometry.shape(fetch.municipality(config["municipality"])))
    else:
        area = shapely.box(*config["pilot"])
    west, south, east, north = area.bounds
    shapely.prepare(area)
    cells: dict[tuple[int, int], list[tuple[int, int]]] = {}
    for x in range(int(west // TILE * TILE), int(np.ceil(east)), TILE):
        for y in range(int(south // TILE * TILE), int(np.ceil(north)), TILE):
            if area.intersection(shapely.box(x, y, x + TILE, y + TILE)).area > 1:
                cells.setdefault((x // CELL * CELL, y // CELL * CELL), []).append((x, y))

    shutil.rmtree(output, ignore_errors=True)
    output.mkdir(parents=True)
    start = time.time()
    total: dict[str, int] = {}
    fetch.prefetch(list(cells))
    listed = greenery.listed_trees(config.get("trees"), config["municipality"])
    fetched = time.time() - start
    size = 4 if len(cells) < 4 else 16  # sharing one square kilometre only pays off when there are idle processors
    chunks = [(cell, tiles[i:i + size]) for cell, tiles in cells.items() for i in range(0, len(tiles), size)]
    drawn = {tile for tiles in cells.values() for tile in tiles}
    with ProcessPoolExecutor(min(len(chunks), max(1, (os.cpu_count() or 4) - 4))) as pool:
        jobs = [pool.submit(build_cell, *cell, tiles, origin, output, listed, config.get("landmarks", {}), drawn) for cell, tiles in chunks]
        chosen = choose(config)  # meanwhile
        results = [job.result() for job in jobs]
        for count, _ in results:
            for key, value in count.items():
                total[key] = total.get(key, 0) + value

    names = sorted(path.name.removesuffix(".glb.gz") for path in output.glob("*.glb.gz"))
    index = {"name": config["name"], "tile": TILE, "lowest": round(min(lowest for _, lowest in results), 1),
             **chosen, "tiles": names}
    (output / "index.json").write_text(json.dumps(index), encoding="utf-8")
    print(f"{config['name']}: {total['tiles']} tiles, {total['buildings']} buildings, {total['trees']} trees, {total['lamps']} street lamps, {total['triangles']:,} triangles, "
          f"{total['bytes'] / 1e6:.1f} MB in {time.time() - start:.0f} s, {fetched:.0f} s of it downloading")


if __name__ == "__main__":
    main()
