"""Checks for faults the engine or players would hit."""
import collections
import math

import numpy as np

from .analyze import OBJECTS, SUPPLY, TECH, analyze, buildings, cell_of, engine_splits, fields, passable, snap
from .build import KNOWN


def _overlap(p, q):
    """Separating-axis test for two (object, half length, half width) boxes, 3 units of slack."""
    def corners(o, a, b):
        c, s = math.cos(o.angle), math.sin(o.angle)
        return np.array([(o.x + u * a * c - v * b * s, o.y + u * a * s + v * b * c) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    P, Q = corners(*p), corners(*q)
    for o in (p[0], q[0]):
        for t in (o.angle, o.angle + math.pi / 2):
            ax = np.array([math.cos(t), math.sin(t)])
            a, b = P @ ax, Q @ ax
            if a.max() - 3 < b.min() or b.max() - 3 < a.min():
                return False
    return True


def _buildings(m, starts):
    out, bs = [], buildings(m)
    for i, p in enumerate(bs):
        o, a, b = p
        for q in bs[i + 1:]:
            if o.name in SUPPLY and q[0].name in SUPPLY:   # often stacked on purpose
                continue
            if math.hypot(o.x - q[0].x, o.y - q[0].y) < math.hypot(a, b) + math.hypot(*q[1:]) and _overlap(p, q):
                out.append(f"{o.name} and {q[0].name} overlap at {o.x:.0f},{o.y:.0f}")
        r0, c0 = cell_of(m, o.x - min(a, b), o.y - min(a, b))
        r1, c1 = cell_of(m, o.x + min(a, b), o.y + min(a, b))
        h = m.height[max(r0, 0):r1 + 2, max(c0, 0):c1 + 2].astype(int)
        if h.size and h.max() - h.min() > 16:
            out.append(f"{o.name} at {o.x:.0f},{o.y:.0f} stands on a slope")
        for n, s in starts.items():
            if math.dist(s, (o.x, o.y)) < 200 + max(a, b):
                out.append(f"{o.name} is within 200 of player {n}'s start")
    return out[:6] + ([f"...{len(out) - 6} more building warnings"] if len(out) > 6 else [])


def _worth_it(m):
    """Lessons from play tests: no tiny lone piles, no buildings without a prize nearby."""
    out = []
    left = [o for o in m.objects if o.name in ("SupplyPile", "SupplyPileSmall")]
    while left:
        group = [left.pop()]
        for o in group:
            near = [q for q in left if math.dist((o.x, o.y), (q.x, q.y)) < 160]
            left = [q for q in left if q not in near]
            group += near
        cash = sum(SUPPLY[o.name] for o in group)
        if cash < 15000:
            out.append(f"only ${cash:,} of crates at {group[0].x:.0f},{group[0].y:.0f}: not worth a trip, use 15,000+")
    prize = np.array([(o.x, o.y) for o in m.objects if o.name in SUPPLY or o.name in TECH])
    homes = [o for o in m.objects if "garrison" in OBJECTS.get(o.name, {}) and "Bunker" not in o.name]
    if len(prize) and len(homes) >= 20:
        far = sum(np.hypot(*(prize - (o.x, o.y)).T).min() > 400 for o in homes)
        if far > .2 * len(homes):
            out.append(f"{far} of {len(homes)} garrison buildings have no supplies or tech within 400")
    return out


def validate(m, teams=None):
    err, warn = [], []
    n = m.w * m.h
    if not (0 < m.w <= 8192 and 0 < m.h <= 8192 and n <= 4096 ** 2):
        err.append(f"bad size {m.w}x{m.h}")
    for a in ("height", "tile", "blend", "blend2", "cliff_ndx"):
        if getattr(m, a).shape != (m.h, m.w):
            err.append(f"{a} has the wrong shape")
    if m.num_tiles > 1024:
        err.append(f"{m.num_tiles} source tiles, engine limit is 1024")
    if m.tile.min() < 0 or (m.tile >> 2).max() >= m.num_tiles:
        err.append("tile index out of range")
    if len(m.blends) + 1 > 16192 or max(m.blend.max(), m.blend2.max()) > len(m.blends):
        err.append("blend index out of range")
    for t in m.tex:
        k = KNOWN["textures"].get(t.name)
        if not k:
            warn.append(f"texture {t.name} not seen in any known map")
        elif (k["count"], k["width"]) != (t.count, t.width):
            err.append(f"texture {t.name} has {t.count}/{t.width} tiles, expected {k['count']}/{k['width']}")
    known = set(KNOWN["objects"])
    for name, c in collections.Counter(o.name for o in m.objects).items():
        if name not in known:
            warn.append(f"object {name} (x{c}) not seen in 3+ known maps")
    ids = [o.props.val("waypointID") for o in m.objects if "waypointID" in o.props]
    if len(ids) != len(set(ids)):
        err.append("duplicate waypoint ids")
    if {i for l in m.links for i in l} - set(ids):
        warn.append("waypoint link to a missing waypoint")
    starts = m.starts()
    if list(starts) != list(range(1, len(starts) + 1)) or len(starts) < 2:
        err.append(f"player starts are {list(starts)}")
        return err, warn
    missing = int((m.cliff_mask() & ~m.stored_cliffs()).sum())
    if missing > 200:
        warn.append(f"{missing} steep cells are not flagged as cliffs (call pack_cliffs)")
    warn += _buildings(m, starts)
    ok = passable(m)
    f = fields(m, ok, starts.values())
    for (p, (x, y)), d in zip(starts.items(), f):
        if not np.isfinite(d).any():
            err.append(f"player {p} starts on impassable ground")
    X, Y = m.bounds[0][0] * 10, m.bounds[0][1] * 10
    for o in m.objects:
        if o.name in SUPPLY or o.name in TECH:
            at = f"{o.name} at {o.x:.0f},{o.y:.0f}"
            if not (0 <= o.x <= X and 0 <= o.y <= Y):
                warn.append(f"{at} is off the map")
                continue
            c = snap(ok, *cell_of(m, o.x, o.y), radius=8)
            if c is None or not np.isfinite(f[:, c[0], c[1]]).all():
                warn.append(f"{at} cannot be reached by ground from every start")
    warn += _worth_it(m)
    splits = engine_splits(m) if len(starts) % 2 == 0 else []
    if teams and sorted(map(sorted, teams)) not in [sorted(map(sorted, s)) for s in splits]:
        warn.append(f"with random starts the game never picks teams {teams[0]} v {teams[1]}, but {splits[:3]}")
    for s in splits if teams else []:              # every split the game may pick must be fair
        c = analyze(m, s)["cash_side"]
        if abs(c["A"] - c["B"]) > .05 * max(c["A"], c["B"], 1):
            warn.append(f"supplies by side if the game picks {s[0]} v {s[1]}: {c['A']:,} vs {c['B']:,}")
    r = analyze(m, teams)
    if not np.isfinite(r["dist"]).all():
        warn.append("some starts are not connected by ground")
    d1 = [p["first_dock"] for p in r["players"]]
    if max(d1) - min(d1) > 250:
        warn.append(f"distance to first dock varies from {min(d1):.0f} to {max(d1):.0f}")
    a, b = r["cash_side"]["A"], r["cash_side"]["B"]
    if not teams and abs(a - b) > .05 * max(a, b, 1):
        warn.append(f"supplies by side: {a:,} vs {b:,}")
    return err, warn
