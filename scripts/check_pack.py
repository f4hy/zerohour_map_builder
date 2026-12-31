"""Round-trip every map under the given folders: parse, re-encode, compare bytes."""
import collections, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from zhmap import refpack
from zhmap.mapfile import ZHMap

def one(f):
    try:
        raw = refpack.decompress(f.read_bytes())
        return "ok" if ZHMap.parse(raw).dump() == raw else "DIFFERENT " + f.stem
    except Exception as e:
        return f"{type(e).__name__}: {e} | {f.stem}"

if __name__ == "__main__":
    files = sorted(f for d in sys.argv[1:] for f in Path(d).rglob("*.map"))
    with ProcessPoolExecutor(8) as ex:
        c = collections.Counter(ex.map(one, files, chunksize=8))
    print(len(files), "maps")
    for k, v in c.most_common(15): print(f"{v:5d}  {k}")
