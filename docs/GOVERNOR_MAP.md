# Governor placement map modes

Shows how good each location is as a governor seat (Local Governor / Naval Governor,
`local_proximity_source = 80`). Part 1: a **static** score from terrain, rivers, sea and
raw materials, generated once. Part 2 (live tax base around the seat) is not designed yet.
Only new files, no vanilla overrides; **no save impact** (no variables, modifiers or effects).

| File | What |
|---|---|
| `in_game/gfx/map/map_modes/qol_governor_map.txt` | `qol_governor` (economy map mode) + hidden `qol_build_local_governor` / `qol_build_naval_governor` |
| `in_game/gui/qol_governor_map.gui` | invisible widget: build mode placing a Local/Naval Governor -> `PushMapModeOverride` |
| `in_game/gui/scripted_widgets/qol_governor_map.txt` | registers the widget |
| `in_game/common/scripted_guis/qol_governor_map.txt` | which building the build mode is placing |
| `in_game/common/scripted_triggers/qol_governor_map.txt` | can a Local / Naval Governor go here now (mirrors vanilla location_potential + city rank) |
| `in_game/common/script_values/qol_governor_score.txt` | GENERATED score 0..1 per location |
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

The script value is a nested if/else_if (sub-continent > region > area > province >
location), ~1.7 MB, ~33k lines. One location costs roughly 30-60 trigger checks; it is only
evaluated when the map mode colours refresh (opening it, monthly in build mode). Load time
cost: parsing one 1.6 MB file.

## Unverified until tested

- River detection: a border counts as river if >= 2 border pixel pairs touch rivers.png.
  Rivers both along and across a border count; the game may only count one of them.
- Destination vs origin terrain (see above).
- Lakes always 100 % maritime presence, deep ocean treated like other sea.
- `ScriptValue('qol_governor_score')` in the map tooltip and `|%0` formatting.
- The build-mode override beating the engine's build map mode (same as Bailiff).
- Map mode icon picked up by name from `icons/map_modes/qol_governor.dds`.
