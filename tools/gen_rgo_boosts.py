"""Generate the RGO boost tooltip localization.

EU5 gives a building +10% production efficiency (more with advances) when a raw
material its production method needs is made in the same province
("Local Access to Raw Materials", modifier raw_material_in_province_impact).
The game has no list of which goods a raw material helps, so this script builds
one from vanilla's building_types and production_methods and writes one loc key
per raw material: qol_rgo_boosts_<goods key>.

Run again after a game patch:
    python tools/gen_rgo_boosts.py [path to vanilla game/in_game]

Default vanilla path: ../vanilla/game/in_game next to this repo (C:/Documents/EU5/_dev/vanilla).
"""
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
DEFAULT_VANILLA = os.path.join(os.path.dirname(REPO), 'vanilla', 'game', 'in_game')
OUT = os.path.join(REPO, 'in_game', 'localization', 'english', 'qol_rgo_boosts_l_english.yml')

# Buildings that only exist in specific locations or via events: leaving them out
# keeps the list to what a player can normally build.
# The player's current raw_material_in_province_impact (base 10% from
# auto_modifiers/country.txt, raised by advances). It is the same for every building.
BONUS = "[GetPlayer.GetModifierValueNoFormat('raw_material_in_province_impact')|0%]"

SKIP_BUILDING_FILES = {'unique_buildings.txt', 'event_only_buildings.txt'}


def tokenize(text):
    text = re.sub(r'#[^\n]*', '', text)
    return re.findall(r'"[^"]*"|\?=|>=|<=|[{}=<>]|[^\s{}=<>?]+', text)


def parse(tokens, i=0):
    out = []
    while i < len(tokens):
        t = tokens[i]
        if t == '}':
            return out, i + 1
        if i + 1 < len(tokens) and tokens[i + 1] in ('=', '?=', '>', '<', '>=', '<='):
            i += 2
            if tokens[i] == '{':
                val, i = parse(tokens, i + 1)
            else:
                val, i = tokens[i], i + 1
            out.append((t, val))
        elif t == '{':
            val, i = parse(tokens, i + 1)
            out.append((None, val))
        else:
            out.append((t, None))
            i += 1
    return out, i


def load(path):
    with open(path, encoding='utf-8-sig', errors='replace') as f:
        return parse(tokenize(f.read()))[0]


def load_dir(folder, skip=()):
    entries = []
    for path in sorted(glob.glob(os.path.join(folder, '*.txt'))):
        if os.path.basename(path) not in skip:
            entries += load(path)
    return entries


def scalars(block):
    return {k: v for k, v in block if isinstance(v, str)}


def main():
    vanilla = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_VANILLA
    common = os.path.join(vanilla, 'common')

    raw = []
    for key, block in load_dir(os.path.join(common, 'goods')):
        if isinstance(block, list) and scalars(block).get('category', 'raw_material') == 'raw_material':
            raw.append(key)
    raw_set = set(raw)

    shared_pms = {k: v for k, v in load_dir(os.path.join(common, 'production_methods')) if isinstance(v, list)}
    boosts = {g: set() for g in raw}

    def add_pm(block):
        values = scalars(block)
        produced = values.get('produced')
        if not produced:
            return
        for goods in values:
            if goods in raw_set and goods != produced:
                boosts[goods].add(produced)

    for _, building in load_dir(os.path.join(common, 'building_types'), SKIP_BUILDING_FILES):
        if not isinstance(building, list):
            continue
        for key, val in building:
            if key == 'unique_production_methods' and isinstance(val, list):
                for _, pm in val:
                    if isinstance(pm, list):
                        add_pm(pm)
            elif key == 'possible_production_methods' and isinstance(val, list):
                for name, _ in val:
                    if name in shared_pms:
                        add_pm(shared_pms[name])

    lines = ['l_english:']
    for goods in raw:
        if boosts[goods]:
            products = ', '.join(f'@{p}! ${p}$' for p in sorted(boosts[goods]))
            text = f'${goods}$ grants +{BONUS} production efficiency to: {products}'
        else:
            text = f'${goods}$ grants no production bonuses'
        lines.append(f' qol_rgo_boosts_{goods}: "{text}"')

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print(f'{len(raw)} raw materials written to {os.path.relpath(OUT, REPO)}')


if __name__ == '__main__':
    main()
