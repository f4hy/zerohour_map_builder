"""Lantern Crossing - 4v4, 4200 x 4200, two players in each corner.

Chinese town. All four quarters are identical, turned 90 degrees, because the game
puts teams west v east or north v south at random; both play the same. The town in
the middle holds four docks and four oil derricks among buildings to occupy.
"""
import numpy as np

from zhmap import build
from zhmap.design import Canvas, box, ellipse, segment, step

NAME = "[zulu] Lantern Crossing"
S = 4200
C = S / 2
BED, SHORE, GRASS, LUSH, OLIVE, CROPS, PATH, STONE, CLIFF = range(9)
TEX = ["DirtType1", "SandMediumType2", "GrassMediumType8", "GrassMediumType31", "GrassMediumType30", "CropsType1",
       "DirtMediumType5", "CobblestoneType1", "CliffMediumType11"]
TOWN = (1470, 1470, 2730, 2730)
DOCKS = [(170, 820), (820, 170), (C, 330)]
OIL = [(780, 780), (1690, 1690)]
MARKET = (C - 165, C - 165)                       # contested dock, one per corner of the plaza
RIDGES = [(C, 1010, 330, 85, 4), (1500, 640, 60, 120, 20), (640, 1560, 125, 60, 20)]
POND = (1180, 1180)


def make():
    c = Canvas(S, S, TEX, sym=4, seed=21, time=1)
    c.starts = [(520, 1180), (1180, 520)]
    quiet = c.quiet([(p,) for p in DOCKS + OIL])
    quiet = np.minimum(quiet, 1 - step(box(c.X, c.Y, *TOWN) - 40, 200))
    wx, wy = c.warp(26)
    rough, broad = c.noise(2.2), c.noise(12)
    z = 72 + broad * 2.6 * quiet
    ridge = lambda x, y: np.max([step(ellipse(x, y, *r) + 8, 30) for r in RIDGES], axis=0)
    z += c.all(ridge, wx, wy) * (88 + 10 * rough)
    pond = lambda x, y: step(np.hypot(x - POND[0], y - POND[1]) - 90, 70)
    z += (34 - z) * c.all(pond, wx, wy)
    c.set_height(z, rough=rough * 5)

    patch = c.noise(6)
    cls = np.full(c.X.shape, GRASS)
    cls[patch > .8] = LUSH
    cls[patch < -.9] = OLIVE
    town = box(c.CX, c.CY, *TOWN)
    for k in range(4):
        x, y = c.turn(c.CX, c.CY, k)
        u, v = c.turn(wx + 5, wy + 5, k)
        for f in ((330, 1900, 560, 2140), (900, 1420, 1080, 1640), (1420, 900, 1640, 1080)):   # paddies
            cls[box(x, y, *f) < 0] = CROPS
        for p, q in (((520, 1180), (900, 1000)), ((1180, 520), (900, 1000)), ((900, 1000), (1190, 920)), ((1190, 920), (1480, 1130)), ((1480, 1130), (1700, 1330)), ((1700, 1330), (C, 1470)),
                     ((1180, 520), (C, 520)), ((520, 1180), (420, 1700)), ((420, 1700), (520, C))):
            cls[segment(u, v, p, q) < 30 + 7 * patch] = PATH
        for p in DOCKS + OIL:
            cls[np.hypot(x - p[0], y - p[1]) < 85 + 9 * patch] = PATH
        d = np.hypot(u - POND[0], v - POND[1])
        cls[d < 165] = SHORE
        cls[d < 110] = BED
    cls[town < 0] = PATH
    street = np.minimum(np.abs(c.CX - C), np.abs(c.CY - C)) < 75
    cls[(town < 0) & (street | (town > -45) | (np.hypot(c.CX - C, c.CY - C) < 330))] = STONE
    cls[(c.all(ridge, wx + 5, wy + 5) > .4) | (c.m.cliff_mask() & (town > 0) & (cls != BED) & (cls != SHORE))] = CLIFF
    c.set_textures(cls)
    for k in range(4):
        x, y = c.turn(*POND, k)
        build.area(c.m, f"Pond {k + 1}", [(x - 200, y - 200), (x + 200, y - 200), (x + 200, y + 200), (x - 200, y + 200)], water_z=33)

    c.add_starts()
    for p, d in zip(DOCKS, (0, 90, 90)): c.place("SupplyDock", *p, d)
    c.place("SupplyDock", *MARKET, 45)
    for p in OIL: c.place("TechOilDerrick", *p)
    c.place("TechArtilleryPlatform", C, 680)
    c.place("Fountain1", C, C)
    big = ["AsianBank", "AsianOffice02", "AsianSkyScraper01", "AsiaGovernmentBuilding", "AsianNightClub", "AsianTVStation"]
    shops = ["AsianRetailStore01", "AsianElectricRetail", "AsianHotel01", "AsianOffice01", "ChinaRetail01", "ChinaRetail02",
             "ChinaRetail03", "AsianArcade", "AsiaApartment02", "AsiaTownHall01"]
    plaza = [(C, C, 330), (*OIL[1], 85)]
    c.town_block(1530, 1530, 1760, 1720, big, gap=50, avoid=plaza, jitter=5)
    c.town_block(1530, 1530, 2010, 2010, shops, gap=50, avoid=plaza, jitter=7)
    for x, y, n, d in ((300, 1420, "ChineeseFireworksFactory", 0), (1420, 260, "AsianApartment01", 90), (1080, 960, "ChineeseSpyPost", 45)):
        if c.fits(n, x, y, d): c.place(n, x, y, d)
    for q in (1560, 1700, 1840, 1960):
        for side in (-62, 62): c.place("AsianStreetLight", C + side, q, 0 if side < 0 else 180, "team")
    for n, x, y, d in (("CarAsian1", 2070, 1620, 90), ("CarAsian2", 2130, 1780, 270), ("AsianFruitStand03", 1990, 1830, 20), ("AsianFruitStand02", 1825, 1985, 65)):
        c.place(n, x, y, d, "team")
    c.scatter(["TreeWillow01", "TreeWillow02", "TreeWillow03"], 4, 9, spread=140, gap=50, on=TEX[2:5], centers=[POND])
    c.scatter(["TreeCherryBlossom01", "TreeCherryBlossom02"], 22, 6, on=TEX[2:5])
    c.scatter(["TreeBamboo01", "TreeBamboo02", "TreeBamboo03"], 40, 8, spread=60, gap=26, on=TEX[2:5])
    c.scatter(["RocksG02", "RocksG05", "RocksG07"], 14, 3, on=TEX[2:5])
    for n, x, y in (("Amb_WaterLakeLapping", *POND), ("Amb_TemperateMeadowBirds", 700, 1700)): c.place(n, x, y)
    c.ai()
    return c.m
