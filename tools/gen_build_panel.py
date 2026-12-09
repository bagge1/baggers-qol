"""Build in_game/gui/zz_qol_build_location_panel.gui: a copy of vanilla type
build_location_lateralview_panel_content (build_location_lateralview.gui) with our hook added."""
import sys
# --debug: add a visible line at the top of the panel (fort hook diagnosis, 2026-12-08).
# Remove it by regenerating without --debug.
DEBUG = '--debug' in sys.argv
args = [a for a in sys.argv[1:] if a != '--debug']
src, dst = args[0], args[1]
lines = open(src, encoding='utf-8-sig').read().split('\n')
start = next(i for i, l in enumerate(lines) if l.startswith('\ttype build_location_lateralview_panel_content = vbox {'))
d = 0
for end in range(start, len(lines)):
    d += lines[end].count('{') - lines[end].count('}')
    if d == 0:
        break
body = lines[start:end + 1]
assert body[1:4] == ['\t\tusing = layoutpolicy_expanding', '\t\tusing = bg_main_inner_notabs_alt',
                     '\t\tusing = window_main_tabs_margin_alt'], body[1:4]

SCOPE = ("GuiScope.SetRoot(GetPlayer.MakeScope).AddScope('qol_building_type', "
         "BuildInLocationLateralView.GetBuildingType.MakeScope).End")


def shown(sgui):
    return f"GetScriptedGui('{sgui}').IsShown({SCOPE})"


def push_widget(cond, mode, extra_hide=''):
    # Two widgets per mode (August's test 2026-12-08: MapMode.SetMapMode works, PushMapModeOverride
    # is reset by the engine; the engine sets its 'build' mode again after Escape, after building
    # and after switching map mode and back).
    # 1. apply: while the panel shows this building AND the active map mode is the engine's 'build'
    #    (or the default, which step 2 sets when switching between two of our buildings), set our mode
    #    at once (2026-12-09: the old 0.3 s wait showed vanilla 'build' for half a second after
    #    every build, August). Fallback: if the engine puts 'build' back in the same moment, the
    #    widget is still shown 0.1 s later and sets ours again; once ours is active the widget hides
    #    and the fallback never runs. Re-fires every time the engine puts 'build' back. A map mode the player
    #    picks on purpose (other than the default) is left alone.
    # 2. leave: when the panel stops showing this building, back to the default map mode.
    return f'''
		widget = {{
			size = {{ 0 0 }}
			alwaystransparent = yes
			visible_at_creation = no
			visible = "[And({cond}, Or(GetMapMode('build').IsActive, IsDefaultMapModeSet))]"
			state = {{
				name = _show
				on_start = "[GetMapMode('{mode}').SetMapMode]"
				duration = 0.1
				next = qol_set
			}}
			state = {{
				name = qol_set
				on_start = "[GetMapMode('{mode}').SetMapMode]"
			}}
		}}
		widget = {{
			size = {{ 0 0 }}
			alwaystransparent = yes
			visible_at_creation = no
			visible = "[{cond}]"
			state = {{
				name = _hide
				on_start = "[SetDefaultMapMode]"{extra_hide}
			}}
		}}'''


def exec_widget(cond, sgui):
    return f'''
		widget = {{
			size = {{ 0 0 }}
			alwaystransparent = yes
			visible_at_creation = no
			visible = "[{cond}]"
			state = {{
				name = _show
				on_start = "[GetScriptedGui('{sgui}').Execute({SCOPE})]"
			}}
		}}'''


clear_profit = "\n\t\t\t\ton_start = \"[GetScriptedGui('qol_build_profit_clear').Execute(GuiScope.SetRoot(GetPlayer.MakeScope).End)]\""
clear_ml = "\n\t\t\t\ton_start = \"[GetScriptedGui('qol_build_ml_clear').Execute(GuiScope.SetRoot(GetPlayer.MakeScope).End)]\""

hook = '''
		### baggers-qol hook START ###
		# While this panel (Build <building>) is open for one of our buildings, show our map mode
		# on top of the vanilla build map mode; pop it when the building changes or the panel hides.'''
hook += push_widget(shown('qol_build_is_bailiff'), 'qol_build_bailiff')
hook += push_widget(shown('qol_build_is_fort'), 'qol_build_fort')
hook += exec_widget(f"And({shown('qol_build_profit_select')}, Not({shown('qol_build_profit_ready')}))", 'qol_build_profit_select')
hook += push_widget(shown('qol_build_profit_ready'), 'qol_build_profit', clear_profit)
hook += exec_widget(f"And({shown('qol_build_ml_select')}, Not({shown('qol_build_ml_ready')}))", 'qol_build_ml_select')
hook += push_widget(f"And({shown('qol_build_is_mason')}, {shown('qol_build_ml_ready')})", 'qol_build_masonry', clear_ml)
hook += push_widget(f"And({shown('qol_build_is_lumber_mill')}, {shown('qol_build_ml_ready')})", 'qol_build_lumber', clear_ml)
# Local / Naval Governor: map modes and scripted guis from gfx/map/map_modes/qol_governor_map.txt
# and common/scripted_guis/qol_governor_map.txt (governor feature).
# Recompute the player's best governor value (var qol_governor_max) once when the panel opens a
# governor, so 100% is never stale (2026-12-09: no location showed 100% after a formula change).
hook += exec_widget(shown('qol_governor_refresh_max'), 'qol_governor_refresh_max')
hook += push_widget(shown('qol_build_is_local_governor'), 'qol_build_local_governor')
hook += push_widget(shown('qol_build_is_naval_governor'), 'qol_build_naval_governor')
if DEBUG:
    def yn(cond):
        return f"[SelectLocalization({cond}, 'YES', 'NO')]"
    hook += f'''

		### baggers-qol DEBUG START (remove: regenerate without --debug) ###
		text_multi = {{
			layoutpolicy_horizontal = expanding
			autoresize = yes
			max_width = 480
			margin = {{ 8 4 }}
			text = "QOL DEBUG building: [BuildInLocationLateralView.GetBuildingType.GetName] | fort check: {yn(shown('qol_build_is_fort'))} | build active: {yn("GetMapMode('build').IsActive")} | qol_build_fort active: {yn("GetMapMode('qol_build_fort').IsActive")} | default set: {yn('IsDefaultMapModeSet')} | map: [GetActiveMapMode.GetName]"
		}}
		### baggers-qol DEBUG END ###'''
hook += f'''

		### baggers-qol hook END ###
'''

header = '''# baggers-qol: OVERRIDE of the vanilla type build_location_lateralview_panel_content
# (in_game/gui/build_location_lateralview.gui, game 1.4.9). Unchanged vanilla copy except the block
# between "baggers-qol hook START" and "END". When the game updates that type, re-copy it:
#   python tools/gen_build_panel.py <game/in_game/gui/build_location_lateralview.gui> in_game/gui/zz_qol_build_location_panel.gui (or copy the type by hand and paste the hook block back in).
# The scripted widget approach (gui/qol_build_modes.gui) did not take over the build map mode in game.
types qol_build_location_types
{
'''
out = header + '\n'.join(body[:4]) + '\n' + hook + '\n'.join(body[4:]) + '\n}\n'
open(dst, 'w', encoding='utf-8-sig', newline='\n').write(out)
print('type lines', start + 1, end + 1)
