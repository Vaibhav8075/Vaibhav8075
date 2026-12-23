"""Model and render the profile header: an Indian street after rain, and the same street as a class map.

Runs inside Blender (Cycles). The street, the houses, the trees and the name are built from code, in
metres. The surfaces, the skies and the power poles are CC0 scans from polyhaven.com, expected in SCANS
(textures/<name>, hdri, models/<name>). The people, the vehicles and the bull are models by the artists
named in CREDITS.md, prepared by scripts/street_models.py.

    blender -b -P scripts/street3d.py -- --mode day            # one still
    blender -b -P scripts/street3d.py -- --mode night --frames 150
    blender -b -P scripts/street3d.py -- --mode class --frames 150

Modes "day" and "night" are lit renders. Mode "class" paints every object in the flat colour of
its class in the road segmentation project (config.py there), from the same camera, so the two
line up pixel for pixel. scripts/compose_street.py joins them into the animated header.

The mapping follows that project: riders are pedestrians, auto-rickshaws are vehicles, and
animals, poles, trees and buildings are background. The one liberty is the name, which would be
background too; it wears the traffic-sign colour so that it stays readable.
"""
import argparse
import glob
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from skyline import ROOT, linear, use_gpu  # noqa: E402

CLASSES = {"road": "#804080", "vehicle": "#00008e", "person": "#dc143c",
           "sidewalk": "#f423e8", "sign": "#dcdc00", "background": "#464646"}
FONT = "C:/Windows/Fonts/bahnschrift.ttf"
BOLD = os.path.join(ROOT, "build", "bahnschrift-bold.ttf")   # written by compose_street.py --font
LOOP = 42.0            # metres a vehicle covers in one loop; wider than the view, so it wraps unseen
SCANS = "C:/datasets/polyhaven"
VIEW_W = 23.6          # metres across the frame, measured at the name
EYE = Vector((0, -21.8, 3.8))
NAME_Y = 3.7
MODE = "day"
rng = random.Random(7)


# --- Materials ---------------------------------------------------------------

_mats = {}


class Nodes:
    """Small helper around a material's node tree."""

    def __init__(self, name):
        self.material = bpy.data.materials.new(name)
        if self.material.node_tree is None:
            self.material.use_nodes = True
        self.tree = self.material.node_tree
        self.bsdf = self.tree.nodes["Principled BSDF"]

    def new(self, kind, **props):
        node = self.tree.nodes.new("ShaderNode" + kind)
        for key, value in props.items():
            setattr(node, key, value)
        return node

    def plug(self, value, socket):
        if hasattr(value, "is_output"):
            self.tree.links.new(value, socket)
        else:
            socket.default_value = value

    def set(self, name, value):
        self.plug(value, self.bsdf.inputs[name])

    def coords(self, scale=(1, 1, 1)):
        node = self.new("Mapping")
        node.inputs["Scale"].default_value = scale if hasattr(scale, "__len__") else (scale,) * 3
        self.plug(self.new("TexCoord").outputs["Object"], node.inputs["Vector"])
        return node.outputs[0]

    def axis(self, name):
        node = self.new("SeparateXYZ")
        self.plug(self.new("TexCoord").outputs["Object"], node.inputs[0])
        return node.outputs[name]

    def noise(self, scale=1.0, stretch=(1, 1, 1), detail=6, lo=0.35, hi=0.65, a=0.0, b=1.0, distortion=0.0):
        """Noise whose values between lo and hi are spread over a to b."""
        node = self.new("TexNoise")
        node.inputs["Scale"].default_value, node.inputs["Detail"].default_value = scale, detail
        node.inputs["Distortion"].default_value = distortion
        self.plug(self.coords(stretch), node.inputs["Vector"])
        return self.ramp(node.outputs[0], lo, hi, a, b)

    def ramp(self, value, lo, hi, a=0.0, b=1.0):
        node = self.new("MapRange", interpolation_type="SMOOTHSTEP")
        for i, v in enumerate((value, lo, hi, a, b)):
            self.plug(v, node.inputs[i])
        return node.outputs[0]

    def math(self, op, x, y=0.0):
        node = self.new("Math", operation=op)
        self.plug(x, node.inputs[0])
        self.plug(y, node.inputs[1])
        return node.outputs[0]

    def mix(self, factor, a, b, blend="MIX"):
        node = self.new("Mix", data_type="RGBA", blend_type=blend)
        self.plug(factor, node.inputs[0])
        self.plug(a, node.inputs[6])
        self.plug(b, node.inputs[7])
        return node.outputs[2]

    def image(self, path, size, data=True):
        """A scan projected from all sides; size is how many metres one tile covers."""
        node = self.new("TexImage", projection="BOX", projection_blend=0.25)
        node.image = bpy.data.images.load(path, check_existing=True)
        if data:
            node.image.colorspace_settings.name = "Non-Color"
        self.plug(self.coords(1 / size), node.inputs["Vector"])
        return node.outputs[0]

    def bump(self, height, strength, distance=0.01, normal=None):
        node = self.new("Bump")
        self.plug(strength, node.inputs["Strength"])
        node.inputs["Distance"].default_value = distance
        self.plug(height, node.inputs["Height"])
        if normal:
            self.plug(normal, node.inputs["Normal"])
        return node.outputs[0]


def mat(color, rough=0.5, metal=0.0, glow=0.0, coat=0.0, bump=0.0, transmission=0.0):
    """An everyday surface: paint, cloth, rubber, steel. Nothing is perfectly clean or even."""
    key = (color, rough, metal, glow, coat, bump, transmission)
    if key in _mats:
        return _mats[key]
    n = Nodes(color)
    _mats[key] = n.material
    base = linear(color)
    n.set("Metallic", metal)
    n.set("Transmission Weight", transmission)
    if glow:
        n.set("Base Color", base)
        n.set("Emission Color", base)
        n.set("Emission Strength", glow)
        return n.material
    if transmission or rough <= 0.1:       # glass
        n.set("Base Color", base)
        n.set("Roughness", n.noise(2.5, a=0.015, b=0.09))
        n.set("Coat Weight", coat)
        return n.material
    shade = n.mix(n.noise(5, a=0.0, b=0.28), base, (*(c * 0.55 for c in base[:3]), 1))
    if coat or metal:
        # Road dirt: heavy near the ground, thin and patchy above.
        low = n.math("MULTIPLY", n.ramp(n.axis("Z"), 0.95, 0.2), n.noise(3.5, detail=9, lo=0.3, hi=0.7))
        film = n.noise(1.6, (1, 1, 0.35), detail=9, lo=0.45, hi=0.8, b=0.22)
        dirt = n.math("MINIMUM", n.math("ADD", n.math("MULTIPLY", low, 0.5), film), 0.7)
        shade = n.mix(dirt, shade, linear("#6b5a47"))
        n.set("Roughness", n.math("ADD", n.math("MULTIPLY", dirt, 0.45), n.noise(8, a=rough * 0.75, b=rough * 1.2)))
        n.set("Coat Weight", n.math("MULTIPLY", n.math("SUBTRACT", 1.0, dirt), coat))
        n.set("Coat Roughness", 0.06)
        n.set("Normal", n.bump(n.noise(2.2, detail=2), 0.12, 0.01))   # panels are never quite flat
    else:
        n.set("Roughness", n.noise(6, a=rough * 0.85, b=min(1.0, rough * 1.1)))
        if rough >= 0.75:                  # cloth: folds and weave
            folds = n.bump(n.noise(7, (1.4, 1.4, 0.35), detail=4, distortion=0.8), 0.9, 0.03)
            n.set("Normal", n.bump(n.noise(60, detail=2), 0.25, 0.004, folds))
            n.set("Sheen Weight", 0.15)
    n.set("Base Color", shade)
    return n.material


def scan(name, size, tint=None, streaks=0.0, wet=0.0, strength=0.8, damp=0.0):
    """A scanned surface. tint repaints it but keeps its stains; streaks adds rain marks running down."""
    key = (name, size, tint, streaks, wet, strength, damp)
    if key in _mats:
        return _mats[key]
    n = Nodes(name)
    _mats[key] = n.material
    folder = f"{SCANS}/textures/{name}/"
    color = n.image(folder + "diffuse.jpg", size, data=False)
    if tint:
        grey = n.new("RGBToBW")
        n.plug(color, grey.inputs[0])
        color = n.mix(1.0, linear(tint), n.ramp(grey.outputs[0], 0.0, 0.62, 0.12, 1.25), "MULTIPLY")
    color = n.mix(n.noise(0.35, detail=8, b=0.45), color, (0.35, 0.32, 0.28, 1), "MULTIPLY")
    if streaks:
        runs = n.math("MULTIPLY", n.noise(2.4, (1, 1, 0.09), detail=9, lo=0.45, hi=0.72), n.noise(0.5, detail=3))
        color = n.mix(n.math("MULTIPLY", runs, streaks), color, linear("#1d1a17"))
    if damp:                                # rising damp and splashes at the foot of a wall
        color = n.mix(n.math("MULTIPLY", n.ramp(n.axis("Z"), damp, 0.0), 0.7), color, linear("#2a251f"))
    rough = n.image(folder + "rough.jpg", size)
    if wet:
        color = n.mix(wet * 0.55, color, (0.25, 0.25, 0.26, 1), "MULTIPLY")
        rough = n.math("MULTIPLY", rough, n.noise(1.3, detail=5, a=1 - wet, b=1 - wet * 0.35))
    n.set("Base Color", color)
    n.set("Roughness", rough)
    n.set("Normal", n.bump(n.image(folder + "displacement.jpg", size), strength, 0.02))
    return n.material


def wet_road():
    """Asphalt with puddles: a mirror where water stands, a dull sheen where it has drained."""
    n = Nodes("wet road")
    folder = f"{SCANS}/textures/asphalt_02/"
    puddle = n.math("MAXIMUM", n.noise(0.42, (0.55, 1.3, 1), detail=7, lo=0.50, hi=0.60, distortion=0.35),
                    n.math("MULTIPLY", n.ramp(n.axis("Y"), 0.1, 0.9), 0.9))          # water collects along the kerb
    color = n.mix(1.0, n.image(folder + "diffuse.jpg", 3.0, data=False), (0.30, 0.30, 0.32, 1), "MULTIPLY")
    color = n.mix(n.noise(0.8, (0.25, 1.6, 1), detail=6, b=0.5), color, (0.012, 0.012, 0.014, 1))
    line = None
    y, x = n.axis("Y"), n.axis("X")
    # Worn lane paint: a dashed centre line and two edge lines.
    for centre, dashed in ((-3.5, True), (-7.62, False), (0.62, False)):
        band = n.ramp(n.math("ABSOLUTE", n.math("SUBTRACT", y, centre)), 0.055, 0.047)
        if dashed:
            band = n.math("MULTIPLY", band, n.math("LESS_THAN", n.math("PINGPONG", x, 1.5), 0.85))
        line = band if line is None else n.math("MAXIMUM", line, band)
    line = n.math("MULTIPLY", line, n.noise(6, detail=10, lo=0.36, hi=0.5, a=0.15, b=0.9))
    color = n.mix(line, color, linear("#b9b4a4"))
    rough = n.math("MULTIPLY", n.image(folder + "rough.jpg", 3.0), n.noise(0.9, (0.3, 1.4, 1), a=0.34, b=0.62))
    keep = n.math("SUBTRACT", 1.0, puddle)
    n.set("Base Color", n.mix(n.math("MULTIPLY", puddle, 0.6), color, (0.006, 0.006, 0.007, 1)))
    n.set("Roughness", n.math("ADD", n.math("MULTIPLY", rough, keep), 0.025))
    n.set("Coat Weight", n.math("ADD", n.math("MULTIPLY", puddle, 0.6), 0.25))
    n.set("Coat Roughness", 0.05)
    grain = n.bump(n.image(folder + "displacement.jpg", 3.0), n.math("MULTIPLY", keep, 0.7), 0.012)
    n.set("Normal", n.bump(n.noise(3.0, (0.6, 1, 1), detail=2), 0.035, 0.02, grain))
    return n.material


def leaf_mat(color):
    key = ("leaf", color)
    if key not in _mats:
        n = Nodes(color)
        n.set("Base Color", n.mix(n.noise(2.5, b=0.7), linear(color), linear("#6f7a2c")))
        n.set("Roughness", 0.62)
        n.set("Specular IOR Level", 0.25)
        n.set("Transmission Weight", 0.10)
        _mats[key] = n.material
    return _mats[key]


def window_glow(color, strength):
    """A lit room behind curtains: uneven, brighter near the lamp."""
    n = Nodes("room")
    folds = n.noise(9, (1, 1, 0.05), detail=3, a=0.45, b=1.0)
    room = n.noise(1.1, detail=2, a=0.35, b=1.15)
    n.set("Base Color", (0.02, 0.02, 0.02, 1))
    n.set("Roughness", 0.08)
    n.set("Emission Color", linear(color))
    n.set("Emission Strength", n.math("MULTIPLY", n.math("MULTIPLY", folds, room), strength))
    return n.material


def flat(cls):
    """Unlit class colour."""
    if cls not in _mats:
        m = bpy.data.materials.new(cls)
        if m.node_tree is None:
            m.use_nodes = True
        nodes, links = m.node_tree.nodes, m.node_tree.links
        nodes.clear()
        e, out = nodes.new("ShaderNodeEmission"), nodes.new("ShaderNodeOutputMaterial")
        e.inputs["Color"].default_value = linear(CLASSES[cls])
        links.new(e.outputs[0], out.inputs["Surface"])
        _mats[cls] = m
    return _mats[cls]


def lit(on, off, glow=6.0, rough=0.3):
    """A lamp or window: glowing at night, plain by day."""
    return mat(on, rough, glow=glow) if MODE == "night" else mat(off, rough)


# --- Geometry helpers ---------------------------------------------------------

class Part:
    """Collects shapes for one group (vehicle, person...) of one class under one parent."""

    def __init__(self, name, cls, location=(0, 0, 0), heading=0.0):
        self.cls = cls
        self.root = bpy.data.objects.new(name, None)
        self.root.location = location
        self.root.rotation_euler = (0, 0, heading)
        bpy.context.scene.collection.objects.link(self.root)

    def add(self, bm, material, bevel=0.0, smooth=False, cls=None, segments=3):
        mesh = bpy.data.meshes.new("m")
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(flat(cls or self.cls) if MODE == "class" else material)
        if smooth or bevel:
            mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
        obj = bpy.data.objects.new("m", mesh)
        obj.parent = self.root
        bpy.context.scene.collection.objects.link(obj)
        if bevel:
            mod = obj.modifiers.new("bevel", "BEVEL")
            mod.width, mod.segments, mod.limit_method = bevel, segments, "ANGLE"
            mod.angle_limit = math.radians(28)
            mod.harden_normals = True
        return obj

    def prism(self, pts, y0, y1, material, bevel=0.03, plan=None, **kw):
        """Side profile in (x, z), extruded from y0 to y1. plan(x, z) narrows it, for noses and cabins."""
        bm = bmesh.new()
        k = plan or (lambda x, z: 1.0)
        a = [bm.verts.new((x, y0 * k(x, z), z)) for x, z in pts]
        b = [bm.verts.new((x, y1 * k(x, z), z)) for x, z in pts]
        bm.faces.new(a)
        bm.faces.new(b[::-1])
        for i in range(len(pts)):
            j = (i + 1) % len(pts)
            bm.faces.new((a[i], b[i], b[j], a[j]))
        return self.add(bm, material, bevel, **kw)

    def box(self, x0, x1, y0, y1, z0, z1, material, bevel=0.02, **kw):
        return self.prism([(x0, z0), (x1, z0), (x1, z1), (x0, z1)], y0, y1, material, bevel, **kw)

    def tube(self, p, q, r, material, r2=None, sides=20, bevel=0.0, **kw):
        p, q = Vector(p), Vector(q)
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=sides, radius1=r, radius2=r if r2 is None else r2,
                              depth=(q - p).length)
        turn = (q - p).to_track_quat("Z", "Y").to_matrix().to_4x4()
        bm.transform(Matrix.Translation((p + q) / 2) @ turn)
        obj = self.add(bm, material, bevel, smooth=False, **kw)
        # Smooth sides, flat caps.
        for poly in obj.data.polygons:
            poly.use_smooth = len(poly.vertices) == 4
        return obj

    def ball(self, c, r, material, scale=(1, 1, 1), sub=3, **kw):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
        bm.transform(Matrix.Translation(c) @ Matrix.Diagonal((*scale, 1)))
        return self.add(bm, material, smooth=True, **kw)

    def foliage(self, c, r, material, leaves=3200):
        """A clump of leaves: small folded cards over a dark core."""
        self.ball(c, r * 0.62, mat("#0c160c", 0.95), sub=2)
        bm = bmesh.new()
        for _ in range(leaves):
            n = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized()
            centre = Vector(c) + n * r * rng.uniform(0.6, 1.3)
            tip = (n + Vector((rng.gauss(0, 0.6), rng.gauss(0, 0.6), rng.gauss(-0.1, 0.6)))).normalized()
            side = tip.cross(Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1)))).normalized()
            size = rng.uniform(0.045, 0.085)
            a, b = centre - tip * size, centre + tip * size
            bm.faces.new([bm.verts.new(v) for v in (a, centre + side * size * 0.5, b, centre - side * size * 0.5)])
        self.add(bm, material)

    def lamp(self, location, energy, color, target=None, size=0.15, spot=None):
        if MODE != "night":
            return
        data = bpy.data.lights.new("l", "SPOT" if spot else "POINT")
        data.energy, data.color, data.shadow_soft_size = energy, color, size
        if spot:
            data.spot_size, data.spot_blend = math.radians(spot), 1.0
        obj = bpy.data.objects.new("l", data)
        obj.location = location
        if target:
            obj.rotation_euler = (Vector(target) - Vector(location)).to_track_quat("-Z", "Y").to_euler()
        obj.parent = self.root
        bpy.context.scene.collection.objects.link(obj)


WARM, HEAD, TAIL = (1.0, 0.62, 0.28), (1.0, 0.86, 0.66), (1.0, 0.06, 0.03)


# --- People, vehicles and the bull -----------------------------------------------

READY = "C:/datasets/sketchfab/ready"     # written by scripts/street_models.py
_loaded = {}


def actor(name, file, cls, x, y, z=0.0, heading=0.0):
    """Place a prepared model. A second copy shares the first one's meshes."""
    p = Part(name, cls, (x, y, z), heading)
    if file not in _loaded:
        with bpy.data.libraries.load(f"{READY}/{file}.blend") as (there, here):
            here.objects = list(there.objects)
        objects = _loaded[file] = list(here.objects)
        if MODE == "class":
            for o in objects:
                if o.type == "MESH":
                    colour = flat(o.get("cls", cls))
                    for i in range(len(o.data.materials)):
                        o.data.materials[i] = colour
                    if not o.data.materials:
                        o.data.materials.append(colour)
    else:
        source = _loaded[file]
        twin = {o: o.copy() for o in source}
        for o, new in twin.items():
            new.parent = twin.get(o.parent)
        objects = list(twin.values())
    for o in objects:
        bpy.context.scene.collection.objects.link(o)
        if o.parent is None:
            o.parent = p.root
    p.wheels = [o for o in objects if "wheel" in o]
    return p


# Where each vehicle carries its headlamps and tail lamps: x, half spacing, z.
LAMPS = {"auto_green": ((1.05, 0.31, 0.80), (-1.32, 0.42, 0.60)), "auto_yellow": ((1.10, 0.0, 0.73), (-1.38, 0.45, 0.60)),
         "ambassador": ((2.00, 0.72, 0.85), (-2.12, 0.72, 0.85)), "taxi": ((1.98, 0.70, 0.85), (-2.05, 0.65, 0.95))}


def vehicle(file, y, phase, heading):
    v = actor(file, file, "vehicle", 0, y, 0, heading)
    if MODE == "night":
        (fx, fy, fz), (rx, ry, rz) = LAMPS[file]
        car = file in ("ambassador", "taxi")
        for s in (-1, 1) if fy else (0,):
            v.ball((fx, s * fy, fz), 0.075 if car else 0.06, lit("#ffe9bd", "#c9ced0", 30), scale=(0.35, 1, 1))
            v.lamp((fx + 0.12, s * fy, fz), 200 if fy else 300, HEAD, (fx + 6, s * fy, -0.1), 0.05, spot=60)
        for s in (-1, 1):
            v.ball((rx, s * ry, rz), 0.045, lit("#ff2a17", "#a5150c", 14), scale=(0.4, 1, 1))
        v.lamp((rx - 0.2, 0, rz), 6, TAIL)
        if not car:
            v.lamp((-0.35, 0, 1.45), 6, WARM, size=0.05)
    return v, phase


# --- Street -------------------------------------------------------------------

def ground():
    road = Part("road", "road")
    road.box(-40, 40, -8.0, 1.0, -0.4, 0.0, wet_road(), 0)
    earth = Part("earth", "background")
    earth.box(-40, 40, 5.6, 14.0, -0.3, 0.1, mat("#2c251c", 0.95), 0)
    walk = Part("walk", "sidewalk")
    paving = scan("concrete_pavement", 2.2, wet=0.75)
    for y0, y1 in ((1.0, 5.6), (-13.0, -8.0)):
        walk.box(-40, 40, y0, y1, -0.3, 0.155, paving, 0)
        # Black and yellow kerb stones, as on Indian city roads.
        edge = y0 if y0 > 0 else y1
        yellow, black = (scan("painted_concrete", 1.7, c, streaks=0.5, wet=0.4) for c in ("#c99a1a", "#232323"))
        for i in range(-22, 22):
            lo, hi = (edge, edge + 0.16) if y0 > 0 else (edge - 0.16, edge)
            tilt = rng.uniform(-0.008, 0.008)
            walk.box(i * 0.9 + 0.008, i * 0.9 + 0.892, lo + tilt, hi + tilt, -0.05, 0.175 + rng.uniform(-0.006, 0.006), yellow if i % 2 else black, 0.022)


def letters():
    plinth = Part("plinth", "background")
    plinth.box(-11.2, 11.2, 3.0, 4.5, 0.1, 1.74, scan("red_plaster_weathered", 2.0, streaks=0.9, wet=0.3, damp=0.9), 0.02)
    plinth.box(-11.32, 11.32, 2.90, 4.60, 1.72, 1.86, scan("plastered_wall_04", 3.0, streaks=0.7, wet=0.5), 0.015)
    curve = bpy.data.curves.new("name", "FONT")
    curve.body, curve.font = "Vaibhav Goel", bpy.data.fonts.load(BOLD)
    curve.extrude, curve.bevel_depth, curve.bevel_resolution = 0.10, 0.006, 3
    curve.align_x, curve.resolution_u = "CENTER", 24
    text = bpy.data.objects.new("name", curve)
    bpy.context.scene.collection.objects.link(text)
    bpy.context.view_layer.update()
    size = 20.6 / text.dimensions.x
    mesh = bpy.data.meshes.new_from_object(text.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(text)
    obj = bpy.data.objects.new("name", mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.scale, obj.rotation_euler, obj.location = (size, size, 1.5), (math.pi / 2, 0, 0), (0, NAME_Y, 1.88)
    mesh.materials.clear()
    if MODE == "class":
        mesh.materials.append(flat("sign"))
        for poly in mesh.polygons:
            poly.material_index = 0
        return
    # Built like a real sign: folded steel sides and an acrylic face, lit from inside at night.
    n = Nodes("acrylic")
    n.set("Base Color", n.mix(n.noise(1.2, (1, 0.25, 1), detail=8, lo=0.5, hi=0.8, b=0.35), linear("#f4f1ea"), linear("#8d8477")))
    n.set("Roughness", 0.22)
    n.set("Coat Weight", 0.6)
    if MODE == "night":
        n.set("Emission Color", linear("#ffd9a3"))
        n.set("Emission Strength", n.noise(0.7, detail=2, a=0.55, b=0.85))
    mesh.materials.append(n.material)
    mesh.materials.append(mat("#a9adb2", 0.32, 1.0))
    for poly in mesh.polygons:
        poly.material_index = 0 if poly.normal.z > 0.9 else 1
    row = Part("glow", "background")
    for i in range(9):
        row.lamp((-10 + i * 2.5, 2.3, 2.3), 26, (1.0, 0.74, 0.45), size=0.5)


def tree(x, y, height, radius):
    t = Part("tree", "background", (x, y, 0))
    bark = mat("#5a4433", 0.9)
    t.tube((0, 0, 0), (0.1, 0, height * 0.6), 0.13, bark, 0.08)
    for _ in range(30):
        a, up = rng.uniform(0, math.tau), rng.random()
        out = radius * math.sqrt(rng.random()) * (1.15 - 0.75 * abs(up - 0.4))
        at = (out * math.cos(a), out * math.sin(a) * 0.8, height * (0.5 + 0.5 * up))
        t.tube((0.05, 0, height * 0.45), at, 0.03, bark, 0.01, sides=6)
        t.foliage(at, radius * rng.uniform(0.2, 0.4), leaf_mat(rng.choice(["#1d3a19", "#27481d", "#183216", "#304f22"])), 1500)


def hedge():
    h = Part("hedge", "background")
    for i in range(70):
        x = -14.5 + i * 0.42 + rng.uniform(-0.1, 0.1)
        z = rng.uniform(0.7, 2.6)
        h.foliage((x, 6.3 + rng.uniform(-0.3, 0.3), z), rng.uniform(0.62, 0.9), leaf_mat(rng.choice(["#1f3f1c", "#294a20", "#1c361d"])))


PLASTER = ("painted_plaster_wall", "plastered_wall_04", "damaged_plaster", "red_plaster_weathered")


def building(x, width, height, wall, trim, kind):
    y0, y1, deep = 9.6, 14.0, 0.22
    b = Part("building", "background", (x, 0, 0))
    skin_ = scan(rng.choice(PLASTER), 2.6, wall, streaks=0.95, wet=0.25)
    edge = scan("plastered_wall_04", 2.0, trim, streaks=0.8, wet=0.2)
    steel, dark = mat("#1d1f22", 0.55), mat("#07090b", 0.05, coat=1.0)
    cols = max(2, round(width / 1.55))
    gap, storey, high, w2 = width / cols, 2.75, 1.25, 0.46
    b.box(-width / 2, width / 2, y0 + deep, y1, 0, height, skin_, 0)
    b.box(-width / 2 - 0.08, width / 2 + 0.08, y0 - 0.10, y0 + 0.14, height - 0.05, height + 0.62, edge, 0.015)   # parapet
    z, top = height - 1.95, height
    while z > 1.6:
        b.box(-width / 2, width / 2, y0, y0 + deep + 0.02, z + high, top, skin_, 0)          # wall above the windows
        for c in range(cols + 1):                                                            # piers between them
            cx = -width / 2 + gap * c
            lo, hi = max(-width / 2, cx - gap / 2 + w2), min(width / 2, cx + gap / 2 - w2)
            b.box(lo, hi, y0, y0 + deep + 0.02, z, z + high, skin_, 0)
        for c in range(cols):
            cx = -width / 2 + gap * (c + 0.5)
            on = MODE == "night" and rng.random() < 0.42
            pane = window_glow(rng.choice(["#ffb765", "#ffcf95", "#ff9f4a", "#d9e6ff"]), rng.uniform(0.35, 1.5)) if on else dark
            b.box(cx - w2, cx + w2, y0 + deep - 0.05, y0 + deep, z, z + high, pane, 0)
            for px in (-w2 + 0.025, 0, w2 - 0.025):
                b.box(cx + px - 0.025, cx + px + 0.025, y0 + deep - 0.10, y0 + deep - 0.04, z, z + high, mat("#4b3a2a", 0.6), 0.004)
            for k in range(6):                                                               # window grille
                gz = z + 0.12 + k * 0.2
                b.tube((cx - w2, y0 + 0.05, gz), (cx + w2, y0 + 0.05, gz), 0.009, steel, sides=6)
            b.box(cx - w2 - 0.06, cx + w2 + 0.06, y0 - 0.07, y0 + 0.1, z - 0.07, z, edge, 0.008)   # sill
            b.box(cx - w2 - 0.14, cx + w2 + 0.14, y0 - 0.42, y0, z + high + 0.05, z + high + 0.11, edge, 0.008)   # rain shade
            extra = rng.random()
            if kind == "balcony" and c % 2 == 0:
                b.box(cx - 0.68, cx + 0.68, y0 - 0.85, y0, z - 0.42, z - 0.30, edge, 0.01)
                for k in range(12):
                    b.tube((cx - 0.65 + k * 0.118, y0 - 0.82, z - 0.3), (cx - 0.65 + k * 0.118, y0 - 0.82, z + 0.42), 0.009, steel, sides=6)
                b.tube((cx - 0.67, y0 - 0.82, z + 0.42), (cx + 0.67, y0 - 0.82, z + 0.42), 0.018, steel, sides=8)
                for k in range(3):                                                           # washing on the rail
                    if rng.random() < 0.7:
                        lx = cx - 0.5 + k * 0.38
                        b.box(lx, lx + 0.3, y0 - 0.85, y0 - 0.83, z - rng.uniform(0.1, 0.25), z + 0.43,
                              mat(rng.choice(["#8c2f2b", "#d8d2c4", "#2f5a80", "#b98a2e", "#4d6b4a"]), 0.85), 0.004)
            elif extra < 0.4:                                                                # air conditioner
                ax = cx + rng.choice((-0.2, 0.15))
                b.box(ax - 0.36, ax + 0.36, y0 - 0.34, y0 - 0.03, z - 0.68, z - 0.16, mat("#b9b6ac", 0.55, coat=0.2), 0.02)
                b.tube((ax - 0.08, y0 - 0.35, z - 0.42), (ax - 0.08, y0 - 0.33, z - 0.42), 0.19, mat("#2a2b2c", 0.6), sides=24)
        top, z = z, z - storey
    b.box(-width / 2, width / 2, y0, y0 + deep + 0.02, 0, top, skin_, 0)
    for px in (-width / 2 + 0.12, width / 2 - 0.2):                                          # drain pipes
        b.tube((px, y0 - 0.06, 0), (px, y0 - 0.06, height), 0.045, mat("#4e4a44", 0.6), sides=12)
    # The black rooftop water tank on nearly every Indian house.
    tx, tank = rng.uniform(-0.25, 0.25) * width, mat("#111213", 0.5)
    for dx in (-0.35, 0.35):
        b.box(tx + dx - 0.06, tx + dx + 0.06, y0 + 0.7, y0 + 1.5, height, height + 0.75, skin_, 0.01)
    for k in range(5):
        b.tube((tx, y0 + 1.1, height + 0.74 + k * 0.17), (tx, y0 + 1.1, height + 0.90 + k * 0.17), 0.52, tank, sides=32, bevel=0.03)
    b.tube((tx, y0 + 1.1, height + 1.58), (tx, y0 + 1.1, height + 1.78), 0.48, tank, 0.2, sides=32)


def model(name, prefix, location, turn=0.0, scale=1.0, cls="background"):
    """Place a scanned model. prefix picks one item out of a set."""
    path = glob.glob(f"{SCANS}/models/{name}/*.blend")[0]
    with bpy.data.libraries.load(path) as (there, here):
        here.objects = [o for o in there.objects if o.startswith(prefix)]
    objects = [o for o in here.objects if o.type == "MESH"]
    middle = min((o for o in objects), key=lambda o: o.location.z).location.copy()
    root = bpy.data.objects.new(name, None)
    root.location, root.rotation_euler, root.scale = location, (0, 0, turn), (scale,) * 3
    bpy.context.scene.collection.objects.link(root)
    for o in objects:
        bpy.context.scene.collection.objects.link(o)
        o.parent = root
        o.location = (o.location.x - middle.x, o.location.y - middle.y, o.location.z)
        if MODE == "class":
            o.data.materials.clear()
            o.data.materials.append(flat(cls))


def lamp_post(x):
    p = Part("lamp", "background", (x, 5.0, 0))
    steel = mat("#5b6068", 0.4, 0.7)
    p.tube((0, 0, 0), (0, 0, 6.0), 0.07, steel, 0.05)
    p.tube((0, 0, 5.98), (0, -2.1, 6.35), 0.04, steel)
    p.box(-0.14, 0.14, -2.6, -1.95, 6.30, 6.42, steel, 0.03)
    p.box(-0.10, 0.10, -2.52, -2.02, 6.275, 6.30, lit("#ffd9a0", "#e8e8e2", 30), 0.005)
    p.lamp((0, -2.3, 6.2), 3200, (1.0, 0.66, 0.34), (0, -4.2, 0), 0.25, spot=150)


def wires():
    """Power poles and the usual tangle between them."""
    w, black = Part("wires", "background"), mat("#0b0b0c", 0.7)
    xs = (-20.5, -7.9, 6.6, 20.5)
    for x, preset in zip(xs[1:3], ("preset_01", "preset_02")):
        model("modular_electricity_poles", preset, (x, 6.2, 0.1), scale=1.28)
    for a, b in zip(xs, xs[1:]):
        for k in range(9):
            dx0, dx1 = rng.uniform(-0.7, 0.7), rng.uniform(-0.7, 0.7)
            z0 = 7.55 if k < 5 else rng.uniform(5.6, 6.3)
            sag, n = rng.uniform(0.35, 1.0), 18
            pts = [(a + dx0 + (b + dx1 - a - dx0) * t / n, 6.2 + 0.05 * k, z0 - sag * (1 - (2 * t / n - 1) ** 2)) for t in range(n + 1)]
            for p, q in zip(pts, pts[1:]):
                w.tube(p, q, rng.choice((0.008, 0.012, 0.016)), black, sides=5)


def sign(x, y, kind):
    s = Part("sign", "sign", (x, y, 0.14))
    grey, white, red = mat("#9a9fa5", 0.35, 0.8), mat("#dcdad2", 0.4), mat("#a8171c", 0.4)
    drop = 1.22 if kind == "city" else 1.0   # shorter posts keep the plates below the name
    s.tube((0, 0.05, 0), (0, 0.05, 2.75 - drop), 0.04, grey, cls="background")

    def plate(pts, depth, material):
        s.prism(pts, -depth, 0.02, material, 0.004)

    def ring(r, n=48):
        return [(r * math.cos(i / n * math.tau), 2.4 - drop + r * math.sin(i / n * math.tau)) for i in range(n)]

    def tri(k):
        return [(-0.46 * k, 2.3 - drop - 0.27 * k), (0.46 * k, 2.3 - drop - 0.27 * k), (0, 2.3 - drop + 0.53 * k)]

    if kind == "warning":
        plate(tri(1.0), 0.01, red)
        plate(tri(0.70), 0.02, white)
        s.box(-0.035, 0.035, -0.03, 0, 2.27 - drop, 2.47 - drop, mat("#141414", 0.5), 0.004)
        s.box(-0.035, 0.035, -0.03, 0, 2.17 - drop, 2.23 - drop, mat("#141414", 0.5), 0.004)
    elif kind == "horn":
        plate(ring(0.42), 0.01, red)
        plate(ring(0.32), 0.02, white)
        s.prism([(px, pz - drop) for px, pz in [(-0.16, 2.36), (-0.16, 2.44), (0.04, 2.45), (0.17, 2.56), (0.17, 2.24), (0.04, 2.35)]], -0.03, 0, mat("#141414", 0.5), 0.004)
        s.prism([(px, pz - drop) for px, pz in [(-0.25, 2.60), (-0.20, 2.65), (0.25, 2.20), (0.20, 2.15)]], -0.04, 0, red, 0.002)
    else:
        s.box(-0.95, 0.95, -0.02, 0.02, 2.05 - drop, 2.80 - drop, mat("#14623a", 0.4), 0.03)
        s.box(-0.89, 0.89, -0.025, 0, 2.11 - drop, 2.74 - drop, white, 0.02)
        s.box(-0.865, 0.865, -0.03, 0, 2.135 - drop, 2.715 - drop, mat("#14623a", 0.4), 0.02)
        for i, body in enumerate(("Vellore  4", "Delhi  2100")):
            c = bpy.data.curves.new("t", "FONT")
            c.body, c.font, c.size, c.align_x = body, bpy.data.fonts.load(FONT), 0.24, "CENTER"
            o = bpy.data.objects.new("t", c)
            o.rotation_euler, o.location, o.parent = (math.pi / 2, 0, 0), (0, -0.035, 2.48 - drop - i * 0.27), s.root
            c.materials.append(flat("sign") if MODE == "class" else white)
            bpy.context.scene.collection.objects.link(o)


def build():
    """Everything in the street. Returns the parts that move."""
    ground()
    letters()
    hedge()
    for x in (-13.0, -10.2, -3.4, 2.1, 10.4, 13.4):
        tree(x + rng.uniform(-0.3, 0.3), 7.4, rng.uniform(4.6, 5.9), rng.uniform(1.3, 1.7))
    walls = [("#b98c62", "#b9ae9b"), ("#6f9490", "#a9aaa2"), ("#c2a25a", "#b8ae98"), ("#a9685a", "#b5a79b"),
             ("#7588a3", "#a6a8a9"), ("#b5a58c", "#7d5a48"), ("#8c9a72", "#adab9c"), ("#b67c74", "#b5a9a2")]
    x = -16.6
    for i, (w, h) in enumerate([(4.4, 7.2), (3.8, 9.0), (4.6, 6.6), (3.7, 8.3), (4.4, 6.9), (3.7, 9.2), (4.5, 7.0), (4.4, 8.2)]):
        building(x + w / 2, w - 0.12, h, *walls[i], "balcony" if i % 2 else "plain")
        x += w
    wires()
    for px in (-8.6, 0.55, 9.3):
        lamp_post(px)
    sign(-10.0, 2.1, "horn")
    sign(-3.7, 2.1, "warning")
    sign(4.4, 2.1, "horn")
    sign(10.0, 2.1, "city")
    # People wait to cross or chat: standing still is what lets a short loop close cleanly.
    # Those with a rig play an idle motion; the two scanned figures only shift their weight.
    walk = 0.155
    actor("teen", "teen", "person", -6.6, 2.1, walk, -0.75)
    actor("kurta", "kurta", "person", -5.7, 2.2, walk, math.pi + 0.8)
    actor("saree_blue", "saree_blue", "person", 3.5, 2.2, walk, math.pi + 0.95)
    actor("hoodie", "hoodie", "person", 7.4, 2.1, walk, -1.9)
    still = [actor("saree_red", "saree_red", "person", -8.8, 2.1, walk, -1.05),
             actor("saree_green", "saree_green", "person", 2.6, 2.2, walk, -1.0)]
    # There is no class for animals, so the map files the bull under background.
    bull = actor("bull", "bull", "background", 0.1, 0.25, 0, -0.12)
    # India drives on the left: from this kerb the near lane runs right to left, the far lane left to right.
    near, far = -5.75, -1.9
    vehicles = [vehicle("auto_yellow", far, 9.5, 0), vehicle("ambassador", far, 20.0, 0), vehicle("auto_yellow", far, 31.0, 0),
                vehicle("taxi", near, 12.0, math.pi), vehicle("auto_green", near, 26.0, math.pi)]
    return vehicles, still, bull


def pose(moving, t):
    """Pose the street at loop time t. Not wrapped, so a pose just before and after t stay close."""
    vehicles, still, bull = moving
    for part, start in vehicles:
        travelled = start + t * LOOP - LOOP / 2
        forward = math.cos(part.root.rotation_euler.z) > 0
        part.root.location.x = travelled if forward else -travelled
        for wheel in part.wheels:
            wheel.rotation_euler.y = travelled / wheel["wheel"]
    for i, part in enumerate(still):
        part.root.rotation_euler.x = 0.006 * math.sin(math.tau * (2 * t + i * 0.37))
        part.root.rotation_euler.y = 0.008 * math.sin(math.tau * (t + i * 0.61))
    breath = 0.006 * math.sin(math.tau * 3 * t)
    bull.root.scale = (1, 1 + 2 * breath, 1 + breath)


def animate(moving, t, step, frame):
    """Key the poses around loop time t, which gives Cycles its motion blur for this frame."""
    vehicles, still, bull = moving
    # Whole laps are taken off at t itself, so no vehicle jumps while the shutter is open.
    lapped = [(part, phase - LOOP * math.floor((phase + t * LOOP) / LOOP)) for part, phase in vehicles]
    objects = [p.root for p, _ in vehicles] + [p.root for p in still] + [bull.root] + [w for p, _ in vehicles for w in p.wheels]
    for o in objects:
        o.animation_data_clear()
    for f, at in ((frame - 1, t - step), (frame, t), (frame + 1, t + step)):
        pose((lapped, still, bull), at)
        for o in objects:
            for channel in ("location", "rotation_euler", "scale"):
                o.keyframe_insert(channel, frame=f)
    bpy.context.scene.frame_set(frame)


# --- Light, camera, render ------------------------------------------------------

def light():
    world = bpy.data.worlds.new("w")
    bpy.context.scene.world = world
    if world.node_tree is None:
        world.use_nodes = True
    tree = world.node_tree
    bg = tree.nodes["Background"]
    if MODE == "class":
        bg.inputs[0].default_value = linear(CLASSES["background"])
        return
    # A photographed sky lights the scene and shows above the roofs.
    env, turn, where = (tree.nodes.new("ShaderNode" + k) for k in ("TexEnvironment", "Mapping", "TexCoord"))
    env.image = bpy.data.images.load(f"{SCANS}/hdri/{SKY[MODE][0]}_2k.hdr")
    turn.inputs["Rotation"].default_value = (0, 0, math.radians(SKY[MODE][1]))
    tree.links.new(where.outputs["Generated"], turn.inputs["Vector"])
    tree.links.new(turn.outputs[0], env.inputs["Vector"])
    tone = tree.nodes.new("ShaderNodeHueSaturation")
    tone.inputs["Saturation"].default_value = 1.25 if MODE == "night" else 0.9
    tone.inputs["Hue"].default_value = 0.455 if MODE == "night" else 0.5      # the blue after sunset
    tree.links.new(env.outputs[0], tone.inputs["Color"])
    tree.links.new(tone.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = SKY[MODE][2]


SKY = {"night": ("qwantani_dusk_2_puresky", 90, 0.17), "day": ("wide_street_01", 0, 1.0)}   # file, turn, strength


def camera(width, height):
    """A level lens at first-floor height. The shift keeps the houses upright, as an architect's camera does."""
    scene = bpy.context.scene
    data = bpy.data.cameras.new("c")
    distance = NAME_Y - EYE.y
    data.sensor_width, data.lens = 36.0, 36.0 * distance / VIEW_W
    data.shift_y = (3.05 - EYE.z) / VIEW_W
    data.clip_end = 300
    if MODE != "class":
        data.dof.use_dof, data.dof.focus_distance, data.dof.aperture_fstop = True, distance - 1.5, 0.9
    cam = bpy.data.objects.new("c", data)
    cam.location, cam.rotation_euler = EYE, (math.pi / 2, 0, 0)
    scene.collection.objects.link(cam)
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = width, height


def main():
    global MODE
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("day", "night", "class"), default="day")
    ap.add_argument("--frames", type=int, default=1)
    ap.add_argument("--part", type=int, nargs=2, default=(0, 1), metavar=("K", "N"), help="render every Nth frame from K")
    ap.add_argument("--at", type=float, default=0.0, help="loop time of a single still, 0 to 1")
    ap.add_argument("--width", type=int, default=1600)
    ap.add_argument("--samples", type=int, default=64)
    args = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    MODE = args.mode

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    use_gpu(scene)
    moving = build()
    light()
    camera(args.width, round(args.width * 0.485 / 2) * 2)

    c = scene.cycles
    c.samples = 24 if MODE == "class" else args.samples
    c.use_adaptive_sampling = False
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces = 7, 3, 4, 5
    c.sample_clamp_indirect = 4
    c.use_denoising = MODE != "class"
    c.denoiser = "OPTIX" if c.device == "GPU" else "OPENIMAGEDENOISE"
    c.seed = 1                       # the same noise in every frame, so still areas stay still
    scene.render.use_persistent_data = True
    scene.render.use_motion_blur = MODE != "class"
    scene.render.motion_blur_shutter = 0.22
    scene.render.image_settings.file_format = "PNG"
    if MODE == "class":
        scene.view_settings.view_transform = "Standard"
    else:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
        scene.view_settings.exposure = 0.1 if MODE == "day" else 0.9

    folder = os.path.join(ROOT, "build", "street", MODE)
    os.makedirs(folder, exist_ok=True)
    for i in range(args.part[0], args.frames, args.part[1]):
        t = args.at if args.frames == 1 else i / args.frames
        animate(moving, t, 1 / 150, 10 + round(t * 150))      # the idle motions start at frame 10
        scene.render.filepath = os.path.join(folder, f"still-{args.at:g}.png" if args.frames == 1 else f"{i:04d}.png")
        if args.frames > 1 and os.path.exists(scene.render.filepath):
            continue                 # resume an interrupted run
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
