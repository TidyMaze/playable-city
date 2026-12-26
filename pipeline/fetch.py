"""Public data from the French mapping agency (IGN), cached on disk one square kilometre at a time."""

import gzip
import io
import json
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

CACHE = Path(__file__).parent / "cache"
CELL = 1000  # metres
GRID = 5  # metres between terrain samples
MARGIN = 20  # metres fetched around a cell, so neighbouring cells agree at the border
PAGE = 5000  # server limit

LAYERS = ("batiment", "troncon_de_route", "surface_hydrographique", "troncon_de_voie_ferree")


def _get(url: str, params: dict) -> bytes:
    request = urllib.request.Request(f"{url}?{urllib.parse.urlencode(params)}", headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.read()
        except OSError:
            if attempt == 3:
                raise
            time.sleep(2**attempt)
    raise AssertionError


def _wfs(**params) -> dict:
    base = {"SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature", "OUTPUTFORMAT": "application/json", "SRSNAME": "EPSG:2154"}
    return json.loads(_get("https://data.geopf.fr/wfs/ows", base | params))


def on_disk(layer: str, x: int, y: int) -> bool:
    return any((CACHE / layer / f"{x}_{y}{ending}").exists() for ending in (".json.gz", ".npy"))


def features(layer: str, x: int, y: int) -> list[dict]:
    """BD TOPO features touching the cell whose south-west corner is (x, y)."""
    path = CACHE / layer / f"{x}_{y}.json.gz"
    if not path.exists():
        box = f"{x - MARGIN},{y - MARGIN},{x + CELL + MARGIN},{y + CELL + MARGIN},urn:ogc:def:crs:EPSG::2154"
        found: list[dict] = []
        while True:
            page = _wfs(TYPENAMES=f"BDTOPO_V3:{layer}", BBOX=box, COUNT=PAGE, STARTINDEX=len(found), SORTBY="cleabs")["features"]
            found += page
            if len(page) < PAGE:
                break
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(gzip.compress(json.dumps(found).encode(), 5))
    return json.loads(gzip.decompress(path.read_bytes()))


def terrain(x: int, y: int) -> np.ndarray:
    """Bare-earth heights on a GRID-metre lattice, margin included. Row 0 is the southern edge."""
    path = CACHE / "terrain" / f"{x}_{y}.npy"
    if not path.exists():
        size = (CELL + 2 * MARGIN) // GRID + 1
        half = GRID / 2  # sample at pixel centres, so lattice points line up between cells
        low_x, low_y, high = x - MARGIN - half, y - MARGIN - half, CELL + 2 * MARGIN + GRID
        raw = _get("https://data.geopf.fr/wms-r/wms", {
            "SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap", "STYLES": "", "CRS": "EPSG:2154",
            "LAYERS": "IGNF_LIDAR-HD_MNT_ELEVATION.ELEVATIONGRIDCOVERAGE.LAMB93", "FORMAT": "image/x-bil;bits=32",
            "BBOX": f"{low_x},{low_y},{low_x + high},{low_y + high}", "WIDTH": size, "HEIGHT": size,
        })
        heights = np.frombuffer(raw, "<f4").reshape(size, size)[::-1].copy()
        if (heights < -50).any() or (heights > 4000).any():
            raise ValueError(f"No terrain data somewhere in cell {x}, {y}")
        path.parent.mkdir(parents=True, exist_ok=True)
        np.save(path, heights)
    return np.load(path)


def _image(layer: str, kind: str, x: int, y: int) -> bytes:
    """One pixel per metre over a cell and its margin."""
    size = CELL + 2 * MARGIN
    return _get("https://data.geopf.fr/wms-r/wms", {
        "SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap", "STYLES": "", "CRS": "EPSG:2154", "LAYERS": layer, "FORMAT": kind,
        "BBOX": f"{x - MARGIN},{y - MARGIN},{x + CELL + MARGIN},{y + CELL + MARGIN}", "WIDTH": size, "HEIGHT": size,
    })


def photo(x: int, y: int, infrared=False) -> np.ndarray:
    """Aerial photo, row 0 at the southern edge. Infrared: near infrared, red and green instead of red, green and blue."""
    path = CACHE / ("infrared" if infrared else "photo") / f"{x}_{y}.jpg"
    if not path.exists():
        layer = "ORTHOIMAGERY.ORTHOPHOTOS.IRC" if infrared else "HR.ORTHOIMAGERY.ORTHOPHOTOS"
        data = _image(layer, "image/jpeg", x, y)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return np.asarray(Image.open(io.BytesIO(path.read_bytes())).convert("RGB"))[::-1].astype(np.float32)


def canopy(x: int, y: int) -> np.ndarray:
    """Height above the ground of whatever stands there, in metres, row 0 at the southern edge."""
    path = CACHE / "canopy" / f"{x}_{y}.npz"
    if not path.exists():
        raw = _image("IGNF_LIDAR-HD_MNH_ELEVATION.ELEVATIONGRIDCOVERAGE.LAMB93", "image/x-bil;bits=32", x, y)
        size = CELL + 2 * MARGIN
        heights = np.clip(np.frombuffer(raw, "<f4").reshape(size, size)[::-1], 0, 60)
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(path, quarters=np.round(heights * 4).astype(np.uint8))
    return np.load(path)["quarters"] / 4


def inventory(url: str, municipality: str) -> list[dict]:
    """The city's own list of trees, from an Opendatasoft portal."""
    path = CACHE / "trees" / f"{municipality}.json"
    if not path.exists():
        data = _get(f"{url}/exports/json", {"where": f"code_insee={municipality}", "select": "lib_genre,lib_hauteur_totale,diametre_estime_couronne,geo_point_2d"})
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return json.loads(path.read_bytes())


def prefetch(cells: list[tuple[int, int]]):
    """Download whatever is missing, a few requests at a time."""
    with ThreadPoolExecutor(6) as pool:
        jobs = [pool.submit(features, layer, *cell) for cell in cells for layer in LAYERS]
        jobs += [pool.submit(source, *cell) for cell in cells for source in (terrain, photo, canopy)]
        jobs += [pool.submit(photo, *cell, infrared=True) for cell in cells]
        for job in jobs:
            job.result()


def municipality(code: str) -> dict:
    path = CACHE / f"municipality-{code}.json"
    if not path.exists():
        found = _wfs(TYPENAMES="BDTOPO_V3:commune", CQL_FILTER=f"code_insee='{code}'")["features"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(found[0]["geometry"]))
    return json.loads(path.read_text())
