# Our maps

Design record for every map in `maps/`. **Add a row and a section for each new map, and
update them when a map changes.** Numbers come from `zhmap compare out/*/*.map`.
All are 4v4 by [zulu] Modus. All but Breakwater are exactly symmetric.

| Map | Theme | Size | Layout | $/player | Docks | Oil | Front | Openness | Garrisons |
|---|---|---|---|---|---|---|---|---|---|
| [zulu] Frostbite Shelf | snow | 4400x4400 | two high shelves over a diagonal frozen valley | 42,188 (low) | 10 | 8 | 520 | tight | 20 |
| [zulu] Lantern Crossing | Chinese town | 4200x4200 | two players per corner around a central town | 60,000 (medium) | 16 | 8 | 2,310 | open edges, dense middle | 64 |
| [zulu] Pinwheel River | temperate river | 4800x4000 | S-shaped river, five ways across | 67,500 (medium) | 16 | 8 | 1,660 | medium | 4 |
| [zulu] Meridian City | urban | 5600x3400 | west v east over a canal with three bridges | 82,500 (high) | 20 | 8 | 1,180 | street fighting | 130 |
| [zulu] Sirocco Basin | desert | 4800x4400 | facing arcs over open dunes | 95,625 (highest) | 24 | 10 | 2,900 | very open | 50 |
| [zulu] Breakwater | harbour city | 5200x5200 | **asymmetric** siege: port in the south-east, attackers in an arc inland | 53,438 (medium) | 13 | 7 | 970 | open inland, tight at the city | 79 |

Front is the narrowest total width between the teams. The 4v4 reference maps run
480-1,830 and 45,000-75,938 per player.

## Design decisions

**Frostbite Shelf.** Poor and defensive: three staggered ramps per shelf, each with a bunker.
Two docks, two five-crate clusters, four oils and the reinforcement pad are down in the
valley, so teams must leave the shelf to grow. A hamlet surrounds each forward oil.

**Lantern Crossing.** Every corner is the same, turned 90 degrees, because the game may put
teams west v east or north v south. The town is the prize: four docks on the plaza and an
oil in each block. Buildings follow a loose grid, as in a planned town.

**Pinwheel River.** Everyone's right flank is forward and left flank is back. The island has
two docks, two oils and the refinery. Crate clusters pull players into the edge lanes.

**Meridian City.** Rich, but the canal funnels everything over three wide bridges, with the
only hospital on the middle one. Every city block holds a dock, oil or crates.

**Sirocco Basin.** The richest and most open, for large armies. Only buttes give cover.
Each village holds a dock, an oil and six crates, halfway between the teams.

**Breakwater.** The first map with different sides, asked for by the group: a place that makes
sense, not a mirror image. Modelled on Coastal Defence (one dock near each base, prizes between
the teams, roads that link places). Players 1-4 defend a port ringed by hills and a tidal inlet;
5-8 attack from inland. Five ways in: coast road, rail pass, highway, bridge (can be destroyed)
and causeway. Each side owns six docks and two oils. Between them lie one dock, two five-crate
clusters, three oils and the hospital, all about equally far from both. Defenders get choke
points and close allies; attackers get space, slightly higher ground and choice of target.

## Rules learned from play tests
- Crates come in clusters worth 15,000 or more (four small piles), never one or two alone.
- Buildings need a prize among them (dock, crates, oil, hospital) or everyone avoids them.
- Turn buildings and place them irregularly (`Canvas.village`). Only formal towns may
  follow a loose grid (`Canvas.town_block` with `jitter`).
- Allies always start together: the game spaces enemies as far apart as it can, then groups
  each team. Cross-spawn layouts do not work. `zhmap info` lists the splits it can pick.
- Sides may differ if what they get is equal: money, oil, travel distances, building room and
  reach to contested prizes. `Canvas(sym=1)` with `fit()` places by distance; `zhmap fair` checks.
  Terrain advantages are not measured, so these maps need more play tests, with sides swapped.
- Bridges and main crossings: 360 or wider.
- Light: use afternoon (`time=2`). Morning turns snow into sand, evening is too dark to read.
- No ruler-straight shapes: warp ramps, fords and worn ground. Park cars at the kerb.
- Names start with `[zulu]`, and a caption credits [zulu] Modus at the start.

`zhmap validate` checks the crate, building and team-split rules.

## Feedback log
- **Developer playtest of the first versions** (15 headless 8-AI games, in-game screenshots).
  Good: every expected route, dock and tech building was used on all five maps. Fixed: morning
  and evening light, sawtooth diagonal texture edges (a blending bug, all maps), hard edges where
  three textures meet, boxy ramps and fords, cars in the road, `graph()` leaking through
  diagonal walls. Open: north won 3 of 3 on Pinwheel and east 3 of 3 on Lantern. Both maps are
  exactly symmetric, so rerun with sides swapped. Faint seams between Meridian road pieces.
  Harmless and left alone: empty sealed ridge tops.
- **Round 1, all five maps:** lone crates, buildings in grids, nothing to fight for in the
  towns, narrow bridges on Meridian, no hospital, cross-spawn on Lantern impossible. All
  addressed above. AI attack routes also ran the wrong way round and were fixed.
