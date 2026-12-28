"""The flop: the cat stops, sniffs at something on the floor and dabs at it, looks at you with a tilted head, and then drops onto
its shoulder, stretches on its side, rolls over and lies belly up with its paws in the air. It rolls back, gathers its legs and
walks on.

Like the pause it replaces whole walk loops exactly (five here). Standing, it is the cat of pause.py. Lying, the whole skeleton
is turned over (turned, below), and the pose is worked out within the cat: up is still toward its back. A cat doesn't turn like
a log: the shoulders go first, the hips follow, the head has its own mind, and the back bends all the while.
Times are in frames at 30 fps, angles in degrees, lengths in mesh units (4 cm). Pure Python.
"""
import math

import gait
import sit
from pause import STRIDE, Stop, ease

ON = 4 * STRIDE                                 # it walks on this much later than in the pause
STOP = Stop(6 * STRIDE + ON, stop=(8, 76), start=(218 + ON, 286 + ON), last_step=52, first_step=dict.fromkeys(gait.OFFSETS, 216 + ON),
            stand=dict(FR=0.6, FL=-0.9, BR=-0.22, BL=0.27),
            extra=dict(FR=[(112, 124, 1.75, 0.6, 0.8), (128, 140, 0.6, 0.8, 0.5),       # dabs at what it smells,
                           (175, 187, 2.1, 0.9, 0.5), (403, 413, 0.6, 0.8, 0.5)],       # and lies down over its front paws, which come back after
                       FL=[(181, 193, 1.8, 0.9, 0.5), (408, 418, -0.7, 0.8, 0.5)]))
LYING = (72, 84, 412, 423)                      # from .. to: the poses in here, not those of the walk
SNIFF = (80, 100, 136, 152)                     # the head goes down to the floor, and up again
GLANCE = (150, 168, 178, 194)                   # it looks at you,
TILT = (156, 167, 176, 188)                     # with a tilted head
BLINKS = [(172, 3, 1, 6), (300, 12, 6, 20), (364, 3, 1, 6)]
LOOKS = [(60, 0, -4), (74, 0, -6), (104, 0, -4), (146, 0, 0), (174, 0, 0), (240, 0, 0), (268, 0, 0), (340, 0, 0), (400, 0, 0)]
TWITCH = [(140, 1), (324, 1)]

# What each part does, as (time, value): it passes through all of them without stopping.
SHOULDERS = [(188, 0), (199, 14), (209, 58), (217, 88), (226, 95), (240, 90), (251, 97), (262, 134), (272, 162), (283, 168), (297, 157),
             (311, 169), (325, 157), (339, 166), (351, 146), (362, 106), (374, 86), (385, 50), (395, 13), (403, 0)]     # how far they are turned over
HIPS = [(197, 0), (207, 9), (216, 44), (224, 84), (232, 94), (247, 88), (259, 95), (271, 126), (283, 156), (294, 160), (306, 148), (320, 163),
        (334, 149), (347, 158), (360, 128), (372, 96), (382, 80), (393, 42), (403, 8), (409, 0)]                       # and the hips, always later
HEAD = [(186, 0), (200, 14), (212, 40), (222, 58), (240, 44), (252, 62), (264, 118), (276, 160), (290, 172), (310, 164), (330, 174), (346, 160),
        (358, 108), (370, 58), (382, 24), (395, 0)]             # the head, which a cat likes to keep the right way up
FRONT = [(183, 0), (195, 0.60), (206, 1), (390, 1), (403, 0.78), (418, 0)]             # how far the shoulders go down to the floor
REAR = [(186, 0), (200, 0.36), (211, 0.66), (221, 1), (392, 1), (405, 0.72), (418, 0)]  # and the rump
SWING = [(196, 0), (214, 5), (232, 9), (262, 2), (290, -7), (340, -5), (366, 4), (384, 6), (402, 0)]                   # it doesn't roll along a line
BENT = [(196, 0), (212, 0.9), (224, 0.8), (238, -0.55), (252, 0.9), (268, 1.0), (284, 0.25), (340, 0.3), (356, 1.0), (374, 0.8), (396, 0)]
                                                # the back: 1 curled up, below 0 stretched
SIDEWAYS = [(262, 0), (276, 0.75), (290, -0.8), (304, 0.85), (318, -0.85), (332, 0.8), (346, -0.5), (358, 0)]          # and bent to the side: it wriggles
LIMP = dict(fore=(194, 209, 386, 402), hind=(200, 216, 387, 404))       # its legs leave the floor, tucked in as it tips over,
LOOSE = (206, 236, 356, 388)                    # and relax once it lies on its side
STRETCH = (224, 238, 241, 255)                  # there it stretches,
ON_BACK = (252, 284, 342, 368)                  # and then come the paws up in the air
BATS = [("FR", 278, 300), ("FL", 296, 318), ("FR", 314, 336)]       # the front paws bat at the air
LANDS = (218, 225, 281, 370)                    # moments when it has dropped: the legs go on a little and swing back

HEAD_LIES = (196, 216, 384, 402)                # from .. to: the head follows its own tables below
WAGS, TAIL_LIES = (204, 244, 372, 396), (182, 212, 394, 418)          # the lying tail sweeps the floor; and it lies on it

DROP = 2.45                                     # how far the crouching body goes down
BOW = 13                                        # how far the shoulders sink to let the nose reach the floor
LEVEL = 4                                       # and on its back, so that shoulders and rump both touch it
CURL = dict(chest=12, loin=13, hips=22)         # the curled back of the lying cat
CURVE = 0.62                                    # how far the middle of the back goes to the side as it wriggles
# The directions of the bones: 0 straight down from the back, + forward. Then how far they stand out to the side.
TUCK = dict(fore=((-50, 0), (74, 0), (78, 0), (88, 0)), hind=((92, 4), (-72, 0), (76, 0), (84, 0)))
SIDE = dict(fore=((-18, 0), (34, 0), (2, 0), (24, 0)), hind=((58, 2), (-24, 0), (30, 0), (52, 0)))
LONG = dict(fore=((38, 0), (58, 0), (62, 0), (70, 0)), hind=((14, 2), (-34, 0), (-22, 0), (-8, 0)))
BACK = dict(fore=((-46, 18), (58, 2), (-52, -8), (-78, 0)), hind=((64, 50), (-52, -14), (44, -6), (72, 0)))
OTHER = dict(BL=((-22, -10), (16, 6), (-30, 0), (-34, 0)), FL=((12, 4), (-20, 0), (14, 0), (6, 0)), FR=((-3, 0), (6, 0), (0, 0), (0, 0)))
                                                # no two legs lie the same way
# The head: how far the neck is lowered (radians from the sculpted one) and the nose, then how far both turn to the near side.
NECK = dict(stand=-0.36, sniff=-1.38, crouch=-0.62)
NOSE = dict(stand=-0.24, sniff=-0.62, crouch=-0.24)
NECK_LIES = [(200, -0.62), (216, -0.95), (238, -0.62), (254, -0.98), (274, -1.26), (344, -1.26), (362, -0.92), (384, -0.66), (396, -0.62)]
NOSE_LIES = [(200, -0.24), (216, -0.30), (238, -0.10), (254, -0.45), (276, -0.80), (342, -0.80), (362, -0.35), (384, -0.24)]
NECK_TURN = [(196, 0), (212, 10), (238, 26), (254, 6), (272, -14), (288, -27), (338, -27), (356, -6), (372, 16), (392, 0)]
NOSE_TURN = [(196, 0), (212, 12), (238, 34), (254, 4), (272, -34), (288, -70), (338, -70), (356, -18), (372, 22), (392, 0)]
AXIS = dict(fore=5.25, hind=5.45)               # the spine's height, around which shoulders and hips turn
LAID = {}                                       # how the turned cat has to be lifted and tipped to lie on the floor, by time: rig_model.py measures it
SINK, EARS = 0.08, 0.75                         # and how far it sinks in: it is soft, and its ears fold
ROLLS = 0.8                                     # it rolls away from you like a barrel of this radius


def there(a, b, c, d, t):
    return ease(a, b, t) - ease(c, d, t)


def curve(rows, t):
    """A smooth way through a table of (time, value) that never overshoots and only rests where the values do."""
    if t <= rows[0][0]:
        return rows[0][1]
    if t >= rows[-1][0]:
        return rows[-1][1]
    i = next(i for i in range(len(rows) - 1) if rows[i + 1][0] >= t)
    pace = lambda k: (rows[k + 1][1] - rows[k][1]) / (rows[k + 1][0] - rows[k][0])

    def slope(k):
        if k in (0, len(rows) - 1) or pace(k - 1) * pace(k) <= 0:
            return 0.0
        a, b = rows[k][0] - rows[k - 1][0], rows[k + 1][0] - rows[k][0]
        return 3 * (a + b) / ((2 * b + a) / pace(k - 1) + (b + 2 * a) / pace(k))
    (a, x), (b, y) = rows[i:i + 2]
    s, h = (t - a) / (b - a), b - a
    return (x * (1 + 2 * s) + h * s * slope(i)) * (1 - s) ** 2 + (y * (3 - 2 * s) - h * (1 - s) * slope(i + 1)) * s * s


def between(rows, t):
    if t <= rows[0][0]:
        return rows[0][1]
    for (a, x), (b, y) in zip(rows, rows[1:]):
        if t <= b:
            return x + (y - x) * (t - a) / (b - a)
    return rows[-1][1]


def glance(t):
    return there(*GLANCE, t)


def tilt(t):
    return -0.7 * there(*TILT, t)                                # the near ear down, so the far one stays in sight


def over(t):
    """How far the cat as a whole is turned over: half-way between shoulders and hips."""
    return (curve(SHOULDERS, t) + curve(HIPS, t)) / 2


def turned(t):
    """How the whole cat lies: turned over, tipped (nose up) and swung round (degrees), moved away from the viewer, and lifted."""
    lift, tip = LAID.get(t, (0.0, 0.0))
    return over(t), tip, curve(SWING, t), ROLLS * math.radians(over(t)), lift


def lies(t):
    return over(t) > 0


def twist(t):
    """How far each part is turned against the whole (degrees)."""
    mid = over(t)
    front, rear, head = curve(SHOULDERS, t) - mid, curve(HIPS, t) - mid, curve(HEAD, t) - mid
    return dict(chest=front, spine_front=front, loin=0.0, hips=rear, neck=(front + head) / 2, head=head, fore=front, hind=rear)


def tail_time(t):
    """The tail's moods are those of the pause: the question mark comes while it is curious, and is over when it gets up."""
    return t if t < 300 else t - 148


def folded(t):
    """How far the muscles of the folded legs show, 0 while it stands."""
    return curve(REAR, t)


def swings(t):
    """The legs go on for a moment when the body has dropped (degrees)."""
    return sum(9 * math.exp(-(t - a) / 7) * (1 - math.exp(-((t - a) / 3) ** 2)) * math.sin((t - a) * 0.5) for a in LANDS if t > a)


def matrix(t):
    """The turned cat's directions in the world, as rows of (back, near, up): each says what a step in the cat does."""
    a, tip, swing, _, _ = turned(t)
    a, b, c = math.radians(-a), math.radians(tip), math.radians(swing)
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    m = ((cb * cc, sa * sb * cc - ca * sc, ca * sb * cc + sa * sc), (cb * sc, sa * sb * sc + ca * cc, ca * sb * sc - sa * cc), (-sb, sa * cb, ca * cb))
    return m                                                    # Blender's rotation_euler (a, b, c), for (x back, y away, z up)


def add(a, b, k=1.0):
    return a[0] + b[0] * k, a[1] + b[1] * k


def sub(a, b):
    return a[0] - b[0], a[1] - b[1]


def rot(v, a):
    c, s = math.cos(a), math.sin(a)
    return v[0] * c - v[1] * s, v[0] * s + v[1] * c


def angle(v):
    """The direction of a bone in (back, down): 0 down, + forward."""
    return math.degrees(math.atan2(-v[0], v[1]))


def bone(a, l, way, out=0.0):
    k = math.cos(math.radians(out)) * l
    return a[0] - math.sin(math.radians(way)) * k, a[1] + math.cos(math.radians(way)) * k


def joint(a, c, l1, l2, side):
    d = sub(c, a)
    far = math.hypot(*d) or 1e-6
    reach = min(max(far, abs(l1 - l2) + 0.05), (l1 + l2) * 0.998)
    k = math.acos(max(-1.0, min(1.0, (l1 * l1 + reach * reach - l2 * l2) / (2 * l1 * reach))))
    return add(a, rot((d[0] / far, d[1] / far), side * k), l1)


def swipe(leg, t):
    """How far a front paw is stretched up into the air."""
    return max([math.sin(math.pi * (t - a) / (b - a)) ** 2 for l, a, b in BATS if l == leg and a < t < b], default=0.0)


def mixed(*weighted):
    """Poses of one leg, mixed: (weight, pose)."""
    return [tuple(sum(w * p[i][k] for w, p in weighted) for k in (0, 1)) for i in range(4)]


def hanging(leg, kind, side, t, loose, up, long, swing):
    """The directions of a leg's bones while it is off the floor."""
    free = mixed((1 - loose, TUCK[kind]), (loose * (1 - up) * (1 - long), SIDE[kind]), (loose * (1 - up) * long, LONG[kind]), (loose * up, BACK[kind]))
    under = (1 - loose) * (side < 0)                            # the far legs, which it rolls over, fold away toward the middle
    free = [(a, o - k * under) for (a, o), k in zip(free, (34, 38, 30, 16) if kind == "hind" else (16, 22, 18, 10))]
    free = [(a + da * loose * (0.5 + 0.5 * up), o + do * up) for (a, o), (da, do) in zip(free, OTHER.get(leg, ((0, 0),) * 4))]
    lag = swing * loose * (1.0 if side > 0 else 0.6)
    if kind == "fore":
        s, kneads = swipe(leg, t), 9 * up * math.sin(t * 2 * math.pi / 31 + (0 if side > 0 else 2.2))
        return [(a + k * s + (kneads + lag) * m, o) for (a, o), k, m in zip(free, (46, -40, 48, 74), (1, -1, 1.5, 1.5))]
    kicks = 7 * up * math.sin(t * 2 * math.pi / 43 + (1 if side > 0 else 3.4))
    return [(a + (kicks + lag) * m, o + 0.6 * kicks * w) for (a, o), m, w in zip(free, (1, -1.4, 1.3, 1.3), (1, 0, 0, 0))]


def pose(t, marks, standing):
    """Every joint at time t, as (ahead -, up, to the near side), within the cat. standing: the same from the walk (rig_model.py)."""
    FORE, HIND, SPINE, SOLE, LINE = (marks[k] for k in ("FORE", "HIND", "SPINE", "SOLE", "TAIL"))
    flat = lambda q: (q[0], -q[1])                              # up is negative in here
    blend = there(*LYING, t)
    if not blend:
        return standing
    sniff, low_front, low = there(*SNIFF, t), curve(FRONT, t), curve(REAR, t)
    loose, up, long = there(*LOOSE, t), there(*ON_BACK, t), there(*STRETCH, t)
    down = there(*HEAD_LIES, t)                                 # the head's own tables take over
    drop = marks["BODY_DROP"] + DROP * low
    bob = 0.03 * sniff * math.sin(t * 2 * math.pi / 11)
    hub = flat(HIND["hip"])
    bow = math.radians(-BOW * sniff - LEVEL * up) - math.asin(DROP * (low_front - low) / (HIND["hip"][0] - FORE["shoulder"][0]))

    def front(q):                                               # the shoulders sink around the hips
        return add(add(hub, rot(sub(q, hub), bow)), (0.0, drop))
    curl = {k: math.radians(v) * curve(BENT, t) for k, v in CURL.items()}
    back = {j: front(flat(SPINE[j])) for j in ("chest", "neck")}
    lean = bow
    for a, c, k in (("chest", "waist", "chest"), ("waist", "hips", "loin"), ("hips", "pelvis", "hips")):
        lean += curl[k]
        back[c] = add(back[a], rot(sub(flat(SPINE[c]), flat(SPINE[a])), lean - 0.9 * bow * (k == "hips")))

    def rear(q):
        return add(back["pelvis"], rot(sub(q, flat(SPINE["pelvis"])), lean - 0.9 * bow))
    # bent to the side: the middle goes one way, both ends the other, and shoulders and hips turn with them
    side_bend = CURVE * curve(SIDEWAYS, t)
    middle, half = (SPINE["chest"][0] + SPINE["pelvis"][0]) / 2, (SPINE["pelvis"][0] - SPINE["chest"][0]) / 2
    beside = lambda u: side_bend * (0.5 - ((u - middle) / half) ** 2)
    yaws = dict(fore=math.atan(2 * side_bend / half), hind=-math.atan(2 * side_bend / half))    # a step back leads this far to the near side
    out = {j: (*q, beside(SPINE[j][0]) if j != "neck" else beside(SPINE["chest"][0]) + (SPINE["neck"][0] - SPINE["chest"][0]) * math.tan(yaws["fore"]))
           for j, q in back.items()}
    parts = {k: math.radians(v) for k, v in twist(t).items()}

    def roll(q, x, k, axis):                                    # around the spine; near side up is +
        z = -q[1] - axis
        return q[0], -(axis + z * math.cos(k) + x * math.sin(k)), x * math.cos(k) - z * math.sin(k)
    # the head
    stood = lambda T: T["stand"] + (T["sniff"] - T["stand"]) * sniff + (T["crouch"] - T["stand"]) * low_front
    neck_down = stood(NECK) + (curve(NECK_LIES, t) - stood(NECK)) * down
    nose_down = stood(NOSE) + (curve(NOSE_LIES, t) - stood(NOSE)) * down
    neck = rot(sub(flat(SPINE["headj"]), flat(SPINE["neck"])), neck_down + bob + 0.4 * bow)
    skull = rot(sub(flat(SPINE["nose"]), flat(SPINE["headj"])), nose_down + 1.6 * bob)
    turn_neck, turn_head = (math.radians(k * glance(t) + curve(T, t)) for k, T in ((27, NECK_TURN), (68, NOSE_TURN)))
    aside = lambda v, a: (v[0] * math.cos(a), v[1], -v[0] * math.sin(a))                    # turned to the near side

    def tipped(v, k):                                           # and rolled around the line of the back
        u, down_, x = v
        return u, down_ * math.cos(k) - x * math.sin(k), x * math.cos(k) + down_ * math.sin(k)
    out["neck"] = roll(out["neck"][:2], out["neck"][2], parts["fore"], AXIS["fore"] - drop)
    out["headj"] = tuple(a + b for a, b in zip(out["neck"], tipped(aside(neck, turn_neck), parts["neck"])))
    out["nose"] = tuple(a + b for a, b in zip(out["headj"], tipped(aside(skull, turn_head), parts["head"])))
    paws, swing = STOP.paws(t), swings(t)
    for name, leg, kind, side in marks["LEGS"]:
        L, p = FORE if kind == "fore" else HIND, paws[leg]
        limp = there(*LIMP[kind], t)
        names = ("shoulder", "elbow", "wrist", "ankle", "toe") if kind == "fore" else ("hip", "knee", "hock", "ankle", "toe")
        size = [math.dist(L[a][:2], L[b][:2]) for a, b in zip(names, names[1:])]
        root = (front if kind == "fore" else rear)(flat(L[names[0]]))
        # on the floor: the paw is where the step puts it, and the leg folds to reach it
        high, turn, arc = gait.paw(kind, p)
        ankle, toe, pad = flat(L["ankle"]), flat(L["toe"]), flat(SOLE[kind][0])
        floor = (pad[0] - p["ahead"], -high)
        A, T = (add(floor, rot(sub(q, pad), turn)) for q in (ankle, toe))
        if kind == "fore":
            hang = 0.21 * p["ahead"] - (0.95 * p["size"] * gait.hump(p["s"], 0.8) if p["s"] is not None else 0.0) + 0.9 * low_front
            E = add(A, rot(sub(flat(L["wrist"]), ankle), hang))
            M = joint(root, E, size[0], size[1], -1)
        else:
            slope = math.radians(between(sit.HEEL, A[1] - root[1]))
            E = add(A, (math.cos(slope), -math.sin(slope)), size[2])
            M = joint(root, E, size[0], size[1], 1)
        pts = root, M, E, A, T
        ways = [(angle(sub(b, a)), 0.0) for a, b in zip(pts, pts[1:])]
        # in the air: every bone hangs its own way
        free = hanging(leg, kind, side, t, loose, up, long, swing)
        ways = [(b + ((a - b + 180) % 360 - 180) * (1 - limp), o * limp) for (a, _), (b, o) in zip(ways, free)]         # the short way round
        at, x, found = root, L[names[0]][2], {names[0]: (root, L[names[0]][2])}
        stand = {j: L[j][2] + (p["wide"] + arc - L["ankle"][2]) * dict(elbow=0.35, wrist=0.88, knee=0.3, hock=0.75).get(j, 1.0) for j in names[1:]}
        for j, l, (way, o), b in zip(names[1:], size, ways, names[1:]):
            at, x = bone(at, l, way, o), x + l * math.sin(math.radians(o))
            wide = stand[j] + (0.35 * low * (1 - limp) if j in ("knee", "elbow") else 0.0)
            found[j] = (at, wide + (x + (L[b][2] - L[names[0]][2]) * 0.5 - wide) * limp)
        if kind == "fore":
            found["scap"] = (front(flat(L["scap"])), L["scap"][2])
        hinge = back["chest" if kind == "fore" else "pelvis"][0]
        shift, c, s = beside(SPINE["chest" if kind == "fore" else "pelvis"][0]), math.cos(yaws[kind]), math.sin(yaws[kind])
        for j, (q, x) in found.items():                         # hips and shoulders turn with the back, and roll around it
            u, x = q[0] - hinge, x * side
            u, x = hinge + u * c - x * s, shift + x * c + u * s
            out[f"{name}_{j}"] = roll((u, q[1]), x, parts[kind], AXIS[kind] - drop)
    # the tail: laid along the floor behind the cat, whichever way it is turned
    m, lifted = matrix(t), turned(t)[4]
    at = roll(rear(flat(LINE[0])), out["pelvis"][2], parts["hind"], AXIS["hind"] - drop)
    seg, done = [math.dist(p, q) for p, q in zip(LINE, LINE[1:])], 0.0
    out["tail0"] = at
    for i, l in enumerate(seg):
        s = (done + l / 2) / sum(seg)
        height = lifted + m[2][0] * at[0] - m[2][1] * at[2] - m[2][2] * at[1]               # above the floor now
        goal = 0.30 + (1.0 - 0.7 * ease(0, 0.5, s)) * 0.5 * (1 - ease(0, 0.4, s))
        fall = math.asin(max(-0.75, min(0.6, (goal - height) / l * (0.45 + 0.55 * s))))
        lift = math.radians(34) * ease(0.6, 1.0, s) * max(0.0, math.sin(t * 2 * math.pi / 45)) ** 2
        wag = (math.radians(46 * s + 20 * s * s * math.sin(t * 2 * math.pi / 45 - 0.8)) + 0.5 * yaws["hind"]) * there(*WAGS, t)
        world = (math.cos(fall + lift) * math.cos(wag), -math.cos(fall + lift) * math.sin(wag), math.sin(fall + lift))        # back, away from you, up
        x, y, z = (sum(m[r][c] * world[r] for r in range(3)) for c in range(3))
        at, done = (at[0] + x * l, at[1] - z * l, at[2] - y * l), done + l
        out[f"tail{i + 1}"] = at
    found = {k: (u, -v, x) for k, (u, v, x) in out.items()}
    tails, laid = there(*TAIL_LIES, t), dict(found)
    for k, new in found.items():
        found[k] = tuple(o + (q - o) * blend for o, q in zip(standing[k], new))
    for i, l in enumerate(seg):                                 # piece by piece it swings from one curve to the other
        ends = [tuple(b - a for a, b in zip(J[f"tail{i}"], J[f"tail{i + 1}"])) for J in (standing, laid)]
        (high, aside_), (level, out_) = ((math.atan2(z, u), math.atan2(x, math.hypot(u, z))) for u, z, x in ends)
        level -= 2 * math.pi * math.ceil((level - high - 0.6) / (2 * math.pi))                       # always down over its back, never under
        high, aside_ = high + (level - high) * tails, aside_ + (out_ - aside_) * tails
        way = math.cos(high) * math.cos(aside_), math.sin(high) * math.cos(aside_), math.sin(aside_)
        found[f"tail{i + 1}"] = tuple(a + b * l for a, b in zip(found[f"tail{i}"], way))
    return found
