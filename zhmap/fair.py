"""Fairness of maps whose sides differ: compare what each team gets, not its shape."""
import numpy as np

from .analyze import SUPPLY, TECH, analyze, cell_of, fields, front_width, passable, snap

# metric: (label, largest acceptable gap between the team averages, as a share)
LIMITS = {"first_dock": ("distance to first dock", .10), "second_dock": ("distance to second dock", .15),
          "cash_near": ("supplies within 900", .15), "build": ("flat ground round base", .10),
          "enemy": ("distance to nearest enemy", .10)}


def arrival(m, teams):
    """{object: (nearest A, nearest B)} ground distance for every supply and tech object."""
    ok, S = passable(m), m.starts()
    f = fields(m, ok, [S[n] for t in teams for n in t])
    out, k = [], len(teams[0])
    for o in m.objects:
        if o.name in SUPPLY or o.name in TECH:
            c = snap(ok, *cell_of(m, o.x, o.y), radius=12)
            d = f[:, c[0], c[1]] if c else np.full(len(f), np.inf)
            out.append((o, float(d[:k].min()), float(d[k:].min())))
    return out


def report(m, teams, contested=.25):
    """(lines of text, list of problems). A prize is contested when the two sides'
    travel distances are within `contested` of each other."""
    r = analyze(m, teams)
    P = {p["num"]: p for p in r["players"]}
    lines, bad = [f"{'':28s}{'team A':>10s}{'team B':>10s}{'gap':>7s}"], []

    def row(label, a, b, limit=None):
        gap = abs(a - b) / max(a, b, 1e-9)
        over = limit is not None and gap > limit
        lines.append(f"{label:28s}{a:10,.0f}{b:10,.0f}{gap:7.0%}{'  <-- over ' + format(limit, '.0%') if over else ''}")
        if over:
            bad.append(f"{label}: {a:,.0f} v {b:,.0f}")
    for k, (label, limit) in LIMITS.items():
        a, b = (np.mean([P[n][k] for n in t]) * (100 if k == "build" else 1) for t in teams)
        row(label, a, b, limit)
    for t, name in zip(teams, "AB"):
        d = [P[n]["first_dock"] for n in t]
        if max(d) - min(d) > 120:
            bad.append(f"team {name}: first docks vary from {min(d):.0f} to {max(d):.0f}")
    row("distance between allies", *(np.mean([P[n]["ally"] for n in t]) for t in teams))
    home, prizes = {0: [0, 0, 0], 1: [0, 0, 0]}, []
    for o, a, b in arrival(m, teams):
        if abs(a - b) <= contested * max(a, b):
            prizes.append((o, a, b))
        else:
            h = home[int(b < a)]
            h[0] += SUPPLY.get(o.name, 0); h[1] += o.name == "TechOilDerrick"; h[2] += o.name in TECH and o.name != "TechOilDerrick"
    for i, (label, limit) in enumerate((("own supplies", .05), ("own oil derricks", 0), ("own other tech", 0))):
        row(label, home[0][i], home[1][i], limit)
    cash = sum(SUPPLY.get(o.name, 0) for o, *_ in prizes)
    lines.append(f"contested: ${cash:,} of supplies, {sum(o.name in TECH for o, *_ in prizes)} tech")
    lead = 0
    for o, a, b in prizes:
        lead += (b - a) * (SUPPLY.get(o.name, 10000) / 10000)
        if o.name != "SupplyPileSmall":
            lines.append(f"   {o.name:24s}{a:10,.0f}{b:10,.0f}   {'A' if a < b else 'B'} first by {abs(a - b):.0f}")
    if prizes:
        w = lead / sum(SUPPLY.get(o.name, 10000) / 10000 for o, *_ in prizes)
        lines.append(f"on average {'A' if w > 0 else 'B'} is {abs(w):.0f} closer to contested prizes")
        if abs(w) > 250:
            bad.append(f"one side is {abs(w):.0f} closer to the contested prizes")
    lines.append(f"front {r['front']:.0f}")
    return lines, bad


def routes(m, a, b, block=22, limit=8, stretch=1.6):
    """Separate ways from point a to b: find the shortest, wall off its middle, repeat.
    [(length, middle point)]"""
    from scipy.sparse import csgraph
    from .analyze import graph
    ok, out = passable(m).copy(), []
    yy, xx = np.mgrid[:m.h, :m.w]
    s, e = (np.ravel_multi_index(snap(ok, *cell_of(m, *p)), ok.shape) for p in (a, b))
    while len(out) < limit:
        d, prev = csgraph.dijkstra(graph(ok), directed=False, indices=s, return_predecessors=True)
        if not np.isfinite(d[e]) or out and d[e] > stretch * out[0][0]:
            break
        path = [e]
        while path[-1] != s:
            path.append(prev[path[-1]])
        r, c = np.unravel_index(path[len(path) // 2], ok.shape)
        out.append((float(d[e]), ((c - m.border) * 10, (r - m.border) * 10)))
        for q in np.linspace(.35, .65, 7):
            r, c = np.unravel_index(path[int(len(path) * q)], ok.shape)
            ok &= np.hypot(yy - r, xx - c) > block
    return out
