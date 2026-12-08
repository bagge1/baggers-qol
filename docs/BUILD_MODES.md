# Build-placement map modes

When the build mode places a Bailiff, the map shows `qol_build_bailiff` instead of the vanilla
`build` mode; for land forts (stockade, castle, bastion, star fort, fortress) it shows
`qol_build_fort` = vanilla tactical colours + zone-of-control stripes (`in_zone_of_control`),
fort tooltip context and fort markers; for 87 production buildings (all production_* files,
pure one-level productions, plantations, charcoal makers, bog iron smelter, tar kiln) it shows
`qol_build_profit`: estimated profit per level in own locations, full green = best own location.
Other buildings keep vanilla. Only new files, no vanilla overrides; no save impact.

| File | What |
|---|---|
| `in_game/gui/scripted_widgets/qol_build_modes.txt` | registers the helper widget |
| `in_game/gui/qol_build_modes.gui` | invisible widget: `BuildModeGetBuildingType` is Bailiff -> `PushMapModeOverride`, pops on hide |
| `in_game/common/scripted_guis/qol_build_modes.txt` | `qol_build_is_bailiff` check on the building type scope |
| `in_game/gfx/map/map_modes/qol_build_modes.txt` | the map mode (hidden category) |
| `in_game/common/script_values/qol_build_bailiff.txt` | formula, calibration constant `qol_build_bailiff_full_value` |
| `in_game/common/script_values/qol_build_goods_values.txt` | GENERATED per-goods price and future factor |
| `in_game/common/script_values/qol_build_profit_values.txt` | GENERATED profit per building / production method |
| `in_game/common/scripted_guis/qol_build_profit.txt` | GENERATED `qol_build_profit_select` (remembers building + best profit in player vars `qol_bp_building`, `qol_bp_max`) |
| `tools/gen_build_modes.py` | generator (`python tools/gen_build_modes.py [--vanilla <game/in_game>]`) |
| `in_game/localization/english/qol_build_modes_l_english.yml` | texts |

Value = 0.75 x today + 0.25 x future, where today = raw_material_output x staffing (capped 3x)
x price (default price x relative_raw_material_price), future = today x (1 + goods-specific output
boosts from generic advances traditions..absolutism + RGO enhancement buildings, one level).
Colour: low -> mid -> high on a fixed world scale, full at `qol_build_bailiff_full_value`.
Has Bailiff = vanilla FULLYBUILD colour; not rural / overseas / unowned = vanilla FILTEREDOUT.

Unverified until tested: the override beating the engine's build mode, `IsShown` on a
building_type saved scope, `relative_raw_material_price` meaning (price / default price),
unstaffed RGOs count as 0.

Profitability: profit/level = output x price_in_market x (1 + building_efficiency) - inputs x
price_in_market, best production method (also ones not unlocked yet). Only the location rank is
checked, not each building's location_potential. Unverified: argument syntax
`"goods:X.price_in_market(market)"` and `"building_efficiency(building_type:X)"`, and how close this
is to the build list's profit (compare tooltip vs list in game). Two player variables are set via
scripted gui (MP command); harmless in saves.

**Masonry / Lumber target price** (`qol_build_masonry`, `qol_build_lumber`; new file
`in_game/common/script_values/qol_build_target_price.txt`): opens when masonry or lumber mill is picked.
Own locations only, coloured by the market's TARGET price of masonry/lumber relative to default
(1 / 1.5): target <= 67% (-33% goal) = green, halfway = yellow, default or higher = red. Target, not
current price, because the market only converges slowly. Unverified: `"market.target_price(goods:X)"`
syntax and the default prices. No variables, no save impact.
