# zerohour_map_builder

Tools to inspect, analyse, render and generate C&C Generals Zero Hour maps, and the
maps we make with them. Maps are Python scripts in `maps/`: edit the script and
rebuild, never hand-edit a generated `.map`. Status and next steps: `docs/PLAN.md`.

## Commands
```
uv venv .venv --python 3.12 && uv pip install -e '.[dev]'   # setup
.venv/bin/python scripts/build_maps.py [maps/x.py]   # build + validate -> out/<Name>/, out/x.png, zip
.venv/bin/zhmap validate MAP...                  # engine and gameplay faults
.venv/bin/zhmap info MAP                         # per-player balance
.venv/bin/zhmap fair MAP                         # what teams 1-4 and 5-8 get, for uneven maps
.venv/bin/zhmap compare MAP...                   # markdown table across maps
.venv/bin/zhmap render MAP out.png --scale 3     # add --blocked to tint impassable ground
.venv/bin/python -m pytest -q -n 8               # tests, about a minute
```
Every map has a row and design notes in `docs/maps.md`, plus rules from play tests: read it before
designing, update it whenever a map is added or changed.
After changing a map: build, `validate`, `info`, then render and look at the PNG.
Reference maps are git-ignored. To fetch them again:
`scripts/radarvan_capture.py refs/stats map-stats manage-maps`, then `scripts/fetch_refs.py 8`.
These use the site as a logged-out visitor; the API itself needs a key.

## Layout
- `zhmap/mapfile.py` format reader/writer (`ZHMap`), `refpack.py` compression
- `zhmap/analyze.py` passability, distances, supplies; `validate.py`; `render.py`
- `zhmap/build.py` create maps: `new_map`, `paint`, `add`, `waypoint`, `path`, `area`, `export`
- `zhmap/design.py` `Canvas`: symmetry (half turn, quarter turn, or none with `sym=1` and `fit()`), buildings, town blocks, roads, AI routes.
  New maps use this; `maps/pinwheel_river.py` predates it
- `zhmap/fair.py` compares the two teams of a map whose sides differ
- `zhmap/data/` facts learned from about 1,200 maps by `scripts/learn_data.py`
- `scripts/check_pack.py DIR` round-trips every map in a folder; run it after touching `mapfile.py`

## Facts that are easy to get wrong
- Arrays are `[y, x]`, y points north. World = (index - border) * 10. Height step = 0.625.
- A cell is a cliff when its corners differ by more than 9.8 units, but the pathfinder
  uses the **stored** cliff flags. Call `m.pack_cliffs()` after changing heights.
- Water is a trigger area with a whole-number z; ground below it is impassable. Use 4 points.
- `new_map` arrays are cells + 1, so `a[::-1, ::-1]` is an exact 180-degree turn for heights.
  Cell data turns on `a[:-1, :-1]`.
- Diagonal texture edges need long-diagonal blends, and cells touching two higher textures use
  `blend2`; both layers must split along the same diagonal. `build.paint` handles this.
- Units step diagonally only if one of the two side cells is open (`analyze.graph`).
- Texture order in `new_map` is blend priority: later textures blend over earlier ones.
- Teams are always players 1-4 v 5-8. Pass `--halves` to `info`, `render`, `validate` for our maps;
  without it teams are guessed.
- With random starts the game always groups allies (`analyze.engine_splits` ports its solver).
- Map names start with `[zulu]`. `build.export` adds the credit caption and its `map.str`; without
  that file the game shows `MISSING: '<label>'`, so the label itself is a readable credit.
- `render` shows building footprints: red can be garrisoned, grey cannot. Building sizes come from
  `scripts/learn_objects.py`. Bridges are object pairs flagged 16, 32 on
  level banks (`Canvas.bridge`). Roads join only where segment ends coincide.
- Supplies, tech and buildings need `owner="teamPlyrCivilian"`.
- Starts are waypoints `Player_1_Start`...; AI attackers follow paths `Center<n>`, `Flank<n>`,
  `Backdoor<n>` INTO base n (last point nearest the base); also areas `InnerPerimeter<n>`, `OuterPerimeter<n>`.
- Only use textures and objects in `data/known.json`; others may not exist in the game.
- Dock 30,000, pile 11,250, small pile 3,750 (75 per box).

## Related repos
- `../GeneralsOnlineClient` game source. Format: `WHeightMapEdit.cpp` (`saveToFile`),
  `WorldHeightMap.cpp`, `SidesList.cpp`, `PolygonTrigger.cpp`. INIs: `assets/Data/INI`.
  Terrain textures are not included.
- `../mapparse` Go map parser, a useful second opinion: `mapparse -json MAP`.
