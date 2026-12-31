"""Lossless reader/writer for .map files.

Layouts follow the game source (GeneralsOnlineClient): WHeightMapEdit.cpp
saveToFile, WorldHeightMap.cpp Parse*, SidesList.cpp, PolygonTrigger.cpp and
DataChunk.cpp. Scripts are kept as raw bytes: they are nested chunks that refer
to the symbol table by id, so ids are never renumbered.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from . import refpack

BOOL, INT, REAL, ASCII, UNICODE = range(5)
CELL = 10.0            # world units per height-map cell
ZSCALE = CELL / 16.0   # world units per height step
CLIFF_LIMIT = 9.8      # a cell is a cliff when its corners differ by more
BLEND_FLAG = 0x7ADA0000


class Props(dict):
    """An ordered engine Dict: key -> (type, value). Plain access gives values."""

    def val(self, key, default=None):
        return self[key][1] if key in self else default

    @classmethod
    def of(cls, **kw):
        p = cls()
        for k, v in kw.items():
            p.put(k, v)
        return p

    def put(self, key, v, kind=None):
        if kind is None:
            kind = (self[key][0] if key in self else BOOL if isinstance(v, bool)
                    else INT if isinstance(v, int) else REAL if isinstance(v, float) else ASCII)
        self[key] = (kind, v)


class Reader:
    def __init__(self, data, syms, pos=0):
        self.d, self.syms, self.p = data, syms, pos

    def _u(self, fmt, n):
        v = struct.unpack_from(fmt, self.d, self.p)[0]
        self.p += n
        return v

    def i32(self): return self._u("<i", 4)
    def u32(self): return self._u("<I", 4)
    def u16(self): return self._u("<H", 2)
    def f32(self): return self._u("<f", 4)
    def u8(self): return self._u("<B", 1)

    def raw(self, n):
        v = self.d[self.p:self.p + n]
        if len(v) != n:
            raise ValueError("truncated map data")
        self.p += n
        return v

    def s(self): return self.raw(self.u16()).decode("latin-1")
    def ws(self): return self.raw(self.u16() * 2).decode("utf-16-le", "surrogatepass")
    def arr(self, dtype, n): return np.frombuffer(self.raw(np.dtype(dtype).itemsize * n), dtype).copy()
    def rest(self): return self.raw(len(self.d) - self.p)

    def props(self):
        out = Props()
        for _ in range(self.u16()):
            kt = self.u32()
            kind = kt & 255
            read = (self.u8, self.i32, self.f32, self.s, self.ws)[kind]
            v = read()
            out[self.syms[kt >> 8]] = (kind, v)
        return out


class Writer:
    def __init__(self, syms: "Symbols"):
        self.b, self.syms = bytearray(), syms

    def i32(self, *vs): self.b += struct.pack(f"<{len(vs)}i", *vs)
    def u32(self, v): self.b += struct.pack("<I", v)
    def u16(self, v): self.b += struct.pack("<H", v)
    def f32(self, *vs): self.b += struct.pack(f"<{len(vs)}f", *vs)
    def u8(self, *vs): self.b += bytes(vs)
    def raw(self, v): self.b += v
    def arr(self, a, dtype): self.b += np.asarray(a).astype(dtype).tobytes()

    def s(self, v):
        e = v.encode("latin-1")
        self.u16(len(e)); self.raw(e)

    def ws(self, v):
        e = v.encode("utf-16-le", "surrogatepass")
        self.u16(len(e) // 2); self.raw(e)

    def props(self, d):
        self.u16(len(d))
        for k, (kind, v) in d.items():
            self.u32(self.syms.id(k) << 8 | kind)
            (self.u8, self.i32, self.f32, self.s, self.ws)[kind](v)

    def chunk(self, name, version, body: "Writer"):
        self.u32(self.syms.id(name)); self.u16(version)
        self.i32(len(body.b)); self.raw(body.b)

    def sub(self): return Writer(self.syms)


class Symbols:
    def __init__(self, entries=()):
        self.entries = list(entries)                 # (name, id) in file order
        self.by_name = {n: i for n, i in self.entries}
        self.by_id = {i: n for n, i in self.entries}

    def __getitem__(self, i): return self.by_id[i]

    def id(self, name):
        if name not in self.by_name:
            i = max(self.by_id, default=0) + 1
            self.entries.insert(0, (name, i))        # the engine prepends
            self.by_name[name], self.by_id[i] = i, name
        return self.by_name[name]


@dataclass
class Obj:
    name: str
    x: float
    y: float
    z: float = 0.0
    angle: float = 0.0        # radians
    flags: int = 0
    props: Props = field(default_factory=Props)
    version: int = 3

    @property
    def waypoint(self): return self.props.val("waypointName") if "waypointID" in self.props else None


@dataclass
class TexClass:
    first: int
    count: int
    width: int
    name: str
    legacy: int = 0


@dataclass
class Trigger:
    name: str
    id: int
    points: list               # (x, y, z) ints
    water: bool = False
    river: bool = False
    river_start: int = 0
    layer: str = ""


@dataclass
class Side:
    props: Props
    builds: list = field(default_factory=list)


@dataclass
class RawChunk:
    name: str
    version: int
    data: bytes


class ZHMap:
    """height etc. are arrays indexed [y, x]; index 0 is the outer border edge.
    World coordinates start at the playable corner: x = (col - border) * 10."""

    def __init__(self):
        self.syms = Symbols()
        self.order: list = []      # chunk names (or RawChunk) in file order
        self.ver: dict = {}
        self.world, self.lighting = Props(), b""
        self.sides, self.teams, self.scripts = [], [], b""
        self.objects: list[Obj] = []
        self.triggers: list[Trigger] = []
        self.links: list = []
        self.tex, self.edge_tex = [], []
        self.edge_tiles = 0

    # -- reading -----------------------------------------------------------
    @classmethod
    def load(cls, path):
        return cls.parse(refpack.decompress(Path(path).read_bytes()))

    @classmethod
    def parse(cls, d):
        if d[:4] != b"CkMp":
            raise ValueError(f"not a map file (magic {d[:4]!r})")
        m = cls()
        p, ents = 8, []
        for _ in range(struct.unpack_from("<i", d, 4)[0]):
            n = d[p]
            ents.append((d[p + 1:p + 1 + n].decode("latin-1"), struct.unpack_from("<I", d, p + 1 + n)[0]))
            p += n + 5
        m.syms = Symbols(ents)
        for name, ver, data in _chunks(d, p, m.syms):
            f = getattr(m, "_r_" + name, None)
            if f is None or name in m.ver:
                m.order.append(RawChunk(name, ver, data))
                continue
            r = Reader(data, m.syms)
            m.ver[name] = ver
            f(r, ver)
            if r.p != len(data):
                raise ValueError(f"{name} v{ver}: {len(data) - r.p} bytes left over")
            m.order.append(name)
        return m

    def _r_HeightMapData(self, r, v):
        self.w, self.h = r.i32(), r.i32()
        self.border = r.i32() if v >= 3 else 0
        self.bounds = ([(r.i32(), r.i32()) for _ in range(r.i32())] if v >= 4
                       else [(self.w - 2 * self.border, self.h - 2 * self.border)])
        self.height = r.arr("u1", r.i32()).reshape(self.h, self.w)

    def _r_BlendTileData(self, r, v):
        if v < 6:
            raise ValueError(f"BlendTileData v{v} is older than this tool supports")
        shape, n = (self.h, self.w), r.i32()
        self.tile, self.blend, self.blend2, self.cliff_ndx = (r.arr("<i2", n).reshape(shape) for _ in range(4))
        self.cliff_bytes = (self.w + 1) // 8 if v == 7 else (self.w + 7) // 8
        self.cliff_bits = r.arr("u1", self.h * self.cliff_bytes) if v >= 7 else np.zeros(0, "u1")
        self.num_tiles, nb, nc = r.i32(), r.i32(), r.i32()
        for _ in range(r.i32()):
            a, b, c, leg = r.i32(), r.i32(), r.i32(), r.i32()
            self.tex.append(TexClass(a, b, c, r.s(), leg))
        self.edge_tiles = r.i32()
        self.edge_tex = [TexClass(r.i32(), r.i32(), r.i32(), r.s()) for _ in range(r.i32())]
        # (tile, horiz, vert, rdiag, ldiag, inverted, longdiag, edgeclass)
        self.blends = []
        for _ in range(nb - 1):
            self.blends.append((r.i32(), *r.raw(6), r.i32()))
            if r.u32() != BLEND_FLAG:
                raise ValueError("bad blend tile flag")
        self.cliffs = r.raw(38 * max(nc - 1, 0))      # some maps store 0, not 1
        self.num_cliffs = nc

    def _r_WorldInfo(self, r, v): self.world = r.props()

    def _r_SidesList(self, r, v):
        for _ in range(r.i32()):
            s = Side(r.props())
            for _ in range(r.i32()):
                b = [r.s(), r.s(), r.f32(), r.f32(), r.f32(), r.f32(), r.u8(), r.i32()]
                if v >= 3:
                    b += [r.s(), r.i32(), r.u8(), r.u8(), r.u8()]
                s.builds.append(b)
            self.sides.append(s)
        if v >= 2:
            self.teams = [r.props() for _ in range(r.i32())]
        self.scripts = r.rest()

    def _r_ObjectsList(self, r, v):
        for name, ver, data in _chunks(r.rest(), 0, self.syms):
            if name != "Object" or ver < 2:
                raise ValueError(f"unexpected {name} v{ver} in ObjectsList")
            q = Reader(data, self.syms)
            x, y, z, a, fl = q.f32(), q.f32(), q.f32(), q.f32(), q.i32()
            self.objects.append(Obj(q.s(), x, y, z, a, fl, q.props(), ver))

    def _r_PolygonTriggers(self, r, v):
        for _ in range(r.i32()):
            name = r.s()
            layer = r.s() if v >= 4 else ""
            tid = r.i32()
            water = bool(r.u8()) if v >= 2 else False
            river, rs = (bool(r.u8()), r.i32()) if v >= 3 else (False, 0)
            pts = [(r.i32(), r.i32(), r.i32()) for _ in range(r.i32())]
            self.triggers.append(Trigger(name, tid, pts, water, river, rs, layer))

    def _r_GlobalLighting(self, r, v): self.lighting = r.rest()

    def _r_WaypointsList(self, r, v): self.links = [(r.i32(), r.i32()) for _ in range(r.i32())]

    # -- writing -----------------------------------------------------------
    def dump(self) -> bytes:
        w = Writer(self.syms)
        for c in self.order:
            if isinstance(c, RawChunk):
                b = w.sub(); b.raw(c.data)
                w.chunk(c.name, c.version, b)
            else:
                b = w.sub()
                getattr(self, "_w_" + c)(b, self.ver[c])
                w.chunk(c, self.ver[c], b)
        head = bytearray(b"CkMp" + struct.pack("<i", len(self.syms.entries)))
        for n, i in self.syms.entries:
            e = n.encode("latin-1")
            head += bytes([len(e)]) + e + struct.pack("<I", i)
        return bytes(head + w.b)

    def save(self, path, compress=True):
        d = self.dump()
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_bytes(refpack.compress(d) if compress else d)

    def _w_HeightMapData(self, w, v):
        w.i32(self.w, self.h)
        if v >= 3: w.i32(self.border)
        if v >= 4:
            w.i32(len(self.bounds))
            for b in self.bounds: w.i32(*b)
        w.i32(self.height.size); w.arr(self.height, "u1")

    def _w_BlendTileData(self, w, v):
        w.i32(self.height.size)
        for a in (self.tile, self.blend, self.blend2, self.cliff_ndx): w.arr(a, "<i2")
        w.arr(self.cliff_bits, "u1")
        w.i32(self.num_tiles, len(self.blends) + 1, self.num_cliffs, len(self.tex))
        for t in self.tex:
            w.i32(t.first, t.count, t.width, t.legacy); w.s(t.name)
        w.i32(self.edge_tiles, len(self.edge_tex))
        for t in self.edge_tex:
            w.i32(t.first, t.count, t.width); w.s(t.name)
        for b in self.blends:
            w.i32(b[0]); w.u8(*b[1:7]); w.i32(b[7]); w.u32(BLEND_FLAG)
        w.raw(self.cliffs)

    def _w_WorldInfo(self, w, v): w.props(self.world)

    def _w_SidesList(self, w, v):
        w.i32(len(self.sides))
        for s in self.sides:
            w.props(s.props); w.i32(len(s.builds))
            for b in s.builds:
                w.s(b[0]); w.s(b[1]); w.f32(*b[2:6]); w.u8(b[6]); w.i32(b[7])
                if v >= 3:
                    w.s(b[8]); w.i32(b[9]); w.u8(*b[10:13])
        if v >= 2:
            w.i32(len(self.teams))
            for t in self.teams: w.props(t)
        w.raw(self.scripts)

    def _w_ObjectsList(self, w, v):
        for o in self.objects:
            b = w.sub()
            b.f32(o.x, o.y, o.z, o.angle); b.i32(o.flags); b.s(o.name); b.props(o.props)
            w.chunk("Object", o.version, b)

    def _w_PolygonTriggers(self, w, v):
        w.i32(len(self.triggers))
        for t in self.triggers:
            w.s(t.name)
            if v >= 4: w.s(t.layer)
            w.i32(t.id)
            if v >= 2: w.u8(t.water)
            if v >= 3: w.u8(t.river); w.i32(t.river_start)
            w.i32(len(t.points))
            for p in t.points: w.i32(*p)

    def _w_GlobalLighting(self, w, v): w.raw(self.lighting)

    def _w_WaypointsList(self, w, v):
        w.i32(len(self.links))
        for l in self.links: w.i32(*l)

    # -- helpers -----------------------------------------------------------
    def starts(self):
        """{player number: (x, y)} from the Player_N_Start waypoints."""
        out = {}
        for o in self.objects:
            n = o.waypoint or ""
            if n.startswith("Player_") and n.endswith("_Start") and n[7:-6].isdigit():
                out[int(n[7:-6])] = (o.x, o.y)
        return dict(sorted(out.items()))

    def cliff_mask(self):
        """True per cell where the engine's height rule makes a cliff."""
        z = self.height.astype(float) * ZSCALE
        c = np.stack([z[:-1, :-1], z[1:, :-1], z[:-1, 1:], z[1:, 1:]])
        out = np.zeros(self.height.shape, bool)
        out[:-1, :-1] = c.max(0) - c.min(0) > CLIFF_LIMIT
        return out

    def stored_cliffs(self):
        """Impassable flags as saved. The pathfinder uses these, not the heights,
        and map makers paint extra impassable cells into them."""
        if not self.cliff_bits.size:
            return self.cliff_mask()
        bits = np.unpackbits(self.cliff_bits.reshape(self.h, -1), axis=1, bitorder="little")[:, :self.w]
        return np.pad(bits, ((0, 0), (0, self.w - bits.shape[1]))).astype(bool)

    def pack_cliffs(self):
        """Recompute the stored cliff bits from the heights."""
        self.cliff_bits = np.packbits(self.cliff_mask(), axis=1, bitorder="little").ravel()
        self.cliff_bytes = (self.w + 7) // 8
        self.ver["BlendTileData"] = 8


def _chunks(d, p, syms):
    while p + 10 <= len(d):
        cid, ver, size = struct.unpack_from("<IHi", d, p)
        p += 10
        if size < 0 or p + size > len(d):
            raise ValueError("chunk overruns its parent")
        yield syms[cid], ver, d[p:p + size]
        p += size
