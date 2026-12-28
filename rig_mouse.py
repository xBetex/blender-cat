"""Builds the mouse in Blender: the sculpted model gets a skeleton that follows mouse.py, short fur, eyes and whiskers.

rig_model.py --mouse calls this, and renders it like the cat: same light, same camera, only closer (see BOX), so that both
can be drawn into one picture.
"""
import glob
import math
import os
import random

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import mouse

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER = os.path.join(HERE, "mouse_model")
VERTS = 18519                                   # the joints in mouse.py were measured on this one mesh
S = mouse.SCALE
BOX = 0.30                                      # the mouse's picture is this much of the cat's in width and in height,
FLOOR = 0.24                                    # with the floor this high in it
EARS = 1.22                                     # mice have larger ears than this one was given
FUR = 0.0060                                    # length on the back (metres)
WHISKERS = [(-34.5, 12.6, 15), (-35.5, 12.2, 13), (-33.8, 11.6, 16), (-35.0, 11.3, 14), (-36.2, 11.6, 10), (-33.2, 12.4, 17)]        # u, z, mm


def W(u, z, x=0.0):
    """Mouse units -> Blender's world: forward is -X, up +Z, and -Y is toward the camera, like the cat."""
    return Vector((u * S, -x * S, z * S))


def smooth(a, b, v):
    t = max(0.0, min(1.0, (v - a) / (b - a)))
    return t * t * (3 - 2 * t)


def find():
    files = glob.glob(os.path.join(FOLDER, "**", "*.obj"), recursive=True)
    return files[0] if files else None


def load(stop):
    path = find()
    if not path:
        stop(f"The mouse model is missing: no .obj in {FOLDER}. mouse_model/README.md says what belongs there.")
    bpy.ops.wm.obj_import(filepath=path, forward_axis="Y", up_axis="Z")
    parts = sorted((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: -len(o.data.vertices))
    body, balls = parts[0], parts[1:3]
    if len(body.data.vertices) != VERTS:
        stop(f"{path} has {len(body.data.vertices)} vertices instead of {VERTS}: this is another mouse, and the skeleton would not fit it.")
    for o in parts[3:]:                                         # its teeth, hidden in the closed mouth
        bpy.data.objects.remove(o)
    place = Matrix.Scale(S, 4) @ Matrix.Translation((0, 0, 0))
    for o in (body, *balls):
        o.matrix_world = place @ o.matrix_world
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        bpy.ops.object.shade_smooth()
        o.data.materials.clear()
    body.name = "Mouse"
    return body, balls


def places(body):
    """Every vertex in mouse units, measured from the middle: ahead (-), up, to the near side."""
    return [(v.co.x / S, v.co.z / S, -v.co.y / S + mouse.MIDDLE) for v in body.data.vertices]


def ear(u, z, x):
    return smooth(4.6, 6.4, abs(x)) * smooth(18.5, 21.0, z) * smooth(-25.5, -23.5, u) * (1 - smooth(-17.0, -15.0, u))


def bare(u, z, x, tail):
    """How bare and pink the skin is: ears, nose, hands, feet and tail."""
    return max(ear(u, z, x) * 0.9, smooth(-37.6, -38.8, u) * smooth(10.6, 11.6, z), smooth(3.4, 1.6, z) * (1 - smooth(22, 26, u)), smooth(27.0, 33.0, u), tail)


def paint(body):
    """A UV map "Tone": how light the coat is there (0 back .. 1 belly), and how bare the skin."""
    at = places(body)
    tone = []
    for (u, z, x), v in zip(at, body.data.vertices):
        wavy = 0.9 * math.sin(0.55 * u + 1.3 * math.sin(0.23 * u)) + 0.5 * math.sin(1.7 * u + x)
        low, skin = smooth(14.5, 3.5, z + 2.8 * v.normal.z + wavy), bare(u, z, x, 0.0)
        tone.append((low + (smooth(33, 27, u) - low) * smooth(0.5, 0.9, skin), skin))           # bare skin: 1 pink, 0 the tail's grey
    uv = body.data.uv_layers.new(name="Tone")
    for loop in body.data.loops:
        uv.data[loop.index].uv = tone[loop.vertex_index]
    dens, long = body.vertex_groups.new(name="fur"), body.vertex_groups.new(name="fur_length")
    for i, (u, z, x) in enumerate(at):
        d = 1 - tone[i][1]
        if d > 0.05:
            dens.add([i], d, "REPLACE")
        long.add([i], (0.35 + 0.65 * smooth(-36, -20, u)) * (0.55 + 0.45 * smooth(4, 9, z)) * (0.4 + 0.6 * d), "REPLACE")


def tone_nodes(nt):
    n = nt.nodes.new("ShaderNodeUVMap")
    n.uv_map = "Tone"
    xy = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(n.outputs["UV"], xy.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.08, (0.092, 0.064, 0.042, 1)          # a wood mouse: warm brown,
    e[1].position, e[1].color = 0.92, (0.47, 0.42, 0.35, 1)             # with a pale belly
    mid = e.new(0.48)
    mid.color = (0.215, 0.150, 0.095, 1)
    nt.links.new(xy.outputs["X"], ramp.inputs["Fac"])
    return ramp.outputs["Color"], xy.outputs["Y"]


def skin_material():
    m = bpy.data.materials.new("MouseSkin")
    m.use_nodes = True
    nt = m.node_tree
    bs = nt.nodes["Principled BSDF"]
    col, pink = tone_nodes(nt)
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    a, b = [i for i in mix.inputs if i.name in "AB" and i.type == "RGBA"]
    nt.links.new(pink, mix.inputs[0])
    nt.links.new(col, a)
    naked = nt.nodes.new("ShaderNodeValToRGB")
    e = naked.color_ramp.elements
    e[0].color, e[1].color = (0.215, 0.135, 0.115, 1), (0.40, 0.205, 0.165, 1)
    nt.links.new(next(n for n in nt.nodes if n.type == "SEPXYZ").outputs["X"], naked.inputs["Fac"])
    nt.links.new(naked.outputs["Color"], b)
    nt.links.new(next(o for o in mix.outputs if o.type == "RGBA"), bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.55
    bs.inputs["Subsurface Weight"].default_value = 0.25
    bs.inputs["Subsurface Radius"].default_value = (1.0, 0.35, 0.2)
    bs.inputs["Subsurface Scale"].default_value = 0.0012
    return m


def fur_material():
    m = bpy.data.materials.new("MouseFur")
    m.use_nodes = True
    nt = m.node_tree
    bs = nt.nodes["Principled BSDF"]
    bs.inputs["Roughness"].default_value, bs.inputs["Specular IOR Level"].default_value = 0.6, 0.12
    col, _ = tone_nodes(nt)
    info = nt.nodes.new("ShaderNodeHairInfo")
    along, each, both, hsv = (nt.nodes.new(k) for k in ("ShaderNodeMapRange", "ShaderNodeMapRange", "ShaderNodeMath", "ShaderNodeHueSaturation"))
    along.inputs["To Min"].default_value, along.inputs["To Max"].default_value = 0.65, 1.45
    each.inputs["To Min"].default_value, each.inputs["To Max"].default_value = 0.72, 1.28
    both.operation = "MULTIPLY"
    for a, b in ((info.outputs["Intercept"], along.inputs["Value"]), (info.outputs["Random"], each.inputs["Value"]),
                 (along.outputs["Result"], both.inputs[0]), (each.outputs["Result"], both.inputs[1]), (both.outputs["Value"], hsv.inputs["Value"]),
                 (col, hsv.inputs["Color"]), (hsv.outputs["Color"], bs.inputs["Base Color"])):
        nt.links.new(a, b)
    return m


def add_fur(body, hairs=9000):
    body.data.materials.append(fur_material())
    body.modifiers.new("Fur", "PARTICLE_SYSTEM")
    psys = body.particle_systems[-1]
    psys.seed = 3
    ps = psys.settings
    ps.type, ps.use_advanced_hair, ps.count = "HAIR", True, hairs
    ps.child_type, ps.child_percent, ps.rendered_child_count = "INTERPOLATED", 4, 14
    ps.child_length, ps.child_length_threshold, ps.clump_factor = 0.65, 0.3, 0.3
    ps.roughness_1, ps.roughness_endpoint = 0.0008, 0.0013
    ps.root_radius, ps.tip_radius, ps.radius_scale = 1.0, 0.1, 0.00016
    ps.render_step, ps.display_step, ps.use_hair_bspline = 2, 2, True
    ps.material_slot = "MouseFur"
    psys.vertex_group_density, psys.vertex_group_length = "fur", "fur_length"

    def comb(k):
        ps.normal_factor, ps.object_align_factor = 0.42 * k, (1.0 * k, 0.0, -0.16 * k)

    def longest():
        ev = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
        ls = []
        for p in list(ev.particle_systems[-1].particles)[::10]:
            h = [Vector(q.co) for q in p.hair_keys]
            ls.append(sum((b - a).length for a, b in zip(h, h[1:])))
        return sorted(ls)[int(len(ls) * 0.8)] if ls else 0.0
    comb(FUR)
    got = longest()
    if got > 1e-7:
        comb(FUR * FUR / got)
    print(f"FUR mouse: {hairs} hairs, {longest() * 1000:.1f} mm")


def armature(J, k=1.0):
    arm = bpy.data.armatures.new("MouseRig")
    rig = bpy.data.objects.new("MouseRig", arm)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for name, a, b in mouse.BONES:
        eb = arm.edit_bones.new(name)
        eb.head, eb.tail = J[a] * k, J[b] * k
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig


def bind(body, J, up=300.0):
    """Bone heat, solved on a larger copy like the cat's (it fails on small meshes)."""
    def grow(f):
        body.matrix_world = Matrix.Scale(f, 4) @ body.matrix_world
        bpy.ops.object.select_all(action="DESELECT")
        body.select_set(True)
        bpy.context.view_layer.objects.active = body
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    grow(up)
    tmp = armature(J, up)
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    tmp.select_set(True)
    bpy.context.view_layer.objects.active = tmp
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    bones = {g.index for g in body.vertex_groups if g.name in tmp.data.bones}
    print("SKIN mouse", sum(1 for v in body.data.vertices if any(g.weight > 1e-3 and g.group in bones for g in v.groups)), "of", len(body.data.vertices))
    for m in list(body.modifiers):
        body.modifiers.remove(m)
    body.parent = None
    bpy.data.objects.remove(tmp)
    grow(1 / up)


def drive(rig, last):
    """One empty per joint, and every bone reaches from one to the next, like the cat's."""
    coll = bpy.data.collections.new("MouseJoints")
    bpy.context.scene.collection.children.link(coll)
    dots = {}
    for f in range(last + 1):
        J = joints(f)
        for k, at in J.items():
            if k not in dots:
                dots[k] = bpy.data.objects.new("M_" + k, None)
                coll.objects.link(dots[k])
            dots[k].location = at
            dots[k].keyframe_insert("location", frame=f)
    coll.hide_render = True
    for name, a, b in mouse.BONES:
        pb = rig.pose.bones[name]
        pb.constraints.new("COPY_LOCATION").target = dots[a]
        c = pb.constraints.new("STRETCH_TO")
        c.target, c.volume = dots[b], "NO_VOLUME"
        c.keep_axis = "SWING_Y" if name in ("neck", "head") or name.startswith("tail") else "PLANE_X"
        c.rest_length = pb.bone.length


def joints(f):
    J = mouse.pose(f) if f else mouse.rest()
    return {k: W(u, z, x) for k, (u, z, x) in J.items()}


def ride(ob, rig, bone="head"):
    """An eye or a whisker goes with the head."""
    ob.vertex_groups.new(name=bone).add(range(len(ob.data.vertices)), 1.0, "REPLACE")
    ob.modifiers.new("Armature", "ARMATURE").object = rig


def eyes(balls, rig):
    m = bpy.data.materials.new("MouseEye")
    m.use_nodes = True
    bs = m.node_tree.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = (0.006, 0.004, 0.004, 1)
    bs.inputs["Roughness"].default_value = 0.06
    for i, o in enumerate(balls):
        mid = sum((v.co for v in o.data.vertices), Vector()) / len(o.data.vertices)
        for v in o.data.vertices:
            v.co = mid + (v.co - mid) * 1.18                     # beady, and no gap to the skin round them
        o.name = f"EyeCornea_mouse{i}"                           # the glint lights what is called so (rig_model.py)
        o.data.materials.append(m)
        ride(o, rig)


def whiskers(body, rig):
    rng, vs, fs = random.Random(5), [], []
    skin = BVHTree.FromPolygons([v.co for v in body.data.vertices], [p.vertices[:] for p in body.data.polygons])
    N, sides = 10, 5
    for side in (1, -1):
        for u, z, mm in WHISKERS:
            far = Vector((u * S, -(side * 30 - mouse.MIDDLE) * S, z * S))
            hit, n, _, _ = skin.ray_cast(far, Vector((0, side, 0)))
            if hit is None:
                continue
            d0 = (Vector((0.35 + rng.uniform(-.2, .2), -side * 0.9, rng.uniform(-.15, .35))) + n * 0.3).normalized()
            pts, p = [], hit
            for i in range(N + 1):
                pts.append(p.copy())
                p = p + (d0 + Vector((0.5, 0, -0.35)) * (i / N) ** 1.4).normalized() * mm / 1000 / N
            base = len(vs)
            for i, q in enumerate(pts):
                d = (pts[min(i + 1, N)] - pts[max(i - 1, 0)]).normalized()
                a = d.orthogonal().normalized()
                b, r = d.cross(a), 0.00009 * (1 - 0.75 * i / N)
                vs += [q + (a * math.cos(2 * math.pi * k / sides) + b * math.sin(2 * math.pi * k / sides)) * r for k in range(sides)]
            fs += [(base + i * sides + k, base + i * sides + (k + 1) % sides, base + (i + 1) * sides + (k + 1) % sides, base + (i + 1) * sides + k)
                   for i in range(N) for k in range(sides)]
    me = bpy.data.meshes.new("MouseWhiskers")
    me.from_pydata(vs, [], fs)
    m = bpy.data.materials.new("MouseWhisker")
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.7, 0.66, 0.6, 1)
    me.materials.append(m)
    ob = bpy.data.objects.new("MouseWhiskers", me)
    bpy.context.scene.collection.objects.link(ob)
    ob.visible_shadow = False
    ride(ob, rig)


def build(r):
    """The whole scene. r: rig_model.py, whose light and camera it shares."""
    body, balls = load(r.stop)
    for v, (u, z, x) in zip(body.data.vertices, places(body)):
        k = ear(u, z, x)
        if k:                                                    # larger, from where they grow
            root = W(-20.5, 19.5, (6.2 if x > 0 else -6.2) - mouse.MIDDLE)
            v.co = root + (v.co - root) * (1 + (EARS - 1) * k)
    body.data.update()
    paint(body)
    body.data.materials.append(skin_material())
    J = joints(0)
    bind(body, J)
    rig = armature(J)
    body.modifiers.new("Armature", "ARMATURE").object = rig
    smoothing = body.modifiers.new("Creases", "CORRECTIVE_SMOOTH")
    smoothing.factor, smoothing.iterations, smoothing.smooth_type = 0.4, 6, "LENGTH_WEIGHTED"
    eyes(balls, rig)
    whiskers(body, rig)
    drive(rig, mouse.TOTAL + 1)
    if r.args.fur:
        add_fur(body)
    r.setup_scene(body, r.CAT_MIDDLE)
    zoom(bpy.context.scene)
    return body


def zoom(sc):
    """Closer to the mouse, but from the same place: its picture is a part of the cat's, and fits into it."""
    global PART
    from bpy_extras.object_utils import world_to_camera_view as seen
    cam = sc.camera
    bpy.context.view_layer.update()
    ground = seen(sc, cam, Vector((cam_middle(sc), 0, 0)))
    left, low = ground.x - BOX / 2, ground.y - FLOOR * BOX
    cam.data.shift_x, cam.data.shift_y = (left + BOX / 2 - 0.5) / BOX, (low + BOX / 2 - 0.5) / BOX * sc.render.resolution_y / sc.render.resolution_x
    cam.data.lens /= BOX
    PART = [round(k, 5) for k in (left, 1 - low - BOX, BOX, BOX)]   # from the left and from the top


def cam_middle(sc):
    """What stands in the middle of the mouse's picture: a place between its nose and the end of its tail."""
    return 9 * S
