"""Learn facts from existing maps that this repo has no game assets for:
  - mean colour of each terrain texture, from World Builder's .tga previews
  - texture tile counts and object names known to work (used by the validator)
  - the usual skirmish sides/teams/lighting boilerplate
usage: learn_data.py MAP_DIR [MAP_DIR...]   (each map next to its same-named .tga)
"""
import collections, json, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image
from zhmap.mapfile import ZHMap

ROOT = Path(__file__).resolve().parent.parent

def one(f):
    try:
        m = ZHMap.load(f)
        tex = {t.name: (t.count, t.width) for t in m.tex}
        names = {o.name for o in m.objects}
        cols = []
        tga = next((p for p in (f.with_suffix(".tga"), f.with_suffix(".TGA")) if p.exists()), None)
        if tga:
            im = np.asarray(Image.open(tga).convert("RGB"), float)[::-1]
            H, W = im.shape[:2]
            cls = np.full(4096, -1)
            for i, t in enumerate(m.tex): cls[t.first:t.first + t.count] = i
            b, (bx, by) = m.border, m.bounds[0]
            c = cls[np.clip(m.tile[b:b + by, b:b + bx].astype(int) >> 2, 0, 4095)]
            for i, t in enumerate(m.tex):
                part = (c == i)
                ys = np.linspace(0, by, H + 1).astype(int); xs = np.linspace(0, bx, W + 1).astype(int)
                frac = np.add.reduceat(np.add.reduceat(part.astype(float), ys[:-1], 0), xs[:-1], 1)
                frac /= np.outer(np.diff(ys), np.diff(xs))
                pure = frac > .95
                if pure.sum() >= 12: cols.append((t.name, np.median(im[pure], 0).tolist(), int(pure.sum())))
        return tex, names, cols, m.lighting.hex()
    except Exception as e:
        return str(e)[:60]

if __name__ == "__main__":
    files = sorted(f for d in sys.argv[1:] for f in Path(d).rglob("*.map"))[:1400]
    tex, names, cols, light = {}, collections.Counter(), collections.defaultdict(list), collections.Counter()
    errs = collections.Counter()
    with ProcessPoolExecutor(8) as ex:
        for r in ex.map(one, files, chunksize=8):
            if isinstance(r, str): errs[r] += 1; continue
            for k, v in r[0].items(): tex.setdefault(k, collections.Counter())[v] += 1
            names.update(r[1]); light[r[3]] += 1
            for n, c, k in r[2]: cols[n].append(c)
    print(len(files), "maps; unreadable:", sum(errs.values()), errs.most_common(5))
    color = {k: [round(x) for x in np.median(v, 0)] for k, v in sorted(cols.items())}
    out = dict(textures={k: dict(count=v.most_common(1)[0][0][0], width=v.most_common(1)[0][0][1], color=color.get(k))
                         for k, v in sorted(tex.items())},
               objects=sorted(k for k, v in names.items() if v >= 3))
    (ROOT / "zhmap/data/known.json").write_text(json.dumps(out, indent=0))
    print(len(out["textures"]), "textures,", len(color), "with colour,", len(out["objects"]), "objects; lighting", [v for _, v in light.most_common(4)])
    (ROOT / "zhmap/data/lighting.hex").write_text(light.most_common(1)[0][0])
