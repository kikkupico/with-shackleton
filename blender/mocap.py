"""Motion capture (CMU Graphics Lab, mocap.cs.cmu.edu; BVH port by Bruce Hahne,
free for any use). Reads BVH, resamples to the film's 24 fps, and turns it into
metres with Z up and +Y ahead."""
import math
import numpy as np

UNIT = .0564                                                     # BVH units to metres
C = np.array([[-1, 0, 0], [0, 0, 1], [0, 1, 0]], float)          # x-left y-up z-ahead -> x-right y-ahead z-up


def euler(order, a):
    """Rotation matrices from per-frame angles (n, 3) in degrees, in channel order."""
    a = np.radians(a); R = np.broadcast_to(np.eye(3), (len(a), 3, 3))
    for k, ax in enumerate(order):
        c, s = np.cos(a[:, k]), np.sin(a[:, k]); M = np.zeros((len(a), 3, 3)); i, j = {"X": (1, 2), "Y": (2, 0), "Z": (0, 1)}[ax]; q = 3 - i - j
        M[:, q, q] = 1; M[:, i, i] = c; M[:, j, j] = c; M[:, i, j] = -s; M[:, j, i] = s; R = R @ M
    return R


class Clip:
    """names, parent, offset (j, 3); per frame: root position P (n, 3), local rotations R (n, j, 3, 3)."""
    def __init__(self, path=None, fps=24):
        if path is None: return
        L = open(path).read().split("MOTION"); names, parent, off, chans, stack, skip = [], [], [], [], [], False
        for w in (l.split() for l in L[0].splitlines()):
            if not w: continue
            if w[0] in ("ROOT", "JOINT"): names.append(w[1]); parent.append(stack[-1] if stack else -1); cur = len(names) - 1
            elif w[0] == "End": skip = True
            elif w[0] == "{": stack.append(-9 if skip else cur)
            elif w[0] == "}":
                if stack.pop() == -9: skip = False
            elif w[0] == "OFFSET" and not skip: off.append([float(v) for v in w[1:]])
            elif w[0] == "CHANNELS": chans.append(w[2:])
        rows = L[1].strip().splitlines(); dt = float(rows[1].split()[-1]); D = np.array([r.split() for r in rows[2:]], float)[1:]      # first frame is a T-pose
        step = 1 / fps / dt; idx = np.arange(0, len(D) - 1, step).round().astype(int); k = 0; R = []
        for n, ch in enumerate(chans):
            if len(ch) == 6: P = D[idx][:, k:k + 3]; k += 3; ch = ch[3:]
            R.append(euler([c[0] for c in ch], D[idx][:, k:k + 3])); k += 3
        self.names, self.parent, self.fps = names, parent, fps; self.offset = np.array(off) @ C.T * UNIT; self.P = P @ C.T * UNIT; self.R = C @ np.stack(R, 1) @ C.T

    def fk(self, P=None, R=None):
        """World joint positions (n, j, 3) and rotations (n, j, 3, 3)."""
        P = self.P if P is None else P; R = self.R if R is None else R; X, G = np.empty(R.shape[:2] + (3,)), np.empty(R.shape)
        for j, p in enumerate(self.parent):
            if p < 0: X[:, j], G[:, j] = P, R[:, j]
            else: X[:, j] = X[:, p] + (G[:, p] @ self.offset[j]); G[:, j] = G[:, p] @ R[:, j]
        return X, G


# ---- one skeleton for everybody, and cutting clips together ------------------
def quat(R):
    """(..., 3, 3) -> (..., 4), w first."""
    m = R.reshape(-1, 3, 3); t = np.stack([1 + m[:, 0, 0] + m[:, 1, 1] + m[:, 2, 2], 1 + m[:, 0, 0] - m[:, 1, 1] - m[:, 2, 2], 1 - m[:, 0, 0] + m[:, 1, 1] - m[:, 2, 2], 1 - m[:, 0, 0] - m[:, 1, 1] + m[:, 2, 2]], 1); k = t.argmax(1); q = np.empty((len(m), 4))
    a, b, c = m[:, 2, 1], m[:, 0, 2], m[:, 1, 0]; A, B, D = m[:, 1, 2], m[:, 2, 0], m[:, 0, 1]
    rows = [np.stack(v, 1) for v in ((t[:, 0], a - A, b - B, c - D), (a - A, t[:, 1], D + c, B + b), (b - B, D + c, t[:, 2], A + a), (c - D, B + b, A + a, t[:, 3]))]
    for i in range(4): q[k == i] = rows[i][k == i]
    return (q / np.linalg.norm(q, axis=1)[:, None]).reshape(R.shape[:-2] + (4,))


def matrix(q):
    w, x, y, z = np.moveaxis(q / np.linalg.norm(q, axis=-1)[..., None], -1, 0)
    return np.stack([np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], -1), np.stack([2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], -1), np.stack([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1)], -2)


def blend(A, B, k):
    """Between two rotations (k broadcast over joints)."""
    a, b = quat(A), quat(B); b = np.where((a * b).sum(-1, keepdims=True) < 0, -b, b); k = np.asarray(k); k = k.reshape(k.shape + (1,) * (a.ndim - k.ndim)); return matrix(a * (1 - k) + b * k)


def turn(a):
    a = np.asarray(a, float); c, s, o = np.cos(a), np.sin(a), np.zeros_like(a); return np.stack([np.stack([c, -s, o], -1), np.stack([s, c, o], -1), np.stack([o, o, o + 1], -1)], -2)


def heading(R0): return np.unwrap(np.arctan2(-R0[:, 0, 1], R0[:, 1, 1]))


def smoothstep(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def gauss(v, s):
    n = int(3 * s) + 1; k = np.exp(-.5 * (np.arange(-n, n + 1) / s) ** 2); k /= k.sum(); v = np.asarray(v, float); w = v.reshape(len(v), -1)
    return np.stack([np.convolve(np.pad(c, n, "edge"), k, "valid") for c in w.T], 1).reshape(v.shape)


FOLDER = __file__.rsplit("/", 2)[0] + "/data/mocap/"
BONES = Clip(FOLDER + "142_05.bvh"); LEG = lambda c: sum(np.linalg.norm(c.offset[c.names.index(n)]) for n in ("LeftLeg", "LeftFoot"))
J = {n: i for i, n in enumerate(BONES.names)}; BONES.offset = BONES.offset * (.83 / LEG(BONES)); BONES.offset[[J["Spine"], J["Spine1"]]] *= 1.16   # a man of about 1.74 m


def cut(name, a, b, mirror=False, rest=""):
    """Seconds a..b of a clip on the common skeleton -> (P, R). rest: "Left" or
    "Right" (after mirroring) hangs that arm down, as in a man standing idle."""
    c = Clip(FOLDER + name + ".bvh"); s = slice(int(a * 24), int(b * 24)); P, R = c.P[s] * (LEG(BONES) / LEG(c)), c.R[s].copy()
    if mirror:
        F = np.diag([-1., 1, 1]); swap = [J[n.replace("Left", "@").replace("Right", "Left").replace("@", "Right") if "Left" in n or "Right" in n else {"LHipJoint": "RHipJoint", "RHipJoint": "LHipJoint", "LThumb": "RThumb", "RThumb": "LThumb"}.get(n, n)] for n in BONES.names]; R = F @ R[:, swap] @ F; P = P * [-1, 1, 1]
    if rest:
        idle = cut("91_13", 0, 2.6)[1]; i = np.arange(len(R)) % (2 * len(idle) - 2); i = np.minimum(i, 2 * len(idle) - 2 - i); arm = [J[n] for n in J if n.startswith(rest) and any(w in n for w in ("Arm", "Hand", "Finger", "Shoulder"))]; R[:, arm] = idle[i][:, arm]
    return P, R


def splice(cuts, over=14):
    """Cross-fade clips, each picking up where and how the last one stood."""
    P, R = cut(*cuts[0])
    for c in cuts[1:]:
        p, r = cut(*c); w = min(over, len(p) // 3); h = heading(R[-w:, 0])[0] - heading(r[:, 0])[0]; T = turn(h); r[:, 0] = T @ r[:, 0]; z = p[:, 2:].copy(); p = (p - p[0]) @ T.T + P[-w]; p[:, 2:] = z
        k = np.linspace(0, 1, w); k = k * k * (3 - 2 * k); P = np.concatenate([P[:-w], P[-w:] * (1 - k[:, None]) + p[:w] * k[:, None], p[w:]]); R = np.concatenate([R[:-w], blend(R[-w:], r[:w], k), r[w:]])
    return P, R


def settle(P, R, walk):
    """Start at the origin going +Y with the soles on the ground. walk: keep the
    path and straighten it; otherwise cancel slow turning, so he faces his mark."""
    if walk:
        if walk == "facing": h = gauss(heading(R[:, 0]), 14); k = smoothstep(.12, .03, np.linalg.norm(gauss(np.gradient(P[:, :2], axis=0) * 24, 8), axis=1)); aim = math.atan2(-(P[-1] - P[0])[0], (P[-1] - P[0])[1]); R = R.copy(); R[:, 0] = turn(-(h - aim) * gauss(k, 8)) @ R[:, 0]      # walks, then stands square
        d = P[-1] - P[0]; h = math.atan2(-d[0], d[1]); P = (P - P[0] * [1, 1, 0]) @ turn(-h).T; R = R.copy(); R[:, 0] = turn(-h) @ R[:, 0]
    else:
        h = gauss(heading(R[:, 0]), 20); R = R.copy(); R[:, 0] = turn(-h) @ R[:, 0]; P = P - P[0] * [1, 1, 0]; P[:, :2] *= .5
    q = quat(R); sg = np.cumprod(np.where((q[1:] * q[:-1]).sum(-1) < 0, -1, 1), 0); q[1:] *= sg[..., None]; wrist = [J[n] for n in J if "Hand" in n or "Finger" in n or "Thumb" in n]
    fine, slow = gauss(q, .7), gauss(q, 2.5); fine[:, wrist] = slow[:, wrist]; R = matrix(fine)          # capture jitter, worst at the wrists
    for j in (J["LeftToeBase"], J["RightToeBase"]):              # some captures lose a toe marker and the foot curls up
        bend = np.degrees(np.arccos(np.clip((np.trace(R[:, j], axis1=1, axis2=2) - 1) / 2, -1, 1))); R[:, j] = blend(np.broadcast_to(np.eye(3), R[:, j].shape), R[:, j], gauss(np.minimum(1, 30 / np.maximum(bend, 1)), 2))
    X, G = BONES.fk(P, R); hip = X[:, J["RightUpLeg"]] - X[:, J["LeftUpLeg"]]; gap = ((X[:, J["RightLeg"]] - X[:, J["LeftLeg"]]) * hip).sum(1) / np.linalg.norm(hip, axis=1); part = gauss(np.clip(.14 - gap, 0, .1), 5) / .8
    for s, k in (("Left", 1), ("Right", -1)): R[:, J[s + "UpLeg"]] = euler("Y", np.degrees(k * part)[:, None]) @ R[:, J[s + "UpLeg"]]; R[:, J[s + "Foot"]] = R[:, J[s + "Foot"]] @ euler("Y", np.degrees(-k * part)[:, None])      # bulky trousers keep the knees apart
    X, G = BONES.fk(P, R); low = np.minimum.reduce([X[:, J[s + "Foot"], 2] - .085 for s in ("Left", "Right")] + [X[:, J[s + "ToeBase"], 2] - .035 for s in ("Left", "Right")]); P = P.copy(); P[:, 2] -= gauss(low, 2.5)
    return P, R


def bind():
    """The pose the clothes are cut in: arms low, legs almost straight down."""
    R = np.broadcast_to(np.eye(3), (1, len(J), 3, 3)).copy(); ry = lambda a: np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
    for s, k in (("Left", -1), ("Right", 1)): R[0, J[s + "Arm"]] = ry(k * .95); R[0, J[s + "UpLeg"]] = ry(k * .26); R[0, J[s + "Foot"]] = ry(-k * .26)
    P = np.array([[0, 0, 1.0]]); X, _ = BONES.fk(P, R); P[0, 2] -= X[0, J["LeftFoot"], 2] - .085; return P, R


# ---- posing by where the hands and feet are ----------------------------------
def rot(ax, a): return euler(ax, np.degrees(np.atleast_1d(np.asarray(a, float)))[:, None])


def frame_of(d, n):
    """Orthonormal frame with first axis along d and third near n."""
    d = d / np.linalg.norm(d, axis=-1, keepdims=True); m = np.cross(n, d); m = m / np.linalg.norm(m, axis=-1, keepdims=True); return np.stack([d, m, np.cross(d, m)], -1)


def limb(G, X, up, low, end, target, pole, bend0):
    """Two-bone reach: turn joints `up` and `low` so that `end` lands on target,
    the middle joint pushed towards `pole` (a direction)."""
    o1, o2 = BONES.offset[low], BONES.offset[end]; a, b = np.linalg.norm(o1), np.linalg.norm(o2); S = X[:, up]; v = target - S; L = np.linalg.norm(v, axis=1); over = np.minimum(1, (a + b) * .995 / L); v = v * over[:, None]; L = L * over; d = v / L[:, None]
    c = (a * a + L * L - b * b) / (2 * L); h = np.sqrt(np.maximum(a * a - c * c, 0)); p = pole - (pole * d).sum(1, keepdims=True) * d; p /= np.linalg.norm(p, axis=1)[:, None]; M_ = S + d * c[:, None] + p * h[:, None]; n = np.cross(M_ - S, S + v - M_)
    for j, vec, off in ((up, M_ - S, o1), (low, S + v - M_, o2)): z = np.cross(off, np.array(bend0, float)); G[:, j] = frame_of(vec, n) @ np.swapaxes(frame_of(off[None], z[None]), -1, -2)
    X[:, low] = M_; X[:, end] = S + v


def reach(P, R, hands=None, feet=None, elbows=None, knees=None, soles=None):
    """Pull hands and feet of a posed body to world targets. Each argument is
    {"Left": (n, 3), "Right": ...}; poles default to elbows out and down, knees up.
    soles: pitch of the feet in radians (n,), toes up positive."""
    R = R.copy(); X, G = BONES.fk(P, R); n = len(P); full = lambda v: np.broadcast_to(np.asarray(v, float), (n, 3)); par = BONES.parent
    for s, k in (("Left", -1), ("Right", 1)):
        if hands and s in hands:
            u, l, e = J[s + "Arm"], J[s + "ForeArm"], J[s + "Hand"]; limb(G, X, u, l, e, full(hands[s]), full(elbows[s] if elbows else (k * .7, -.25, -.8)), (0, 1, 0)); R[:, u] = np.swapaxes(G[:, par[u]], -1, -2) @ G[:, u]; R[:, l] = np.swapaxes(G[:, u], -1, -2) @ G[:, l]
            for j in range(e, e + 4): R[:, j] = np.eye(3)
        if feet and s in feet:
            u, l, e = J[s + "UpLeg"], J[s + "Leg"], J[s + "Foot"]; limb(G, X, u, l, e, full(feet[s]), full(knees[s] if knees else (k * .15, .35, 1)), (0, -1, 0)); R[:, u] = np.swapaxes(G[:, par[u]], -1, -2) @ G[:, u]; R[:, l] = np.swapaxes(G[:, u], -1, -2) @ G[:, l]
            F = rot("X", np.zeros(n) if soles is None else soles) @ rot("Z", np.full(n, -k * .12)); R[:, e] = np.swapaxes(G[:, l], -1, -2) @ F; R[:, J[s + "ToeBase"]] = np.eye(3)
    return R


def still(n):
    """n frames of a real man standing idle: small shifts and breaths to build on."""
    P, R = settle(*splice([("91_13", 0, 2.6), ("142_05", 0, 1.9), ("91_13", 0, 2.5, True), ("142_15", 0, 1.9), ("91_13", 0, 2.6), ("142_05", 0, 1.9, True), ("91_13", 0, 2.5)]), False); i = np.arange(n) % (2 * len(P) - 2); i = np.minimum(i, 2 * len(P) - 2 - i); return P[i], R[i]
