"""Facade modules, one bay wide and one floor high, seen straight on.

Usage: blender -b --factory-startup -P models/facades.py -- [module ...]
Writes three images per module to models/cache/facades/: colour, normal, and data
(red: covers the wall, green: ambient occlusion, blue: roughness). `pack.py` turns them into game textures.
"""

import math
import sys
from pathlib import Path

import bpy

OUTPUT = Path(__file__).parent / "cache" / "facades"
WIDTH, HEIGHT = 2.8, 3.2  # metres
MIDDLE = WIDTH / 2

# Name: (display colour, roughness, covers the wall, takes the building's accent colour)
MATERIALS = {
    "wall": ((0.8, 0.8, 0.8), 0.9, 0, 0),
    "stone": ((0.86, 0.82, 0.73), 0.85, 1, 0),
    "paint": ((0.88, 0.88, 0.86), 0.5, 1, 0),
    "accent": ((0.8, 0.8, 0.8), 0.55, 1, 1),
    "iron": ((0.07, 0.075, 0.08), 0.45, 1, 0),
    "glass": ((0.10, 0.12, 0.14), 0.06, 1, 0),
    "curtain": ((0.50, 0.50, 0.48), 0.06, 1, 0),
    "dark": ((0.045, 0.045, 0.05), 0.6, 1, 0),
    "metal": ((0.33, 0.35, 0.37), 0.35, 1, 0),
    "concrete": ((0.66, 0.65, 0.62), 0.85, 1, 0),
    "panel": ((0.42, 0.45, 0.48), 0.4, 1, 0),
}


def material(name: str):
    """Flat emission; which value it shows is chosen for each pass."""
    colour, rough, cover, accent = MATERIALS[name]
    made = bpy.data.materials.new(name)
    made.use_nodes = True
    nodes, links = made.node_tree.nodes, made.node_tree.links
    nodes.clear()
    output, emission = nodes.new("ShaderNodeOutputMaterial"), nodes.new("ShaderNodeEmission")
    links.new(emission.outputs[0], output.inputs[0])

    flat = nodes.new("ShaderNodeRGB")
    flat.outputs[0].default_value = (*colour, 1)
    flat.name = "colour"

    bevel = nodes.new("ShaderNodeBevel")
    bevel.inputs["Radius"].default_value = 0.018
    encode = nodes.new("ShaderNodeVectorMath")
    encode.operation = "MULTIPLY_ADD"
    encode.inputs[1].default_value = encode.inputs[2].default_value = (0.5, 0.5, 0.5)
    split, join = nodes.new("ShaderNodeSeparateXYZ"), nodes.new("ShaderNodeCombineXYZ")
    links.new(bevel.outputs[0], encode.inputs[0])
    links.new(encode.outputs[0], split.inputs[0])
    links.new(split.outputs[0], join.inputs[0])
    links.new(split.outputs[2], join.inputs[1])
    join.inputs[2].default_value = accent
    join.name = "normal"

    occlusion = nodes.new("ShaderNodeAmbientOcclusion")
    occlusion.inputs["Distance"].default_value = 0.6
    occlusion.samples = 16
    data = nodes.new("ShaderNodeCombineXYZ")
    data.inputs[0].default_value, data.inputs[2].default_value = cover, rough
    links.new(occlusion.outputs["AO"], data.inputs[1])
    data.name = "data"
    return made


def show(which: str):
    for made in bpy.data.materials:
        tree = made.node_tree
        emission = next(node for node in tree.nodes if node.type == "EMISSION")
        tree.links.new(tree.nodes[which].outputs[0], emission.inputs[0])


def shape(kind: str, outline, front: float, back: float, holes=()):
    """Extrude an (x, z) outline from depth `front` to `back`. Depth grows away from the viewer."""
    curve = bpy.data.curves.new(kind, "CURVE")
    curve.dimensions, curve.fill_mode = "2D", "BOTH"
    curve.extrude = (back - front) / 2
    for ring in (outline, *holes):
        spline = curve.splines.new("POLY")
        spline.points.add(len(ring) - 1)
        for point, (x, z) in zip(spline.points, ring):
            point.co = (x, z, 0, 1)
        spline.use_cyclic_u = True
    made = bpy.data.objects.new(kind, curve)
    made.rotation_euler = (math.pi / 2, 0, 0)
    made.location.y = (front + back) / 2
    curve.materials.append(bpy.data.materials[kind])
    bpy.context.scene.collection.objects.link(made)


def rect(x0, x1, z0, z1):
    return [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]


def arch(x0, x1, z0, z1, rise):
    """Rectangle with a curved top. rise = half the width gives a round arch."""
    if rise <= 0:
        return rect(x0, x1, z0, z1)
    half = (x1 - x0) / 2
    radius = (half * half + rise * rise) / (2 * rise)
    reach = math.asin(min(1, half / radius)) if rise < half else math.pi / 2
    middle, centre = (x0 + x1) / 2, z1 - radius
    top = [(middle + radius * math.sin(a), centre + radius * math.cos(a)) for a in (reach - 2 * reach * i / 24 for i in range(25))]
    return [(x0, z0), (x1, z0), *top]


def box(kind, x0, x1, z0, z1, front, back):
    shape(kind, rect(x0, x1, z0, z1), front, back)


def wall(*holes):
    """The wall itself, slightly larger than the view so its border shows no edge."""
    shape("wall", rect(-0.5, WIDTH + 0.5, -0.5, HEIGHT + 0.5), 0, 0.5, holes)


def band(z0, z1, out, kind="stone"):
    box(kind, -0.5, WIDTH + 0.5, z0, z1, -out, 0.1)


def casement(x0, x1, z0, z1, rise=0, columns=2, rows=3, kind="paint", depth=0.2, curtains=True):
    """Glass, frame and glazing bars behind the wall plane."""
    opening = arch(x0, x1, z0, z1, rise)
    box("glass", x0 - 0.1, x1 + 0.1, z0 - 0.1, z1 + 0.1, depth + 0.06, depth + 0.09)
    if curtains:
        wide = (x1 - x0) * 0.2
        for a, b in ((x0, x0 + wide), (x1 - wide, x1)):
            box("curtain", a, b, z0, z1, depth + 0.055, depth + 0.07)
    edge = 0.055
    inner = arch(x0 + edge, x1 - edge, z0 + edge, z1 - edge, max(rise - edge * 0.3, 0))
    shape(kind, opening, depth, depth + 0.1, [inner])
    for i in range(1, columns):
        x = x0 + (x1 - x0) * i / columns
        thick = 0.05 if columns == 2 or i * 2 == columns else 0.016
        box(kind, x - thick, x + thick, z0, z1 - rise * 0.05, depth + 0.005, depth + 0.1)
    for i in range(1, rows):
        z = z0 + (z1 - z0) * i / rows
        box(kind, x0, x1, z - 0.017, z + 0.017, depth + 0.02, depth + 0.1)


def surround(x0, x1, z0, z1, rise, wide, out=0.05, keystone=True, kind="stone"):
    """Stone frame around an opening."""
    shape(kind, arch(x0 - wide, x1 + wide, z0, z1 + wide, rise), -out, 0.18, [arch(x0, x1, z0 - 0.01, z1, rise)])
    if keystone:
        middle = (x0 + x1) / 2
        shape(kind, [(middle - 0.11, z1 - 0.04), (middle + 0.11, z1 - 0.04), (middle + 0.17, z1 + wide + 0.09), (middle - 0.17, z1 + wide + 0.09)], -out - 0.06, 0.1)


def railing(x0, x1, z0, z1, front, step=0.115):
    """Wrought iron with a row of rings."""
    for z in (z0 + 0.05, z1 - 0.2, z1):
        box("iron", x0, x1, z - 0.016, z + 0.016, front, front + 0.03)
    count = round((x1 - x0) / step)
    for i in range(count + 1):
        x = x0 + (x1 - x0) * i / count
        box("iron", x - 0.009, x + 0.009, z0, z1, front, front + 0.02)
        if i < count:
            middle, height = x + (x1 - x0) / count / 2, z1 - 0.1
            ring = [(middle + 0.05 * math.cos(a), height + 0.07 * math.sin(a)) for a in (i * math.tau / 14 for i in range(14))]
            hole = [(middle + 0.036 * math.cos(a), height + 0.055 * math.sin(a)) for a in (i * math.tau / 14 for i in range(14))]
            shape("iron", ring, front, front + 0.02, [hole])


def shutter(x0, x1, z0, z1):
    edge = 0.05
    shape("accent", rect(x0, x1, z0, z1), -0.045, 0, [rect(x0 + edge, x1 - edge, z0 + edge, z1 - edge)])
    slats = round((z1 - z0) / 0.07)
    for i in range(slats):
        z = z0 + (z1 - z0) * i / slats
        box("accent", x0 + edge, x1 - edge, z + 0.012, z + 0.058, -0.03, 0)


def panels(x0, x1, z0, z1, rows, front):
    """A panelled door leaf."""
    box("accent", x0, x1, z0, z1, front, front + 0.06)
    tall = (z1 - z0) / rows
    for i in range(rows):
        outer = rect(x0 + 0.09, x1 - 0.09, z0 + i * tall + 0.07, z0 + (i + 1) * tall - 0.07)
        inner = rect(x0 + 0.13, x1 - 0.13, z0 + i * tall + 0.11, z0 + (i + 1) * tall - 0.11)
        shape("accent", outer, front - 0.03, front, [inner])


def noble_balcony():
    x0, x1, z0, z1 = MIDDLE - 0.56, MIDDLE + 0.56, 0.16, 2.62
    wall(arch(x0, x1, z0, z1, 0.14))
    casement(x0, x1, z0, z1, 0.14, rows=5)
    surround(x0, x1, z0, z1, 0.14, 0.2)
    band(0, 0.13, 0.06)
    box("stone", MIDDLE - 1.0, MIDDLE + 1.0, 0.02, 0.16, -0.42, 0.1)
    for x in (MIDDLE - 0.8, MIDDLE + 0.8):
        box("stone", x - 0.09, x + 0.09, -0.3, 0.02, -0.3, 0.1)
    railing(MIDDLE - 0.97, MIDDLE + 0.97, 0.16, 1.12, -0.4)


def noble_window():
    x0, x1, z0, z1 = MIDDLE - 0.54, MIDDLE + 0.54, 0.4, 2.55
    wall(arch(x0, x1, z0, z1, 0.13))
    casement(x0, x1, z0, z1, 0.13, rows=4)
    surround(x0, x1, z0, z1, 0.13, 0.18)
    band(0, 0.13, 0.06)
    box("stone", x0 - 0.2, x1 + 0.2, z0 - 0.09, z0, -0.1, 0.18)
    railing(x0, x1, z0, z0 + 0.55, 0.03)


def shuttered_window():
    x0, x1, z0, z1 = MIDDLE - 0.5, MIDDLE + 0.5, 0.7, 2.55
    wall(rect(x0, x1, z0, z1))
    casement(x0, x1, z0, z1, rows=3)
    surround(x0, x1, z0, z1, 0, 0.12, 0.02, keystone=False)
    box("stone", x0 - 0.16, x1 + 0.16, z0 - 0.09, z0, -0.08, 0.18)
    shutter(x0 - 0.6, x0 - 0.07, z0, z1)
    shutter(x1 + 0.07, x1 + 0.6, z0, z1)


def attic_window():
    x0, x1, z0, z1 = MIDDLE - 0.46, MIDDLE + 0.46, 0.75, 2.1
    wall(arch(x0, x1, z0, z1, 0.08))
    casement(x0, x1, z0, z1, 0.08, rows=2)
    surround(x0, x1, z0, z1, 0.08, 0.13, 0.03, keystone=False)
    box("stone", x0 - 0.15, x1 + 0.15, z0 - 0.08, z0, -0.07, 0.18)
    band(HEIGHT - 0.42, HEIGHT - 0.3, 0.06)
    band(HEIGHT - 0.3, HEIGHT, 0.16)


def arcade():
    x0, x1, z1 = MIDDLE - 1.0, MIDDLE + 1.0, 2.85
    shape("stone", rect(-0.5, WIDTH + 0.5, -0.5, HEIGHT + 0.5), 0, 0.5, [arch(x0, x1, -0.6, z1, 1.0)])
    surround(x0, x1, -0.4, z1, 1.0, 0.16, 0.04)
    casement(x0, x1, 0.35, z1, 1.0, columns=2, rows=1, kind="accent", depth=0.3, curtains=False)
    box("accent", x0, x1, -0.2, 0.42, 0.26, 0.4)
    box("accent", x0, x1, 1.98, 2.1, 0.24, 0.4)
    band(HEIGHT - 0.13, HEIGHT, 0.08)


def shop():
    wall(rect(0.1, WIDTH - 0.1, -0.6, 2.45))
    casement(0.1, 2.0, 0.4, 2.45, columns=1, rows=1, kind="accent", depth=0.12, curtains=False)
    casement(2.0, WIDTH - 0.1, 0.0, 2.45, columns=1, rows=1, kind="accent", depth=0.16, curtains=False)
    box("accent", 0.1, 2.0, -0.2, 0.42, 0.06, 0.3)
    box("accent", -0.5, WIDTH + 0.5, 2.45, 3.0, -0.1, 0.1)
    box("accent", -0.5, WIDTH + 0.5, 2.98, 3.06, -0.16, 0.1)
    box("accent", 0.0, 0.12, -0.2, 2.45, -0.04, 0.1)
    box("accent", WIDTH - 0.12, WIDTH, -0.2, 2.45, -0.04, 0.1)
    box("iron", 2.12, 2.15, 0.9, 1.4, 0.1, 0.2)


def carriage_door():
    x0, x1, z1 = MIDDLE - 0.95, MIDDLE + 0.95, 2.85
    wall(arch(x0, x1, -0.6, z1, 0.5))
    surround(x0, x1, -0.4, z1, 0.5, 0.24, 0.07)
    shape("accent", arch(x0, x1, 2.1, z1, 0.5), 0.28, 0.4)
    casement(x0 + 0.2, x1 - 0.2, 2.2, z1 - 0.12, 0.36, columns=4, rows=1, kind="accent", depth=0.24, curtains=False)
    panels(x0, MIDDLE - 0.01, -0.02, 2.1, 3, 0.28)
    panels(MIDDLE + 0.01, x1, -0.02, 2.1, 3, 0.28)
    band(HEIGHT - 0.13, HEIGHT, 0.08)


def house_window():
    x0, x1, z0, z1 = MIDDLE - 0.65, MIDDLE + 0.65, 0.9, 2.3
    wall(rect(x0, x1, z0, z1))
    casement(x0, x1, z0, z1 - 0.16, rows=1)
    box("paint", x0, x1, z1 - 0.18, z1, 0.08, 0.3)
    box("concrete", x0 - 0.08, x1 + 0.08, z0 - 0.07, z0, -0.06, 0.18)


def house_door():
    x0, x1, z1 = MIDDLE - 0.5, MIDDLE + 0.5, 2.35
    wall(rect(x0, x1, -0.6, z1))
    surround(x0, x1, -0.4, z1, 0, 0.14, 0.03, keystone=False)
    panels(x0, x1, 0.02, 2.0, 3, 0.16)
    casement(x0, x1, 2.0, z1, columns=1, rows=1, kind="accent", depth=0.14, curtains=False)
    box("concrete", x0 - 0.2, x1 + 0.2, -0.2, 0.04, -0.3, 0.1)


def garage():
    x0, x1, z1 = 0.2, WIDTH - 0.2, 2.2
    wall(rect(x0, x1, -0.6, z1))
    for i in range(9):
        box("accent", x0, x1, i * 0.245, i * 0.245 + 0.225, 0.14, 0.3)
    box("dark", x0, x1, -0.1, z1, 0.17, 0.3)


def loggia():
    wall(rect(0.2, WIDTH - 0.2, 0.12, 2.5))
    casement(0.2, WIDTH - 0.2, 0.12, 2.5, columns=2, rows=1, kind="metal", depth=0.35)
    box("concrete", 0.05, WIDTH - 0.05, 0, 0.14, -0.5, 0.1)
    box("panel", 0.08, WIDTH - 0.08, 0.2, 1.1, -0.47, -0.45)
    box("metal", 0.05, WIDTH - 0.05, 1.1, 1.15, -0.5, -0.43)
    for x in (0.07, MIDDLE, WIDTH - 0.07):
        box("metal", x - 0.02, x + 0.02, 0.1, 1.12, -0.5, -0.45)


def modern_window():
    x0, x1, z0, z1 = MIDDLE - 0.8, MIDDLE + 0.8, 0.95, 2.35
    wall(rect(x0, x1, z0, z1))
    casement(x0, x1, z0, z1, rows=1, kind="metal", depth=0.14)
    box("metal", x0 - 0.05, x1 + 0.05, z0 - 0.04, z0, -0.05, 0.18)


def curtain_wall():
    box("panel", -0.5, WIDTH + 0.5, -0.5, 0.85, 0.06, 0.3)
    box("glass", -0.5, WIDTH + 0.5, 0.85, HEIGHT + 0.5, 0.08, 0.3)
    for x in (0, WIDTH / 2, WIDTH):
        box("metal", x - 0.035, x + 0.035, -0.5, HEIGHT + 0.5, -0.04, 0.2)
    for z in (0, 0.85, HEIGHT):
        box("metal", -0.5, WIDTH + 0.5, z - 0.035, z + 0.035, 0, 0.2)


def lobby():
    box("glass", -0.5, WIDTH + 0.5, -0.5, 2.7, 0.3, 0.4)
    box("concrete", -0.5, WIDTH + 0.5, 2.7, HEIGHT + 0.5, -0.02, 0.3)
    box("concrete", -0.17, 0.17, -0.5, 2.7, -0.02, 0.5)
    box("concrete", WIDTH - 0.17, WIDTH + 0.17, -0.5, 2.7, -0.02, 0.5)
    for x in (WIDTH / 3, WIDTH * 2 / 3):
        box("metal", x - 0.03, x + 0.03, -0.5, 2.7, 0.24, 0.4)
    box("metal", 0, WIDTH, 2.15, 2.22, 0.24, 0.4)


def lancet():
    """Church window. Drawn squashed: the game stretches it over the whole wall."""
    def pointed(x0, x1, z0, z1, spring):
        half, middle = (x1 - x0) / 2, (x0 + x1) / 2
        side = [(x1 - half * (1 - math.cos(t)) * 1.0, spring + (z1 - spring) * math.sin(t)) for t in (i * math.pi / 28 for i in range(15))]
        return [(x0, z0), (x1, z0), *side, *[(2 * middle - x, z) for x, z in reversed(side[:-1])]]
    outer = pointed(MIDDLE - 0.62, MIDDLE + 0.62, 0.55, 2.75, 1.95)
    wall(outer)
    shape("stone", pointed(MIDDLE - 0.78, MIDDLE + 0.78, 0.48, 2.87, 1.95), -0.06, 0.1, [outer])
    box("glass", MIDDLE - 0.8, MIDDLE + 0.8, 0.4, 2.9, 0.3, 0.33)
    lights = [pointed(MIDDLE + a, MIDDLE + a + 0.5, 0.6, 2.12, 1.75) for a in (-0.55, 0.05)]
    ring = [(MIDDLE + 0.21 * math.cos(a), 2.3 + 0.13 * math.sin(a)) for a in (i * math.tau / 20 for i in range(20))]
    shape("stone", outer, 0.16, 0.3, [*lights, ring])


def dormer():
    """Fills the whole front of a dormer."""
    x0, x1, z0, z1 = 0.45, WIDTH - 0.45, 0.35, 2.55
    shape("paint", rect(-0.5, WIDTH + 0.5, -0.5, HEIGHT + 0.5), 0, 0.5, [arch(x0, x1, z0, z1, 0.25)])
    casement(x0, x1, z0, z1, 0.25, rows=3)
    surround(x0, x1, z0, z1, 0.25, 0.16, 0.05, keystone=False)
    band(2.95, HEIGHT + 0.2, 0.12)


# The order is the layer number used by pipeline/buildings.py and game/src/material.ts.
MODULES = [noble_balcony, noble_window, shuttered_window, attic_window, arcade, shop, carriage_door, house_window,
           house_door, garage, loggia, modern_window, curtain_wall, lobby, lancet, dormer]


def main():
    wanted = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    OUTPUT.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples, scene.cycles.use_denoising = 32, False
    scene.render.resolution_x, scene.render.resolution_y = 448, 512
    scene.view_settings.view_transform = "Raw"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.world = bpy.data.worlds.new("none")
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    camera.data.type, camera.data.ortho_scale = "ORTHO", HEIGHT
    camera.location, camera.rotation_euler = (MIDDLE, -10, HEIGHT / 2), (math.pi / 2, 0, 0)
    scene.collection.objects.link(camera)
    scene.camera = camera

    for number, module in enumerate(MODULES):
        if wanted and module.__name__ not in wanted:
            continue
        for thing in list(bpy.data.objects):
            if thing != camera:
                bpy.data.objects.remove(thing)
        for made in list(bpy.data.materials):
            bpy.data.materials.remove(made)
        for name in MATERIALS:
            material(name)
        module()
        for which in ("colour", "normal", "data"):
            show(which)
            scene.render.filepath = str(OUTPUT / f"{number:02}_{which}.png")
            bpy.ops.render.render(write_still=True)


main()
