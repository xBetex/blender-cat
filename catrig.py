"""The cat's walk: every joint at any moment of the stride.

Ported 1:1 from cat44, an earlier 2D cat drawn in the browser (its page is not in this repository).
Pure Python, no Blender dependency.
All values are in the 2D canvas space of cat44: x to the right (the cat faces -x),
y downward, ground at y = GROUND_Y.
"""
import math

CFG = dict(bob=3, pitch=3, height=115, scapulaGlide=9, chestDepth=62, belly=50,
           gimbal=0.88, stride=62, lift=9, speed=0.06)
GROUND_Y = 110.0
SWING = 0.35                                    # share of the stride a paw spends in the air
DUTY = 1 - SWING
OFFSETS = dict(BL=0.0, FL=0.75, BR=0.5, FR=0.25)            # when in the stride each paw lifts off (far, far, near, near)

FORE_POLE, HIND_POLE = (1.0, 0.2), (-1.0, 0.2)
FORE_LIMITS = (40 * math.pi / 180, 172 * math.pi / 180)
HIND_LIMITS = (35 * math.pi / 180, 170 * math.pi / 180)


def P(x, y):
    return {"x": float(x), "y": float(y)}


def solve_limb_ik(root, target, l1, l2, pole, lim):
    dx, dy = target["x"] - root["x"], target["y"] - root["y"]
    dist = math.hypot(dx, dy) or 1e-6
    ux, uy = dx / dist, dy / dist
    lmax = l1 + l2
    dsoft = lmax * 0.86
    reach = lambda a: math.sqrt(l1 * l1 + l2 * l2 - 2 * l1 * l2 * math.cos(a))
    d = dist
    if d > dsoft:
        da = lmax - dsoft
        d = dsoft + da * (1 - math.exp(-(d - dsoft) / da))
    d = max(reach(lim[0]), min(reach(lim[1]), d))
    cos_a = (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d)
    A = math.acos(max(-1.0, min(1.0, cos_a)))
    side = 1 if (ux * pole[1] - uy * pole[0]) >= 0 else -1
    ang = math.atan2(uy, ux) + side * A
    return P(root["x"] + l1 * math.cos(ang), root["y"] + l1 * math.sin(ang)), P(root["x"] + ux * d, root["y"] + uy * d)


def paw_center(A, th):
    c, s = math.cos(th), math.sin(th)
    return P(A["x"] - 2.6 * c - s, A["y"] - 2.6 * s + c)


def paw_pose(leg, kind):
    pw = leg["paw"]
    top = P(pw["x"], pw["y"] - 5)
    base = leg["wrist"] if kind == "fore" else leg["hock"]
    rest = 10 if kind == "fore" else 18.7
    dx, dy = top["x"] - base["x"], top["y"] - base["y"]
    d = math.hypot(dx, dy) or 1
    ln = min(d, rest) if pw["inAir"] else min(d, rest + 4)
    A = P(base["x"] + dx / d * ln, base["y"] + dy / d * ln)
    th = 0.0
    if pw["inAir"]:
        s = pw["s"]
        if kind == "fore":
            th = -1.55 * pw["size"] * math.sin(math.pi * s ** 0.85)
        else:
            th = -0.6 * pw["size"] * math.sin(math.pi * s) - 0.9 * min(1, math.hypot(top["x"] - A["x"], top["y"] - A["y"]) / 11)
        th = max(-1.9, th)
        for _ in range(10):
            c = paw_center(A, th)
            if c["y"] + math.hypot(8.6 * math.sin(th), 4.8 * math.cos(th)) <= GROUND_Y + 0.8:
                break
            th *= 0.75
    leg["ankle"], leg["pawAngle"], leg["pawC"] = A, th, paw_center(A, th)
    # toe tip: front of the paw ellipse
    c = leg["pawC"]
    leg["toe"] = P(c["x"] - 8.6 * math.cos(th), c["y"] - 8.6 * math.sin(th))
    return leg


def pose(phase, cfg=CFG, tail_rate=1.4, pace=1.0, paws=None):
    """Every joint of the cat at a given gait phase (radians). For a cat that isn't simply walking (see pause.py),
    pace scales the body's walking motion and paws says where each paw is."""
    gy = GROUND_Y
    bobbing = pace * cfg["bob"] * math.cos(phase * 4 - 0.8 * math.pi)
    pitch = pace * cfg["pitch"] * math.sin(phase * 2 + 0.6)
    body_root_y = gy - cfg["height"] + bobbing
    lateral = pace * math.sin(phase) * 2.6

    withers = P(-45, body_root_y - pitch)
    pelvis = P(52 + lateral * 0.25, body_root_y - 8 + pitch)
    scap = pace * math.sin(phase * 2) * cfg["scapulaGlide"]
    sh_near = P(withers["x"] + 4, withers["y"] + 24 + scap * 0.4)
    sh_far = P(withers["x"] - 2, withers["y"] + 22 - scap * 0.4)
    ribcage = P(-22, withers["y"] + 28)
    sternum = P(-68, withers["y"] + 36)
    rib_floor = P(-22, withers["y"] + cfg["chestDepth"])
    lumbar = P(4, (withers["y"] + pelvis["y"]) * 0.5 + 4)
    stomach = P(4, withers["y"] + cfg["belly"])
    hip_near = P(pelvis["x"] - 4, pelvis["y"] + 16)
    hip_far = P(pelvis["x"] + 2, pelvis["y"] + 14)
    rump_top = P(pelvis["x"] + 10, pelvis["y"] - 1)
    rump_back = P(pelvis["x"] + 18, pelvis["y"] + 12)
    groin = P(pelvis["x"] - 14, stomach["y"] - 10)

    neck_base = P(withers["x"] - 6, withers["y"] + 4)
    comp_bob = bobbing * (1 - cfg["gimbal"])
    head = P(-92 + 4, withers["y"] + 2 + comp_bob)
    occiput = P(head["x"] + 16, head["y"] - 16)
    throat = P(head["x"] + 6, head["y"] + 16)

    v_end = SWING / DUTY

    def compute_paw(leg, root_x):
        if paws:
            p = paws[leg]
            s, k = p["s"] or 0.0, p["size"]
            return dict(x=root_x - p["ahead"], y=gy - k * cfg["lift"] * 16 * s * s * (1 - s) * (1 - s),
                        inAir=p["s"] is not None, s=s, size=k)
        u = (phase / (math.pi * 2) + OFFSETS[leg]) % 1
        if u < SWING:
            s = u / SWING
            s2, s3 = s * s, s * s * s
            h00, h10, h01, h11 = 2 * s3 - 3 * s2 + 1, s3 - 2 * s2 + s, -2 * s3 + 3 * s2, s3 - s2
            x = root_x + cfg["stride"] * (h00 * 0.5 + h10 * v_end + h01 * -0.5 + h11 * v_end)
            y = gy - cfg["lift"] * 16 * s2 * (1 - s) * (1 - s)
            return dict(x=x, y=y, inAir=True, s=s, size=1.0)
        p = (u - SWING) / DUTY
        return dict(x=root_x - cfg["stride"] * 0.5 + cfg["stride"] * p, y=gy, inAir=False, s=0.0, size=1.0)

    def fore(sh, paw):
        wo = -6 * paw["size"] * math.sin(math.pi * paw["s"]) if paw["inAir"] else 0
        wr = P(paw["x"] + wo, paw["y"] - 15)
        elbow, wrist = solve_limb_ik(sh, wr, 44, 46, FORE_POLE, FORE_LIMITS)
        return paw_pose(dict(shoulder=sh, elbow=elbow, wrist=wrist, paw=paw), "fore")

    def hind(hp, paw):
        ho, hl = 5, 0
        if paw["inAir"]:
            ho = 5 - 6 * paw["size"] * math.sin(math.pi * paw["s"])
            hl = 11 * paw["size"] * math.sin(math.pi * paw["s"])
        hk = P(paw["x"] + ho, paw["y"] - 23 - hl)
        knee, hock = solve_limb_ik(hp, hk, 50, 52, HIND_POLE, HIND_LIMITS)
        return paw_pose(dict(hip=hp, knee=knee, hock=hock, paw=paw), "hind")

    paw_bl = compute_paw("BL", hip_far["x"] - 4 - lateral * 0.25)
    paw_br = compute_paw("BR", hip_near["x"] - 4 - lateral * 0.25)
    paw_fl = compute_paw("FL", sh_far["x"] - 2)
    paw_fr = compute_paw("FR", sh_near["x"] - 2)

    tail = [P(rump_top["x"] + 3, rump_top["y"] + 2)]
    tail_side = [0.0]
    for t in range(1, 20):
        fr = t / 20
        wave = phase * tail_rate - fr * 2.0 * math.pi
        sway_x = math.cos(wave) * 5.0 * fr
        sway_y = math.sin(wave) * 9.0 * fr ** 1.2
        arch = -math.sin(fr * math.pi * 0.85) * 48
        hook = (max(0, fr - 0.45) * 1.8) ** 2 * -20
        tail.append(P(tail[0]["x"] + fr * 95 + sway_x, tail[0]["y"] + arch + hook + sway_y + fr * 6))
        tail_side.append(math.cos(wave + 0.6) * 7.0 * fr ** 1.3)     # 3D only: sideways tail sway

    return dict(
        withers=withers, pelvis=pelvis, lumbar=lumbar, rumpTop=rump_top, rumpBack=rump_back, groin=groin,
        ribcage=ribcage, sternum=sternum, ribFloor=rib_floor, stomach=stomach, neckBase=neck_base,
        head=head, occiput=occiput, throat=throat, lateral=lateral, scap=scap,
        farHind=hind(hip_far, paw_bl), farFore=fore(sh_far, paw_fl),
        nearHind=hind(hip_near, paw_br), nearFore=fore(sh_near, paw_fr),
        tail=tail, tailSide=tail_side,
    )
