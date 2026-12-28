"""The pause: the cat slows down, stands, looks at the viewer and walks on.

It replaces three walk loops exactly: the first frame follows the walk loop's last one, and the last frame leads into its
first. The walk's clock keeps running underneath. Only the body's speed changes, and the steps that would fall while the
cat stands are left out, so every paw finishes its step and none hangs in the air. The sit (sit.py) stops the same way.
Times are in frames at 30 fps, lengths in mesh units (4 cm), forward is positive. Pure Python, like gait.py.
"""
import gait
from gait import LAND, LEAVE, SPEED, STRIDE, SWING, TRACK

STAND = 0.8                                     # standing, the paws are further apart than when it walks (gait.TRACK)
GLANCE = (84, 110, 194, 218)                    # the head turns to the viewer, stays, and turns back
TILT = (112, 126, 146, 160)                     # it tilts to one side for a while, eyes open
BLINKS = [(163, 13, 6, 18), (221, 3, 1, 6)]     # a slow blink for you once the head is straight, a quick one as it looks away: first frame,
                                                # then frames to close, rest and reopen
LOOKS = [(60, 0, -4), (78, 0, 0), (116, 0, 0), (189, 0, 0), (223, 0, 0)]       # its eyes dart to you before the head turns, and away again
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

    def __init__(self, length, stop, start, last_step, first_step, stand, extra={}, sooner={}, back=lambda t: 0.0, go=None):
        self.length = length
        self.stop, self.start = stop, start             # the picture slows down from full speed to standing, and speeds up again
        self.back, self.go = back, go or start          # the body does the same, but it can also move back in the picture, and set
                                                        # off again sooner to make up for that (the sit)
        self.last, self.first = last_step, first_step   # no walking step begins in between (first_step: one per leg)
        self.stand = stand                              # where the paws stand, ahead of or behind the middle of their step
        self.extra = extra                              # steps on the spot: leg -> [(lift-off, landing, place, from the middle, size)]
        self.sooner = sooner                            # a leg's first step after standing begins this much before its time in the walk
        self.steps = {leg: self.footprints(leg) for leg in gait.OFFSETS}

    def pace(self, t):
        """How much the cat walks: 1 walking, 0 standing."""
        return 1 - ease(*self.stop, t) + ease(*self.go, t)

    def travel(self, t):
        """How far the picture has moved. play.html works it out from the same numbers."""
        return SPEED * (t - eased(*self.stop, t) + eased(*self.start, t))

    def body(self, t):
        """How far the body has come."""
        return self.travel(t) - self.back(t)

    def footprints(self, leg):
        """One leg's steps as (lift-off, landing, from, to, size): times, and places on the floor as (measured under the leg's
        standing place, distance from the middle line). Short steps stay low."""
        k, here = gait.kind(leg), self.body(self.stop[1])
        lifts = [(i - gait.OFFSETS[leg]) * STRIDE for i in range(-2, self.length // STRIDE + 3)]
        lifts = [t for t in lifts if not self.last < t < self.first[leg]]
        steps, place, rested = [], None, False
        for t, after in zip(lifts, lifts[1:]):
            land, wide = t + SWING * STRIDE, TRACK
            rests = after - t > 1.5 * STRIDE
            if rests:                                                               # the last step before standing
                to, wide = here + self.stand[leg], STAND
            elif land < self.last + STRIDE:                                         # slowing down: under the body half-way through
                to = sum(self.body(land + (after - land) * n / 20) for n in range(21)) / 21 + (LAND[k] + LEAVE[k]) / 2
                if t < 0:                                                           # already under way when the stop begins
                    to = self.body(land) + LAND[k]
            else:                                                                   # starting: a full stride behind when it lifts
                to = self.body(after) + LEAVE[k]
            size = min(1.0, max(0.0, to - (place or (-9,))[0]) / gait.LENGTH) ** 0.5
            steps.append((t - self.sooner.get(leg, 0) * rested, land, place, (to, wide), size))
            place, rested = (to, wide), rests
            for t, land, to, wide, size in self.extra.get(leg, ()) if rests else ():
                steps.append((t, land, place, (here + to, wide), size))
                place = here + to, wide
        return steps

    def paws(self, t):
        """Every paw at time t, like gait.paws."""
        out = {}
        for leg, steps in self.steps.items():
            lift, land, start, to, size = [s for s in steps if s[0] <= t][-1]
            if t >= land:
                ahead = to[0] - self.body(t)
                out[leg] = dict(ahead=ahead, s=None, size=1.0, left=ahead, wide=to[1])
            else:
                s = (t - lift) / (land - lift)
                there = gait.carry(s)
                out[leg] = dict(ahead=start[0] + (to[0] - start[0]) * there - self.body(t), s=s, size=size,
                                left=start[0] - self.body(lift), wide=start[1] + (to[1] - start[1]) * there)
        return out


STOP = Stop(6 * STRIDE,                         # 10.4 s: three loops of two strides
            stop=(8, 76), start=(218, 286), last_step=52, first_step=dict.fromkeys(gait.OFFSETS, 216),
            stand=dict(FR=0.6, FL=-0.9, BR=-0.22, BL=0.27))                     # the front paws well apart: both legs show


def glance(t):
    """How far the head has turned to the viewer, 0..1."""
    return ease(*GLANCE[:2], t) - ease(*GLANCE[2:], t)


def tilt(t):
    """How far the head is tilted, 0 to -1 toward its near side: so the far ear stays in sight."""
    return -0.7 * (ease(*TILT[:2], t) - ease(*TILT[2:], t))
