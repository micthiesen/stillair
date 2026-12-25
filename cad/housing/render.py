# /// script
# requires-python = "==3.13.*"
# dependencies = ["bpy>=5", "numpy"]
# ///
"""Pictures of the built housing on the fan (Blender). Run build.py first.

    python view_data.py MESH.npz [--section]
    uv run render.py MESH.npz OUT.png --view bed|close|exploded|open|bare|section

view_data.py assembles the same meshes build.py checks.
"""

import argparse
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

HERE = Path(__file__).resolve().parent

COLORS = {  # sRGB hex, roughness, metallic
    "housing": ("E9E5DC", 0.62, 0), "blade": ("F1EEE6", 0.7, 0), "bracket": ("B9C4CC", 0.6, 0), "latch": ("DAD5CB", 0.6, 0),
    "steel": ("A9ADB0", 0.35, 1), "alu": ("C9CDD0", 0.4, 1), "motor": ("2B2E31", 0.5, 0.2), "pcb": ("1F6B4A", 0.5, 0),
    "hall": ("D98324", 0.6, 0), "cable": ("D8D5CE", 0.6, 0), "ceiling": ("DEDBD4", 0.9, 0), "damping": ("4A4D52", 0.8, 0),
}
KIND = {
    "panel": "housing", "bowl": "housing", "bracket": "bracket", "leg": "latch", "latch": "latch", "hall_mount": "hall", "hall_slide": "hall",
    "ceiling plate": "steel", "standoffs": "alu", "standoff screws": "steel", "motor carrier": "alu", "spindle": "steel", "catcher and nut": "steel",
    "motor base": "damping", "motor shell": "damping", "controller": "pcb", "cable clips": "steel", "cable": "cable", "tether": None,
    "Hall board": "pcb", "Hall screws": "steel", "hub": "alu", "blade bolts": "steel", "blades": "blade",
}


def kind(name):
    for k in (name, name.rsplit("_", 1)[0]):
        if k in KIND:
            return KIND[k]
    raise KeyError(name)


def srgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1]


def material(name):
    m = bpy.data.materials.get(name)
    if m:
        return m
    h, rough, metal = COLORS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = srgb(h)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m


def add(name, v, t, mat, angle=30):
    me = bpy.data.meshes.new(name)
    me.from_pydata(v.tolist(), [], t.tolist())
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    me.materials.append(material(mat))
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(angle))
    o.select_set(False)
    return o


def light(loc, size, power, target=(0, 0, -100), color=(1, 1, 1)):
    d = bpy.data.lights.new("a", "AREA")
    d.energy, d.size, d.color = power, size, color
    o = bpy.data.objects.new("a", d)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(o)


def camera(loc, target, lens, up="Y"):
    d = bpy.data.cameras.new("c")
    d.lens, d.clip_end = lens, 1e5
    o = bpy.data.objects.new("c", d)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", up).to_euler()
    bpy.context.collection.objects.link(o)
    bpy.context.scene.camera = o


def explode(name, i=1.0):
    if name.startswith("panel"):
        a = {"A": 330, "B": 90, "C": 210}[name[-1]]
        return Vector((135 * math.cos(math.radians(a)), 135 * math.sin(math.radians(a)), 0)) * i
    if name == "bowl":
        return Vector((0, 0, -150)) * i
    if name.startswith("latch"):
        return Vector((0, 0, -215)) * i
    return Vector((0, 0, 0))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mesh_npz")
    ap.add_argument("out")
    ap.add_argument("--view", default="bed")
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--size", default="1200x900")
    a = ap.parse_args(sys.argv[1:])
    data = np.load(a.mesh_npz)
    names = sorted(k[2:] for k in data.files if k.startswith("v:"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    for n in names:
        k = kind(n)
        if k is None:
            continue
        o = add(n, data["v:" + n], data["t:" + n], k)
        if a.view == "exploded":
            o.location = explode(n)
        if a.view == "open" and n in ("panel_A",):
            o.hide_render = True
        if a.view == "bare" and n.split("_")[0] in ("panel", "bowl", "latch"):
            o.hide_render = True
    # room
    gap = float(data["g:"][0]) if "g:" in data.files else 2.5
    if a.view != "section":
        s = 20000.0
        add("ceiling", np.array([[-s, -s, gap], [s, -s, gap], [s, s, gap], [-s, s, gap]]), np.array([[0, 2, 1], [0, 3, 2]]), "ceiling")
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.80, 0.86, 0.95, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.22
    # window light from one side, dim fill from the other
    light((-3000, 700, -900), 900, 3.4e8, color=(1, 0.96, 0.9))
    light((2400, -1500, -1700), 2000, 1.4e7, color=(0.85, 0.92, 1))
    v = a.view
    if v == "bed":  # eye about 1.7 m under the ceiling, 0.75 m to one side
        camera((420, -760, -1700), (0, 0, -105), 62)
    elif v == "close":
        camera((330, -620, -560), (0, 0, -92), 70)
    elif v in ("exploded",):
        camera((-560, -1330, -760), (20, 0, -140), 62)
    elif v in ("open", "bare"):
        camera((520, -420, -430), (0, 0, -80), 62)
    elif v == "section":
        camera((1150, 40, -70), (0, 0, -78), 118, "Y")
    sc.render.engine = "CYCLES"
    try:
        pr = bpy.context.preferences.addons["cycles"].preferences
        pr.compute_device_type = "METAL"
        pr.get_devices()
        for d in pr.devices:
            d.use = d.type == "METAL"
        sc.cycles.device = "GPU"
    except Exception as e:  # no Metal: the CPU gives the same picture, slower
        print("CPU render:", e)
    sc.cycles.samples = a.samples
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = "AgX"
    sc.render.resolution_x, sc.render.resolution_y = map(int, a.size.split("x"))
    sc.render.filepath = str(Path(a.out).resolve())
    sc.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
