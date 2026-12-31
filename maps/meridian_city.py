"""Meridian City - 4v4, 5600 x 3400, west (1-4) against east (5-8).

Urban. Plenty of money but little room: a concrete canal cuts the city in
half and only three wide bridges cross it, with a hospital on the middle one. Every
city block has a dock, oil or crates among its buildings.
"""
import numpy as np

from zhmap import build
from zhmap.design import Canvas, box, ellipse, step

NAME = "[zulu] Meridian City"
W, H = 5600, 3400
BED, GRASS, PARK, PAVE, DIRT, PLAZA, ASPHALT, WALL = range(8)
TEX = ["DirtType2", "GrassMediumType30", "GrassMediumType33", "ConcreteMediumType1", "DirtMediumType5", "CobblestoneType1",
       "AsphaltType1", "ConcreteType3"]
AVENUES, CROSS, STREETS = (620, 1700, 2780), (1160, 2240), (1960, 2520)
BRIDGES = (180, 260, 180)                         # half width of each crossing
DOCKS = [(170, 500), (170, 2900), (1120, 330), (1120, 3070),              # main
         (200, 1400), (200, 2000), (1500, 1390), (1500, 2010),            # second
         (2240, 1420), (2240, 1980)]                                      # downtown
OIL = [(800, 1540), (1740, 1160), (2240, 330), (2240, 3070)]
CRATES = [(2240, 900), (2240, 2500)]
MOUNDS = [(900, 1130, 60, 110, 25), (900, 2270, 60, 110, -25)]


def make():
    c = Canvas(W, H, TEX, sym=2, seed=33, time=2)
    c.starts = [(480, 900), (480, 2500), (1400, 760), (1400, 2640)]
    city = lambda x, y: box(x, y, 1900, -999, W - 1900, H + 999)
    quiet = np.minimum(c.quiet([(p,) for p in DOCKS + OIL]), 1 - step(city(c.X, c.Y), 200))
    wx, wy = c.warp(20)
    rough, broad = c.noise(2.2), c.noise(12)
    z = 64 + broad * 2 * quiet
    mound = lambda x, y: np.max([step(ellipse(x, y, *r) + 8, 30) for r in MOUNDS], axis=0)
    z += c.all(mound, wx, wy) * (60 + 8 * rough)
    crossing = np.min([np.abs(c.Y - y) - w for y, w in zip(AVENUES, BRIDGES)], axis=0)
    canal = np.maximum(np.abs(c.X - W / 2) - 115, -crossing)
    z += (18 - z) * step(canal, 16)
    c.set_height(z, border=0)

    patch = c.noise(5)
    cls = np.where(patch > .6, PARK, GRASS)
    x, y = c.CX, c.CY
    cls[city(x, y) < 0] = PAVE
    d_av = np.min([np.abs(y - a) for a in AVENUES], axis=0)
    d_st = np.min([np.abs(np.minimum(x, W - x) - a) for a in STREETS], axis=0)
    d_cr = np.min([np.abs(y - a) for a in CROSS], axis=0)
    cls[(d_av < 65) & (x > 850) & (x < W - 850)] = PAVE
    for k in range(2):
        u, v = c.turn(x, y, k)
        # paved base districts, joined to the avenues
        for lot in ((280, 560, 1760, 960), (280, 2440, 1760, 2840), (640, 1500, 1900, 1900), (60, 1280, 360, 2120)):
            cls[(box(u, v, *lot) < 0) & (patch < 1.2)] = PAVE
        cls[(np.abs(u - 480) < 40) & (v > 560) & (v < H - 560)] = PAVE
        for p in c.starts: cls[box(u, v, p[0] - 130, p[1] - 130, p[0] + 130, p[1] + 130) < 0] = PAVE
        for p in DOCKS[:8] + OIL: cls[box(u, v, p[0] - 90, p[1] - 90, p[0] + 90, p[1] + 90) < 0] = PAVE
        for p in DOCKS[8:] + CRATES: cls[box(u, v, p[0] - 130, p[1] - 130, p[0] + 130, p[1] + 130) < 0] = PLAZA
    cls[((d_av < 36) & (x > 880) & (x < W - 880)) | ((d_st < 32) & (y > 588) & (y < H - 588))
        | ((d_cr < 32) & (d_st < 999) & (((x > 1930) & (x < 2550)) | ((x < W - 1930) & (x > W - 2550))))] = ASPHALT
    gap = np.min([np.abs(y - a) - w for a, w in zip(AVENUES, BRIDGES)], axis=0)
    cls[(np.abs(x - W / 2) < 165) & (gap > -40)] = WALL
    cls[(np.abs(x - W / 2) < 105) & (gap > 10)] = BED
    cls[box(x, y, W / 2 - 170, H / 2 - 200, W / 2 + 170, H / 2 + 200) < 0] = PLAZA
    cls[(c.all(mound, wx + 5, wy + 5) > .3)] = DIRT
    c.set_textures(cls)
    build.area(c.m, "Canal", [(W / 2 - 130, -200), (W / 2 + 130, -200), (W / 2 + 130, H + 200), (W / 2 - 130, H + 200)], water_z=24)

    c.add_starts()
    for i, p in enumerate(DOCKS): c.place("SupplyDock", *p, 90 if i in (2, 3) else 0)
    for p in CRATES: c.crates(*p, 4)
    c.place("TechHospital", W / 2, H / 2)
    for p in OIL: c.place("TechOilDerrick", *p)
    c.place("TechReinforcementPad", 1080, 1900)
    r = "TwoLaneDarkDotted"
    c.road(r, [(900, 620), (1960, 620), (2520, 620), (W - 2520, 620), (W - 1960, 620), (W - 900, 620)])
    c.road(r, [(900, 1700), (1960, 1700), (2520, 1700), (2620, 1700)])
    for s in STREETS: c.road(r, [(s, a) for a in (620, 1160, 1700, 2240, 2780)])
    for a in CROSS: c.road(r, [(1960, a), (2520, a)])
    tall = ["CivilianHighrise01", "CivilianHighrise02", "StanHotel01", "StanApartment02", "IndustrialBuilding02", "GermanTownHall"]
    low = ["ConvienceStore", "GermanTownHouse1", "GermanTownHouse2", "GermanPub02", "StanApartment02", "WaterfrontWherehouse01"]
    avoid = [(*p, 105) for p in DOCKS[8:] + CRATES] + [(*p, 75) for p in OIL[2:]]
    # mostly along the streets but never quite straight, some at odd angles
    lean = lambda *_: c.rng.integers(4) * 90 + (c.rng.uniform(25, 65) if c.rng.random() < .3 else c.rng.normal(0, 11))
    for y0, y1, kinds in ((60, 555, low + tall), (690, 1105, tall), (1215, 1635, tall + low), (1765, 2185, tall + low), (2295, 2715, tall), (2845, 3340, low + tall)):
        c.village((2010, y0, 2475, y1), kinds, 13, lean, 48, avoid)
    for y0, y1 in ((830, 1420), (1980, 2570)):
        c.village((2560, y0, 2680, y1), ["WaterfrontWherehouse01", "WaterfrontWherehouse02"], 4, lambda *_: c.rng.normal(0, 9), 70)
    # parked at the kerb, clear of the road
    cars = ["CarSedan01", "CarCompact", "CarSUV01", "CarTaxiCab01", "CarLuxury01"]
    for i, (x0, y0, d) in enumerate(((1200, 568, 176), (1650, 566, 2), (2210, 567, 181), (1310, 1648, 183), (2300, 1646, 0),
                                     (1909, 900, 92), (1908, 2050, 268), (1500, 2728, 178), (1590, 2726, 184), (2250, 2728, 1))):
        c.place(cars[i % len(cars)], x0, y0, d, "team")
    for a in AVENUES:
        for x0 in range(1100, 2700, 200): c.place("StreetLight03", x0, a + 52, 270, "team")
    c.scatter(["TreeOak1", "TreeDogwood3", "TreeDogwood5", "TreeOakFall1"], 90, 6, on=["GrassMediumType30", "GrassMediumType33"])
    c.scatter(["Bush11", "Bush03", "ParkBench"], 24, 4, on=["GrassMediumType33"])
    c.ai()
    return c.m
