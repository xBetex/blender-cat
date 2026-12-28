"""The ball of yarn: it rolls in and comes to rest. The cat comes, sees it, crouches, wiggles and pounces. It bats the ball, fetches it
back, taps it with one paw and the other, takes it into its arms and drops onto its side, and kicks it with both hind legs until
it gets away. Then the cat jumps up and gallops after it.

Time 0 is the frame in which the cat takes over from the walk; before that, the ball is alone in the picture. The picture stands still
on the floor until the cat runs off, and goes along with it from then on, as with the walk.
Times are in frames at 30 fps, angles in degrees, lengths in mesh units (4 cm), forward is -u like in rig_model.py. No Blender in here.

The leap is worked out by box.py and the roll by flop.py, each with the tables below instead of its own.
"""
import importlib.util
import math
from types import SimpleNamespace

import box
import flop
import gait
import run
import tail
from flop import curve, there
from pause import STRIDE, Stop, ease

WALK = 2 * STRIDE
ALONE = WALK                                    # so many frames show only the ball: it rolls, comes to rest and waits
WIDE = box.WIDE                                 # the picture is this much wider than the walk's
STOP = Stop(14 * STRIDE, stop=(8, 76), start=(620, 688), last_step=52, first_step=dict.fromkeys(gait.OFFSETS, 618),   # it never walks on
            stand=dict(FR=0.6, FL=-0.9, BR=-0.22, BL=0.27))

# ---------------------------------------------------------------- the ball
RADIUS = 1.12                                   # 9 cm across
AT = -17.0                                      # where it comes to rest: ahead of where the cat was at time 0
SPEED = 0.78                                    # how fast it rolls in, and away again (per frame)
SLOWS = (38, 84)                                # frames of the video in which it comes to rest
BATTED = [(149, AT), (156, -17.3), (177, -17.3), (182, -18.7), (190, -19.6), (199, -19.9), (203, -19.7), (212, -18.0), (218, -17.9), (222, -18.25), (227, -18.05),
          (230, -18.4), (235, -18.1), (239, -18.45), (246, -18.1)]                       # where it is on the floor while the cat plays with it
HELD = (240, 252, 335)                          # taken into its arms .. lets go of it
ARMS = (-1.70, -0.80, 0.15)                     # there it is then, within the cat: ahead (-), up, and to the near side
JOLTS = 0.30                                    # so far a kick pushes it
LEFT = 0.80, 170                                # only this much of the picture has something in it, while the cat isn't there and after this time
SETTLED = 97                                    # by this frame of the video ball and thread lie still
AWAY = 339                                      # from here on play.html shows the ball rolling off, with the first frames of this video
SPIN = (262, 326)                               # in between, the cat turns it so that both fit together

# ---------------------------------------------------------------- the cat
FAR = [(92, None), (112, 6.65), (132, 6.15), (138, 7.0), (142, 8.5), (148, 11.0), (153, 12.4), (160, 12.7), (182, 12.8), (198, 13.9), (212, 12.9), (236, 13.0), (252, 14.6)]
LANDED = 12.7                                   # how far it had come when its hind paws came down
KICKS = [(280, 304), (312, 335)]                # it kicks in two bursts,
BEAT = 7.6                                      # one kick in so many frames
RUNS = (364, 380)                               # it gallops off: the crouching cat becomes the running one,
FASTER = (362, 386)                             # and gets up to speed
PHASE = 0.62                                    # where in its stride it is when it begins
LOOP = 392                                      # from here on the run repeats, four strides at a time
LENGTH = LOOP + 60

GLANCE = (78, 1000, 1001, 1002)                 # wide awake (eyes.lids)
BLINKS = [(158, 3, 1, 6), (268, 3, 1, 6), (350, 3, 1, 6)]
LOOKS = [(58, 0, -5), (90, 0, -3), (150, 0, -5), (178, 0, -2), (200, 0, -5), (250, 0, -4), (336, 0, 0), (360, 0, 0), (600, 0, 0)]
TWITCH = [(98, 1), (120, -1), (206, 1), (308, 1)]
MIDDLE = 0.0


def another(module, **tables):
    """A second copy of a module: the same arithmetic, with other tables."""
    spec = importlib.util.spec_from_file_location(module.__name__ + "_with_yarn", module.__file__)
    copy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(copy)
    vars(copy).update(tables)
    return copy


NEVER = (10 ** 6, 10 ** 6 + 1, 10 ** 6 + 2, 10 ** 6 + 3)


def alone(t):
    return t < 0


def far(t):
    """How far the cat has come since time 0."""
    if t < FAR[0][0]:
        return STOP.travel(t)
    return curve([(a, STOP.travel(a) if v is None else v) for a, v in FAR], t)


def moved(t):
    """Where the cat is: ahead (-), to the near side, and how far it is turned to the viewer."""
    return -far(t), 0.0, 0.0


def glance(t):
    return 0.0


def tilt(t):
    return 0.35 * math.sin((t - 206) * 0.16) * there(196, 208, 232, 244, t) + 0.5 * there(98, 110, 120, 132, t)       # it cocks its head at the ball


def keen(t):
    """How wide its pupils are."""
    return there(70, 86, 420, 440, t)


def folded(t):
    """How far the muscles of the folded legs show."""
    return ease(80, 104, t)


def tail_time(t):
    return min(t, 84)


def kick(t, late=0.0):
    """How far the hind legs are stretched, 0 to 1, in the kicks."""
    out = 0.0
    for a, b in KICKS:
        if a < t - late < b:
            out = there(a, a + 4, b - 5, b, t - late) * (0.5 - 0.5 * math.cos(2 * math.pi * (t - late - a) / BEAT)) ** 0.8
    return max(out, there(328, 334, 338, 346, t))                # the last one is the strongest


# ---------------------------------------------------------------- its front paws on the ball
# Each front paw as (time, where its toes are on the floor's line, how high, how far from the middle line, how far the wrist is bent)
PAWS = dict(
    FR=[(150, -17.0, 3.0, 0.55, 0.2), (154, -17.35, 2.15, 0.55, 0.3), (167, -17.4, 2.0, 0.55, 0.3), (171, -16.6, 2.0, 1.3, 0.5), (175, -15.7, 1.5, 1.5, 0.6), (178, -16.35, 1.3, 1.0, 0.0),
        (181, -17.2, 1.35, 0.6, -0.4), (184, -17.7, 1.4, 0.7, -0.2), (190, -17.2, 0.0, 1.0, 0.0), (208, -17.0, 0.0, 1.2, 0.0), (211, -17.2, 0.0, 1.3, 0.0),
        (213, -17.7, 0.9, 1.25, 0.4), (216, -18.5, 3.05, 1.15, 0.7), (219, -18.5, 2.25, 0.5, 0.0), (223, -17.4, 1.0, 1.2, 0.3), (227, -16.9, 0.0, 1.3, 0.0), (228, -16.9, 0.0, 1.3, 0.0),
        (230, -17.5, 0.9, 1.25, 0.4), (233, -18.6, 3.05, 1.15, 0.7), (236, -18.7, 2.25, 0.5, 0.0), (240, -18.9, 2.1, 1.0, 0.0), (244, -18.7, 1.6, 1.55, 0.0), (250, -17.6, 1.4, 1.5, 0.2)],
    FL=[(154, -16.6, 0.0, 1.5, 0.0), (188, -16.6, 0.0, 1.5, 0.0), (191, -17.5, 0.8, 1.4, 0.3), (195, -19.6, 2.3, 1.0, 0.5), (199, -21.1, 2.4, 1.1, 0.1), (202, -21.0, 1.3, 1.25, -0.5),
        (212, -19.1, 1.1, 1.3, -0.5), (217, -17.3, 0.6, 1.5, 0.2), (219, -16.9, 0.0, 1.5, 0.0), (221, -17.4, 0.9, 1.4, 0.4), (224, -18.5, 3.05, 1.15, 0.7), (227, -18.6, 2.25, 0.5, 0.0),
        (232, -17.4, 0.9, 1.2, 0.3), (236, -17.0, 0.0, 1.5, 0.0), (242, -18.9, 1.0, 1.3, 0.0), (250, -17.6, 0.8, 1.35, 0.2)])
STANDS = dict(BR=0.95, BL=0.35)                 # where its hind paws come down, ahead of standing,
AGAIN = dict(FR=0.3, FL=-0.4, BR=1.0, BL=1.5)   # and where all four are when it gets up
AIR = dict(fore=(135, 140, 149, 154), hind=(143, 147, 156, 161))                         # when its legs are in the air for the pounce


def paws(t):
    """Every paw like pause.Stop.paws; from the pounce on, the front ones are where the ball is."""
    out = STOP.paws(t)
    if t <= FAR[0][0]:
        return out
    for leg, again in AGAIN.items():
        kind = gait.kind(leg)
        if t <= AIR[kind][1]:
            out[leg] = dict(out[leg], ahead=out[leg]["ahead"] + STOP.travel(t) - far(t))
            continue
        if kind == "hind":                                      # they stay where they came down, until it drops
            ahead = STANDS[leg] + LANDED - far(t)
            ahead += (again - ahead) * ease(236, 248, t)
            out[leg] = dict(ahead=ahead, s=None, size=1.0, left=ahead, wide=0.95 + 0.3 * ease(230, 244, t))
        elif t < 300:
            at, up, wide, bend = (curve([(row[0], row[k]) for row in PAWS[leg]], t) for k in (1, 2, 3, 4))
            ahead = -2.88 - far(t) - at
            out[leg] = dict(ahead=ahead, s=None, size=1.0, left=ahead, wide=wide, up=up, curl=-bend)
        else:
            out[leg] = dict(ahead=again, s=None, size=1.0, left=again, wide=0.7)
    return out


# ---------------------------------------------------------------- crouching, pouncing and playing on its feet
stalk = another(
    box, STOP=STOP, paws=paws, AIR=AIR, REACHES=dict(fore=(142, 149), hind=(146, 152)), ON_BOX=(0.0, 0, 1), WIGGLE=(110, 134, 5.6), SNIFFS=(-40, -10, 9),
    REAR=[(80, 0), (104, -1.35), (132, -1.5), (137, -1.2), (142, -0.1), (148, 1.2), (153, 1.0), (160, -0.4), (168, -0.8), (184, -0.5), (198, -0.4), (212, -0.7),
          (240, -1.0), (360, -1.0)],
    FRONT=[(80, 0), (104, -1.9), (132, -2.05), (137, -1.4), (142, 0.7), (147, 1.1), (152, -0.3), (158, -1.5), (168, -1.35), (176, -0.9), (184, -1.4), (199, -2.0), (212, -1.5),
           (240, -1.7), (360, -1.0)],
    BENT=[(96, 0), (114, 0.4), (134, 0.5), (142, -0.5), (150, 0.2), (158, 0.8), (180, 0.4), (200, 0.0), (214, 0.5), (240, 0.8), (360, 0.8)],
    NECK=[(78, -0.36), (100, -0.80), (132, -0.74), (142, -0.55), (150, -0.85), (160, -0.80), (176, -0.70), (186, -0.75), (200, -0.85), (213, -0.62), (238, -0.60), (250, -0.9), (360, -0.7)],
    NOSE=[(78, -0.24), (100, -0.12), (132, -0.10), (142, -0.20), (150, -0.50), (160, -0.80), (178, -0.45), (190, -0.30), (202, -0.50), (214, -0.78), (240, -0.78), (250, -0.7), (360, -0.3)])


def hanging(leg, kind, side, t, loose, up, long, swing):
    """The directions of a leg's bones while the cat lies: the front ones around the ball, the hind ones kicking it."""
    tucked = hug.TUCK[kind]
    if kind == "fore":
        around = ((-34, 16), (24, 6), (-8, -22), (-44, -44)) if side > 0 else ((-30, 16), (20, 8), (-10, -24), (-48, -40))
        off = there(333, 338, 344, 352, t)                      # it reaches after the ball
        around = [(a + k * off, o * (1 - off)) for (a, o), k in zip(around, (74, 26, 50, 90))]
        gives = 5 * kick(t)
        around = [(a + gives * m, o) for (a, o), m in zip(around, (1, -1, 0, 0))]
    else:
        k = kick(t, 0.0 if side > 0 else 1.2)
        bent, straight = ((98, 6), (-22, 0), (84, 0), (66, 0)), ((66, 4), (22, 0), (50, 0), (72, 0))
        around = [(a + (b - a) * k + (3 if side > 0 else -4), o + (q - o) * k) for (a, o), (b, q) in zip(bent, straight)]
    return [(a + (b - a) * loose, o + (q - o) * loose) for (a, o), (b, q) in zip(tucked, around)]


# ---------------------------------------------------------------- lying on its side with the ball
hug = another(
    flop, STOP=SimpleNamespace(paws=paws), LYING=(238, 250, 366, 378), SNIFF=NEVER, GLANCE=NEVER, TILT=NEVER, STRETCH=NEVER, ON_BACK=NEVER, BATS=[], LANDS=(268, 276), LAID={},
    SHOULDERS=[(244, 0), (252, 14), (261, 56), (269, 86), (278, 96), (292, 88), (306, 97), (320, 89), (334, 96), (342, 84), (350, 50), (358, 14), (366, 0)],
    HIPS=[(249, 0), (257, 10), (265, 46), (272, 84), (283, 95), (299, 88), (314, 97), (328, 90), (340, 88), (349, 66), (357, 36), (365, 8), (371, 0)],
    HEAD=[(244, 0), (256, 12), (268, 46), (280, 74), (300, 82), (330, 78), (338, 48), (348, 16), (358, 0)],
    FRONT=[(236, 0.65), (252, 0.95), (262, 1), (350, 1), (364, 0.75), (378, 0.4)], REAR=[(236, 0.38), (250, 0.42), (262, 0.8), (270, 1), (344, 1), (353, 0.62), (362, 0.42), (380, 0.38)],
    SWING=[(244, 0), (300, 0)], SIDEWAYS=[(244, 0), (300, 0)],
    BENT=[(238, 0.7), (254, 0.45), (272, 0.35), (288, 1.15), (304, 0.9), (316, 1.2), (332, 0.6), (346, 0.8), (374, 0.4)], CURL=dict(chest=14, loin=16, hips=26),
    LIMP=dict(fore=(246, 260, 350, 364), hind=(250, 264, 350, 365)), LOOSE=(254, 268, 338, 354), HEAD_LIES=(246, 262, 348, 366),
    WAGS=(252, 282, 340, 360), TAIL_LIES=(240, 266, 346, 370),
    NECK_LIES=[(250, -1.05), (268, -1.25), (286, -1.4), (304, -1.25), (318, -1.42), (332, -1.3), (344, -0.75), (362, -0.6)],
    NOSE_LIES=[(250, -0.75), (270, -1.05), (330, -1.1), (344, -0.35), (362, -0.24)], NECK_TURN=[(244, 0), (300, 0)], NOSE_TURN=[(244, 0), (300, 0)], hanging=hanging)


def tail_of(t, root, line):
    """Low and straight behind it while it stalks, the tip twitching; level in the pounce, and lashing while it plays."""
    seg, done, at, out = [math.dist(p, q) for p, q in zip(line, line[1:])], 0.0, root, {"tail0": root}
    low, play, leap = there(80, 104, 136, 146, t), there(150, 164, 236, 248, t), there(134, 141, 151, 162, t)
    for i, l in enumerate(seg):
        s = (done + l / 2) / sum(seg)
        up, side = tail.angles(s, t % WALK, tail_time(t), STOP.pace(t))
        twitch = s ** 3 * math.sin(2 * math.pi * t / 13) * (0.4 + 0.6 * math.sin(2 * math.pi * t / 47) ** 2)
        up += (-14 + 34 * s * s + 34 * twitch - up) * low + (34 + 26 * s + 10 * math.sin(2 * math.pi * t / 31 - 2 * s) - up) * play * (1 - low)
        side += (26 * twitch - side) * low + (44 * s * math.sin(2 * math.pi * t / 23 - 1.8 * s) - side) * play * (1 - low)
        up += (6 + 18 * s - up) * leap                          # it streams out behind
        up, side = math.radians(up), math.radians(side)
        at = at[0] + l * math.cos(up) * math.cos(side), at[1] + l * math.sin(up), at[2] + l * math.cos(up) * math.sin(side)
        out[f"tail{i + 1}"] = at
        done += l
    return out


def stride(t):
    """Where the running cat is in its stride."""
    return (PHASE + (t - RUNS[0]) * 2 / run.STRIDE) % 1


def pose(t, marks, standing):
    """Every joint at time t, as (ahead -, up, to the near side), within the cat. standing: the same from the walk (rig_model.py)."""
    into, off = ease(74, 86, t), ease(*RUNS, t)
    if not into:
        return standing
    found = dict(standing)
    if off < 1:
        own = stalk.crouched(t, marks, False)
        own.update(tail_of(t, own["tail0"], marks["TAIL"]))
        found = {k: tuple(a + (b - a) * into for a, b in zip(q, own[k])) for k, q in standing.items()}
        found = hug.pose(t, marks, found)
    if off:
        gallop = run.pose(stride(t), marks)
        found = {k: tuple(a + (b - a) * off for a, b in zip(q, gallop[k])) for k, q in found.items()}
    return found


def ran(t):
    """How far the cat has run by then: so far has the picture moved on."""
    a, b = FASTER
    u = max(0.0, min(1.0, (t - a) / (b - a)))
    return 2 * run.SPEED * ((b - a) * (u ** 3 - u ** 4 / 2) + max(0.0, t - b))


# ---------------------------------------------------------------- the ball's way
def comes(f):
    """How far the ball still has to roll in frame f of the video (from 1), before it is at rest."""
    a, b = SLOWS
    left = lambda x: SPEED * (b - a) / 3 * (1 - (x - a) / (b - a)) ** 3
    return 0.0 if f >= b else left(f) if f >= a else left(a) + SPEED * (a - f)


def ball(t, place):
    """The middle of the ball, as (ahead -, up, to the near side) in the picture, and how much of it is held. Its height counts only
    while it is held: on the floor it lies as high as its shape is. place(t, point): from within the cat into the picture."""
    if t < 0:
        return (AT, 0.0, 0.0), 0.0
    floor = curve(BATTED, min(t, 246)), 0.0, 0.0
    held = there(*HELD[:2], HELD[2], HELD[2] + 1, t)
    arms = lambda s: place(s, (ARMS[0] - JOLTS * kick(s - 1), ARMS[1] - 0.5 * JOLTS * kick(s - 1), ARMS[2]))
    if t <= HELD[2]:
        spot = arms(t)
        return tuple(a + (b - a) * held for a, b in zip(floor, spot)), held
    out, since = arms(HELD[2]), t - HELD[2]                      # it slips away, past its paws and its head
    quick = SPEED * since + 0.9 * (1 - math.exp(-since / 3))
    return (out[0] - quick, max(0.0, out[1] + 0.16 * since - 0.07 * since * since), out[2] + 1.5 * (1 - math.exp(-since / 3))), 0.0


# ---------------------------------------------------------------- the loose thread
LONG, KNOTS = 9.0, 40                           # how long it is, and how many points it is worked out with
THIN = 0.034 * RADIUS                           # half as thick as it is
TIED = (0.20, -0.25, 0.95)                      # where it leaves the ball: on the side of the viewer, so it isn't wound up as the ball rolls
FALLS, DRAGS = 0.28, 0.35                       # its weight (per frame, per frame), and how much of its speed the floor takes in every step
STEPS = 10                                      # so many small steps in a frame


def turn(axis, angle):
    import numpy as np
    x, y, z = np.array(axis) / (math.sqrt(sum(a * a for a in axis)) or 1.0)
    k = np.array(((0, -z, y), (z, 0, -x), (-y, x, 0)))
    return np.eye(3) + math.sin(angle) * k + (1 - math.cos(angle)) * k @ k


def rolls(way, first, held):
    """How the ball lies in every frame: it rolls without slipping wherever the floor carries it. way: its middle in every frame."""
    import numpy as np
    out = [np.array(first)]
    for (u0, _, x0), (u1, _, x1), h in zip(way, way[1:], held[1:]):
        du, dx = (u1 - u0) * (1 - h), (x1 - x0) * (1 - h)
        far_ = math.hypot(du, dx)
        out.append(turn((dx, 0, -du), far_ / RADIUS) @ out[-1] if far_ > 1e-9 else out[-1])
    return out


def thread(way, lies, start=None):
    """The loose thread in every frame: points that keep their distance, fall, drag over the floor and slide around the ball."""
    import numpy as np
    gap, tied = LONG / (KNOTS - 1), np.array(TIED) / np.linalg.norm(TIED) * RADIUS
    way = np.array(way, float)
    if start is None:                                           # laid out behind the ball
        p = way[0] + lies[0] @ tied + np.outer(np.arange(KNOTS) * gap, (0.97, 0, 0.06))
        p[:, 1] = np.maximum(THIN, p[0, 1] - np.arange(KNOTS) * gap * 0.8)
        v = np.zeros_like(p) + (way[1] - way[0]) / STEPS
    else:
        p, v = start[0] + way[0], start[1].copy()
    out, speeds = [p.copy()], [v.copy()]
    for i in range(1, len(way)):
        for k in range(1, STEPS + 1):
            mid = way[i - 1] + (way[i] - way[i - 1]) * k / STEPS
            hold = mid + (lies[i - 1] + (lies[i] - lies[i - 1]) * k / STEPS) @ tied
            old = p.copy()
            v[:, 1] -= FALLS / STEPS ** 2
            p = p + v * 0.995
            for _ in range(24):
                p[0] = hold
                for a in (0, 1):                                # every other piece, then the rest
                    d = p[a + 1::2] - p[a:-1:2]
                    l = np.linalg.norm(d, axis=1, keepdims=True)
                    push = d * (1 - gap / np.maximum(l, 1e-9)) * 0.5
                    p[a:-1:2] += push
                    p[a + 1::2] -= push
                bend = (p[:-2] + p[2:]) / 2 - p[1:-1]           # yarn doesn't like sharp corners
                p[1:-1] += 0.06 * bend
                away = p[1:] - mid
                l = np.linalg.norm(away, axis=1, keepdims=True)
                inside = np.maximum(0.0, RADIUS * 1.03 + THIN - l)
                p[1:] += away / np.maximum(l, 1e-9) * inside
                p[:, 1] = np.maximum(p[:, 1], THIN)
            p[0] = hold
            v = p - old
            lying = p[:, 1] < THIN * 1.5
            v[lying] *= 1 - DRAGS
            fast = np.linalg.norm(v, axis=1, keepdims=True)
            v *= np.minimum(1.0, 0.5 / np.maximum(fast, 1e-9))
        out.append(p.copy())
        speeds.append(v.copy())
    return out, speeds


def play(place):
    """Ball and thread through the whole video: for every frame from 1 on the ball's middle, how it lies, how much it is held, and the
    thread. The ball goes round in a circle here: it rolls out of the picture exactly as it rolled in, so that play.html can go on
    with the first frames of the video. To that end it is all worked out twice, and the cat turns the ball a little in its arms."""
    import numpy as np
    count = ALONE + AWAY
    way, held = [], []
    for f in range(1, count + 2):
        t = f - ALONE - 1
        at, h = ball(t, place)
        way.append((at[0] + comes(f), 0.0, 0.0) if t < 0 else at)
        held.append(h)
    way = np.array(way)
    way[:, 1] = np.maximum(way[:, 1], RADIUS)                   # near enough for the thread; rig_yarn.py looks at its real shape
    lies = rolls(way, np.eye(3), held)
    loose, speeds = thread(way, lies)
    last = count                                                # the frame that has to look like the first
    goal, begin = lies[last], (loose[last] - way[last], speeds[last])
    lies2 = rolls(way, goal, held)
    missing = goal @ lies2[last].T                              # turned by this, it would arrive as it began
    after = {i: lies2[last] @ lies2[i].T for i in range(ALONE + 1 + SPIN[0], last + 1)}         # what it still rolls from there
    angle = math.acos(max(-1.0, min(1.0, (np.trace(missing) - 1) / 2)))
    axis = np.array((missing[2, 1] - missing[1, 2], missing[0, 2] - missing[2, 0], missing[1, 0] - missing[0, 1]))
    for i, rest in after.items():
        part = turn(axis if np.linalg.norm(axis) > 1e-6 else (0, 0, 1), angle * ease(*SPIN, i - ALONE - 1))
        lies2[i] = rest.T @ part @ rest @ lies2[i]
    loose2, _ = thread(way, lies2, begin)
    for i in range(ALONE + 1 + SPIN[0], last + 1):              # and the thread falls into place while the ball is in its arms
        w = ease(SPIN[0] + 14, SPIN[1], i - ALONE - 1)
        loose2[i] = loose2[i] + (loose[i] - loose2[i]) * w
    return way, lies2, held, loose2
