"""Builds the cardboard box in Blender: the model gets the size for a cat, flaps that move (box.py says how), and new paint.

rig_model.py --box calls this. The model is a small one for games, with a picture of 128 x 128 pixels. Its shape is used here:
walls with a thickness and four flaps. The cardboard, the label and the print are painted below, sharp enough to stand next to fur.
"""
import glob
import math
import os

import bpy
import bmesh
from mathutils import Matrix, Vector

import box

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER = os.path.join(HERE, "box_model")
CORNERS = 32                                    # so many has the model once equal ones are joined
KRAFT = (0.43, 0.275, 0.145)                    # the colour of the cardboard (linear),
INK = (0.075, 0.045, 0.035)                     # of the print on it,
TAPE = (0.36, 0.20, 0.075)                      # and of the tape


def load(stop):
    """The model's corners and faces, each corner joined from the copies the file has for every face."""
    files = glob.glob(os.path.join(FOLDER, "**", "*.glb"), recursive=True)
    if not files:
        stop(f"The box model is missing: no .glb in {FOLDER}. box_model/README.md says what belongs there.")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=files[0])
    new = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    source = next(o for o in new if o.type == "MESH")
    bm = bmesh.new()
    bm.from_mesh(source.data)
    bm.transform(source.matrix_world)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-3)
    bmesh.ops.dissolve_limit(bm, angle_limit=0.01, verts=bm.verts, edges=bm.edges)
    for o in new:
        bpy.data.objects.remove(o)
    if len(bm.verts) != CORNERS:
        stop(f"{files[0]} has {len(bm.verts)} corners instead of {CORNERS}: this is another box, and the flaps would not fit it.")
    return bm


def corner(co):
    """What a corner of the model is, and where it goes on the cat's box with all flaps upright: (flap or None, place)."""
    x, y, z = co
    sx, sy = math.copysign(1, x), math.copysign(1, y)
    L, D, H, T = box.LONG / 2, box.DEEP / 2, box.HIGH / 2, box.THICK
    if abs(x) < 0.1:                                            # the free edge of a long flap (it lay closed)
        inner = z < 0.9
        return ("right" if x > 0 else "left"), (sx * (L - T * inner), sy * (D - 0.12), H + box.LONG_FLAP)
    if abs(y) > 1.1:                                            # of a short one (it hung outside)
        inner = z > 0.344
        return ("near" if y < 0 else "far"), (sx * (L - 0.12), sy * (D - T * inner), H + box.SHORT_FLAP)
    if abs(x) < 1.02:                                           # inside
        return None, (sx * (L - T) * (1 if z > 0 else 0.985), sy * (D - T) * (1 if z > 0 else 0.985), H if z > 0 else T - H)
    return None, (sx * L * (1 if z > 0 else 0.985), sy * D * (1 if z > 0 else 0.985), math.copysign(H, z))


def paint(wide, high):
    """The print of the long sides, as a picture with transparency: a label with a bar code, a paw, and this side up."""
    import numpy as np
    k = 3                                                       # drawn larger, then made smaller: soft edges
    W, H = wide * k, high * k
    px = np.zeros((H, W, 4), np.float32)
    Y, X = np.mgrid[0:H, 0:W].astype(np.float32)
    X, Y = X / W * box.LONG, Y / H * box.HIGH                   # from the lower left corner, in the box's own measure
    rng = np.random.default_rng(4)

    def fill(where, colour, a=1.0):
        px[where, :3] = colour
        px[where, 3] = a

    def bar(x, y, w, h, colour, a=1.0):
        fill((X >= x) & (X <= x + w) & (Y >= y) & (Y <= y + h), colour, a)
    mid = box.LONG / 2
    for y, h in (0.0, 1.15), (box.HIGH - 1.0, 1.0):             # the ends of the tape
        bar(mid - 0.55, y, 1.1, h, TAPE, 0.82)
    lx, ly, lw, lh = mid + 1.75, 0.55, 2.55, 1.95               # the label
    bar(lx, ly, lw, lh, (0.72, 0.71, 0.68))
    dark = (0.03, 0.03, 0.035)
    for n, (y, w, h) in enumerate(((1.62, 1.1, 0.13), (1.40, 1.55, 0.07), (1.27, 1.35, 0.07), (1.14, 0.9, 0.07))):
        x = 0.16
        while x < 0.16 + w:                                     # words
            step = rng.uniform(0.10, 0.30) if n else 0.32
            bar(lx + x, ly + y, step - 0.045, h, dark)
            x += step
    bar(lx + 0.12, ly + 1.02, lw - 0.24, 0.022, dark)
    x = 0.2
    while x < 1.75:                                             # the bar code
        w = rng.choice([0.018, 0.03, 0.05])
        bar(lx + x, ly + 0.22, w, 0.66, dark)
        x += w + rng.choice([0.02, 0.03, 0.045])
    for a in range(9):                                          # and a square one
        for b in range(9):
            if rng.random() < 0.52 or a in (0, 8) and b in (0, 8):
                bar(lx + 1.88 + a * 0.056, ly + 0.28 + b * 0.056, 0.058, 0.058, dark)
    cx, cy, s = mid - 2.9, 1.30, 0.80                           # a paw
    pad = ((X - cx) / (0.78 * s)) ** 2 + ((Y - cy + 0.10 * s) / (0.62 * s)) ** 2 < 1
    fill(pad & ((((X - cx) / (0.34 * s)) ** 2 + ((Y - cy + 0.78 * s) / (0.26 * s)) ** 2) > 1), INK, 0.8)
    for a, d, r in (-62, 1.10, 0.25), (-22, 1.22, 0.28), (22, 1.22, 0.28), (62, 1.10, 0.25):
        a = math.radians(a)
        dx, dy = X - cx - d * s * math.sin(a), Y - cy - d * s * math.cos(a) + 0.12 * s
        u, v = dx * math.cos(a * 0.6) - dy * math.sin(a * 0.6), dx * math.sin(a * 0.6) + dy * math.cos(a * 0.6)
        fill((u / (r * s)) ** 2 + (v / (1.35 * r * s)) ** 2 < 1, INK, 0.8)
    for n in (0, 1):                                            # this side up
        ax, ay = mid + 1.02 + 0.36 * n, 0.72
        bar(ax - 0.045, ay, 0.09, 0.36, INK, 0.8)
        fill((Y >= ay + 0.30) & (Y <= ay + 0.58) & (abs(X - ax) <= (ay + 0.58 - Y) * 0.55), INK, 0.8)
    bar(mid + 0.88, 0.61, 0.64, 0.035, INK, 0.8)
    small = px.reshape(high, k, wide, k, 4)
    a = small[..., 3:].mean((1, 3))
    rgb = (small[..., :3] * small[..., 3:]).mean((1, 3)) / np.maximum(a, 1e-4)
    im = bpy.data.images.new("Print", wide, high, alpha=True, float_buffer=True)
    im.colorspace_settings.name = "Linear Rec.709"
    im.alpha_mode = "CHANNEL_PACKED"
    im.pixels.foreach_set(np.concatenate([rgb, a], 2).astype(np.float32).ravel())
    im.pack()
    return im


def cardboard(name, picture=None, hole=False, edge=False):
    """Brown paper with fibres and specks, faint flutes under it, and what is printed on it."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")

    def node(kind, inputs={}, **more):
        n = nt.nodes.new(kind)
        for k, v in more.items():
            setattr(n, k, v)
        for k, v in inputs.items():
            if isinstance(v, bpy.types.NodeSocket):
                nt.links.new(v, n.inputs[k])
            else:
                n.inputs[k].default_value = v
        return n
    at = node("ShaderNodeUVMap", uv_map="flat").outputs[0]

    def noise(scale, detail=3.0, seed=0.0):
        where = node("ShaderNodeMapping", {0: at, 1: (seed, seed, 0), 3: scale})
        return node("ShaderNodeTexNoise", {"Vector": where.outputs[0], "Scale": 1.0, "Detail": detail}).outputs[0]

    def between(value, low, high, to_low=0.0, to_high=1.0):
        return node("ShaderNodeMapRange", {0: value, 1: low, 2: high, 3: to_low, 4: to_high}).outputs[0]

    def mix(factor, a, b, blend="MIX"):
        n = node("ShaderNodeMix", {0: factor, 6: a, 7: b}, data_type="RGBA", blend_type=blend)
        return n.outputs[2]
    dark, light = (*[c * 0.80 for c in KRAFT], 1), (*[min(1, c * 1.14) for c in KRAFT], 1)
    colour = mix(between(noise((0.45, 0.45, 1), 4.0), 0.35, 0.65), dark, light)                         # handled, here and there
    colour = mix(between(noise((3.5, 40, 1), 3.0, 7.0), 0.42, 0.62, 0.0, 0.30), colour, (*[c * 0.62 for c in KRAFT], 1))    # fibres
    colour = mix(between(noise((26, 26, 1), 2.0, 3.0), 0.66, 0.72, 0.0, 0.45), colour, (0.13, 0.08, 0.045, 1))              # specks
    if edge:                                                    # the cut shows the flutes between two sheets
        wave = node("ShaderNodeTexWave", {"Vector": at, "Scale": 2.2}, bands_direction="X").outputs[1]
        colour = mix(between(wave, 0.2, 0.7, 0.0, 0.75), colour, (*[c * 0.35 for c in KRAFT], 1))
    if picture:
        im = node("ShaderNodeTexImage", {0: node("ShaderNodeUVMap", uv_map="print").outputs[0]}, image=picture, extension="CLIP")
        worn = node("ShaderNodeMath", {0: im.outputs[1], 1: between(noise((9, 9, 1), 4.0, 11.0), 0.30, 0.42, 0.72, 1.0)}, operation="MULTIPLY").outputs[0]
        colour = mix(worn, colour, im.outputs[0])
    if hole:                                                    # a handle hole: dark, with round ends
        x, y = node("ShaderNodeSeparateXYZ", {0: at}).outputs[:2]
        side = node("ShaderNodeMath", {0: node("ShaderNodeMath", {0: x}, operation="ABSOLUTE").outputs[0], 1: 0.55}, operation="SUBTRACT")
        side = node("ShaderNodeMath", {0: side.outputs[0], 1: 0.0}, operation="MAXIMUM").outputs[0]
        up = node("ShaderNodeMath", {0: y, 1: box.HIGH / 2 - box.HOLE}, operation="SUBTRACT").outputs[0]
        far = node("ShaderNodeMath", {0: node("ShaderNodeMath", {0: side, 1: 2.0}, operation="POWER").outputs[0],
                                      1: node("ShaderNodeMath", {0: up, 1: 2.0}, operation="POWER").outputs[0]}, operation="ADD").outputs[0]
        colour = mix(between(far, 0.36 ** 2, 0.40 ** 2, 1.0, 0.0), colour, (0.012, 0.008, 0.006, 1))
    nt.links.new(colour, bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.88
    bsdf.inputs["Specular IOR Level"].default_value = 0.25
    flutes = node("ShaderNodeTexWave", {"Vector": at, "Scale": 1.55, "Distortion": 0.6, "Detail": 1.0}, bands_direction="X").outputs[1]
    height = node("ShaderNodeMath", {0: node("ShaderNodeMath", {0: flutes, 1: 0.35}, operation="MULTIPLY").outputs[0],
                                     1: noise((5, 5, 1), 4.0, 5.0)}, operation="ADD").outputs[0]
    nt.links.new(node("ShaderNodeBump", {"Strength": 0.10, "Distance": 0.0012, "Height": height}).outputs[0], bsdf.inputs["Normal"])
    return mat


def build(r):
    """The box, moving through the whole video. r: rig_model.py."""
    bm = load(r.stop)
    SM, flap_of = r.SM, {}
    bm.verts.index_update()
    for v in bm.verts:
        flap_of[v.index], place = corner(v.co)
        v.co = place
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    flat, shown = bm.loops.layers.uv.new("flat"), bm.loops.layers.uv.new("print")
    for f in bm.faces:
        n, mid = f.normal, f.calc_center_median()
        side = max(range(3), key=lambda i: abs(n[i]))
        outside = mid[side] * n[side] > 0
        across = 1 if side == 0 else 0
        thin = f.calc_area() < 2.2 and max(e.calc_length() for e in f.edges) * box.THICK * 2.5 > f.calc_area()
        wall = abs(mid.z) < 0.3 and outside
        f.material_index = 3 if thin else 1 if wall and side == 1 else 2 if wall and side == 0 else 0
        for loop in f.loops:
            co = loop.vert.co
            loop[flat].uv = (co[across], co[1] if side == 2 else co.z) if not thin else (co[across] if abs(n[across]) < 0.5 else co.z, co.z)
            loop[shown].uv = 0.5 + math.copysign(1, -n.y) * co.x / box.LONG, co.z / box.HIGH + 0.5        # to be read from either side
    me = bpy.data.meshes.new("Box")
    bm.to_mesh(me)
    bm.free()
    for v in me.vertices:
        v.co *= SM
    ob = bpy.data.objects.new("Box", me)
    bpy.context.scene.collection.objects.link(ob)
    picture = paint(1536, round(1536 * box.HIGH / box.LONG))
    for mat in cardboard("Cardboard"), cardboard("Printed", picture), cardboard("Handle", hole=True), cardboard("Cut", edge=True):
        me.materials.append(mat)
    ob.rotation_mode = "QUATERNION"
    L, D, H = box.LONG / 2, box.DEEP / 2, box.HIGH / 2
    hinges = dict(right=((L, 0, H), "Y", 1), left=((-L, 0, H), "Y", -1), near=((0, -D, H), "X", 1), far=((0, D, H), "X", -1))
    frames = range(r.TOTAL + 2)
    turns = {f: box.flaps(f - r.CLIP_AT) for f in frames}
    for name, (at, axis, sign) in hinges.items():
        e = bpy.data.objects.new("Flap." + name, None)
        bpy.context.scene.collection.objects.link(e)
        e.parent, e.location, e.empty_display_size = ob, Vector(at) * SM, 0.01
        group = ob.vertex_groups.new(name=name)
        group.add([i for i, n in flap_of.items() if n == name], 1.0, "REPLACE")
        bpy.context.view_layer.update()
        hook = ob.modifiers.new(e.name, "HOOK")
        hook.object, hook.vertex_group = e, name
        hook.matrix_inverse = e.matrix_world.inverted() @ ob.matrix_world
        i = "XYZ".index(axis)
        for f in frames:
            e.rotation_euler[i] = sign * math.radians(turns[f][name] - 90)
            e.keyframe_insert("rotation_euler", index=i, frame=f)
    bevel = ob.modifiers.new("Bevel", "BEVEL")
    bevel.width, bevel.segments, bevel.limit_method, bevel.angle_limit = 0.03 * SM, 2, "ANGLE", math.radians(40)
    for f in frames:
        (u, up, aside), (pitch, roll, yaw) = box.placed(f - r.CLIP_AT)
        ob.location = r.W3(u, up, aside)
        turn = Matrix.Rotation(math.radians(yaw), 3, "Z") @ Matrix.Rotation(-math.radians(pitch), 3, "Y") @ Matrix.Rotation(-math.radians(roll), 3, "X")
        ob.rotation_quaternion = turn.to_quaternion()
        ob.keyframe_insert("location", frame=f)
        ob.keyframe_insert("rotation_quaternion", frame=f)
    return ob
