# Governor placement map modes

Shows how good each location is as a governor seat (Local Governor / Naval Governor,
`local_proximity_source = 80`). Part 1: a **static** score from terrain, rivers, sea and
raw materials, generated once. Part 2 (live, `script_values/qol_governor_live.txt`, changed 2026-12-09): static score x seat factor x
square root (since 2026-12-09, Newton's method in `qol_governor_area_gap_sqrt`) of the **reach gap** (`qol_governor_reach_gap`, since 2026-12-10, GENERATED in `qol_governor_reach.txt`): the sum over own integrated / core locations that the seat's 80 proximity actually reaches (same Dijkstra as the score, proximity cost D rounded to 10, bucket values `qol_gg0` .. `qol_gg80`) of wealth (`location_potential_tax_base`) x (min(80 - D / efficiency, 50) - proximity) / 50, efficiency = 1 + the player's Proximity Efficiency (`global_distance_from_capital_speed_propagation`, `qol_governor_efficiency_factor`). Until 2026-12-10 the gap was summed over the seat's area, which counted wealth the seat does not reach and missed the neighbouring areas it does (seats next to an existing governor scored high). 50 = `qol_governor_gap_threshold` (2026-12-09, was 80), where seat factor =
max(0, 80 - proximity at the seat)/80 and 80 = the governor's own proximity (`qol_governor_source`,
vanilla `local_proximity_source = 80`). A seat that already has 80+ proximity (near the capital or an
existing governor, high control) scores 0, and locations in the area with 50+ proximity no longer count as lacking. Divided by the country's best (country var `qol_governor_max`, humans monthly + game start
+ when the Build panel opens a Local / Naval Governor (`qol_governor_refresh_max`), `qol_update_governor_max`), so exactly one location shows 100%. In the Local / Naval Governor build modes 100% is instead the best location where that governor can be built now (`qol_governor_max_local` / `_naval`, `qol_governor_live_local` / `_naval`, 2026-12-09). Tooltip percentage green above 80%. Only own locations are coloured. Map modes refresh on `Month` only (performance, 2026-12-09).
Only new files, no vanilla overrides; save impact: one country variable (harmless if removed).

| File | What |
|---|---|
| `in_game/gfx/map/map_modes/qol_governor_map.txt` | `qol_governor` (economy map mode) + hidden `qol_build_local_governor` / `qol_build_naval_governor` |
| `in_game/gui/zz_qol_build_location_panel.gui` | build panel hook (see BUILD_MODES.md) switches to the hidden modes while placing a Local/Naval Governor. The old scripted-widget hook (`PushMapModeOverride`) is parked in `docs/old_governor_hook_2026-12-08/` |
| `in_game/common/scripted_guis/qol_governor_map.txt` | which building the build mode is placing |
| `in_game/common/scripted_triggers/qol_governor_map.txt` | can a Local / Naval Governor go here now (mirrors vanilla location_potential + city rank) |
| `in_game/common/script_values/qol_governor_score.txt` | GENERATED score 0..1 per location |
| `in_game/common/script_values/qol_governor_reach.txt` | GENERATED reach gap: per seat the locations it reaches (~412k references, ~15 MB) |
| `in_game/localization/english/qol_governor_map_l_english.yml` | texts |
| `main_menu/gfx/interface/icons/map_modes/qol_governor.dds` | map mode icon (copy of vanilla proximity icon) |
| `tools/gen_governor_map.py` | generator (`python tools/gen_governor_map.py [--vanilla <game/in_game>]`, needs Pillow + numpy, ~1 min) |

## Score

For each ownable land location, a Dijkstra from the seat with 80 proximity, cost per hop
(EU5 wiki "Control", 1.1; cost does not depend on distance):

- land -> land: 40, 12 with a river on the shared border; / (1 + proximity speed) of the
  **destination** (topography + vegetation, vegetation ignored along rivers, plateau->plateau
  free), floor 0.25 (= x4). August: assume destination; `TERRAIN_MODE` can be `origin` / `both`.
- land <-> sea: 40 (12 with river) / (1 + natural harbor suitability).
- sea -> sea: 0.8 x 5 + 0.2 x 30 = 10 (maritime presence 80 %), lakes 5. Straits like sea.
- wastelands / impassable: blocked. Roads, development, borders, capital: ignored.

reach = sum(proximity / 80) over reached ownable land; rgo = same weighted by raw material
default price / world average. raw = 0.5 x reach / median + 0.5 x rgo / median.
Score = percentile rank of raw among all ownable land (0.70 = better than 70 % of the world),
rounded to 0.05 (so a whole province with one value is one line). A linear scale against the
top 1 % (first version) put Stockholm at 0.25 because sea hubs and the Congo basin are
extreme outliers.

Tunables at the top of the generator: `MARITIME_PRESENCE`, `WEIGHT_REACH`, `TERRAIN_MODE`,
`MIN_RIVER_PIXELS`. Debug one location: `python tools/gen_governor_map.py --explain stockholm`.

## Performance

Reach file (2026-12-10): ~15 MB, 20.9k seats, on average 20 reached locations each (median 15, max 157). Load time and memory not measured in game. One seat costs the tree lookup plus one `qol_ggD` per reached location.

The script value is a nested if/else_if (sub-continent > region > area > province >
location), ~1.7 MB, ~33k lines. One location costs roughly 30-60 trigger checks; it is only
evaluated when the map mode colours refresh (opening it, monthly in build mode). Load time
cost: parsing one 1.6 MB file.

## Unverified until tested

- Reach gap (2026-12-10): `add=location:x.qol_ggD` (script value through a database link) in a script value, `scope:player.modifier:global_distance_from_capital_speed_propagation`, and efficiency as cost / (1 + efficiency) (the game adds it to each hop's terrain speed). Reach is listed only up to the generator's 80, so efficiency does not add locations further out.
- The 100% reference (`qol_governor_max`) only exists after the first monthly pulse for a country switched to with `tag` (2026-12-10: all 100% until then). Normal games set it at game start.

- River detection: a border counts as river if >= 2 border pixel pairs touch rivers.png.
  Rivers both along and across a border count; the game may only count one of them.
- Destination vs origin terrain (see above).
- Lakes always 100 % maritime presence, deep ocean treated like other sea.
- Tooltip: `qol_governor_live` / `qol_governor_reach_gap` need `scope:player`; the map passes it, the tooltip text must pass it via `GuiScope...AddScope('player', GetPlayer.MakeScope)` (showed 0 % without it, fixed 2026-12-09).
- `ScriptValue('qol_governor_score')` in the map tooltip and `|%0` formatting.
- The build-mode override beating the engine's build map mode (same as Bailiff).
- Map mode icon picked up by name from `icons/map_modes/qol_governor.dds`.
