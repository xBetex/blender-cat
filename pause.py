"""The pause: the cat slows down, stands, looks at the viewer and walks on.

It replaces three walk loops exactly: the first frame follows the walk loop's last one, and the last frame leads into its
first. The walk's clock keeps running underneath. Only the body's speed changes, and the steps that would fall while the
cat stands are left out, so every paw finishes its step and none hangs in the air.
Times are in frames at 30 fps, lengths in cat44 px, forward is positive. Pure Python, like catrig.py.
"""
import catrig

STRIDE = 52                                     # frames per stride
LENGTH = 6 * STRIDE                             # 10.4 s: three loops of two strides
SPEED = catrig.CFG["stride"] / (catrig.DUTY * STRIDE)
STOP = (8, 76)                                  # the body slows down from full speed to standing
START = (218, 286)                              # and speeds up again
LAST_STEP, FIRST_STEP = 52, 216                 # no paw lifts off in between
STAND = dict(FR=7, FL=-4, BR=-5, BL=6)          # where the paws stand, ahead of or behind the middle of their step
GLANCE = (98, 126, 186, 214)                    # the head turns to the viewer, stays, and turns back
BLINK = (138, 14, 7, 21)                        # first frame, then frames to close, rest and reopen
TWITCH = [(84, 1)]                              # an ear flick just after it stops


def ease(a, b, t):
    u = max(0.0, min(1.0, (t - a) / (b - a)))
    return u * u * (3 - 2 * u)


def eased(a, b, t):
    """Integral of ease from its start up to t."""
    u = max(0.0, min(1.0, (t - a) / (b - a)))
    return (b - a) * (u ** 3 - u ** 4 / 2) + max(0.0, t - b)


def pace(t):
    """The body's speed: 1 walking, 0 standing. play.html moves the picture by the same numbers."""
    return 1 - ease(*STOP, t) + ease(*START, t)


def travel(t):
    return SPEED * (t - eased(*STOP, t) + eased(*START, t))


def footprints(offset):
    """One leg's steps as (lift-off, landing, from, to): times, and places on the floor measured under the leg's root."""
    half = catrig.CFG["stride"] / 2
    lifts = [(i - offset) * STRIDE for i in range(-2, LENGTH // STRIDE + 3)]
    lifts = [t for t in lifts if not LAST_STEP < t < FIRST_STEP]
    steps, place = [], None
    for t, after in zip(lifts, lifts[1:]):
        land = t + catrig.SWING * STRIDE
        if after - t > 1.5 * STRIDE:                                        # the last step before standing
            to = STAND
        elif land < LAST_STEP + STRIDE:                                     # slowing down: under the body half-way through
            to = sum(travel(land + (after - land) * k / 20) for k in range(21)) / 21
            if t < 0:                                                       # already under way when the pause begins
                to = travel(land) + half
        else:                                                               # starting: a full stride behind when it lifts
            to = travel(after) - half
        steps.append((t, land, place, to))
        place = to
    return steps


STEPS = {leg: footprints(offset) for leg, offset in catrig.OFFSETS.items()}


def paws(t):
    """Every paw at time t, in the form catrig.pose wants."""
    out = {}
    for leg, steps in STEPS.items():
        stand = travel((STOP[1] + START[0]) / 2) + STAND[leg]
        spot = lambda p: stand if p is STAND else p
        lift, land, start, to = [s for s in steps if s[0] <= t][-1]
        if t >= land:
            out[leg] = dict(ahead=spot(to) - travel(t), s=None, size=1.0)
        else:
            s = (t - lift) / (land - lift)
            far = spot(to) - spot(start)
            size = min(1.0, max(0.0, far) / (catrig.CFG["stride"] / catrig.DUTY)) ** 0.5       # short steps stay low
            out[leg] = dict(ahead=spot(start) + far * s * s * (3 - 2 * s) - travel(t), s=s, size=size)
    return out


def glance(t):
    """How far the head has turned to the viewer, 0..1."""
    return ease(*GLANCE[:2], t) - ease(*GLANCE[2:], t)
