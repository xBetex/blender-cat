"""The sit: the cat stops, sits back over its hind feet, wraps its tail around itself, looks at the viewer, gets up and
walks on.

Like the pause it replaces whole walk loops exactly (four here). Times are in frames at 30 fps, angles in degrees, lengths
in mesh units (4 cm). Pure Python, like gait.py.
"""
import math

from gait import SPEED
from pause import STRIDE, Stop, ease, eased

DOWN = (76, 130)                                # the rump goes down
UP = (296, 358)                                 # and comes up again as the body moves off over the hind feet
BACK = 5.25                                     # a cat sits back: the hind feet stay where they are and the body moves this far back
SETTLES = (76, 126)                             # over them, in this time, while the front paws walk back after it
START = (304, 388)                              # the picture moves on again (see pause.py); the body sets off sooner, so that both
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
                           (150, 163, -0.10 - BACK, 0.8, 0.55), (242, 256, -0.19 - BACK, 0.8, 0.5)]),
            back=back, go=GO)

HEELS = {1: (92, 124, 298, 336), -1: (92, 126, 300, 344)}        # near and far hind foot: they lie down flat, and roll up again
HEAD = (88, 134, 286, 346)                      # the neck stands up a little after the rump sinks
LEAN = (284, 306, 350)                          # before getting up the weight moves over the front feet
DROP = (90, 128, 278, 344)                      # the tail comes down to the floor, and rises again,
WRAP = (92, 146, 268, 316)                      # while it sweeps around the near side and back, the tip last
TAPS = (206, 262, 28)                           # its tip lifts and taps: from, to, frames per tap
GLANCE = (152, 184, 256, 286)                   # the head turns to the viewer, stays, and turns back
TILT = (186, 200, 238, 256)                     # and once it looks, it tilts to one side for a while
BLINKS = [(99, 3, 1, 6), (196, 18, 9, 32), (287, 3, 1, 6)]      # quick, slow for you, quick: first frame, then
                                                # frames to close, rest and reopen
LOOKS = [(62, 0, -5), (100, 2, 0), (128, -3, 0), (146, 0, 0), (188, 0, 0), (251, 0, 0), (289, 0, -4)]       # when its eyes dart (see eyes.py)
TWITCH = [(138, 1)]                             # an ear flick once it sits

# The pose. All of it was set against photographs of cats sitting side-on.
PITCH = dict(chest=33, loin=37, waist=51, hips=76)      # how far each piece of the back tips, from the shoulders to the rump
SHOULDER = (0.12, -0.30)                        # the straighter front legs lift the shoulders (back is +, down +)
FORTH = (-0.30, 0.10)                           # where the lean takes them
SQUASH = 0.85                                   # the rounded back is a little shorter
FOOT = 3                                        # the heel lies this much lower than the ball of the foot (degrees)
HAUNCH, RUMP = 0.10, 0.30                       # the folded thighs are this much thicker (the muscle below does the rest), and the rump wider
THIGH = [(0.0, 6), (0.4, 6), (0.7, 16), (1.0, 30)]      # how steeply the folding thigh points up at most, by how far the cat is
                                                # down: level half way, it only rises at the end. Sooner, the knee would stand at the waist
REACH = 0.4                                     # folded, the thigh reaches this much further: it is the hidden part of it that shows
KNEE_OUT = 0.35                                 # the folded knees stand out from the belly
MUSCLE = 1.9, 1.1, 0.75                         # the haunch: half its length, height and width,
MUSCLE_AT = 0.1, 0.0, 0.95                      # ahead of and above the middle of the thigh, and from the middle line
MUSCLE_TILT = 54                                # it follows the thigh up to this slope; steeper, it would show above the back
GROWN = 0.65                                    # it has its full size when the cat is this far down
BLEND = 0.8                                     # how widely it runs out into the flank, against its own size: no edge shows
DEEP = 0.1                                      # skin folded away inside it stays this much of its depth below the surface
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
    return dict(down=there(*DOWN, *UP, t), head=there(*HEAD, t), heels={side: there(*when, t) for side, when in HEELS.items()},
                lean=ease(*LEAN[:2], t) - ease(*LEAN[1:], t),
                far=ease(60, 70, t) - ease(342, 360, t))            # the hind feet are out of reach for the walk's own legs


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
