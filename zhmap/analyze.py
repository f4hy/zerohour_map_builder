"""Gameplay geometry: passability, ground distances, supplies, balance."""
import itertools
import json
import math
from pathlib import Path

import numpy as np
from scipy import ndimage, sparse
from scipy.sparse import csgraph

from .mapfile import CELL, ZSCALE

# $ per object: StartingBoxes in the object INI * 75 per box (same as mapparse)
SUPPLY = {"SupplyWarehouse": 30000, "SupplyDock": 30000, "SupplyPile": 11250,
          "SupplyPileSmall": 3750, "ToxinRepository": 30000}
TECH = {"TechOilDerrick", "TechOilRefinery", "TechHospital", "TechArtilleryPlatform",
        "TechReinforcementPad", "TechRepairPad", "TechRepairbay"}
OBJECTS = json.loads((Path(__file__).parent / "data/objects.json").read_text())
BRIDGE1, BRIDGE2 = 0x10, 0x20


def cell_of(m, x, y):
    return int(y // CELL) + m.border, int(x // CELL) + m.border


def poly_mask(m, pts):
    """Cells whose centre is inside a trigger polygon (world x, y points)."""
    from PIL import Image, ImageDraw
    img = Image.new("1", (m.w * 2, m.h * 2))
    ImageDraw.Draw(img).polygon([((p[0] / CELL + m.border) * 2, (p[1] / CELL + m.border) * 2) for p in pts], fill=1)
    return np.asarray(img)[1::2, 1::2]


def water_mask(m):
    """Cells under water: inside a water area and below its surface."""
    z = m.height * ZSCALE
    mean = z.copy()
    mean[:-1, :-1] = (z[:-1, :-1] + z[1:, :-1] + z[:-1, 1:] + z[1:, 1:]) / 4
    out = np.zeros(z.shape, bool)
    for t in m.triggers:
        if t.water and len(t.points) >= 3:
            out |= poly_mask(m, t.points) & (mean < t.points[0][2])
    return out


def bridges(m):
    out, first = [], None
    for o in m.objects:
        if o.flags & BRIDGE1:
            first = o
        elif o.flags & BRIDGE2 and first:
            out.append((first, o))
            first = None
    return out


def buildings(m):
    """[(object, half length, half width)] for everything that blocks movement."""
    out = []
    for o in m.objects:
        d = OBJECTS.get(o.name)
        if d and (d["structure"] or "garrison" in d) and d.get("major") and "Bridge" not in o.name:
            out.append((o, d["major"], d.get("minor", d["major"]) if d.get("shape") == "BOX" else d["major"]))
    return out


def building_mask(m):
    out = np.zeros(m.height.shape, bool)
    for o, a, b in buildings(m):
        if o.name in SUPPLY or o.name in TECH:    # goals, not obstacles
            continue
        r0, c0 = cell_of(m, o.x, o.y)
        n = int(math.hypot(a, b) / CELL) + 2
        ys, xs = slice(max(r0 - n, 0), r0 + n + 1), slice(max(c0 - n, 0), c0 + n + 1)
        yy, xx = np.mgrid[ys, xs][:, :out[ys, xs].shape[0], :out[ys, xs].shape[1]]
        dx, dy = (xx - m.border + .5) * CELL - o.x, (yy - m.border + .5) * CELL - o.y
        c, s = math.cos(o.angle), math.sin(o.angle)
        out[ys, xs] |= (np.abs(dx * c + dy * s) <= a) & (np.abs(dy * c - dx * s) <= b)
    return out


def playable(m):
    out = np.zeros(m.height.shape, bool)
    bx, by = m.bounds[0]
    b = m.border
    out[b:min(b + by, m.h - 1), b:min(b + bx, m.w - 1)] = True
    return out


def passable(m):
    """Ground-passable cells, from the stored cliff flags (AIPathfind.cpp),
    water, bridges and buildings. Small props are not considered."""
    ok = playable(m) & ~m.stored_cliffs() & ~water_mask(m) & ~building_mask(m)
    for a, b in bridges(m):
        n = int(math.hypot(b.x - a.x, b.y - a.y) / 5) + 1
        for i in range(n + 1):
            r, c = cell_of(m, a.x + (b.x - a.x) * i / n, a.y + (b.y - a.y) * i / n)
            ok[max(r - 1, 0):r + 2, max(c - 1, 0):c + 2] = True
    return ok


def graph(ok):
    h, w = ok.shape
    idx = np.arange(h * w).reshape(h, w)
    I, J, D = [], [], []
    for dy, dx, d in ((0, 1, 1.0), (1, 0, 1.0), (1, 1, 1.4142), (1, -1, 1.4142)):
        a = (slice(0, h - dy), slice(max(0, -dx), w - max(0, dx)))
        b = (slice(dy, h), slice(max(0, dx), w - max(0, -dx)))
        g = ok[a] & ok[b]
        if dy and dx:      # a diagonal step needs one of its side cells open (examineNeighboringCells)
            g &= ok[a[0], b[1]] | ok[b[0], a[1]]
        I.append(idx[a][g]); J.append(idx[b][g]); D.append(np.full(g.sum(), d * CELL))
    I, J, D = map(np.concatenate, (I, J, D))
    return sparse.csr_matrix((D, (I, J)), shape=(h * w, h * w))


def snap(ok, r, c, radius=6):
    """Nearest passable cell, or None."""
    r0, c0 = max(r - radius, 0), max(c - radius, 0)
    ys, xs = np.nonzero(ok[r0:r + radius + 1, c0:c + radius + 1])
    if not len(ys):
        return None
    k = np.argmin((ys + r0 - r) ** 2 + (xs + c0 - c) ** 2)
    return int(ys[k] + r0), int(xs[k] + c0)


def fields(m, ok, points):
    """Ground distance maps (one per point), inf where unreachable."""
    cells = [snap(ok, *cell_of(m, x, y)) for x, y in points]
    src = [0 if c is None else c[0] * m.w + c[1] for c in cells]
    d = csgraph.dijkstra(graph(ok), directed=False, indices=src).reshape(len(points), *ok.shape)
    for i, c in enumerate(cells):
        if c is None:
            d[i] = np.inf
    return d


def front_width(m, ok, A, B, k=1):
    """Min cut (world units) between the two teams' bases on a k-cell grid:
    the total width an army has to hold to seal its side off. Needs k=1: thin cliff
    lines leak on a coarser grid."""
    h, w = m.h // k, m.w // k
    small = ok[:h * k, :w * k].reshape(h, k, w, k).mean((1, 3)) >= 0.5
    n, big = h * w, 10_000
    idx = np.arange(n).reshape(h, w)
    I, J, C = [idx[small]], [idx[small] + n], [np.ones(small.sum(), int)]
    for dy, dx in ((0, 1), (1, 0)):
        a, b = idx[:h - dy, :w - dx], idx[dy:, dx:]
        g = small[:h - dy, :w - dx] & small[dy:, dx:]
        I += [a[g] + n, b[g] + n]; J += [b[g], a[g]]; C += [np.full(g.sum(), big)] * 2
    yy, xx = np.mgrid[:h, :w] * k * CELL + k * CELL / 2 - m.border * CELL
    s, t = 2 * n, 2 * n + 1
    for team, src in ((A, True), (B, False)):
        near = np.zeros((h, w), bool)
        for x, y in team:
            near |= (xx - x) ** 2 + (yy - y) ** 2 < 350 ** 2
        v = idx[near & small]
        I.append(np.full(len(v), s) if src else v + n)
        J.append(v if src else np.full(len(v), t))
        C.append(np.full(len(v), big))
    I, J, C = map(np.concatenate, (I, J, C))
    g = sparse.csr_matrix((C.astype(np.int32), (I, J)), shape=(2 * n + 2,) * 2)
    return csgraph.maximum_flow(g, s, t).flow_value * k * CELL


def split_teams(dist):
    """Split starts into two equal teams with the least total distance to allies."""
    n = len(dist)
    best = None
    for rest in itertools.combinations(range(1, n), n // 2 - 1):
        A = (0, *rest)
        B = tuple(i for i in range(n) if i not in A)
        cost = sum(dist[i][j] for T in (A, B) for i, j in itertools.combinations(T, 2))
        if best is None or cost < best[0]:
            best = (cost, A, B)
    return best[1], best[2]


def engine_splits(m):
    """Every way the game may split the starts into two full teams when positions are
    random (assignStartPositionsGlobal in RandomAssign.cpp): keep splits whose closest
    enemies are within 10% of the farthest possible, then those within 10% of the
    tightest teams. The game picks one of these at random. Buildings are ignored, as there."""
    z = m.height * ZSCALE
    c = np.stack([z[:-1, :-1], z[1:, :-1], z[:-1, 1:], z[1:, 1:]])
    ok = np.zeros(m.height.shape, bool)
    ok[:-1, :-1] = c.max(0) - c.min(0) <= 9.8
    ok &= playable(m) & ~water_mask(m)
    num, pts = list(m.starts()), list(m.starts().values())
    f, n = fields(m, ok, pts), len(pts)
    d = np.array([[f[i][snap(ok, *cell_of(m, *p)) or (0, 0)] for p in pts] for i in range(n)])
    d = np.where(np.isfinite(d), d, 1e6)
    out = []
    for rest in itertools.combinations(range(1, n), n // 2 - 1):
        A = (0, *rest)
        B = tuple(i for i in range(n) if i not in A)
        out.append((min(d[i][j] for i in A for j in B), sum(d[i][j] for T in (A, B) for i, j in itertools.combinations(T, 2)), A, B))
    far = max(o[0] for o in out)
    out = [o for o in out if o[0] >= .9 * far]
    tight = min(o[1] for o in out)
    return [([num[i] for i in A], [num[i] for i in B]) for _, s, A, B in out if s <= 1.1 * tight + 1]


def analyze(m, teams=None):
    starts = m.starts()
    pts = list(starts.values())
    ok = passable(m)
    f = fields(m, ok, pts)
    n = len(pts)
    dist = np.array([[f[i][snap(ok, *cell_of(m, *p)) or (0, 0)] for p in pts] for i in range(n)])
    if teams:
        num = list(starts)
        A, B = ([num.index(p) for p in t] for t in teams)
    else:
        A, B = split_teams(np.where(np.isfinite(dist), dist, 1e5))
    sup = [o for o in m.objects if o.name in SUPPLY]
    tech = [o for o in m.objects if o.name in TECH]

    def reach(o):
        c = snap(ok, *cell_of(m, o.x, o.y), radius=12)
        return f[:, c[0], c[1]] if c else np.full(n, np.inf)

    rs = [(SUPPLY[o.name], reach(o)) for o in sup]
    flat = ndimage.maximum_filter(m.height, 3).astype(int) - ndimage.minimum_filter(m.height, 3) <= 2
    yy, xx = np.mgrid[:m.h, :m.w]
    players = []
    for i, (num, (x, y)) in enumerate(starts.items()):
        r, c = cell_of(m, x, y)
        disc = (yy - r) ** 2 + (xx - c) ** 2 <= 40 ** 2
        docks = sorted(d[i] for v, d in rs if v >= 11250)
        players.append(dict(
            num=num, x=x, y=y, team=0 if i in A else 1,
            first_dock=docks[0] if docks else math.inf,
            second_dock=docks[1] if len(docks) > 1 else math.inf,
            cash_near=sum(v for v, d in rs if d[i] < 900),
            cash_closest=sum(v / max(1, (d <= d.min() + 50).sum()) for v, d in rs if d[i] <= d.min() + 50),
            build=float((flat & ok & disc).sum() / disc.sum()),
            ally=min(dist[i][j] for j in (A if i in A else B) if j != i) if n > 2 else 0.0,
            enemy=min(dist[i][j] for j in (B if i in A else A)),
        ))
    def side(d):  # which team gets there first; within 5% counts as contested
        a, b = d[list(A)].min(), d[list(B)].min()
        if not math.isfinite(min(a, b)):
            return "="
        return "=" if abs(a - b) <= .05 * max(min(a, b), 200) else "A" if a < b else "B"
    td = [side(reach(o)) for o in tech]
    names = {}
    for o in tech:
        names[o.name] = names.get(o.name, 0) + 1
    cash = {k: sum(v for v, d in rs if side(d) == k) for k in "AB="}
    pl = playable(m)
    return dict(
        size=tuple(int(v * CELL) for v in m.bounds[0]), players=players, dist=dist,
        teams=([list(starts)[i] for i in A], [list(starts)[i] for i in B]),
        cash_total=sum(v for v, _ in rs), docks=sum(v >= 30000 for v, _ in rs),
        cash_side=cash, tech=names, tech_side={k: td.count(k) for k in "AB="},
        open=float((ok & pl).sum() / pl.sum()), water=float((water_mask(m) & pl).sum() / pl.sum()),
        front=front_width(m, ok, [pts[i] for i in A], [pts[i] for i in B]) if n >= 2 else 0,
        relief=float(np.percentile(m.height[pl], 98) - np.percentile(m.height[pl], 2)) * ZSCALE,
        garrisons=sum("garrison" in OBJECTS.get(o.name, {}) for o in m.objects),
        objects=len(m.objects), bridges=len(bridges(m)))
