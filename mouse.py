"""The mouse: it scurries in, stops, sits up and sniffs, hears the cat, looks round, and bolts.

One video, 60 frames a second. Its first and last parts repeat a single stride, so it can come from as far away, and flee as
far, as the window is wide; `far` says where it is. The cat's side of the chase is in run.py.
Lengths are in units of the mouse mesh (1.6 mm), forward is -u, up is z, and x is to the near side. Pure Python, no Blender.
"""
import functools
import math

SCALE = 0.115 / 68                              # metres per unit: from its nose to its rump the mouse is 11.5 cm long
STRIDE = 6                                      # frames per stride: ten a second
SCURRY, BOLT = 44, 82                           # how far a stride takes it: 0.7 m/s, and 1.4 m/s
ENTER, STAY, LEAVE = 150, 156, 132              # frames: scurrying in, stopped, bolting
TOTAL = ENTER + STAY + LEAVE
BRAKE, START = (ENTER, ENTER + 10), (ENTER + STAY, ENTER + STAY + 11)
# What it does while it stays, in frames after it began to stop
NOD = (14, 46)                                  # sniffs the floor,
UP, SEAT = (46, 64), (118, 129)                 # sits up, and comes down again
SNIFF = (60, 104)                               # sniffs the air,
HEAR = (100, 109, 150, 158)                     # hears the cat: the head snaps round, and back as it bolts
COWER = (126, 142)                              # it presses itself to the floor

JOINTS = dict(pelvis=(20, 13.5), mid=(8, 14.5), chest=(-9, 14.5), neck=(-15, 14.5), headj=(-20.5, 15), nose=(-39, 12))
FORE = dict(shoulder=(-11.5, 11, 6.4), elbow=(-8.6, 6.2, 7.6), wrist=(-11.6, 1.7, 8.6), toe=(-19.0, 0.6, 8.8))
HIND = dict(hip=(15, 11.5, 7.0), knee=(8.8, 7.6, 8.2), heel=(18.4, 2.5, 8.9), toe=(5.2, 0.6, 8.4))
MIDDLE = 1.2                                    # the mesh stands this much beside its own axis,
FAR_FEET = dict(fore=-3.8, hind=1.8)            # and its far feet are further ahead or behind than the near ones
TAIL = [(28.0, 1.0, 6.8), (32.2, 0.6, 3.1), (36.8, 0.2, 2.2), (41.4, 0.0, 1.6), (46.2, 0.8, 1.5), (50.6, 2.8, 1.3), (54.4, 5.8, 1.2),
        (56.8, 10.4, 1.4), (57.2, 15.4, 2.2), (55.0, 20.2, 4.7), (51.4, 24.0, 7.9), (49.3, 24.9, 9.8)]      # its middle as sculpted: u, y, z
GAITS = (dict(FL=0.0, BR=0.06, FR=0.5, BL=0.56), 0.28, (2.6, 2.0)), \
        (dict(FL=0.0, FR=0.10, BR=0.42, BL=0.50), 0.20, (4.0, 3.2))     # when each foot lifts, its share of time on the floor, its lift
LEGS = ("fr", "FR", "fore", 1), ("fl", "FL", "fore", -1), ("br", "BR", "hind", 1), ("bl", "BL", "hind", -1)
REAR = 54                                       # how steeply it sits up (degrees)


def ease(a, b, t):
    u = max(0.0, min(1.0, (t - a) / (b - a)))
    return u * u * u * (u * (6 * u - 15) + 10)


def there(a, b, c, d, t):
    return ease(a, b, t) - ease(c, d, t)


def speed(t):
    """Units per frame at time t (a frame number, not always whole)."""
    if t < (BRAKE[1] + START[0]) / 2:
        return SCURRY / STRIDE * (1 - ease(*BRAKE, t))
    return BOLT / STRIDE * ease(*START, t)


@functools.lru_cache(None)
def _far():
    """How far it has come at every quarter of a frame."""
    out, n = [0.0], 4
    for i in range((TOTAL + 60) * n):
        out.append(out[-1] + speed((i + 0.5) / n) / n)
    return out


def far(t):
    if t < 0:
        return t * SCURRY / STRIDE
    i = min(int(t * 4), len(_far()) - 2)
    return _far()[i] + (_far()[i + 1] - _far()[i]) * (t * 4 - i)


@functools.lru_cache(None)
def steps(leg):
    """Every step of a leg: when it lifts and lands, from where, to where, how high. A foot comes down so that the body is right
    above it half-way through its time on the floor."""
    out, place = [], None
    for (when, duty, lift), first, last in ((GAITS[0], -3 * STRIDE, BRAKE[1]), (GAITS[1], START[0], TOTAL + 5 * STRIDE)):
        k = math.ceil(first / STRIDE - when[leg]) if first < 0 else 0
        t = (first if first > 0 else 0) + (k + when[leg]) * STRIDE
        while t < last:
            land = t + (1 - duty) * STRIDE
            stays = last < TOTAL and t + STRIDE >= last
            to = far(BRAKE[1] + 1) if stays else far(land + duty * STRIDE / 2)
            out.append((t, land, place if place is not None else to, to, lift[leg[0] == "B"]))
            place, t = to, t + STRIDE
    return out


def foot(leg, t):
    """How far ahead of its standing place a foot is, how high, and how far it is through its step (None on the floor)."""
    here, now = far(t), None
    for lift, land, a, b, high in steps(leg):
        if t < lift:
            break
        now = (lift, land, a, b, high)
    lift, land, a, b, high = now
    if t >= land:
        return b - here, 0.0, None
    s = (t - lift) / (land - lift)
    k = s * s * (3 - 2 * s)
    return a + (b - a) * k - here, high * math.sin(math.pi * s), s


def rot(v, a):
    c, s = math.cos(a), math.sin(a)
    return v[0] * c - v[1] * s, v[0] * s + v[1] * c


def add(a, b, k=1.0):
    return a[0] + b[0] * k, a[1] + b[1] * k


def sub(a, b):
    return a[0] - b[0], a[1] - b[1]


def joint(a, c, l1, l2, side):
    d = sub(c, a)
    away = math.hypot(*d) or 1e-6
    reach = min(max(away, abs(l1 - l2) + 0.1), (l1 + l2) * 0.998)
    k = math.acos(max(-1.0, min(1.0, (l1 * l1 + reach * reach - l2 * l2) / (2 * l1 * reach))))
    way = d[0] / away, d[1] / away
    return add(a, rot(way, side * k), l1), add(a, way, reach)


def rest():
    """The joints in the mesh as it was sculpted."""
    out = {k: (u, z, -MIDDLE) for k, (u, z) in JOINTS.items()}
    for name, _, kind, side in LEGS:
        for j, (u, z, x) in (FORE if kind == "fore" else HIND).items():
            out[f"{name}_{j}"] = (u + (FAR_FEET[kind] * dict(wrist=1, toe=1, heel=1, elbow=0.5, knee=0.3).get(j, 0) if side < 0 else 0.0),
                                  z, side * x - MIDDLE + 0.6)
    out.update({f"tail{i}": (u, z, -y) for i, (u, y, z) in enumerate(TAIL)})
    return out


def pose(f):
    """Every joint in frame f (from 1), as (u, z, x)."""
    t = f - 1
    q = t - ENTER                                               # frames since it began to stop
    pace, wild = speed(t) / (SCURRY / STRIDE), ease(*START, t)
    pace = min(1.0, pace)
    beat = 2 * math.pi * (t - (START[0] if t > START[0] else 0)) / STRIDE
    up, low = there(*UP, *SEAT, q), there(*COWER, STAY, STAY + 10, q)
    seated = there(4, 14, STAY - 2, STAY + 8, q)
    # the trunk: a bounding back while it bolts, a flat patter while it scurries
    heave = 0.35 * pace * (1 - wild) * math.cos(2 * beat) + (1.4 + 1.3 * math.cos(beat - 5.0)) * wild - 3.2 * low - 0.8 * seated - 0.4 * wild - 0.4 * pace
    heave += 0.12 * math.sin(q * 0.9) * seated * (1 - low)                                  # it breathes fast
    pitch = math.radians(5 * wild * math.cos(beat - 1.6) - 4 * there(0, 5, 7, 16, q) + 1.2 * low)
    arch = math.radians(10 * wild * math.cos(beat - 4.4) + 5 * seated * (1 - up))           # the back rounds and stretches
    rear = math.radians(REAR) * up
    seat, mid = HIND["hip"][:2], JOINTS["mid"]

    def lower(p):                                               # the rump: tips up less than the chest does
        p = add(add(mid, rot(sub(p, mid), -pitch + arch)), (0.0, heave))
        s = seat[0], seat[1] + heave
        return add(add(s, rot(sub(p, s), -0.58 * rear)), (0.0, 1.5 * up))
    m = lower(mid)

    def upper(p):
        return add(m, rot(sub(p, mid), -pitch - 0.35 * arch - 1.12 * rear))
    out = {"pelvis": (*lower(JOINTS["pelvis"]), 0.0), "mid": (*m, 0.0), "chest": (*upper(JOINTS["chest"]), 0.0), "neck": (*upper(JOINTS["neck"]), 0.0)}
    # the head: down to sniff the floor, up to sniff the air, and round to look for the cat
    air, floor, hear = there(*SNIFF, HEAR[0], HEAR[1], q), there(NOD[0], NOD[0] + 8, NOD[1] - 6, NOD[1] + 4, q), there(*HEAR, q)
    twitch = math.sin(q * 2 * math.pi / 7.5) * (air + floor)
    tip = math.radians(-14 * floor + 13 * air * (0.6 + 0.4 * math.sin(q * 0.16)) + 2.6 * twitch + 6 * pace * (1 - wild) - 3 * wild + 6 * hear)
    turn = math.radians(74) * hear + math.radians(16) * math.sin((q - 60) * 0.13) * air
    lift = 0.42 * rear + tip
    neck = rot(sub(JOINTS["headj"], JOINTS["neck"]), -lift - 0.25 * rear)
    skull = rot(sub(JOINTS["nose"], JOINTS["headj"]), -lift)
    aside = lambda v, a: (v[0] * math.cos(a), v[1], -v[0] * math.sin(a))
    n, h = aside(neck, 0.35 * turn), aside(skull, turn)
    base = out["neck"]
    out["headj"] = tuple(a + b for a, b in zip((base[0], base[1], base[2]), n))
    out["nose"] = tuple(a + b for a, b in zip(out["headj"], h))
    for name, leg, kind, side in LEGS:
        L = FORE if kind == "fore" else HIND
        ahead, high, s = foot(leg, t)
        push = max(0.0, -ahead) / 8 if s is None else 1 - ease(0.0, 0.7, s)
        push = min(1.0, push)
        toe = (L["toe"][0] - ahead, L["toe"][1] + high)
        d = lambda a, b: math.dist(L[a][:2], L[b][:2])
        out_x = {j: L[j][2] for j in L}
        if kind == "fore":
            root = upper(L["shoulder"])
            roll = math.radians(-6) - 0.9 * push - (0.7 * math.sin(math.pi * s) if s is not None else 0.0)
            wrist = add(toe, rot(sub(L["wrist"][:2], L["toe"][:2]), -roll))
            if up > 0:                                          # the hands hang in front of the chest
                w = ease(0.05, 0.55, up)
                hang = add(root, rot((-4.6, -5.0), -0.75 * rear))
                rub = 0.5 * math.sin(q * 0.8 + side) * air
                wrist = add(wrist, sub((hang[0], hang[1] + rub), wrist), w)
                toe = add(toe, sub(add(wrist, rot((-6.4, -3.6), 0.5)), toe), w)
                out_x.update(wrist=8.6 - 5.0 * w, toe=8.8 - 6.2 * w, elbow=7.6 - 1.2 * w)
            elbow, wrist = joint(root, wrist, d("shoulder", "elbow"), d("elbow", "wrist"), 1)
            found = dict(shoulder=root, elbow=elbow, wrist=wrist, toe=toe)
        else:
            root = lower(L["hip"])
            roll = 0.08 * pace + 0.6 * push + (0.18 * math.sin(math.pi * s) if s is not None else 0.0)
            heel = add(toe, rot(sub(L["heel"][:2], L["toe"][:2]), roll))
            knee, heel = joint(root, heel, d("hip", "knee"), d("knee", "heel"), -1)
            if knee[1] > root[1] - 1:                           # folded up, the knee stays inside the flank
                knee = root[0] - math.sqrt(d("hip", "knee") ** 2 - 1), root[1] - 1
            found = dict(hip=root, knee=knee, heel=heel, toe=toe)
        for j, p in found.items():
            out[f"{name}_{j}"] = (*p, side * out_x[j])
    # the tail: streams behind, or lies on the floor in a loose curve
    seg = [math.dist(a, b) for a, b in zip(TAIL, TAIL[1:])]
    at, x, done = lower((TAIL[0][0], TAIL[0][2])), 0.0, 0.0
    out["tail0"] = (*at, x)
    lies = there(2, 24, STAY - 4, STAY + 12, q)
    for i, l in enumerate(seg):
        s = (done + l / 2) / sum(seg)
        fly = -34 * ease(-0.2, 0.4, 0.4 - s) + 10 * s + (8 + 6 * wild) * s * math.sin(beat - 5 * s)
        slope = math.radians(fly + (-46 * ease(-0.2, 0.6, 0.6 - s) - fly) * lies)
        drift = math.radians((9 * s * math.sin(beat - 4 * s + 1)) * (1 - lies) + lies * (52 * s * math.sin(1.0 + 0.012 * q) + 14 * s * math.sin(q * 0.07 + 3 * s)))
        at, x = add(at, (math.cos(slope) * math.cos(drift), math.sin(slope)), l), x + l * math.cos(slope) * math.sin(drift)
        thick = 2.4 - 2.0 * s
        at = at[0], thick + math.sqrt((at[1] - thick) ** 2 + 0.3) * 0.5 + (at[1] - thick) * 0.5 if at[1] < thick + 6 else at[1]
        done += l
        out[f"tail{i + 1}"] = (*at, x)
    return out


BONES = [("hips", "pelvis", "mid"), ("ribs", "mid", "chest"), ("neck", "chest", "headj"), ("head", "headj", "nose")] + [
    (f"{n}_{b}", f"{n}_{a}", f"{n}_{c}") for n, _, kind, _ in LEGS for b, a, c in (
        (("upper", "shoulder", "elbow"), ("lower", "elbow", "wrist"), ("hand", "wrist", "toe")) if kind == "fore" else
        (("thigh", "hip", "knee"), ("shin", "knee", "heel"), ("foot", "heel", "toe")))] + [
    (f"tail_{i}", f"tail{i}", f"tail{i + 1}") for i in range(len(TAIL) - 1)]
