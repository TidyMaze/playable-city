# /// script
# dependencies = ["numpy", "pillow"]
# ///
"""Turn source images into the game's textures.  Usage: uv run models/pack.py

Layers are stacked in one tall image. Surface colours are levelled to the same average, so the
colour written in a tile is the average colour seen in the game (see game/src/material.ts).
"""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

CACHE = Path(__file__).parent / "cache"
OUTPUT = Path(__file__).parent.parent / "game" / "public" / "textures"
AVERAGE = 0.4  # linear

# ambientCG names. The order is the layer number used by pipeline/mesh.py.
SURFACES = ["Asphalt031", "slabs", "PavingStones046", "Ground079S", "Grass004", "Tiles139", "PaintedPlaster017",
            "Bricks089", "RoofingTiles003", "RoofingTiles014A", "Concrete034", "Gravel043"]
SURFACE_SIZE, FACADE_SIZE = 1024, 512


def read(path: Path, size: int) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB").resize((size, size), Image.Resampling.LANCZOS)) / 255


def level(colour: np.ndarray, keep_hue=0.35) -> np.ndarray:
    """Same average for every layer, in linear light. Part of the local hue variation is kept."""
    linear = colour**2.2
    grey = linear.mean(2, keepdims=True)
    linear = grey + (linear / linear.mean((0, 1)) * grey.mean() - grey) * keep_hue
    return np.clip(linear / linear.mean() * AVERAGE, 0, 1) ** (1 / 2.2)


def save(name: str, layers: list[np.ndarray], quality: int):
    image = Image.fromarray(np.round(np.concatenate(layers) * 255).astype(np.uint8))
    image.save(OUTPUT / name, quality=quality, method=4)
    print(name, image.size, f"{(OUTPUT / name).stat().st_size / 1e6:.1f} MB")


def slabs() -> tuple[np.ndarray, np.ndarray]:
    """Rows of sawn granite slabs, cut out of a concrete picture."""
    rng = np.random.default_rng(2)
    source = CACHE / "Concrete034" / "Concrete034_1K-JPG"
    grain = read(Path(f"{source}_Color.jpg"), SURFACE_SIZE)
    colour = 1 + (grain / grain.mean((0, 1)) - 1) * 0.6 + rng.normal(0, 0.035, (SURFACE_SIZE, SURFACE_SIZE, 1))
    normal = np.full((SURFACE_SIZE, SURFACE_SIZE, 3), 0.5)
    normal[..., 2] = 0.72
    rows = 6
    edges = np.linspace(0, SURFACE_SIZE, rows + 1).astype(int)
    for top, bottom in zip(edges, edges[1:]):
        cuts = (np.array([0, 0.27, 0.5, 0.79]) + rng.uniform(0, 1)) % 1 * SURFACE_SIZE
        cuts = np.sort(cuts.astype(int))
        for left, right in zip(cuts, [*cuts[1:], cuts[0] + SURFACE_SIZE]):
            columns = np.arange(left, right) % SURFACE_SIZE
            colour[top:bottom, columns] *= rng.uniform(0.88, 1.1) * np.array([1 + rng.normal(0, 0.012), 1, 1 - rng.normal(0, 0.012)])
            colour[top:bottom, columns[:4]] *= 0.55
            normal[top:bottom, columns[4:7], 0], normal[top:bottom, columns[-3:], 0] = 0.3, 0.7
        colour[top:top + 4] *= 0.55
        normal[top + 4:top + 7, :, 1], normal[bottom - 3:bottom, :, 1] = 0.7, 0.3
    return np.clip(colour * 0.5, 0, 1), normal


def surfaces():
    colours, normals = [], []
    for name in SURFACES:
        if name == "slabs":
            colour, normal = slabs()
            colours.append(level(colour))
            normals.append(normal)
            continue
        source = CACHE / name / f"{name}_1K-JPG"
        colour = read(Path(f"{source}_Color.jpg"), SURFACE_SIZE)
        occlusion = Path(f"{source}_AmbientOcclusion.jpg")
        if occlusion.exists():
            colour = colour * (0.4 + 0.6 * read(occlusion, SURFACE_SIZE))
        colours.append(level(colour))
        normal = read(Path(f"{source}_NormalGL.jpg"), SURFACE_SIZE)
        normal[..., 2] = read(Path(f"{source}_Roughness.jpg"), SURFACE_SIZE)[..., 0]
        normals.append(normal)
    save("surface-colour.webp", colours, 82)
    save("surface-normal.webp", normals, 85)


def facades():
    for kind, quality in (("colour", 88), ("normal", 90), ("data", 88)):
        layers = [read(path, FACADE_SIZE) for path in sorted((CACHE / "facades").glob(f"*_{kind}.png"))]
        save(f"facade-{kind}.webp", layers, quality)


def leaves():
    """Two cards side by side: a branch end of broad leaves, and one of needles."""
    rng = np.random.default_rng(4)
    size = 1024
    sheet = Image.new("RGBA", (size * 2, size))
    broad, needles = Image.new("RGBA", (size, size), (52, 74, 28, 0)), Image.new("RGBA", (size, size), (34, 56, 34, 0))
    draw = ImageDraw.Draw(broad)
    count = 620
    for i in range(count):
        depth = i / count  # painted back to front
        angle, reach = rng.uniform(0, 2 * np.pi), size * 0.43 * np.sqrt(rng.uniform(0, 1))
        reach *= 0.82 + 0.18 * np.sin(angle * 5 + 1)
        x, y = size / 2 + reach * np.cos(angle), size / 2 + reach * np.sin(angle)
        turn, long = angle + rng.normal(0, 0.8), rng.uniform(30, 52)
        side = np.array([-np.sin(turn), np.cos(turn)]) * long * 0.36
        along = np.array([np.cos(turn), np.sin(turn)]) * long
        steps = np.linspace(-1, 1, 9)
        bend = (1 - steps**2) ** 0.8
        outline = [tuple(np.array([x, y]) + along * t + side * b) for t, b in zip(steps, bend)]
        outline += [tuple(np.array([x, y]) + along * t - side * b) for t, b in zip(steps[::-1], bend[::-1])]
        light = 0.5 + 0.5 * depth + rng.normal(0, 0.08)
        tone = np.clip(np.array([92 + rng.normal(0, 9), 124, 46]) * light, 0, 255).astype(int)
        draw.polygon(outline, fill=(*tone, 255))
        draw.line([tuple(np.array([x, y]) - along * 0.9), tuple(np.array([x, y]) + along * 0.9)], fill=(*np.minimum(tone + 16, 255), 255), width=2)
    draw = ImageDraw.Draw(needles)
    for i in range(3400):
        depth = i / 3400
        angle, reach = rng.uniform(0, 2 * np.pi), size * 0.42 * np.sqrt(rng.uniform(0, 1))
        x, y = size / 2 + reach * np.cos(angle), size / 2 + reach * np.sin(angle)
        turn, long = angle + rng.normal(0, 0.5), rng.uniform(26, 58)
        tone = np.clip(np.array([64, 92, 58]) * (0.45 + 0.6 * depth + rng.normal(0, 0.06)), 0, 255).astype(int)
        draw.line([(x, y), (x + long * np.cos(turn), y + long * np.sin(turn))], fill=(*tone, 255), width=4)
    sheet.paste(broad, (0, 0))
    sheet.paste(needles, (size, 0))
    sheet = sheet.resize((size, size // 2), Image.Resampling.LANCZOS)
    sheet.save(OUTPUT / "leaves.webp", quality=85, exact=True)
    print("leaves.webp", sheet.size, f"{(OUTPUT / 'leaves.webp').stat().st_size / 1e6:.2f} MB")


def sky():
    Image.MAX_IMAGE_PIXELS = None
    picture = Image.open(CACHE / "sky" / "sky.jpg").convert("RGB")
    print("sky source", picture.size)
    pixels = np.asarray(picture.resize((4096, 2048), Image.Resampling.LANCZOS)).astype(float) / 255
    pixels = 1 - (1 - pixels) ** 1.35  # a brighter day
    # The picture mirrors the clouds below the horizon. Fade them into the haze that hides the end of the city.
    elevation = 90 - (np.arange(2048) + 0.5) * 180 / 2048
    haze = pixels[(elevation > 2) & (elevation < 9)].mean((0, 1))
    clear = np.clip((elevation - 0.5) / 7, 0, 1)[:, None, None] ** 0.7
    pixels = haze + (pixels - haze) * clear
    Image.fromarray((pixels * 255).round().astype(np.uint8)).save(OUTPUT / "sky.webp", quality=88)
    print("haze, for the fog in main.ts: 0x" + "".join(f"{round(v * 255):02x}" for v in haze))
    (OUTPUT / "sky.hdr").write_bytes((CACHE / "sky" / "sky_1k.hdr").read_bytes())
    print("sky.webp", f"{(OUTPUT / 'sky.webp').stat().st_size / 1e6:.2f} MB")


if __name__ == "__main__":
    OUTPUT.mkdir(parents=True, exist_ok=True)
    surfaces()
    facades()
    leaves()
    sky()
