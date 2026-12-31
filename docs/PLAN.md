# Plan

## Done
1. Reference set: top 8 maps each for 2v2, 3v3, 4v4 (`docs/reference-maps.md`).
2. Lossless map reader/writer, checked on 1,231 maps.
3. Analyser, renderer, validator, `zhmap` command.
4. Map builder with World Builder's blending rules.
5. Five 4v4 maps, listed in `docs/maps.md`.

## Next
1. **Load the maps in the game.** Nothing here has been run in the engine yet.
   Check: appears in the lobby, water and cliffs look right, units cross fords, causeways and
   ramps, vehicles fit down town alleys, roads join up, AI players build and attack, docks accept collectors.
2. Play it, record feedback in `docs/maps.md`, edit the script, rebuild.
3. As needed: bridges in the builder, 3-way texture blends, a diff
   command, real textures in the renderer.
