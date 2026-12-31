"""Frostbite Shelf - 4v4, 4400 x 4400, south-west (1-4) against north-east (5-8).

Snow. Low money, tight. Both teams live on high shelves either side of a frozen
valley that runs corner to corner. Each shelf has only three ramps down, staggered
so they do not face each other. Two docks and the ice lake lie in the valley.
"""
import numpy as np

from zhmap.design import Canvas, box, ellipse, segment, step

NAME = "[zulu] Frostbite Shelf"
S = 4400
ICE, FLOOR, SNOW, DEEP, TRACK, CLIFF = range(6)
TEX = ["SnowType2", "SnowType7b", "SnowType5", "SnowType6", "DirtSnowType1", "CliffMediumType17bsnowy"]
LOW, HIGH, EDGE = 48, 112, 480
RAMPS = (-1550, -120, 1000)                       # position along the valley, for the south-west shelf


def at(t, s):
    """World point from distance along the valley (t) and across it (s)."""
    return S / 2 + (s + t) / 2 ** .5, S / 2 + (s - t) / 2 ** .5


def ts(X, Y):
    return (X - Y) / 2 ** .5, (X + Y - S) / 2 ** .5


DOCKS = [(170, 3230), (200, 1180), (1180, 200), (3230, 170), at(1250, 0)]
OIL = [(760, 760), at(430, -680), at(-1950, 40), at(170, 0)]
CRATES = at(-620, -230)                           # valley floor, below our middle ramp


def make():
    c = Canvas(S, S, TEX, sym=2, seed=5, time=2, snow=True)
    c.starts = [(430, 2800), (520, 1550), (1550, 520), (2800, 430)]
    quiet = c.quiet([(p,) for p in DOCKS + OIL + [CRATES]] + [(OIL[1], 330)])
    wx, wy = c.warp(26)
    rough, broad = c.noise(2.2), c.noise(13)
    t, s = ts(wx, wy)
    z = LOW + (HIGH - LOW) * step(EDGE - np.abs(s), 22) + broad * 2 * quiet
    def ridge(x, y):
        a, b = ts(x, y)
        return step(ellipse(a, b, 620, -190, 85, 215) + 8, 34)
    z += c.all(ridge, wx, wy) * (62 + 6 * rough)
    def spur(x, y):                               # splits the two corner bases
        return step(segment(x, y, (330, 330), (560, 560)) - 45, 30)
    z += c.all(spur, wx, wy) * (50 + 6 * rough)
    for k in range(2):
        a, b = ts(*c.turn(wx, wy, k))             # warped, so ramps are not ruler-straight
        for r in RAMPS:
            p = np.clip((-b - 140) / 420, 0, 1)
            flare = 95 + 45 * np.abs(2 * p - 1) ** 2      # wider at the top and the foot
            w = step(np.abs(a - r) - flare, 28) * step(np.abs(b + 370) - 250, 60)
            z += (LOW + (HIGH - LOW) * p - z) * w
    c.set_height(z, border=.25, rough=rough * 4)

    t, s = ts(wx + 5, wy + 5)
    patch = c.noise(6)
    cls = np.where(np.abs(s) < EDGE - 10, FLOOR, SNOW)
    cls[(patch > .9) & (np.abs(s) > EDGE)] = DEEP
    cls[(patch > 1.1) & (np.abs(s) < EDGE - 40)] = SNOW
    cls[np.hypot(t * .8, s) < 300 + 20 * patch] = ICE
    for k in range(2):
        x, y = c.turn(c.CX, c.CY, k)
        a, b = ts(x, y)
        for r in RAMPS:
            u, v = c.turn(wx + 5, wy + 5, k)
            u, v = ts(u, v)                       # worn track that frays out at both ends
            cls[(ellipse(u, v, r, -390, 80, 400) < 18 * patch) & (patch > -1.6)] = TRACK
        for p in DOCKS + OIL[:3]:
            cls[np.hypot(x - p[0], y - p[1]) < 85 + 9 * patch] = TRACK
    steep = c.m.cliff_mask()
    cls[steep | np.roll(steep, 1, 0) | np.roll(steep, 1, 1)] = CLIFF
    c.set_textures(cls)

    c.add_starts()
    for (x, y), d in zip(DOCKS, (90, 0, 90, 0, 45)): c.place("SupplyDock", x, y, d)
    c.crates(*CRATES, 5)
    for p in OIL: c.place("TechOilDerrick", *p)
    c.place("TechReinforcementPad", S / 2, S / 2, 45)
    for r in RAMPS:                               # bunkers overlook every ramp
        c.place("CivilianBunker01", *at(r + 150, -570), 45)
    x, y = OIL[1]                                 # hamlet round the forward oil derrick
    c.village((x - 330, y - 330, x + 300, y + 300), ["Chalet", "Chalet", "BarnShed"], 7, lambda *_: c.rng.uniform(0, 360), 45, [(x, y, 75)])
    trees = ["TreePine5snow", "TreePineSnow", "TreeSpruceSnow", "TreePine5snow2"]
    off_ramp = lambda x, y: all(not (abs(a - r) < 170 and -760 < b < 0) for k in (0, 1) for a, b in [ts(*c.turn(x, y, k))] for r in RAMPS)
    c.scatter(trees, 150, 10, on=TEX[1:4], ok=off_ramp)
    c.scatter(["RockClusterMediumSnow01", "RockClusterSmallSnow01", "RockClusterLargeSnow01"], 26, 2, on=TEX[1:4], ok=off_ramp)
    for t0, n in ((-900, "Amb_WinterNatureWind"), (600, "Amb_WinterNatureWindCold"), (1700, "Amb_WinterNatureCrows")): c.place(n, *at(t0, -300))
    c.ai()
    return c.m
