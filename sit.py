"""The sit: the cat stops, steps up with its hind feet, sits down, wraps its tail around itself, looks at the viewer,
gets up and walks on.

Like the pause it replaces whole walk loops exactly (four here). Times are in frames at 30 fps, angles in degrees, lengths
in mesh units (4 cm). Pure Python, like gait.py.
"""
import math

from pause import STRIDE, Stop, ease

FORWARD = 3.78                                  # the hind feet end this much further forward than when standing,
FEET = 0.93                                     # and this far from the middle line
STOP = Stop(8 * STRIDE,                         # 13.9 s: four loops of two strides
            stop=(8, 76), start=(308, 392), last_step=52, stand=dict(FR=0.31, FL=-0.19, BR=-0.22, BL=0.27),
            first_step=dict(FL=320, FR=346, BL=364, BR=390),       # it gets up over its hind feet: the front ones go first
            extra=dict(BR=[(68, 85, FORWARD - 0.13, FEET, 0.7)], BL=[(84, 101, FORWARD + 0.14, FEET, 0.7)],
                       # settled, the front paws tread softly from one to the other, and the near one pats the floor for you
                       FR=[(128, 142, 0.24, 0.8, 0.55), (166, 176, 0.32, 0.78, 0.62), (177, 187, 0.30, 0.8, 0.5),
                           (258, 271, 0.31, 0.8, 0.5)],
                       FL=[(143, 157, -0.10, 0.8, 0.55), (242, 256, -0.19, 0.8, 0.5)]))

DOWN = (69, 120)                                # the rump goes down
UP = (294, 352)                                 # and comes up again as the body moves off over the hind feet
HEELS = {1: (70, 98, 300, 366), -1: (80, 104, 302, 360)}        # near and far hind foot: they lie down flat, and roll up again
HEAD = (88, 134, 288, 344)                      # the neck stands up a little after the rump sinks
LEAN = (284, 312, 366)                          # before getting up the weight moves over the front feet
DROP = (90, 128, 286, 352)                      # the tail comes down to the floor, and rises again,
WRAP = (92, 146, 280, 330)                      # while it sweeps around the near side and back, the tip last
TAPS = (206, 262, 28)                           # its tip lifts and taps: from, to, frames per tap
GLANCE = (152, 184, 256, 286)                   # the head turns to the viewer, stays, and turns back
BLINKS = [(99, 3, 1, 6), (196, 18, 9, 32), (287, 3, 1, 6)]      # quick, slow for you, quick: first frame, then
                                                # frames to close, rest and reopen
LOOKS = [(62, 0, -5), (100, 2, 0), (128, -3, 0), (146, 0, 0), (188, 0, 0), (251, 0, 0), (289, 0, -4)]       # when its eyes dart (see eyes.py)
TWITCH = [(138, 1)]                             # an ear flick once it sits

# The pose. All of it was set against photographs of cats sitting side-on.
PITCH = dict(chest=31, loin=27, waist=46, hips=78)      # how far each piece of the back tips, from the shoulders to the rump
SHOULDER = (0.12, -0.30)                        # the straighter front legs lift the shoulders (back is +, down +)
FORTH = (-0.30, 0.10)                           # where the lean takes them
SQUASH = 0.95                                   # the rounded back is a little shorter
FOOT = 3                                        # the heel lies this much lower than the ball of the foot (degrees)
HAUNCH, RUMP = 0.35, 0.30                       # the folded thighs are this much thicker, and the rump wider
THIGH = 12                                      # the folded thigh points forward, this much up
KNEE_OUT = 0.35                                 # the folded knees stand out from the belly
SMOOTH = 80                                     # rounds of smoothing for the creases of the folded legs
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


def state(t):
    """How far the body is into the sit at time t, each from 0 to 1."""
    return dict(down=there(*DOWN, *UP, t), head=there(*HEAD, t), heels={side: there(*when, t) for side, when in HEELS.items()},
                lean=ease(*LEAN[:2], t) - ease(*LEAN[1:], t),
                far=ease(60, 70, t) - ease(350, 368, t))            # the hind feet are out of reach for the walk's own legs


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
