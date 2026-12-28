"""Makes yarn_model/yarn_ball.glb from the scan of a ball of yarn (yarn_model/README.md): round, closed and light.

    blender -b -P make_yarn.py

The scan stood on a table: it is lopsided, open underneath, and has 770,000 faces. Here its big dents are evened out while the threads
stay, the hole is closed with a piece of its own top, and some threads are wound over the seam. Only needed to make the ball anew.
"""
import glob
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER = os.path.join(HERE, "yarn_model")
BALL = os.path.join(FOLDER, "yarn_ball.glb")
FACES = 45000                                   # so many are left
ROUNDER = 0.88                                  # how much of the scan's own shape is evened out
THREAD = 0.034                                  # half as thick as a thread, against the radius of the ball
BANDS, SIDE_BY_SIDE = 11, (7, 11)               # bands of threads wound over it, and how many lie side by side in one


def scan():
    """The scan as one mesh: its middle at 0, and its mean radius 1."""
    path = next(p for p in sorted(glob.glob(os.path.join(FOLDER, "*.glb"))) if os.path.basename(p) != "yarn_ball.glb")
    bpy.ops.import_scene.gltf(filepath=path)
    parts = [o for o in bpy.data.objects if o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for o in list(bpy.data.objects):
        if o is not ob:
            bpy.data.objects.remove(o)
    at = points(ob)
    at -= (at.min(0) + at.max(0)) / 2
    place(ob, at / np.linalg.norm(at, axis=1).mean())
    return ob


def points(ob):
    at = np.empty(len(ob.data.vertices) * 3, np.float32)
    ob.data.vertices.foreach_get("co", at)
    return at.reshape(-1, 3).astype(float)


def place(ob, at):
    ob.data.vertices.foreach_set("co", at.astype(np.float32).ravel())
    ob.data.update()


def rounder(ob):
    """Take out the dents wider than a few threads."""
    at = points(ob)
    r = np.linalg.norm(at, axis=1)
    way = at / r[:, None]
    few = np.random.default_rng(1).choice(len(at), 9000, replace=False)
    tree = KDTree(len(few))
    for i, k in enumerate(few):
        tree.insert(way[k], i)
    tree.balance()
    grid = np.array([(math.cos(a) * math.sqrt(1 - z * z), math.sin(a) * math.sqrt(1 - z * z), z)
                     for z, a in ((1 - (2 * i + 1) / 1500, i * 2.399963) for i in range(1500))])
    wide = np.empty(len(grid))
    for i, g in enumerate(grid):
        found = tree.find_n(g, 90)
        wide[i] = np.mean([r[few[k]] for _, k, _ in found])
    spots = KDTree(len(grid))
    for i, g in enumerate(grid):
        spots.insert(g, i)
    spots.balance()
    even = np.empty(len(at))
    for i, w in enumerate(way):
        near = spots.find_n(w, 5)
        k = [1 / (d + 0.02) ** 2 for _, _, d in near]
        even[i] = sum(wide[n] * q for (_, n, _), q in zip(near, k)) / sum(k)
    place(ob, way * (r / even ** ROUNDER)[:, None])


def lighter(ob, faces):
    mod = ob.modifiers.new("Fewer", "DECIMATE")
    mod.ratio = faces / len(ob.data.polygons)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=mod.name)


def cut(ob, keep):
    """Only the faces for which keep(height of their middle, against the radius) is true."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not keep(f.calc_center_median().normalized().z)], context="FACES")
    bm.to_mesh(ob.data)
    bm.free()


def wind(colours):
    """Threads around the ball, most of them across its closed underside."""
    rng = np.random.default_rng(11)
    verts, faces, tint = [], [], []
    loops = []
    for n in range(BANDS):
        pole = Vector((rng.normal(), rng.normal(), rng.normal() * (0.4 if n < BANDS * 0.65 else 1.3))).normalized()        # they go around this
        many, high = rng.integers(*SIDE_BY_SIDE), 0.985 + 0.045 * n / BANDS                                                 # the later, the further out
        first, waves = rng.uniform(-0.38, 0.38) - many * THREAD, rng.uniform(0, 6.28, 2)
        loops += [(pole, first + 2.05 * THREAD * k + rng.normal() * 0.006, high + rng.normal() * 0.004, waves + rng.normal(size=2) * 0.08) for k in range(many)]
    for pole, off, high, waves in loops:
        a = pole.orthogonal().normalized()
        b = pole.cross(a)
        colour, start, steps, ring = colours[rng.integers(len(colours))], len(verts), 96, 6
        for i in range(steps):
            t = 2 * math.pi * i / steps
            side = off + 0.035 * math.sin(2 * t + waves[0]) + 0.02 * math.sin(3 * t + waves[1])
            way = ((a * math.cos(t) + b * math.sin(t)) * math.sqrt(1 - side * side) + pole * side).normalized()
            ahead = (b * math.cos(t) - a * math.sin(t)).normalized()
            across = way.cross(ahead).normalized()
            for k in range(ring):
                w = 2 * math.pi * k / ring
                verts.append(way * (high + THREAD * math.sin(w) * (1 + 0.12 * math.sin(26 * t))) + across * THREAD * math.cos(w))
                tint.append(colour * (0.82 + 0.18 * math.sin(w) + 0.10 * math.sin(30 * t + w)))
        for i in range(steps):
            for k in range(ring):
                p, q = start + i * ring, start + (i + 1) % steps * ring
                faces.append((p + k, q + k, q + (k + 1) % ring, p + (k + 1) % ring))
    me = bpy.data.meshes.new("Wound")
    me.from_pydata(verts, [], faces)
    paint(me, np.clip(np.array(tint), 0, 1))
    ob = bpy.data.objects.new("Wound", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def paint(me, rgb):
    layer = me.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
    layer.data.foreach_set("color", np.c_[rgb, np.ones(len(rgb))].astype(np.float32).ravel())


def colours_of(ob):
    """One colour for each corner point, whichever way the file keeps them."""
    layer = ob.data.color_attributes[0]
    c = np.empty(len(layer.data) * 4, np.float32)
    layer.data.foreach_get("color", c)
    c = c.reshape(-1, 4)[:, :3]
    if layer.domain == "POINT":
        return c
    ids = np.empty(len(ob.data.loops), np.int32)
    ob.data.loops.foreach_get("vertex_index", ids)
    out = np.zeros((len(ob.data.vertices), 3), np.float32)
    out[ids] = c
    return out


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ob = scan()
    lighter(ob, FACES)
    rounder(ob)
    c = colours_of(ob)
    while ob.data.color_attributes:
        ob.data.color_attributes.remove(ob.data.color_attributes[0])
    paint(ob.data, c)
    lid = ob.copy()
    lid.data = ob.data.copy()
    bpy.context.scene.collection.objects.link(lid)
    cut(ob, lambda z: z > -0.62)
    cut(lid, lambda z: z > 0.45)
    lid.data.transform(Matrix.Rotation(math.radians(70), 4, "Z") @ Matrix.Rotation(math.pi, 4, "X") @ Matrix.Scale(0.99, 4))
    grey = c.mean(1)
    wound = wind(c[(grey > np.quantile(grey, 0.35)) & (grey < np.quantile(grey, 0.8)) & (c[:, 0] > 2.2 * c[:, 2])])
    bpy.ops.object.select_all(action="DESELECT")
    for o in (ob, lid, wound):
        for m in list(o.data.materials):
            o.data.materials.clear()
        o.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.join()
    ob.name = ob.data.name = "YarnBall"
    ob.data.shade_smooth()
    r = np.linalg.norm(points(ob), axis=1)
    print("YARN faces %d, radius %.3f to %.3f" % (len(ob.data.polygons), r.min(), r.max()))
    bpy.ops.export_scene.gltf(filepath=BALL, use_selection=True, export_vertex_color="ACTIVE", export_normals=False, export_materials="NONE",
                              export_copyright="Yarn Photogrammetry by Mandymat (https://sketchfab.com/Mandymat), CC BY 4.0, changed for blender-cat")
    print("YARN", BALL, os.path.getsize(BALL) // 1024, "KB")


if __name__ == "__main__":
    main()
