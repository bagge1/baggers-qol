# Changelog (baggers-qol)

## Unreleased (after v0.2.0)

- Governor Placement: the wealth still lacking proximity is now counted over the locations a governor
  there would actually reach (its 80 proximity spread over terrain, rivers and sea), not over its area,
  and the player's Proximity Efficiency raises how much proximity those locations would get. Seats next
  to an existing governor no longer score high because of a neighbouring area. Tooltip line reworded.
- Bailiff Placement tooltip: first line is now the RGO goods and its value, e.g. "Gold: 64",
  coloured green (>= 66% of full green), yellow (33-66%) or red (< 33%). The other lines are unchanged.
- Bailiff Placement: RGO icons (raw goods markers) on the map, next to the production efficiency markers.
- Fort Placement: zone-of-control stripes are yellow (rgb 255 230 0), were green.
- Build panel blink fix (already in v0.2.0): our map mode is re-applied at once when the engine
  puts its `build` mode back, with a 0.1 s fallback (was a 0.3 s wait); no debug line.

No save impact.
