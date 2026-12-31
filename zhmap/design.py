"""Layout helpers for symmetric maps. A map script describes one side; Canvas
repeats it: sym=2 is a 180-degree turn, sym=4 quarter turns on a square map."""
import json
import math
import struct

import numpy as np
from scipy import ndimage
from scipy.sparse import csgraph

from . import analyze, build
from .mapfile import CELL

OBJ = json.loads((build.DATA / "objects.json").read_text())
CIV = "teamPlyrCivilian"


def step(d, width):
    """1 where d <= 0, easing to 0 at d = width."""
    t = np.clip(1 - d / width, 0, 1)
    return t * t * (3 - 2 * t)


def ellipse(X, Y, cx, cy, rx, ry, deg=0):
    """Rough distance outside an ellipse (negative inside)."""
    a = math.radians(deg)
    u, v = (X - cx) * math.cos(a) + (Y - cy) * math.sin(a), (Y - cy) * math.cos(a) - (X - cx) * math.sin(a)
    return (np.hypot(u / rx, v / ry) - 1) * min(rx, ry)


def box(X, Y, x0, y0, x1, y1):
    """Distance outside a rectangle."""
    return np.maximum(np.maximum(x0 - X, X - x1), np.maximum(y0 - Y, Y - y1))


def segment(X, Y, p, q):
    """Distance to a line segment."""
    dx, dy = q[0] - p[0], q[1] - p[1]
    t = np.clip(((X - p[0]) * dx + (Y - p[1]) * dy) / max(dx * dx + dy * dy, 1e-9), 0, 1)
    return np.hypot(X - p[0] - t * dx, Y - p[1] - t * dy)


def half_size(name):
    o = OBJ.get(name, {})
    a = o.get("major", 0)
    return a, (o.get("minor", a) if o.get("shape") == "BOX" else a)


class Canvas:
    def __init__(self, w, h, textures, sym=2, seed=1, time=2, snow=False):
        self.W, self.H, self.sym = w, h, sym
        self.m = build.new_map(w // 10, h // 10, 30, textures)
        self.m.lighting = struct.pack("<i", time) + self.m.lighting[4:]
        self.m.world.put("weather", int(snow))
        self.rng = np.random.default_rng(seed)
        self.tex = {t: i for i, t in enumerate(textures)}
        self.X, self.Y = (a.astype(float) for a in np.broadcast_arrays(*build.grid(self.m)))
        self.CX, self.CY = self.X + 5, self.Y + 5           # cell centres
        self.starts, self.keep, self.solid = [], [], []

    # -- symmetry
    def turn(self, x, y, k):
        cx, cy = self.W / 2, self.H / 2
        x, y = x - cx, y - cy
        for _ in range(k * 4 // self.sym):
            x, y = -y, x
        return x + cx, y + cy

    def all(self, f, X, Y):
        """Maximum of feature f over all its copies."""
        return np.max([f(*self.turn(X, Y, k)) for k in range(self.sym)], axis=0)

    def _spin(self, a, k): return np.rot90(a, k * 4 // self.sym)

    def noise(self, sigma):
        n = ndimage.gaussian_filter(self.rng.standard_normal(self.X.shape), sigma, mode="wrap")
        n = sum(self._spin(n, k) for k in range(self.sym))
        return n / n.std()

    def warp(self, amount, sigma=8):
        """Symmetric wobble; returns warped vertex coordinates."""
        a, b = (ndimage.gaussian_filter(self.rng.standard_normal(self.X.shape), sigma, mode="wrap") for _ in range(2))
        u, v = np.zeros_like(a), np.zeros_like(a)
        for k in range(self.sym):
            p, q = self._spin(a, k), self._spin(b, k)
            for _ in range(k * 4 // self.sym):
                p, q = q, -p
            u, v = u + p, v + q
        s = amount / u.std()
        return self.X + u * s, self.Y + v * s

    def _canon(self, a):
        """Copy one sector over the others so symmetry is exact."""
        i = np.arange(a.size).reshape(a.shape)
        return a.ravel()[np.min([self._spin(i, k) for k in range(self.sym)], axis=0)]

    # -- terrain
    def set_height(self, z, border=.35, rough=0.0):
        out = np.maximum.reduce([-self.X, self.X - self.W, -self.Y, self.Y - self.H, np.zeros_like(self.X)])
        z = z + np.clip(out - 20, 0, 200) * border + (out > 40) * rough
        self.m.height = self._canon(np.clip(np.rint(z), 0, 255)).astype("u1").copy()
        self.m.pack_cliffs()
        self.cliffs = self.m.stored_cliffs()

    def block(self, mask):
        """Mark extra cells impassable (on top of real cliffs)."""
        c = self.m.stored_cliffs() | mask
        self.cliffs = c
        self.m.cliff_bits = np.packbits(c, axis=1, bitorder="little").ravel()

    def set_textures(self, cls):
        cls = cls.copy()
        cls[:-1, :-1] = self._canon(cls[:-1, :-1])
        self.cls = build.paint(self.m, cls)

    def quiet(self, extra=()):
        """0 on ground that must stay flat (bases, resources), 1 elsewhere."""
        spots = [(p, 430) for p in self.starts] + [(p, 150) for p, *_ in extra]
        q = np.ones_like(self.X)
        for (x, y), r in spots:
            q = np.minimum(q, 1 - self.all(lambda a, b: step(np.hypot(a - x, b - y) - r, 200), self.X, self.Y))
        return q

    # -- objects
    def place(self, name, x, y, deg=0.0, owner=None, clear=None):
        """Place an object and its copies. clear = radius scatter() must avoid."""
        a, b = half_size(name)
        struct_ = OBJ.get(name, {}).get("structure") or "garrison" in OBJ.get(name, {})
        owner = owner or (CIV if struct_ else "team")
        done = []
        for k in range(self.sym):
            px, py = self.turn(x, y, k)
            if any(math.dist((px, py), d) < 1 for d in done):
                continue
            done.append((px, py))
            ang = deg + k * 360 / self.sym
            build.add(self.m, name, px, py, math.radians(ang), owner)
            if struct_:
                self.solid.append((px, py, ang, a, b))
            r = clear if clear is not None else (math.hypot(a, b) + 25 if struct_ else 0)
            if r:
                self.keep.append((px, py, r))

    def fits(self, name, x, y, deg, gap=12, flat=True):
        """True if a building fits here: on the map, dry, level, not overlapping."""
        a, b = half_size(name)
        c, s = abs(math.cos(math.radians(deg))), abs(math.sin(math.radians(deg)))
        ex, ey = a * c + b * s, a * s + b * c
        if not (ex + 20 < x < self.W - ex - 20 and ey + 20 < y < self.H - ey - 20):
            return False
        m = self.m
        r0, c0 = analyze.cell_of(m, x - ex, y - ey)
        r1, c1 = analyze.cell_of(m, x + ex, y + ey)
        h = m.height[r0:r1 + 2, c0:c1 + 2].astype(int)
        if flat and (h.max() - h.min() > 5 or self.cliffs[r0:r1 + 1, c0:c1 + 1].any()):
            return False
        for px, py, ang, pa, pb in self.solid:
            c, s = abs(math.cos(math.radians(ang))), abs(math.sin(math.radians(ang)))
            if abs(px - x) < ex + pa * c + pb * s + gap and abs(py - y) < ey + pa * s + pb * c + gap:
                return False
        return True

    def town_block(self, x0, y0, x1, y1, names, gap=16, avoid=(), limit=99):
        """Fill a rectangle with rows of buildings facing the nearer long edge."""
        n, y = 0, y0
        while y < y1 and n < limit:
            x, row = x0, 0
            while x < x1 and n < limit:
                order = self.rng.permutation(names)
                for name in order:
                    a, b = half_size(name)
                    deg = 0 if y - y0 < y1 - y else 180
                    px, py = x + a, y + b
                    if (px + a <= x1 and py + b <= y1 and self.fits(name, px, py, deg, gap)
                            and all(math.dist((px, py), p[:2]) > p[2] + max(a, b) for p in avoid)):
                        self.place(name, px, py, deg)
                        x += 2 * a + gap; row = max(row, b); n += 1
                        break
                else:
                    x += 20
            y += 2 * row + gap if row else 20

    def scatter(self, names, clumps, size=8, spread=85, gap=34, ok=None, on=None, centers=None):
        """Trees and rocks in clumps, away from bases, buildings, cliffs and water."""
        m = self.m
        bad = ndimage.binary_dilation(m.stored_cliffs() | analyze.water_mask(m), iterations=2)
        allowed = None if on is None else np.isin(self.cls, [self.tex[t] for t in on])
        placed = np.zeros((0, 2))
        keep = np.array([(x, y, 400) for i, p in enumerate(self.starts) for k in range(self.sym) for x, y in [self.turn(*p, k)]] + self.keep)
        for i in range(clumps):
            gx, gy = (self.rng.uniform(0, self.W), self.rng.uniform(0, self.H)) if centers is None else centers[i % len(centers)]
            for _ in range(size):
                x, y = gx + self.rng.normal(0, spread), gy + self.rng.normal(0, spread)
                if not (30 < x < self.W - 30 and 30 < y < self.H - 30):
                    continue
                r, c = analyze.cell_of(m, x, y)
                if bad[r, c] or (allowed is not None and not allowed[r, c]) or (ok and not ok(x, y)):
                    continue
                if (np.hypot(keep[:, 0] - x, keep[:, 1] - y) < keep[:, 2]).any():
                    continue
                if len(placed) and (np.hypot(placed[:, 0] - x, placed[:, 1] - y) < gap).any():
                    continue
                placed = np.vstack([placed, [self.turn(x, y, k) for k in range(self.sym)]])
                self.place(names[self.rng.integers(len(names))], x, y, self.rng.uniform(0, 360), "team")

    def road(self, name, pts):
        """Road through the given corners, with copies. The engine joins roads only
        where segment ends meet, so list every junction as a point on both roads."""
        for k in range(self.sym):
            p = [self.turn(x, y, k) for x, y in pts]
            for a, b in zip(p, p[1:]):
                build.add(self.m, name, *a).flags = 2
                build.add(self.m, name, *b).flags = 4

    # -- players
    def number(self, i, k):
        """Player number: copy k of start i. Team 1 is always 1-4, team 2 is 5-8."""
        if self.sym == 2:
            return i + 1 + 4 * k
        return i + 1 + {0: 0, 2: 2, 1: 4, 3: 6}[k]

    def add_starts(self):
        spots = sorted((self.number(i, k), self.turn(*p, k)) for i, p in enumerate(self.starts) for k in range(self.sym))
        for n, (x, y) in spots:
            build.waypoint(self.m, f"Player_{n}_Start", x, y)

    def ai(self):
        """AI approach paths found on the finished map: the shortest way to the
        nearest enemy, then two that keep clear of the earlier ones."""
        m, ok = self.m, analyze.passable(self.m)
        S = m.starts()
        yy, xx = np.mgrid[:m.h, :m.w]
        for i, p in enumerate(self.starts):
            n, open_ = self.number(i, 0), ok.copy()
            src = np.ravel_multi_index(analyze.snap(ok, *analyze.cell_of(m, *p)), ok.shape)
            foes = [np.ravel_multi_index(analyze.snap(ok, *analyze.cell_of(m, *S[e])), ok.shape) for e in range(5, 9)]
            last = None
            for label in ("Center", "Flank", "Backdoor"):
                d, prev = csgraph.dijkstra(analyze.graph(open_), directed=False, indices=src, return_predecessors=True)
                e = min(foes, key=lambda f: d[f])
                if np.isfinite(d[e]):
                    route = [e]
                    while route[-1] != src:
                        route.append(prev[route[-1]])
                    route = np.array(route[::-1])
                    last = [((c - m.border + .5) * CELL, (r - m.border + .5) * CELL)
                            for r, c in (divmod(int(route[int(len(route) * q)]), m.w) for q in (.3, .45, .6, .75))]
                    for q in np.linspace(.35, .65, 7):
                        r, c = divmod(int(route[int(len(route) * q)]), m.w)
                        open_ &= np.hypot(yy - r, xx - c) > 28
                for k in range(self.sym):
                    build.path(m, f"{label}{self.number(i, k)}", [self.turn(*pt, k) for pt in last])
            for k in range(self.sym):
                x, y = self.turn(*p, k)
                for name, r in (("InnerPerimeter", 330), ("OuterPerimeter", 520)):
                    x0, x1, y0, y1 = max(x - r, 10), min(x + r, self.W - 10), max(y - r, 10), min(y + r, self.H - 10)
                    build.area(m, f"{name}{self.number(i, k)}", [(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
        w, h = self.W, self.H
        build.area(m, "CombatZone", [(w * .2, h * .2), (w * .8, h * .2), (w * .8, h * .8), (w * .2, h * .8)])
