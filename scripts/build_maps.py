"""Build maps in parallel. usage: build_maps.py [maps/NAME.py ...]   (default: all)
Writes out/<Name>/ (.map, .tga, map.str) and out/<file>.png; building all also writes
out/zerohour-maps.zip, one folder per map."""
import importlib.util, sys, zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from zhmap import build
from zhmap.cli import HALVES
from zhmap.render import render
from zhmap.validate import validate
ROOT = Path(__file__).resolve().parent.parent

def one(p):
    spec = importlib.util.spec_from_file_location(p.stem, p)
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    m = mod.make()
    f = build.export(m, ROOT / "out", getattr(mod, "NAME", p.stem.replace("_", " ").title()))
    render(m, 3, teams=HALVES).save(ROOT / "out" / f"{p.stem}.png")
    err, warn = validate(m, HALVES)
    return "\n".join([f"{f.relative_to(ROOT)}: {'FAIL' if err else 'ok'}"] + [f"  error: {e}" for e in err] + [f"  warn:  {w}" for w in warn])

if __name__ == "__main__":
    ps = [Path(a).resolve() for a in sys.argv[1:]] or sorted((ROOT / "maps").glob("*.py"))
    with ProcessPoolExecutor(6) as ex:
        for r in ex.map(one, ps): print(r, flush=True)
    if not sys.argv[1:]:
        with zipfile.ZipFile(ROOT / "out/zerohour-maps.zip", "w", zipfile.ZIP_DEFLATED) as z:
            for f in sorted((ROOT / "out").glob("[[]zulu]*/*")):
                z.write(f, f.relative_to(ROOT / "out"))
