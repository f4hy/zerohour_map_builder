"""Sirocco Basin - 4v4, 4800 x 4400, west (1-4) against east (5-8).

Desert. The richest and most open map: two arcs of bases face each other over
rolling dunes, with only scattered buttes for cover. The villages north and south
of the central oasis hold a dock, oil and crates, so their houses are worth holding.
"""
import numpy as np

from zhmap import build
from zhmap.design import Canvas, ellipse, segment, step

NAME = "[zulu] Sirocco Basin"
W, H = 4800, 4400
BED, SAND, PALE, WAVY, ROCKY, TRACK, DRY, GREEN, CLIFF = range(9)
TEX = ["DirtType1", "SandMediumType5c", "SandMediumType10", "SandType3wavy", "SandMediumType7Rocky", "DirtMediumType10",
       "GrassMediumType32", "GrassMediumType31", "CliffMediumType19"]
DOCKS = [(420, 290), (150, 1230), (150, 3170), (420, 4110),              # main
         (1400, 380), (960, 1440), (960, 2960), (1400, 4020),            # second
         (1750, 1250), (1750, 3150), (1450, 2200), (2530, 1440)]         # field, village
OIL = [(1180, 880), (1180, 3520), (190, 2200), (1980, 1760), (2250, 1200)]
VILLAGE, CRATES = (2400, 1330), (2270, 1430)
BUTTES = [(1330, 1780, 120, 60, 30), (2000, 800, 130, 65, -20), (1320, 2620, 105, 70, 10), (1620, 3620, 130, 60, 15),
          (2120, 2720, 75, 120, 20), (780, 2200, 60, 130, 0)]


def make():
    c = Canvas(W, H, TEX, sym=2, seed=9, time=2)
    c.starts = [(820, 620), (440, 1640), (440, 2760), (820, 3780)]
    quiet = c.quiet([(p,) for p in DOCKS + OIL] + [(VILLAGE, 420)])
    wx, wy = c.warp(30)
    rough, dunes = c.noise(2.2), c.noise(12)
    z = 72 + dunes * 4.5 * quiet
    butte = lambda x, y: np.max([step(ellipse(x, y, *b) + 8, 32) for b in BUTTES], axis=0)
    r = c.all(butte, wx, wy)
    z += r * (74 + 8 * rough)
    pond = np.hypot(wx - W / 2, (wy - H / 2) * 1.25)
    z += (26 - z) * step(pond - 190, 130)
    c.set_height(z, border=.3, rough=rough * 5)

    patch, wide = c.noise(6), c.noise(16)
    cls = np.full(c.X.shape, SAND)
    cls[wide > .7] = PALE
    cls[(wide < -.6) & (patch > -.6)] = WAVY
    cls[patch > 1.5] = ROCKY
    for k in range(2):
        x, y = c.turn(wx + 5, wy + 5, k)
        for p, q in (((820, 620), (1750, 1250)), ((440, 1640), (1450, 2200)), ((440, 2760), (1450, 2200)), ((820, 3780), (1750, 3150)),
                     ((1750, 1250), (2400, 1330)), ((1750, 3150), (2400, 3070)), ((1450, 2200), (2000, 2200))):
            cls[segment(x, y, p, q) < 30 + 7 * patch] = TRACK
        for p in DOCKS + OIL:
            cls[np.hypot(x - 5 - p[0], y - 5 - p[1]) < 85 + 9 * patch] = ROCKY
    cls[pond < 480 + 30 * patch] = DRY
    cls[pond < 385 + 25 * patch] = GREEN
    cls[pond < 215] = BED
    cls[(c.all(butte, wx + 5, wy + 5) > .4) | c.m.cliff_mask()] = CLIFF
    c.set_textures(cls)
    build.area(c.m, "Oasis", [(2050, 1850), (2750, 1850), (2750, 2550), (2050, 2550)], water_z=26)

    c.add_starts()
    for i, p in enumerate(DOCKS): c.place("SupplyDock", *p, 0 if i in (1, 2, 5, 6, 10) else 90)
    c.crates(*CRATES, 6)
    for p in OIL: c.place("TechOilDerrick", *p)
    c.place("TechOilRefinery", 1560, 1640)
    c.place("TechArtilleryPlatform", 1830, 2480)
    houses = ["MogadishuHouse01", "MogadishuHouse02", "MogadishuHouse05", "MogadishuHouse06", "MogadishuShop01",
              "MogadishuHighrise02", "MogadishuDome", "MogadishuHouse16"]
    c.place("MogadishuWell", *VILLAGE)
    x, y = VILLAGE
    inside = lambda u, v: ellipse(u, v, x, y, 470, 350) < 0 and segment(u, v, (1750, 1250), VILLAGE) > 45 and segment(u, v, VILLAGE, (3050, 1250)) > 45
    c.village((x - 470, y - 350, x + 470, y + 350), houses, 26, lambda *_: c.rng.uniform(0, 360), 42,
              [(x, y, 60), (*DOCKS[-1], 100), (*OIL[-1], 80), (*CRATES, 120)], inside)
    for x, y, d in ((1000, 1960, 10), (1030, 2400, -15), (980, 2080, 30)): c.place("Tent03", x, y, d)
    for i, a in enumerate(np.arange(20, 380, 45)):
        if i < 4: c.place(f"GreekRuin0{i + 1}", W / 2 + 560 * np.cos(np.radians(a)), H / 2 + 440 * np.sin(np.radians(a)), a, "team", clear=60)
    c.scatter(["TreePalm1", "TreePalm2", "TreePalm1short", "TreePalm2short"], 40, 8, spread=110, on=["GrassMediumType31", "GrassMediumType32"],
              centers=[(W / 2 + 330 * np.cos(a), H / 2 + 270 * np.sin(a)) for a in np.linspace(0, 2 * np.pi, 20, endpoint=False)])
    c.scatter(["TreePalm1short", "TreePalm2short", "DesertShrub09"], 45, 4, on=TEX[1:4])
    c.scatter(["RocksG02", "RocksG05", "RocksG07", "RockClusterSmall01"], 50, 3, on=TEX[1:5])
    for x, y, n in ((900, 1100, "Amb_DesertNatureWindThinLoop"), (900, 3300, "Amb_DesertNatureDayInsects"), (2300, 1900, "Amb_DesertNatureDayBirds")): c.place(n, x, y)
    c.ai()
    return c.m
