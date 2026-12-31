# Plan

## Done
1. Reference set: top 8 maps each for 2v2, 3v3, 4v4 (`docs/reference-maps.md`).
2. Lossless map reader/writer, checked on 1,231 maps.
3. Analyser, renderer, validator, `zhmap` command.
4. Map builder with World Builder's blending rules.
5. First 4v4 map: Pinwheel River (`maps/pinwheel_river.py`).

## Next
1. **Load Pinwheel River in the game.** Nothing here has been run in the engine yet.
   Check: appears in the lobby, water and cliffs look right, units cross both fords
   and the island causeways, AI players build and attack, docks accept collectors.
2. Play it, note what is wrong, edit the script, rebuild.
3. As needed: roads and bridges in the builder, 3-way texture blends, a diff
   command, object footprint checks, real textures in the renderer.
