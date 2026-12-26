"""The pause: the cat slows down, stands, looks at the viewer and walks on.

It replaces three walk loops exactly: the first frame follows the walk loop's last one, and the last frame leads into its
first. The walk's clock keeps running underneath. Only the body's speed changes, and the steps that would fall while the
cat stands are left out, so every paw finishes its step and none hangs in the air. The sit (sit.py) stops the same way.
Times are in frames at 30 fps, lengths in cat44 px, forward is positive. Pure Python, like catrig.py.
"""
import catrig

STRIDE = 52                                     # frames per stride
SPEED = catrig.CFG["stride"] / (catrig.DUTY * STRIDE)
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


class Stop:
    """A stretch of whole strides in which the cat comes to a stop and later walks on."""

    def __init__(self, length, stop, start, last_step, first_step, stand, extra={}):
        self.length = length
        self.stop, self.start = stop, start             # the body slows down from full speed to standing, and speeds up again
        self.last, self.first = last_step, first_step   # no walking step begins in between (first_step: one per leg)
        self.stand = stand                              # where the paws stand, ahead of or behind the middle of their step
        self.extra = extra                              # steps taken on the spot: leg -> [(lift-off, landing, place)]
        self.steps = {leg: self.footprints(leg) for leg in catrig.OFFSETS}

    def pace(self, t):
        """The body's speed: 1 walking, 0 standing. play.html moves the picture by the same numbers."""
        return 1 - ease(*self.stop, t) + ease(*self.start, t)

    def travel(self, t):
        return SPEED * (t - eased(*self.stop, t) + eased(*self.start, t))

    def footprints(self, leg):
        """One leg's steps as (lift-off, landing, from, to): times, and places on the floor measured under the leg's root."""
        half, here = catrig.CFG["stride"] / 2, self.travel(self.stop[1])
        lifts = [(i - catrig.OFFSETS[leg]) * STRIDE for i in range(-2, self.length // STRIDE + 3)]
        lifts = [t for t in lifts if not self.last < t < self.first[leg]]
        steps, place = [], None
        for t, after in zip(lifts, lifts[1:]):
            land = t + catrig.SWING * STRIDE
            rests = after - t > 1.5 * STRIDE
            if rests:                                                               # the last step before standing
                to = here + self.stand[leg]
            elif land < self.last + STRIDE:                                         # slowing down: under the body half-way through
                to = sum(self.travel(land + (after - land) * k / 20) for k in range(21)) / 21
                if t < 0:                                                           # already under way when the stop begins
                    to = self.travel(land) + half
            else:                                                                   # starting: a full stride behind when it lifts
                to = self.travel(after) - half
            steps.append((t, land, place, to))
            place = to
            for t, land, to in self.extra.get(leg, ()) if rests else ():
                steps.append((t, land, place, here + to))
                place = here + to
        return steps

    def paws(self, t):
        """Every paw at time t, in the form catrig.pose wants."""
        out = {}
        for leg, steps in self.steps.items():
            lift, land, start, to = [s for s in steps if s[0] <= t][-1]
            if t >= land:
                out[leg] = dict(ahead=to - self.travel(t), s=None, size=1.0)
            else:
                s = (t - lift) / (land - lift)
                size = min(1.0, max(0.0, to - start) / (catrig.CFG["stride"] / catrig.DUTY)) ** 0.5     # short steps stay low
                out[leg] = dict(ahead=start + (to - start) * s * s * (3 - 2 * s) - self.travel(t), s=s, size=size)
        return out


STOP = Stop(6 * STRIDE,                         # 10.4 s: three loops of two strides
            stop=(8, 76), start=(218, 286), last_step=52, first_step=dict.fromkeys(catrig.OFFSETS, 216),
            stand=dict(FR=7, FL=-4, BR=-5, BL=6))


def glance(t):
    """How far the head has turned to the viewer, 0..1."""
    return ease(*GLANCE[:2], t) - ease(*GLANCE[2:], t)
