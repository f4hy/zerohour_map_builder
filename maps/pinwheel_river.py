"""Pinwheel River - 4v4, 4800 x 4000, south (1-4) against north (5-8).

An S-shaped river splits the map. It bends toward each team on its left and
away on its right, so everyone's right flank is forward and left flank is back.
Five ways across: two dry edge lanes, two fords, and the central island.
Everything is placed for the south team and rotated 180 degrees for the north.

usage: python maps/pinwheel_river.py [OUT_DIR]
"""
import math
import sys

import numpy as np
from scipy import ndimage

from zhmap import build

W, H, CX, CY = 4800, 4000, 2400, 2000
PLAIN, WATER_Z = 72, 26                       # height steps (x0.625), world units
TEX = ["DirtType1", "SandMediumType2", "GrassMediumType30", "GrassMediumType8", "GrassMediumType34",
       "DirtMediumType5", "CliffMediumType18"]
BED, SHORE, GRASS, DARK, DRY, PATH, CLIFF = range(7)

STARTS = [(620, 560), (1840, 520), (3040, 640), (4220, 1080)]
DOCKS = [((230, 260), 45), ((2140, 160), 90), ((3340, 270), 90), ((4600, 790), 180),      # main
         ((640, 1230), 90), ((2420, 960), 90), ((4500, 1690), 180),                       # second
         ((2220, 1850), 45)]                                                              # island
PILES = [(1500, 180), (1560, 160), (2820, 260), (2760, 280), (3300, 1000), (3360, 1010)]
OIL = [(300, 1480), (2680, 1180), (3370, 1400)]
GUNS = (3170, 1390)
BUNKERS = [((1080, 1290), 90), ((3390, 1960), 90)]
RIDGES = [(1700, 1130, 330, 100, 8), (1235, 330, 75, 230, -6), (3690, 480, 85, 270, 8), (3990, 1700, 60, 140, 25)]
MESA = (3270, 1400, 290, 170, 0)              # drivable high ground, ramps south and west
FORDS = (-1130, 1130)


def river_y(x):
    return CY + 380 * np.sin(2 * np.pi * (x - CX) / W)


def ellipse(X, Y, cx, cy, rx, ry, deg):
    """Approximate signed distance outside an ellipse."""
    a = math.radians(deg)
    u, v = (X - cx) * math.cos(a) + (Y - cy) * math.sin(a), -(X - cx) * math.sin(a) + (Y - cy) * math.cos(a)
    r = np.hypot(u / rx, v / ry)
    return (r - 1) * min(rx, ry)


def step(d, width):
    """1 inside (d < 0) falling to 0 over `width`."""
    t = np.clip(1 - d / width, 0, 1)
    return t * t * (3 - 2 * t)


def both(f, X, Y):
    """A feature and its rotated twin."""
    return np.maximum(f(X, Y), f(W - X, H - Y))


def fields(X, Y):
    """Distances that describe the river, on any set of points."""
    slope = 380 * 2 * np.pi / W * np.cos(2 * np.pi * (X - CX) / W)
    mid = np.abs(Y - river_y(X)) / np.sqrt(1 + slope ** 2)
    c = np.hypot(X - CX, Y - CY)
    side = np.where(X > CX, 1, -1)              # river stops short of the map edges, with round ends
    end = CX + side * 1830
    mid = np.where(np.abs(X - CX) > 1830, np.hypot(X - end, Y - river_y(end)), mid)
    channel = np.minimum(np.abs(c - 520) - 105, np.where(c < 520, 999, mid - 140))
    ford = np.min([np.abs(X - CX - f) for f in FORDS], axis=0) - 150
    # causeways to the island, turned off the straight north-south line
    a = math.radians(70)
    across = np.abs(-(X - CX) * math.sin(a) + (Y - CY) * math.cos(a)) - 130
    ford = np.where(c < 900, np.where(np.abs((X - CX) * math.cos(a) + (Y - CY) * math.sin(a)) > 250, across, 999), ford)
    return channel, ford


def warp(m, X, Y, amount=30):
    """Wobble coordinates so shapes look natural; odd, so symmetry is kept."""
    rng = np.random.default_rng(3)
    out = []
    for A in (X, Y):
        n = ndimage.gaussian_filter(rng.standard_normal(X.shape), 8, mode="wrap")
        n = n - n[::-1, ::-1]
        out.append(A + amount * n / n.std())
    return out


def terrain(m):
    X, Y = np.broadcast_arrays(*build.grid(m))
    X, Y = X.astype(float), Y.astype(float)
    WX, WY = warp(m, X, Y)
    rng = np.random.default_rng(7)
    def noise(sigma):
        n = ndimage.gaussian_filter(rng.standard_normal(X.shape), sigma, mode="wrap")
        n = n + n[::-1, ::-1]
        return n / n.std()
    rough, broad = noise(2.2), noise(14)
    quiet = np.ones(X.shape)                  # flat building ground around bases and docks
    for (x, y), r in [(s, 430) for s in STARTS] + [(d, 150) for d, _ in DOCKS] + [(o, 110) for o in OIL]:
        quiet = np.minimum(quiet, 1 - both(lambda a, b: step(np.hypot(a - x, b - y) - r, 200), X, Y))
    z = PLAIN + broad * 2.2 * quiet
    channel, ford = fields(WX, WY)
    wet = step(channel, 32) * (1 - step(ford, 70))
    z = z + (16 - z) * wet
    # fords: a shallow dip that stays above the water
    z = z + (47 - z) * step(channel, 190) * step(ford, 70) * (wet < .5)
    def ridge(a, b):
        return np.max([step(ellipse(a, b, *r) + 8, 34) for r in RIDGES], axis=0)
    r = both(ridge, WX, WY)
    z = z + r * (78 + 7 * rough)
    def mesa(a, b):
        cx, cy, rx, ry, _ = MESA
        top = step(ellipse(a, b, *MESA), 18)
        south = np.where(np.abs(a - cx) < 85, np.clip((b - (cy - ry - 190)) / 220, 0, 1) * (b < cy), 0)
        west = np.where(np.abs(b - cy) < 75, np.clip((a - (cx - rx - 190)) / 220, 0, 1) * (a < cx), 0)
        return np.max([top, south, west], axis=0)
    z = z + 42 * both(mesa, X, Y)
    # raise the unplayable border into hills
    out = np.maximum.reduce([-X, X - W, -Y, Y - H, np.zeros_like(X)])
    z = z + np.clip(out - 20, 0, 200) * .35 + (out > 40) * rough * 5
    z = np.clip(np.rint(z), 0, 255).astype("u1")
    m.height = np.where(np.arange(z.size).reshape(z.shape) < z.size // 2 + 1, z, z[::-1, ::-1]).astype("u1")
    m.pack_cliffs()

    # textures, per cell
    X, Y = np.broadcast_arrays(*build.grid(m, cells=True))
    WX, WY = warp(m, X.astype(float), Y.astype(float))
    channel, ford = fields(WX, WY)
    cls = np.full(X.shape, GRASS)
    patch = noise(6)
    patch[:-1, :-1] = (patch[:-1, :-1] + patch[:-1, :-1][::-1, ::-1]) / 2
    cls[patch > 1.0] = DARK
    cls[patch < -1.05] = DRY
    road = np.zeros(X.shape, bool)
    for a, b in ROADS:
        for p, q in ((a, b), ((W - a[0], H - a[1]), (W - b[0], H - b[1]))):
            t = np.clip(((WX - p[0]) * (q[0] - p[0]) + (WY - p[1]) * (q[1] - p[1])) / math.dist(p, q) ** 2, 0, 1)
            road |= np.hypot(WX - p[0] - t * (q[0] - p[0]), WY - p[1] - t * (q[1] - p[1])) < 34 + 7 * patch
    cls[road] = PATH
    cls[(channel < 75) | ((ford < 40) & (channel < 170))] = SHORE
    cls[(channel < 5) & (ford > 40)] = BED
    for x, y in [d for d, _ in DOCKS] + OIL + [GUNS]:
        cls[both(lambda a, b: (np.hypot(a - x, b - y) < 85 + 9 * patch) * 1., X, Y) > 0] = PATH
    steep = ndimage.binary_dilation(m.cliff_mask()) & (channel > 60)
    steep |= both(ridge, WX, WY) > .5
    cls[steep] = CLIFF
    build.paint(m, cls)


ROADS = [((620, 560), (1270, 980)), ((1270, 980), (1270, 1700)), ((1840, 520), (2420, 960)), ((3040, 640), (2420, 960)),
         ((2420, 960), (2230, 1540)), ((2230, 1540), (2400, 2000)), ((620, 560), (200, 1100)), ((200, 1100), (200, 2000)),
         ((4220, 1080), (3530, 2000)), ((3530, 2000), (3530, 2420)), ((4220, 1080), (4620, 1500)), ((4620, 1500), (4620, 2000)),
         ((3040, 640), (3270, 1100)), ((1840, 520), (1270, 980)), ((3040, 640), (4220, 1080))]


def twin(m, name, x, y, deg=0.0, owner="team"):
    a = math.radians(deg)
    build.add(m, name, x, y, a, owner)
    build.add(m, name, W - x, H - y, a + math.pi, owner)


def objects(m):
    civ = "teamPlyrCivilian"
    for i, (x, y) in enumerate(STARTS, 1):
        build.waypoint(m, f"Player_{i}_Start", x, y)
    for i, (x, y) in enumerate(STARTS, 5):
        build.waypoint(m, f"Player_{i}_Start", W - x, H - y)
    for (x, y), a in DOCKS: twin(m, "SupplyDock", x, y, a, civ)
    for x, y in PILES: twin(m, "SupplyPileSmall", x, y, 0, civ)
    for x, y in OIL: twin(m, "TechOilDerrick", x, y, 0, civ)
    twin(m, "TechOilDerrick", 2130, 2130, 0, civ)
    twin(m, "TechArtilleryPlatform", *GUNS, 90, civ)
    build.add(m, "TechOilRefinery", CX, CY, 0, civ)
    for (x, y), a in BUNKERS: twin(m, "CivilianBunker01", x, y, a, civ)

    # trees and rocks: keep clear of bases, resources, roads, water and slopes
    rng = np.random.default_rng(11)
    cliff = ndimage.binary_dilation(m.cliff_mask(), iterations=2)
    first = np.array([t.first for t in m.tex])
    cls = np.searchsorted(first, m.tile >> 2, "right") - 1
    keep = [(s, 400) for s in STARTS] + [(d, 170) for d, _ in DOCKS] + [(o, 120) for o in OIL + PILES] + [(GUNS, 330), ((CX, CY), 480)]
    keep += [(b, 90) for b, _ in BUNKERS]
    keep += [((W - x, H - y), r) for (x, y), r in keep]
    trees = ["TreeOak1", "TreeOakFall1", "TreeOakFall2", "TreeOakFall4", "TreeDogwood3", "TreeDogwood5", "Bush11"]
    placed = []
    def free(x, y, gap):
        r, c = int(y // 10) + m.border, int(x // 10) + m.border
        return (30 < x < W - 30 and 30 < y < H - 30 and not cliff[r, c] and cls[r, c] in (GRASS, DARK, DRY)
                and all(math.dist((x, y), p) > d for p, d in keep) and all(math.dist((x, y), p) > gap for p in placed))
    for _ in range(150):
        gx, gy = rng.uniform(0, W), rng.uniform(0, H)
        for _ in range(9):
            x, y = gx + rng.normal(0, 85), gy + rng.normal(0, 85)
            if free(x, y, 34):
                placed += [(x, y), (W - x, H - y)]
                twin(m, trees[rng.integers(len(trees))], x, y, rng.uniform(0, 360))
    for x, y, rx, ry, deg in RIDGES:
        for t in np.linspace(0, 360, 14, endpoint=False):
            a, d = math.radians(t + rng.uniform(-9, 9)), math.radians(deg)
            u, v = (rx + 62) * math.cos(a), (ry + 62) * math.sin(a)
            px, py = x + u * math.cos(d) - v * math.sin(d), y + u * math.sin(d) + v * math.cos(d)
            if free(px, py, 40):
                placed += [(px, py), (W - px, H - py)]
                twin(m, ["Rocks2", "Rocks3", "Rocks5", "Rocks7"][rng.integers(4)], px, py, rng.uniform(0, 360))
    for x, y, s in [(1270, 1640, "Amb_WaterLakeLapping"), (2050, 1600, "Amb_WaterLakeLapping"), (1700, 800, "Amb_TemperateForestBirds"),
                    (3700, 800, "Amb_TemperateForestTrees"), (900, 900, "Amb_TemperateMeadowBirds")]:
        twin(m, s, x, y)


def ai(m):
    """Approach paths and base areas for computer players."""
    west, east = [(1270, 1500), (1270, 1750), (1270, 2100)], [(3530, 2000), (3530, 2450), (3530, 2750)]
    edge_w, edge_e = [(200, 1200), (200, 1800), (200, 2500)], [(4620, 1500), (4620, 2100), (4620, 2700)]
    mid = [(2300, 1200), (2230, 1540), (2400, 2150)]
    routes = {1: (west, edge_w, mid), 2: (mid, west, east), 3: (mid, east, west), 4: (east, edge_e, mid)}
    rot = lambda ps: [(W - x, H - y) for x, y in ps]
    for p, rs in routes.items():
        for label, r in zip(("Center", "Flank", "Backdoor"), rs):
            build.path(m, f"{label}{p}", r)
            build.path(m, f"{label}{p + 4}", rot(r))
    for i, (x, y) in enumerate(STARTS, 1):
        for name, r in (("InnerPerimeter", 330), ("OuterPerimeter", 520)):
            x0, x1, y0, y1 = max(x - r, 10), min(x + r, W - 10), max(y - r, 10), min(y + r, H - 10)
            q = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            build.area(m, f"{name}{i}", q)
            build.area(m, f"{name}{i + 4}", rot(q))
    build.area(m, "CombatZone", [(10, 1100), (W - 10, 1100), (W - 10, 2900), (10, 2900)])
    build.area(m, "River", [(380, 1300), (4420, 1300), (4420, 2700), (380, 2700)], water_z=WATER_Z)


def make():
    m = build.new_map(W // 10, H // 10, 30, TEX)
    terrain(m)
    objects(m)
    ai(m)
    return m


if __name__ == "__main__":
    print(build.export(make(), sys.argv[1] if len(sys.argv) > 1 else "out", "Pinwheel River"))
