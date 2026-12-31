"""zhmap command line: info, render, compare, validate."""
import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from .analyze import analyze, engine_splits
from .mapfile import ZHMap


def _an(path, teams=None):
    return analyze(ZHMap.load(path), teams)


HALVES = ([1, 2, 3, 4], [5, 6, 7, 8])       # how every map in maps/ numbers its teams


def info(a):
    r = _an(a.map, HALVES if a.halves else None)
    print(f"{Path(a.map).stem}: {r['size'][0]}x{r['size'][1]}  teams {r['teams'][0]} vs {r['teams'][1]}")
    print("random starts give: " + "  or  ".join(f"{x} v {y}" for x, y in engine_splits(ZHMap.load(a.map))))
    print(f"open {r['open']:.0%}  water {r['water']:.0%}  relief {r['relief']:.0f}  front {r['front']:.0f}  garrisons {r['garrisons']}  bridges {r['bridges']}  objects {r['objects']}")
    print(f"supplies ${r['cash_total']:,} ({r['docks']} docks)  by side {r['cash_side']}")
    print(f"tech {r['tech']}  by side {r['tech_side']}")
    print(" P team      x     y  dock1  dock2  cash<900  closest$  build  ally  enemy")
    for p in r["players"]:
        print(f"{p['num']:2d}    {'AB'[p['team']]} {p['x']:6.0f}{p['y']:6.0f} {p['first_dock']:6.0f} {p['second_dock']:6.0f} "
              f"{p['cash_near']:9,} {p['cash_closest']:9,.0f} {p['build']:6.0%} {p['ally']:5.0f} {p['enemy']:6.0f}")


HEAD = ["map", "size", "cash/player", "docks", "oil", "other tech", "dock1", "dock2", "cash<900", "build", "ally", "enemy", "front", "open", "water", "garrisons", "dock1 spread"]


def row(path):
    r = _an(path, HALVES if "/out/" in str(Path(path).resolve()) else None)
    pl = r["players"]
    med = lambda k: float(np.median([p[k] for p in pl]))
    oil = r["tech"].get("TechOilDerrick", 0)
    d1 = [p["first_dock"] for p in pl]
    return [Path(path).stem, f"{r['size'][0]}x{r['size'][1]}", f"{r['cash_total'] / len(pl):,.0f}", r["docks"], oil,
            sum(r["tech"].values()) - oil, *(f"{med(k):,.0f}" for k in ("first_dock", "second_dock", "cash_near")),
            f"{med('build'):.0%}", f"{med('ally'):.0f}", f"{med('enemy'):.0f}", f"{r['front']:.0f}",
            f"{r['open']:.0%}", f"{r['water']:.0%}", r["garrisons"], f"{max(d1) - min(d1):.0f}"]


def compare(a):
    with ProcessPoolExecutor(6) as ex:
        rows = list(ex.map(row, a.maps))
    print("| " + " | ".join(HEAD) + " |\n|" + "---|" * len(HEAD))
    for r in rows:
        print("| " + " | ".join(map(str, r)) + " |")


def render_cmd(a):
    from .render import render
    m = ZHMap.load(a.map)
    img = render(m, a.scale, not a.plain, (HALVES if a.halves else analyze(m)["teams"]) if not a.plain else None, a.blocked)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    img.save(a.out)


def validate_cmd(a):
    from .validate import validate
    bad = 0
    for p in a.maps:
        errs, warns = validate(ZHMap.load(p), HALVES if a.halves else None)
        bad += bool(errs)
        print(f"{p}: {'FAIL' if errs else 'ok'}")
        for e in errs: print("  error:", e)
        for w in warns: print("  warn: ", w)
    raise SystemExit(bool(bad))


def fair_cmd(a):
    from .fair import report, routes
    m = ZHMap.load(a.map)
    lines, bad = report(m, HALVES)
    print("\n".join(lines))
    mid = [np.mean([m.starts()[n] for n in t], axis=0) for t in HALVES]
    print("separate routes between the teams (length, middle):", *(f"{d:,.0f} at {x},{y};" for d, (x, y) in routes(m, *mid)))
    print("fair" if not bad else "NOT FAIR: " + "; ".join(bad))


def main():
    ap = argparse.ArgumentParser(prog="zhmap", description=__doc__)
    sub = ap.add_subparsers(required=True)
    s = sub.add_parser("info", help="per-player balance report"); s.add_argument("map"); s.set_defaults(f=info)
    s = sub.add_parser("compare", help="markdown table over many maps"); s.add_argument("maps", nargs="+"); s.set_defaults(f=compare)
    s = sub.add_parser("render", help="top-down PNG"); s.add_argument("map"); s.add_argument("out")
    s.add_argument("--scale", type=int, default=2); s.add_argument("--plain", action="store_true", help="no markers")
    s.add_argument("--blocked", action="store_true", help="tint impassable cells"); s.set_defaults(f=render_cmd)
    s = sub.add_parser("validate", help="check a map for engine and gameplay faults"); s.add_argument("maps", nargs="+"); s.set_defaults(f=validate_cmd)
    for name in ("info", "render", "validate"):
        sub.choices[name].add_argument("--halves", action="store_true", help="teams are 1-4 v 5-8, do not guess")
    s = sub.add_parser("fair", help="compare what teams 1-4 and 5-8 get"); s.add_argument("map"); s.set_defaults(f=fair_cmd)
    a = ap.parse_args()
    a.f(a)
