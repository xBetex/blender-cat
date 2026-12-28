"""The run: a cat after a mouse.

A gallop, not a fast walk. The hind legs land close together far under the body and push; the cat flies stretched out; the
front legs land one after the other and vault it on; and it flies again, gathered, with its back rounded and the hind legs
already reaching past the front ones. The back does as much of it as the legs.
Lengths are in mesh units (4 cm), angles in degrees. A phase of 1 is one stride. Pure Python, no Blender.
"""
import math

import sit

STRIDE = 30                                     # frames per stride, at 60 fps: the feet are too fast for 30
LENGTH = 20.0                                   # the ground covered by a stride: 80 cm, 1.6 m/s. A real chase is over in a blink
SPEED = LENGTH / STRIDE                         # per frame
DUTY = dict(fore=0.24, hind=0.25)               # share of the stride a paw is on the floor
DOWN = dict(BR=0.0, BL=0.07, FL=0.44, FR=0.56)  # when in the stride each paw lands (B back, L far side)
LAND = dict(fore=2.15, hind=2.6)                 # how far ahead of where it stands,
LEAVE = {k: a - DUTY[k] * LENGTH for k, a in LAND.items()}      # and where it lifts off
MATCH = dict(fore=(0.35, 0.35), hind=(0.62, 0.25))              # how much a paw in the air still goes with the floor as it leaves, and
                                                # already does as it lands: the hind legs trail far behind before they fold
TRACK = dict(fore=0.5, hind=0.62)               # the prints' distance from the middle line
LIFT = dict(fore=1.25, hind=1.15)               # how high the paws are thrown, and when in the swing
PEAK = dict(fore=0.45, hind=0.44)

CROUCH = 0.58                                   # the running cat is this much lower than the standing one,
HEAVE = 0.24, 0.385                             # rises this much in both flights; the first is highest at this phase
PITCH = 1.5, 6.5, 0.27                          # the trunk's slope (nose up): always, how much it rocks, highest at
BEND = 0.92                                     # when the back is most rounded; it is straightest half a stride later
ROUND = dict(chest=-6, loin=9, hips=30)         # how far each piece of the back tips then (the rump goes under),
HOLLOW = dict(chest=2, loin=-2, hips=-12)       # and how far when it is stretched
NECK = -29                                      # the neck is stretched forward, and the head stays level
NOSE = -7
GLIDE = 0.17, 0.10                              # how far the shoulder blades and the hips go along with their legs
FOOT = 74, 10.5, 30, 30                         # the slope of the hind foot: standing, less per unit the paw is ahead, more as it pushes
                                                # off and is thrown up behind, and less as the leg folds and swings through
WRIST = 0.17, 1.35                              # the front paw's slope: per unit ahead, and how far it folds in the air
KNEE = 45, 115                                  # the knee's angle when the thigh is a round haunch, and when it is flat
MUSCLE = 0.85, 0.8                              # the size of thigh and calf, against the sitting cat's
TAIL = 16, 15, 24                               # the tail streams out behind: its slope, how far it swings against the back, and its tip


def smooth(a, b, v):
    t = max(0.0, min(1.0, (v - a) / (b - a)))
    return t * t * (3 - 2 * t)


def wave(p, top):
    """1 at phase top, -1 half a stride away."""
    return math.cos(2 * math.pi * (p - top))


def bend(p):
    """How the back is bent: 1 rounded, -1 stretched."""
    return wave(p, BEND)


def rot(v, a):
    c, s = math.cos(a), math.sin(a)
    return v[0] * c - v[1] * s, v[0] * s + v[1] * c


def add(a, b, k=1.0):
    return a[0] + b[0] * k, a[1] + b[1] * k


def sub(a, b):
    return a[0] - b[0], a[1] - b[1]


def joint(a, c, l1, l2, side):
    """Where a two-bone leg from a to c bends (side 1 or -1), and how much too short it is."""
    d = sub(c, a)
    far = math.hypot(*d)
    reach = min(max(far, abs(l1 - l2) + 0.05), (l1 + l2) * 0.998)
    k = math.acos(max(-1.0, min(1.0, (l1 * l1 + reach * reach - l2 * l2) / (2 * l1 * reach))))
    return add(a, rot((d[0] / far, d[1] / far), side * k), l1), far - reach


def paw(leg, p):
    """A paw at phase p: how far ahead of its standing place, how high, and how far it is through the air (None on the floor)."""
    kind = "fore" if leg[0] == "F" else "hind"
    u = (p - DOWN[leg]) % 1
    if u < DUTY[kind]:
        return kind, LAND[kind] - LENGTH * u, 0.0, None
    s = (u - DUTY[kind]) / (1 - DUTY[kind])
    v, w = (-LENGTH * (1 - DUTY[kind]) * k for k in MATCH[kind])
    ease = s ** 3 * (10 - 15 * s + 6 * s * s)
    ahead = LEAVE[kind] + (LAND[kind] - LEAVE[kind]) * ease + v * (s - 6 * s ** 3 + 8 * s ** 4 - 3 * s ** 5) + w * (
        -4 * s ** 3 + 7 * s ** 4 - 3 * s ** 5)
    k = math.log(0.5) / math.log(PEAK[kind])
    return kind, ahead, LIFT[kind] * math.sin(math.pi * s ** k) ** 1.6, s


def muscles(knee):
    """The muscles of a hind leg by the angle of its knee (None: none, on the cat the hair grows on), like sit.muscles: long and
    flat on the stretched leg, a round haunch on the folded one."""
    fold = 1 - smooth(*KNEE, knee or 0.0)
    thigh = [a + (b - a) * fold for a, b in zip(sit.THIGH_OPEN, sit.THIGH_FOLDED)]
    out = {}
    for name, (along, high, wide, *place), size in ("thigh", thigh, MUSCLE[0]), ("calf", sit.CALF, MUSCLE[1] * (1 - fold)):
        out[name] = [max(0.01, k * size) if knee else 0.01 for k in (along, high, wide)] + place
    return out


def pose(p, marks):
    """Every joint at phase p, as (ahead -, up, to the near side). marks: the joints of the standing cat (rig_model.py)."""
    FORE, HIND, SPINE, SOLE, PIVOT, LINE = (marks[k] for k in ("FORE", "HIND", "SPINE", "SOLE", "PIVOT", "TAIL"))
    flat = lambda q: (q[0], -q[1])                              # up is negative in here
    b = bend(p)
    tip = {k: math.radians(ROUND[k] * max(0.0, b) - HOLLOW[k] * min(0.0, b)) for k in ROUND}
    pitch = math.radians(PITCH[0] + PITCH[1] * wave(p, PITCH[2]))
    heave = CROUCH - HEAVE[0] * math.cos(4 * math.pi * (p - HEAVE[1]))
    piv = flat(PIVOT)
    slide = [0.0, 0.0]

    def front(q):
        return add(add(piv, rot(sub(q, piv), pitch)), (slide[0], heave))
    back = {j: front(flat(SPINE[j])) for j in ("chest", "neck")}

    def spine():
        for a, c, k in (("chest", "waist", "chest"), ("waist", "hips", "loin"), ("hips", "pelvis", "hips")):
            back[c] = add(back[a], rot(sub(flat(SPINE[c]), flat(SPINE[a])), pitch + tip[k]))
    spine()
    slide[0] = 0.5 * (SPINE["pelvis"][0] - back["pelvis"][0])   # rounding, both ends come toward the middle
    back.update({j: front(flat(SPINE[j])) for j in ("chest", "neck")})
    spine()

    def rear(q):
        return add(back["pelvis"], rot(sub(q, flat(SPINE["pelvis"])), pitch + tip["hips"]))
    out = {j: (*back[j], 0.0) for j in back}
    neck = rot(sub(flat(SPINE["headj"]), flat(SPINE["neck"])), math.radians(NECK) + 0.35 * pitch)
    head = add(back["neck"], neck)
    out["headj"] = (*head, 0.0)
    out["nose"] = (*add(head, rot(sub(flat(SPINE["nose"]), flat(SPINE["headj"])), math.radians(NOSE) + 0.2 * pitch)), 0.0)
    short = {}
    for name, leg, _, side in marks["LEGS"]:
        kind, ahead, up, s = paw(leg, p)
        L = FORE if kind == "fore" else HIND
        ankle, toe, pad = flat(L["ankle"]), flat(L["toe"]), flat(SOLE[kind][0])
        floor = (pad[0] - ahead, -up)
        thrown = math.sin(math.pi * s ** 0.75) if s is not None else 0.0
        push = smooth(0.25 * LEAVE[kind], LEAVE[kind], ahead) if s is None else 1 - smooth(0.05, 0.5, s)
        if kind == "fore":
            turn = -0.75 * push - 1.0 * thrown + (0.25 * smooth(0.7, 0.95, s) if s else 0.0) * (1 - thrown)
            A, T = (add(floor, rot(sub(q, pad), turn)) for q in (ankle, toe))
            R = add(front(flat(L["shoulder"])), (-GLIDE[0] * ahead, 0.0))
            E = add(A, rot(sub(flat(L["wrist"]), ankle), WRIST[0] * ahead - WRIST[1] * thrown))
            M, short[name] = joint(R, E, math.dist(L["shoulder"][:2], L["elbow"][:2]), math.dist(L["elbow"][:2], L["wrist"][:2]), -1)
            top = add(front(flat(L["scap"])), (-0.25 * GLIDE[0] * ahead, 0.0))
            found = dict(scap=top, shoulder=R, elbow=M, wrist=E, ankle=A, toe=T)
        else:
            turn = -0.85 * push - 0.35 * thrown
            A, T = (add(floor, rot(sub(q, pad), turn)) for q in (ankle, toe))
            R = add(rear(flat(L["hip"])), (-GLIDE[1] * ahead, 0.0))
            folded = math.sin(math.pi * smooth(0.2, 0.95, s)) ** 2 if s is not None else 0.0
            slope = math.radians(FOOT[0] - FOOT[1] * ahead + FOOT[2] * push - FOOT[3] * folded)
            E = add(A, (math.cos(slope), -math.sin(slope)), math.dist(L["hock"][:2], L["ankle"][:2]))
            M, short[name] = joint(R, E, math.dist(L["hip"][:2], L["knee"][:2]), math.dist(L["knee"][:2], L["hock"][:2]), 1)
            found = dict(hip=R, knee=M, hock=E, ankle=A, toe=T)
        low = dict(elbow=0.35, wrist=0.88, knee=0.3, hock=0.75, ankle=1.0, toe=1.0)
        for j, q in found.items():
            out[f"{name}_{j}"] = (*q, side * (L[j][2] + (TRACK[kind] - L["ankle"][2]) * low.get(j, 0.0)))
    at, done = rear(flat(LINE[0])), 0.0
    out["tail0"] = (*at, 0.0)
    seg = [math.dist(a, c) for a, c in zip(LINE, LINE[1:])]
    for i, l in enumerate(seg):
        s = (done + l / 2) / sum(seg)
        up = math.radians(TAIL[0] * smooth(-0.1, 0.35, s) + TAIL[1] * wave(p, 0.35 + 0.35 * s) * (0.4 + 0.6 * s) + TAIL[2] * s * s)
        at, done = add(at, (math.cos(up), -math.sin(up)), l), done + l
        out[f"tail{i + 1}"] = (*at, 0.9 * s * s * math.sin(2 * math.pi * (p - 0.4 * s)))
    pose.short = short
    return {k: (u, -v, x) for k, (u, v, x) in out.items()}
