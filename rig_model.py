"""Rig a sculpted cat model (see model/README.md) and walk it with the cat44 gait.

cat44 is an earlier 2D cat of this project, drawn in the browser; catrig.py is its walk, ported to Python.

    blender -b --python rig_model.py -- --render                 side view, 208 frames and its two videos
    blender -b --python rig_model.py -- --cinematic --render     orbiting camera, 312 frames and its two videos
    blender -b --python rig_model.py -- --pause --render         side view with a stop and a look at the viewer, 416 frames
    blender -b --python rig_model.py -- --sit --render           side view with a sit-down, 520 frames
    blender -b --python rig_model.py -- --stills 1,14,27,40      single pictures
or use the window: render_ui.pyw (Windows)

How the walk is transferred:
  * The skeleton sits on the mesh's own joints, found by slicing the mesh (FORE, HIND, SPINE, TAIL).
  * Body: cat44's bob and pitch (calmer: bob 1, pitch 1.5) move the torso as one rigid piece.
  * Paws follow cat44's footfalls, scaled by K mesh units per cat44 px: same timing, swing,
    lift and paw roll. Each leg is then solved with the mesh's own bone lengths, so no bone stretches.
  * Tail: its own curve and moods (tail.py), laid along the mesh tail's bone lengths.
  * Head: steadied against the body pitch (cat44's head gimbal).
On top of that: particle fur (fur_maps), eyes, eyelids and whiskers (add_eyes, add_lids, add_whiskers).
"""
import argparse
from array import array
import math
import glob
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
import traceback

import bpy
from mathutils import Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import catrig  # noqa: E402
import pause  # noqa: E402
import sit  # noqa: E402
import tail  # noqa: E402

MODEL = os.path.join(HERE, "model")
MODEL_VERTS = 35290         # the landmarks below were measured on this one mesh
MODEL_SCALE = 0.22613616    # units of the original OBJ -> mesh units used below



def stop(why):
    """End here with one plain line that says what is wrong. The progress window shows that line."""
    print("ERROR:", why, flush=True)
    sys.exit(1)


# Checked before anything is built, because a mistyped option should not surface after the last frame.
def size(text):
    m = re.fullmatch(r"([1-9]\d+)x([1-9]\d+)", text.lower())
    if not m or int(m[1]) % 2 or int(m[2]) % 2:
        raise argparse.ArgumentTypeError(f"'{text}' is not a size in even numbers, like 1280x720")
    return int(m[1]), int(m[2])


def count(text):
    if not text.isdigit() or int(text) < 1:
        raise argparse.ArgumentTypeError(f"'{text}' is not a whole number from 1 up")
    return int(text)


def colour(text):
    if not re.fullmatch(r"#?[0-9a-fA-F]{6}", text):
        raise argparse.ArgumentTypeError(f"'{text}' is not a colour like 00ff00")
    return text.lstrip("#")


ap = argparse.ArgumentParser()
ap.error = stop
ap.add_argument("--stills", type=lambda t: [count(f) for f in t.split(",")], default=[],
                help="frame numbers, like 1,27: just these, as pictures")
ap.add_argument("--render", action="store_true")
ap.add_argument("--res", type=size, default="1280x720")
ap.add_argument("--samples", type=count, default=20)
ap.add_argument("--coat", default="brown", choices=["brown", "ginger"],
                help="brown = re-tint the ginger texture toward a brown mackerel tabby (see COATS)")
ap.add_argument("--cam", type=float, default=12, help="camera yaw in degrees from pure profile")
ap.add_argument("--out", default=os.path.join(HERE, "renders", "model"))
ap.add_argument("--save", default="")
ap.add_argument("--cinematic", action="store_true",
                help="orbit camera around the cat (3 walk loops, 10.4 s) instead of the fixed side view")
ap.add_argument("--pause", action="store_true",
                help="side view for play.html?walk=1: one plain walk loop, then three in which the cat stops and looks")
ap.add_argument("--sit", action="store_true",
                help="side view for play.html?walk=1: one plain walk loop, then four in which the cat sits down and looks")
ap.add_argument("--fur", type=int, default=1, help="0 = no particle fur (the painted texture only)")
ap.add_argument("--hairs", type=count, default=22000, help="parent hairs; each gets 20 children")
ap.add_argument("--green", type=colour, default="00ff00", help="chroma-key colour of the MP4, hex RRGGBB "
                "(00ff00 is the player's green and OBS's own Green preset)")
ap.add_argument("--no-encode", action="store_true", help="--render: leave the PNG frames, make no videos")
ap.add_argument("--encode-only", action="store_true", help="only make the videos from frames already rendered")
ap.add_argument("--frames", type=count, default=0, help="quick test: render only the first N frames, into "
                "loop_test, pause_test, sit_test or cinematic_test, so the finished frames and videos stay untouched")
ap.add_argument("--resume", action="store_true", help="--render: keep the frames already there, render the missing")
ap.add_argument("--ffmpeg", default="", help="path to ffmpeg (default: PATH, then C:\\ffmpeg\\bin)")
args = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
args.out = os.path.abspath(args.out)


def find_model():
    """The mesh and its texture, wherever the download was unpacked inside model/."""
    files = [os.path.join(d, f) for d, _, names in sorted(os.walk(MODEL)) for f in sorted(names)]
    ext = lambda f: os.path.splitext(f)[1].lower()
    mesh = [f for e in (".obj", ".fbx") for f in files if ext(f) == e]
    tex = [f for f in files if ext(f) in (".jpg", ".jpeg", ".png") and "diffuse" in os.path.basename(f).lower()]
    return mesh[0] if mesh else None, tex[0] if tex else None


MESH, TEX = find_model()

SM = 0.25 / 6.33            # mesh units -> metres (withers 25 cm)
K = 0.045                   # mesh units per cat44 px of motion
BODY_DROP = 0.3             # walk a little lower than the stiff standing pose, so the legs flex
CFG = dict(catrig.CFG, bob=1.0, pitch=1.5)
FPS = 30
STRIDE_FRAMES = 52          # 2*pi / 0.06 per 1/60 s = 104.7 frames at 60 fps -> 52 at 30 fps
CYCLES = 2
FUR_LEN = 0.0165            # longest body fur, metres
WALK = STRIDE_FRAMES * CYCLES                                    # one walk loop
if args.cinematic + args.pause + args.sit > 1:
    stop("--cinematic, --pause and --sit are different videos: choose one")
SHOT = "cinematic" if args.cinematic else "pause" if args.pause else "sit" if args.sit else "loop"         # frame folder
TOTAL = WALK * dict(loop=2, cinematic=3, pause=4, sit=5)[SHOT]   # whole walk loops, so every video loops
CLIP = dict(pause=pause, sit=sit).get(SHOT)                      # the clip in which the cat stops, if there is one,
CLIP_AT = WALK + 1                                               # and the frame where it takes over from the walk
# One slow blink per video: first frame, then frames to close, rest and reopen. The cinematic's ends as the cat meets
# the camera; the side view's falls in its second walk loop, so the first can be reused around it (see main).
BLINK = (CLIP_AT + CLIP.BLINK[0], *CLIP.BLINK[1:]) if CLIP else (WALK + 20, 22, 12, 34) if SHOT == "loop" else (44, 22, 12, 34)
# Ear flicks: (first frame, ear: 1 near the camera, -1 far). In the side view it falls in the first walk loop, at a
# moment whose twin in the second loop is inside the blink, so no extra frame has to be rendered for it.
TWITCHES = dict(loop=[(48, 1)], cinematic=[(18, 1), (206, -1)])
TWITCH = [(CLIP_AT + t, side) for t, side in CLIP.TWITCH] if CLIP else TWITCHES[SHOT]
FLICK = (0, .3, .85, 1, .72, .38, .22, .42, .52, .4, .25, .13, .05, 0)          # one flick and a smaller echo, per frame
VIDEO = "cat_model_" + ("walk" if SHOT == "loop" else SHOT)
LAST = min(TOTAL, args.frames or TOTAL)
if args.frames:
    SHOT, VIDEO = SHOT + "_test", VIDEO + "_test"
if max(args.stills, default=0) > TOTAL:
    stop(f"--stills: this video has frames 1 to {TOTAL}")

# ---------------------------------------------------------------- proportions
# The sculpted cat is a barrel on short legs: its trunk takes 60 % of its height, on a lean cat it is 50 %.
LONGER = 1.4                # added to the trunk between the front and back legs (mesh units: 5.5 cm)
TRUNK = (-1.0, 2.1)         # where the length is added
RISE = [(-3.0, 0.6), (-1.2, 0.66), (0.2, 0.7), (1.7, 0.92), (3.6, 0.9)]                 # how far the belly line goes up, by u
BACK = [(-1.9, 0.0), (-1.1, 0.06), (0.2, -0.04), (2.0, 0.2), (3.0, 0.14), (3.9, 0.04)]  # and the line of the back
SLIM = [(-3.6, 0.12), (-0.8, 0.12), (1.2, 0.22), (2.6, 0.10), (3.6, 0.06), (4.2, 0.0)]  # share of the width taken off
CHEST = 0.32                # how much of the chest in front of the legs goes
NECK = 0.36                 # the neck is carried this much lower and further forward than sculpted (radians)
HEAD = 1.0                  # size of the head


def table(rows, at, soft=0.4):
    """A value between the rows of a table (place, value), its corners rounded."""
    return sum(between(rows, at + d * soft) for d in (-1, -0.5, 0, 0.5, 1)) / 5


def between(rows, at):
    if at <= rows[0][0]:
        return rows[0][1]
    for (a, x), (b, y) in zip(rows, rows[1:]):
        if at <= b:
            return x + (y - x) * (at - a) / (b - a)
    return rows[-1][1]


def smooth(a, b, v):
    """0 up to a, 1 from b on, eased in between (a > b falls instead)."""
    t = max(0.0, min(1.0, (v - a) / (b - a)))
    return t * t * (3 - 2 * t)


def longer(u):
    """Everything behind the trunk moves back."""
    t = max(0.0, min(1.0, (u - TRUNK[0]) / (TRUNK[1] - TRUNK[0])))
    return u + LONGER * (t + t * t * (3 - 2 * t)) / 2


def reshape(u, z, x=0.0):
    """Where a point of the sculpted cat lies on the lean one. The paws and the head stay where they are;
    between them the belly goes up, so the legs get longer and the trunk shallower."""
    hind = smooth(0.5, 2.2, u)
    low, belly, back = 0.7 + 0.5 * hind, 2.75 + 0.5 * hind, 6.15
    at = z + (5.15 - z) * smooth(3.4, 4.3, u) * smooth(3.9, 4.5, z)                     # the tail moves in one piece
    up = sum(max(0.0, min((k - low) / (belly - low), (back - k) / (back - belly)))
             for k in (at - 0.3, at - 0.1, at + 0.1, at + 0.3)) / 4
    trunk = smooth(1.6, 3.2, z) * (1 - smooth(5.3, 6.0, z) * smooth(-2.0, -2.8, u))
    front = CHEST * max(0.0, -2.2 - u) * smooth(2.4, 3.3, z) * smooth(5.9, 5.3, z)
    up = table(RISE, u) * up + table(BACK, u) * smooth(3.4, 6.0, at)
    return longer(u) + front, z + up, x * (1 - table(SLIM, u) * trunk)


# ---------------------------------------------------------------- landmarks (mesh units: y forward is -, z up, x side)
FORE = dict(scap=(-1.65, 5.8, 0.85), shoulder=(-2.5, 4.25, 1.0), elbow=(-1.95, 2.7, 0.85),
            wrist=(-2.12, 0.85, 0.9), ankle=(-2.25, 0.42, 0.9), toe=(-2.88, 0.14, 0.88))
HIND = dict(hip=(3.0, 4.45, 0.85), knee=(2.3, 2.9, 0.82), hock=(3.5, 1.85, 0.88),
            ankle=(3.12, 0.5, 0.93), toe=(2.48, 0.14, 0.95))
SPINE = dict(pelvis=(3.3, 5.1), hips=(1.6, 4.9), chest=(-1.2, 4.9), neck=(-2.0, 5.6),
             headj=(-3.25, 6.95), nose=(-4.85, 6.9))
SOLE = dict(fore=((-2.88, 0.0), (-2.6, 0.0), (-2.3, 0.02)),        # the pads' ground line, toe to heel
            hind=((2.43, 0.0), (2.75, 0.0), (3.05, 0.02)))
TAIL = [(3.7, 5.35), (4.1, 5.22), (4.6, 5.17), (5.1, 5.07), (5.6, 4.93), (6.1, 4.84), (6.6, 4.87),
        (7.1, 4.76), (7.6, 4.73), (8.1, 4.71), (8.65, 4.68)]
EAR = dict(base=(-3.3, 7.72, 0.72), tip=(-3.28, 8.5, 1.1))
PIVOT = (0.2, 4.9)
FORE, HIND = ({k: reshape(*p) for k, p in leg.items()} for leg in (FORE, HIND))
SPINE = {k: reshape(*p)[:2] for k, p in SPINE.items()}
SPINE["waist"] = tuple((a + b) / 2 for a, b in zip(SPINE["hips"], SPINE["chest"]))      # so the back can round
SOLE = {k: tuple(reshape(*p)[:2] for p in line) for k, line in SOLE.items()}
TAIL = [reshape(*p)[:2] for p in TAIL]
PIVOT = reshape(*PIVOT)[:2]

LEGS = [  # name, catrig key, kind, mesh side (+x = near the camera)
    ("fr", "nearFore", "fore", 1), ("fl", "farFore", "fore", -1),
    ("br", "nearHind", "hind", 1), ("bl", "farHind", "hind", -1),
]


def W3(u, z, x=0.0):
    """mesh (y, z, x) -> Blender world: forward is -X, up +Z, and -Y is toward the camera."""
    return Vector((u * SM, -x * SM, z * SM))


# ---------------------------------------------------------------- 2D helpers in (u, v) = (mesh y, -z), like cat44's (x, y)
def uv(p):
    return (p[0], -p[1])


def add(a, b, k=1.0):
    return (a[0] + b[0] * k, a[1] + b[1] * k)


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1])


def rot(v, a):
    c, s = math.cos(a), math.sin(a)
    return (v[0] * c - v[1] * s, v[0] * s + v[1] * c)


def length(v):
    return math.hypot(*v)


def unit(v):
    d = length(v) or 1e-9
    return (v[0] / d, v[1] / d)


def P(d):
    return (d["x"], d["y"])


def ik2(root, target, l1, l2, pole):
    """Two-bone IK in 2D; the joint bends toward `pole` (a direction), or to one side of the leg (1 or -1)."""
    d = sub(target, root)
    dist = min(max(length(d), abs(l1 - l2) + 1e-4), (l1 + l2) * 0.999)
    base = math.atan2(d[1], d[0])
    a = math.acos(max(-1, min(1, (l1 * l1 + dist * dist - l2 * l2) / (2 * l1 * dist))))
    best = None
    for s in (1, -1) if isinstance(pole, tuple) else (pole,):
        j = add(root, (math.cos(base + s * a), math.sin(base + s * a)), l1)
        score = (j[0] - root[0]) * pole[0] + (j[1] - root[1]) * pole[1] if isinstance(pole, tuple) else 0
        if best is None or score > best[0]:
            best = (score, j)
    end = add(root, unit(d), dist)
    return best[1], end


# ---------------------------------------------------------------- the walk, transferred onto the mesh
def cycle_refs():
    """Per-leg ankle reference (mean x over the stride, stance height) and the mean body pose."""
    n = 120
    poses = [catrig.pose(2 * math.pi * i / n, CFG) for i in range(n)]
    refs = {}
    for _, key, _, _ in LEGS:
        xs = [p[key]["ankle"]["x"] for p in poses]
        ys = [p[key]["ankle"]["y"] for p in poses]
        refs[key] = (sum(xs) / n, max(ys))
    mid = [((p["withers"]["x"] + p["pelvis"]["x"]) / 2, (p["withers"]["y"] + p["pelvis"]["y"]) / 2) for p in poses]
    ang = [math.atan2(p["pelvis"]["y"] - p["withers"]["y"], p["pelvis"]["x"] - p["withers"]["x"]) for p in poses]
    head = [P(p["head"]) for p in poses]
    return refs, (sum(m[0] for m in mid) / n, sum(m[1] for m in mid) / n), sum(ang) / n, \
        (sum(h[0] for h in head) / n, sum(h[1] for h in head) / n)


REFS, MID0, ANG0, HEAD0 = cycle_refs()
GLANCE = (math.radians(22), math.radians(34))   # how far neck and head turn to look at the viewer


def rest_joints():
    J = {}
    for name, _, kind, side in LEGS:
        for j, (u, z, x) in (FORE if kind == "fore" else HIND).items():
            J[f"{name}_{j}"] = W3(u, z, x * side)
    for j, (u, z) in SPINE.items():
        J[j] = W3(u, z)
    for i, (u, z) in enumerate(TAIL):
        J[f"tail{i}"] = W3(u, z)
    return J


TURNS = {}                  # the turn of each tail bone in the pose worked out last, while the cat sits


def pose_joints(phase, t=None, straight=False):
    """Every joint at a gait phase. t: frames into the stop (pause.py or sit.py), or None while the cat simply walks.
    straight: with the tail as it was sculpted, straight back."""
    pace, paws, swapped, glance, now = 1.0, None, None, 0.0, None
    if t is not None:
        pace, paws, glance = CLIP.STOP.pace(t), CLIP.STOP.paws(t), CLIP.glance(t)
        swapped = dict(paws, FR=paws["FL"], FL=paws["FR"])
        now = sit.state(t) if args.sit else None
    c = catrig.pose(phase, CFG, pace=pace, paws=paws)
    half = catrig.pose(phase + math.pi, CFG, pace=pace, paws=swapped)
    J = {}
    # rigid body: cat44's pitch (about the mid-body) and bob, plus the lowered stance
    mid = ((c["withers"]["x"] + c["pelvis"]["x"]) / 2, (c["withers"]["y"] + c["pelvis"]["y"]) / 2)
    da = math.atan2(c["pelvis"]["y"] - c["withers"]["y"], c["pelvis"]["x"] - c["withers"]["x"]) - ANG0
    breath = 0.016 * (1 - pace) * math.sin(phase * 0.5)                                # seen only while it stands
    shift = ((mid[0] - MID0[0]) * K * 0.3, (mid[1] - MID0[1]) * K + BODY_DROP - breath)
    piv = uv(PIVOT)

    def body(p2):
        return add(add(piv, rot(sub(p2, piv), da)), shift)

    front, rear, d = body, body, now["down"] if now else 0.0
    if now:
        tip = {k: math.radians(v) * d for k, v in sit.PITCH.items()}
        sh0 = body(uv(FORE["shoulder"]))
        sh1 = add(add(sh0, sit.SHOULDER, d), sit.FORTH, now["lean"])

        def front(p2):                                        # the rib cage turns about the shoulders
            return add(sh1, rot(sub(body(p2), sh0), tip["chest"]))
        back = {j: front(uv(SPINE[j])) for j in ("chest", "neck")}
        for a, b, k in (("chest", "waist", "loin"), ("waist", "hips", "waist"), ("hips", "pelvis", "hips")):
            back[b] = add(back[a], rot(sub(body(uv(SPINE[b])), body(uv(SPINE[a]))), tip[k]), 1 - (1 - sit.SQUASH) * d)
        pe0 = body(uv(SPINE["pelvis"]))

        def rear(p2):                                         # and the pelvis follows the end of the back
            return add(back["pelvis"], rot(sub(body(p2), pe0), tip["hips"]))
    for j in ("pelvis", "hips", "waist", "chest", "neck"):
        J[j] = back[j] if now else body(uv(SPINE[j]))
    # head and neck: steadied against the pitch, a slight nod
    nod = pace * 0.025 * math.sin(phase * 2 + 1.0)
    hv = ((c["head"]["y"] - HEAD0[1]) * K * 0.5)
    neck_up = math.radians(sit.NECK_UP) * now["head"] if now else 0.0
    neck_v = rot(sub(uv(SPINE["headj"]), uv(SPINE["neck"])), da * 0.25 - NECK + neck_up)
    # looking around: a slow, uneven side-to-side turn with a soft bounce on each step.
    # Every frequency is a multiple of 0.5 per stride, so it repeats exactly over the 2-stride loop.
    look = 0.75 * math.sin(phase * 0.5 + 0.3) + 0.35 * math.sin(phase * 1.5 + 1.1)
    side = (look + pace * 0.18 * math.sin(phase * 2 + 0.5)) * (1 - glance)
    nod += 0.04 * math.sin(phase + 2.0)                        # glance a little up and down while looking
    headj = add(add(J["neck"], neck_v), (0, -shift[1] * 0.5 + hv))
    J["headj"] = (headj, 0.16 * side)
    J["nose"] = (add(headj, rot(sub(uv(SPINE["nose"]), uv(SPINE["headj"])), nod - 0.24 + 0.07 * glance)), 0.42 * side)
    if glance:                                                 # turn to the viewer: the neck first, the head the rest
        def turned(base, tip, angle):
            (u0, v0), x0 = base
            (u1, v1), x1 = tip
            du, dx = u1 - u0, x1 - x0
            return (u0 + du * math.cos(angle) + dx * math.sin(angle), v1), x0 - du * math.sin(angle) + dx * math.cos(angle)
        neck, tips = (J["neck"], 0.0), (J["headj"], J["nose"])
        J["headj"], J["nose"] = (turned(neck, tip, glance * GLANCE[0]) for tip in tips)
        J["nose"] = turned(J["headj"], J["nose"], glance * GLANCE[1])
    # legs
    xs = {}
    for name, key, kind, side in LEGS:
        L = FORE if kind == "fore" else HIND
        leg = c[key]
        ax, ay = REFS[key]
        r_ank, r_toe = uv(L["ankle"]), uv(L["toe"])
        rise = leg["ankle"]["y"] - ay
        if key == "farFore":                       # cat44's far leg is short of reach in the air and drops 6 mm as it
            rise = half["nearFore"]["ankle"]["y"] - REFS["nearFore"][1]      # lands: use the near one's height
        A = add(r_ank, ((leg["ankle"]["x"] - ax) * K, rise * K))
        # rolling onto the toes lifts the ankle: without this the toes would dip through the floor at lift-off
        low = max(add(A, rot(sub(uv(s), r_ank), leg["pawAngle"]))[1] for s in SOLE[kind])
        A = add(A, (0, -0.5 * (low + math.hypot(low, 0.02))))
        T = add(A, rot(sub(r_toe, r_ank), leg["pawAngle"]))
        if kind == "fore":
            top, root, mid_j, end_j = "scap", "shoulder", "elbow", "wrist"
            pole = (1.0, 0.25)                     # elbow points back
            cat_end = P(leg["wrist"])
        else:
            top, root, mid_j, end_j = None, "hip", "knee", "hock"
            pole = (-1.0, 0.25)                    # stifle points forward
            cat_end = P(leg["hock"])
        r_root, r_mid, r_end = uv(L[root]), uv(L[mid_j]), uv(L[end_j])
        E = add(A, unit(sub(cat_end, P(leg["ankle"]))), length(sub(r_end, r_ank)))
        R = (front if kind == "fore" else rear)(r_root)
        out_x = 0.0
        if now and kind == "hind":                            # the feet step forward and lie down flat, the knees fold
            paw = leg["paw"]
            s = math.sin(math.pi * paw["s"]) * paw["size"] if paw["inAir"] else 0.0
            roll = -0.6 * s
            A2 = add(r_ank, ((paw["x"] - ax) * K, (paw["y"] - catrig.GROUND_Y) * K))
            low = max(add(A2, rot(sub(uv(q), r_ank), roll))[1] for q in SOLE[kind])
            A2 = add(A2, (0, -0.5 * (low + math.hypot(low, 0.02))))
            stand, lie = math.atan2(-18 - 11 * s, 5 - 6 * s), math.radians(sit.FOOT)
            e0 = math.atan2(E[1] - A[1], E[0] - A[0])
            ang = e0 + (stand - e0) * now["far"]
            ang += (lie - ang) * now["heels"][side]
            A = add(A, sub(A2, A), now["far"])
            E = add(A, (math.cos(ang), math.sin(ang)), length(sub(r_end, r_ank)))
            T = add(A, rot(sub(r_toe, r_ank), leg["pawAngle"] + (roll - leg["pawAngle"]) * now["far"]))
            pole = 1                                          # the knee stays in front of the leg however far it folds
            out_x = sit.KNEE_OUT * d
        Mj, E2 = ik2(R, E, length(sub(r_mid, r_root)), length(sub(r_end, r_mid)), pole)
        if now and kind == "hind":                            # hip on the heel: no triangle left, so the thigh is guided
            near = 1 - smooth(0.7, 1.9, length(sub(E, R)))
            a = math.atan2(-(Mj[1] - R[1]), -(Mj[0] - R[0]))
            a += (math.radians(sit.THIGH) - a) * near
            Mj, E2 = add(R, (-math.cos(a), -math.sin(a)), length(sub(r_mid, r_root))), E
        pts = {root: R, mid_j: Mj, end_j: E2, "ankle": A, "toe": T}
        if top:
            pts[top] = front(uv(L[top]))
        for j, p2 in pts.items():
            J[f"{name}_{j}"] = (p2, (L[j][2] + out_x * dict(knee=1.0, hip=0.35).get(j, 0.0)) * side)
    # tail: the curve of tail.py, along the mesh tail's lengths
    mt = [uv(p) for p in TAIL]
    seg = [length(sub(mt[i + 1], mt[i])) for i in range(len(mt) - 1)]
    at, x, done = rear(mt[0]), 0.0, 0.0
    J["tail0"] = (at, x)
    for i, L in enumerate(seg):
        s = (done + L / 2) / sum(seg)
        up, side = (math.radians(a) for a in tail.angles(s, phase / (2 * math.pi) * STRIDE_FRAMES, None if now else t, pace))
        if now:                                               # down to the floor and around the near side, without twisting
            drop, wrap, tap = sit.tail(s, t)
            rest = W3(*TAIL[i + 1]) - W3(*TAIL[i])
            stand = Vector((math.cos(up - da) * math.cos(side), -math.sin(side), math.sin(up - da) * math.cos(side)))
            q0 = rest.rotation_difference(stand)
            low, yaw = between(sit.TAIL_LOW, s) + 0.7 * tap, math.radians(table(sit.TAIL_YAW, s, 0.06)) * wrap
            slope = (low + at[1]) / L / (1 + sit.HANG * (1 - d))         # it hangs in a soft slope from a raised rump
            fall = max(-1.2, min(1.2, math.asin(max(-1.0, min(1.0, slope)))))
            q1 = Quaternion((0, 0, 1), -yaw) @ Quaternion((0, 1, 0), -fall) @ rest.rotation_difference(Vector((1, 0, 0)))
            if q0.dot(q1) < 0:
                q1 = -q1
            q = q0.slerp(q1, drop)
            way = q @ rest.normalized()
            TURNS[i] = q
            at, x = (at[0] + way.x * L, at[1] - way.z * L), x - way.y * L
        else:
            at, x = add(at, rot((math.cos(up) * math.cos(side), -math.sin(up) * math.cos(side)), da), L), x + L * math.sin(side)
        done += L
        J[f"tail{i + 1}"] = (body(mt[i + 1]), 0.0) if straight else (at, x)
    # to world
    out = {}
    for k, v in J.items():
        if isinstance(v[0], tuple):
            (u, vv), x = v
        else:
            (u, vv), x = v, 0.0
        out[k] = W3(u, -vv, x)
    return out


def joints_at(f):
    """The cat in frame f of this video. Counting within the walk loop makes repeated frames exactly equal.
    Frame 0 is not part of the video. The hair is grown on it, so there the tail is straight: combed on a bent tail,
    the strands would stand out at the bend."""
    return pose_joints(2 * math.pi * (max(0, f - 1) % WALK) / STRIDE_FRAMES,
                       f - CLIP_AT if CLIP and f >= CLIP_AT else None, straight=f == 0)


BONES = [("hips", "pelvis", "hips"), ("loin", "hips", "waist"), ("chest", "waist", "chest"), ("neck", "neck", "headj"),
         ("head", "headj", "nose"), ("spine_front", "chest", "neck")]
for _name, _, _kind, _ in LEGS:
    if _kind == "fore":
        BONES += [(f"{_name}_scap", f"{_name}_scap", f"{_name}_shoulder"), (f"{_name}_upper", f"{_name}_shoulder", f"{_name}_elbow"),
                  (f"{_name}_lower", f"{_name}_elbow", f"{_name}_wrist"), (f"{_name}_pastern", f"{_name}_wrist", f"{_name}_ankle"),
                  (f"{_name}_paw", f"{_name}_ankle", f"{_name}_toe")]
    else:
        BONES += [(f"{_name}_upper", f"{_name}_hip", f"{_name}_knee"), (f"{_name}_lower", f"{_name}_knee", f"{_name}_hock"),
                  (f"{_name}_meta", f"{_name}_hock", f"{_name}_ankle"), (f"{_name}_paw", f"{_name}_ankle", f"{_name}_toe")]
for _i in range(len(TAIL) - 1):
    BONES.append((f"tail_{_i}", f"tail{_i}", f"tail{_i + 1}"))


# ---------------------------------------------------------------- scene building
def import_model():
    from mathutils import Matrix
    if MESH.lower().endswith(".obj"):
        bpy.ops.wm.obj_import(filepath=MESH, forward_axis="Y", up_axis="Z")
    else:
        bpy.ops.import_scene.fbx(filepath=MESH)
    ob = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    if len(ob.data.vertices) != MODEL_VERTS:
        stop(f"{MESH} has {len(ob.data.vertices)} vertices instead of {MODEL_VERTS}: this is another cat, "
             "and the skeleton would not fit it. See model/README.md.")
    if MESH.lower().endswith(".obj"):
        ob.matrix_world = Matrix.Diagonal((-MODEL_SCALE, MODEL_SCALE, MODEL_SCALE, 1))
    ob.matrix_world = Matrix.Rotation(-math.pi / 2, 4, "Z") @ Matrix.Scale(SM, 4) @ ob.matrix_world
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for o in list(bpy.data.objects):
        if o is not ob:
            bpy.data.objects.remove(o)
    ob.name = "Cat"
    bpy.ops.object.shade_smooth()
    return ob


# ---------------------------------------------------------------- face
# The sculpted mouth is an arch with its corners down, which looks grumpy. Per half-width: the height of the upper lip's
# edge, and where it goes instead (mesh units): down from the nose, then nearly level. Corners that turn up look like a smile.
LIP = [(0.0, 6.655, 6.62), (0.1, 6.625, 6.56), (0.2, 6.565, 6.50), (0.3, 6.505, 6.445), (0.35, 6.465, 6.415),
       (0.4, 6.39, 6.38), (0.45, 6.26, 6.34)]
# The sculpted face is flat. Each line lifts (or sinks) a soft round patch on both sides: centre (u, z, half-width),
# radius, height along the skin.
RELIEF = [
    ((-4.88, 6.70, 0.20), 0.30, 0.085),         # whisker pads
    ((-4.80, 6.28, 0.0), 0.32, 0.07),           # chin
    ((-3.75, 6.55, 0.95), 0.75, 0.16),          # cheeks
    ((-4.15, 7.80, 0.42), 0.34, 0.07),          # brows
    ((-4.55, 6.98, 0.34), 0.26, -0.07),         # hollows beside the nose
]
MUZZLE = 0.13                                   # and the whole muzzle comes this much further forward


def lip(x, new=True):
    """Height of the upper lip's edge at half-width x, after lift_mouth (or before)."""
    x, k = min(abs(x), LIP[-1][0]), 2 if new else 1
    for a, b in zip(LIP, LIP[1:]):
        if x <= b[0]:
            return a[k] + (b[k] - a[k]) * (x - a[0]) / (b[0] - a[0])


def sculpt_face(cat):
    """Give the face more relief and a calm mouth. The eyes and lids stay as they are."""
    moved = []
    for v in cat.data.vertices:
        u, z, x = v.co.x / SM, v.co.z / SM, abs(v.co.y) / SM
        if u > -2.6 or z < 5.6:
            continue
        old, n = lip(x, new=False), v.normal
        near = smooth(0.55, 0.0, z - old) if z > old else smooth(0.5, 0.0, old - z)
        dz = (lip(x) - old) * near * smooth(0.85, 0.45, x) * smooth(-3.8, -4.35, u)
        eye = math.dist((u, z, x), EYE_C)
        free = smooth(EYE_R + 0.1, EYE_R + 0.4, eye)
        out = sum(h * smooth(r, 0.0, math.dist((u, z, x), c)) for c, r, h in RELIEF) * free
        ahead = -MUZZLE * smooth(-4.1, -4.85, u) * smooth(5.9, 6.35, z) * smooth(7.5, 7.0, z) * free
        moved.append((v, Vector((ahead, 0, dz)) + n * out))
    for v, by in moved:                                           # afterwards: every step above needs the old shape
        v.co += by * SM


def nose_pad(co):
    """1 on the bare nose leather, 0 on the fur around it."""
    u, z, x = co.x / SM, co.z / SM, abs(co.y) / SM
    wide = 0.05 + 0.17 * smooth(6.86, 6.94, z)
    return smooth(6.85, 6.88, z) * smooth(7.075, 7.045, z) * smooth(wide + 0.02, wide - 0.015, x) * smooth(-4.78, -4.84, u)


def lips(co):
    """1 on the dark line of the mouth, 0 away from it."""
    u, z, x = co.x / SM, co.z / SM, abs(co.y) / SM
    below = lip(x) - z
    return smooth(-0.03, 0.0, below) * smooth(0.13, 0.08, below) * smooth(0.5, 0.45, x) * smooth(-4.2, -4.3, u)


def tune_coat(cat, lids):
    """A second UV map used as two numbers per point (hair strands inherit UVs, not plain attributes):
    x = extra brightness, because the texture is painted almost black inside the back legs (and less on the tail tip);
    y = what the dark rim painted round the eyes lacks to match the coat, added only while the eyes are shut."""
    from mathutils.kdtree import KDTree
    me = cat.data
    img = bpy.data.images.load(TEX, check_existing=True)
    W, H = img.size
    px = array("f", bytes(4 * 4 * W * H))
    img.pixels.foreach_get(px)
    base = me.uv_layers["UVMap"].data
    lum = [0.0] * len(me.vertices)
    for lp in me.loops:
        q = 4 * (int(base[lp.index].uv.y % 1 * H) * W + int(base[lp.index].uv.x % 1 * W))
        lum[lp.vertex_index] = sum(k * px[q + i] ** 2.2 for i, k in enumerate((0.2126, 0.7152, 0.0722)))
    rim = KDTree(sum(len(r) for r in lids.values()))
    for r in lids.values():
        for i in r:
            rim.insert(me.vertices[i].co, i)
    rim.balance()
    far = [rim.find(v.co)[2] / SM for v in me.vertices]
    coat = KDTree(sum(0.17 < d < 0.34 for d in far))
    for i, d in enumerate(far):
        if 0.17 < d < 0.34:
            coat.insert(me.vertices[i].co, i)
    coat.balance()
    skin = KDTree(len(me.vertices))
    for v in me.vertices:
        skin.insert(v.co, v.index)
    skin.balance()
    hollow = ear_inside(cat)
    tune = []
    was = me.attributes["sculpted"].data
    for v in me.vertices:
        u, z, x = was[v.index].vector
        x, side = abs(x), 1 if x > 0 else -1
        inner = smooth(0.0, 0.5, v.normal.y * side)               # faces the other leg
        under = smooth(0.1, 0.6, -v.normal.z) * smooth(2.4, 3.0, z)
        more = max(inner, under) * smooth(1.2, 2.0, u) * smooth(5.1, 4.3, z) * smooth(0.3, 0.9, z)
        if more > 0.01:                                           # up to the brightness of the outside, stripes kept
            near = skin.find_n(v.co, 60)
            more *= min(3.0, max(0.0, 0.11 * len(near) / sum(lum[i] for _, i, _ in near) - 1))
        ear = ear_part(v.co)
        if ear:                                                   # the wisps inside are pale, the back a little lighter
            wisp = ear_wisp(v)
            more = 0.35 * ear * (1 - wisp) + wisp * min(20.0, max(0.0, 0.32 / max(lum[v.index], 0.01) - 1))
        if u > 7.0 and z > 4.0:                                   # a tabby's dark tail tip
            more = -TAIL_TIP[args.coat] * smooth(7.35, 8.0, u)
        if u < -4.2 and 6.0 < z < 6.9 and x < 0.55:               # the mouth line ends before it turns down
            fade = max(smooth(0.31, 0.39, x), smooth(0.06, 0.12, lip(x) - z)) * smooth(0.25, 0.18, abs(lip(x) - 0.05 - z))
            more = fade * min(30.0, max(0.0, 0.3 / max(lum[v.index], 0.008) - 1))
            if z > lip(x) + 0.01:                                 # and a fine line runs up from it to the nose
                more = -0.7 * smooth(0.022, 0.006, x)
        if u < -3.6 and z > 5.9:                                  # a tabby's paler muzzle, chin and eye surrounds,
            eye = math.dist((u, z, x), EYE_C) - EYE_R             # brightened in proportion, so the markings stay
            pads = smooth(6.90, 6.78, z) * smooth(-4.45, -4.75, u) * smooth(0.03, 0.08, x) * (z > lip(x))
            chin = smooth(lip(x) - 0.12, lip(x) - 0.2, z) * smooth(-4.2, -4.5, u)
            more += 0.45 * pads + 0.35 * chin + 0.55 * smooth(0.05, 0.10, eye) * smooth(0.24, 0.12, eye)
        ring = 0.0
        if far[v.index] < 0.16:
            around = coat.find_n(v.co, 8)
            ring = smooth(0.16, 0.06, far[v.index]) * max(0.0, sum(lum[i] for _, i, _ in around) / 8 - lum[v.index])
        tune.append((more, ring))
    pad = me.attributes.new("nose", "FLOAT", "POINT")
    pad.data.foreach_set("value", [nose_pad(v.co) for v in me.vertices])
    act = me.uv_layers.active_index
    layer = me.uv_layers.new(name="Tune", do_init=False)
    for lp in me.loops:
        layer.data[lp.index].uv = tune[lp.vertex_index]
    me.uv_layers.active_index = act


# Coat colour by the brightness of the painted texture (linear luminance): stripes, coat, highlights. The painted hair
# and stripes stay; only the colours are chosen here.
COATS = {
    # brown mackerel tabby: black-brown stripes, grey-brown agouti, cream highlights
    "brown": [(0.0, (22, 18, 15)), (0.045, (36, 29, 23)), (0.1, (74, 61, 48)), (0.18, (124, 108, 88)),
              (0.3, (170, 154, 128)), (0.5, (220, 208, 184))],
    # the texture's own ginger, a little less saturated: light bouncing between the strands deepens the colour again
    "ginger": [(0.0, (34, 18, 11)), (0.045, (92, 52, 32)), (0.1, (134, 82, 50)), (0.18, (166, 118, 80)),
               (0.3, (194, 158, 124)), (0.5, (226, 208, 188))],
}
TAIL_TIP = dict(brown=0.62, ginger=0.3)         # how much darker the tip of the tail is
NOSE = dict(brown=(114, 80, 72), ginger=(176, 116, 100))


def coat_color(nt, eye_rim=False):
    """Texture -> coat colour, shared by the skin and the fur. Returns (colour socket, texture node).
    Hair strands take the UV of the point they grow from, so each strand gets its stripe's colour."""
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(TEX, check_existing=True)
    uvn = nt.nodes.new("ShaderNodeUVMap")
    uvn.uv_map = "UVMap"
    nt.links.new(uvn.outputs["UV"], tex.inputs["Vector"])
    lum = nt.nodes.new("ShaderNodeRGBToBW")
    nt.links.new(tex.outputs["Color"], lum.inputs["Color"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    tuv = nt.nodes.new("ShaderNodeUVMap")                         # see tune_coat; 0, 0 on the eyelids, which lack it
    tuv.uv_map = "Tune"
    xy = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tuv.outputs["UV"], xy.inputs["Vector"])

    def math_node(op, a, b, c=None):
        m = nt.nodes.new("ShaderNodeMath")
        m.operation = op
        for i, v in enumerate((a, b, c)):
            if hasattr(v, "node"):
                nt.links.new(v, m.inputs[i])
            elif v is not None:
                m.inputs[i].default_value = v
        return m.outputs["Value"]
    val = math_node("MULTIPLY_ADD", lum.outputs["Val"], xy.outputs["X"], lum.outputs["Val"])
    if eye_rim:
        shut = nt.nodes.new("ShaderNodeValue").outputs["Value"]
        for f in lid_frames():
            shut.default_value = blink(f)
            shut.keyframe_insert("default_value", frame=f)
        val = math_node("ADD", val, math_node("MULTIPLY", xy.outputs["Y"], shut))
    nt.links.new(val, ramp.inputs["Fac"])
    stops = COATS[args.coat]
    el = ramp.color_ramp.elements
    while len(el) < len(stops):
        el.new(0.5)
    for e, (pos, c) in zip(el, stops):
        e.position = pos
        e.color = tuple((v / 255) ** 2.2 for v in c) + (1.0,)
    return ramp.outputs["Color"], tex


def coat_material():
    m = bpy.data.materials.new("Coat")
    m.use_nodes = True
    nt = m.node_tree
    bs = nt.nodes["Principled BSDF"]
    col, tex = coat_color(nt, eye_rim=True)
    # the nose is bare leather: its own colour, with the texture's light and dark
    pad = nt.nodes.new("ShaderNodeAttribute")
    pad.attribute_name = "nose"
    shade = nt.nodes.new("ShaderNodeValToRGB")
    lum = nt.nodes.new("ShaderNodeRGBToBW")
    nt.links.new(tex.outputs["Color"], lum.inputs["Color"])
    nt.links.new(lum.outputs["Val"], shade.inputs["Fac"])
    for e, (pos, c) in zip(shade.color_ramp.elements, ((0.01, (20, 12, 11)), (0.22, NOSE[args.coat]))):
        e.position = pos
        e.color = tuple((v / 255) ** 2.2 for v in c) + (1.0,)
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    nt.links.new(pad.outputs["Fac"], mix.inputs["Factor"])
    nt.links.new(col, mix.inputs["A"])
    nt.links.new(shade.outputs["Color"], mix.inputs["B"])
    nt.links.new(next(o for o in mix.outputs if o.type == "RGBA"), bs.inputs["Base Color"])
    # fur-like response: matte, soft sheen at grazing angles, a little light under the surface
    bs.inputs["Roughness"].default_value = 0.78
    for name, val in (("Sheen Weight", 0.22), ("Sheen Roughness", 0.5), ("Subsurface Weight", 0.06),
                      ("Specular IOR Level", 0.25)):
        if name in bs.inputs:
            bs.inputs[name].default_value = val
    # the texture's own luminance as a fine bump, so the painted hair catches light
    bw = nt.nodes.new("ShaderNodeRGBToBW")
    nt.links.new(tex.outputs["Color"], bw.inputs["Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.25
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(bw.outputs["Val"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bs.inputs["Normal"])
    return m


def fur_material():
    m = bpy.data.materials.new("Fur")
    m.use_nodes = True
    nt = m.node_tree
    # A matte strand shader: the physical hair shader washed the coat out (bright scatter, grey gloss)
    bs = nt.nodes["Principled BSDF"]
    bs.inputs["Roughness"].default_value = 0.7
    bs.inputs["Specular IOR Level"].default_value = 0.05
    col, _ = coat_color(nt)
    # agouti: darker roots, full colour at the tips, and a little brightness variation per strand
    info = nt.nodes.new("ShaderNodeHairInfo")
    tone = nt.nodes.new("ShaderNodeMapRange")
    tone.inputs["To Min"].default_value = 0.8
    tone.inputs["To Max"].default_value = 1.3
    nt.links.new(info.outputs["Intercept"], tone.inputs["Value"])
    var = nt.nodes.new("ShaderNodeMapRange")
    var.inputs["To Min"].default_value = 0.85
    var.inputs["To Max"].default_value = 1.15
    nt.links.new(info.outputs["Random"], var.inputs["Value"])
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    nt.links.new(tone.outputs["Result"], mul.inputs[0])
    nt.links.new(var.outputs["Result"], mul.inputs[1])
    hsv = nt.nodes.new("ShaderNodeHueSaturation")
    nt.links.new(mul.outputs["Value"], hsv.inputs["Value"])
    nt.links.new(col, hsv.inputs["Color"])
    nt.links.new(hsv.outputs["Color"], bs.inputs["Base Color"])
    return m


# Fur direction by region: (name, comb direction in world axes, lift along the skin normal). One direction for the
# whole cat would drive the strands into the skin wherever it faces forward or up.
FUR_LAY = [
    ("flank", (0.80, 0, -0.35), 0.34),              # back and down
    ("back", (0.80, 0, 0.02), 0.36),                # spine and crown: straight back
    ("front", (0.12, 0, -0.80), 0.36),              # chest and the front of the legs: down
    ("shin", (-0.35, 0, -0.70), 0.36),              # legs and paws that slope forward: down toward the toes
    ("tail", (0.85, 0, -0.12), 0.27),               # the tail, straight when it is combed: along it, a little flatter
    ("brow", (0.45, 0, 0.55), 0.34),                # forehead: up and over
    ("crown", (0.80, 0, -0.10), 0.27),              # between the ears: flat and dense, or the skin shows from behind
    ("cheek", (0.40, 0, -0.12), 0.36),              # face below the eyes: back along the cheek
    ("ear", (0.14, 0, 0.66), 0.30),                 # outside of the ears: short, up toward the tip
    ("tuft_near", (-0.16, -0.52, 0.32), 0.20),      # inside the ears: long wisps from the inner edge, outward and up
    ("tuft_far", (-0.16, 0.52, 0.32), 0.20),
    ("bridge", (0.45, 0, 0.45), 0.40),              # from the nose up between the eyes: very short, like all of the face
    ("muzzle_near", (0.28, -0.50, -0.12), 0.40),    # muzzle: outward from the nose
    ("muzzle_far", (0.28, 0.50, -0.12), 0.40),
    ("chin", (0.32, 0, -0.55), 0.40),
]
FACE = ("bridge", "muzzle_near", "muzzle_far", "chin")
FUR_THICK = {"crown": 2.5, "ear": 2.5, "tuft_near": 1.6, "tuft_far": 1.6, **dict.fromkeys(FACE, 6)}      # hairs per area, against 1 on the body
FUR_FINE = dict.fromkeys(FACE, 0.45)                             # strand width, against 1 on the body
FUR_CLUMP = {"tuft_near": 0.45, "tuft_far": 0.45}


def ear_part(co):
    """How far into the ear a rest-pose point is: 0 on the head, 1 on the ear itself. It bends with the ear bone."""
    a, b = (Vector(EAR[k]) for k in ("base", "tip"))
    p = Vector((co.x / SM, co.z / SM, abs(co.y) / SM))
    if p.x > -2.5 or p.y < 7.2:
        return 0.0
    return smooth(-0.15, 0.3, (p - a).dot((b - a).normalized())) * smooth(0.25, 0.55, p.z)


def ear_inside(cat):
    """Points on the inside of an ear: something of the same ear lies in front of them."""
    from mathutils.bvhtree import BVHTree
    me = cat.data
    bvh = BVHTree.FromPolygons([v.co for v in me.vertices], [tuple(f.vertices) for f in me.polygons])
    out = {}
    for v in me.vertices:
        if v.co.z > 7.3 * SM and v.co.x < -2.5 * SM and abs(v.co.y) > 0.3 * SM:
            n = v.normal
            tilt = [n, (n + Vector((0, 0, 0.5))).normalized(), (n - Vector((0, 0, 0.5))).normalized(),
                    (n + Vector((0, 0.5, 0))).normalized(), (n - Vector((0, 0.5, 0))).normalized()]
            hits = sum(bvh.ray_cast(v.co + n * 0.02 * SM, d, 0.75 * SM)[0] is not None for d in tilt)
            out[v.index] = hits / len(tilt)
    return out


def ear_wisp(v):
    """Where the long pale wisps grow: a strip along the front of the ear's inner edge. They sweep across the hollow."""
    z, x = v.co.z / SM, abs(v.co.y) / SM
    edge = 0.57 + (z - 8.0) * 0.85                            # the ear's inner edge at this height
    return (ear_part(v.co) * smooth(0.1, 0.5, -v.normal.x) * smooth(0.04, 0.12, x - edge) * smooth(0.4, 0.28, x - edge)
            * smooth(8.4, 8.2, z) * smooth(7.5, 7.7, z))


def fur_maps(cat, bare=()):
    """Vertex groups: where fur grows, in which direction, and how long (1 = FUR_LEN).
    Places come from the rest pose, but slopes from frame 0: the hair grows on the cat as posed there."""
    dens = {n: {} for n, _, _ in FUR_LAY}
    bpy.context.scene.frame_set(0)
    posed = cat.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices
    slope = [v.normal.copy() for v in posed]
    area = [0.0] * len(cat.data.vertices)
    for f in cat.data.polygons:
        for i in f.vertices:
            area[i] += f.area / len(f.vertices)
    leng = cat.vertex_groups.new(name="fur_length")
    lay = {n: (c, up) for n, c, up in FUR_LAY}
    hollow = ear_inside(cat)

    def clears(name, n, full=0.24):                               # 1 = hair combed this way stays out of the skin
        c, up = lay[name]
        return smooth(0.06, full, up + c[0] * n.x + c[2] * n.z)
    from mathutils.kdtree import KDTree
    eyes = KDTree(len(bare))
    for i in bare:
        eyes.insert(cat.data.vertices[i].co, i)
    eyes.balance()
    was = cat.data.attributes["sculpted"].data
    for v in cat.data.vertices:
        u, z, x = was[v.index].vector
        x = abs(x)
        d, L = 1.0, 0.52
        on_tail = smooth(3.8, 4.5, u) if z > 4.0 else 0.0
        if on_tail:                                               # fuller in the middle, slim toward the tip
            along = (longer(u) - TAIL[0][0]) / (TAIL[-1][0] - TAIL[0][0])
            L += (0.52 + 0.2 * smooth(0.0, 0.4, along) - 0.36 * smooth(0.55, 1.0, along) - L) * on_tail
        elif u < -2.6 and z > 5.9:                                # head: longer cheeks, short toward the face
            L = 0.22 + 0.28 * smooth(-4.3, -2.8, u)
            brow = smooth(7.35, 7.6, z)                           # fur starts further forward above the eyes
            d = smooth(-4.45 - 0.1 * brow, -3.95 - 0.4 * brow, u)
            face = 1 - d                                          # in front of that: the face's own fine fur
            L += (0.075 - L) * face
            L += (0.3 - L) * smooth(7.35, 7.7, z) * smooth(-2.7, -3.3, u)          # short on the crown
            ear = max(smooth(0.3, 0.72, x) * smooth(7.6, 7.85, z), smooth(8.0, 8.2, z))
            inside = ear * smooth(0.15, 0.5, max(hollow.get(v.index, 0.0), -0.6 * v.normal.x))
            L += (0.14 - L) * ear                                 # short on the ears
            outer = ear * (1 - inside) * clears("ear", slope[v.index], 0.15)
            if outer > 0.01:
                dens["ear"][v.index] = outer
            side = -1 if v.co.y > 0 else 1                        # wisps, longest at the bottom of the ear
            wisp = ear_wisp(v)
            if wisp > 0.05:
                dens["tuft_near" if side > 0 else "tuft_far"][v.index] = wisp
                L += (0.7 - 0.35 * smooth(7.8, 8.3, z) - L) * wisp
            d *= (1 - ear) * (1 - smooth(0.3, 0.7, hollow.get(v.index, 0.0)))
            off = smooth(0.03, 0.13, eyes.find(v.co)[2] / SM)     # and stays off the eyelids
            d *= off
            face *= off * (1 - nose_pad(v.co)) * (1 - lips(v.co))
            if face > 0.01 and v.index not in bare:
                n = slope[v.index]
                up = smooth(0.15, 0.5, n.z) * smooth(6.95, 7.1, z)
                down = smooth(0.0, 0.4, -n.z) * smooth(lip(x), lip(x) - 0.15, z)
                near = smooth(-0.06, 0.06, -v.co.y / SM)
                for name, part in (("bridge", up), ("chin", down), ("muzzle_near", (1 - up - down) * near),
                                   ("muzzle_far", (1 - up - down) * (1 - near))):
                    if face * part > 0.01:
                        dens[name][v.index] = face * part
        elif z < 2.6:                                             # legs, down to nearly bare paws
            L = 0.18 + 0.32 * smooth(0.5, 2.6, z)
            d = smooth(0.05, 0.3, z)
        elif u < -2.2 and z < 5.9:                                # chest ruff
            L = 0.62
        elif z < 3.3:                                             # belly
            L = 0.55
        if v.index in bare:                                       # eye sockets and lids
            d = 0.0
        n = slope[v.index]
        if z > 5.0:                                               # nape and rump fall away behind: long hair would stand off
            L *= 1 - 0.7 * smooth(0.1, 0.4, n.x) * smooth(0.2, 0.6, n.z) * smooth(-3.3, -2.7, u) * (1 - on_tail)
        if d * on_tail > 0.01:
            dens["tail"][v.index] = d * on_tail
            d *= 1 - on_tail
        w = clears("flank", n)
        steep = None                                              # takes over where `other` is too steep as well
        if u < -2.6 and z > 5.9 and n.x < 0:
            other = "brow" if z > 7.25 else "cheek"
        elif n.z > 0.3 and n.x > -0.42:
            other = "crown" if u < -2.0 and z > 7.2 else "back"
        else:
            other = "front"
            if z < 3.3:
                steep = "shin"
        keep = clears(other, n) if steep else 1.0
        for name, part in (("flank", w), (other, (1 - w) * keep), (steep, (1 - w) * (1 - keep))):
            if d * part > 0.01:
                dens[name][v.index] = d * part
        leng.add([v.index], L, "REPLACE")
    drop_specks(cat, dens)
    share = {n: sum(area[i] * w for i, w in ws.items()) for n, ws in dens.items()}   # to split the hair count
    tot = sum(a for n, a in share.items() if n not in FUR_THICK)
    for n, ws in dens.items():
        vg = cat.vertex_groups.new(name="fur_" + n)
        for i, w in ws.items():
            vg.add([i], w, "REPLACE")
    return {n: a / tot * FUR_THICK.get(n, 1) for n, a in share.items()}


def drop_specks(cat, dens, small=20):
    """A dent a few vertices wide must not get its own comb direction (it shows as a fleck): it joins the flank."""
    near = [[] for _ in cat.data.vertices]
    for e in cat.data.edges:
        a, b = e.vertices
        near[a].append(b)
        near[b].append(a)
    for name, ws in dens.items():
        todo = set(ws) if name != "flank" and name not in FUR_THICK else set()
        while todo:
            patch, stack = [], [todo.pop()]
            while stack:
                patch.append(stack.pop())
                for j in near[patch[-1]]:
                    if j in todo:
                        todo.remove(j)
                        stack.append(j)
            if len(patch) < small:
                for i in patch:
                    dens["flank"][i] = dens["flank"].get(i, 0.0) + ws.pop(i)


def add_fur(cat, bare=()):
    mat = fur_material()
    cat.data.materials.append(mat)
    share = fur_maps(cat, bare)
    for i, (name, lay, lift) in enumerate(FUR_LAY):
        fur_region(cat, mat, name, lay, lift, round(args.hairs * share[name]), seed=i)


def fur_region(cat, mat, name, lay, lift, count, seed):
    cat.modifiers.new("Fur_" + name, "PARTICLE_SYSTEM")           # after the armature, so the fur follows the skin
    psys = cat.particle_systems[-1]
    psys.seed = seed
    ps = psys.settings
    ps.type = "HAIR"
    ps.use_advanced_hair = True
    ps.count = count
    ps.child_type = "INTERPOLATED"
    ps.child_percent = 5
    ps.rendered_child_count = 20
    ps.child_length, ps.child_length_threshold = 0.62, 0.3        # soft undercoat with longer guard hairs through it
    ps.clump_factor = FUR_CLUMP.get(name, 0.12)
    ps.roughness_1 = 0.002
    ps.roughness_endpoint = 0.0025
    ps.root_radius, ps.tip_radius, ps.radius_scale = 1.0, 0.1, 0.0009 * FUR_FINE.get(name, 1)
    ps.render_step, ps.display_step = 2, 2
    ps.use_hair_bspline = True
    ps.material_slot = mat.name
    psys.vertex_group_density = "fur_" + name

    # strand length follows the emission velocity, so measure it once and rescale to FUR_LEN
    def comb(k):
        ps.normal_factor = lift * k
        ps.object_align_factor = tuple(c * k for c in lay)

    def median_len():
        ev = cat.evaluated_get(bpy.context.evaluated_depsgraph_get())
        ls = []
        for p in list(ev.particle_systems[-1].particles)[::10]:
            h = [Vector(q.co) for q in p.hair_keys]
            ls.append(sum((h[i + 1] - h[i]).length for i in range(len(h) - 1)))
        ls.sort()
        return ls[len(ls) // 2] if ls else 0.0
    k = FUR_LEN / 2.95
    comb(k)
    m0 = median_len()
    if m0 > 1e-6:
        comb(k * FUR_LEN / m0)
    print(f"FUR {name}: {count} hairs x{ps.rendered_child_count}, median strand {median_len() * 1000:.1f} mm")
    psys.vertex_group_length = "fur_length"


# ---------------------------------------------------------------- eyes and whiskers
# Eyeballs fitted to the model's own sculpted eyes (mesh units; mirrored for the far side)
EYE_C, EYE_R = (-4.054, 7.265, 0.342), 0.43     # (u, z, x) centre, radius
EYE_AXIS = (-0.386, 0.048, 0.16)                # (u, z, x) direction of gaze: ahead and a little outward
IRIS = math.radians(28)                         # half-angle of the iris; it nearly fills a cat's eye opening


def group_mix(cat, verts):
    """Mean bone weights over some skin vertices: rigid parts (eye, whisker) then ride with that skin."""
    acc = {}
    for i in verts:
        for g in cat.data.vertices[i].groups:
            acc[g.group] = acc.get(g.group, 0.0) + g.weight
    tot = sum(acc.values()) or 1.0
    return {cat.vertex_groups[g].name: w / tot for g, w in acc.items() if w / tot > 1e-3}


def ride(ob, rig, weights):
    """Bind each vertex range of ob to a fixed bone mix. weights: [(vertex indices, {bone: weight})]"""
    for idx, mix in weights:
        for name, w in mix.items():
            vg = ob.vertex_groups.get(name) or ob.vertex_groups.new(name=name)
            vg.add(idx, w, "REPLACE")
    ob.modifiers.new("Armature", "ARMATURE").object = rig
    ob.parent = rig


def eye_socket(cat):
    """Find each sculpted eye (the smooth patch inside the lid crease) and push it back into a socket.
    Returns {side: lid vertex indices}; the lids stay where they were sculpted."""
    import bmesh
    from mathutils.bvhtree import BVHTree
    bm = bmesh.new()
    bm.from_mesh(cat.data)
    bm.faces.ensure_lookup_table()
    bvh = BVHTree.FromBMesh(bm)
    lids, dig = {}, {}
    for side in (1, -1):
        c = W3(EYE_C[0], EYE_C[1], side * EYE_C[2])
        ax = W3(EYE_AXIS[0], EYE_AXIS[1], side * EYE_AXIS[2]).normalized()
        seed = bvh.ray_cast(c + ax * 0.05, -ax)[2]
        seen, stack = {seed}, [seed]
        while stack:
            f = bm.faces[stack.pop()]
            for e in f.edges:
                if len(e.link_faces) != 2 or e.calc_face_angle_signed(0) < -0.05:
                    continue                                    # a crease: the lid starts here
                g = e.link_faces[0] if e.link_faces[1] == f else e.link_faces[1]
                if g.index not in seen and (g.calc_center_median() - c).length < 0.6 * SM:
                    seen.add(g.index)
                    stack.append(g.index)
        vs = {v for i in seen for v in bm.faces[i].verts}
        rim = {v for v in vs if any(f.index not in seen for f in v.link_faces)}
        lids[side] = [v.index for v in rim]
        for v in vs - rim:
            dig[v.index] = c + (v.co - c) * 0.72
    bm.free()
    for i, co in dig.items():
        cat.data.vertices[i].co = co
    print(f"EYES socket: {len(dig)} vertices set back, lids {[len(v) for v in lids.values()]}")
    return lids, set(dig)


def iris_image(n=512, span=1.35):
    """Amber-green iris with fibres, a dark limbal ring and an upright slit pupil. span = half-width in iris radii."""
    import numpy as np
    g = (np.arange(n) + 0.5) / n * 2 * span - span
    X, Y = np.meshgrid(g, g)
    r, th = np.hypot(X, Y), np.arctan2(Y, X)
    st = lambda a, b, v: (lambda t: t * t * (3 - 2 * t))(np.clip((v - a) / (b - a), 0, 1))
    lin = lambda c: (np.array(c, float) / 255) ** 2.2
    fib = np.zeros_like(r)
    rng = np.random.default_rng(7)
    for k in (23, 41, 67, 97, 139):                            # fibres: angular waves that wander with radius
        fib += np.sin(k * th + rng.uniform(0, 6.28) + 1.6 * np.sin(r * rng.uniform(5, 9) + rng.uniform(0, 6.28))) / 5
    t = st(0.25, 0.95, r + 0.07 * fib)[..., None]
    col = lin((122, 138, 80)) * (1 - t) + lin((152, 124, 66)) * t
    col = col * (1 + 0.38 * fib * st(0.2, 0.5, r))[..., None]
    col = col * (1 - 0.82 * st(0.8, 1.0, r))[..., None]        # limbal ring
    out = st(0.97, 1.05, r)[..., None]
    col = col * (1 - out) + lin((38, 28, 23)) * out             # what little shows beyond the iris is dark
    half = 0.27 * np.clip(1 - (np.abs(Y) / 0.8) ** 2.2, 0, 1)   # slit half-width at this height
    pup = 1 - st(-0.02, 0.045, np.abs(X) - half)
    pup = np.where(np.abs(Y) < 0.8, pup, 0)[..., None]
    col = col * (1 - pup) + 0.0015 * pup
    px = np.ones((n, n, 4), np.float32)
    px[..., :3] = np.clip(col, 0, 1)
    img = bpy.data.images.new("Iris", n, n, float_buffer=True)
    img.colorspace_settings.name = "Linear Rec.709"
    img.pixels.foreach_set(px.ravel())
    img.pack()
    return img, span


def eye_materials():
    img, span = iris_image()
    iris = bpy.data.materials.new("Iris")
    iris.use_nodes = True
    nt = iris.node_tree
    bs = nt.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.extension = "EXTEND"
    nt.links.new(tex.outputs["Color"], bs.inputs["Base Color"])
    nt.links.new(tex.outputs["Color"], bs.inputs["Emission Color"])
    bs.inputs["Emission Strength"].default_value = 0.05        # light gathered by the cornea
    bs.inputs["Roughness"].default_value = 0.6
    bs.inputs["Specular IOR Level"].default_value = 0.1
    # Cornea: clear, with mirror-like reflections. Transparent rather than glass, so light still reaches the iris.
    cor = bpy.data.materials.new("Cornea")
    cor.use_nodes = True
    nt = cor.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    fr = nt.nodes.new("ShaderNodeFresnel")
    fr.inputs["IOR"].default_value = 1.6
    clear = nt.nodes.new("ShaderNodeBsdfTransparent")
    gl = nt.nodes.new("ShaderNodeBsdfAnisotropic")
    gl.inputs["Roughness"].default_value = 0.06
    cap = nt.nodes.new("ShaderNodeMath")                       # seen edge-on, stay clear instead of going grey
    cap.operation = "MINIMUM"
    cap.inputs[1].default_value = 0.13
    nt.links.new(fr.outputs[0], cap.inputs[0])
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(cap.outputs[0], mix.inputs[0])
    nt.links.new(clear.outputs[0], mix.inputs[1])
    nt.links.new(gl.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    return iris, cor, span


def add_eyes(cat, rig, lids):
    """Per eye: a ball whose front is cut flat for the iris, and a clear cornea bulging in front of it."""
    iris_m, cor_m, span = eye_materials()
    RINGS, SEG, CAP = 26, 48, math.radians(46)
    for side in (1, -1):
        c = W3(EYE_C[0], EYE_C[1], side * EYE_C[2])
        ax = W3(EYE_AXIS[0], EYE_AXIS[1], side * EYE_AXIS[2]).normalized()
        right = ax.cross(Vector((0, 0, 1))).normalized()
        up = right.cross(ax)
        R = (EYE_R + 0.006) * SM
        mix = group_mix(cat, lids[side])
        for kind in ("Ball", "Cornea"):
            vs, uvs, fs = [], [], []
            for i in range(RINGS + 1):
                a = CAP * i / RINGS
                rho, h = R * math.sin(a), R * math.cos(a)
                if kind == "Ball":
                    rho, h = rho * 0.985, h * 0.985
                    h = min(h, R * 0.985 * math.cos(IRIS))      # flat iris, set back behind the cornea
                else:
                    q = max(0.0, 1 - (a / IRIS) ** 2)
                    h += 0.035 * SM * q * q * (3 - 2 * q)       # the cornea's extra curve
                for j in range(SEG):
                    t = 2 * math.pi * j / SEG
                    x, y = rho * math.cos(t), rho * math.sin(t)
                    vs.append(c + ax * h + right * x + up * y)
                    k = R * 0.985 * math.sin(IRIS) * span * 2
                    uvs.append((x / k + 0.5, y / k + 0.5))
            for i in range(RINGS):
                for j in range(SEG):
                    a, b = i * SEG + j, i * SEG + (j + 1) % SEG
                    fs.append((a, a + SEG, b + SEG, b))
            me = bpy.data.meshes.new(f"Eye{kind}")
            me.from_pydata(vs, [], fs)
            uvl = me.uv_layers.new(name="UVMap")
            for lp in me.loops:
                uvl.data[lp.index].uv = uvs[lp.vertex_index]
            me.polygons.foreach_set("use_smooth", [True] * len(fs))
            me.materials.append(iris_m if kind == "Ball" else cor_m)
            me.validate()
            me.update()
            ob = bpy.data.objects.new(f"Eye{kind}.{'near' if side > 0 else 'far'}", me)
            bpy.context.scene.collection.objects.link(ob)
            ob.visible_shadow = kind == "Ball"
            if kind == "Cornea":
                ob.shape_key_add(name="open", from_mix=False)
                kb = ob.shape_key_add(name="settled", from_mix=False)
                kb.points.foreach_set("co", [x for v in vs for x in c + (v - c).normalized() * (R - 0.012 * SM)])
                for f in lid_frames():
                    kb.value = settle(blink(f))
                    kb.keyframe_insert("value", frame=f)
            ride(ob, rig, [(range(len(vs)), mix)])


SOFT_EYES = 0.35            # how far the lids hang during a look at the viewer
LID_MEET = 0.70             # where the lids meet: the upper one does most of the travel, as on a real cat


def blink(f):
    """How closed the eyes are at frame f (0..1): ease shut, rest a moment, open more slowly. While the cat looks at
    the viewer its lids hang a little, because wide-open eyes would stare."""
    start, shut, rest, reopen = BLINK
    ease = lambda v: (lambda t: t * t * (3 - 2 * t))(max(0.0, min(1.0, v)))
    b = min(ease((f - start) / shut), 1 - ease((f - start - shut - rest) / reopen))
    return max(b, SOFT_EYES * CLIP.glance(f - CLIP_AT)) if CLIP and f >= CLIP_AT else b


def lid_frames():
    """Every frame in which the lids move, and one more on either side."""
    moving = [f for f in range(1, TOTAL + 1) if blink(f)]
    return range(moving[0] - 1, moving[-1] + 2)


def settle(b):
    """The eye draws back a little as it starts to close (0..1), so the shut lids lie flush instead of bulging."""
    return min(1.0, 2.5 * b)


def lid_material():
    """The coat's own colours, darkening to a thin line along the lid's edge (vertex attribute "lid_line")."""
    m = bpy.data.materials.new("Eyelid")
    m.use_nodes = True
    nt = m.node_tree
    bs = nt.nodes["Principled BSDF"]
    bs.inputs["Roughness"].default_value = 0.75
    bs.inputs["Specular IOR Level"].default_value = 0.15
    col, _ = coat_color(nt)
    at = nt.nodes.new("ShaderNodeAttribute")
    at.attribute_name = "lid_line"
    dark = nt.nodes.new("ShaderNodeMapRange")
    dark.inputs["To Min"].default_value = 1.0
    dark.inputs["To Max"].default_value = 0.07
    nt.links.new(at.outputs["Fac"], dark.inputs["Value"])
    hsv = nt.nodes.new("ShaderNodeHueSaturation")
    nt.links.new(dark.outputs["Result"], hsv.inputs["Value"])
    nt.links.new(col, hsv.inputs["Color"])
    nt.links.new(hsv.outputs["Color"], bs.inputs["Base Color"])
    return m


def add_lids(cat, rig, lids):
    """Upper and lower eyelids grown from the sculpted lid edge. Each is a sheet that slides over the cornea to a
    shared line; open, it is folded flat into the edge, so an open eye looks exactly as it did without lids.
    The slide is stored as STEPS absolute shape keys, because a straight blend would cut through the eyeball."""
    from mathutils.bvhtree import BVHTree
    COLS, ROWS, STEPS = 40, 14, 14
    st = lambda a, b, v: (lambda t: t * t * (3 - 2 * t))(max(0.0, min(1.0, (v - a) / (b - a))))
    me0 = cat.data
    bvh = BVHTree.FromPolygons([v.co for v in me0.vertices], [tuple(f.vertices) for f in me0.polygons])
    uv0 = me0.uv_layers.active.data
    mat = lid_material()

    def skin_uv(c, d):                                          # the coat texture where a ray toward the eye lands
        hit, _, fi, _ = bvh.ray_cast(c + d * 0.8 * SM, -d)
        f = me0.polygons[fi]
        ws = [1 / ((me0.vertices[i].co - hit).length + 1e-7) for i in f.vertices]
        return sum((uv0[l].uv * w for l, w in zip(f.loop_indices, ws)), Vector((0, 0))) / sum(ws)

    for side in (1, -1):
        c = W3(EYE_C[0], EYE_C[1], side * EYE_C[2])
        ax = W3(EYE_AXIS[0], EYE_AXIS[1], side * EYE_AXIS[2]).normalized()
        right = ax.cross(Vector((0, 0, 1))).normalized()
        up = right.cross(ax)
        rim = [me0.vertices[i].co - c for i in lids[side]]
        rim.sort(key=lambda d: math.atan2(d.dot(up), d.dot(right)))
        n = len(rim)
        i0 = max(range(n), key=lambda i: rim[i].normalized().dot(right))      # the two corners of the eye
        i1 = min(range(n), key=lambda i: rim[i].normalized().dot(right))
        chain = {1: [rim[(i0 + k) % n] for k in range((i1 - i0) % n + 1)],    # over the top
                 -1: [rim[(i0 - k) % n] for k in range((i0 - i1) % n + 1)]}   # and along the bottom

        def resample(pts):
            cum = [0.0]
            for a, b in zip(pts, pts[1:]):
                cum.append(cum[-1] + (b - a).length)
            out, k = [], 0
            for j in range(COLS + 1):
                s = cum[-1] * j / COLS
                while k < len(pts) - 2 and cum[k + 1] < s:
                    k += 1
                out.append(pts[k].lerp(pts[k + 1], (s - cum[k]) / max(cum[k + 1] - cum[k], 1e-12)))
            return out
        edge = {u: resample(chain[u]) for u in chain}
        meet = [edge[1][j].normalized().slerp(edge[-1][j].normalized(), LID_MEET) for j in range(COLS + 1)]

        def rise(r, e, d, gap, b, away):
            """The lid leaves the rim in a soft fold, but never dips below the eyeball (the rim lies deeper in places)."""
            if b == 0:
                return e
            if r == 0:                                          # start just outside the rim, where the eyeball can show
                out = (d + away * math.radians(3.5)).normalized() * (EYE_R + 0.008) * SM
                return e.lerp(out, min(1.0, b * 8))
            out, turn = surface(d, gap, b), e.angle(d)
            size = max(e.length + (out.length - e.length) * st(0, math.radians(a), turn) for a in (3, 8))
            return d * max(size, e.length + ((EYE_R + 0.008) * SM - e.length) * min(1.0, b * 40))

        def surface(d, gap, b):                                 # a point just over the cornea in direction d
            q = max(0.0, 1 - (d.angle(ax) / IRIS) ** 2)
            return d * (EYE_R + 0.006 + 0.035 * q * q * (3 - 2 * q) * (1 - settle(b)) - 0.012 * settle(b) + gap) * SM

        mix = group_mix(cat, lids[side])
        for u in (1, -1):
            def outward(d, to):
                away = d - to
                return away.normalized() if away.length > 1e-4 else up * u

            def shape(b):
                vs = []
                for r in range(ROWS + 2):                       # the last row turns the lid's edge in to the eye
                    f = b * (min(r, ROWS) if r != 1 else 0.05) / ROWS       # row 1 steps up right at the rim
                    for j in range(COLS + 1):
                        e = edge[u][j]
                        d = e.normalized().slerp(meet[j], f) if f > 0 else e.normalized()
                        gap = 0.014 if r <= ROWS else 0.002
                        vs.append(c + rise(r, e, d, gap, b, outward(e.normalized(), meet[j])))
                return vs
            fs = [(r * (COLS + 1) + j, r * (COLS + 1) + j + 1, (r + 1) * (COLS + 1) + j + 1, (r + 1) * (COLS + 1) + j)
                  for r in range(ROWS + 1) for j in range(COLS)]
            if u > 0:
                fs = [f[::-1] for f in fs]
            me = bpy.data.meshes.new("Eyelid")
            me.from_pydata(shape(1.0), [], fs)
            uvs = []
            for r in range(ROWS + 2):                           # colours mirrored from the skin beyond the edge
                for j in range(COLS + 1):
                    d = edge[u][j].normalized()
                    away = outward(d, meet[j])
                    uvs.append(skin_uv(c, (d + away * math.radians(LID_SKIN[0] + LID_SKIN[1] * min(r, ROWS) / ROWS)).normalized()))
            for r in range(0, len(uvs), COLS + 1):              # keep clear of the pale border along a texture seam
                for j in range(2, COLS - 2):
                    if (uvs[r + j + 1] - uvs[r + j]).length > 0.03:
                        uvs[r + j - 1] = uvs[r + j] = uvs[r + j - 2]
                        uvs[r + j + 1] = uvs[r + j + 2] = uvs[r + j + 3]
                        break
            uvl = me.uv_layers.new(name=me0.uv_layers.active.name)
            for lp in me.loops:
                uvl.data[lp.index].uv = uvs[lp.vertex_index]
            for f in me.polygons:                               # a face across a seam of the texture would smear it
                a, *rest = (uvl.data[i] for i in f.loop_indices)
                if any((q.uv - a.uv).length > 0.03 for q in rest):
                    for q in rest:
                        q.uv = a.uv
            at = me.attributes.new("lid_line", "FLOAT", "POINT")
            for r in range(ROWS + 2):
                for j in range(COLS + 1):
                    at.data[r * (COLS + 1) + j].value = st(0.78, 0.93, r / ROWS)
            me.polygons.foreach_set("use_smooth", [True] * len(fs))
            me.materials.append(mat)
            me.update()
            ob = bpy.data.objects.new(f"Eyelid.{'upper' if u > 0 else 'lower'}.{'near' if side > 0 else 'far'}", me)
            bpy.context.scene.collection.objects.link(ob)
            for k in range(STEPS + 1):
                kb = ob.shape_key_add(name=f"shut {k}/{STEPS}", from_mix=False)
                kb.interpolation = "KEY_LINEAR"
                kb.points.foreach_set("co", [x for v in shape(k / STEPS) for x in v])
            keys = me.shape_keys
            keys.use_relative = False
            f0, f1 = keys.key_blocks[0].frame, keys.key_blocks[-1].frame
            for f in lid_frames():
                keys.eval_time = f0 + (f1 - f0) * blink(f)
                keys.keyframe_insert("eval_time", frame=f)
            ride(ob, rig, [(range(len(me.vertices)), mix)])
    print(f"LIDS key times {f0}..{f1}, blink frames {BLINK[0]}..{BLINK[0] + sum(BLINK[1:])}")


LID_SKIN = (9.0, 20.0)      # the strip of skin beyond the edge (degrees: from, width) that lends the lids its coat

# (x, z) root on the muzzle or brow seen from the front, length mm, direction (back, up, out)
WHISKERS = [
    (0.20, 6.80, 40, (0.10, 0.34, 1)), (0.29, 6.80, 52, (0.28, 0.28, 1)), (0.37, 6.79, 58, (0.48, 0.22, 1)),
    (0.21, 6.71, 48, (0.05, 0.10, 1)), (0.30, 6.71, 62, (0.22, 0.07, 1)), (0.38, 6.70, 66, (0.42, 0.05, 1)),
    (0.43, 6.70, 58, (0.66, 0.06, 1)),
    (0.23, 6.62, 44, (0.06, -0.14, 1)), (0.32, 6.62, 56, (0.24, -0.16, 1)), (0.40, 6.62, 56, (0.46, -0.16, 1)),
    (0.42, 7.58, 30, (0.30, 1.30, 1)), (0.50, 7.58, 36, (0.55, 1.10, 1)), (0.57, 7.56, 28, (0.75, 0.80, 1)),
]


def add_whiskers(cat, rig):
    import random
    from mathutils.bvhtree import BVHTree
    from mathutils.kdtree import KDTree
    rng = random.Random(4)
    me0 = cat.data
    bvh = BVHTree.FromPolygons([v.co for v in me0.vertices], [p.vertices[:] for p in me0.polygons])
    kd = KDTree(len(me0.vertices))
    for v in me0.vertices:
        kd.insert(v.co, v.index)
    kd.balance()
    vs, fs, bind = [], [], []
    N, SIDES = 14, 6
    for side in (1, -1):
        for x, z, mm, (back, upd, outw) in WHISKERS:
            j = lambda a: rng.uniform(-a, a)
            hit, nrm, _, _ = bvh.ray_cast(W3(-7, z + j(0.012), side * (x + j(0.012))), Vector((1, 0, 0)))
            if hit is None:
                continue
            L = mm / 1000 * rng.uniform(0.92, 1.08)
            d0 = Vector((back + j(0.05), -side * outw, upd + j(0.05))).normalized()
            d0 = (d0 + nrm * 0.35).normalized()
            bend = Vector((0.55, 0, -0.42 if z < 7 else -0.75))  # sweeps back and droops toward the tip
            p, pts = hit - nrm * 0.0006, []
            for i in range(N + 1):
                pts.append(p.copy())
                d = (d0 + bend * (i / N) ** 1.3 * 0.62).normalized()
                p = p + d * (L / N)
            base = len(vs)
            for i, q in enumerate(pts):
                d = (pts[min(i + 1, N)] - pts[max(i - 1, 0)]).normalized()
                a = d.orthogonal().normalized()
                b = d.cross(a)
                r = 0.00021 * (1 - 0.8 * (i / N) ** 1.2)
                vs += [q + (a * math.cos(2 * math.pi * k / SIDES) + b * math.sin(2 * math.pi * k / SIDES)) * r
                       for k in range(SIDES)]
            for i in range(N):
                for k in range(SIDES):
                    a, b = base + i * SIDES + k, base + i * SIDES + (k + 1) % SIDES
                    fs.append((a, b, b + SIDES, a + SIDES))
            near = [i for _, i, _ in kd.find_n(hit, 8)]
            bind.append((range(base, len(vs)), group_mix(cat, near)))
    me = bpy.data.meshes.new("Whiskers")
    me.from_pydata(vs, [], fs)
    me.polygons.foreach_set("use_smooth", [True] * len(fs))
    m = bpy.data.materials.new("Whisker")
    m.use_nodes = True
    bs = m.node_tree.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = (0.86, 0.83, 0.78, 1)
    bs.inputs["Roughness"].default_value = 0.35
    me.materials.append(m)
    me.update()
    ob = bpy.data.objects.new("Whiskers", me)
    bpy.context.scene.collection.objects.link(ob)
    ob.visible_shadow = False
    ride(ob, rig, bind)
    print(f"WHISKERS {len(bind)}")


def build_armature(J0, bones=None):
    arm = bpy.data.armatures.new("CatRig")
    rig = bpy.data.objects.new("CatRig", arm)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for name, a, b in bones or BONES:
        eb = arm.edit_bones.new(name)
        eb.head, eb.tail = J0[a], J0[b]
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig


def add_ears(cat, rig):
    """One bone per ear, riding on the head, for the flicks: a quick turn out and back, leaning away a little."""
    from mathutils import Matrix
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for side, name in ((1, "ear_near"), (-1, "ear_far")):
        eb = rig.data.edit_bones.new(name)
        eb.head, eb.tail = (W3(u, z, x * side) for u, z, x in (EAR["base"], EAR["tip"]))
        eb.parent = rig.data.edit_bones["head"]
        eb.inherit_scale = "FULL"                                 # they grow with the head
    bpy.ops.object.mode_set(mode="OBJECT")
    for v in cat.data.vertices:
        w = ear_part(v.co)
        if w > 0.001:
            for g in v.groups:
                g.weight *= 1 - w
            name = "ear_near" if v.co.y < 0 else "ear_far"
            (cat.vertex_groups.get(name) or cat.vertex_groups.new(name=name)).add([v.index], w, "REPLACE")
    for start, side in TWITCH:
        pb = rig.pose.bones["ear_near" if side > 0 else "ear_far"]
        pb.rotation_mode = "QUATERNION"
        rest = pb.bone.matrix_local.to_3x3()
        axis = rest.col[1].normalized()
        for i, k in enumerate(FLICK):
            turn = Matrix.Rotation(math.radians(30) * k * side, 3, axis)            # the opening swings outward and back
            lean = Matrix.Rotation(math.radians(13) * k * side, 3, "X")             # the tip leans away from the head
            pb.rotation_quaternion = (rest.inverted() @ lean @ turn @ rest).to_quaternion()
            pb.keyframe_insert("rotation_quaternion", frame=start + i)


def skin(cat, J0, up=40.0):
    """Bone-heat weights. Heat weighting fails on small objects, so solve it at 40x size and scale back."""
    from mathutils import Matrix
    def scale_apply(ob, f):
        ob.matrix_world = Matrix.Scale(f, 4) @ ob.matrix_world
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True); bpy.context.view_layer.objects.active = ob
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    scale_apply(cat, up)
    whole_back = [(n, "hips", b) if n == "chest" else (n, a, b) for n, a, b in BONES if n != "loin"]
    tmp = build_armature({k: v * up for k, v in J0.items()}, whole_back)
    bpy.ops.object.select_all(action="DESELECT")
    cat.select_set(True); tmp.select_set(True)
    bpy.context.view_layer.objects.active = tmp
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    weighted = sum(1 for v in cat.data.vertices if any(g.weight > 1e-3 for g in v.groups))
    print(f"SKIN weighted {weighted}/{len(cat.data.vertices)} vertices, {len(cat.vertex_groups)} groups")
    for m in list(cat.modifiers):
        cat.modifiers.remove(m)
    cat.parent = None
    bpy.data.objects.remove(tmp)
    scale_apply(cat, 1.0 / up)
    # The back bends only when the cat sits. Its two pieces share what one bone would hold, so the walk stays the same.
    chest, loin = cat.vertex_groups["chest"], cat.vertex_groups.new(name="loin")
    a, along = J0["hips"], J0["chest"] - J0["hips"]
    for v in cat.data.vertices:
        w = next((g.weight for g in v.groups if g.group == chest.index), 0.0)
        k = smooth(0.2, 0.8, (v.co - a).dot(along) / along.length_squared)
        if w:
            chest.add([v.index], w * k, "REPLACE")
            loin.add([v.index], w * (1 - k), "REPLACE")


def smooth_creases(cat):
    """Evens out the creases of the folded hind legs, only as far as the cat has sat down."""
    group = cat.vertex_groups.new(name="crease")
    for v in cat.data.vertices:
        u, z = v.co.x / SM, v.co.z / SM
        w = smooth(0.0, 1.5, u) * smooth(1.6, 2.6, z) * (1 - smooth(5.0, 5.4, u))
        if w > 0.001:
            group.add([v.index], w, "REPLACE")
    mod = cat.modifiers.new("Creases", "CORRECTIVE_SMOOTH")
    mod.vertex_group, mod.iterations, mod.smooth_type = group.name, sit.SMOOTH, "LENGTH_WEIGHTED"
    for f in range(TOTAL + 2):
        mod.factor = 0.5 * sit.state(f - CLIP_AT)["down"]
        mod.keyframe_insert("factor", frame=f)


def tail_turns(f):
    """How each tail bone is turned in frame f of the sit. STRETCH_TO would twist them once the tail bends all the way round."""
    J = joints_at(f)
    if f >= CLIP_AT:
        return dict(TURNS)
    way = lambda i: J[f"tail{i + 1}"] - J[f"tail{i}"]                                # simply walking: what STRETCH_TO does
    return {i: (W3(*TAIL[i + 1]) - W3(*TAIL[i])).rotation_difference(way(i)) for i in range(len(TAIL) - 1)}


def drive_rig(rig, frames):
    coll = bpy.data.collections.new("Joints")
    bpy.context.scene.collection.children.link(coll)
    names = sorted({a for _, a, _ in BONES} | {b for _, _, b in BONES})
    empties = {}
    for n in names:
        e = bpy.data.objects.new("J_" + n, None)
        e.empty_display_size = 0.005
        coll.objects.link(e)
        empties[n] = e
    for f, J in frames:
        for n, e in empties.items():
            e.location = J[n]
            e.keyframe_insert("location", frame=f)
    coll.hide_render = True
    turns = {f: tail_turns(f) for f, _ in frames} if args.sit else {}
    for name, a, b in BONES:
        pb = rig.pose.bones[name]
        c1 = pb.constraints.new("COPY_LOCATION"); c1.target = empties[a]
        if args.sit and name.startswith("tail_"):
            pb.rotation_mode = "QUATERNION"
            m = pb.bone.matrix_local.to_3x3()
            for f in turns:
                pb.rotation_quaternion = (m.inverted() @ turns[f][int(name[5:])].to_matrix() @ m).to_quaternion()
                pb.keyframe_insert("rotation_quaternion", frame=f)
            continue
        c2 = pb.constraints.new("STRETCH_TO"); c2.target = empties[b]; c2.volume = "NO_VOLUME"
        # sagittal limbs keep their side axis; neck, head and tail may also swing sideways
        c2.keep_axis = "SWING_Y" if name in ("neck", "head") or name.startswith("tail") else "PLANE_X"
        c2.rest_length = (rig.data.bones[name].tail_local - rig.data.bones[name].head_local).length
        if name == "head":
            empties[a].scale = (HEAD,) * 3
            pb.constraints.new("COPY_SCALE").target = empties[a]
        if args.sit and name in ("br_upper", "bl_upper", "hips"):     # the folded thighs bulge, the rump spreads sideways
            c3 = pb.constraints.new("COPY_SCALE")
            c3.target, c3.use_y = empties[a], False
            m = pb.bone.matrix_local.to_3x3()
            across = 0 if abs(m.col[0].y) > abs(m.col[2].y) else 2
            for f, _ in frames:
                down = sit.state(f - CLIP_AT)["down"]
                size = [1 + sit.HAUNCH * down] * 3 if name != "hips" else [1.0] * 3
                if name == "hips":
                    size[across] = 1 + sit.RUMP * down
                empties[a].scale = size
                empties[a].keyframe_insert("scale", frame=f)


def orbit(t):
    """Cinematic camera at loop time t (0..1): yaw, elevation (radians), distance, look-at offset (x, z).
    One full turn that lingers on the front three-quarter (low, close) and the rear (higher, wider).
    Every term has period 1, so the last frame leads into the first."""
    w = 2 * math.pi
    t0 = 0.105                                                 # the front three-quarter moment
    front = math.cos(w * (t - t0))                             # 1 at the front, -1 at the rear
    yaw = 12 + 360 * t + 22 * math.sin(2 * w * (t - t0) + math.pi)
    elev = 13 - 11 * front
    return math.radians(yaw), math.radians(elev), 2.02 - 0.08 * front, (-0.03 * front, 0.005 - 0.009 * front)


def animate_camera(cam, center):
    aim = bpy.data.objects.new("CamAim", None)
    bpy.context.scene.collection.objects.link(aim)
    c = cam.constraints.new("TRACK_TO")
    c.target, c.track_axis, c.up_axis = aim, "TRACK_NEGATIVE_Z", "UP_Y"
    for f in range(1, TOTAL + 2):
        yaw, elev, dist, (dx, dz) = orbit((f - 1) / TOTAL)
        aim.location = center + Vector((dx, 0, dz))
        r = dist * math.cos(elev)
        cam.location = aim.location + Vector((-math.sin(yaw) * r, -math.cos(yaw) * r, dist * math.sin(elev)))
        cam.keyframe_insert("location", frame=f)
        aim.keyframe_insert("location", frame=f)


def use_gpu():
    """Switch on the first kind of graphics card Cycles finds. False: none, so render on the processor."""
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            prefs.compute_device_type = kind
            prefs.get_devices()
        except (TypeError, ValueError):                       # not in this build of Blender
            continue
        cards = [d for d in prefs.devices if d.type == kind]
        if cards:
            for d in prefs.devices:
                d.use = d.type == kind
            print("RENDER on", kind, ", ".join(d.name for d in cards))
            return True
    print("RENDER on the processor: no supported graphics card found, this will be slow")
    return False


def setup_scene(cat):
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = args.res
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 1, TOTAL
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.engine = "CYCLES"
    sc.cycles.device = "GPU" if use_gpu() else "CPU"
    sc.cycles.samples = args.samples
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.03
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.cycles.max_bounces = 4
    sc.render.use_persistent_data = True
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    sc.world = bpy.data.worlds.new("World")
    sc.world.use_nodes = True
    bg = sc.world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.45, 0.47, 0.5, 1)
    bg.inputs["Strength"].default_value = 0.35
    bb = [cat.matrix_world @ Vector(c) for c in cat.bound_box]
    center = Vector(((min(v.x for v in bb) + max(v.x for v in bb)) / 2 + 0.02, 0, 0.17))
    cam_d = bpy.data.cameras.new("Cam"); cam_d.lens = 85
    cam = bpy.data.objects.new("Cam", cam_d); sc.collection.objects.link(cam); sc.camera = cam
    yaw = math.radians(args.cam)
    dist = 2.0
    cam.location = center + Vector((-math.sin(yaw) * dist, -math.cos(yaw) * dist, 0.16))
    cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
    if args.cinematic:
        animate_camera(cam, center)

    def area(name, loc, energy, size, color=(1, 1, 1), shadow=True):
        ld = bpy.data.lights.new(name, "AREA"); ld.energy = energy; ld.size = size; ld.color = color
        ld.use_shadow = shadow                       # only the key casts a shadow on the ground
        lo = bpy.data.objects.new(name, ld); sc.collection.objects.link(lo); lo.location = loc
        lo.rotation_euler = (center - lo.location).to_track_quat("-Z", "Y").to_euler()
    area("Key", center + Vector((-0.6, -0.8, 0.9)), 30, 0.8, (1.0, 0.95, 0.88))
    area("Fill", center + Vector((0.9, -0.9, 0.6)), 14, 1.4, (0.85, 0.9, 1.0), shadow=False)
    area("Rim", center + Vector((0.4, 0.9, 0.6)), 14, 0.8, shadow=False)
    if args.cinematic:                               # the far side is seen too, so light it
        area("FarFill", center + Vector((-0.7, 0.9, 0.5)), 12, 1.2, (1.0, 0.96, 0.9), shadow=False)
    bpy.ops.mesh.primitive_plane_add(size=3, location=(0, 0, 0))
    gp = bpy.context.active_object
    gp.name = "ShadowCatcher"
    gp.is_shadow_catcher = True
    gp.visible_glossy = False                        # the eyes would mirror it as a white crescent


# The ground shadow can run past the frame and leave a hard line in an overlay. Fade it out toward the edges:
# only see-through pixels are faded, so the cat itself keeps its paws and ears however close they come.
EDGE_FADE = ("split[c][a];[a]alphaextract,format=gray,geq=lum='"
             "st(0,lum(X,Y)/255);"
             "st(1,clip(min(min(X,W-1-X)/(W*0.08),min((H-1-Y)/(H*0.18),Y/(H*0.06))),0,1));"
             "st(1,ld(1)*ld(1)*(3-2*ld(1)));"
             "st(2,clip((ld(0)-0.6)/0.3,0,1));"
             "255*ld(0)*(ld(1)+(1-ld(1))*ld(2))'[m];[c][m]alphamerge")


def find_ffmpeg():
    ff = args.ffmpeg or shutil.which("ffmpeg") or r"C:\ffmpeg\bin\ffmpeg.exe"
    if not os.path.isfile(ff) and not shutil.which(ff):
        stop("ffmpeg was not found, and the videos cannot be made without it. README.md says how to install it. "
             "(--ffmpeg PATH if it is somewhere else, --no-encode for the pictures only)")
    return ff


def frame(f):
    return os.path.join(args.out, SHOT, "frame_%04d.png" % f)


def check_frames():
    ready = sum(os.path.exists(frame(f)) for f in range(1, LAST + 1))
    if ready < LAST:
        stop(f"only {ready} of {LAST} frames are in {os.path.join(args.out, SHOT)}. "
             "Render the rest first: --render --resume")


def encode(out, ff):
    """Loop frames -> WebM with alpha (OBS) and an MP4 on chroma green."""
    def ffmpeg(*options):
        r = subprocess.run([ff, "-y", "-loglevel", "error", *options], stderr=subprocess.PIPE)
        said = r.stderr.decode("utf-8", "replace").strip()
        if said:
            print(said)
        if r.returncode:
            stop(f"ffmpeg could not make the videos: {said.splitlines()[-1] if said else 'it gave no reason'}. "
                 "The frames are kept; --encode-only tries again.")

    W, H = png_size(frame(1))                                 # not --res: these may be older frames of another size
    src = ["-framerate", str(FPS), "-i", os.path.join(out, SHOT, "frame_%04d.png")]
    webm = os.path.join(out, VIDEO + "_alpha.webm")
    mp4 = os.path.join(out, VIDEO + "_green.mp4")
    fresh = {v: v.replace(VIDEO, VIDEO + ".new") for v in (webm, mp4)}      # the old videos stay until both are ready
    ffmpeg(*src, "-vf", "format=rgba," + EDGE_FADE, "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p",
           "-b:v", "0", "-crf", "26", "-row-mt", "1", "-auto-alt-ref", "0",
           "-metadata:s:v:0", "alpha_mode=1", fresh[webm])
    ffmpeg("-f", "lavfi", "-i", f"color=c=0x{args.green}:s={W}x{H}:r={FPS}", *src,
           "-filter_complex", f"[1]format=rgba,{EDGE_FADE}[k];[0][k]overlay=shortest=1",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", fresh[mp4])
    for old, new in fresh.items():
        try:
            os.replace(new, old)
        except PermissionError:                               # open in a player that will not let go: write into it
            shutil.copyfile(new, old)
            os.remove(new)
    print(f"ENCODE {webm}")
    print(f"ENCODE {mp4}")


def build():
    """The whole scene: model, eyes, whiskers, fur, rig, walk, lights and camera."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cat = import_model()
    cat.data.materials.clear()
    cat.data.materials.append(coat_material())
    sculpt_face(cat)
    was = cat.data.attributes.new("sculpted", "FLOAT_VECTOR", "POINT").data          # coat and fur look their places up here
    for v in cat.data.vertices:
        u, z, x = v.co.x / SM, v.co.z / SM, -v.co.y / SM
        was[v.index].vector = u, z, x
        v.co = W3(*reshape(u, z, x))
    J0 = rest_joints()
    skin(cat, J0)
    lids, sockets = eye_socket(cat)
    tune_coat(cat, lids)
    rig = build_armature(J0)
    add_ears(cat, rig)
    mod = cat.modifiers.new("Armature", "ARMATURE")
    mod.object = rig
    if args.sit:
        smooth_creases(cat)
    cat.parent = rig
    add_eyes(cat, rig, lids)
    add_lids(cat, rig, lids)
    add_whiskers(cat, rig)
    frames = [(f, joints_at(f)) for f in range(TOTAL + 2)]
    drive_rig(rig, frames)
    if args.fur:                                      # after the rig: hair grows on the cat as posed in frame 0
        add_fur(cat, sockets.union(*lids.values()))
    setup_scene(cat)
    return cat


def report(stage, **more):
    """Say where the render is, for the progress window (render_ui.pyw): one small file per video."""
    if not args.render and not args.encode_only:
        return
    STATUS.update(stage=stage, pid=os.getpid(), total=TOTAL, now=time.time(), **more)
    path = os.path.join(args.out, f"progress_{SHOT}.json")
    try:
        os.makedirs(args.out, exist_ok=True)
        with open(path + ".tmp", "w") as fh:
            json.dump(STATUS, fh)
        os.replace(path + ".tmp", path)
    except OSError:
        pass                                                  # being read at that moment: the next frame updates it


STATUS = {"done": 0, "todo": 0}


def png_size(path):
    with open(path, "rb") as fh:
        return struct.unpack(">II", fh.read(24)[16:24].ljust(8, b"\0"))


def whole(path):
    """False for a PNG of another size, or one cut short by a render that was stopped while writing it."""
    with open(path, "rb") as fh:
        fh.seek(max(0, os.path.getsize(path) - 12))
        return png_size(path) == args.res and b"IEND" in fh.read()


def main():
    ff = find_ffmpeg() if args.encode_only or args.render and not args.no_encode else None      # not after 25 minutes
    if args.encode_only:
        check_frames()
        report("encoding", resume=True)
        encode(args.out, ff)
        report("done")
        return
    if not MESH or not TEX:
        stop(f"The cat model is missing: no {'mesh' if not MESH else 'Cat_diffuse texture'} in {MODEL}. "
             "It cannot be shipped with this project; model/README.md says where to get it.")
    report("building", resume=args.resume)
    build()
    if args.save:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, args.save))
    os.makedirs(args.out, exist_ok=True)
    sc = bpy.context.scene
    if args.fur:
        grow_hair(sc)
    if args.stills:
        for f in args.stills:
            sc.frame_set(f)
            sc.render.filepath = os.path.join(args.out, "still_%03d.png" % f)
            bpy.ops.render.render(write_still=True)
    if args.render:
        render_loop(sc)
        check_frames()
        if ff:
            report("encoding")
            encode(args.out, ff)
        report("done")


def grow_hair(sc):
    """The hair grows on the first frame rendered, and slightly differently on each. Make that always frame 0, with a tiny
    throwaway picture: then every run has the same fur, whichever frame it starts at, and it cannot shimmer."""
    r, c = sc.render, sc.cycles
    size, samples = r.resolution_percentage, c.samples
    sc.frame_set(0)
    r.resolution_percentage, c.samples = 5, 1
    bpy.ops.render.render()
    r.resolution_percentage, c.samples = size, samples


def flicks(f, twitch=TWITCH):
    """The ear flicks under way at frame f, as (ear, frames since it began)."""
    return [(side, f - s) for s, side in twitch if 0 < f - s < len(FLICK) - 1]


def twins():
    """{frame: earlier frame that looks exactly the same}: walk loops repeat, except where the cat blinks, flicks an
    ear or stops."""
    if args.cinematic:                                        # the camera never stands still
        return {}
    seen, same = {}, {}
    for f in range(1, LAST + 1):
        J = joints_at(f)
        look = (tuple(round(v, 6) for j in sorted(J) for v in J[j]), blink(f), tuple(flicks(f)))
        if seen.setdefault(look, f) != f:
            same[f] = seen[look]
    return same


def borrow(sc):
    """--pause and --sit begin with a plain walk loop. Take its frames from the side view, if that was rendered with the same
    settings: then its first frame looks the same as ours."""
    import numpy as np
    side_view = lambda f: os.path.join(args.out, "loop", "frame_%04d.png" % f)
    if not os.path.exists(frame(1)):
        sc.frame_set(1)
        sc.render.filepath = frame(1)
        bpy.ops.render.render(write_still=True)
    if not os.path.exists(side_view(1)) or not whole(side_view(1)):
        return
    px = []
    for path in (frame(1), side_view(1)):
        im = bpy.data.images.load(path)
        px.append(np.empty(len(im.pixels), np.float32))
        im.pixels.foreach_get(px[-1])
        bpy.data.images.remove(im)
    if (np.abs(px[0] - px[1]) > 0.04).mean() < 0.0005:
        for f in range(2, min(WALK, LAST) + 1):
            if not flicks(f, TWITCHES["loop"]) and not os.path.exists(frame(f)) and os.path.exists(side_view(f)) and whole(side_view(f)):
                shutil.copyfile(side_view(f), frame(f))


def render_loop(sc):
    """Render every frame that is not there yet, and copy the ones that repeat."""
    for old in glob.glob(os.path.join(args.out, SHOT, "frame_*.png")):
        n = int(old[-8:-4])
        if not args.resume or n > LAST or not whole(old):
            os.remove(old)

    if CLIP:
        borrow(sc)
    same = twins()
    for f, first in same.items():
        if os.path.exists(frame(first)):
            shutil.copyfile(frame(first), frame(f))
    todo = [f for f in range(1, LAST + 1) if f not in same and not os.path.exists(frame(f))]

    def written(s, *_):
        for f, first in same.items():
            if first == s.frame_current:
                shutil.copyfile(frame(first), frame(f))
        report("rendering", done=STATUS["done"] + 1, last=time.time())
    bpy.app.handlers.render_write.append(written)
    report("rendering", todo=len(todo), started=time.time())
    sc.render.use_overwrite = False                           # skip the frames that are already there
    sc.frame_end = LAST
    sc.render.filepath = os.path.join(args.out, SHOT, "frame_")
    bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as err:                                  # Blender would report success after a crashed script
        traceback.print_exc()
        stop(f"{type(err).__name__}: {' '.join(str(err).split())}")
