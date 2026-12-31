"""Create maps from scratch: terrain painting with engine-style blends, objects,
waypoints, water and the standard skirmish boilerplate."""
import json
import math
from pathlib import Path

import numpy as np

from .mapfile import ASCII, CELL, INT, UNICODE, Obj, Props, Side, Symbols, TexClass, Trigger, Writer, ZHMap

DATA = Path(__file__).parent / "data"
KNOWN = json.loads((DATA / "known.json").read_text())
_USA, _CHN, _GLA = "America", "China", "GLA"
FACTIONS = [_USA, _CHN, _GLA, *(_USA + g + "General" for g in ("AirForce", "Laser", "SuperWeapon")),
            *(_CHN + g + "General" for g in ("Tank", "Nuke", "Infantry")),
            *(_GLA + g + "General" for g in ("Demolition", "Toxin", "Stealth"))]


def new_map(cells_x, cells_y, border=30, textures=()):
    """Blank map. Heights are vertices, so the array is one larger than the
    cells: that makes 180-degree symmetry exact (see `rot180`)."""
    m = ZHMap()
    m.w, m.h, m.border = cells_x + 2 * border + 1, cells_y + 2 * border + 1, border
    m.bounds = [(cells_x, cells_y)]
    m.order = ["HeightMapData", "BlendTileData", "WorldInfo", "SidesList", "ObjectsList",
               "PolygonTriggers", "GlobalLighting", "WaypointsList"]
    m.ver = dict(zip(m.order, (4, 8, 1, 3, 3, 4, 3, 1)))
    shape = (m.h, m.w)
    m.height = np.full(shape, 72, "u1")
    m.tile, m.blend, m.blend2, m.cliff_ndx = (np.zeros(shape, "<i2") for _ in range(4))
    m.blends, m.cliffs, m.num_cliffs = [], b"", 1
    first = 0
    for t in textures:
        k = KNOWN["textures"][t]
        m.tex.append(TexClass(first, k["count"], k["width"], t))
        first += k["count"]
    m.num_tiles = first
    m.world = Props.of(weather=0, compression=1)
    m.lighting = bytes.fromhex((DATA / "lighting.hex").read_text())
    names = [("", ""), ("PlyrCivilian", "FactionCivilian")] + [("Skirmish" + f, "Faction" + f) for f in FACTIONS]
    for n, fac in names:
        p = Props.of(playerName=n, playerIsHuman=False)
        p.put("playerDisplayName", n or "Neutral", UNICODE)
        for k, v in (("playerFaction", fac), ("playerAllies", ""), ("playerEnemies", "")):
            p.put(k, v, ASCII)
        m.sides.append(Side(p))
        m.teams.append(Props.of(teamName="team" + n, teamOwner=n, teamIsSingleton=True))
    w = Writer(m.syms)
    lists = w.sub()
    for _ in m.sides:
        lists.chunk("ScriptList", 1, w.sub())
    w.chunk("PlayerScriptsList", 5, lists)
    m.scripts = bytes(w.b)
    return m


def grid(m, cells=False):
    """World x, y of every vertex (or cell centre)."""
    o = 0.5 if cells else 0.0
    return ((np.arange(m.w) + o - m.border) * CELL)[None, :], ((np.arange(m.h) + o - m.border) * CELL)[:, None]


# -- terrain textures ---------------------------------------------------------
def tile_index(m, cls):
    """Tile number per cell for a grid of texture classes (getTileNdxForClass)."""
    first = np.array([t.first for t in m.tex])[cls]
    width = np.array([t.width for t in m.tex])[cls]
    y, x = np.mgrid[:m.h, :m.w]
    return ((first + (x // 2) % width + width * ((y // 2) % width)) << 2) + 2 * (y & 1) + (x & 1)


def _shift(a, dy, dx):
    p = np.pad(a, 1, mode="edge")
    return p[1 + dy:1 + dy + a.shape[0], 1 + dx:1 + dx + a.shape[1]]


def _around(mask):
    s = {k: _shift(mask, *k) for k in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1))}
    sides = sum(s[k].astype(int) for k in ((1, 0), (-1, 0), (0, 1), (0, -1)))
    return s, sides, sum(v.astype(int) for v in s.values())


def blend_flags(up, dn, rt, lf, corner):
    """(horiz, vert, rightdiag, leftdiag, inverted, longdiag) for a cell being
    blended into from the given sides; corner is keyed (dy, dx)."""
    if up + dn + rt + lf == 2:
        # long diagonal: the source is opposite the two sides, then everything flips
        sx, sy = (-1 if rt else 1), (-1 if up else 1)
        return 0, 0, int(sx < 0), int(sx > 0), int(sy > 0), 1
    if rt or lf:
        return 1, 0, 0, 0, int(lf), 0
    if up or dn:
        return 0, 1, 0, 0, int(dn), 0
    dy, dx = next(k for k in ((-1, -1), (1, -1), (-1, 1), (1, 1)) if corner[k])
    return 0, 0, int(dx > 0), int(dx < 0), int(dy < 0), 0


def paint(m, cls):
    """Set textures from a class grid. Later classes in m.tex blend out over
    earlier ones, following World Builder's autoBlendOut."""
    cls = cls.astype(int).copy()
    n = len(m.tex)
    for _ in range(40):                       # fill notches that cannot be blended
        old = cls.copy()
        for k in range(1, n):
            s, sides, total = _around(cls == k)
            opposite = (sides == 2) & ((s[1, 0] & s[-1, 0]) | (s[0, 1] & s[0, -1]))
            cls[(cls < k) & ((sides > 2) | (total > 5) | opposite)] = k
        if (cls == old).all():
            break
    m.tile = tile_index(m, cls).astype("<i2")
    m.blend, m.blend2 = np.zeros(cls.shape, "<i2"), np.zeros(cls.shape, "<i2")
    ids = {}
    slot = lambda key: ids.setdefault(key, len(ids) + 1)
    near = [_around(cls == k) for k in range(n)]
    tiles = [tile_index(m, np.full(cls.shape, k)) for k in range(n)]
    above = np.array([(cls < k) & (near[k][2] > 0) for k in range(n)])
    for y, x in zip(*np.nonzero(above.any(0))):
        layers = []                           # up to two higher neighbours, strongest last (drawn on top)
        for k in np.nonzero(above[:, y, x])[0][-2:]:
            s = {d: int(v[y, x]) for d, v in near[k][0].items()}   # ints: numpy bools do not add up
            layers.append((int(tiles[k][y, x]), blend_flags(s[1, 0], s[-1, 0], s[0, 1], s[0, -1], s)))
        # Both layers of a cell must split along the same diagonal (blendSpecificTiles)
        diagonal = lambda f: f[2] or f[3]
        flip = lambda f: bool(f[2] and not f[4] or f[3] and f[4])
        force = lambda f: (*f[:4], f[4] | 2, f[5])
        if len(layers) == 2:
            (t1, f1), (t2, f2) = layers
            if diagonal(f1) and diagonal(f2) and flip(f1) != flip(f2):
                layers = layers[1:]
            elif flip(f1) and not diagonal(f2):
                layers[1] = t2, force(f2)
            elif flip(f2) and not diagonal(f1):
                layers[0] = t1, force(f1)
        for grid_, (t, f) in zip((m.blend, m.blend2), layers):
            grid_[y, x] = slot((t, *f, -1))
    m.blends = list(ids)
    return cls


# -- objects ------------------------------------------------------------------
def _props(owner, uid):
    p = Props.of(objectInitialHealth=100, objectEnabled=True, objectIndestructible=False,
                 objectUnsellable=False, objectPowered=True, objectRecruitableAI=True,
                 objectTargetable=False, originalOwner=owner, uniqueID=uid)
    p.put("objectLayer", "", ASCII)
    return p


def add(m, name, x, y, angle=0.0, owner="team"):
    """Place an object. Use owner='teamPlyrCivilian' for supplies, tech, buildings."""
    a = math.remainder(angle, 2 * math.pi)
    o = Obj(name, float(x), float(y), 0.0, a, 0, _props(owner, f"{name} {len(m.objects) + 1}"))
    m.objects.append(o)
    return o


def waypoint(m, name, x, y, label=None):
    wid = 1 + max((o.props.val("waypointID", 0) for o in m.objects), default=0)
    p = _props("team", name)
    p.put("waypointID", wid, INT)
    p.put("waypointName", name)
    if label:
        for i, v in enumerate((label, "", ""), 1):
            p.put(f"waypointPathLabel{i}", v, ASCII)
    m.objects.append(Obj("*Waypoints/Waypoint", float(x), float(y), props=p))
    return wid


def path(m, label, pts):
    """A linked waypoint path. The skirmish AI wants Center<n>, Flank<n>, Backdoor<n>."""
    ids = [waypoint(m, f"{label} {i}", x, y, label) for i, (x, y) in enumerate(pts, 1)]
    m.links += list(zip(ids, ids[1:]))


def area(m, name, pts, water_z=None):
    """A trigger area; with water_z (whole world units) it is a water surface."""
    tid = 1 + max((t.id for t in m.triggers), default=0)
    m.triggers.append(Trigger(name, tid, [(round(x), round(y), water_z or 0) for x, y in pts], water_z is not None))


def preview(m, path):
    """The 128x128 lobby thumbnail that sits next to the .map file."""
    from .render import render
    render(m, 1, markers=False).convert("RGBA").resize((128, 128)).save(path)


AUTHOR = "[zulu] Modus"


def credit(m, name, seconds=10):
    """Start-of-match caption with the map name and author, as a one-shot script of the
    civilian player. Returns the map.str text. The engine shows "MISSING: '<label>'"
    when map.str is absent, so the label is itself a readable credit."""
    label = f"{name} by {AUTHOR}"
    w = Writer(m.syms)
    script = w.sub()
    for t in ("Map credit", "", "", ""):
        script.s(t)
    script.u8(1, 1, 1, 1, 1, 0)                   # active, one-shot, easy, normal, hard, not a subroutine
    script.i32(0)
    true = w.sub(); true.i32(3); true.u32(m.syms.id("CONDITION_TRUE") << 8 | ASCII); true.i32(0)
    either = w.sub(); either.chunk("Condition", 4, true)
    script.chunk("OrCondition", 1, either)
    show = w.sub(); show.i32(139); show.u32(m.syms.id("SHOW_MILITARY_CAPTION") << 8 | ASCII); show.i32(2)
    for kind, i, text in ((10, 0, label), (0, seconds * 1000, "")):
        show.i32(kind, i); show.f32(0.0); show.s(text)
    script.chunk("ScriptAction", 2, show)
    lists = w.sub()
    for s in m.sides:
        one = w.sub()
        if s.props.val("playerName") == "PlyrCivilian":
            one.chunk("Script", 2, script)
        lists.chunk("ScriptList", 1, one)
    w.chunk("PlayerScriptsList", 5, lists)
    m.scripts = bytes(w.b)
    return f'{label}\r\n"{name}\\nby {AUTHOR}"\r\nEnd\r\n'


def export(m, folder, name):
    """Write folder/name/ with name.map, name.tga and map.str, the layout the game expects."""
    d = Path(folder) / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "map.str").write_bytes(credit(m, name).encode("cp1252"))
    m.save(d / f"{name}.map")
    preview(m, d / f"{name}.tga")
    return d / f"{name}.map"
