"""Pick the most-played maps per mode and download them with the button on
https://www.radarvan.com/manage-maps (an ordinary, logged-out visitor flow).

usage: fetch_refs.py [N_PER_MODE] [--mode 2v2|3v3|4v4]
Needs refs/stats/ from radarvan_capture.py. Skips maps already downloaded.
"""
import argparse, json, re, urllib.parse
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
MODES = {4: "2v2", 6: "3v3", 8: "4v4"}

def slug(n): return re.sub(r"[^a-z0-9]+", "_", n.lower()).strip("_")

def pick(n):
    stats = json.loads((ROOT / "refs/stats/map_stats.json").read_text())["maps"]
    cap = {}
    for g in json.loads((ROOT / "refs/stats/maps_by_player_count.json").read_text()):
        for m in g["maps"]:
            cap[m.lower()] = (g["playerCount"], m)
    out = []
    for c, mode in MODES.items():
        ms = [m for m in stats if cap.get(m["mapName"].lower(), (0,))[0] == c]
        ms.sort(key=lambda m: -m["totalGames"])
        for rank, m in enumerate(ms[:n], 1):
            out.append(dict(mode=mode, rank=rank, games=m["totalGames"],
                            name=cap[m["mapName"].lower()][1], slug=slug(m["mapName"])))
    return out

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("n", nargs="?", type=int, default=8)
    ap.add_argument("--mode")
    a = ap.parse_args()
    maps = pick(a.n)
    (ROOT / "refs/index.json").write_text(json.dumps(maps, indent=1))
    with sync_playwright() as p:
        b = p.firefox.launch()
        page = b.new_page(accept_downloads=True)
        for m in maps:
            if a.mode and m["mode"] != a.mode: continue
            dest = ROOT / "refs/maps" / m["mode"] / f"{m['slug']}.map"
            if dest.exists(): continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            try:
                page.goto("https://www.radarvan.com/manage-maps?map=" + urllib.parse.quote(m["name"]))
                with page.expect_download(timeout=20000) as d:
                    page.get_by_role("button", name="Download .map").click(timeout=15000)
                d.value.save_as(dest)
                print("ok  ", m["mode"], m["games"], m["name"], dest.stat().st_size, flush=True)
            except Exception as e:
                print("FAIL", m["name"], str(e).splitlines()[0], flush=True)
        b.close()
