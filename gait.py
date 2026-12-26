"""The walk: where the paws and the body are at any moment.

A cat walks in its own footprints: each back paw comes down in the print the front paw on that side has just left. That
settles the length of the stride. The body sways over whichever leg carries it, the hips turn with the back legs, and the
shoulders follow a little later.
Lengths are in mesh units (4 cm), forward is positive. A phase of 2 pi is one stride. Pure Python, no Blender.
"""
import math

STRIDE = 52                                     # frames per stride, at 30 fps: calm, like the cat this one grew out of
SWING = 0.38                                    # share of the stride a paw spends in the air
DUTY = 1 - SWING
LAG = 0.22                                      # a back leg starts this much of a stride before the front leg on its side
OFFSETS = dict(BL=0.0, FL=1 - LAG, BR=0.5, FR=0.5 - LAG)        # when in the stride each paw lifts off (B back, L far side)
SPAN = 6.71                                     # from the front to the back paws of the standing cat
LAND = dict(fore=1.95, hind=2.35)               # a paw lands this far ahead of where it stands,
LENGTH = (SPAN + LAND["fore"] - LAND["hind"]) / (1 - LAG)       # so this is the stride that puts back paws in front prints
LEAVE = {kind: a - DUTY * LENGTH for kind, a in LAND.items()}   # and lifts off here, behind
SPEED = LENGTH / STRIDE                         # per frame
TRACK = 0.55                                    # the prints' distance from the middle line: cats place their feet close to it
LIFT = dict(fore=0.42, hind=0.36)               # how high the paws are carried
ROLL = dict(fore=0.85, hind=0.95)               # how far the heel has come up when the toes leave the floor (radians)
SWAY = 0.30, 0.36, 0.20                         # how far the hips, the turning rump and the ribs swing to the side
TILT = 0.15, 0.10                               # and how far hips and ribs roll (radians)
CURL = dict(fore=0.75, hind=0.30)               # and how much further the paw hangs in the air


def kind(leg):
    return "fore" if leg[0] == "F" else "hind"


def smooth(a, b, t):
    u = max(0.0, min(1.0, (t - a) / (b - a)))
    return u * u * (3 - 2 * u)


def carry(s):
    """How far a paw in the air has come, 0 to 1. It leaves the floor and meets it again without a jerk."""
    return s * s * s * (10 - 15 * s + 6 * s * s)


def hump(s, early=1.0):
    """0 at both ends of a step, 1 in the middle (sooner, if early is below 1)."""
    return math.sin(math.pi * s ** early) ** 2


def paws(phase):
    """Every paw: how far ahead of its standing place, how much of its step is done (s, None on the floor), the size of the
    step, where it lifted off, and its distance from the middle line."""
    out = {}
    for leg, off in OFFSETS.items():
        u, k = (phase / (2 * math.pi) + off) % 1, kind(leg)
        if u < SWING:
            s = u / SWING
            out[leg] = dict(ahead=LEAVE[k] + LENGTH * (carry(s) - u), s=s, size=1.0, left=LEAVE[k], wide=TRACK)
        else:
            out[leg] = dict(ahead=LAND[k] - LENGTH * (u - SWING), s=None, size=1.0, left=LEAVE[k], wide=TRACK)
    return out


def roll(k, ahead):
    """How far the heel of a paw on the floor has come up: only when the paw is well behind."""
    return -ROLL[k] * smooth(0.3 * LEAVE[k], LEAVE[k], ahead)


def paw(k, p):
    """A paw's height, its roll (0 flat, negative: heel up, toes down) and its step outward around the other legs."""
    if p["s"] is None:
        return 0.0, roll(k, p["ahead"]), 0.0
    s = p["s"]
    return (p["size"] * LIFT[k] * hump(s), roll(k, p["left"]) * (1 - smooth(0.05, 0.85, s)) - CURL[k] * p["size"] * hump(s, 0.8),
            0.10 * p["size"] * hump(s))


def load(k, p):
    """1 while the leg carries the body, below 0 in the air."""
    if p["s"] is not None:
        return -0.7 * p["size"] * hump(p["s"])
    done = max(0.0, min(1.0, (LAND[k] - p["ahead"]) / (LAND[k] - LEAVE[k])))
    return hump(done)


def body(phase, pace=1.0):
    """The trunk's swing: how much the shoulders and the hips rise, how far each part of the back is to the near side, and how
    far the hips and the ribs roll (radians, near side up). The body hangs over the leg that carries it, whose hip is the
    high one; the rump turns with the leg that reaches; and the shoulders answer a little later."""
    t = phase / (2 * math.pi)
    wave = lambda at, times=1: pace * math.cos(2 * math.pi * times * (t - at))
    back, front = SWING / 2, SWING / 2 + LAG                    # the moments when the near back and front leg carry the cat
    hips, turn, ribs = SWAY[0] * wave(back), SWAY[1] * wave(back - 0.25), SWAY[2] * wave(front)
    return dict(rise_front=0.04 * wave(front, 2), rise_back=0.05 * wave(back, 2),
                pelvis=hips + turn, hips=hips, waist=0.4 * (hips + ribs) - 0.3 * turn, chest=ribs, neck=0.7 * ribs,
                roll_back=TILT[0] * wave(back), roll_front=TILT[1] * wave(front))
