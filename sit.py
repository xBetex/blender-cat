"""The sit: the cat stops, sits back over its hind feet, wraps its tail around itself, looks at the viewer, gets up and
walks on.

Like the pause it replaces whole walk loops exactly (four here). Times are in frames at 30 fps, angles in degrees, lengths
in mesh units (4 cm). Pure Python, like gait.py.
"""
import math

from gait import SPEED
from pause import STRIDE, Stop, ease, eased

DOWN = (76, 130)                                # the rump goes down
UP = (288, 340)                                 # and comes up again as the body moves off over the hind feet
BACK = 5.25                                     # a cat sits back: the hind feet stay where they are and the body moves this far back
SETTLES = (76, 126)                             # over them, in this time, while the front paws walk back after it
START = (298, 382)                              # the picture moves on again (see pause.py); the body sets off sooner, so that both
_half = (START[0] + START[1]) / 2 - BACK / SPEED        # have come equally far when they are at full speed
GO = (_half - 28, _half + 28)


def back(t):
    """How far the body is behind its place in the picture."""
    return BACK * ease(*SETTLES, t) + SPEED * (eased(*START, t) - eased(*GO, t)) if t < START[1] else 0.0


STOP = Stop(8 * STRIDE,                         # 13.9 s: four loops of two strides
            stop=(8, 76), start=START, last_step=52, stand=dict(FR=0.31, FL=-0.19, BR=-0.18, BL=0.09),
            first_step=dict(FR=297, FL=320, BR=336, BL=362),       # it gets up over its hind feet: the front ones go first
            extra=dict(FR=[(82, 95, -2.7, 0.8, 0.55), (107, 120, 0.31 - BACK, 0.8, 0.55),
                           # settled, the front paws tread softly from one to the other, and the near one pats the floor for you
                           (136, 149, 0.24 - BACK, 0.8, 0.55), (166, 176, 0.32 - BACK, 0.78, 0.62), (177, 187, 0.30 - BACK, 0.8, 0.5),
                           (258, 271, 0.31 - BACK, 0.8, 0.5)],
                       FL=[(94, 107, -4.3, 0.8, 0.55), (118, 131, -0.19 - BACK, 0.8, 0.55),
                           (150, 163, -0.10 - BACK, 0.8, 0.55), (242, 256, -0.19 - BACK, 0.8, 0.5),
                           (276, 291, 0.80 - BACK, 0.75, 0.6)]),          # a small step ahead, to have room when the body follows
            sooner=dict(BL=6), back=back, go=GO)

HEEL = [(0.3, -3), (1.0, 9), (1.5, 18), (2.0, 27), (2.5, 35), (3.0, 44), (3.6, 57), (4.2, 74.5)]        # how steeply the hind foot
                                                # stands (degrees), by the height of the hip above it: the whole leg folds and opens
HEAD = (88, 134, 286, 346)                      # the neck stands up a little after the rump sinks
LEAN = (284, 306, 350)                          # before getting up the weight moves over the front feet
DROP = (90, 128, 278, 344)                      # the tail comes down to the floor, and rises again,
WRAP = (92, 146, 268, 316)                      # while it sweeps around the near side and back, the tip last
TAPS = (206, 262, 28)                           # its tip lifts and taps: from, to, frames per tap
GLANCE = (146, 174, 262, 286)                   # the head turns to the viewer, stays, and turns back
TILT = (174, 188, 208, 222)                     # and once it looks, it tilts to one side for a while, eyes open
BLINKS = [(99, 3, 1, 6), (226, 14, 6, 20), (289, 3, 1, 6)]      # quick, slow for you once the head is straight, quick: first frame, then
                                                # frames to close, rest and reopen
LOOKS = [(62, 0, -5), (100, 2, 0), (128, -3, 0), (140, 0, 0), (180, 0, 0), (257, 0, 0), (291, 0, -4)]       # when its eyes dart (see eyes.py)
TWITCH = [(138, 1)]                             # an ear flick once it sits

# The pose. All of it was set against photographs of cats sitting side-on.
PITCH = dict(chest=33, loin=37, waist=51, hips=76)      # how far each piece of the back tips, from the shoulders to the rump
SHOULDER = (0.12, -0.30)                        # the straighter front legs lift the shoulders (back is +, down +)
FORTH = (-0.30, 0.10)                           # where the lean takes them
SQUASH = 0.85                                   # the rounded back is a little shorter
HAUNCH, RUMP = 0.10, 0.30                       # the folded thighs are this much thicker (the muscle below does the rest), and the rump wider
THIGH = [(0.0, 6), (0.4, 6), (0.7, 16), (1.0, 30)]      # how steeply the folding thigh points up at most, by how far the cat is
                                                # down: level half way, it only rises at the end. Sooner, the knee would stand at the waist
REACH = 0.4                                     # folded, the thigh reaches this much further: it is the hidden part of it that shows
KNEE_OUT = 0.35                                 # the folded knees stand out from the belly
# The muscles under the skin of each hind leg: half their length, height and width, then how far their middle lies ahead of and
# above the middle of the thigh (or shin), and from the middle line.
THIGH_FOLDED = 1.9, 1.1, 0.75, 0.09, -0.05, 0.71                # sitting, the thigh is a round haunch;
THIGH_OPEN = 1.25, 0.85, 0.52, -0.1, 0.0, 0.88                  # standing up, it is long and flat,
CALF = 0.85, 0.42, 0.42, 0.3, -0.12, 0.86                       # and so is the calf behind the shin
GROWN = 0.65                                    # the haunch has its full size when the cat is this far down
BENDS = 4                                       # the legs fold sooner than the rump sinks (1 would be together), and the muscles
                                                # grow with them: about as much as the knee bends
TENSE = 0.12, 0.30                              # a muscle at work is this much shorter, and this much thicker
BLEND = 0.8                                     # how widely it runs out into the flank, against its own size: no edge shows
DEEP = 0.1                                      # skin folded away inside it stays this much of its depth below the surface
FOLDED = 0.85, 0.35                             # skin this much smaller than spread out counts as folding .. folded away;
SHORTER = 0.5                                   # there the hairs are this much shorter, or they would stick out across each other
COVERED = 0.06, 0.3                             # and none show where other skin lies this close above .. up to here they get shorter
SETTLE = 40                                     # rounds of smoothing for the folds where it meets the flank and the shin
SMOOTH = 40                                     # rounds of smoothing for the creases of the folded legs
NECK_UP = 30                                    # the neck stands up this much steeper
TAIL_YAW = [(0.0, 10), (0.12, 40), (0.3, 105), (0.5, 160), (0.75, 186), (1.0, 205)]     # direction of the wrapped tail
TAIL_LOW = [(0.0, 0.62), (0.15, 0.48), (0.4, 0.39), (0.7, 0.36), (1.0, 0.27)]           # height of its core above the floor
HANG = 8                                        # from a raised rump the tail slopes down this much more softly


def there(a, b, c, d, t):
    """0, up to 1 between a and b, and back between c and d."""
    return ease(a, b, t) - ease(c, d, t)


def glance(t):
    """How far the head has turned to the viewer, 0..1."""
    return there(*GLANCE, t)


def tilt(t):
    """How far the head is tilted, 0 to -1 toward its near side: the other way than in the pause."""
    return -there(*TILT, t)


def state(t):
    """How far the body is into the sit at time t, each from 0 to 1."""
    return dict(down=there(*DOWN, *UP, t), head=there(*HEAD, t),
                lean=ease(*LEAN[:2], t) - ease(*LEAN[1:], t),
                far=ease(60, 70, t) - ease(326, 340, t))            # the hind feet are out of reach for the walk's own legs


def muscles(t):
    """The muscles of a hind leg at time t, like THIGH_OPEN and CALF. They fill out as the leg folds and draw in as it opens, never
    while the cat only stands: that would look like a thigh being pumped up. They carry the weight down, rest while the cat
    sits, and tighten to push it up. In the walk they are specks deep inside: nothing shows."""
    down = there(*DOWN, *UP, t)
    shown = math.sqrt(1 - (1 - down) ** BENDS)
    work = max(0.6 * there(DOWN[0] - 4, DOWN[0] + 16, DOWN[1] - 20, DOWN[1], t), there(UP[0] - 6, UP[0] + 16, UP[1] - 14, UP[1] + 16, t))
    fold = ease(0.0, GROWN, down)
    thigh = [a + (b - a) * fold for a, b in zip(THIGH_OPEN, THIGH_FOLDED)]
    out = {}
    for name, (along, high, wide, *place), size in ("thigh", thigh, shown), ("calf", CALF, shown * (1 - ease(0.5, 0.85, down))):
        tense = work * (1 - 0.6 * fold if name == "thigh" else 1)
        half = along * (1 - TENSE[0] * tense), high * (1 + TENSE[1] * tense / 2), wide * (1 + TENSE[1] * tense)
        out[name] = [max(0.01, k * size) for k in half] + place
    return out


def tail(s, t):
    """At s (0 root .. 1 tip): how far the tail has come down, how far it has wrapped, and how high its tip taps."""
    a, b, c, d = DROP
    drop = there(a + 6 * s, b + 8 * s, c + 4 * s, d + 8 * s, t)
    a, b, c, d = WRAP
    wrap = there(a + 12 * s, b + 18 * s, c - 8 * s, d, t)
    start, end, beat = TAPS
    tap = 0.0
    if start < t < end:
        tap = math.sin(math.pi * (t - start) / beat) ** 2 * ease(0.62, 1.0, s)
    return drop, wrap, tap
