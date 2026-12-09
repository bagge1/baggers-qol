# Build-placement map modes

When the build mode places a Bailiff, the map shows `qol_build_bailiff` instead of the vanilla
`build` mode; for land forts (stockade, castle, bastion, star fort, fortress) it shows
`qol_build_fort` = defender-bonus colours (scripted since 2026-12-09, vanilla TACTICAL_0..3 colours, `qol_build_fort_values.txt`) + zone-of-control stripes (`in_zone_of_control`, yellow rgb 255 230 0 since 2026-12-09, was green 60 200 80; brighter and more saturated than the mustard TACTICAL_1 fill),
fort tooltip context and fort markers; for 87 production buildings (all production_* files,
pure one-level productions, plantations, charcoal makers, bog iron smelter, tar kiln) it shows
`qol_build_profit`: estimated profit per level in own locations, full green = best own location.
Other buildings keep vanilla. Only new files, no vanilla overrides; no save impact.

| File | What |
|---|---|
| `in_game/gui/zz_qol_build_location_panel.gui` | override of the build side panel type with the hook (see Hook below) |
| `in_game/common/scripted_guis/qol_build_modes.txt` | `qol_build_is_bailiff` check on the building type scope |
| `in_game/gfx/map/map_modes/qol_build_modes.txt` | the map mode (hidden category) |
| `in_game/common/script_values/qol_build_bailiff.txt` | formula, calibration constant `qol_build_bailiff_full_value` |
| `in_game/common/script_values/qol_build_goods_values.txt` | GENERATED per-goods price and future factor |
| `in_game/common/script_values/qol_build_profit_values.txt` | GENERATED profit per building / production method |
| `in_game/common/scripted_guis/qol_build_profit.txt` | GENERATED `qol_build_profit_select` (remembers building + best profit in player vars `qol_bp_building`, `qol_bp_max`) |
| `tools/gen_build_modes.py` | generator (`python tools/gen_build_modes.py [--vanilla <game/in_game>]`) |
| `in_game/localization/english/qol_build_modes_l_english.yml` | texts |

Value = 0.75 x today + 0.25 x future, where today = output per worker x standard workers (same assumptions
everywhere: 30k pops, development rounded up to 5; see qol_build_bailiff.txt) x default price (relative_raw_material_price switched off 2026-12-08,
`qol_build_use_market_price = 0`), full green at 80 (was 10, which made the median RGO green;
calibrated on the 1589 save), future = today x (1 + goods-specific output
boosts from generic advances traditions..absolutism + RGO enhancement buildings, one level).
Colour: low -> mid -> high on a fixed world scale, full at `qol_build_bailiff_full_value`.
Has Bailiff = vanilla FULLYBUILD colour; not rural / overseas / unowned = vanilla FILTEREDOUT.
Tooltip (August 2026-12-09): first line `#T <goods>: <value>#!` (e.g. "Gold: 64", weighted value, no
decimals), the value coloured by its share of full green: #G >= 66%, #Y 33-66%, #R < 33%
(`QOL_BUILD_BAILIFF_TT_G/_Y/_R`, picked in the map mode's `tooltip_key`; the other lines are
`QOL_BUILD_BAILIFF_TT_BODY`, unchanged). Variants unchanged: unowned, already has a Bailiff, can't be built.
Markers: `raw_goods_marker` (RGO icons, as vanilla's raw goods modes) together with
`production_efficiency_marker` (2026-12-09; vanilla combines several marker types in one mode).
Unverified in game: `[ROOT.GetLocation.GetRawMaterial.GetName]` in a map tooltip (the gui uses
`Location.GetRawMaterial`), and whether the two marker types overlap on the map.

Unverified until tested: the override beating the engine's build mode, `IsShown` on a
building_type saved scope, `relative_raw_material_price` meaning (price / default price),
unstaffed RGOs count as 0.

Profitability: profit/level = output x price_in_market x (1 + building_efficiency) - inputs x
price_in_market, best production method (also ones not unlocked yet). Only the location rank is
checked, not each building's location_potential. Unverified: argument syntax
`"goods:X.price_in_market(market)"` and `"building_efficiency(building_type:X)"`, and how close this
is to the build list's profit (compare tooltip vs list in game). Two player variables are set via
scripted gui (MP command); harmless in saves.

**Hook (2026-12-08, second version).** The scripted widget (`gui/qol_build_modes.gui` +
`gui/scripted_widgets/qol_build_modes.txt`) did not take over the build map mode in game, even after
fixing its root `visible` and the `PushMapModeOverride('key')` argument (the 21:17 run loaded the fixed
local copy, no gui errors). Those two files are parked in `docs/old_build_hook_2026-12-08/`.
Now (approved fallback, August 2026-12-08): `in_game/gui/zz_qol_build_location_panel.gui` OVERRIDES
the vanilla type `build_location_lateralview_panel_content` from `in_game/gui/build_location_lateralview.gui`
(the "Build <building>" side panel that opens with the build map mode). Exact vanilla copy plus a hook
block: invisible widgets that read `BuildInLocationLateralView.GetBuildingType` and push/pop our map
mode, and the profit / Mason-Lumber select-ready-clear steps. Regenerate after a game patch with
`python tools/gen_build_panel.py <game>/in_game/gui/build_location_lateralview.gui in_game/gui/zz_qol_build_location_panel.gui`.
Risk: any other mod that changes this panel type conflicts (the later-loaded one wins), and a game
patch to the panel is hidden until regenerated.
How the hook sets the map mode (tested by August 2026-12-08): `PushMapModeOverride` is reset by the
engine; `GetMapMode('x').SetMapMode` (what the map mode bar does) works. The engine puts its `build`
mode back after Escape, after building and after a map mode switch, so the hook re-sets ours at once (0.3 s before 2026-12-09; fallback re-set 0.1 s later if `build` is still active)
when `GetMapMode('build').IsActive` (or the default mode) becomes true while the panel shows one of
our buildings, and calls `SetDefaultMapMode` when the panel stops showing it. Side effects: after
leaving the build panel the map is on the default mode, and picking the default mode by hand while
placing one of our buildings switches back to ours.
Debug (2026-12-09): `gen_build_panel.py --debug` adds a visible line at the top of the panel (building, fort check, build / qol_build_fort active, default set, active map mode). Removed again 2026-12-09 (the shipped panel is generated without `--debug`).
Open: Castle/forts still show vanilla `build` (2026-12-08, Morocco 1536 save) although the panel is the same type (the "All Markets are shown" header is only the market filter being off).
Pitfalls found 2026-12-08 (tested in game by August):
- A scripted widget's root needs `visible` from a function; `PushMapModeOverride` takes a key string.
- Even then the scripted widget + `PushMapModeOverride` never beat the engine's `build` mode
  (debug showed "map: Build"); `GetMapMode('x').SetMapMode` does, but the engine sets `build` again
  after Escape, after building and after a map mode switch, hence the re-apply widget.
- `BuildInLocationLateralView.GetBuildingType.MakeScope` works as a scripted gui saved scope.
- Open: our map mode tooltips do not show in build mode; the engine's build tooltip takes over.
All qol_build map modes now have `enable_rivers = yes` (vanilla default is no rivers; 30 vanilla modes set it).

**Mason / Lumber Mill placement** (`qol_build_masonry`, `qol_build_lumber`): opens when Mason or
Lumber Mill is picked. Published description: "shows locations with the highest production that ends
up in the market and how close the location's market target price is to -33%."

| File | What |
|---|---|
| `in_game/common/script_values/qol_build_target_price.txt` | delivery, ratio, needed supply, buildings |
| `in_game/common/scripted_triggers/qol_build_ml_triggers.txt` | can / maxed / reached / close / open |
| `in_game/common/scripted_guis/qol_build_modes.txt` | `qol_build_ml_select/ready/clear` (player vars `qol_bml_building`, `qol_bml_max`) |

- delivery = output (Mason 0.5 masonry, Lumber Mill 1 lumber per level) x (1 + bonus) x market_access,
  bonus = `building_efficiency(building_type)` + `modifier:local_<goods>_output_modifier` +
  `owner.modifier:global_<goods>_output_modifier` (+ 0.2 potential Sawmill for lumber).
  Sawmill (vanilla rural_buildings.txt: rural settlement, woods/forest/farmland/jungle or lumber RGO,
  local_lumber_output_modifier +0.2) is counted as built wherever it can be built (August 2026-12-08);
  when built, its +0.2 is already in the local modifier. Masonry has no location building that boosts
  it in vanilla (only global_masonry_output_modifier, e.g. a North America regional advance).
  Unverified: whether the goods output modifiers apply to building output the same way, and whether
  the location's modifier already includes the owner's global one (then it is counted twice).
- Colour (August 2026-12-08): linear heatmap of delivery / best own location, 0 red, 0.5 yellow,
  1 green. Own locations whose market is already at -33% use the same scale in greys.
- ratio = `market.target_price(goods)` / default (masonry 1, lumber 1.5).
- needed supply = supply x (ratio / 0.67 - 1); buildings = needed / delivery here, rounded up.
  Basis: no formula in the defines (only NMarket MIN_PRICE_IMPACT -0.33, MAX 3, MONTHLY_PRICE_CHANGE
  0.05, age price_stability/max_price). Fitted on the 1589 save (2171 market goods): target/default
  follows demand/supply near balance (D/S 0.9 -> 0.91, 1.13 -> 1.13, 0.71 -> 0.76) and flattens
  under heavy oversupply (D/S 0.49 -> 0.66, 0.23 -> 0.63). So it is an estimate; far from balance it
  underestimates the supply needed.
- Fill, own locations: red -> yellow -> green by delivery / best own open location (`qol_bml_max`);
  market already at -33% = grey scale; at level cap (`guild_max_level` / `rural_building_cap`) = vanilla
  FULLYBUILD blue; Lumber Mill not allowed (vanilla location_potential) or not own = FILTEREDOUT.
- Stripes on all locations: green = market target <= 67%, yellow = <= 83.5% (more than halfway).
- Unverified: `market.target_price(goods:X)` (modelled on vanilla `market.market_price(goods:X)` and the
  `target_price` trigger), `goods_supply_in_market` as a value from location scope via `market.`,
  `building_efficiency(...)`, `location_building_level(...)` counting levels under construction.
- Save impact: two variables on the player country, harmless; removing the mod leaves them unused.
