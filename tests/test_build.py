"""The builder must agree with World Builder, and generated maps must be sound."""
import copy
import functools
import importlib.util
from pathlib import Path

import numpy as np
import pytest

from zhmap import build
from zhmap.analyze import cell_of, engine_splits, fields, passable, snap
from zhmap.cli import HALVES
from zhmap.mapfile import ZHMap
from zhmap.validate import validate

ROOT = Path(__file__).parent.parent
REFS = sorted((ROOT / "refs/maps").rglob("*.map"))


def class_grid(m):
    lut = np.full(4096, -1)
    for i, t in enumerate(m.tex):
        lut[t.first:t.first + t.count] = i
    return lut, lut[m.tile >> 2]


@pytest.mark.parametrize("path", REFS, ids=lambda p: p.stem)
def test_tiles_and_blends_match_world_builder(path):
    """Two-texture cells in real maps: our flags must equal the saved ones."""
    m = ZHMap.load(path)
    lut, cls = class_grid(m)
    inner = np.zeros(cls.shape, bool); inner[2:-2, 2:-2] = True
    same = build.tile_index(m, np.maximum(cls, 0)) == m.tile
    assert same[inner & (cls >= 0)].mean() > .98
    info = np.array([(0,) * 8] + m.blends)
    over = np.where(m.blend > 0, lut[info[m.blend, 0] >> 2], -1)
    good = total = 0
    for k in range(len(m.tex)):
        # judge only cells whose blend and whole neighbourhood involve just k and one other class
        s, sides, tot = build._around(cls == k)
        pick = inner & (over == k) & (cls != k) & (m.blend2 == 0) & (tot > 0) & (sides < 3)
        ys, xs = np.nonzero(pick)
        for y, x in list(zip(ys, xs))[:400]:
            block = cls[y - 1:y + 2, x - 1:x + 2]
            if len(np.unique(block)) != 2:
                continue
            t = ZHMap(); t.w = t.h = 5; t.tex = m.tex[:1] * 2
            small = (cls[y - 2:y + 3, x - 2:x + 3] == k).astype(int)
            up, dn, rt, lf = small[3, 2], small[1, 2], small[2, 3], small[2, 1]
            if up + dn + rt + lf == 2 and (up == dn):
                continue
            diag = small[1::2, 1::2].sum()
            if up + dn + rt + lf == 0 and diag != 1:
                continue
            total += 1
            good += tuple(info[m.blend[y, x], 1:7]) == build.blend_flags(up, dn, rt, lf, {(dy, dx): small[2 + dy, 2 + dx] for dy in (-1, 1) for dx in (-1, 1)})
    if total > 50:
        assert good / total > .9, f"{good}/{total}"


@functools.cache
def _made(p):
    spec = importlib.util.spec_from_file_location(p.stem, p)
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod.make()


def load(p):
    """The built map; each script runs once per process, tests get their own copy."""
    return copy.deepcopy(_made(p))


@pytest.mark.parametrize("path", sorted((ROOT / "maps").glob("*.py")), ids=lambda p: p.stem)
def test_generated_map(path):
    m = load(path)
    raw = m.dump()
    assert ZHMap.parse(raw).dump() == raw
    err, warn = validate(m, HALVES)
    assert not err and not warn                    # includes the fairness report for both teams
    if "sym=1" in path.read_text():
        return
    assert (m.height == m.height[::-1, ::-1]).all()
    c = m.stored_cliffs()[:-1, :-1]
    assert (c == c[::-1, ::-1]).all()
    X, Y = (v * 10 for v in m.bounds[0])
    at = {(o.name, round(o.x), round(o.y)) for o in m.objects if not o.waypoint}
    lost = [a for a in at if not any((a[0], round(X - a[1]) + i, round(Y - a[2]) + j) in at for i in (-1, 0, 1) for j in (-1, 0, 1))]
    assert not lost
    if "sym=4" in path.read_text():
        assert (m.height == np.rot90(m.height)).all()


@pytest.mark.parametrize("path", sorted((ROOT / "maps").glob("*.py")), ids=lambda p: p.stem)
def test_ai_routes(path):
    """Every AI player has its three paths, on ground units can stand on."""
    m = load(path)
    ok = passable(m)
    labels = {}
    for o in m.objects:
        if o.waypoint and (l := o.props.val("waypointPathLabel1")):
            labels.setdefault(l, []).append(snap(ok, *cell_of(m, o.x, o.y), radius=3))
    assert set(labels) == {f"{k}{n}" for k in ("Center", "Flank", "Backdoor") for n in range(1, 9)}
    assert all(p is not None for pts in labels.values() for p in pts)
    for l, pts in labels.items():                  # attackers' way in: ends at the base it is named after
        r, c = cell_of(m, *m.starts()[int(l[-1])])
        d = [np.hypot(p[0] - r, p[1] - c) for p in pts]
        assert d[-1] < 45 and d[0] > d[-1]


def test_painted_diagonal():
    """A 45-degree edge needs long-diagonal blends on its inner steps, or it renders as a sawtooth."""
    m = build.new_map(20, 20, 5, ["SnowType5", "DirtSnowType1"])
    y, x = np.mgrid[:m.h, :m.w]
    build.paint(m, (x > y).astype(int))
    info = [(0,) * 8] + m.blends
    step = [info[m.blend[i, i]] for i in range(5, 20)]
    assert all(f[1:7] == build.blend_flags(0, 1, 1, 0, {}) and f[6] for f in step)


@pytest.mark.parametrize("path", REFS[:4] + sorted((ROOT / "maps").glob("*.py")), ids=lambda p: p.stem)
def test_two_blend_layers_share_a_diagonal(path):
    m = load(path) if path.suffix == ".py" else ZHMap.load(path)
    info = [(0,) * 8] + m.blends
    flip = lambda f: bool(f[5] & 2 or f[3] and not f[5] & 1 or f[4] and f[5] & 1)
    both = [(info[a], info[b]) for a, b in zip(m.blend[m.blend2 > 0], m.blend2[m.blend2 > 0])]
    assert both and np.mean([flip(a) == flip(b) for a, b in both]) > (.999 if path.suffix == ".py" else .9)


def test_diagonal_wall_blocks():
    from zhmap.analyze import graph
    from scipy.sparse import csgraph
    ok = ~np.eye(6, dtype=bool)
    assert csgraph.connected_components(graph(ok), directed=False)[1].reshape(6, 6)[0, 5] != csgraph.connected_components(graph(ok), directed=False)[1].reshape(6, 6)[5, 0]


def test_fairness_report_notices_a_missing_dock():
    from zhmap.fair import report
    m = load(ROOT / "maps/pinwheel_river.py")
    assert not report(m, HALVES)[1]
    m.objects.remove(next(o for o in m.objects if o.name == "SupplyDock"))
    assert any("supplies" in b for b in report(m, HALVES)[1])


def test_breakwater_ways_in():
    """Each of the five ways into the city must work with the other four closed."""
    spec = importlib.util.spec_from_file_location("bw", ROOT / "maps/breakwater.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    m = load(ROOT / "maps/breakwater.py")
    ok, S = passable(m), m.starts()
    y, x = (np.mgrid[:m.h, :m.w] - m.border + .5) * 10
    a, r = mod.polar(x, y)
    for name, (lo, hi) in mod.WAYS_IN.items():
        only = ok & ~((abs(r - mod.RING) < 70) & ~((a > lo) & (a < hi)))
        d = fields(m, only, [S[5]])[0]
        assert all(np.isfinite(d[cell_of(m, *S[n])]) for n in (1, 2, 3, 4, 8)), f"{name} is shut"


def test_credit(tmp_path):
    path = ROOT / "maps/pinwheel_river.py"
    f = build.export(load(path), tmp_path, "[zulu] Test")
    m = ZHMap.load(f)
    label = b"[zulu] Test by [zulu] Modus"
    assert f.name == "[zulu] Test.map" and label in m.scripts
    assert ZHMap.parse(m.dump()).scripts == m.scripts
    assert (f.parent / "map.str").read_bytes() == label + b'\r\n"[zulu] Test\\nby [zulu] Modus"\r\nEnd\r\n'


def test_spawn_solver_on_references():
    """Twilight Flame is a plain two-sided map: exactly one split."""
    p = next((p for p in REFS if p.stem == "twilight_flame"), None)
    if not p:
        pytest.skip("references not fetched")
    assert len(engine_splits(ZHMap.load(p))) == 1
