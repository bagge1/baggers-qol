"""Generate per-goods tables for the build-placement map modes (baggers-qol).

Reads vanilla game files and writes
  in_game/common/script_values/qol_build_goods_values.txt   (Bailiff mode)
  in_game/common/script_values/qol_build_profit_values.txt  (profitability mode)
  in_game/common/scripted_guis/qol_build_profit.txt         (profitability mode)

Run from the repo root:  python tools/gen_build_modes.py [--vanilla <path to game/in_game>]
Only new qol_build_* files are written; nothing vanilla is overridden.
"""
import argparse
import glob
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(REPO, 'in_game', 'common', 'script_values', 'qol_build_goods_values.txt')
OUT_PROFIT = os.path.join(REPO, 'in_game', 'common', 'script_values', 'qol_build_profit_values.txt')
OUT_PROFIT_SGUI = os.path.join(REPO, 'in_game', 'common', 'scripted_guis', 'qol_build_profit.txt')

# Profitability mode: which production buildings get it (August 2026-12-08).
PROFIT_FILES = ['production_*.txt', 'pure_one_level_productions.txt', 'plantation_buildings.txt']
PROFIT_EXTRA = ['charcoal_maker', 'improved_charcoal_maker', 'bog_iron_smelter', 'tar_kiln']
RANKS = ['rural_settlement', 'town', 'city', 'megalopolis']

# Generic advances counted as "future potential" (August: boosters up to ~1700).
FUTURE_AGES = ['age_1_traditions', 'age_2_renaissance', 'age_3_discovery',
               'age_4_reformation', 'age_5_absolutism']
GENERIC_ADVANCE_FILES = '0_age_of_*.txt'

CANDIDATES = ['../vanilla/game/in_game', '../vanilla/in_game',
              '../Shattered World/vanilla/in_game', '../Shattered World/vanilla/game/in_game']


def find_vanilla(arg):
    paths = [arg] if arg else [os.path.join(REPO, c) for c in CANDIDATES]
    for p in paths:
        if p and os.path.isdir(os.path.join(p, 'common', 'goods')):
            return os.path.abspath(p)
    sys.exit('vanilla in_game folder not found; pass --vanilla <game/in_game>')


def read(path):
    with open(path, encoding='utf-8-sig') as f:
        return re.sub(r'#[^\n]*', '', f.read())


def blocks(text):
    """Yield (name, body) for every top-level `name = { ... }` block."""
    i, n = 0, len(text)
    pat = re.compile(r'([A-Za-z0-9_]+)\s*=\s*\{')
    while True:
        m = pat.search(text, i)
        if not m:
            return
        depth, j = 1, m.end()
        while j < n and depth:
            depth += text[j] == '{'
            depth -= text[j] == '}'
            j += 1
        yield m.group(1), text[m.end():j - 1]
        i = j


def top_level(body):
    """Body with nested blocks removed (only direct key = value pairs left)."""
    out, depth = [], 0
    for ch in body:
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
        elif depth == 0:
            out.append(ch)
    return ''.join(out)


def num(s):
    try:
        return float(s)
    except ValueError:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--vanilla')
    v = find_vanilla(ap.parse_args().vanilla)
    common = os.path.join(v, 'common')

    goods = {}
    all_goods = set()
    for f in sorted(glob.glob(os.path.join(common, 'goods', '*.txt'))):
        if os.path.basename(f) == 'readme.txt':
            continue
        for name, body in blocks(read(f)):
            all_goods.add(name)
            tl = top_level(body)
            cat = re.search(r'\bcategory\s*=\s*(\w+)', tl)
            if cat and cat.group(1) != 'raw_material':
                continue
            price = re.search(r'\bdefault_market_price\s*=\s*([\d.]+)', tl)
            goods[name] = {'price': float(price.group(1)) if price else 1.0, 'future': 0.0, 'src': []}

    skipped = []

    def add(mods_text, where, prefix):
        for g in goods:
            for m in re.finditer(r'\b%s_%s_output_modifier\s*=\s*([^\s}]+)' % (prefix, g), mods_text):
                val = num(m.group(1))
                if val is None:
                    skipped.append('%s %s=%s' % (where, g, m.group(1)))
                elif val > 0:
                    goods[g]['future'] += val
                    goods[g]['src'].append('%s +%g' % (where, val))

    for f in sorted(glob.glob(os.path.join(common, 'advances', GENERIC_ADVANCE_FILES))):
        for name, body in blocks(read(f)):
            tl = top_level(body)
            age = re.search(r'\bage\s*=\s*(\w+)', tl)
            if not age or age.group(1) not in FUTURE_AGES:
                continue
            if re.search(r'\bpotential\s*=', body):
                continue  # country/culture specific
            add(tl, name, 'global')

    for f in sorted(glob.glob(os.path.join(common, 'building_types', '*.txt'))):
        for name, body in blocks(read(f)):
            if not re.search(r'\bcategory\s*=\s*rgo_enhancement_category', top_level(body)):
                continue
            mod = next((b for k, b in blocks(body) if k == 'modifier'), '')
            add(mod, 'building ' + name, 'local')  # counted as one level

    lines = [
        '# GENERATED by tools/gen_build_modes.py from vanilla files - do not edit by hand.',
        '# qol_build_goods_price: vanilla default_market_price of the location\'s raw material.',
        '# qol_build_goods_future: 1 + sum of positive goods-specific output modifiers from generic',
        '#   advances (traditions..absolutism) and RGO enhancement buildings (one level each).',
        '',
        'qol_build_goods_price = {',
        '\tvalue = 0',
    ]
    first = True
    for g in sorted(goods):
        kw = 'if' if first else 'else_if'
        first = False
        lines.append('\t%s = { limit = { raw_material = goods:%s } value = %g }' % (kw, g, goods[g]['price']))
    lines += ['}', '', 'qol_build_goods_future = {', '\tvalue = 1']
    first = True
    for g in sorted(goods):
        if goods[g]['future'] <= 0:
            continue
        kw = 'if' if first else 'else_if'
        first = False
        lines.append('\t%s = { limit = { raw_material = goods:%s } value = %g }\t# %s' % (
            kw, g, 1 + goods[g]['future'], '; '.join(goods[g]['src'])))
    lines.append('}')

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('wrote', OUT, '-', len(goods), 'raw goods')
    for g in sorted(goods, key=lambda g: -goods[g]['price'] * (1 + goods[g]['future'])):
        print('  %-14s price %-4g future x%-5g' % (g, goods[g]['price'], 1 + goods[g]['future']))
    if skipped:
        print('skipped non-numeric modifiers:', ', '.join(skipped))

    write_profit(common, all_goods)


def write_profit(common, all_goods):
    """Profit per level for each production building, best production method."""
    import fnmatch
    bdir = os.path.join(common, 'building_types')
    files = sorted(os.listdir(bdir))
    buildings = []  # (name, ranks, [(pm, produced, output, {goods: amount})])
    for f in files:
        if not f.endswith('.txt') or f == 'readme.txt':
            continue
        whole = any(fnmatch.fnmatch(f, pat) for pat in PROFIT_FILES)
        for name, body in blocks(read(os.path.join(bdir, f))):
            if not whole and name not in PROFIT_EXTRA:
                continue
            upm = next((b for k, b in blocks(body) if k == 'unique_production_methods'), None)
            if upm is None:
                continue
            pms = []
            for pm, pb in blocks(upm):
                tl = top_level(pb)
                prod = re.search(r'\bproduced\s*=\s*(\w+)', tl)
                out = re.search(r'\boutput\s*=\s*([\d.]+)', tl)
                if not prod or not out:
                    continue
                inputs = {g: float(a) for g, a in re.findall(r'\b(\w+)\s*=\s*([\d.]+)', tl) if g in all_goods}
                pms.append((pm, prod.group(1), float(out.group(1)), inputs))
            if not pms:
                continue
            tl = top_level(body)
            ranks = [r for r in RANKS if re.search(r'\b%s\s*=\s*yes' % r, tl)]
            buildings.append((name, ranks, pms))

    def price(g):
        return '"goods:%s.price_in_market(market)"' % g

    L = ['# GENERATED by tools/gen_build_modes.py from vanilla files - do not edit by hand.',
         '# Profitability build mode: estimated profit per building level in a location',
         '# = output x price x (1 + building_efficiency) - inputs x price, best production method.',
         '# Building chosen via owner.var:qol_bp_building (set by scripted gui qol_build_profit_select).',
         '']
    for b, ranks, pms in buildings:
        L.append('qol_bp_eff_%s = {' % b)
        L.append('\tvalue = 1')
        L.append('\tadd = "building_efficiency(building_type:%s)"' % b)
        L.append('}')
        for pm, prod, out, inputs in pms:
            L.append('qol_bp_pm_%s_%s = {' % (b, pm))
            L.append('\tvalue = %s' % price(prod))
            L.append('\tmultiply = %g' % out)
            L.append('\tmultiply = qol_bp_eff_%s' % b)
            for g, a in sorted(inputs.items()):
                L.append('\tsubtract = { value = %s multiply = %g }' % (price(g), a))
            L.append('}')
        L.append('qol_bp_b_%s = {' % b)
        names = ['qol_bp_pm_%s_%s' % (b, pm) for pm, *_ in pms]
        if len(names) == 1:
            L.append('\tvalue = %s' % names[0])
        else:
            for i, n in enumerate(names):
                others = [o for o in names if o != n]
                if i == len(names) - 1:
                    L.append('\telse = { value = %s }' % n)
                else:
                    kw = 'if' if i == 0 else 'else_if'
                    cond = ' '.join('%s >= %s' % (n, o) for o in others)
                    L.append('\t%s = { limit = { %s } value = %s }' % (kw, cond, n))
        L.append('}')
        L.append('')

    # dispatch on the chosen building
    L.append('qol_bp_profit = {')
    L.append('\tvalue = 0')
    for i, (b, ranks, pms) in enumerate(buildings):
        kw = 'if' if i == 0 else 'else_if'
        L.append('\t%s = { limit = { owner.var:qol_bp_building = building_type:%s } value = qol_bp_b_%s }' % (kw, b, b))
    L.append('}')
    L.append('')
    # rank check: can the chosen building be built at this location's rank
    L.append('qol_bp_rank_ok = {')
    L.append('\tvalue = 0')
    for i, (b, ranks, pms) in enumerate(buildings):
        kw = 'if' if i == 0 else 'else_if'
        rk = ' '.join('location_rank = location_rank:%s' % r for r in ranks) or 'always = no'
        L.append('\t%s = { limit = { owner.var:qol_bp_building = building_type:%s OR = { %s } } value = 1 }' % (kw, b, rk))
    L.append('}')

    with open(OUT_PROFIT, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(L) + '\n')

    S = ['# GENERATED by tools/gen_build_modes.py - do not edit by hand.',
         '# Profitability build mode. qol_build_profit_select: is_shown = the building being placed is',
         '# one of ours; effect = remember the building and the best profit among own locations.',
         'qol_build_profit_select = {',
         '\tscope = country',
         '\tsaved_scopes = { qol_building_type }',
         '\tis_shown = {',
         '\t\tOR = {']
    for b, *_ in buildings:
        S.append('\t\t\tscope:qol_building_type = building_type:%s' % b)
    S += ['\t\t}', '\t}',
          '\teffect = {',
          '\t\tset_variable = { name = qol_bp_building value = scope:qol_building_type }',
          '\t\tset_variable = { name = qol_bp_max value = 0 }',
          '\t\tordered_owned_location = {',
          '\t\t\tlimit = { qol_bp_rank_ok > 0 }',
          '\t\t\torder_by = qol_bp_profit',
          '\t\t\tmax = 1',
          '\t\t\tcheck_range_bounds = no',
          '\t\t\tsave_temporary_scope_as = qol_bp_loc',
          '\t\t\troot = { set_variable = { name = qol_bp_max value = scope:qol_bp_loc.qol_bp_profit } }',
          '\t\t}',
          '\t}',
          '}']
    os.makedirs(os.path.dirname(OUT_PROFIT_SGUI), exist_ok=True)
    with open(OUT_PROFIT_SGUI, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(S) + '\n')
    print('wrote', OUT_PROFIT, 'and', OUT_PROFIT_SGUI, '-', len(buildings), 'buildings')
    print('  ' + ' '.join(b for b, *_ in buildings))


if __name__ == '__main__':
    main()
