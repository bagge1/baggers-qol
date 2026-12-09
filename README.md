# Baggers Quality of Life Pack (EU5)

Personal QoL modpack (repo baggers-qol, mod id `baggers-qol`). Additive files only, plus
REPLACE: of single vanilla objects where needed. Regenerate the vanilla-derived files with
`python tools/generate.py` after a game update (vanilla copies must be refreshed first).

| Feature | Files | Vanilla touched |
|---|---|---|
| Megalopolis anywhere (200k pops, market center by game rule, subjects allowed) | `in_game/common/location_ranks/qol_location_ranks.txt` (generated) | REPLACE:megalopolis (allow block only) |
| Regional governors: +1 local governor per region (not the capital region) owned above the game-rule share (Dynamic by region size: <=102 land locations 90%, <=170 80%, <=335 70%, <=450 60%, else 50%; or 50/70/90%; regions under 20 land locations never count) | `auto_modifiers/qol_regional_governors.txt`, `script_values/qol_governor_values.txt`, `scripted_effects/qol_governor_effects.txt` | none |
| Region tooltip: regional governor progress for the player (own share vs needed, capital region / too small) | `in_game/gui/shared/zz_qol_region_tooltip.gui` (copy of vanilla Region_tooltip + qol block), `scripted_guis/qol_region_tooltip.txt` | template Region_tooltip overridden |
| Automatic child education: ruler's children at age 3, by trait, adm > mil > dip, once (player can change it) | `scripted_effects/qol_education_effects.txt` | none |
| Road builder map mode: rivers bright blue together with roads | `in_game/gfx/map/map_modes/qol_map_modes.txt` (generated) | REPLACE:road_builder (shader_id 99) |
| Food map mode: province food balance NOW, red/yellow/green/blue | same file, `script_values/qol_food_values.txt` | REPLACE:food |
| City Suitability map mode (potential food 40-50%, proximity, market access, harbor, market center, minus Critical RGO; stripes = current food balance) | same files, `scripted_effects/qol_suitability_effects.txt`, `script_values/qol_rgo_values.txt` (generated: RGO output boosts up to Age of Absolutism) | none (new mode) |

Game rules: `main_menu/common/game_rules/qol_game_rules.txt`. On actions: `in_game/common/on_action/qol_on_actions.txt`
(humans monthly, AI governors yearly). Tunable food numbers are at the top of `qol_food_values.txt`.
