"""Prepare the downloaded people, vehicles and bull for scripts/street3d.py.

    blender -b --disable-autoexec -P scripts/street_models.py -- [name ...]

Reads the models listed in CREDITS.md from RAW and writes one clean .blend each to READY. Every
result faces +x, stands on z = 0 and is in metres. Display bases are cut away, wheels become
separate objects that turn about their own axle, idle animations are refitted so that they close
after one 150-frame loop, and the auto-rickshaws get a driver and a passenger. The model files
belong to their authors: they stay outside this repository.
"""
import math
import os
import re
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

RAW = "C:/datasets/sketchfab"
READY = f"{RAW}/ready"
FRAMES, FIRST = 150, 10        # the loop, and the scene frame at which street3d.py starts it
TEXTURE = 1024                 # nothing covers more than a few hundred pixels of the header

# file, height in metres, faces to keep
PEOPLE = {"teen": ("indian_teenager", 1.74), "kurta": ("indian_man_in_kurta", 1.76),
          "hoodie": ("indian_teenager__woman_in__hoodie", 1.64), "saree_blue": ("indian_woman_in_saree", 1.63)}
STATUES = {"saree_green": ("traditional_indian_saree_model", 1.64, 60000), "saree_red": ("saree_woman_3d_model", 1.62, 80000)}


def load(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=f"{RAW}/{name}.glb")
    for o in list(bpy.context.scene.objects):
        if o.name.startswith("Icosphere") or o.type in ("CAMERA", "LIGHT"):
            bpy.data.objects.remove(o)
    bpy.context.view_layer.update()


def meshes():
    return [o for o in bpy.context.scene.objects if o.type == "MESH"]


def drop(*prefixes):
    for o in meshes():
        if o.name.startswith(prefixes):
            bpy.data.objects.remove(o)


def points(objects):
    """World-space vertices, with any rig applied."""
    graph, out = bpy.context.evaluated_depsgraph_get(), []
    for o in objects:
        e = o.evaluated_get(graph)
        co = np.empty(len(e.data.vertices) * 3, np.float32)
        e.data.vertices.foreach_get("co", co)
        m = np.array(o.matrix_world)
        out.append(co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3])
    return np.concatenate(out)


def freeze(objects):
    """Replace each object by a plain mesh in world coordinates."""
    graph, out = bpy.context.evaluated_depsgraph_get(), []
    for o in objects:
        mesh = bpy.data.meshes.new_from_object(o.evaluated_get(graph), preserve_all_data_layers=True, depsgraph=graph)
        mesh.transform(o.matrix_world)
        out.append(bpy.data.objects.new(o.name, mesh))
    for o in list(bpy.context.scene.objects):
        bpy.data.objects.remove(o)
    for o in out:
        bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.update()
    return out


def settle(objects, turn, size, axis):
    """Turn frozen meshes to face +x, scale them so that axis measures size, and stand them at the origin."""
    p = points(objects) @ np.array(turn.to_3x3()).T
    lo, hi = p.min(0), p.max(0)
    k = size / (hi[axis] - lo[axis])
    move = Matrix.Diagonal((k, k, k, 1)) @ Matrix.Translation((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2])) @ turn
    for o in objects:
        o.data.transform(move)
    bpy.context.view_layer.update()


def thin(objects, faces):
    total = sum(len(o.data.polygons) for o in objects)
    if total <= faces:
        return objects
    for o in objects:
        o.modifiers.new("thin", "DECIMATE").ratio = faces / total
    return freeze(objects)


def split(o, keep):
    """Cut the faces chosen by keep(centres) out of o into a new object."""
    mesh = o.data
    centre = np.empty(len(mesh.polygons) * 3, np.float32)
    mesh.polygons.foreach_get("center", centre)
    chosen = keep(centre.reshape(-1, 3))
    pair = []
    import bmesh
    for part in (chosen, ~chosen):
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.nonzero(~part)[0]], context="FACES")
        piece = mesh.copy()
        bm.to_mesh(piece)
        bm.free()
        obj = bpy.data.objects.new(o.name, piece)
        bpy.context.scene.collection.objects.link(obj)
        pair.append(obj)
    bpy.data.objects.remove(o)
    return pair


def axle(objects):
    """Move the origin of a wheel set to the axle and mark it with its radius, for spinning."""
    p = points(objects)
    centre, radius = (p.min(0) + p.max(0)) / 2, (p[:, 2].max() - p[:, 2].min()) / 2
    for o in objects:
        o.data.transform(Matrix.Translation(-Vector(centre)))
        o.location, o["wheel"] = centre, float(radius)


def glass(name, color=(0.02, 0.03, 0.03, 1), alpha=0.35):
    for m in bpy.data.materials:
        if m.name.startswith(name):
            m.node_tree.nodes.clear()
            out, bsdf = m.node_tree.nodes.new("ShaderNodeOutputMaterial"), m.node_tree.nodes.new("ShaderNodeBsdfPrincipled")
            m.node_tree.links.new(bsdf.outputs[0], out.inputs[0])
            bsdf.inputs["Base Color"].default_value = color
            bsdf.inputs["Roughness"].default_value, bsdf.inputs["Alpha"].default_value = 0.05, alpha


def save(name):
    """Hang everything under one empty and write it with small, packed textures."""
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    for o in bpy.context.scene.objects:
        if o.parent is None and o is not root:
            o.parent = root
    for _ in range(3):
        bpy.data.orphans_purge(do_recursive=True)
    for image in bpy.data.images:
        if image.size[0] > TEXTURE:
            image.scale(TEXTURE, max(1, round(TEXTURE * image.size[1] / image.size[0])))
        if image.size[0]:
            image.pack()
    os.makedirs(READY, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=f"{READY}/{name}.blend", compress=True, copy=True)
    p = points(meshes())
    print("##", name, sum(len(o.data.polygons) for o in meshes()), "faces", p.min(0).round(2), p.max(0).round(2),
          "wheels", [round(o["wheel"], 2) for o in meshes() if "wheel" in o], flush=True)


# --- People -------------------------------------------------------------------

def refit(action):
    """Play the first seconds forwards and back again, so that the idle motion closes with the loop."""
    start, end = action.frame_range
    reach = min(end - start, 100.0)
    at = np.arange(-3, FRAMES + 4)
    source = start + reach * (0.5 - 0.5 * np.cos(math.tau * at / FRAMES))
    for bag in (b for layer in action.layers for strip in layer.strips for b in strip.channelbags):
        for curve in bag.fcurves:
            values = np.array([curve.evaluate(s) for s in source], np.float32)
            curve.keyframe_points.clear()
            curve.keyframe_points.add(len(at))
            curve.keyframe_points.foreach_set("co", np.stack([at + FIRST, values], 1).astype(np.float32).ravel())
            curve.update()


def person(name):
    file, height = PEOPLE[name]
    load(file)
    for action in bpy.data.actions:
        refit(action)
    bpy.context.scene.frame_set(FIRST)
    p = points(meshes())
    lo, hi = p.min(0), p.max(0)
    k = height / (hi[2] - lo[2])
    tops = [o for o in bpy.context.scene.objects if o.parent is None]
    move = (Matrix.Rotation(math.pi / 2, 4, "Z") @ Matrix.Scale(k, 4)
            @ Matrix.Translation((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2])))
    for o in tops:
        o.matrix_world = move @ o.matrix_world
    bpy.context.view_layer.update()
    save(name)


def statue(name):
    file, height, faces = STATUES[name]
    load(file)
    objects = thin(freeze(meshes()), faces)
    settle(objects, Matrix.Rotation(math.pi / 2, 4, "Z"), height, 2)
    save(name)


def sitter(name, reach):
    """Bend a standing rig into a seat, hands on the bar or in the lap. Saved with the hips at the origin."""
    file, height = PEOPLE[name]
    load(file)
    rig = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
    bpy.context.scene.frame_set(0)
    pose = {b.name: b.matrix_basis.copy() for b in rig.pose.bones}
    rig.animation_data_clear()
    for b in rig.pose.bones:
        b.matrix_basis = pose[b.name]
    p = points(meshes())
    k = height / (p[:, 2].max() - p[:, 2].min())

    def bend(bone, axis, degrees):
        """Turn a bone about a world axis through its own joint."""
        bpy.context.view_layer.update()
        b = next(b for b in rig.pose.bones if re.match(bone + r"(_|$)", b.name.split(":")[-1]))
        world = rig.matrix_world @ b.matrix
        at = Matrix.Translation(world.translation)
        b.matrix = rig.matrix_world.inverted() @ at @ Matrix.Rotation(math.radians(degrees), 4, axis) @ at.inverted() @ world

    for side, s in (("Left", 1), ("Right", -1)):
        bend(side + "UpLeg", "X", -80)
        bend(side + "UpLeg", "Z", s * 9)
        bend(side + "Leg", "X", 78)
        bend(side + "Arm", "X", -reach)
        bend(side + "ForeArm", "X", -30)
        if reach < 40:
            bend(side + "ForeArm", "Z", -s * 25)
    bpy.context.view_layer.update()
    hips = next(b for b in rig.pose.bones if b.name.split(":")[-1].startswith("Hips"))
    at = rig.matrix_world @ hips.matrix.translation
    objects = thin(freeze(meshes()), 45000)
    move = Matrix.Rotation(math.pi / 2, 4, "Z") @ Matrix.Scale(k, 4) @ Matrix.Translation(-at)
    for o in objects:
        o.data.transform(move)
        o["cls"] = "person"
    save(("driver_" if reach > 40 else "rider_") + name)


# --- Vehicles and the bull ------------------------------------------------------

def seat(name, location):
    """Add a prepared sitter. location is where the hips go."""
    with bpy.data.libraries.load(f"{READY}/{name}.blend") as (there, here):
        here.objects = list(there.objects)
    for o in here.objects:
        if o.type == "MESH":
            o.parent = None
            o.location = location
            bpy.context.scene.collection.objects.link(o)


def auto_green():
    load("cng")
    drop("tree_", "Bolt")
    objects = freeze(meshes())
    settle(objects, Matrix.Identity(4), 2.70, 0)
    glass("glass")
    for name in ("Tire_Tire", "Rim_Rim"):
        o = next(o for o in objects if o.name.startswith(name))
        objects.remove(o)
        objects += split(o, lambda c: c[:, 0] > 0.3)
    turning = [o for o in objects if o.name.startswith(("Tire_Tire", "Rim_Rim"))]
    for front in (True, False):
        axle([o for o in turning if (points([o])[:, 0].mean() > 0.3) == front])
    seat("driver_kurta", (0.13, 0.0, 0.74))
    seat("rider_hoodie", (-0.78, 0.22, 0.80))
    save("auto_green")


def auto_yellow():
    load("tuk_tuk_rikshaw")
    objects = freeze(meshes())
    settle(objects, Matrix.Rotation(math.pi / 2, 4, "Z"), 2.80, 0)
    glass("Glass")
    wheels = [o for o in objects if o.name.startswith("Rin")]
    for front in (True, False):
        axle([o for o in wheels if (points([o])[:, 0].mean() > 0) == front])
    seat("driver_kurta", (0.13, 0.0, 0.80))
    seat("rider_teen", (-0.72, -0.2, 0.80))
    save("auto_yellow")


def ambassador():
    load("hindustan_ambassador")
    objects = freeze(meshes())
    settle(objects, Matrix.Identity(4), 4.31, 0)
    glass("blinn2", alpha=0.9)
    for o in objects:
        if "Wheel" in o.name:
            axle([o])
    save("ambassador")


def taxi():
    load("hindustani_motors_ambassador_yellow_taxi_model")
    drop("pPlane", "pCube")
    objects = freeze(meshes())           # thinning tears this one along its texture seams
    settle(objects, Matrix.Rotation(math.radians(-6), 4, "Z"), 4.31, 0)      # it is stored slightly askew
    save("taxi")


def bull():
    """The bull was scanned on a patch of grass and stored tilted: the grass gives the ground plane."""
    load("boi_zebu_bull_zebu")
    objects = freeze(meshes())
    grass, body = [], []
    for o in objects:
        mesh, image = o.data, next(n.image for n in o.data.materials[0].node_tree.nodes if n.type == "TEX_IMAGE")
        w, h = image.size
        pixels = np.empty(w * h * 4, np.float32)
        image.pixels.foreach_get(pixels)
        pixels = pixels.reshape(h, w, 4)
        uv = np.empty(len(mesh.loops) * 2, np.float32)
        mesh.uv_layers.active.data.foreach_get("uv", uv)
        starts, counts = (np.empty(len(mesh.polygons), np.int32) for _ in "ab")
        mesh.polygons.foreach_get("loop_start", starts)
        mesh.polygons.foreach_get("loop_total", counts)
        uv = np.add.reduceat(uv.reshape(-1, 2), starts) / counts[:, None]
        color = pixels[(uv[:, 1] % 1 * (h - 1)).astype(int), (uv[:, 0] % 1 * (w - 1)).astype(int), :3]
        centre = np.empty(len(mesh.polygons) * 3, np.float32)
        mesh.polygons.foreach_get("center", centre)
        green = (color[:, 1] > color[:, 0] * 1.04) & (color[:, 1] > color[:, 2] * 1.5)
        grass.append(centre.reshape(-1, 3)[green])
        body.append(centre.reshape(-1, 3)[~green])
    grass, body = np.concatenate(grass), np.concatenate(body)
    middle = np.median(grass, 0)
    up = np.linalg.svd((grass - middle)[::7], full_matrices=False)[2][2]
    if (body - middle).mean(0) @ up < 0:
        up = -up
    height = (body - middle) @ up
    trunk = body[height > np.percentile(height, 50)]
    flat = trunk - np.outer(trunk @ up, up)
    along = np.linalg.svd((flat - flat.mean(0))[::5], full_matrices=False)[2][0]
    top = body[height > np.percentile(height, 97)].mean(0)      # horns and hump are at the front
    if (top - trunk.mean(0)) @ along < 0:
        along = -along
    turn = Matrix((along, np.cross(up, along), up)).to_4x4()
    for o in objects:
        o.data.transform(turn @ Matrix.Translation(-Vector(middle)))
    size = np.percentile(height, 99.9)
    cut = 0.03 * size
    kept = []
    for o in objects:
        above, below = split(o, lambda c: c[:, 2] > cut)
        bpy.data.objects.remove(below)
        if len(above.data.polygons):
            kept.append(above)
    settle(kept, Matrix.Identity(4), 1.62, 2)
    save("bull")


JOBS = {**{n: (lambda n=n: person(n)) for n in PEOPLE}, **{n: (lambda n=n: statue(n)) for n in STATUES},
        "driver": lambda: sitter("kurta", 48), "rider1": lambda: sitter("teen", 22), "rider2": lambda: sitter("hoodie", 22),
        "auto_green": auto_green, "auto_yellow": auto_yellow, "ambassador": ambassador, "taxi": taxi, "bull": bull}

if __name__ == "__main__":
    for job in (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else JOBS):
        JOBS[job]()
