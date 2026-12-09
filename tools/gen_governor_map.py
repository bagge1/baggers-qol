"""Generate the static governor-seat score for the governor map modes (baggers-qol).

For every ownable land location: how much proximity would a governor seat there
(local_proximity_source = 80) spread to the locations around it, ignoring roads,
development, borders and the capital. Terrain, rivers and sea never change, so this
is computed once here and written as a script value.

Reads vanilla map_data + common/{topography,vegetation,goods} and writes
  in_game/common/script_values/qol_governor_score.txt   (GENERATED)
  in_game/common/script_values/qol_governor_reach.txt   (GENERATED, 2026-12-10)
The second file lists, for every seat, the ownable land locations its 80 proximity reaches and
the proximity cost to each (rounded to REACH_BUCKET). The live part sums wealth x proximity
still missing over exactly those locations (was: over the seat's area).

Run from the repo root:  python tools/gen_governor_map.py [--vanilla <game/in_game>]
Needs Pillow and numpy. Takes a few minutes (pixel scan + one Dijkstra per location).

Proximity cost per hop (EU5 wiki "Control", game 1.1; cost does not depend on distance):
  land -> land : 40, or 12 with a river between; divided by (1 + proximity speed) of the
                 destination (August: assume destination), floor 0.25 (= x4)
                 speed = topography + vegetation (vegetation ignored along rivers),
                 plateau -> plateau topography speed 0
  land <-> sea : 40 (12 with river mouth) / (1 + natural harbor suitability of the land side)
  sea  -> sea  : MP * 5 + (1 - MP) * 30, lakes always MP 100 %   (MP = MARITIME_PRESENCE)
  strait       : like sea -> sea
raw = WEIGHT_REACH * reach / median(reach) + (1 - WEIGHT_REACH) * rgo / median(rgo), where
reach = sum(proximity / 80) over reached ownable land and rgo = the same weighted by raw
material default price / average price. Score = percentile rank of raw among all ownable
land locations (0.70 = better than 70 % of the world), so a few outliers (sea hubs, river
basins) do not squash everything else into the low colours.
"""
import argparse
import heapq
import os
import re
import sys

import numpy as np
from PIL import Image

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(REPO, 'in_game', 'common', 'script_values', 'qol_governor_score.txt')
OUT_REACH = os.path.join(REPO, 'in_game', 'common', 'script_values', 'qol_governor_reach.txt')
CANDIDATES = ['../vanilla/game/in_game', '../vanilla/in_game',
              '../Shattered World/vanilla/in_game', '../Shattered World/vanilla/game/in_game']

# ---- tunables (August: maritime presence 80 %, 50/50 weight, destination terrain) ----
SOURCE = 80.0               # local_governor / naval_governor local_proximity_source
LAND_COST = 40.0
RIVER_REDUCTION = 28.0
SEA_COST_MARITIME = 5.0
SEA_COST_OPEN = 30.0
MARITIME_PRESENCE = 0.8
SPEED_FLOOR = 0.25          # define PROXIMITY_TERRAIN_SPEED_FLOOR
TERRAIN_MODE = 'destination'  # 'destination', 'origin' or 'both' (speeds summed)
WEIGHT_REACH = 0.5
MIN_RIVER_PIXELS = 2        # border pixel pairs touching a river before it counts as river link
STEP = 0.05                 # score rounded to this, so equal neighbours merge in the output
CHUNK_ROWS = 512
REACH_BUCKET = 10           # proximity cost to a reached location, rounded to this (qol_gg0 .. qol_gg80)

WATER_TOPO = {'ocean', 'deep_ocean', 'coastal_ocean', 'inland_sea', 'narrows',
              'lakes', 'high_lakes', 'salt_pans', 'atoll'}
LAKE_TOPO = {'lakes', 'high_lakes', 'salt_pans'}


def find_vanilla(arg):
    paths = [arg] if arg else [os.path.join(REPO, c) for c in CANDIDATES]
    for p in paths:
        if p and os.path.isfile(os.path.join(p, 'map_data', 'locations.png')):
            return os.path.abspath(p)
    sys.exit('vanilla in_game folder (with map_data) not found; pass --vanilla <game/in_game>')


def read(path):
    with open(path, encoding='utf-8-sig', errors='replace') as f:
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


def list_block(text, name):
    m = re.search(r'\b' + name + r'\s*=\s*\{([^}]*)\}', text)
    return set(m.group(1).split()) if m else set()


# ---------------------------------------------------------------- game data

def load_terrain_speeds(v):
    topo, plateau_free, veg = {}, set(), {}
    for name, body in blocks(read(os.path.join(v, 'common', 'topography', '00_default.txt'))):
        m = re.search(r'proximity\s*=\s*\{(.*)', body, re.S)
        if m:
            d = re.search(r'default\s*=\s*(-?[\d.]+)', m.group(1))
            topo[name] = float(d.group(1)) if d else 0.0
            if re.search(r'to\s*=\s*' + name + r'\s+speed\s*=\s*0\b', m.group(1)):
                plateau_free.add(name)
        else:
            topo[name] = 0.0
    for name, body in blocks(read(os.path.join(v, 'common', 'vegetation', '00_default.txt'))):
        m = re.search(r'\bproximity\s*=\s*(-?[\d.]+)', body)
        veg[name] = float(m.group(1)) if m else 0.0
    return topo, plateau_free, veg


def load_prices(v):
    prices = {}
    gdir = os.path.join(v, 'common', 'goods')
    for fn in os.listdir(gdir):
        if fn.endswith('.txt'):
            for name, body in blocks(read(os.path.join(gdir, fn))):
                m = re.search(r'default_market_price\s*=\s*([\d.]+)', body)
                if m:
                    prices[name] = float(m.group(1))
    return prices


def load_templates(v):
    t = {}
    pat = re.compile(r'^\s*([A-Za-z0-9_]+)\s*=\s*\{([^}]*)\}', re.M)
    for m in pat.finditer(read(os.path.join(v, 'map_data', 'location_templates.txt'))):
        kv = dict(re.findall(r'([a-z_]+)\s*=\s*([A-Za-z0-9_.]+)', m.group(2)))
        t[m.group(1)] = kv
    return t


def load_hierarchy(v):
    """location -> (continent, sub_continent, region, area, province); keeps file order."""
    text = read(os.path.join(v, 'map_data', 'definitions.txt'))
    out = {}

    def walk(body, path):
        found = False
        for name, sub in blocks(body):
            found = True
            walk(sub, path + [name])
        if not found and len(path) == 5:
            for loc in body.split():
                out[loc] = tuple(path)
    walk(text, [])
    return out


def load_colors(v):
    cols = {}
    ndir = os.path.join(v, 'map_data', 'named_locations')
    for fn in sorted(os.listdir(ndir)):
        for name, hexc in re.findall(r'^\s*([A-Za-z0-9_]+)\s*=\s*([0-9A-Fa-f]{6})\b',
                                     read(os.path.join(ndir, fn)), re.M):
            cols[int(hexc, 16)] = name
    return cols


# ---------------------------------------------------------------- pixel adjacency

def scan_adjacency(v):
    """Return {(colA, colB): [pairs, river_pairs]} for 4-neighbour borders (colA < colB)."""
    Image.MAX_IMAGE_PIXELS = None
    loc = Image.open(os.path.join(v, 'map_data', 'locations.png')).convert('RGB')
    riv = Image.open(os.path.join(v, 'map_data', 'rivers.png'))
    W, H = loc.size
    acc = {}

    def packed(y0, y1):
        a = np.asarray(loc.crop((0, y0, W, y1)), dtype=np.uint32)
        c = (a[..., 0] << 16) | (a[..., 1] << 8) | a[..., 2]
        r = np.asarray(riv.crop((0, y0, W, y1))) < 254
        return c, r

    def add(a, b, ra, rb):
        m = a != b
        if not m.any():
            return
        a, b, rr = a[m].astype(np.int64), b[m].astype(np.int64), (ra[m] | rb[m])
        lo, hi = np.minimum(a, b), np.maximum(a, b)
        key = (lo << 24) | hi
        k, cnt = np.unique(key, return_counts=True)
        kr, cntr = np.unique(key[rr], return_counts=True)
        rmap = dict(zip(kr.tolist(), cntr.tolist()))
        for kk, cc in zip(k.tolist(), cnt.tolist()):
            e = acc.setdefault((kk >> 24, kk & 0xFFFFFF), [0, 0])
            e[0] += cc
            e[1] += rmap.get(kk, 0)

    prev = None
    for y0 in range(0, H, CHUNK_ROWS):
        y1 = min(H, y0 + CHUNK_ROWS)
        c, r = packed(y0, y1)
        add(c[:, :-1], c[:, 1:], r[:, :-1], r[:, 1:])           # horizontal
        add(c[:, -1], c[:, 0], r[:, -1], r[:, 0])               # wrap_x
        add(c[:-1, :], c[1:, :], r[:-1, :], r[1:, :])           # vertical inside chunk
        if prev is not None:
            add(prev[0], c[0], prev[1], r[0])                   # vertical across chunks
        prev = (c[-1].copy(), r[-1].copy())
        print(f'  scanned rows {y1}/{H}', end='\r', flush=True)
    print()
    return acc


# ---------------------------------------------------------------- graph + score

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--vanilla')
    ap.add_argument('--explain', help='print the graph around one location and stop')
    args = ap.parse_args()
    v = find_vanilla(args.vanilla)
    print('vanilla:', v)

    topo_speed, plateau_free, veg_speed = load_terrain_speeds(v)
    prices = load_prices(v)
    tmpl = load_templates(v)
    hier = load_hierarchy(v)
    colors = load_colors(v)
    dmap = read(os.path.join(v, 'map_data', 'default.map'))
    impassable = list_block(dmap, 'impassable_mountains')
    non_ownable = list_block(dmap, 'non_ownable')

    def topo(n):
        return tmpl.get(n, {}).get('topography', '')

    def is_water(n):
        t = topo(n)
        # atolls with a raw material are land islands; the rest are sea features
        return t in WATER_TOPO and not (t == 'atoll' and 'raw_material' in tmpl.get(n, {}))

    def passable(n):
        t = topo(n)
        return n in tmpl and n not in impassable and not t.endswith('_wasteland')

    def ownable_land(n):
        return passable(n) and not is_water(n) and n not in non_ownable and n in hier

    print('scanning locations.png / rivers.png ...')
    acc = scan_adjacency(v)

    nbr = {}
    rivers = 0
    for (ca, cb), (px, rpx) in acc.items():
        a, b = colors.get(ca), colors.get(cb)
        if not a or not b or not passable(a) or not passable(b):
            continue
        river = rpx >= MIN_RIVER_PIXELS
        rivers += river
        nbr.setdefault(a, {})[b] = river
        nbr.setdefault(b, {})[a] = river

    # straits (adjacencies.csv, Type sea): land <-> land through a sea zone
    straits = set()
    with open(os.path.join(v, 'map_data', 'adjacencies.csv'), encoding='utf-8-sig') as f:
        for line in f:
            p = line.strip().split(';')
            if len(p) >= 3 and p[2] == 'sea' and passable(p[0]) and passable(p[1]):
                straits.add((p[0], p[1]))
                straits.add((p[1], p[0]))
                nbr.setdefault(p[0], {}).setdefault(p[1], False)
                nbr.setdefault(p[1], {}).setdefault(p[0], False)

    sea_cost = MARITIME_PRESENCE * SEA_COST_MARITIME + (1 - MARITIME_PRESENCE) * SEA_COST_OPEN

    def speed(n, river, other):
        t = topo(n)
        s = 0.0 if (t in plateau_free and topo(other) == t) else topo_speed.get(t, 0.0)
        if not river:
            s += veg_speed.get(tmpl[n].get('vegetation', ''), 0.0)
        return s

    def cost(u, w, river):
        wu, ww = is_water(u), is_water(w)
        if (u, w) in straits:
            return sea_cost
        if wu and ww:
            return SEA_COST_MARITIME if (topo(u) in LAKE_TOPO or topo(w) in LAKE_TOPO) else sea_cost
        base = LAND_COST - (RIVER_REDUCTION if river else 0.0)
        if wu or ww:
            land = u if not wu else w
            h = float(tmpl[land].get('natural_harbor_suitability', 0) or 0)
            return base / (1.0 + h)
        if TERRAIN_MODE == 'origin':
            s = speed(u, river, w)
        elif TERRAIN_MODE == 'both':
            s = speed(u, river, w) + speed(w, river, u)
        else:
            s = speed(w, river, u)
        return base / max(SPEED_FLOOR, 1.0 + s)

    edges = {u: [(w, cost(u, w, r)) for w, r in d.items()] for u, d in nbr.items()}

    if args.explain:
        explain(args.explain, edges, tmpl, ownable_land)
        return

    land = [n for n in hier if ownable_land(n) and n in edges]
    ownable = set(land)
    goods_avg = np.mean([prices.get(tmpl[n].get('raw_material', ''), 0) for n in land]) or 1.0
    rgo_w = {n: prices.get(tmpl[n].get('raw_material', ''), 0) / goods_avg for n in land}
    print(f'{len(land)} ownable land locations, {rivers} river links, {len(straits)//2} straits')

    reach, rgo, reached = {}, {}, {}
    for i, s in enumerate(land):
        dist = {s: 0.0}
        heap = [(0.0, s)]
        r_sum = g_sum = 0.0
        got = []
        while heap:
            d, u = heapq.heappop(heap)
            if d > dist.get(u, 1e9):
                continue
            if u in ownable:
                got.append((u, d))  # the seat itself first, at cost 0
            if u != s and u in ownable:
                p = (SOURCE - d) / SOURCE
                r_sum += p
                g_sum += p * rgo_w[u]
            for w, c in edges.get(u, ()):
                nd = d + c
                if nd < SOURCE and nd < dist.get(w, 1e9):
                    dist[w] = nd
                    heapq.heappush(heap, (nd, w))
        reach[s], rgo[s], reached[s] = r_sum, g_sum, got
        if i % 1000 == 0:
            print(f'  dijkstra {i}/{len(land)}', end='\r', flush=True)
    print()

    mr = float(np.median(list(reach.values()))) or 1.0
    mg = float(np.median(list(rgo.values()))) or 1.0
    raw = {n: WEIGHT_REACH * reach[n] / mr + (1 - WEIGHT_REACH) * rgo[n] / mg for n in land}
    order = sorted(land, key=lambda n: raw[n])
    rank = {n: i / (len(order) - 1) for i, n in enumerate(order)}
    score = {}
    for n in land:
        x = max(STEP, rank[n])  # every ownable land location gets at least one step (0 = sea)
        score[n] = round(round(x / STEP) * STEP, 2)

    write(score, hier)
    write_reach(reached, hier)
    top =sorted(score, key=lambda n: (-score[n], -reach[n]))[:15]
    print('top:', ', '.join(f'{n} {score[n]:.2f}' for n in top))
    print('wrote', os.path.relpath(OUT, REPO))


def explain(s, edges, tmpl, ownable_land):
    print(s, tmpl.get(s))
    for w, c in sorted(edges.get(s, ()), key=lambda x: x[1]):
        print(f'  -> {w:24} {c:5.1f}  {tmpl[w].get("topography")}/{tmpl[w].get("vegetation")}')
    dist, heap = {s: 0.0}, [(0.0, s)]
    while heap:
        d, u = heapq.heappop(heap)
        if d > dist[u]:
            continue
        for w, c in edges.get(u, ()):
            if d + c < SOURCE and d + c < dist.get(w, 1e9):
                dist[w] = d + c
                heapq.heappush(heap, (d + c, w))
    got = sorted((d, n) for n, d in dist.items())
    land = [(d, n) for d, n in got if ownable_land(n) and n != s]
    print(f'reached {len(got)} nodes, {len(land)} ownable land, reach {sum((SOURCE-d)/SOURCE for d, _ in land):.1f}')
    print('  ' + ', '.join(f'{n} {SOURCE-d:.0f}' for d, n in got[:80]))


# ---------------------------------------------------------------- output

LEVELS = ['continent', 'sub_continent', 'region', 'area', 'province_definition']


def write(score, hier):
    """Nested if/else_if on sub_continent > region > area > province > location.
    A subtree where every location has the same score is written as one value."""
    tree = {}
    for loc, path in hier.items():
        if loc in score:
            node = tree
            for p in path[1:]:  # skip continent: sub_continent is unique already
                node = node.setdefault(p, {})
            node[loc] = score[loc]

    def values(node):
        if isinstance(node, dict):
            out = set()
            for c in node.values():
                out |= values(c)
            return out
        return {node}

    lines = []

    def emit(node, depth, ind):
        first = True
        for name, child in node.items():
            vals = values(child)
            if vals == {0.0}:
                continue
            kw = 'if' if first else 'else_if'
            first = False
            if depth == 4:
                cond = f'this = location:{name}'
            else:
                lvl = LEVELS[depth + 1]
                cond = f'{lvl} = {lvl}:{name}'
            if len(vals) == 1:
                lines.append(f'{ind}{kw} = {{ limit = {{ {cond} }} value = {vals.pop():.2f} }}')
            else:
                lines.append(f'{ind}{kw} = {{')
                lines.append(f'{ind}\tlimit = {{ {cond} }}')
                emit(child, depth + 1, ind + '\t')
                lines.append(f'{ind}}}')

    emit(tree, 0, '\t')
    with open(OUT, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('# GENERATED by tools/gen_governor_map.py - do not edit by hand.\n')
        f.write('# Static governor-seat score 0..1 per location (terrain, rivers, sea, RGO price).\n')
        f.write(f'# MP {MARITIME_PRESENCE}, weight reach {WEIGHT_REACH}, terrain {TERRAIN_MODE}, '
                'score = percentile rank.\n')
        f.write('qol_governor_score = {\n\tvalue = 0\n')
        f.write('\n'.join(lines))
        f.write('\n}\n')


def write_reach(reached, hier):
    """qol_governor_reach_gap (location scope = the seat): nested if/else_if like write(), each
    leaf adds qol_ggD of every location the seat reaches, D = proximity cost from the seat
    rounded to REACH_BUCKET. qol_ggD = that location's wealth x the share of
    qol_governor_gap_threshold a governor here would add on top of its current proximity
    (80 - D / efficiency factor, capped at the threshold). Short names: ~400k references."""
    tree = {}
    for loc, path in hier.items():
        if loc in reached:
            node = tree
            for p in path[1:]:
                node = node.setdefault(p, {})
            node[loc] = reached[loc]

    buckets = list(range(0, int(SOURCE) + 1, REACH_BUCKET))
    lines = []

    def emit(node, depth, ind):
        first = True
        for name, child in node.items():
            kw = 'if' if first else 'else_if'
            first = False
            if depth == 4:
                lines.append(f'{ind}{kw} = {{ limit = {{ this = location:{name} }}')
                by = {}
                for u, d in child:
                    b = min(buckets[-1], int(round(d / REACH_BUCKET)) * REACH_BUCKET)
                    by.setdefault(b, []).append(u)
                for b in sorted(by):
                    lines.append(ind + '\t' + ' '.join(f'add=location:{u}.qol_gg{b}' for u in by[b]))
                lines.append(f'{ind}}}')
            else:
                lvl = LEVELS[depth + 1]
                lines.append(f'{ind}{kw} = {{')
                lines.append(f'{ind}\tlimit = {{ {lvl} = {lvl}:{name} }}')
                emit(child, depth + 1, ind + '\t')
                lines.append(f'{ind}}}')

    emit(tree, 0, '\t')
    with open(OUT_REACH, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('# GENERATED by tools/gen_governor_map.py - do not edit by hand.\n')
        f.write('# Live Governor Placement: wealth still lacking proximity within the reach of a governor\n')
        f.write('# seat (2026-12-10, was the seat\'s area). Needs scope:player. See docs/GOVERNOR_MAP.md.\n\n')
        for b in buckets:
            f.write(f'# reached at proximity cost {b} (80 - {b} = {int(SOURCE) - b} proximity without efficiency)\n')
            f.write(f'qol_gg{b} = {{\n\tvalue = 0\n\tif = {{\n\t\tlimit = {{\n'
                    '\t\t\towner ?= scope:player\n'
                    '\t\t\tOR = {\n\t\t\t\tintegration_level = integrated\n\t\t\t\tintegration_level = core\n\t\t\t}\n'
                    '\t\t\tproximity < qol_governor_gap_threshold\n\t\t}\n'
                    '\t\tvalue = qol_governor_source\n')
            if b:
                f.write(f'\t\tsubtract = {{ value = {b} divide = qol_governor_efficiency_factor }}\n')
            f.write('\t\tmax = qol_governor_gap_threshold\n\t\tsubtract = proximity\n\t\tmin = 0\n'
                    '\t\tmultiply = location_potential_tax_base\n\t\tdivide = qol_governor_gap_threshold\n'
                    '\t}\n}\n\n')
        f.write('qol_governor_reach_gap = {\n\tvalue = 0\n')
        f.write('\n'.join(lines))
        f.write('\n}\n')
    print('wrote', os.path.relpath(OUT_REACH, REPO), f'({sum(len(v) for v in reached.values())} references)')


if __name__ == '__main__':
    main()
