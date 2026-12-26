"""What the eyes do: where they look, how wide the pupils are, and how the two lids move.

The eyeball is a solid ball that only turns in its socket; the lids slide over it. The two are worked out separately.
A cat's eyes move in quick darts and hold still in between. They reach a new spot first and the head follows, so while it
turns they swing back to the middle. Angles in degrees: + is toward the viewer's side, and up.
"""
import math

DART = 3                                        # frames an eye takes to jump to a new spot
REACH = 9.0, 6.0                                # how far the eyes turn in the head, sideways and up or down
# The walk loop's darts: (frame of the loop, then how far beside and above the way the head is about to turn)
LOOKS = [(9, 2, 0), (34, 0, -5), (52, -2, 1), (79, 3, -2)]
PUPIL, WIDE = 0.14, 0.25                        # half-width of the slit, against the iris: walking, and looking at the viewer
# How far a lid is closed between blinks, 0..1: (upper, lower)
CALM = 0.12, 0.04                               # relaxed: the upper lid hangs a little
ALERT = 0.0, 0.0                                # wide open, as it notices the viewer
FOND = 0.30, 0.14                               # then the face softens: wide-open eyes would stare
QUICK = 3, 1, 6                                 # an ordinary blink: frames to close, rest and reopen


def ease(a, b, t):
    u = max(0.0, min(1.0, (t - a) / (b - a)))
    return u * u * u * (u * (6 * u - 15) + 10)


def looks(loop, clip=None):
    """All darts around one video. Times count from the start of the clip, or of the walk loop if there is none."""
    n = clip.STOP.length if clip else 0
    walk = [(t + k * loop, a, b) for k in range(-2, n // loop + 3) for t, a, b in LOOKS]
    if not clip:
        return walk
    first, last = clip.LOOKS[0][0], clip.LOOKS[-1][0]
    return [w for w in walk if w[0] < first] + clip.LOOKS + [w for w in walk if w[0] > last]


def gaze(t, head, plan):
    """How far the eyes are turned in the head at time t: (sideways, up). head(t) gives the head's own direction."""
    i = max(k for k, look in enumerate(plan) if look[0] <= t)

    def spot(k):                                # where the head will have turned by the next dart
        return [h + off for h, off in zip(head(plan[k + 1][0]), plan[k][1:])]
    s = ease(plan[i][0], plan[i][0] + DART, t)
    return tuple(lim * math.tanh((a + (b - a) * s - h) / lim)
                 for a, b, h, lim in zip(spot(i - 1), spot(i), head(t), REACH))


def pupil(t, loop, glance):
    """Half-width of the slit. It never holds quite still, and widens for the viewer a moment after the look begins."""
    return PUPIL + (WIDE - PUPIL) * glance + 0.012 * math.sin(4 * math.pi * t / loop)


def blink(t, blinks):
    """How far a blink closes the (upper, lower) lid. The upper one leads and does most of the way; the lower one starts
    later, meets it, and is back in place sooner. Lids open more slowly than they shut, and slow down as they arrive."""
    upper = lower = 0.0
    for start, shut, rest, reopen in blinks:
        shut_at, open_at = start + shut, start + shut + rest
        back = lambda part: ease(0, 1, max(0.0, min(1.0, (t - open_at) / (reopen * part))) ** 0.75)
        upper = max(upper, min(ease(start, shut_at, t), 1 - back(1.0)))
        lower = max(lower, min(ease(start + 0.3 * shut, shut_at, t), 1 - back(0.7)))
    return upper, lower


def lids(t, blinks, up, look=None):
    """How far the (upper, lower) lid is closed: the blink, or how it hangs in the cat's mood. up: the upper lid follows
    the eye up and down. look: the four times of a look at the viewer (GLANCE in pause.py and sit.py)."""
    alert = fond = 0.0
    if look:
        turn, there, leave, gone = look
        alert = ease(turn - 7, turn - 1, t) - ease(there - 2, there + 22, t)
        fond = ease(there - 2, there + 22, t) - ease(leave, gone, t)
    hang = [c + (a - c) * alert + (f - c) * fond for c, a, f in zip(CALM, ALERT, FOND)]
    hang[0] -= 0.010 * up
    return tuple(max(0.0, h, b) for h, b in zip(hang, blink(t, blinks)))
