"""Rest pose joints in metres. Z up, he faces -Y, his left is +X."""
import numpy as np
V = lambda *a: np.array(a, float)
J = dict(
    hips=V(0, .04, 1.40), spine1=V(0, .07, 1.55), spine2=V(0, .10, 1.74), chest=V(0, .08, 1.94),
    neck=V(0, -.05, 2.12), head=V(0, -.16, 2.25), top=V(0, -.21, 2.70),
    claviL=V(.07, .01, 2.08), armL=V(.36, .03, 2.09), elbowL=V(.55, .10, 1.69), wristL=V(.66, -.04, 1.29), handL=V(.69, -.10, 1.17),
    claviR=V(-.07, .01, 2.03), armR=V(-.37, .01, 2.00), elbowR=V(-.57, .09, 1.60), wristR=V(-.69, -.05, 1.20), handR=V(-.72, -.11, 1.08),
    legL=V(.135, .03, 1.36), kneeL=V(.205, -.08, .75), ankleL=V(.245, .07, .13), toeL=V(.275, -.11, .045), toeendL=V(.295, -.24, .04),
    legR=V(-.135, .03, 1.36), kneeR=V(-.205, -.08, .75), ankleR=V(-.245, .07, .13), toeR=V(-.275, -.11, .045), toeendR=V(-.295, -.24, .04),
)
unit = lambda v: v / np.linalg.norm(v)


def hand_frame(s):
    """columns: x across the knuckles towards the thumb, y back of the hand, z along the fingers"""
    z = unit(J['hand' + s] - J['wrist' + s])
    y = V(1 if s == 'L' else -1, .15, .25)
    y = unit(y - y.dot(z) * z)
    x = np.cross(y, z)
    if x[1] > 0:
        x = -x                      # thumb points forward on both hands
    return np.stack([x, y, z], 1)


# finger: knuckle position in the hand frame, segment lengths, radius
FING = dict(index=(V(.040, .006, .115), (.058, .044, .046), .0135), mid=(V(.013, .010, .122), (.064, .048, .048), .014),
            ring=(V(-.014, .008, .118), (.058, .045, .046), .0135), pinky=(V(-.040, .002, .106), (.046, .036, .040), .012),
            thumb=(V(.050, -.012, .035), (.050, .044, .044), .015))
HS = 1.18                               # gauntlets are oversized
FING = {k: (p * HS, [l * HS * 1.05 for l in ls], r * HS) for k, (p, ls, r) in FING.items()}


def finger(name, s):
    """joint positions in world space, relaxed curl"""
    p, ls, r = FING[name]
    R, o = hand_frame(s), J['wrist' + s]
    pts, a = [p], .18
    for l in ls:
        d = V(0, -np.sin(a), np.cos(a)) if name != 'thumb' else unit(V(.62 - a * .5, -.45 - a * .3, .62))
        pts.append(pts[-1] + l * d)
        a += .32
    return [o + R @ q for q in pts], r


def rot(ax, deg):
    a, c = np.radians(deg), 'xyz'.index(ax)
    R = np.eye(3)
    i, j = (c + 1) % 3, (c + 2) % 3
    R[i, i] = R[j, j] = np.cos(a)
    R[j, i] = np.sin(a)
    R[i, j] = -R[j, i]
    return R


HEAD_R = rot('y', 5) @ rot('x', 13)      # chin down, slight tilt to his low shoulder
HEAD_O = V(0, -.215, 2.395)
# weapon frame: z along the blade, -x is the cutting edge, origin at the grip
