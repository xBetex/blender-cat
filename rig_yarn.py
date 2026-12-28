"""Puts the ball of yarn and its loose thread into the scene (yarn.py says where they are).

rig_model.py --yarn calls this. The ball is yarn_model/yarn_ball.glb, made by make_yarn.py from a scan.
"""
import math
import os

import bpy
from mathutils import Matrix, Vector

import yarn

HERE = os.path.dirname(os.path.abspath(__file__))
BALL = os.path.join(HERE, "yarn_model", "yarn_ball.glb")
RED = (0.50, 0.21, 0.25)                        # the scan's colours are brighter than yarn next to fur: against them, red, green and blue


def wool(name, colour=None):
    """Matt yarn: with the colours of the scan, or a twisted thread in this colour."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = 0.95
    bsdf.inputs["Specular IOR Level"].default_value = 0.12
    bsdf.inputs["Sheen Weight"].default_value = 0.35
    bsdf.inputs["Sheen Roughness"].default_value = 0.5
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
    mix.inputs[0].default_value = 1.0
    if colour is None:
        paint = nt.nodes.new("ShaderNodeVertexColor")
        nt.links.new(paint.outputs[0], mix.inputs[6])
        mix.inputs[7].default_value = (*RED, 1)
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
        return mat, paint
    at = nt.nodes.new("ShaderNodeUVMap")
    xyz = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(at.outputs[0], xyz.inputs[0])
    turns = nt.nodes.new("ShaderNodeMath")                      # two strands, twisted together
    turns.operation = "MULTIPLY_ADD"
    nt.links.new(xyz.outputs[0], turns.inputs[0])
    turns.inputs[1].default_value = 2 * math.pi * yarn.LONG / (9 * yarn.THIN)
    around = nt.nodes.new("ShaderNodeMath")
    around.operation, around.inputs[1].default_value = "MULTIPLY", 4 * math.pi
    nt.links.new(xyz.outputs[1], around.inputs[0])
    nt.links.new(around.outputs[0], turns.inputs[2])
    wave = nt.nodes.new("ShaderNodeMath")
    wave.operation = "SINE"
    nt.links.new(turns.outputs[0], wave.inputs[0])
    shade = nt.nodes.new("ShaderNodeMapRange")
    for i, v in enumerate((-1.0, 1.0, 0.62, 1.12), 1):
        shade.inputs[i].default_value = v
    nt.links.new(wave.outputs[0], shade.inputs[0])
    mix.inputs[6].default_value = (*colour, 1)
    nt.links.new(shade.outputs[0], mix.inputs[7])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    return mat, None


def load(stop):
    if not os.path.isfile(BALL):
        stop(f"The ball of yarn is missing: {BALL}. yarn_model/README.md says where it comes from.")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=BALL)
    new = [o for o in bpy.data.objects if o not in before]
    ob = next(o for o in new if o.type == "MESH")
    bpy.context.view_layer.update()
    me = ob.data
    me.transform(ob.matrix_world)
    ball = bpy.data.objects.new("Yarn", me)
    bpy.context.scene.collection.objects.link(ball)
    for o in new:
        bpy.data.objects.remove(o)
    me.materials.clear()
    mat, paint = wool("Yarn")
    paint.layer_name = me.color_attributes[0].name
    me.materials.append(mat)
    return ball


def build(r, placed):
    """r: rig_model.py. placed: for every frame, how the cat is moved and turned (a matrix)."""
    import numpy as np
    SM = r.SM
    ball = load(r.stop)
    me = ball.data
    verts = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", verts)
    verts = verts.reshape(-1, 3).astype(float) * yarn.RADIUS
    me.vertices.foreach_set("co", (verts * SM).astype(np.float32).ravel())
    me.update()
    shape = verts[:, (0, 2, 1)] * (1, 1, -1)                    # as (ahead -, up, to the near side)
    shape = shape[np.linalg.norm(shape, axis=1) > 0.93 * yarn.RADIUS]

    def place(t, point):                                        # from within the cat into the picture
        i = math.floor(t)
        a, b = (placed[k + r.CLIP_AT] @ r.W3(*point) for k in (i, i + 1))
        at = a.lerp(b, t - i) / SM
        return at.x, at.z, -at.y
    way, lies, held, loose = yarn.play(place)
    swap = np.array(((1, 0, 0), (0, 0, 1), (0, -1, 0)), float)  # Blender's axes -> (ahead -, up, near)
    ball.rotation_mode = "QUATERNION"
    curve = bpy.data.curves.new("Thread", "CURVE")
    curve.dimensions, curve.bevel_depth, curve.bevel_resolution, curve.resolution_u = "3D", yarn.THIN * SM, 2, 4
    line = curve.splines.new("NURBS")
    line.points.add(yarn.KNOTS - 1)
    line.use_endpoint_u, line.order_u = True, 4
    thread = bpy.data.objects.new("Thread", curve)
    bpy.context.scene.collection.objects.link(thread)
    colours = np.empty(len(me.color_attributes[0].data) * 4, np.float32)
    me.color_attributes[0].data.foreach_get("color", colours)
    mean = np.median(colours.reshape(-1, 4)[:, :3], axis=0) * RED
    curve.materials.append(wool("Thread", tuple(float(c) for c in mean))[0])
    knots = []
    for i in range(yarn.KNOTS):
        e = bpy.data.objects.new(f"Knot{i:02d}", None)
        e.empty_display_size = 0.002
        bpy.context.scene.collection.objects.link(e)
        knots.append(e)
        line.points[i].co = (0, 0, 0, 1)
        hook = thread.modifiers.new(e.name, "HOOK")
        hook.object = e
        hook.vertex_indices_set([i])
    away, spots = Vector((60.0, 0, 0)), {}
    for f in range(r.TOTAL + 2):
        i = min(max(f, 1), len(way)) - 1
        t = f - r.CLIP_AT
        gone = t >= yarn.AWAY                                   # play.html goes on with the first frames of this video
        at = np.array(way[i])
        low = -(lies[i][1] @ shape.T).min()                     # it isn't quite round: so high is its middle when it lies on the floor
        at[1] = low + (max(low, at[1]) - low) * (held[i] if t <= yarn.HELD[2] else 1)
        shift = -yarn.comes(f) if 1 <= f <= yarn.ALONE else 0.0
        spots[f] = at[0] + shift, at[1], at[2]
        ball.location = away if gone else r.W3(*spots[f])
        turn = swap.T @ lies[i] @ swap
        ball.rotation_quaternion = Matrix(turn.tolist()).to_quaternion()
        ball.keyframe_insert("location", frame=f)
        ball.keyframe_insert("rotation_quaternion", frame=f)
        for e, p in zip(knots, loose[i]):
            e.location = away if gone else r.W3(p[0] + shift, p[1], p[2])
            e.keyframe_insert("location", frame=f)
    for ob in (ball, *knots):                                   # nothing in between: a quaternion may change its sign
        for c in r.all_curves(ob):
            for k in c.keyframe_points:
                k.interpolation = "CONSTANT"
    return spots
