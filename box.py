"""The box: it drops from above and lies there. The cat comes, stops, sniffs over the rim, crouches, wiggles and leaps in. It
hides, two eyes come up over the rim, it sits up and looks at you, and ducks. Then the box rocks, turns over, gets up on four paws
and walks away; only the paws show.

Time 0 is the frame in which the cat takes over from the walk; before that, the box is alone in the picture. The picture stands
still on the floor from the stop until the box walks off, and after that it goes along with it, as with the walk.
Times are in frames at 30 fps, angles in degrees, lengths in mesh units (4 cm), forward is -u like in rig_model.py. Pure Python.
"""
import math

import gait
import tail
from flop import add, angle, bone, curve, joint, mixed, rot, sub, there
from pause import STRIDE, Stop, ease

WALK = 2 * STRIDE
ALONE = WALK                                    # so many frames show only the box: it drops, settles and waits
ON = 6 * STRIDE                                 # it walks on this much later than in the pause
LENGTH = 7 * WALK
LOOP = LENGTH - WALK                            # from here on the box walks, and its video repeats
QUICK, SHORT = 1.5, 0.56                        # under the box it takes quick and short steps, against the walk's: they fit under it
WIDE = 2.0                                      # the picture is this much wider than the walk's: more of the floor ahead of the cat

# ---------------------------------------------------------------- the box
LONG, DEEP, HIGH = 10.2, 6.4, 4.4               # outside
THICK = 0.13
LONG_FLAP, SHORT_FLAP = 2.4, 1.7                # at its ends, and at the near and the far side
AT, ASIDE = -17.1, -0.7                         # where its middle stands: ahead of where the cat was at time 0, a little away from the viewer
YAW = 7                                         # not quite square to the viewer

LEFT = 0.62, 226                                # only this much of the picture has something in it, while the cat isn't there and after this time
SETTLED = 62                                    # by this frame of the video it lies still
FIRST = 0.6                                     # the video begins so long before
LANDS = -ALONE + FIRST                          # it hits the floor. Until then play.html lets it fall:
GRAVITY = 0.124                                 # a light box falls slower than a stone (per frame, per frame)
FROM = 40                                       # from this high
SPEED = math.sqrt(2 * GRAVITY * FROM)           # so fast is it when it lands
BOUNCES = [(0, 0.50), (8.1, 0.20), (11.3, 0.0)]                 # (frames after landing, speed upward)
REST = dict(right=236, left=138, near=247, far=108)             # how the flaps hang: 0 closed, 90 upright, 180 level, 270 down its side
FALLING = dict(right=84, left=70, near=78, far=66)              # the air holds them up while it falls
KNOCKS = [(188, 1.0), (195, 1.4), (221, 0.35), (302, 0.35), (423, 0.8)]        # when the cat bumps into it from inside, and how hard
ROCKS = (436, 466)                              # it rocks,
SWINGS = 3                                      # so many times
FLIP = (470, 485)                               # turns over in a hop,
HOP = 0.45
UP = (503, 517)                                 # and gets up on four paws
LIFT = 2.05                                     # so high is its edge above the floor then
HIDDEN = (434, 499)                             # in between nobody can see the cat, so it isn't there: it changes its place
UNDER = dict(right=146, left=142, near=-70, far=-70)            # the long flaps drag along, the others are folded in

# ---------------------------------------------------------------- the cat
MIDDLE = 0.95                                   # the middle of its body, between chest and rump
INSIDE = MIDDLE - AT                            # when it has come so far, that is in the middle of the box
FORWARD = 0.5                                   # under the box it stands a little further ahead, or its heels would show behind
FAR = [(84, None), (102, 7.45), (136, 7.45), (154, 6.35), (168, 6.15), (173, 7.2), (177, 8.9), (181, 11.4), (186, 14.9), (190, 17.1), (197, 18.0), (206, INSIDE)]
                                                # how far it has come: it leans over the rim, back, and leaps
REAR = [(140, 0), (156, -1.05), (169, -1.2), (173, -0.9), (177, 0.2), (181, 1.6), (185, 3.0), (190, 3.4), (194, 1.9), (200, -1.4), (207, -2.5)]        # its hips,
FRONT = [(140, 0), (156, -0.8), (168, -0.9), (172, 0.2), (176, 1.6), (180, 2.4), (184, 1.7), (188, -0.2), (192, -1.5), (200, -2.4), (207, -2.5)]             # and its shoulders, up or down
BENT = [(140, 0), (158, 0.5), (169, 0.6), (177, -0.5), (182, -0.1), (188, 0.9), (196, 1.2), (207, 1.5)]        # the back: 1 rounded, below 0 stretched
CURL = dict(chest=10, loin=14, hips=20)
WIGGLE = (147, 170, 6.5)                        # its rump goes from side to side before the leap: from, to, frames each
NECK = [(76, -0.36), (90, -0.60), (104, -0.50), (120, -0.62), (134, -0.58), (150, -0.58), (168, -0.55), (176, -0.30), (184, -0.55), (192, -1.0), (202, -1.5)]         # how far it is lowered (radians)
NOSE = [(76, -0.24), (90, -0.40), (104, -0.72), (120, -1.0), (134, -0.90), (150, -0.24), (168, -0.18), (178, -0.05), (186, -0.45), (194, -0.7), (202, -1.3)]
SNIFFS = (88, 138, 9)                           # its nose goes up and down as it sniffs: from, to, frames each
TURNS_IN = [(194, 0), (224, 40)]                # in the box the whole cat turns toward the viewer
NECK_TURN = [(228, 0), (240, 2), (256, 2), (266, 26), (408, 26), (424, 4)]      # and so do its neck
HEAD_TURN = [(228, 0), (240, 3), (256, 3), (266, 28), (408, 28), (424, 4)]      # and its head, after a look to the side
SITS = (194, 207)                               # hidden, it sits down in the box,
SINKS = [(218, 4.9), (230, 4.9), (243, 2.25), (300, 2.25), (322, 0), (411, 0), (423, 4.9)]        # its head this far down: it hides, peeks, sits up and ducks
AIR = dict(fore=(169, 174, 184, 189), hind=(176, 181, 193, 199))                # when its legs are in the air
REACHES = dict(fore=(180, 187), hind=(178, 185))                # the front ones go from TUCK to REACH, the hind ones back
ON_BOX = 0.4, 180, 194                          # the box has a floor of its own: so much higher are its paws then
LANDING = dict(FR=0.5, FL=-0.2, BR=2.0, BL=1.6)                 # where its paws come down in the box, ahead of standing
TUCK = dict(fore=((-44, 0), (80, 0), (58, 0), (44, 0)), hind=((88, 3), (-66, 0), (70, 0), (60, 0)))     # their bones: 0 down, + forward; and outward
REACH = dict(fore=((2, 0), (40, 0), (26, 0), (52, 0)), hind=((-8, 2), (-58, 0), (-34, 0), (-72, 0)))    # the front ones reach out, the hind ones push off
HIDES = 3.0                                     # squeezed together under the box before it gets up, it is this much lower
TUCKED = (0.35, -1.1), (-0.05, -1.3)            # under the box: the neck from the shoulders, and the nose from there (forward -, up)
DOWN_IN = (404, 424)                            # before the box turns over, the tail is laid down in it

GLANCE = (256, 268, 408, 420)
TILT = (338, 350, 368, 380)                     # it tilts its head for a while, with the near ear down: the far one stays in sight
TILTS = 0.8                                     # this far, against the pause's
TURNS_ALONG = (194, 208)                        # from here on, neck and head turn around themselves too when it looks aside (see turn_along in rig_model.py)
BLINKS = [(141, 3, 1, 6), (250, 3, 1, 6), (383, 11, 6, 16)]
LOOKS = [(60, 0, -4), (80, 0, -5), (118, 0, -6), (150, 0, 2), (200, 0, 0), (236, -3, 0), (254, 0, 0), (284, 3, 0), (292, 0, 0), (408, 0, 0), (640, 0, 0)]
TWITCH = [(98, 1), (278, 1), (330, -1)]


def clock(t):
    """The walk's own time: it runs faster once the box walks."""
    go = 218 + ON
    return go + (t - go) * QUICK if t > go else t


class Steps(Stop):
    """The stop, but with the quick and short steps of the box after it."""

    def pace(self, t):
        return super().pace(clock(t))

    def paws(self, t):
        out = super().paws(clock(t))
        return {leg: dict(p, ahead=p["ahead"] * SHORT, left=p["left"] * SHORT) for leg, p in out.items()} if t >= HIDDEN[0] else out


STOP = Steps(16 * STRIDE + ON, stop=(8, 76), start=(218 + ON, 286 + ON), last_step=52, first_step=dict.fromkeys(gait.OFFSETS, 216 + ON),
             stand=dict(FR=0.6, FL=-0.9, BR=-0.22, BL=0.27))


def alone(t):
    """Is the box alone in the picture, or the cat hidden for good?"""
    return t < 0 or HIDDEN[0] <= t < HIDDEN[1]


def fall(t):
    """How high the box is above the floor, while it falls and bounces."""
    since = t - LANDS
    if since < 0:
        return SPEED * -since - GRAVITY * since * since / 2
    for (a, v), (b, _) in zip(BOUNCES, BOUNCES[1:]):
        if a <= since < b:
            return max(0.0, v * (since - a) - GRAVITY * (since - a) ** 2 / 2)
    return 0.0


def knocks(t, beat, last):
    return sum(k * math.exp(-(t - a) / last) * math.sin((t - a) * 2 * math.pi / beat) for a, k in KNOCKS if t >= a)


def steps(t):
    """What the walk does to the box on its back: up, forward end down, and to the side."""
    trunk = gait.body(2 * math.pi * (clock(t) % STRIDE) / STRIDE, STOP.pace(t) * (t > 300))
    return trunk["rise_front"] + trunk["rise_back"], trunk["rise_front"] - trunk["rise_back"], trunk["waist"]


def placed(t):
    """The middle of the box (ahead -, up, to the near side), and how it is turned: forward end down, over away from the viewer, round."""
    pitch = roll = 0.0
    hop, yaw = fall(t), YAW
    since = t - LANDS
    if since < 0:
        pitch, yaw = 5.0, YAW + 1.5 * -since
    elif since < 58:
        pitch = (1 - ease(38, 58, since)) * 5.0 * math.exp(-since / 5.5) * math.cos(since * 0.62)
    pitch += 1.1 * knocks(t, 7, 4)
    if ROCKS[0] <= t < ROCKS[1]:
        u = (t - ROCKS[0]) / (ROCKS[1] - ROCKS[0])
        pitch += 8.5 * (0.35 + 0.65 * u) * math.sin(math.pi * u) ** 0.5 * math.sin(2 * math.pi * SWINGS * u)
    turned = ease(*FLIP, t)
    if t >= FLIP[0]:
        s = max(0.0, min(1.0, (t - FLIP[0]) / (FLIP[1] - FLIP[0])))
        hop += HOP * 4 * s * (1 - s)
        after = t - FLIP[1]
        if after >= 0:
            hop += max(0.0, 0.32 * math.sin(math.pi * after / 5)) if after < 5 else 0.0
            pitch += 3.0 * math.exp(-after / 4) * math.sin(after * 0.9)
        yaw = YAW * (1 - turned)
    roll = 180.0 * turned
    a, b = math.radians(pitch), math.radians(roll)
    up = HIGH / 2 * abs(math.cos(b)) + DEEP / 2 * abs(math.sin(b)) + LONG / 2 * abs(math.sin(a)) + hop
    ahead, aside = AT - 0.15 * knocks(t, 7, 4), ASIDE
    if t >= UP[0]:                                              # on the back of the cat
        rise, dip, sway = steps(t)
        far = ease(*UP, t)
        wobble = math.sin((t - UP[0]) * 0.55) * math.exp(-(t - UP[0]) / 9)
        up += LIFT * far + 0.10 * wobble + 1.3 * rise
        pitch += 2.2 * wobble - 14 * dip
        roll += 5 * sway
        aside += 0.5 * sway
    return (ahead, up, aside), (pitch, roll, yaw)


def flaps(t):
    """How far each flap is open."""
    since = t - LANDS
    if since < 0:
        return dict(FALLING)
    if t < 0:                                                   # they fall open, bump against the sides and come to rest
        out = {}
        for n, (k, lag, beat) in dict(right=(9, 0, 15), left=(8, 2, 14), near=(8, 1, 13), far=(6, 0, 12)).items():
            s = max(0.0, since - lag)
            out[n] = REST[n] + (FALLING[n] - REST[n]) * (1 - ease(38, 58, since)) * math.exp(-s / k) * (math.cos(2 * math.pi * s / beat * 0.6) + 0.35 * math.sin(2 * math.pi * s / beat * 0.6))
            if out[n] > 266:                                    # down against its side, from where it bounces back
                out[n] = 266 - 0.7 * (out[n] - 266)
        return out
    k = knocks(t, 9, 7)
    out = {n: a + k * dict(right=5, left=7, near=4, far=6)[n] for n, a in REST.items()}
    if ROCKS[0] <= t:
        u = min(1.0, (t - ROCKS[0]) / (ROCKS[1] - ROCKS[0]))
        flutter = 7 * math.sin(2 * math.pi * SWINGS * u - 0.8) * math.sin(math.pi * u)
        out["right"] += flutter
        out["left"] += flutter
    fold, land = ease(FLIP[0] + 1, FLIP[1] - 5, t), ease(FLIP[0] + 4, FLIP[1] + 1, t)
    for n in ("near", "far"):
        out[n] += (UNDER[n] - out[n]) * fold
    for n in ("right", "left"):
        out[n] += (185 - out[n]) * land
    if t >= UP[0]:
        rise, dip, _ = steps(t)
        for n, way in (("right", 1), ("left", -1)):
            out[n] += (UNDER[n] - 185) * ease(UP[0], UP[1] + 4, t) + 40 * rise + way * 30 * dip
    return out


def far(t):
    """How far the cat has come since time 0."""
    if t < FAR[0][0]:
        return STOP.travel(t)
    if t < HIDDEN[0]:
        return curve([(a, STOP.travel(a) if v is None else v) for a, v in FAR], t)
    return INSIDE + FORWARD


def moved(t):
    """Where the whole cat is: ahead (-) and to the near side, for its MIDDLE, and how far it is turned to the viewer."""
    return MIDDLE - far(t), ASIDE * ease(172, 198, t), curve(TURNS_IN, t) if t < HIDDEN[0] else 0.0


def glance(t):
    return there(*GLANCE, t)


def tilt(t):
    """How far the head is tilted (1 would be toward its far side, as in the pause)."""
    return -TILTS * there(*TILT, t)


def tail_time(t):
    """The moods of the pause's tail (tail.py): curious at the rim, calm for the leap, and curious again as it sits in the box."""
    return t if t < 150 else 150 + (t - 150) * 2.4 if t < 200 else 270 if t < 244 else t - 210 if t < 460 else 270


def folded(t):
    """How far the muscles of the folded legs show."""
    return ease(140, 160, t) * (t < HIDDEN[0])


def paws(t):
    """Every paw like pause.Stop.paws, but once it is in the air for the leap, its place in the box."""
    out = STOP.paws(t)
    if FAR[0][0] < t < HIDDEN[0]:
        for leg, ahead in LANDING.items():
            kind = gait.kind(leg)
            if t > AIR[kind][1]:
                at = ahead + INSIDE - far(t)
                out[leg] = dict(ahead=at, s=None, size=1.0, left=at, wide=0.8)
            else:
                out[leg] = dict(out[leg], ahead=out[leg]["ahead"] + STOP.travel(t) - far(t))
    return out


def pose(t, marks, standing, seated):
    """Every joint at time t, as (ahead -, up, to the near side), within the cat. standing: the same from the walk, and seated:
    from the sit (both rig_model.py)."""
    FORE, HIND, SPINE, SOLE, LINE = (marks[k] for k in ("FORE", "HIND", "SPINE", "SOLE", "TAIL"))
    under = t >= HIDDEN[0]
    blend = 1 - ease(UP[1] - 5, UP[1] + 11, t) if under else ease(72, 84, t)
    found = dict(standing)
    root = standing["tail0"]
    if blend:
        own = crouched(t, marks, under)
        sat = 0.0 if under else ease(*SITS, t)
        if sat:
            shift, down = MIDDLE - (seated["br_toe"][0] + seated["fr_toe"][0]) / 2 - 0.5, curve(SINKS, t)
            low = lambda z: max(min(z, 1.8), z - down * ease(1.0, 5.5, z))               # what the box hides may be squeezed
            own = {k: tuple(a + (b - a) * sat for a, b in zip(q, (seated[k][0] + shift, low(seated[k][1]), seated[k][2]))) if k in seated else q
                   for k, q in own.items()}
        for k, new in own.items():
            found[k] = tuple(o + (q - o) * blend for o, q in zip(standing[k], new))
        root = found["tail0"]
    seg = [math.dist(p, q) for p, q in zip(LINE, LINE[1:])]
    if under:
        neck = found["neck"]
        found["headj"] = head = tuple(a + b for a, b in zip(neck, (*TUCKED[0], 0.0)))
        found["nose"] = tuple(a + b for a, b in zip(head, (*TUCKED[1], 0.0)))
        found.update({f"tail{i}": (root[0] - 0.06 * i, root[1] - 0.04 * i, root[2]) for i in range(len(LINE))})        # the tail stays in there, out of sight
        return found
    # its head turns to the viewer: the neck first, the head the rest
    def aside(base, tip, a):
        u, x = tip[0] - base[0], tip[2] - base[2]
        return base[0] + u * math.cos(a) + x * math.sin(a), tip[1], base[2] - u * math.sin(a) + x * math.cos(a)
    a, b = math.radians(curve(NECK_TURN, t)), math.radians(curve(HEAD_TURN, t))
    if a or b:
        found["headj"], found["nose"] = (aside(found["neck"], found[k], a) for k in ("headj", "nose"))
        found["nose"] = aside(found["headj"], found["nose"], b)
    # the tail: carried as in the pause, swishing over the rim, and laid down in the box before that turns over
    if t > 72:
        at, done = (root[0], root[1] + (max(root[1], 2.7) - root[1]) * ease(200, 212, t), root[2]), 0.0
        found["tail0"] = at
        laid, swish = ease(*DOWN_IN, t), there(196, 224, 396, 412, t)
        for i, l in enumerate(seg):
            s = (done + l / 2) / sum(seg)
            up, side = tail.angles(s, t % WALK, tail_time(t), STOP.pace(t) * (t < 200))
            up -= (50 + 24 * s) * there(168, 177, 191, 203, t)                           # it streams out behind in the leap
            rim = ease(187, 198, t)                                                     # in the box it stands up along the end
            up += (104 - 26 * ease(0.3, 1.0, s) + 16 * s * math.sin(2 * math.pi * t / 61 - 1.2 * s) - up) * rim
            side = side + (12 * s * math.sin(2 * math.pi * t / 47 - 1.6 * s) + swish * 20 * s * s * math.sin(2 * math.pi * t / 23 - 2 * s) - side) * rim
            up, side = up + (180 - up) * laid, side * (1 - laid)                        # forward over its back
            up, side = math.radians(up), math.radians(side)
            at = at[0] + l * math.cos(up) * math.cos(side), at[1] + l * math.sin(up), at[2] + l * math.cos(up) * math.sin(side)
            found[f"tail{i + 1}"] = tuple(o + (q - o) * blend for o, q in zip(standing[f"tail{i + 1}"], at))
            done += l
    return found


def crouched(t, marks, under):
    """The cat from the rim to the leap and in the box, worked out from its hips and shoulders."""
    FORE, HIND, SPINE, SOLE, LINE = (marks[k] for k in ("FORE", "HIND", "SPINE", "SOLE", "TAIL"))
    flat = lambda q: (q[0], -q[1])                              # up is negative in here
    if under:
        rear_up = front_up = -HIDES * (1 - ease(*UP, t))
        bend = neck_down = nose_down = wiggle = 0.0
    else:
        rear_up, front_up, bend, neck_down, nose_down = (curve(rows, t) for rows in (REAR, FRONT, BENT, NECK, NOSE))
        wiggle = 0.34 * ease(WIGGLE[0], WIGGLE[1] - 6, t) * (1 - ease(WIGGLE[1] - 2, WIGGLE[1] + 3, t)) * math.sin(2 * math.pi * (t - WIGGLE[0]) / WIGGLE[2])
        sniff = there(SNIFFS[0], SNIFFS[0] + 6, SNIFFS[1] - 8, SNIFFS[1], t) * math.sin(2 * math.pi * (t - SNIFFS[0]) / SNIFFS[2])
        neck_down, nose_down = neck_down + 0.03 * sniff, nose_down + 0.05 * sniff
    drop = marks["BODY_DROP"] - rear_up
    hub = flat(HIND["hip"])
    span = HIND["hip"][0] - FORE["shoulder"][0]
    bow = math.asin(max(-0.9, min(0.9, (front_up - rear_up) / span)))

    def front(q):                                               # the shoulders rise and sink around the hips
        return add(add(hub, rot(sub(q, hub), bow)), (0.0, drop))
    back, lean = {j: front(flat(SPINE[j])) for j in ("chest", "neck")}, bow
    for a, c, k in (("chest", "waist", "chest"), ("waist", "hips", "loin"), ("hips", "pelvis", "hips")):
        lean += math.radians(CURL[k]) * bend
        back[c] = add(back[a], rot(sub(flat(SPINE[c]), flat(SPINE[a])), lean))

    def rear(q):
        return add(back["pelvis"], rot(sub(q, flat(SPINE["pelvis"])), lean))
    aside = dict(pelvis=wiggle, hips=0.8 * wiggle, waist=0.3 * wiggle, chest=0.0, neck=0.0)
    out = {j: (*q, aside[j]) for j, q in back.items()}
    neck = add(back["neck"], rot(sub(flat(SPINE["headj"]), flat(SPINE["neck"])), neck_down + 0.3 * bow))
    out["headj"] = (*neck, 0.0)
    out["nose"] = (*add(neck, rot(sub(flat(SPINE["nose"]), flat(SPINE["headj"])), nose_down + 0.2 * bow)), 0.0)
    places = STOP.paws(t) if under else paws(t)
    for name, leg, kind, side in marks["LEGS"]:
        L, p = FORE if kind == "fore" else HIND, places[leg]
        air = 0.0 if under else there(*AIR[kind], t)
        names = ("shoulder", "elbow", "wrist", "ankle", "toe") if kind == "fore" else ("hip", "knee", "hock", "ankle", "toe")
        size = [math.dist(L[a][:2], L[b][:2]) for a, b in zip(names, names[1:])]
        top = (front if kind == "fore" else rear)(flat(L[names[0]]))
        # on the floor: the paw is where it was put, and the leg folds or stretches to reach it
        high, turn, arc = gait.paw(kind, p)
        high += ON_BOX[0] * ease(*ON_BOX[1:], t) * (not under) + p.get("up", 0.0)
        ankle, toe, pad = flat(L["ankle"]), flat(L["toe"]), flat(SOLE[kind][0])
        floor = (pad[0] - p["ahead"], -high)
        A, T = (add(floor, rot(sub(q, pad), turn)) for q in (ankle, toe))
        down = -(front_up if kind == "fore" else rear_up)
        if kind == "fore":
            hang = 0.21 * p["ahead"] + 0.36 * max(0.0, down) + p.get("curl", 0.0)
            E = add(A, rot(sub(flat(L["wrist"]), ankle), hang))
            M = joint(top, E, size[0], size[1], -1)
        else:
            stands = angle(sub(flat(L["ankle"]), flat(L["hock"])))                      # the hind foot lies down as the leg folds
            E = sub(A, bone((0.0, 0.0), size[2], stands + (62 - stands) * ease(0.0, 2.6, down)))
            M = joint(top, E, size[0], size[1], 1)
        pts = top, M, E, A, T
        ways = [(angle(sub(b, a)), 0.0) for a, b in zip(pts, pts[1:])]
        early = ease(*REACHES[kind], t) if kind == "fore" else 1 - ease(*REACHES[kind], t)
        free = mixed((1 - early, TUCK[kind]), (early, REACH[kind]))
        free = [(a + (6 if side > 0 else -5), o) for a, o in free]
        ways = [(b + ((a - b + 180) % 360 - 180) * (1 - air), o * air) for (a, _), (b, o) in zip(ways, free)]           # the short way round
        at, x, found = top, L[names[0]][2], {names[0]: (top, L[names[0]][2])}
        for j, l, (way, o) in zip(names[1:], size, ways):
            at, x = bone(at, l, way, o), x + l * math.sin(math.radians(o))
            share = dict(elbow=0.35, wrist=0.88, knee=0.3, hock=0.75).get(j, 1.0)
            wide = L[j][2] + (p["wide"] + arc - L["ankle"][2]) * share + (0.12 * max(0.0, down) if j in ("knee", "elbow") else 0.0)
            found[j] = (at, wide + (x + (L[j][2] - L[names[0]][2]) * 0.5 - wide) * air)
        if kind == "fore":
            found["scap"] = (front(flat(L["scap"])), L["scap"][2])
        sway = dict(hip=1.0, knee=0.75, hock=0.3)
        for j, (q, x) in found.items():
            out[f"{name}_{j}"] = (*q, x * side + wiggle * sway.get(j, 0.0))
    out["tail0"] = (*rear(flat(LINE[0])), wiggle)
    return {k: (u, -v, x) for k, (u, v, x) in out.items()}
