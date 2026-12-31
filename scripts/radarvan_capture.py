"""Open radarvan pages as an ordinary visitor and save the JSON the pages load.

usage: radarvan_capture.py OUTDIR PAGE [PAGE...]     e.g. refs/stats map-stats manage-maps
"""
import json, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
with sync_playwright() as p:
    b = p.firefox.launch()
    page = b.new_page()
    def on_response(r):
        if "/api/" in r.url and "json" in r.headers.get("content-type", ""):
            name = re.sub(r"[^\w.-]+", "_", r.url.split("/api/")[1]).strip("_")[:120]
            try:
                (out / f"{name}.json").write_text(json.dumps(r.json(), indent=1))
                print(r.status, name)
            except Exception as e:
                print("skip", name, e)
    page.on("response", on_response)
    for path in sys.argv[2:]:
        page.goto(f"https://www.radarvan.com/{path}", wait_until="networkidle", timeout=45000)
        print("==", path, page.title())
        print(page.inner_text("body")[:1200])
    b.close()
