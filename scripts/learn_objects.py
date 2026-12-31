"""Object footprints and garrison flags from the game INIs, for names in known.json.
usage: learn_objects.py [INI_OBJECT_DIR]   -> zhmap/data/objects.json"""
import json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
src = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT.parent / "GeneralsOnlineClient/assets/Data/INI/Object"
known = set(json.loads((ROOT / "zhmap/data/known.json").read_text())["objects"])
out = {}
for f in sorted(src.rglob("*.ini")):
    cur = None
    for line in f.read_text("latin-1").splitlines():
        line = line.split(";")[0].rstrip()
        if m := re.match(r"\s*(Object|ObjectReskin|ChildObject)\s+(\S+)\s*(\S+)?\s*$", line):
            if m[1] == "Object" and line[0].isspace(): continue
            cur = m[2]
            base = out.get(m[3], {}) if m[1] != "Object" else {}
            out[cur] = dict(base)
        elif cur and (m := re.match(r"\s*(Geometry|GeometryMajorRadius|GeometryMinorRadius|GeometryHeight|KindOf|Behavior)\s*=\s*(.+)", line)):
            o, k, v = out[cur], m[1], m[2].strip()
            if k == "Geometry": o["shape"] = v.split()[0].upper()
            elif k == "GeometryMajorRadius": o["major"] = float(v.split()[0])
            elif k == "GeometryMinorRadius": o["minor"] = float(v.split()[0])
            elif k == "GeometryHeight": o["height"] = float(v.split()[0])
            elif k == "KindOf": o["kind"] = v.split()
            elif "GarrisonContain" in v: o["garrison"] = True
res = {}
for n in sorted(known & out.keys()):
    o = out[n]
    k = set(o.pop("kind", []))
    o["structure"] = "STRUCTURE" in k
    res[n] = o
(ROOT / "zhmap/data/objects.json").write_text(json.dumps(res, indent=0))
print(len(res), "of", len(known), "known objects;", sum("garrison" in o for o in res.values()), "garrisonable")
