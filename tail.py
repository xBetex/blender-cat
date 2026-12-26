"""The tail: how it is carried, and what it says.

Walking, the cat holds it up in one soft curve; every step sends a small ripple along it, and the tip drifts slowly
between trailing and curling. In the pause (pause.py) it swings on a little when the body stops, twitches with the ear,
then rises, curls into a question mark and waves its tip while the cat looks at the viewer.

Angles are in degrees: 0 points straight back, 90 up, beyond 90 forward over the back. Pure Python.
"""
import math

from pause import ease

LOOP = 104                                      # frames of a walk loop; every wave fits into it a whole number of times
WAVE = (128, 186, 29)                           # the tip waves to the viewer: from, to, frames per wave
FLICK = (84, 14)                                # and twitches with the ear: first frame, length


def swell(a, b, t):
    """0 at a and b, 1 half-way."""
    return math.sin(math.pi * max(0.0, min(1.0, (t - a) / (b - a)))) ** 2


def angles(s, f, t=None, step=1.0):
    """Direction at s (0 root .. 1 tip) in frame f of the walk loop: (up, sideways). t: frames into the pause.
    step: how much the walk still moves the tail, 1 walking .. 0 standing. The sit lays it down from there (sit.py)."""
    w = 2 * math.pi * f / LOOP
    hello, more, tip, aside = 0.0, 0.0, 0.0, 0.0
    if t is not None:
        hello = ease(100, 140, t) - ease(204, 262, t)
        more = 13 * swell(34, 100, t) - 9 * swell(204, 262, t)                      # carried on by its own weight
        tip = 24 * math.sin(2 * math.pi * (t - WAVE[0]) / WAVE[2]) * swell(*WAVE[:2], t) ** 0.5
        k = (t - FLICK[0]) / FLICK[1]
        if 0 < k < 1:
            flick = math.sin(math.pi * k) * math.sin(3 * math.pi * k)
            tip, aside = tip + 26 * flick, 24 * flick
    carry = 60 + 5 * math.sin(w + 0.6)
    curl = -34 + 24 * math.sin(w - 0.9)
    carry += (80 - carry) * hello + more
    curl += (72 - curl) * hello + tip
    up = 12 + (carry - 12) * ease(-0.04, 0.42, s) + curl * ease(0.42, 1.08, s) / ease(0.42, 1.08, 1.0)
    up += step * 7 * s * math.sin(4 * w - 3.4 * s)                                  # the ripple of each step
    side = (0.35 + 0.65 * step) * 17 * s * math.sin(2 * w - 2.4 * s) + 7 * s * s * math.sin(w + 1.0) + aside * s * s
    return up, side
