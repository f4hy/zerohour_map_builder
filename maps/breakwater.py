"""Breakwater - 4v4, 5200 x 5200. The first map whose sides are NOT symmetric.

A harbour city under siege. The sea fills the south-east corner. Players 1-4 defend
the port round it; players 5-8 attack from a wide arc inland. Hills and a tidal inlet
ring the city, with five ways in: the coast road, the rail pass, the main highway, the
highway bridge and the old causeway.

Defenders get choke points and short lines between allies. Attackers get open ground
and the choice of where to strike. Money, oil and travel distances are matched: fit()
moves every resource until they agree, and `zhmap fair` reports the result.
"""
import math

import numpy as np

from zhmap import build
from zhmap.design import Canvas, box, curve, ellipse, segment, step

NAME = "[zulu] Breakwater"
S = 5200
BED, WET, SAND, GRASS, DARK, DRY, CROPS, DIRT, PAVE, COBBLE, QUAY, CLIFF = range(12)
TEX = ["DirtType1", "SandType1dark", "SandMediumType2", "GrassMediumType30", "GrassMediumType8", "GrassMediumType34", "CropsType1", "DirtMediumType5",
       "ConcreteMediumType1", "CobblestoneType1", "ConcreteType3", "CliffMediumType18"]
SEA, RING = 26, 3050                               # water level; distance of the defence line from the corner


def at(deg, r):
    """Point r from the south-east corner; 0 degrees is due west, 90 due north."""
    return S - r * math.cos(math.radians(deg)), r * math.sin(math.radians(deg))


DEFENCE = [(2800, 400), (3230, 1130), (4080, 1990), (4840, 2430)]
ATTACK = [(700, 1700), (820, 3000), (2080, 4360), (3400, 4560)]
PIERS = [(3900, 415, 4530, 655), (4630, 690, 4870, 1200)]
# defence line, by angle: hills at the ends of each pass, then the inlet
HILLS = [(-6, 2.5), (9.5, 21.5), (27.5, 40.5)]
INLET = (50, 97)
BRIDGE, CAUSEWAY = 64, 83
SPAN = RING + 45                                   # the inlet bends out here, so the bridge does too
WAYS_IN = {"coast road": (1, 10.5), "rail pass": (20, 29), "highway": (38, 50), "bridge": (59, 69), "causeway": (77, 89)}
OUTCROPS = [(2080, 2180, 80, 190, 30), (980, 480, 170, 80, -10), (3520, 3960, 200, 75, -15), (4380, 4250, 80, 160, 10), (1700, 3500, 120, 70, 45)]
TOWN = (3500, 1260, 3960, 1690)                    # old town, between the harbour and the main gate
CROSSROADS = (2600, 2620)
QUARRY, FARM = at(14, 3850), at(75, 3950)


def polar(X, Y):
    return np.degrees(np.arctan2(Y, S - X)), np.hypot(S - X, Y)


def sea(X, Y, wx, wy):
    """Distance outside the water's edge: wobbly beaches, ruler-straight quays, two piers."""
    beach = np.hypot(S - wx, wy) - 1290
    basin = box(X, Y, 4000, -900, S + 900, 1100)
    d = np.minimum(np.where(np.hypot(S - X, Y) < 1700, basin, 999), np.maximum(beach, -box(X, Y, 3600, 380, 4000, 1100)))
    d = np.where(box(X, Y, 3600, 380, 4000, 1500) < 0, basin, d)
    for p in PIERS:
        d = np.maximum(d, -box(X, Y, *p))
    return d


def make():
    c = Canvas(S, S, TEX, sym=1, seed=41, time=2)
    c.starts = DEFENCE + ATTACK
    X, Y = c.X, c.Y
    quiet = np.minimum(c.quiet([((3730, 1470), 420), (CROSSROADS, 420), (QUARRY, 200), (FARM, 200)]), 1)
    wx, wy = c.warp(30)
    rough, broad, patch = c.noise(2.2), c.noise(13), c.noise(6)
    a, r = polar(wx, wy)
    along = lambda deg: np.radians(np.abs(a - deg)) * r      # distance along the ring from a bearing
    z = 72 + broad * 2.6 * quiet
    # hills inland rise gently toward the north-west: the attackers look down on the city
    z += 16 * np.clip((r - 3500) / 1500, 0, 1)

    line = RING + 45 * np.sin(np.radians(a * 7))
    hill = np.full(X.shape, 999.0)
    for lo, hi in HILLS:
        beyond = np.radians(np.maximum(lo - a, a - hi)) * r
        hill = np.minimum(hill, np.hypot(np.maximum(beyond + 110, 0), np.abs(r - line)) - 110)
    for o in OUTCROPS:
        hill = np.minimum(hill, ellipse(wx, wy, *o))
    ridge = step(hill + 8, 34)
    z += ridge * (80 + 9 * rough)

    end = np.radians(np.maximum(INLET[0] - a, 0)) * r          # the inlet narrows to a marshy head
    half = 95 * np.clip((a - INLET[0] + 7) / 14, .45, 1)
    inlet = np.hypot(end, r - line) - half
    ba, br = polar(X, Y)
    dam = np.radians(np.abs(ba - CAUSEWAY)) * br - 125
    z += (16 - z) * step(inlet, 34) * (1 - step(dam, 30))
    shore = sea(X, Y, wx, wy)
    built = (box(X, Y, 3600, 380, 4560, 1500) < 60) | (box(X, Y, 3900, 640, S + 400, 1500) < 0) & (X < 4920)
    z += (14 - z) * np.where(built, step(shore, 14), step(shore, 190))
    # level banks for the bridge
    p, q = at(BRIDGE, SPAN - 205), at(BRIDGE, SPAN + 205)
    for e in (p, q):
        z += (72 - z) * step(np.hypot(X - e[0], Y - e[1]) - 85, 50) * (inlet > 25)
    c.set_height(z, border=.3, rough=rough * 4)
    e = S + 250
    build.area(c.m, "Sea", [(3300, -250), (e, -250), (e, 1750), (3300, 1750)], water_z=SEA)
    build.area(c.m, "Inlet", [(2850, 1960), (e, 1960), (e, 3500), (2850, 3500)], water_z=SEA)

    # -- ground cover, per cell
    x, y = c.CX, c.CY
    wx, wy = wx + 5, wy + 5
    a, r = polar(wx, wy)
    line = RING + 45 * np.sin(np.radians(a * 7))
    cls = np.full(X.shape, GRASS)
    cls[patch > .9] = DARK
    cls[(patch < -.95) & (r > 2500)] = DRY
    rock, yards = [], []
    paved = np.minimum.reduce([box(x, y, 3560, 400, 4000, 1760), box(x, y, 3560, 1100, 4920, 1760)])
    cls[paved + 22 * patch < 0] = PAVE
    cls[np.min([box(x, y, *pier) for pier in PIERS], axis=0) < 0] = PAVE
    for field in ((4420, 3700, 4640, 3960), (4330, 3420, 4520, 3560), (1960, 620, 2160, 800)):
        cls[box(wx, wy, *field) < 0] = CROPS
    cls[box(x, y, *TOWN) + 12 * patch < 0] = COBBLE
    shore = sea(x, y, wx, wy)
    stone = (box(x, y, 3600, 380, 4560, 1500) < 60) | (box(x, y, 3900, 640, S + 400, 1500) < 0) & (x < 4920)
    cls[~stone & (shore < 230 + 18 * patch)] = SAND
    cls[~stone & (shore < 110)] = WET
    cls[~stone & (shore < 25)] = BED
    cls[stone & (shore < 75)] = QUAY
    cls[stone & (shore < 0)] = BED
    end = np.radians(np.maximum(INLET[0] - a, 0)) * r
    half = 95 * np.clip((a - INLET[0] + 7) / 14, .45, 1)
    inlet = np.hypot(end, r - line) - half
    cls[inlet < 75 + 12 * patch] = SAND
    cls[inlet < 5] = BED
    ba, br = polar(x, y)
    cls[(np.radians(np.abs(ba - CAUSEWAY)) * br < 105 + 14 * patch) & (inlet < 150)] = DIRT

    # -- roads that go somewhere
    gate, bridge_in, bridge_out = at(45.5, RING), p, q
    pass_ = at(24.5, RING)
    coast = at(6, RING)
    harbour, old_town = (3860, 1010), (3480, 1720)
    junction_s, junction_n = (3380, 640), (4180, 1640)
    ways = {
        "highway": [(0, 3560), (1050, 3500), (1850, 3080), CROSSROADS, gate, old_town, (3700, 1790), junction_n],
        "coast road": [(0, 1130), (900, 1000), (1700, 330), coast, (2820, 700), junction_s, (3640, 900), harbour],
        "bridge road": [(2950, S), (2820, 4150), (3150, 3250), bridge_out],
        "bridge street": [bridge_in, (4080, 2280), junction_n],
        "farm road": [(3150, 3250), (3700, 3560), FARM, (4830, 3500), at(CAUSEWAY, RING + 60), at(CAUSEWAY, RING - 200), (4560, 2150), junction_n],
        "quay street": [harbour, (3850, 1200), (3990, 1420), junction_n],
        "town road": [junction_s, (3290, 1400), old_town],
        "west road": [(900, 1000), (1060, 1700), (1400, 2700), (1850, 3080), (2350, 3700), (2820, 4150)],
        "quarry road": [(1060, 1700), QUARRY, (1700, 330)],
    }
    lines = {k: curve(v) for k, v in ways.items()}
    near_road = np.full(X.shape, 999.0)
    for pts in lines.values():
        for u, v in zip(pts, pts[1:]):
            near_road = np.minimum(near_road, segment(x, y, u, v))
    dry_land = ~np.isin(cls, (BED, WET))
    cls[(near_road < 34 + 9 * patch) & dry_land & np.isin(cls, (GRASS, DARK, DRY, SAND))] = DIRT
    rail = curve([(0, 4420), (900, 4380), (1330, 3900), (1300, 3000), (1750, 1900), pass_, (3050, 760), (3500, 470), (4060, 480), (4310, 480)], 110)
    near_rail = np.min([segment(x, y, u, v) for u, v in zip(rail, rail[1:])], axis=0)
    cls[(near_rail < 26 + 6 * patch) & np.isin(cls, (GRASS, DARK, DRY, SAND))] = DIRT

    # -- players and matched resources
    c.add_starts()
    mine = lambda i, want: lambda d: abs(d[i] - want)
    spots = {}
    home = [((2560, 160), 0), ((3560, 1010), 1), ((3830, 2370), 2), ((5030, 2060), 3),
            ((330, 1420), 4), ((380, 3230), 5), ((1800, 4830), 6), ((3800, 4830), 7)]
    for (hx, hy), i in home:
        spots[i] = c.fit("SupplyDock", hx, hy, mine(i, 520), 260)
        c.place("SupplyDock", *spots[i], 90 if i in (0, 6, 7) else 0)
    # the harbour's own docks stand on the piers; the attackers' railhead has two to match
    c.place("SupplyDock", 4440, 535, 0)
    c.place("SupplyDock", 4755, 850, 0)
    for hx, hy in ((760, 4100), (2740, 4820)):
        c.place("SupplyDock", *c.fit("SupplyDock", hx, hy, lambda d: abs(np.sort(d[4:])[:2].mean() - 1000), 330), 0)
    for i, (hx, hy) in ((1, (3790, 1400)), (2, (4420, 1880)), (4, (560, 2350)), (6, (1450, 4100))):
        c.place("TechOilDerrick", *c.fit("TechOilDerrick", hx, hy, lambda d, i=i: abs(d[4 * (i // 4):4 * (i // 4) + 4].min() - 560), 260))
    even = lambda d: abs(d[:4].min() - d[4:].min())
    c.place("SupplyDock", *c.fit("SupplyDock", CROSSROADS[0] - 170, CROSSROADS[1] + 60, even, 300), 0)
    c.place("TechHospital", *c.fit("TechHospital", CROSSROADS[0] + 230, CROSSROADS[1] + 130, even, 200), 0)
    for hx, hy in (CROSSROADS[0] + 40, CROSSROADS[1] - 260), (QUARRY[0], QUARRY[1] - 170), (FARM[0] + 330, FARM[1] - 330):
        c.place("TechOilDerrick", *c.fit("TechOilDerrick", hx, hy, even, 260))
    prizes = []
    for hx, hy in (QUARRY[0] + 40, QUARRY[1] + 210), (FARM[0] + 200, FARM[1] - 90):
        prizes.append(c.fit("SupplyDock", hx, hy, even, 260))
        c.crates(*prizes[-1], 5)

    for o in c.m.objects:                          # worn ground under every resource
        if o.name.startswith(("Supply", "Tech")):
            cls[(np.hypot(x - o.x, y - o.y) < 80 + 9 * patch) & np.isin(cls, (GRASS, DARK, DRY, SAND))] = DIRT
    steep = c.m.cliff_mask()
    steep |= np.roll(steep, 1, 0) | np.roll(steep, 1, 1)
    cls[steep & (inlet > 45) & ~(stone & (shore < 80))] = CLIFF
    cls[np.roll(ridge, (0, 0)) > .45] = CLIFF
    c.set_textures(cls)

    # -- roads and rails
    for pts in lines.values():
        c.road("TwoLaneDark", pts)
    c.road("TrainTrack", rail)
    c.bridge("ConcreteFourLane", at(BRIDGE, SPAN - 175), at(BRIDGE, SPAN + 175))
    clear = [(px, py, 62) for pts in lines.values() for px, py in curve(pts, 45)] + [(px, py, 48) for px, py in curve(rail, 45)]
    c.keep += clear
    off_road = lambda u, v: all(math.hypot(u - k[0], v - k[1]) > 46 for k in clear)
    any_way = lambda *_: c.rng.uniform(0, 360)
    square = lambda *_: c.rng.integers(4) * 90 + c.rng.normal(0, 9)

    # -- the city: old town, warehouses on the quays, homes on the coast
    c.village(TOWN, ["GermanTownHall", "GermanTownHouse1", "GermanTownHouse2", "GermanPub02", "GermanMuseum", "EuropeanMuseum",
                     "GermanTownHouse1", "GermanTownHouse2", "GermanPub01"], 16, square, 40, (), off_road)
    c.village((3580, 420, 3980, 1080), ["WaterfrontWherehouse01", "WaterfrontWherehouse02", "IndustrialBuilding01"], 9, square, 48, (), off_road)
    c.village((4250, 1130, 4900, 1330), ["WaterfrontWherehouse01", "WaterfrontWherehouse02", "OceanConventionCenter"], 7, square, 55, (), off_road)
    c.village((4230, 1400, 4800, 1830), ["CivilianHighrise01", "StanApartment02", "ConvienceStore", "InternationalHotel01", "GasStation"], 8, any_way, 55, (), off_road)
    # -- inland: crossroads town, farm, quarry, railhead
    X0, Y0 = CROSSROADS
    c.village((X0 - 430, Y0 - 380, X0 + 430, Y0 + 400), ["GermanCotage01", "GermanPub01", "GasStation", "GermanTownHouse2", "ConvienceStore", "GermanTownHouse1", "BarnShed"],
              16, any_way, 48, (), off_road)
    c.village((FARM[0] - 330, FARM[1] - 330, FARM[0] + 400, FARM[1] + 330), ["FarmHouse", "BarnShed", "BarnCoop", "GermanWindMill01"], 6, any_way, 60, (), off_road)
    c.village((QUARRY[0] - 300, QUARRY[1] - 300, QUARRY[0] + 330, QUARRY[1] + 330), ["QuonsetHut01", "Shack", "IndustrialBuilding02"], 6, any_way, 60, (), off_road)
    c.village((640, 3560, 1420, 4330), ["WaterfrontWherehouse01", "AsianTrainStation", "QuonsetHut01", "WaterfrontWherehouse02"], 7, square, 65, (), off_road)
    # -- bunkers just inside every way in
    for deg, side in ((6, 150), (24.5, -190), (45.5, 260), (45.5, -260), (BRIDGE, 190), (CAUSEWAY, -200)):
        bx, by = at(deg + math.degrees(side / (RING - 260)), RING - 260)
        for dr in range(0, 200, 20):               # step back until it fits
            bx, by = at(deg + math.degrees(side / (RING - 260)), RING - 240 - dr)
            if c.fits("CivilianBunker01", bx, by, 90 - deg) and off_road(bx, by):
                c.place("CivilianBunker01", bx, by, 90 - deg)
                break

    # -- harbour dressing: cranes, containers, boats, a freight train
    for px, py, d in ((4090, 610, 0), (4270, 610, 0), (4830, 990, 90), (4350, 1130, 90), (4560, 1130, 90)):
        c.place("CargoLoadingCranes", px, py, d, "team")
    boxes = ["ShippingContainer01", "ShippingContainer02", "ShippingContainer03"]
    for px, py, d in ((4080, 450, 4), (4080, 472, 0), (4170, 452, -3), (4700, 720, 88), (4676, 722, 92), (3950, 1130, 40), (4640, 1360, 8), (4640, 1382, 5),
                      (1010, 4470, 12), (1015, 4492, 9), (930, 4090, 80)):
        c.place(boxes[c.rng.integers(3)], px, py, d, "team")
    for n, px, py, d in (("BoatTugboat", 4300, 760, 20), ("BoatTugboat", 4980, 500, 130), ("BoatFishingTrowler", 4460, 880, 75), ("BoatFishingTrowler", 4180, 330, 200),
                         ("BoatFishingTrowler", 5080, 900, 95)):
        c.place(n, px, py, d, "team")
    k = min(range(len(rail)), key=lambda i: math.dist(rail[i], (1330, 3900)))
    for j, n in enumerate(("TrainCoalOrnament", "TrainCar01", "TrainCarFlat", "TrainTankOrnament", "TrainCar01")):
        (x0, y0), (x1, y1) = rail[k - 4 + j // 2], rail[k - 3 + j // 2]
        t = .25 + .5 * (j % 2)
        c.place(n, x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, math.degrees(math.atan2(y1 - y0, x1 - x0)), "team")
    for n, px, py in (("Amb_UrbanDocksAmbientLoop", 4100, 1050), ("Amb_UrbanDocksFoghorn", 4600, 600), ("Amb_UrbanDocksBirds", 4300, 900),
                      ("Amb_WaterOceanWaves", 3850, 150), ("Amb_WaterOceanWaves", 5050, 1250), ("Amb_TemperateMeadowBirds", 1400, 1900), ("Amb_TemperateForestBirds", 2600, 3900)):
        c.place(n, px, py)
    ground = [TEX[i] for i in (GRASS, DARK, DRY)]
    c.scatter(["TreeOak1", "TreeDogwood3", "TreeDogwood5", "TreeMaple04", "Bush11"], 200, 9, on=ground)
    c.scatter(["Rocks2", "Rocks3", "Rocks5", "Rocks7"], 45, 3, on=ground)

    c.ai()
    return c.m
