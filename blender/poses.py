"""Men whose movement comes from what they are doing: sliding, rowing, standing in
the bows. Hands and feet hold on; the body answers the oar, the slope, the speed.
Each returns (P, R) for build_actors.py at 24 fps, t = 0 at the first frame."""
import math
import numpy as np
import mocap as M
from common import smooth

wob = lambda t, s, r=1.0: (np.sin(t * 1.1 * r + s) + .6 * np.sin(t * 1.93 * r + s * 2.3) + .35 * np.sin(t * 3.7 * r + s * 4.1)) / 1.6
J = M.J


def base(n, hips, tip, spine, head, sway=1.0):
    """A torso: hips position (n, 3) and pitch, spine curl, head pitch (radians,
    negative = forward), with a real man's idle sway underneath."""
    _, I = M.still(n); R = np.broadcast_to(np.eye(3), I.shape).copy(); z = np.zeros(n)
    for j, a in (("Hips", tip), ("Spine", spine * .55), ("Spine1", spine * .45), ("Neck1", head * .4), ("Head", head * .6)):
        q = M.quat(I[:, J[j]]); q = q * np.sign((q * q.mean(0)).sum(-1, keepdims=True)); mean = M.matrix(q.mean(0)); own = np.swapaxes(mean, -1, -2) @ I[:, J[j]] if j != "Hips" else np.broadcast_to(np.eye(3), (n, 3, 3)); R[:, J[j]] = M.rot("X", a + z) @ M.blend(np.broadcast_to(np.eye(3), own.shape), own, np.full(n, sway))
    return hips, R


def twist(R, j, x=0, y=0, z=0): R[:, J[j]] = M.rot("Z", z + np.zeros(len(R))) @ M.rot("Y", y + np.zeros(len(R))) @ M.rot("X", x + np.zeros(len(R))) @ R[:, J[j]]


# ---- the slide ---------------------------------------------------------------
T = np.arange(0, 20, 1 / 96); V = np.zeros_like(T)               # a push at 1.4 s, then gravity against snow drag
for i in range(1, len(T)): V[i] = V[i - 1] + (0 if T[i] < 1.4 else (3.9 - .0042 * V[i - 1] ** 2 - .035 * V[i - 1]) * min(1, .25 + (T[i] - 1.4) / 2)) / 96


SLED = (.70, 0.0, -.66)                                          # how far apart the three sit


def slide(place, n=276):
    """place 0, 1, 2: Shackleton in front, Worsley, Crean."""
    t = np.arange(n) / 24; w = np.interp(t, T, V); g = np.clip(w / 14, 0, 1); push = smooth(.7, 1.3, t) * smooth(2.0, 1.5, t); s = place * 3.1; late = t - .05 * place
    jolt = np.abs(wob(late, 9, 5)) * g; hop = .022 * jolt                # the same bump reaches each man a moment later
    hips = np.stack([.012 * wob(t, s, 4) * g, .06 * push - .015 * g, .185 + hop], 1); hunch = -(.62, .34, .72)[place]
    P, R = base(n, hips, .10 + .16 * push * (place == 0) - .05 * g - .10 * push, hunch - .16 * g - .10 * jolt + .12 * push, (.30, .10, -.38)[place] + .10 * jolt, .8)
    twist(R, "Spine", y=.06 * wob(late, 6, 1.6) * g + .03 * wob(t, s + 4, 2.2) * g); twist(R, "Spine1", z=.05 * wob(t, s + 5, 1.7) * g)
    if place == 0: twist(R, "Head", z=.95 * smooth(.05, .45, t) * smooth(1.25, .85, t)); twist(R, "Spine1", z=.30 * smooth(.05, .45, t) * smooth(1.25, .85, t))      # a last look back at them
    twist(R, "Head", x=.06 * wob(t, s + 6, 4) * g, y=.06 * wob(t, s + 7, 3) * g)
    if place == 0:
        kick = lambda k: np.stack([k * (.135 + .02 * wob(t, k + 2, 3) * g), .82 - .12 * push + .02 * wob(t, k, 4) * g, .10 + .03 * np.abs(wob(t, k + 5, 5)) * g], 1)
        return P, M.reach(P, R, {q: hips + [k * .20, .43, .155] for q, k in (("Left", -1), ("Right", 1))}, {q: kick(k) for q, k in (("Left", -1), ("Right", 1))}, soles=np.full(n, .05))
    ahead = (0, SLED[0], -SLED[2])[place]; grip = lambda k: np.stack([k * .245 + 0 * t, ahead - .125 + .06 * push - .015 * g, .46 + hop + (.03 if k > 0 else -.02)], 1)      # a fistful of smock on either side of the man in front
    return P, M.reach(P, R, {q: grip(k) for q, k in (("Left", -1), ("Right", 1))}, {q: np.stack([k * ((0, .37, .44)[place] + .015 * wob(t, k + s, 3) * g), .74 + 0 * t, .10 + .025 * np.abs(wob(t, k + s, 5)) * g], 1) for q, k in (("Left", -1), ("Right", 1))}, {q: (k * .9, .1, -.4) for q, k in (("Left", -1), ("Right", 1))}, {q: (k * .8, .2, 1) for q, k in (("Left", -1), ("Right", 1))}, np.full(n, .5))


# ---- rowing ------------------------------------------------------------------
def row(k, stop, n=300):
    """k: -1 port oar, 1 starboard. In his own frame, facing +Y (aft)."""
    from boat import Stroke
    S = Stroke(stop); q = [S.oar(i / 24, k) for i in range(n)]; t = np.arange(n) / 24; back, pull, go, ship = (np.array([getattr(o, a) for o in q]) for a in ("back", "pull", "go", "ship")); lean = back * go - .50 * ship
    hold = {s: np.array([o.hands[s] for o in q]) for s in ("Left", "Right")}; hips = np.stack([.01 * wob(t, k + 4, .7), -.030 * pull * go, .20 + .012 * pull * go], 1)
    P, R = base(n, hips, -.02 - .22 * lean, -.10 - .26 * lean + .06 * pull * go, .06 + .26 * lean - .10 * pull * go, 1.0); swing = np.array([o.swing for o in q])
    twist(R, "Spine", z=-k * .08 * swing * go); twist(R, "Spine1", z=-k * .09 * swing * go, y=.03 * wob(t, k + 2, .7))
    look = .9 * smooth(stop + 1.0, stop + 1.7, t) * smooth(stop + 5.5, stop + 4.6, t) if stop else 0 * t; twist(R, "Head", z=k * look + .10 * wob(t, 3 * k, .7)); twist(R, "Spine1", z=k * .25 * look)     # oars in: he watches the rocks go by on his side
    return P, M.reach(P, R, hold, brace(), knees={"Left": (-.75, .35, 1), "Right": (.75, .35, 1)}, soles=np.full(n, .75))


def brace(): return {s: np.array([k * .15, .700, .148]) for s, k in (("Left", -1), ("Right", 1))}      # heels on the deck, soles against the coaming


def sit(k, n=300):
    """Under sail, nothing to do: hunched on the deck facing aft, hands on his knees,
    looking back at the beach and now and then up at the sail."""
    t, p, r = tilt(n, False); hips = np.stack([.012 * wob(t, k + 4, .7), 0 * t, .195 + 0 * t], 1); P, R = base(n, hips, .06 - .2 * p, -.42 + .04 * wob(t, k + 3, .6), .30, 1.0); up = smooth(4.6, 5.4, t + 1.5 * k) * smooth(7.6, 6.8, t + 1.5 * k)
    twist(R, "Spine", y=-.35 * r, z=.05 * wob(t, k + 7, .5)); twist(R, "Head", z=.16 * wob(t, 3 * k + 5, .5) - .55 * k * up, x=.22 * up)
    return P, M.reach(P, R, {q: np.stack([s * .185 + 0 * t, .42 + .008 * wob(t, s, .6), .515 + 0 * t], 1) for q, s in (("Left", -1), ("Right", 1))}, brace(), knees={"Left": (-.30, .35, 1), "Right": (.30, .35, 1)}, soles=np.full(n, .75))


def bow(n=300):
    """Shackleton in the bows: left hand on the forestay, right arm out, this way."""
    t = np.arange(n) / 24; P, R = M.still(n); R = R.copy(); X, _ = M.BONES.fk(P, R); out = np.maximum(smooth(.5, 1.1, t) * smooth(3.1, 2.4, t), smooth(3.7, 4.15, t) * smooth(6.9, 6.0, t)); beat = .05 * np.sin(t * 6.2) * smooth(3.9, 4.3, t) * smooth(5.4, 4.9, t)
    twist(R, "Spine", x=-.06, z=-.12 * out); twist(R, "Spine1", z=-.14 * out); back = smooth(3.2, 3.55, t) * smooth(4.7, 4.3, t); twist(R, "Head", z=.75 * back - .12 * out * (1 - back)); X, _ = M.BONES.fk(P, R)
    rest = X[:, J["RightHand"]] + [.085, .02, .02]; point = X[:, J["RightArm"]] + np.stack([.30 + 0 * t, .36 + 0 * t, .04 + beat], 1); k = out[:, None]; arc = rest * (1 - k) + point * k + np.array([.10, .06, 0]) * (4 * k * (1 - k))
    feet = {s: np.broadcast_to(X[:, J[s + "Foot"]].mean(0) + [q * .05, q * .06, 0], (n, 3)) for s, q in (("Left", 1 * -1), ("Right", 1))}
    return P + [0, 0, -.02], M.reach(P + [0, 0, -.02], R, {"Left": np.broadcast_to([-.33, .42, 1.12], (n, 3)), "Right": arc}, feet, knees={"Left": (-.1, 1, 0), "Right": (.1, 1, 0)}, soles=np.zeros(n))


# ---- the Caird's cockpit and foredeck ----------------------------------------
def ice_ride():
    """The sea and the boat's motion in the ice scene, shared by the men and the shot."""
    import ocean, boat
    sea = ocean.Ocean(seed=23, height=5.4, peak=78, white=.022, swell=(.30, 190, .45)); return sea, boat.Ride(sea, lambda t: (0, -.25 * t), 12, heavy=1.0, sink=.14)


def tilt(n, iced):
    """Pitch and roll at each frame, and a moment later: a man answers late."""
    t = np.arange(n) / 24
    if not iced: return t, .05 * wob(t, 2, 1.1), .06 * wob(t, 5, .9)
    r = ice_ride()[1]; return t, np.interp(t - .16, r.T, r.pitch), np.interp(t - .16, r.T, r.roll)


def cockpit(iced=False, back=False, n=300):
    """Shackleton standing in the cockpit, both hands on the coaming, knees giving."""
    t, p, r = tilt(n, iced); P, I = M.still(n); give = .035 + .10 * np.clip(np.abs(p) + .7 * np.abs(r), 0, .5) + .012 * wob(t, 3, 1.3); hips = np.stack([np.clip(.03 * wob(t, 1, .7) - .22 * r, -.09, .05), .02 * wob(t, 2, .8) + .16 * p, P[:, 2] - give], 1)
    _, R = base(n, hips, -.10 - .45 * p, -.16 - .35 * p - .6 * give, .14 + .1 * wob(t, 8, .7), 1.0); twist(R, "Hips", y=-.45 * r); twist(R, "Spine", y=-.35 * r + .03 * wob(t, 6)); twist(R, "Head", y=-.25 * r, z=.16 * wob(t, 7, .6))
    if back: k = smooth(1.0, 1.9, t) * smooth(6.5, 5.5, t); twist(R, "Spine1", z=.50 * k); twist(R, "Head", z=.85 * k)      # one long look at the beach
    feet = {"Left": np.array([-.13, .02, .085]), "Right": np.array([.14, -.06, .085])}
    return hips, M.reach(hips, R, {"Left": np.array([-.28, .375, 1.115]), "Right": np.array([.285, .10, 1.115])}, feet, {"Left": (-.8, -.5, -.5), "Right": (.8, -.5, -.5)}, {"Left": (-.1, 1, 0), "Right": (.1, 1, 0)}, np.zeros(n))


def helm(n=300, off=False):
    """At the tiller on the stern deck, working it against the sea. off: the farewell; he looks to
    starboard while the boat comes alongside, then back over his left shoulder at the beach."""
    t, p, r = tilt(n, False); push = .055 * wob(t, 9, .9); hips = np.stack([.012 * wob(t, 4, .7), 0 * t, .20 + 0 * t], 1); P, R = base(n, hips, -.02 - .2 * p, -.30 + .05 * wob(t, 3, .8), .18, 1.0)
    twist(R, "Spine", y=-.3 * r, z=-1.2 * push); twist(R, "Spine1", z=-1.6 * push); twist(R, "Head", z=.22 * wob(t, 5, .5) + 2 * push)
    if off: aside, back = smooth(12.4, 11.2, t), smooth(12.6, 14.2, t); twist(R, "Spine", z=.40 * back); twist(R, "Spine1", z=.55 * back - .15 * aside); twist(R, "Head", z=.62 * back - .65 * aside)
    return P, M.reach(P, R, {"Left": np.stack([-.10 + push, .40 + 0 * t, .385 + 0 * t], 1), "Right": np.stack([.16 + push, .36 + 0 * t, .405 + 0 * t], 1)}, {"Left": np.array([-.15, .47, -.185]), "Right": np.array([.13, .48, -.185])}, soles=np.full(n, .1))


DRAWS = [3.0, 10.5, 19.0, 26.5, 35.5, 42.0]                      # when he puts the cigarette to his lips


def smoke(t):
    """(hand at his lips, how hard he draws), 0..1."""
    t = np.asarray(t, float); return sum(smooth(a - .9, a, t) * smooth(a + 2.3, a + 1.4, t) for a in DRAWS), sum(smooth(a + .1, a + .5, t) * smooth(a + 1.5, a + 1.0, t) for a in DRAWS)


def beside(n=1080):
    """The first night: Shackleton hunched close on the helmsman's right, his left arm behind the
    helmsman's back, a cigarette in his right hand. He looks out for ice, away from you, and up at the
    stars; you never see more than the edge of his face."""
    t, p, r = tilt(n, False); on = lambda a, b, c, d: smooth(a, b, t) * smooth(d, c, t); up = on(5.5, 6.8, 8.6, 9.6) + on(38.0, 39.2, 41.0, 41.6); lip = smoke(t)[0]
    hips = np.stack([.010 * wob(t, 4, .6), 0 * t, .20 + 0 * t], 1); P, R = base(n, hips, -.02 - .2 * p, -.40 + .04 * wob(t, 3, .6) + .07 * up, .22 + .42 * up - .04 * lip, 1.0)
    twist(R, "Spine", y=-.3 * r - .07); twist(R, "Spine1", z=-.16); twist(R, "Head", z=-.60 + .16 * wob(t, 5, .35) + .12 * up); lips = mouth(P, R); q = lip[:, None]; arc = 4 * q * (1 - q)
    rest = np.stack([.17 + 0 * t, .40 + .006 * wob(t, 1, .6), .47 + 0 * t], 1); right = rest * (1 - q) + (lips + [.050, .085, -.070]) * q + np.array([.04, .06, 0]) * arc
    return P, M.reach(P, R, {"Left": np.stack([-.44 + 0 * t, -.20 + 0 * t, .40 + .008 * wob(t, 2, .5)], 1), "Right": M.gauss(right, 2.0)}, {"Left": np.array([-.13, .47, -.185]), "Right": np.array([.15, .48, -.185])}, {"Left": (-.4, -.9, .1), "Right": (.7, -.2, -.8)}, soles=np.full(n, .1))


def wave_helm(t, hit=12.0):
    """How far Shackleton hauls the steering lines across, as the wave comes and hits."""
    s = np.maximum(t - (hit - .30), 0); duck = smooth(10.7, 11.4, t) * smooth(hit + 2.4, hit + .9, t); slam = (s > 0) * np.exp(-s / .7) * (1 - np.exp(-s / .06)); return .055 * wob(t, 9, .9) * (1 - .6 * duck) + .10 * slam * np.sin(5 * s)


def helm_wave(n=408, hit=12.0):
    """Shackleton at the tiller, midnight, 5 May: a line of clear sky astern, he calls it
    out to the others; looks again; "For God's sake, hold on!"; and the sea falls on him."""
    t = np.arange(n) / 24; _, p, r = tilt(n, False); on = lambda a, b, c, d: smooth(a, b, t) * smooth(d, c, t)
    glance, stare, call, shout = on(2.2, 2.9, 4.2, 4.8), on(6.9, 7.35, 9.2, 9.6), on(4.7, 5.2, 6.2, 6.9), on(9.5, 9.9, 10.7, 11.1); back = np.maximum(glance, stare); duck = on(10.7, 11.4, hit + .9, hit + 2.4); s = np.maximum(t - (hit - .30), 0); slam = (s > 0) * np.exp(-s / .7) * (1 - np.exp(-s / .06)); spent = smooth(hit + 1.4, hit + 2.6, t)
    push = .055 * wob(t, 9, .9) * (1 - .6 * duck) + .10 * slam * np.sin(5 * s); hips = np.stack([.012 * wob(t, 4, .7) + .06 * slam * np.sin(6 * s), .04 * duck + .10 * slam, .20 + .035 * stare - .02 * duck], 1)
    P, R = base(n, hips, -.02 - .2 * p - .10 * duck - .22 * slam + .05 * stare, -.30 + .05 * wob(t, 3, .8) + .16 * stare - .16 * shout - .42 * duck - .35 * slam - .12 * spent, .18 - .12 * back + .14 * call + .22 * shout - .34 * duck - .15 * slam, 1.0)
    twist(R, "Spine", y=-.3 * r, z=-1.2 * push - .34 * back); twist(R, "Spine1", z=-1.6 * push - .46 * back + .05 * shout); twist(R, "Head", z=.22 * wob(t, 5, .5) * (1 - back) + 2 * push - 1.0 * back - .12 * call, x=.05 * spent * np.sin(5.2 * t))
    return P, M.reach(P, R, {"Left": np.stack([-.10 + push, .40 + .04 * duck, .385 + 0 * t], 1), "Right": np.stack([.16 + push, .36 + .04 * duck, .405 + 0 * t], 1)}, {"Left": np.array([-.15, .47, -.185]), "Right": np.array([.13, .48, -.185])}, soles=np.full(n, .1))


BLOWS = [-1.2, .9, 2.4, 3.8, 6.1, 7.5, 8.8, 10.9, 12.6]          # the long gaps: hanging on while she rolls


def swing(t):
    """0 with the blade in the ice, 1 at the top of the swing; and seconds to the next blow."""
    i = int(np.clip(np.searchsorted(BLOWS, t, "right") - 1, 0, len(BLOWS) - 2)); a, b = BLOWS[i], BLOWS[i + 1]; left = b - t; rest = smooth(.12, .30, t - a)
    return float(.25 * rest + .75 * smooth(1.15, .30, left)) * (1 - max(0, 1 - left / .17) ** 1.6), left


def hatchet(t):
    """Where the haft is held, and its angle, in Crean's own frame."""
    k = swing(t)[0]; return -.62 + 2.35 * k, np.array([.04 + .13 * k, .47 - .09 * k, .40 + .62 * k]), k


def axe(n=288):
    """Crean on his knees, both hands on the hatchet, thrown about by the sea."""
    t, p, r = tilt(n, True); q = [hatchet(x) for x in t]; a, H, k = (np.array(v) for v in zip(*q)); d = np.stack([0 * a, np.cos(a), np.sin(a)], 1); hips = np.stack([.03 * wob(t, 4) - .10 * r, -.02 + .05 * (1 - k), .43 - .03 * (1 - k)], 1)
    _, R = base(n, hips, -.22 - .20 * (1 - k) + .04 * k - .3 * p, -.24 - .30 * (1 - k) + .18 * k - .3 * p, -.10 + .16 * k, .8); twist(R, "Hips", y=-.3 * r); twist(R, "Spine", y=-.4 * r); twist(R, "Spine1", z=.05 * wob(t, 5)); twist(R, "Head", z=.08 * wob(t, 6), y=-.2 * r)
    return hips, M.reach(hips, R, {"Left": H + d * -.13 - [.02, 0, 0], "Right": H + d * .10 + [.02, 0, 0]}, {"Left": np.array([-.18, -.24, .09]), "Right": np.array([.18, -.21, .09])}, {"Left": (-1, -.1, -.5), "Right": (1, -.1, -.5)}, {"Left": (-.12, .83, -.55), "Right": (.12, .83, -.55)}, np.full(n, -2.5))


# ---- the landing -------------------------------------------------------------
SWELL = 5.6                                                      # seconds between swells in the cove
surge = lambda t: np.sin(2 * math.pi * np.asarray(t) / SWELL)    # +1 as a swell carries the boat up the beach, -1 as it drags her out


def mouth(P, R):
    X, G = M.BONES.fk(P, R); return X[:, J["Head"]] + (G[:, J["Head"]] @ np.array([0, .165, .045]))


def drink(place, n=600):
    """On his knees at the stream. 0: Shackleton, scooping it up in both hands, again and
    again, then looking round for the others. 1: Crean, face down to the water, long
    draughts; he sits back, gets his breath, wipes his mouth and goes down once more."""
    t = np.arange(n) / 24; on = lambda a, b, c, d: smooth(a, b, t) * smooth(d, c, t); z = 0 * t; knees = {"Left": (-.16, .83, -.55), "Right": (.16, .83, -.55)}; feet = {"Left": np.array([-.15, -.30, .09]), "Right": np.array([.15, -.27, .09])}
    if place == 0:
        beat = np.array([.2, 3.1, 5.7, 8.6, 11.9, 18.6, 21.5]); down = sum(on(a, a + .75, a + 1.0, a + 1.75) for a in beat); up = sum(on(a + 1.05, a + 1.8, a + 2.3, a + 2.8) for a in beat); up = np.minimum(up, 1); look = on(14.6, 15.6, 17.3, 18.3); down = np.minimum(down, 1)
        hips = np.stack([.015 * wob(t, 3, .7), -.05 - .05 * (1 - down) + .03 * down, .455 + .01 * down], 1); P, R = base(n, hips, -.42 - .62 * down + .16 * look, -.42 - .40 * down + .20 * look + .03 * wob(t, 4, .9), .10 + .10 * down + .34 * up + .22 * look, 1.0)
        twist(R, "Spine1", z=.30 * look); twist(R, "Head", z=.70 * look + .05 * wob(t, 8, .7)); lips = mouth(P, R); hold = {}
        for s, k in (("Left", -1), ("Right", 1)):
            rest = np.stack([k * .15 + z, .36 + z, .47 + z], 1); water = np.stack([k * .055 + z, .66 + z, .02 + z], 1); sip = lips + [k * .045, .055, -.105]; a, b = down[:, None], up[:, None]; q = rest * (1 - np.maximum(a, b)) + (water * a + sip * b) / np.maximum(a + b, 1e-6) * np.maximum(a, b); hold[s] = M.gauss(q, 2.2)
        return P, M.reach(P, R, hold, feet, {"Left": (-.9, -.2, -.5), "Right": (.9, -.2, -.5)}, knees, np.full(n, -2.5))
    low = np.maximum(on(-2, -1, 6.6, 8.2), on(15.2, 16.8, 26, 27)); wipe = on(9.6, 10.3, 11.0, 11.8); breath = .05 * np.sin(2 * math.pi * t / 1.9) * on(7.6, 8.4, 13.5, 15.0); gulp = .02 * np.sin(2 * math.pi * t / .95) * low
    hips = np.stack([.012 * wob(t, 5, .7), -.13 + .13 * low, .435 + .035 * low], 1); P, R = base(n, hips, -.20 - 1.42 * low + .5 * breath, -.34 - .42 * low + breath, .06 + .62 * low + gulp + .20 * on(8.0, 8.9, 13.0, 14.6), 1.0); look = on(11.6, 12.5, 13.8, 14.8)
    twist(R, "Head", z=-.65 * look + .05 * wob(t, 9, .6)); lips = mouth(P, R); hold = {}
    for s, k in (("Left", -1), ("Right", 1)):
        rest = np.stack([k * .17 + z, .30 + z, .44 + z], 1); ground = np.stack([k * .29 + z, .50 + .02 * k + z, .13 + z], 1); w = low[:, None]; q = rest * (1 - w) + ground * w + np.array([0, .03, .08]) * (4 * w * (1 - w))
        if k > 0: v = wipe[:, None]; q = q * (1 - v) + (lips + np.stack([.09 - .12 * smooth(10.2, 11.0, t), .06 + z, -.03 + z], 1)) * v
        hold[s] = M.gauss(q, 2.0)
    return P, M.reach(P, R, hold, feet, {"Left": (-1, -.2, .1), "Right": (1, -.2, .1)}, knees, np.full(n, -2.5))


def haul(n=600):
    """McCarthy on the bow rope, facing the boat: he gives as she comes in and lies back on
    it as the backwash takes her, treading for a hold on the stones."""
    t = np.arange(n) / 24; pull = .5 - .5 * surge(t - .25); hard = pull ** 1.6; P, _ = M.still(n); hips = np.stack([.03 * wob(t, 2, .7), -.05 - .30 * hard, P[:, 2] - .07 - .13 * hard], 1)
    _, R = base(n, hips, .02 + .30 * hard, -.20 - .10 * hard + .03 * wob(t, 3, 1), .10 - .12 * hard, 1.0); twist(R, "Spine", z=.16); twist(R, "Spine1", z=.14 + .05 * wob(t, 6, .8)); look = smooth(8.4, 9.2, t) * smooth(11.6, 10.6, t); twist(R, "Head", z=-.25 + .95 * look + .06 * wob(t, 5, .6))      # over his shoulder at the men drinking
    hands = {"Left": np.stack([-.03 + .02 * wob(t, 1, 1.2), .46 - .10 * hard, .98 - .05 * hard], 1), "Right": np.stack([.05 + .02 * wob(t, 1, 1.2), .26 - .14 * hard, .95 - .05 * hard], 1)}
    return hips, M.reach(hips, R, hands, {"Left": np.array([-.16, .24, .085]), "Right": np.array([.17, -.20, .085])}, {"Left": (-.8, -.2, -.7), "Right": (.8, -.5, -.5)}, {"Left": (-.12, 1, .1), "Right": (.2, 1, .1)}, np.zeros(n))


SEAT = .36                                                       # height of the boulder Vincent sits on


def slump(n=600):
    """Vincent, done for: sitting on a boulder, forearms on his thighs, head hanging. Once
    he lifts his head towards the water, and lets it fall."""
    t = np.arange(n) / 24; up = smooth(6.8, 8.6, t) * smooth(13.2, 11.0, t); br = .035 * np.sin(2 * math.pi * t / 3.1); hips = np.stack([.015 * wob(t, 6, .4), 0 * t, SEAT + .195 + 0 * t], 1)
    P, R = base(n, hips, -.16 + .06 * up, -.72 + .24 * up + br, -.42 + .62 * up + .03 * wob(t, 2, .5), 1.0); twist(R, "Spine1", y=.07 + .03 * wob(t, 3, .4), z=-.10 * up); twist(R, "Head", z=.08 - .45 * up)
    return P, M.reach(P, R, {"Left": np.stack([-.07 + 0 * t, .50 + .01 * wob(t, 1, .4), .50 + .03 * up], 1), "Right": np.stack([.09 + 0 * t, .47 + .01 * wob(t, 4, .4), .47 + .03 * up], 1)}, {"Left": np.array([-.20, .46, .085]), "Right": np.array([.23, .38, .085])}, {"Left": (-1, -.1, -.2), "Right": (1, -.1, -.2)}, {"Left": (-.30, .5, 1), "Right": (.35, .5, 1)}, np.zeros(n))


HOISTING = (3.5, 9.5)                                            # when the sail goes up, in his own time


def hoist(n=600):
    """At the foot of the mast, facing it: up goes the lug, hand over hand on the halyard; then he
    holds the fall and looks back over his left shoulder at the beach."""
    t = np.arange(n) / 24; a, b = HOISTING; on = smooth(a - .3, a + .3, t) * smooth(b + .5, b, t); beat = 2 * math.pi * (t - a) / 1.25; P, _ = M.still(n); hands = {}; low = 0
    for s, k, ph in (("Left", -1, 0.0), ("Right", 1, math.pi)):
        c = ((beat + ph) / (2 * math.pi)) % 1; down = smooth(.0, .58, c); up = smooth(.58, 1.0, c); z = 1.72 - .74 * down + .74 * up; out = .07 * np.sin(math.pi * np.clip((c - .58) / .42, 0, 1)); low = low + (1 - np.abs(2 * down - 1)) * (c < .58)
        rest = np.array([k * .02, .33, 1.16 + .11 * k]); hands[s] = rest + (np.stack([k * (.02 + out), .33 - .05 * down * (c < .58) + 0 * t, z], 1) - rest) * on[:, None]
    hips = np.stack([.012 * wob(t, 2, .6), -.03 - .05 * low * on, P[:, 2] - .035 - .06 * low * on], 1); look = smooth(b + .9, b + 2.0, t) * (1 - .6 * smooth(19, 20.5, t))
    _, R = base(n, hips, -.03 - .07 * low * on, -.06 - .10 * low * on + .02 * wob(t, 3, .7), .30 * on - .02, 1.0); twist(R, "Spine", z=.10 * look); twist(R, "Spine1", z=.18 * look + .05 * np.sin(beat) * on); twist(R, "Head", z=.95 * look + .06 * wob(t, 5, .5))
    return hips, M.reach(hips, R, hands, {"Left": np.array([-.15, .10, .085]), "Right": np.array([.17, -.10, .085])}, {"Left": (-.9, -.2, -.5), "Right": (.9, -.2, -.5)}, {"Left": (-.12, 1, .1), "Right": (.2, 1, .1)}, np.zeros(n))


def hail(cuts, high=.95):
    """Recorded waving carried up to a full stretch overhead, as in Hurley's farewell
    (references/photos/2-farewell.jpg): the timing and sway are the real man's."""
    P, R = M.settle(*M.splice(cuts), False); X, _ = M.BONES.fk(P, R); J = M.J; hands, poles, ups = {}, {}, {}
    for s, k in (("Left", -1), ("Right", 1)):                    # the shoulder goes up with the arm
        ups[s] = M.gauss(smooth(-.30, .02, X[:, J[s + "Hand"], 2] - X[:, J["Neck1"], 2]), 2.5); j = J[s + "Shoulder"]; R[:, j] = R[:, j] @ M.rot("Y", -k * .32 * ups[s])
    X, _ = M.BONES.fk(P, R)
    for s, k in (("Left", -1), ("Right", 1)):
        a, e, h = X[:, J[s + "Arm"]], X[:, J[s + "ForeArm"]], X[:, J[s + "Hand"]]; v = h - a; long = sum(np.linalg.norm(M.BONES.offset[J[s + n]]) for n in ("ForeArm", "Hand"))
        up = ups[s][:, None]; full = np.linalg.norm(v, axis=1)[:, None] / long
        aim = np.stack([v[:, 0] * .95 - k * .10, v[:, 1] * .5 + .03, np.maximum(v[:, 2], 0) * .8 + .50], 1); aim /= np.linalg.norm(aim, axis=1)[:, None]
        hands[s] = M.gauss(a + v * (1 - up) + aim * long * (high - .16 * (1 - np.clip(full, .5, 1))) * up, .8)
        poles[s] = M.gauss(e - a - v * ((e - a) * v).sum(1, keepdims=True) / (v * v).sum(1, keepdims=True), 1.5) + [k * .06, .03, 0]
    return P, M.reach(P, R, hands, None, poles)


# ---- under the canvas ----------------------------------------------------------
TURN_ = 1.40; MESS = .60                                                       # from each man's hips to the stove between them
POT = (.225, .425, .130)                                         # the pot: bottom and rim above the boxes they sit on, radius
mess_at = lambda place: ((-MESS if place == 0 else MESS, -.15), (-math.pi / 2 if place == 0 else math.pi / 2))     # in the boat: Crean to port, Worsley to starboard


def mess(place, n=600):
    """Cooking hoosh: backs against the boat's sides, the Primus jammed between their feet.
    0: Crean stirs, stops, stares, fishes out a fistful of reindeer hair, squeezes it, throws
    it away, stirs again; then drinks. 1: Worsley steadies the pot, watches that, and drinks."""
    t = np.arange(n) / 24; z = 0 * t; on = lambda a, b, c, d: smooth(a, b, t) * smooth(d, c, t); vec = lambda x, y, q: np.stack([x + z, y + z, q + z], 1); s0 = 4.2 * place + 1; roll = .05 * wob(t, 2, .8)      # both give to the same roll of the boat, one forward as the other goes back
    lean = roll * (1 if place == 0 else -1); hips = np.stack([.012 * wob(t, s0, .6), .010 * wob(t, s0 + 2, .7), .195 + z], 1); drink_ = on(18.2, 19.6, 30, 31) if place == 0 else on(16.4, 17.8, 30, 31); sip = drink_ * (.5 + .5 * np.sin((t - 17) * 1.5 + 2 * place)) ** .7
    stare = on(7.0, 7.4, 9.3, 9.9) * (place == 0); near = on(8.0, 8.5, 12.6, 13.6) * (.45 if place else .2)
    P, R = base(n, hips, -.06 + .4 * lean, -.80 - .5 * lean - .10 * stare - .10 * near + .10 * drink_ + .02 * np.sin(2 * math.pi * t / 3.3 + s0), .22 - .12 * stare + .18 * sip + .04 * wob(t, s0 + 3, .6), 1.0); up = on(10.6, 11.2, 12.6, 13.4) if place else on(13.6, 14.3, 15.8, 16.6)
    twist(R, "Spine1", z=.06 * wob(t, s0 + 5, .5)); twist(R, "Head", x=.34 * up, z=.06 * wob(t, s0 + 6, .5) + (.35 if place == 0 else -.35) * on(14.6, 15.3, 16.2, 17.0)); lips = mouth(P, R); side = 1 if place == 0 else -1
    if place == 0:
        a = 2 * math.pi * (t * .62 + .05 * wob(t, 8, .8)); go = 1 - on(6.6, 7.0, 13.4, 14.0); go = go * smooth(17.6, 17.0, t); stir = np.stack([.035 + .050 * np.cos(a) * go, MESS - .055 + .040 * np.sin(a) * go, .625 + .010 * np.sin(a + 1) * go], 1)
        rim = vec(-.140, MESS - .195, .430); dip = vec(-.03, MESS - .10, .47); fist = np.stack([-.10 + .010 * np.sin(t * 9), MESS - .15 + z, .61 + .012 * np.sin(t * 13)], 1); fling = vec(-.44, .42, .56); left = rim.copy()
        for q, (b0, b1) in ((dip, (7.95, 8.35)), (fist, (8.7, 9.2)), (fling, (11.9, 12.25)), (rim, (12.9, 13.7))): w = smooth(b0, b1, t)[:, None]; left = left * (1 - w) + q * w
        rest = vec(.30, .26, .17); w = smooth(17.0, 17.8, t)[:, None]; right = stir * (1 - w) + rest * w + [.10, -.16, .10] * (4 * w * (1 - w))
    else:
        hold = lambda k: np.stack([k * .158 + .006 * wob(t, 4, 1.1), MESS - .085 + .006 * wob(t, 7, 1.0), .335 + z], 1); left = hold(-1); rest = vec(.30, .26, .17); w = smooth(15.2, 16.0, t)[:, None]; right = hold(1) * (1 - w) + rest * w + [.09, -.06, .03] * (4 * w * (1 - w))
    cup = lips + np.stack([.075 + z, .015 - .01 * sip, -.085 - .055 * (1 - sip)], 1); w = drink_[:, None]; right = right * (1 - w) + cup * w + [.05, -.03, .06] * (4 * w * (1 - w)); w = smooth(19.0, 20.2, t)[:, None]; left = left * (1 - w) + (cup + [-.15, .005, .0]) * w + [-.10, -.10, .06] * (4 * w * (1 - w))
    feet = {q: vec(k * .105, MESS - .245, .095) for q, k in (("Left", -1), ("Right", 1))}
    R = M.reach(P, R, {"Left": M.gauss(left, 1.6), "Right": M.gauss(right, 1.6)}, feet, {"Left": (-.8, -.3, -.5), "Right": (.8, -.3, -.5)}, {"Left": (-.85, .1, 1), "Right": (.85, .1, 1)}, np.full(n, .55))
    if place == 1:                                               # palms along the sides of the pot, not into it
        _, G = M.BONES.fk(P, R)
        for s, k, off in (("Left", -1, smooth(19.5, 20.2, t)), ("Right", 1, smooth(15.6, 16.2, t))): g = G[:, J[s + "ForeArm"]]; R[:, J[s + "Hand"]] = np.swapaxes(g, -1, -2) @ M.rot("Z", -k * TURN_ * (1 - off)) @ g @ R[:, J[s + "Hand"]]
    return P, R


# ---- the lee shore --------------------------------------------------------------
BEAT = 3.1                                                       # seconds to scoop, lift and throw


def bail_beat(t):
    """Where he is in each scoop: (bent down, throwing), never two quite alike."""
    t = np.asarray(t, float); u = (t / BEAT + .07 * wob(t, 3, .5)) % 1; return smooth(0, .26, u) * smooth(.56, .36, u), smooth(.54, .66, u) * smooth(.96, .76, u)


def bail(n=480):
    """Standing in the cockpit facing the lee side, bailing with the hoosh pot: down into the
    water round his shins, up, and out over the coaming, on and on; now and then a look at the cliffs."""
    t = np.arange(n) / 24; z = 0 * t; down, out = bail_beat(t); r = .06 * wob(t, 5, .9); look = smooth(8.6, 9.2, t) * smooth(11.4, 10.6, t); down = down * (1 - look); out = out * (1 - .5 * look)
    hips = np.stack([.03 * wob(t, 1, .8), -.07 - .13 * down + .05 * out + .3 * r, .845 - .20 * down + .02 * out], 1); P, R = base(n, hips, -.14 - .60 * down + .08 * out - .5 * r, -.26 - .42 * down + .16 * out, .16 + .30 * down - .06 * out + .16 * look, 1.0)
    twist(R, "Spine", y=.05 * wob(t, 6, .8)); twist(R, "Spine1", z=.10 * np.sin(2 * math.pi * t / BEAT)); twist(R, "Head", z=-.45 * look + .06 * wob(t, 8, .6)); vec = lambda x, y, q: np.stack([x + z, y + z, q + z], 1); hands = {}
    for s, k in (("Left", -1), ("Right", 1)):
        a, b = down[:, None], out[:, None]; w = np.maximum(a, b); q = vec(k * .135, .33, .93) * (1 - w) + (vec(k * .135, .37, .42) * a + vec(k * .135, .55, 1.30) * b) / np.maximum(a + b, 1e-6) * w; hands[s] = M.gauss(q + np.stack([.01 * wob(t, 2, 1.5), z, .012 * wob(t, 9, 1.4)], 1), 1.6)
    return P, M.reach(P, R, hands, {"Left": np.array([-.19, .05, .085]), "Right": np.array([.20, -.07, .085])}, {"Left": (-.9, -.3, -.4), "Right": (.9, -.3, -.4)}, {"Left": (-.2, 1, 0), "Right": (.25, 1, 0)}, np.zeros(n))


def pump_beat(t):
    """The plunger: 1 drawn right up, 0 pushed home. Short hard strokes, about one a second;
    now and then he stops to get his breath."""
    t = np.asarray(t, float); u = .98 * t + .10 * wob(t, 6, .5); k = .5 - .5 * np.cos(2 * math.pi * (u % 1) ** 1.15); rest = smooth(7.0, 7.4, t) * smooth(8.9, 8.4, t) + smooth(15.6, 16.0, t) * smooth(17.0, 16.6, t); return k * (1 - rest) + .12 * rest, rest


PUMP = (.38, .54, .30)                                            # the plunger's handle in his own frame: how far ahead, how high when pushed home, length of the stroke


def pump(n=480):
    """On his knees in the bilge, working the plunger with both hands while another man (you)
    holds the tube down; in the pauses he looks up at the sea."""
    t = np.arange(n) / 24; z = 0 * t; k, rest = pump_beat(t); r = .06 * wob(t, 4, .9); drive = np.gradient(k, t) / 3.2; hips = np.stack([.02 * wob(t, 2, .8) + .2 * r, -.04 - .015 * k, .47 + .035 * k], 1)
    P, R = base(n, hips, -.30 + .16 * k - .06 * drive + .05 * rest, -.42 + .24 * k - .08 * drive + .10 * rest, .10 - .08 * k + .34 * rest, 1.0); twist(R, "Spine", y=.05 * wob(t, 6, .8) - .5 * r); twist(R, "Spine1", z=.04 * wob(t, 3, 1.1)); twist(R, "Head", z=.06 * wob(t, 8, .7) - .35 * rest, y=-.3 * r)
    hands = {s: M.gauss(np.stack([q * .075 + z, PUMP[0] + z, PUMP[1] + PUMP[2] * k], 1), .8) for s, q in (("Left", -1), ("Right", 1))}
    return P, M.reach(P, R, hands, {"Left": np.array([-.16, -.18, .09]), "Right": np.array([.17, -.15, .09])}, {"Left": (-1, -.15, -.35), "Right": (1, -.15, -.35)}, {"Left": (-.16, .83, -.55), "Right": (.16, .83, -.55)}, np.full(n, -2.5))
